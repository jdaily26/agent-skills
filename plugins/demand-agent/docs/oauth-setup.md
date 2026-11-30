# OAuth setup

Spot Buying Signals is an OAuth-protected resource server. In production, configure an OAuth 2.1 / OpenID Connect authorization server that supports the current ChatGPT Plugin requirements, including PKCE and client registration behavior required by the target environment.

Set `AUTH_REQUIRED=true`, `PUBLIC_BASE_URL`, `AUTHORIZATION_SERVER_URL`, `JWT_ISSUER`, `JWT_AUDIENCE`, and `JWT_JWKS_URL`. Access tokens must contain `sub`, `workspace_id`, and optionally `workspace_role`. The server validates signature, issuer, and audience through the issuer's JWKS and exposes protected-resource metadata at both `/.well-known/oauth-protected-resource` and `/.well-known/oauth-protected-resource/mcp`.

The repository does not ship an authorization server. Supabase stores users and tenant data, but a compatible authorization flow still needs to be configured and verified end to end. Do not enable submission or production access until sign-in, token refresh, logout, cross-tenant denial, and revoked-token behavior pass against the real issuer.
