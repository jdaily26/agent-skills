# Spot Buying Signals

Spot Buying Signals is a multi-tenant ChatGPT/Codex Plugin that finds public conversations with commercial intent, interprets the buyer state behind them, and turns a small number of strong signals into an explainable Demand Inbox. It is designed as a sensing and decision system, not a social-listening feed or an outreach bot.

## What works

- Confirmed Business Models and a derived Demand Vocabulary Graph
- Reddit OAuth and Tavily public-web source adapters, plus a credential-free read-only computer-browser fallback
- Eight buyer states from latent friction through decision imminent
- Separate fit, pain, intent, urgency, specificity, switching, permission, reachability, economic, and confidence dimensions
- Evidence, counter-evidence, uncertainty, risks, state-specific decay, expected-value ranking, and duplicate suppression
- Responsive React Plugin UI, standard `search` and `fetch`, human-job tools, saved states, monitors, analytics, and draft-only helpful responses
- Supabase schema with workspace-scoped RLS, Stripe entitlements, OAuth-protected MCP resource support, rate limits, logs, health checks, and scheduled monitor runs
- Two packaged Skills: Demand Intelligence and Helpful Demand Response

Demo content is labeled and appears only when the widget is opened without a host result. It is never substituted for live search output.

## Local setup

Use Node 22.12 or newer with npm.

1. Copy `.env.example` to `.env` and fill only the providers you intend to use.
2. Run `npm install` and `npm run build`.
3. Start on an unused port, for example `PORT=8791 PUBLIC_BASE_URL=http://127.0.0.1:8791 npm start`.
4. Point `.mcp.json` at the same `/mcp` endpoint, or change it to the deployed HTTPS endpoint.

With `AUTH_REQUIRED=false`, the server uses an in-memory demo workspace. Production must set `AUTH_REQUIRED=true`, Supabase credentials, an authorization-server URL, issuer, audience, and JWKS URL.

## Source setup

For unattended or scheduled Reddit monitoring, create an OAuth application and set `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET`, and a truthful `REDDIT_USER_AGENT`. For unattended public-web retrieval, set `WEB_SEARCH_PROVIDER=tavily` and `TAVILY_API_KEY`.

Interactive searches do not require either provider. When no source API is configured, `search_demand` returns a structured browser handoff. Codex uses the computer Browser read-only, may reuse an existing signed-in Reddit session, opens canonical public conversations, and submits only visible post evidence through `ingest_browser_candidates`. Cookies, storage, passwords, private content, posting, comments, votes, messages, and follows are outside the trust boundary. Browser-assisted candidates go through the same validation, scoring, counter-evidence, deduplication, and Inbox storage pipeline as API candidates.

## Quality checks

Run `npm run typecheck`, `npm run lint`, `npm test`, `npm run build`, and `npm run eval`. The evaluation is a controlled 100-example synthetic suite across ten industries; it is a regression gate, not a real-world precision claim.

## Production path

Apply the Supabase migration, configure secrets in the deployment provider, deploy the HTTP MCP server and single-file widget, verify OAuth metadata and the MCP handshake, then test the Plugin in ChatGPT developer mode. Before submission, replace placeholder domains and publish real privacy-policy, terms, support, and OAuth endpoints. See [architecture](docs/architecture.md), [OAuth setup](docs/oauth-setup.md), and the [submission checklist](docs/plugin-submission-checklist.md).

## Add a source adapter

Implement `SourceAdapter` from `src/adapters/source.ts`, preserve canonical source IDs and timestamps, expose a truthful health result, and add it to `DemandService`. New sources must use compliant access, return public evidence, and never fabricate results when unavailable.
