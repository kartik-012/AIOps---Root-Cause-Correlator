"""Exercise the release's access middleware offline, without invoking handlers.

Run with python scripts/verify_route_policy.py IMAGE. A new operation or policy
change must be reviewed against docs/route-policy.json. No network or sessions.
"""
import asyncio
import json
from pathlib import Path
import re
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import patch


async def exercise():
    from app import access
    from app.main import app

    origin = "https://workspace.example.org"
    routes = [(method.upper(), path) for path, item in app.openapi()["paths"].items()
              for method in item if method in {"get", "head", "post", "put", "delete", "patch", "options", "trace"}]
    routes += [("WS", path) for path in ["/ws/incidents", "/api/v1/ws/incidents", "/graphql"]]
    routes += [(method, "/graphql") for method in ("GET", "POST") if (method, "/graphql") not in routes]
    roles = ["anonymous", "viewer", "operator", "admin"]
    matrix = {}
    for method, template in sorted(routes):
        path = re.sub(r"\{[^}]+\}", "11111111-1111-4111-8111-111111111111", template)
        key = method + " " + template
        matrix[key] = {}
        for recovery in (False, True):
            settings = SimpleNamespace(protected=True, AUTH_MODE="sso", RECOVERY_ONLY=recovery, PUBLIC_ORIGIN=origin)
            allowed = []
            for role in roles:
                socket = method == "WS"
                headers = [(b"origin", origin.encode())]
                if role != "anonymous":
                    headers.append((b"cookie", b"__Host-aiops=fixture"))
                scope = dict(type="websocket" if socket else "http", path=path, headers=headers)
                if not socket:
                    scope["method"] = method
                result = []

                async def downstream(*_):
                    result.append("allowed")

                async def send(event):
                    if event["type"] in ("http.response.start", "websocket.close"):
                        result.append(event.get("status", event.get("code")))

                with patch.object(access, "find_user", return_value={"username":"fixture","role":role}), \
                     patch.object(access, "record"):
                    await access.enforce(downstream, settings, scope, None, send, False)
                assert len(result) == 1 and result[0] in ("allowed", 401, 403, 1008), (key,role,result)
                if result == ["allowed"]:
                    allowed.append(role)
            assert allowed == roles[len(roles)-len(allowed):], key
            matrix[key]["recovery" if recovery else "primary"] = allowed[0] if allowed else "closed"
    return matrix


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(json.dumps(asyncio.run(exercise())))
    else:
        script = Path(__file__).resolve()
        reference = script.parents[1] / "docs" / "route-policy.json"
        data = json.loads(subprocess.check_output([
            "docker", "run", "--rm", "-i", "--network=none", "--cap-drop=ALL", "--read-only",
            "-e", "ENVIRONMENT=development", sys.argv[1], "python", "-"
        ], input=script.read_bytes()))
        if "--candidate" in sys.argv:
            print(json.dumps(data, indent=2))
        else:
            expected = json.loads(reference.read_bytes())
            difference = [key for key in data.keys() | expected.keys() if data.get(key) != expected.get(key)]
            if difference:
                raise SystemExit("Review route permissions for " + ", ".join(sorted(difference)))
            print(f"Matched {len(data)} operations with four identities in two modes ({len(data)*8} checks)")
