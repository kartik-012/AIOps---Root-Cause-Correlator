"""Executed inside the release image against the isolated PostgreSQL fixture."""

import json
import time
from urllib.parse import parse_qs, urlsplit

import httpx
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from sqlalchemy import text

from release import app
from app.dependencies import get_session_factory
from app import federation

base = "https://release.example.org"
issuer = "https://login.example.org"
key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key()))
jwk.update(kid="test", use="sig", alg="RS256")
auth = "/api/v1/auth/"
callback = auth + "oidc/callback"


def provider(request):
    assert request.url.host == "login.example.org"
    if request.url.path == "/.well-known/openid-configuration":
        return httpx.Response(
            200,
            json=dict(
                issuer=issuer,
                authorization_endpoint=issuer + "/authorize",
                token_endpoint=issuer + "/tokens",
                jwks_uri=issuer + "/keys",
            ),
        )
    if request.url.path == "/keys":
        return httpx.Response(200, json={"keys": [jwk]})
    assert request.url.path == "/tokens"
    body = parse_qs(request.content.decode())
    assert body["redirect_uri"] == [base + callback] and request.headers["authorization"].startswith(
        "Basic "
    )
    assert federation.challenge(body["code_verifier"][0]) == params["code_challenge"][0]
    now = int(time.time())
    claims = dict(
        sub="user-17",
        iss=issuer,
        iat=now,
        exp=now + 300,
        nonce=params["nonce"][0],
        aud="workspace",
        amr=["mfa"],
        role="viewer",
    )
    claims.update(overrides)
    token = jwt.encode(claims, key, algorithm="RS256", headers={"kid": "test"})
    return httpx.Response(200, json={"id_token": token})


federation.client = lambda: httpx.Client(transport=httpx.MockTransport(provider))
with TestClient(app, base_url=base, headers={"Origin": base}, follow_redirects=False) as client:
    assert (
        client.post(auth + "login", json={"username": "owner", "password": "invalid"}).status_code == 403
    )
    for overrides in [
        {"amr": ["pwd"]},
        {"sub": "unknown"},
        {"nonce": "wrong"},
        {"aud": "other"},
        {"exp": 1},
        {"iss": "https://other.example.org"},
        {"azp": "other"},
        {"expired_flow": True},
        {},
    ]:
        url = client.post(auth + "oidc/start").raise_for_status().json()["url"]
        params = parse_qs(urlsplit(url).query)
        assert params["code_challenge_method"] == ["S256"]
        args = {"state": params["state"][0], "code": "authorization-code"}
        if overrides.get("expired_flow"):
            with get_session_factory()() as db:
                db.execute(text("UPDATE workspace_flows SET expires_at=now()-interval '6 minutes'"))
                db.commit()
        flow = client.cookies.get(federation.FLOW)
        response = client.get(callback, params=args)
        assert response.status_code == 303
        if overrides:
            assert response.headers["location"] == base + "/demo?sso=failed"
            assert client.get("/metrics").status_code == 401
        else:
            assert response.headers["location"] == base + "/demo#investigate"
            user = client.get(auth + "session").json()["user"]
            assert user["role"] == "admin" and user["auth_method"] == "sso"
            assert client.get("/metrics").status_code == 200
            assert (
                client.post(auth + "users", json={"username": "linked", "role": "viewer"}).status_code
                == 201
            )
            assert (
                client.post(auth + "mfa/setup", json={"current": "unused-password"}).status_code == 403
            )
            assert client.post(auth + "logout").status_code == 200
            client.cookies.set(federation.FLOW, flow)
            assert client.get(callback, params=args).headers["location"] == base + "/demo?sso=failed"
            assert client.get("/metrics").status_code == 401
print("Verified OIDC discovery, PKCE, RS256, MFA, local role mapping, expired flow and single use")
