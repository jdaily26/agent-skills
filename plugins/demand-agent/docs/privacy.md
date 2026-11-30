# Privacy and data handling draft

Spot Buying Signals stores the Business Model a user provides, public-source conversation excerpts and URLs, opportunity classifications, monitors, usage, subscription state, and user-controlled workflow status. It does not need private social-media sessions, does not auto-post, and should not infer sensitive personal traits.

Production operators must define retention and deletion periods, provider-specific attribution rules, a support contact, subprocessors, regional handling, and a user-access/deletion process. Secrets and service-role credentials stay server-side. Logs redact authorization and cookie headers. This file is implementation guidance, not a published privacy policy or legal advice.

Browser-assisted retrieval is read-only. The browser session remains on the user's device; Spot Buying Signals receives only explicitly submitted public conversation fields and canonical URLs. It must not receive cookies, local/session storage, passwords, private messages, or other account data, and it must not use the fallback to post, comment, vote, follow, or message.
