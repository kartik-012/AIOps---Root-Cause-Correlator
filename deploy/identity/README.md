# Interview identity service

This single-instance Node 24 service provides a separate OIDC sign-in session for pre-provisioned accounts. The registered client is `aiops-workspace`. The client has one redirect URI, the workspace origin followed by `/api/v1/auth/oidc/callback`. Only the openid scope is used. The ID token includes verified authentication methods.

Deploy the folder as a separate free Node web service with a trusted TLS proxy, the canonical host and a server-supplied HTTPS forwarding header. Use `npm ci --ignore-scripts --omit=dev`, `node server.mjs` and health path `/healthz`. Render supplies PORT and RENDER_EXTERNAL_URL.

## Configuration

Create a dedicated PostgreSQL login named `aiops_issuer` with no memberships. Run [schema.sql](schema.sql) as database owner. The issuer login needs only the grants in that schema. Use the direct writer endpoint with its trusted public TLS certificate. Set these values in the hosting secret manager. Use new independent random values for each deployment. Never add credentials or a QR code to the repository.

| Variable | Value |
| --- | --- |
| IDENTITY_HOST | Direct database hostname |
| IDENTITY_DATABASE | Database name, defaults to neondb |
| IDENTITY_PASSWORD | Password of the restricted issuer login |
| SIGNING_JWK | A stable private RSA signing key as a JSON Web Key, 3072 bits recommended |
| ADDITIONAL_IDENTITIES | Optional JSON list of pre-provisioned objects with username, subject, secret, digest and salt fields. Each account needs an independent MFA seed, password hash, salt and explicit workspace mapping |
| WORKSPACE_ORIGIN | Exact HTTPS origin of the workspace without trailing slash |
| CLIENT_SECRET | At least 32 random bytes encoded as base64url, also set as OIDC_CLIENT_SECRET in the workspace |
| COOKIE_KEY | Independent 32 random bytes encoded as base64url |
| SUBJECT | Stable opaque ID, 32 random bytes encoded as base64url |
| OTP_SECRET | Base32 encoding of 20 random bytes, provisioned separately in the reviewer's authenticator |
| PASSWORD_SALT | 32 random bytes encoded as base64url |
| PASSWORD_DIGEST | Hex-encoded 32-byte scrypt output for the reviewer's password with the salt string, N=32768, r=8, p=1 |

The primary username is `reviewer`. In the app set AUTH_MODE to `hybrid`, OIDC_CLIENT_ID to `aiops-workspace`, and OIDC_ISSUER to the exact issuer HTTPS origin. Leave OIDC_MFA_ACR unset. Set OIDC_END_SESSION to the issuer origin plus `/session/end` for optional issuer logout. A database owner must bind the issuer and SUBJECT to an existing active viewer in workspace_identities. The app login has no permission to create these mappings.

## Boundaries

This is a synthetic-data demo. The issuer stores grants, sessions, consumed code markers, MFA steps and throttle counters in PostgreSQL. The signing key stays in the host secret store. Restarting the service preserves unexpired state. Keep backups protected as sensitive authentication data. The workspace keeps independent sessions in PostgreSQL. Use a private window for demonstrations and close it after signing out. Disable the mapping and revoke active sessions before rotating or decommissioning a demo account. A company deployment should use the organization's registered OIDC service and its policies.
