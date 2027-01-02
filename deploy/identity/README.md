# Interview identity service

Each regional Node 24 service provides a separate OIDC sign-in session for pre-provisioned accounts. The original client is `aiops-workspace`. The client has one redirect URI, the workspace origin followed by `/api/v1/auth/oidc/callback`. Only the openid scope is used. The ID token includes verified authentication methods.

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

## Recovery client

Set RECOVERY_ORIGIN on the primary and issuer to the recovery app's exact HTTPS origin without a trailing slash. Set RECOVERY_CLIENT_SECRET on the issuer to a new, independent high-entropy secret. Its matching OIDC client is aiops-recovery with the callback path /api/v1/auth/oidc/callback. Keep the original client registered.

Use the same Dockerfile.release on a separate free web service. Set RECOVERY_ONLY=true, AUTH_MODE=sso, OIDC_CLIENT_ID=aiops-recovery and OIDC_CLIENT_SECRET to the recovery secret. Use the same OIDC_ISSUER and OIDC_END_SESSION as the primary. Use an independent SECRET_KEY and a verified TLS DATABASE_URL for aiops_recovery after applying the dedicated [grants](../recovery-grants.sql). Set COPILOT_PROVIDER=semantic, REQUIRE_AUTH_FOR_MUTATIONS=true and KAFKA_ENABLED, ALLOW_CHAOS, LEGACY_OPERATOR and SEED_TRAINING_DATA to false. Omit generation credentials. Use /ready as the health check. Set the public origin explicitly outside Render.

Test that the mapped viewer can read an incident and ask for evidence, while admin pages and event production remain denied. Test logout in each client. To retire the recovery service, disable its routing and issuer registration, revoke the recovery database login and remove the recovery link from the primary.

## Second region

Register the alternate writable app with WEST_ORIGIN and WEST_CLIENT_SECRET on each issuer. Use the client ID aiops-west. The three clients must use separate secrets, and each issuer must have its own set. Each service derives its exact callback from the registered HTTPS origin. The alternate issuer also receives WEST_ISSUER=true for the authenticator label.

Run the second issuer with an independent identity_store schema in a different database project, a separate private signing key, cookie key, subject and authenticator enrollment. The demonstration reviewer uses the existing password verifier on both issuers. Rotate both copies together. For a new user or broader directory integration, provision distinct verified mappings and lifecycle controls first.

Each app uses OIDC_BACKUP_ISSUER, OIDC_BACKUP_SECRET, OIDC_BACKUP_SUBJECT and OIDC_VIEWER_SUBJECT. The last two values pin the alternate subject and its original pre-enrolled viewer binding. Backup SSO requires the active viewer account and viewer role. It cannot sign in an administrator. Keep both authenticator entries private. Ending an issuer session affects that one issuer. End each session separately when using both.

Keep REPLICA_MODE=true, the same application signing secret and MFA encryption key, and the same verified writer and archive settings on both writable services. Each runs its own Kafka process with the shared journal enabled. Set WEST_ORIGIN on the archive to the alternate writable app. The archive only checks its public readiness and never forwards user requests.

## Optional device verification

On an issuer login page, open **Set up a passkey or remove lost devices**. Enter your assigned username and password plus a fresh six-digit authenticator code. Choose **Add a passkey** and verify with a personal device. Each issuer origin supports up to five credentials per account. The private key stays with the authenticator. Use a personal account for enrollment. Avoid adding devices to shared demonstration accounts.

For subsequent sign-ins, enter the username and password and select **Use password and passkey**. Keep the authenticator available for recovery. To remove devices, start a fresh sign-in on that issuer, complete all three fields with a new code and confirm **Remove all passkeys here**. Revoke active workspace sessions separately and sign out of each issuer. Revoking devices does not invalidate an existing session. Repeat removal on any other issuer used. If both factors are lost, suspend the account and use a verified administrative recovery process. This service has no self-service bypass.

The issuer verifies the exact HTTPS origin, relying party, interaction, one-time challenge and user verification. A pending ceremony expires in two minutes, and the single-use completion grant expires after 30 seconds. Public key records are stored in the existing PostgreSQL object store and scoped to the issuer, subject and current password verifier. A verifier change requires fresh device enrollment. Deprovisioning must include cleanup of previous device records and backups.

Run `python scripts/verify_devices.py` from the repository root with Docker, Node 24, Python Playwright Chromium and cryptography installed. First install the locked identity dependencies. The fixture uses disposable local accounts, a temporary TLS database and a virtual authenticator. It does not enroll a physical device or change a deployed account.
