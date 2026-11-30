# Monitoring and costs

The health endpoints report storage, authentication mode, and whether each live source is configured. Server logs redact authorization and cookies. Rate limits are applied per IP, and provider failures return explicit setup or failure states instead of demo leads.

Primary variable costs are source retrieval, OpenAI classification/drafting, Supabase, hosting, and Stripe. The pipeline reduces cost by using deterministic screening first, limiting hypothesis count, deduplicating before model work, recording usage, and applying plan entitlements. Production should add provider latency/error dashboards, monthly cost and token alerts, monitor-run freshness, queue/backlog metrics, and a dead-letter path before enabling large scheduled workloads.
