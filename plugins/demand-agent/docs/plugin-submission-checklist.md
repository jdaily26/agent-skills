# Plugin submission checklist

- Deploy the MCP endpoint on stable HTTPS and replace all example domains.
- Publish accurate privacy, terms, support, and developer-contact pages.
- Configure and verify the complete OAuth flow with a production test account.
- Confirm tool names, descriptions, annotations, and response schemas in developer mode.
- Verify list, detail, onboarding, empty, loading, error, compact, expanded, mobile, desktop, light, and dark UI states.
- Verify Reddit and public-web provider terms, quotas, attribution, deletion, and retention behavior.
- Apply the Supabase migration and run real database tenant-isolation tests.
- Configure Stripe webhook signing, plans, usage limits, and downgrade behavior.
- Exercise scheduled monitors, partial provider failure, rate limits, and cost alerts.
- Replace the placeholder privacy documentation link returned by OAuth metadata.
- Prepare screenshots and concise test prompts; submit only after all placeholder and credential-gated items are cleared.

Current status: local submission-ready scaffold, not deployed and not ready to submit until the external configuration above is complete.
