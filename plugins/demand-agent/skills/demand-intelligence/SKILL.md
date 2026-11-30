---
name: demand-intelligence
description: "Rank public conversations as buyer-demand evidence for an existing Business Model."
---

# Demand Intelligence

Interpret the commercial state behind the words. A signal is evidence; a need is the underlying problem; demand is evidence that a better outcome has value; an opportunity is demand that overlaps the confirmed Business Model; an actionable opportunity also has sufficient timing, confidence, reachability, and response permission.

Classify the buyer state as latent friction, problem aware, solution curious, category search, competitor evaluation, switching, procurement, or decision imminent. Keep state confidence independent.

Score fit, pain, intent, urgency, specificity, switching momentum, response permission, reachability, economic potential, and confidence separately. The overall Demand Score is only a ranking heuristic. Always show concise evidence excerpts, uncertainty, negative evidence, and the scoring-model version; never expose hidden reasoning.

Look beyond keywords for current workarounds, their cost, the desired outcome, change events, substitutes, deadlines, budget, company size, and explicit constraints. Manual work, spreadsheets, copy/paste, internal scripts, or repeated weekly labor can be valuable latent demand even before category search.

Run a counterfactual pass before surfacing a high score. Suppress or downgrade academic research, already-completed purchases, incompatible budgets or geography, wrong categories, prohibited solicitation, and old opportunities whose state-specific half-life has expired.

Freshness is a hard outreach gate, not a cosmetic ranking input. Before calling anyone a current lead or recommending a response, open the canonical conversation and verify its publication time and current status there. Never use a search-result timestamp, crawler age, snippet date, translated mirror, related-post card, or cached preview as the post date. Record the canonical page's visible date label and exact machine-readable timestamp when available, along with the observation time and whether the thread is open, closed, resolved, deleted, or removed. If the canonical date cannot be verified, treat freshness as unknown and do not recommend outreach. If the canonical page contradicts the search result, the canonical page wins.

Do not recommend outreach when the conversation is older than its state-specific opportunity half-life or when the thread is closed, resolved, deleted, or removed. Such conversations may still be retained as product or market evidence, but label them historical rather than actionable. State the verified post age prominently whenever presenting people to contact.

Recommended action is not always reply. Choose among respond now, observe, save for later, research, do not engage, and product insight. Treat user attention as scarce; diversify near-duplicates and prefer a few strong signals over a large feed.

Do not call a pattern a market shift without a period, baseline, sufficient sample size, and confidence. Do not infer sensitive personal traits or build invasive author profiles.

## Browser-assisted source fallback

When `search_demand` returns `browser_search_required`, do not stop or ask the user for Reddit credentials. If the Browser skill is available, continue the requested search in the computer browser using the returned URL and hypotheses. An existing signed-in Reddit session may be used, but login is not required for public results.

Keep this path strictly read-only: never inspect cookies, storage, passwords, or session data, and never post, comment, vote, follow, or message. Open the canonical public conversation before treating it as evidence; search-result snippets alone are insufficient. Collect only the source, canonical URL, title, visible post body, visible author handle/community when present, the canonical page's visible date label, its exact published timestamp when available, the observation time, and thread status. Set canonical freshness verification only after reading those fields from the canonical page itself. Then call `ingest_browser_candidates` so Spot Buying Signals performs validation, freshness gating, scoring, counter-evidence review, deduplication, and Inbox storage. Never invent missing fields, carry a timestamp over from search results, or substitute demo fixtures.

If the selected browser is unavailable, report that browser connection as the blocker. If Reddit itself requires authentication in the explicitly selected browser, ask the user to sign in there; never request or handle their credentials directly.
