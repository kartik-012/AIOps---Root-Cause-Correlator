"""Synthetic OIDC and WebAuthn test. Only disposable local services, no real sign-in."""
import base64
import hashlib
import json
import os
from pathlib import Path
import secrets
import socket
import http.client
import http.server
import ssl
import threading
import subprocess
import tempfile
import time
from urllib.parse import urlencode, urlsplit

from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.twofactor.totp import TOTP
from cryptography.hazmat.primitives.hashes import SHA1
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]/"deploy"/"identity"
ORIGIN = "https://identity.test"
CALLBACK = "https://workspace.test/api/v1/auth/oidc/callback"


def enc(v):
    if isinstance(v,int):
        v=v.to_bytes((v.bit_length()+7)//8,"big")
    return base64.urlsafe_b64encode(v).rstrip(b"=").decode()


def docker(*args,env=None,data=None):
    return subprocess.run(["docker",*args],env=env,input=data,capture_output=True,
                          check=True,text=True).stdout.strip()


def test_with_database(db,folder,password):
    def sql(query):
        return docker("exec","-i",db,"psql","-XAtq","-U","postgres","-v","ON_ERROR_STOP=1",data=query)
    for _ in range(90):
        if "accepting connections" in docker("exec",db,"sh","-c","pg_isready -h 127.0.0.1 -U postgres || true"):
            break
        time.sleep(.5)
    sql("CREATE ROLE aiops_issuer LOGIN PASSWORD '"+password+"';\n"+(ROOT/"schema.sql").read_text())
    cert=folder/"root.pem"
    docker("cp",db+":/tmp/root.pem",str(cert))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port=sock.getsockname()[1]
    key=rsa.generate_private_key(public_exponent=65537,key_size=2048).private_numbers()
    jwk={"kty":"RSA","kid":"test","n":enc(key.public_numbers.n),"e":enc(key.public_numbers.e),
         **{k:enc(getattr(key,v)) for k,v in dict(d='d',p='p',q='q',dp='dmp1',dq='dmq1',qi='iqmp').items()}}
    salt=secrets.token_hex(20)
    pwd=secrets.token_hex(20)
    seed=secrets.token_bytes(20)
    env={**os.environ,"PORT":str(port),"RENDER_EXTERNAL_URL":ORIGIN,
        "WORKSPACE_ORIGIN":"https://workspace.test","PASSWORD_SALT":salt,
        "IDENTITY_HOST":"127.0.0.1","IDENTITY_DATABASE":"postgres","IDENTITY_PASSWORD":password,
        "PGPORT":docker("port",db,"5432/tcp").split(":")[-1],"NODE_EXTRA_CA_CERTS":str(cert),
        "OTP_SECRET":base64.b32encode(seed).decode(),"SIGNING_JWK":json.dumps(jwk),
        "PASSWORD_DIGEST":hashlib.scrypt(pwd.encode(),salt=salt.encode(),dklen=32,n=32768,r=8,p=1,
                                        maxmem=64*1024*1024).hex(),
        **{k:secrets.token_hex(32) for k in ("SUBJECT","CLIENT_SECRET","COOKIE_KEY")}}
    process=subprocess.Popen(["node","server.mjs"],cwd=ROOT,env=env)
    try:
        for _ in range(60):
            if process.poll() is not None:
                raise RuntimeError("Isolated issuer startup failed")
            try:
                with socket.create_connection(("127.0.0.1",port),timeout=.3):
                    break
            except OSError:
                time.sleep(.25)
        class Proxy(http.server.BaseHTTPRequestHandler):
            def log_message(self,*args):
                pass
            def do_GET(self):
                if self.headers["Host"]=="workspace.test" and self.path.startswith("/api/v1/auth/oidc/callback?code="):
                    self.send_response(200)
                    self.send_header("Content-Type","text/plain")
                    self.end_headers()
                    self.wfile.write(b"Signed in")
                    return
                assert self.headers["Host"]=="identity.test"
                headers={**dict(self.headers),"X-Forwarded-Proto":"https"}
                body=self.rfile.read(int(self.headers.get("Content-Length",0)))
                from contextlib import closing
                with closing(http.client.HTTPConnection("127.0.0.1",port,timeout=8)) as con:
                    con.request(self.command,self.path,body=body,headers=headers)
                    result=con.getresponse()
                    self.send_response(result.status)
                    for k,v in result.getheaders():
                        if k.lower() not in ("connection","keep-alive","transfer-encoding"):
                            self.send_header(k,v)
                    self.end_headers()
                    self.wfile.write(result.read())
            do_POST=do_GET
        pem=folder/"test.key"
        docker("cp",db+":/tmp/test.key",str(pem))
        proxy=http.server.ThreadingHTTPServer(("127.0.0.1",0),Proxy)
        tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(cert,pem)
        proxy.socket=tls.wrap_socket(proxy.socket,server_side=True)
        threading.Thread(target=proxy.serve_forever,daemon=True).start()
        with sync_playwright() as playwright:
            browser=playwright.chromium.launch(args=["--no-proxy-server",
                f"--host-resolver-rules=MAP *.test 127.0.0.1:{proxy.server_port}"])
            page=browser.new_page(ignore_https_errors=True)
            page.set_default_timeout(7500)
            errors=[]
            page.on('pageerror',lambda error: errors.append(str(error)))
            page.on("response",lambda r:print("fixture",urlsplit(r.url).path.split("/")[1],r.status,flush=True))
            session=page.context.new_cdp_session(page)
            session.send("WebAuthn.enable")
            auth=session.send("WebAuthn.addVirtualAuthenticator",{"options":{
                "protocol":"ctap2","transport":"internal","hasResidentKey":True,
                "hasUserVerification":True,"isUserVerified":True,"automaticPresenceSimulation":True}})
            def start():
                page.context.clear_cookies()
                page.goto(ORIGIN+"/auth?"+urlencode(dict(client_id="aiops-workspace",response_type="code",
                    redirect_uri=CALLBACK,scope="openid",state=secrets.token_hex(24),nonce=secrets.token_hex(24),
                    code_challenge=enc(hashlib.sha256(secrets.token_bytes(40)).digest()),
                    code_challenge_method="S256")))
                page.locator('input[name=username]').fill('reviewer')
                page.locator('input[name=password]').fill(pwd)
            def factor():
                # Reset replay tracking only for the disposable test user in this isolated fixture.
                sql("UPDATE identity_store.attempts SET last_step=-1")
                code=TOTP(seed,6,SHA1(),30).generate(int(time.time())).decode()
                page.locator("input[name=code]").fill(code)
            def action(name):
                if name!="authenticate":
                    page.locator("details summary").click()
                page.locator('[data-action='+name+']').click()
            start()
            factor()
            action("enroll")
            page.get_by_text("Signed in").wait_for()
            assert sql("SELECT jsonb_array_length(content->'keys') FROM identity_store.objects WHERE kind='DeviceKeys'")=="1"
            start()
            action("authenticate")
            page.get_by_text("Signed in").wait_for()
            assert sql("SELECT count(*) FROM identity_store.objects WHERE kind='DeviceCeremony'")=="0"
            start()
            session.send("WebAuthn.removeVirtualAuthenticator",auth)
            factor()
            page.once("dialog",lambda dialog:dialog.accept())
            action("revoke")
            page.get_by_text("Passkeys removed.",exact=False).wait_for()
            assert sql("SELECT jsonb_array_length(content->'keys') FROM identity_store.objects WHERE kind='DeviceKeys'")=="0"
            page.locator('input[name=username]').fill('reviewer')
            page.locator('input[name=password]').fill(pwd)
            action("authenticate")
            page.get_by_text("Device verification did not finish",exact=False).wait_for()
            factor()
            page.locator('form button').first.click()
            page.get_by_text("Signed in").wait_for()
            assert not errors,errors
            print("OIDC virtual enrollment, device login, loss, revocation, denial and OTP fallback verified")
            browser.close()
    finally:
        if "proxy" in locals():
            proxy.shutdown()
            proxy.server_close()
        process.terminate()
        process.wait(timeout=10)


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as folder:
        db=docker("run","--rm","-d","-p","127.0.0.1::5432","-e","POSTGRES_PASSWORD",
            "pgvector/pgvector:pg16","sh","-ec",
            "openssl req -new -x509 -nodes -newkey rsa:2048 -days 1 -subj /CN=localhost "
            "-addext subjectAltName=DNS:localhost,IP:127.0.0.1 -keyout /tmp/test.key -out /tmp/root.pem 2>/dev/null && "
            "chown postgres /tmp/test.key && chmod 600 /tmp/test.key && "
            "exec docker-entrypoint.sh postgres -c ssl=on -c ssl_cert_file=/tmp/root.pem -c ssl_key_file=/tmp/test.key",
            env={**os.environ,"POSTGRES_PASSWORD":secrets.token_hex(32)})
        try:
            test_with_database(db,Path(folder),secrets.token_hex(32))
        finally:
            docker("stop",db)
