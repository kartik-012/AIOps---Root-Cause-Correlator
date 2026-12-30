"""Real Keycloak, two TLS release processes and PostgreSQL in a disposable private network."""

from contextlib import ExitStack
import json
from pathlib import Path
import secrets
import subprocess
import uuid

from check_release import IMAGE, docker, isolated_database

KEYCLOAK = (
    "quay.io/keycloak/keycloak:26.8.4@sha256:d6fa62cdbf02f731d58ecc23d26dc90d3696a7bd839d6452189ad19b454bb165"
)
ISSUER = "https://login:8443/realms/aiops"
ORIGIN = "https://alpha:8443"


def realm(user, password, otp, secret):
    return dict(
        realm="aiops",
        enabled=True,
        sslRequired="all",
        registrationAllowed=False,
        users=[
            dict(
                id=user,
                username="responder",
                firstName="Test",
                lastName="Responder",
                email="responder@example.org",
                emailVerified=True,
                enabled=True,
                credentials=[
                    dict(type="password", value=password, temporary=False),
                    dict(
                        type="otp",
                        secretData=json.dumps(dict(value=otp)),
                        credentialData=json.dumps(
                            dict(subType="totp", digits=6, counter=0, period=30, algorithm="HmacSHA1")
                        ),
                    ),
                ],
            )
        ],
        clients=[
            dict(
                clientId="workspace",
                secret=secret,
                protocol="openid-connect",
                enabled=True,
                publicClient=False,
                standardFlowEnabled=True,
                directAccessGrantsEnabled=False,
                attributes={"pkce.code.challenge.method": "S256"},
                redirectUris=[ORIGIN + "/api/v1/auth/oidc/callback"],
                protocolMappers=[
                    dict(
                        name="amr",
                        protocol="openid-connect",
                        protocolMapper="oidc-amr-mapper",
                        config={"id.token.claim": "true", "access.token.claim": "true"},
                    )
                ],
            )
        ],
        browserFlow="Workspace MFA",
        authenticatorConfig=[
            dict(alias="password-reference", config={"default.reference.value": "pwd"}),
            dict(alias="factor-reference", config={"default.reference.value": "mfa"}),
        ],
        authenticationFlows=[
            dict(
                alias="Workspace MFA",
                providerId="basic-flow",
                topLevel=True,
                builtIn=False,
                authenticationExecutions=[
                    dict(
                        authenticator="auth-username-password-form",
                        requirement="REQUIRED",
                        priority=10,
                        authenticatorFlow=False,
                        authenticatorConfig="password-reference",
                    ),
                    dict(
                        authenticator="auth-otp-form",
                        requirement="REQUIRED",
                        priority=20,
                        authenticatorFlow=False,
                        authenticatorConfig="factor-reference",
                    ),
                ],
            )
        ],
    )


def remove(name):
    subprocess.run(["docker", "rm", "-f", "-v", name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main():
    user = str(uuid.uuid4())
    password = secrets.token_urlsafe(26)
    otp = secrets.token_hex(12)
    secret = secrets.token_urlsafe(30)
    with isolated_database() as (common, db, url, owner), ExitStack() as stack:
        net = db[:-3]
        folder = Path(common[common.index("-v") + 1].split(":/ca.crt")[0]).parent
        cert = folder / "cluster.crt"
        key = folder / "cluster.key"
        config = folder / "aiops-realm.json"
        config.write_text(json.dumps(realm(user, password, otp, secret)))
        docker(
            "exec",
            db,
            "sh",
            "-ec",
            "openssl req -new -x509 -nodes -newkey rsa:2048 -days 1 -subj /CN=login "
            "-addext subjectAltName=DNS:login,DNS:alpha,DNS:beta -keyout /tmp/cluster.key -out /tmp/cluster.crt 2>/dev/null",
        )
        for target in (cert, key):
            docker("cp", db + ":/tmp/" + target.name, str(target))
            # Unprivileged containers have different UIDs. The parent is a private TemporaryDirectory.
            target.chmod(0o644)
        # Test-only TLS material lives inside the disposable environment.
        tls = ["-v", str(cert) + ":/cluster.crt:ro", "-v", str(key) + ":/cluster.key:ro"]
        login = net + "-login"
        stack.callback(remove, login)
        docker(
            "run",
            "-d",
            "--rm",
            "--network",
            net,
            "--network-alias",
            "login",
            "--name",
            login,
            *tls,
            "-v",
            str(config) + ":/opt/keycloak/data/import/aiops-realm.json:ro",
            KEYCLOAK,
            "start",
            "--hostname=https://login:8443",
            "--https-certificate-file=/cluster.crt",
            "--https-certificate-key-file=/cluster.key",
            "--import-realm",
            "--db=dev-file"
        )
        docker(
            *common,
            "-e",
            "OIDC_ISSUER=" + ISSUER,
            IMAGE,
            "python",
            "-m",
            "app.provision",
            "responder",
            user,
            "--initialize",
            env={"DATABASE_URL": owner}
        )
        env = dict(DATABASE_URL=url, SECRET_KEY=secrets.token_hex(32), OIDC_CLIENT_SECRET=secret)
        for alias in ("alpha", "beta"):
            name = net + "-" + alias
            stack.callback(remove, name)
            docker(
                *common,
                "-d",
                "--name",
                name,
                "--network-alias",
                alias,
                "--read-only",
                "--cap-drop=ALL",
                *tls,
                "-e",
                "OIDC_ISSUER=" + ISSUER,
                "-e",
                "PUBLIC_ORIGIN=" + ORIGIN,
                "-e",
                "OIDC_CA_FILE=/cluster.crt",
                "-e",
                "AUTH_MODE=sso",
                "-e",
                "OIDC_CLIENT_ID=workspace",
                "-e",
                "REPLICA_MODE=true",
                "-e",
                "SECRET_KEY",
                "-e",
                "OIDC_CLIENT_SECRET",
                IMAGE,
                "uvicorn",
                "release:app",
                "--host",
                "0.0.0.0",
                "--port",
                "8443",
                "--no-access-log",
                "--ssl-certfile",
                "/cluster.crt",
                "--ssl-keyfile",
                "/cluster.key",
                env=env
            )
        probe = Path(__file__).with_name("cluster_probe.py").read_text(encoding="utf-8")

        def run(phase, data):
            return docker(
                "run",
                "--rm",
                "-i",
                "--network",
                net,
                *tls[:2],
                "-e",
                "PROBE",
                "-e",
                "PHASE",
                IMAGE,
                "python",
                "-",
                input=probe,
                env={"PROBE": json.dumps(data), "PHASE": phase}
            )

        try:
            state = json.loads(run("before", dict(password=password, otp=otp)))
            print(
                "Verified Keycloak authorization code, OTP, user mapping and cross-replica WebSocket event",
                flush=True,
            )
            docker("kill", net + "-alpha")
            print(run("after", state))
        except Exception:
            for name in (login, net + "-alpha", net + "-beta"):
                logs = subprocess.run(
                    ["docker", "logs", "--tail", "15", name], capture_output=True, text=True
                )
                for line in (logs.stdout + logs.stderr).splitlines():
                    if "Provider verification failed" in line or "No active workspace identity" in line:
                        print(line.split("https://")[0][:170])
            raise


if __name__ == "__main__":
    main()
