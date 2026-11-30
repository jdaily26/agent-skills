# Architecture

The user confirms a structured Business Model before live sensing. Spot Buying Signals converts it into a graph of products, jobs, pains, outcomes, competitors, substitutes, workarounds, phrases, and switching triggers. Searches are generated as multiple hypotheses from that graph rather than one keyword query.

Source adapters normalize public conversations into a common candidate shape. When no source API is configured, the interactive browser-assisted path returns search hypotheses to Codex, which opens canonical public conversations read-only and submits their visible evidence through a constrained ingestion tool. The server validates URLs and source identity before the candidates enter the same classification pipeline. Browser sessions and credentials never cross into the MCP server.

Deterministic rules cheaply remove obvious mismatches and identify states; likely signals may use the configured OpenAI model for structured refinement. Scoring keeps commercial dimensions separate, applies state-specific half-life decay, then ranks by expected value while diversifying near-duplicates. Every surfaced opportunity stores provenance, evidence, negative evidence, uncertainty, model versions, and the recommended action.

The stateless Streamable HTTP MCP server exposes standard connector tools plus human-job tools. A single-file React resource renders onboarding, inbox, detail, and analytics views using the MCP Apps bridge. Supabase is the durable system of record. Every record carries a workspace ID; the service role is server-only and database RLS protects client access. Stripe controls entitlements. Scheduled runs call the same demand service as interactive searches.

The trust boundary is deliberate: ChatGPT decides when to call a tool; the server enforces authentication, workspace scope, entitlements, source access, and data validation; the widget displays structured results and requests user-controlled actions. Drafting never posts or messages.
