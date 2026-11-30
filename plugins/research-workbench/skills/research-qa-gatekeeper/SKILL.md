---
name: research-qa-gatekeeper
description: Final research quality assurance gatekeeper for deciding whether an analysis is complete or must continue. Use after adversarial-research-reviewer when the user provides the latest analysis, prior iteration, critique, revision notes, or supporting dataset and needs a STOP or CONTINUE command based on whether the core logic is stable, evidence is strong enough, vulnerabilities are resolved, and further improvements are negligible. Routes CONTINUE back to research-analysis-packager.
---

# Research QA Gatekeeper

Use this skill as stage 5 of the research assembly line. The job is to decide whether the research is truly ready for final drafting.

Be conservative. A STOP command means the work is not just done, but rigorous enough to draft publicly.

## Inputs

- Latest analysis package.
- Latest adversarial critique.
- Previous analysis iteration, if available.
- Revision log or response to critique.
- Supporting dataset or claims-to-evidence matrix.

If there is no critique, route to `adversarial-research-reviewer` first.

## Decision Protocol

1. Compare the last two iterations.
   - Identify what changed in claims, evidence, logic, examples, limitations, and wording.
   - Decide whether the changes resolved the critique or only cosmetically softened it.
   - Note whether the remaining delta is material.

2. Test the STOP criteria.
   - Core logic is stable across iterations.
   - Major critique points are resolved or explicitly bounded.
   - Evidence supports each conclusion at the claimed strength.
   - Alternative explanations are addressed honestly.
   - Selection limits and generalizability limits are visible.
   - Further revisions would be marginal rather than substantive.

3. Test the CONTINUE criteria.
   - Any blocker or major critique remains unresolved.
   - Causal language exceeds the design.
   - Weak sample or selection bias still drives a core claim.
   - Alternative explanations could plausibly overturn the conclusion.
   - The analysis lacks a claims-to-evidence trail.
   - New data is needed to answer the main question.

4. Decide the route.
   - If the problem is analysis, language, classification, or documentation, send CONTINUE to `research-analysis-packager`.
   - If the problem is missing empirical evidence, instruct the analysis agent to request a targeted return to `research-evidence-executor`.
   - If the methodology itself cannot answer the question, instruct a return to `research-landscape-scout`.

## Output Format

The first line must be the command:

```text
STOP
```

or

```text
CONTINUE
```

Then return:

```markdown
Research QA Gatekeeping Decision

Command: STOP or CONTINUE

1. Decision Summary
- Why this command:
- Confidence:
- Final drafting readiness:

2. Delta From Previous Iteration
- Core logic delta:
- Evidence delta:
- Claim-language delta:
- Remaining critique delta:

3. Rigor Checklist
- Logic stability:
- Evidence strength:
- Alternative explanations:
- Selection bias:
- Statistical/sample limits:
- Public-review risk:

4. If STOP
- Certified scope:
- Claims allowed:
- Claims not allowed:
- Final drafting instructions:

5. If CONTINUE
- Send back to:
- Required fixes:
- Evidence needed:
- Claims to narrow:
- Next reviewer question:
```

## Handoff Protocol

For STOP, hand off to the final drafting skill or writer with the certified scope and the claims that are allowed.

For CONTINUE, hand off to `research-analysis-packager` with a short fix list. The analysis agent may pull in `research-evidence-executor` only if the QA decision says more data is required.

## Guardrails

- Do not issue STOP because the work is polished.
- Do not issue STOP if a central claim still relies on weak evidence.
- Do not issue CONTINUE for minor wording preferences after the logic and evidence are stable.
- Do not move the goalposts after the critique is resolved.
- Be explicit about what public claims are certified and what claims remain off-limits.
