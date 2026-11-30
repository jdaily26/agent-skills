# Run a Research Study Project Contract

Read this reference when starting or resuming an end-to-end project, auditing project integrity, or preparing a public deliverable.

## Canonical Project Artifacts

Store project artifacts under `Research/<project-slug>/` unless the user provides another location:

```text
orchestration-log.md
01-question.md
02-landscape-and-methodology.md
03-raw-evidence/
04-analysis.md
05-adversarial-review.md
06-qa-decision.md
07-publication-package/
```

Do not create empty placeholder artifacts. Add an artifact only when its stage begins or an upstream artifact is supplied by the user.

The orchestration log is the recovery source of truth. It records the current cursor, artifact paths, timestamps, material deviations, handoffs, rework routes, QA decisions, and public-release status. A conversation summary is not a substitute for the log.

## Provenance Standard

For every material source or empirical record, preserve enough information for another reviewer to locate or reproduce it:

- Stable source identifier or URL, title, publisher or author, and publication date when available.
- Retrieval date for changing web sources.
- Exact target, version, parameters, prompt or case, and run time for empirical execution.
- Clear labels for primary source, secondary context, raw observation, analysis, inference, and speculation.
- A reason for every exclusion or correction. Never overwrite the raw record.

If a source is unavailable, paywalled, deleted, or only visible through a summary, record that limitation. Do not cite a search-result snippet as if the underlying work was reviewed.

## Evidence Grades

Use the weakest grade that accurately describes the claim's support:

- **A — strong:** Direct, reproducible evidence with appropriate controls or multiple converging high-quality sources.
- **B — moderate:** Credible evidence with meaningful limitations that do not overturn the directional conclusion.
- **C — directional:** Suggestive pattern, limited sample, incomplete controls, or material alternative explanations.
- **D — anecdotal:** Isolated case, testimony, illustrative example, or unverified report.
- **U — unsupported:** No adequate evidence in the current project.

Evidence grade and claim strength must match. A polished explanation does not raise the grade.

## Change Control

After evidence collection begins, record changes to the question, hypothesis, sample, target, rubric, exclusion rules, or stopping condition before using the changed design. Label exploratory findings as exploratory. Do not retrofit them as preregistered results.

When a stage discovers that its inputs cannot answer the question, route backward. Do not solve a design failure with softer prose alone.

## Completion Boundary

Run a Research Study research is complete only when:

1. The QA gate has issued `STOP` with certified claims and claims off-limits.
2. Publication strategy has packaged the work without expanding the certified claim scope.
3. Any material claim or evidence-framing changes introduced during publication have received final QA review.
4. The orchestration log identifies the final artifacts and public-release status.

Research completion does not authorize publication. Submission, posting, uploading, emailing, payment, license selection, or author-order changes require explicit user approval at the relevant step.
