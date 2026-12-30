"""Private release integration probe. Only used by verify_cluster.py."""

from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
import json
import os
import ssl
import time

import httpx
from cryptography.hazmat.primitives.twofactor.totp import TOTP
from cryptography.hazmat.primitives import hashes
from websockets.sync.client import connect

tls = ssl.create_default_context(cafile="/cluster.crt")
alpha = "https://alpha:8443"
beta = "https://beta:8443"
issuer = "https://login:8443"
auth = "/api/v1/auth/"
data = json.loads(os.environ["PROBE"])
client = httpx.Client(verify=tls, trust_env=False, timeout=10, follow_redirects=False)


class Challenge(HTMLParser):
    action = None

    def handle_starttag(self, tag, attrs):
        if tag == "form" and dict(attrs).get("id") in ("kc-form-login", "kc-otp-login-form"):
            self.action = dict(attrs)["action"]


def submit(response, fields):
    challenge = Challenge()
    challenge.feed(response.text)
    assert challenge.action and challenge.action.startswith(issuer + "/"), "Unexpected Keycloak challenge"
    return client.post(challenge.action, data=fields)


def req(host, path, method="GET", **kwargs):
    headers = {"Origin": alpha}
    if data.get("cookie"):
        headers["Cookie"] = "__Host-aiops=" + data["cookie"]
    return client.request(method, host + path, headers=headers, **kwargs)


if os.environ["PHASE"] == "before":
    for host, path in [
        (issuer, "/realms/aiops/.well-known/openid-configuration"),
        (alpha, "/ready"),
        (beta, "/ready"),
    ]:
        for attempt in range(100):
            try:
                if client.get(host + path).status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            time.sleep(1)
        else:
            raise RuntimeError("Service not ready " + host)
    start = req(alpha, auth + "oidc/start", "POST", json={})
    assert start.status_code == 200, "OIDC discovery failed"
    target = start.json()["url"]
    assert target.startswith(issuer + "/realms/aiops/")
    first = client.get(target)
    second = submit(first, dict(username="responder", password=data["password"]))
    generator = TOTP(data["otp"].encode(), 6, hashes.SHA1(), 30)
    result = submit(second, dict(otp=generator.generate(int(time.time())).decode(), login="Sign In"))
    location = result.headers.get("location", "")
    assert (
        location.startswith(alpha + auth + "oidc/callback?") and "code=" in location
    ), "OTP verification failed"
    callback = client.get(location)
    assert callback.headers.get("location") == alpha + "/demo#investigate", f"SSO callback denied ({callback.status_code})"
    data["cookie"] = client.cookies.get("__Host-aiops")
    who = req(beta, auth + "session").json()["user"]
    assert who["auth_method"] == "sso" and who["username"] == "responder"
    path = "/api/v1/runbook/training/governance/request-dossier"
    with connect(
        "wss://beta:8443/api/v1/ws/incidents",
        ssl=tls,
        origin=alpha,
        additional_headers={"Cookie": "__Host-aiops=" + data["cookie"]},
        proxy=None,
    ) as ws:
        dossier = req(alpha, path, "POST").raise_for_status().json()
        session = "/api/v1/runbook/governance/" + dossier["session_id"]
        assert req(beta, session).status_code == 200
        assert req(alpha, session + "/shadow-dry-run", "POST").status_code == 200
        event = json.loads(ws.recv(timeout=10))
        assert event["session"]["session_id"] == dossier["session_id"] and "nonce" not in event["session"]
    # Race two independent processes on the same version, before the failover exercise.
    other = req(alpha, path, "POST").raise_for_status().json()
    target = "/api/v1/runbook/governance/" + other["session_id"] + "/approve-magic-link"

    def approve_other(host):
        return req(host, target, "POST", params={"token": other["magic_link_token"]}).status_code

    with ThreadPoolExecutor(2) as pool:
        statuses = sorted(pool.map(approve_other, [alpha, beta]))
    assert statuses == [200, 400], statuses
    print(json.dumps(dict(cookie=data["cookie"], session=session, token=dossier["magic_link_token"])))
else:
    path = data["session"]
    assert req(beta, path).json()["status"] == "SHADOW_DRY_RUN_VERIFIED"

    def approve(_):
        return req(beta, path + "/approve-magic-link", "POST", params={"token": data["token"]}).status_code

    with ThreadPoolExecutor(2) as pool:
        statuses = sorted(pool.map(approve, range(2)))
    assert statuses == [200, 400], statuses
    assert req(beta, path).json()["status"] == "CANARY_APPROVED_EXECUTED"
    assert req(beta, auth + "logout", "POST").status_code == 200
    assert req(beta, path).status_code == 401
    print(
        "Verified session and dossier after loss of alpha, one simulated approval, replay denial and logout"
    )
