# Interview identity service

This single-instance Node 24 service provides a separate OIDC sign-in session for one reviewer. The registered client is `aiops-workspace`. The client has one redirect URI, the workspace origin followed by `/api/v1/auth/oidc/callback`. Only the openid scope is used. The ID token includes verified authentication methods.

Deploy the folder as a separate free Node web service with a trusted TLS proxy, the canonical host and a server-supplied HTTPS forwarding header. Use `npm ci --ignore-scripts --omit=dev`, `node server.mjs` and health path `/healthz`. Render supplies PORT and RENDER_EXTERNAL_URL.

## Configuration

Set these values in the hosting secret manager. Use new independent random values for each deployment. Never add credentials or a QR code to the repository.

| Variable | Value |
| --- | --- |
| WORKSPACE_ORIGIN | Exact HTTPS origin of the workspace without trailing slash |
| CLIENT_SECRET | At least 32 random bytes encoded as base64url, also set as OIDC_CLIENT_SECRET in the workspace |
| COOKIE_KEY | Independent 32 random bytes encoded as base64url |
| SUBJECT | Stable opaque ID, 32 random bytes encoded as base64url |
| OTP_SECRET | Base32 encoding of 20 random bytes, provisioned separately in the reviewer's authenticator |
| PASSWORD_SALT | 32 random bytes encoded as base64url |
| PASSWORD_DIGEST | Hex-encoded 32-byte scrypt output for the reviewer's password with the salt string, N=32768, r=8, p=1 |

The username is `reviewer`. In the app set AUTH_MODE to `hybrid`, OIDC_CLIENT_ID to `aiops-workspace`, and OIDC_ISSUER to the exact issuer HTTPS origin. Leave OIDC_MFA_ACR unset. A database owner must bind the issuer and SUBJECT to an existing active viewer in workspace_identities. The app login has no permission to create these mappings.

## Boundaries

This is a synthetic-data demo. The issuer stores grants, signing keys, code replay state and rate limits in memory. A restart terminates issuer sessions and resets counters. The workspace keeps independent sessions in PostgreSQL. Use a private window for demonstrations and close it after signing out. Disable the mapping and revoke active sessions before rotating or decommissioning a demo account. A company deployment should use the organization's registered OIDC service and its policies.
