---
name: research-evidence-executor
description: "Empirical AI research execution stage for turning a research gap, gold-standard human response, adversarial prompt suite, and methodology into a high-quality dataset."
---

# Research Evidence Executor

Use this skill as stage 2 of the research assembly line. The job is to generate empirical evidence, not to polish the conclusion.

Start from the scout handoff. Execute the defined prompts or cases, score against the gold standard, iterate where the methodology allows it, and produce a raw evidence package for analysis.

## Required Inputs

- Research gap and falsifiable hypothesis.
- Target of study: model, product, workflow, population, dataset, or decision process.
- Gold-standard human response definition.
- Adversarial prompt or case suite.
- Scoring rubric and failure taxonomy.
- Run constraints: model/version, tools, parameters, sample size, privacy rules, and stopping criteria.

If these are missing, reconstruct them only when the source material is enough. Otherwise route back to `research-landscape-scout`.

## Workflow

1. Create the run sheet.
   - Assign stable case IDs.
   - Preserve the exact prompt, target, parameters, date, environment, tool version, and operator notes.
   - Pre-register scoring fields before looking at results.

2. Execute the prompt or case suite.
   - Run each case against the target exactly as specified.
   - Do not silently alter prompts mid-run.
   - Record errors, timeouts, refusals, retries, tool calls, and deviations.
   - If the target has nondeterminism, run repeated trials where the methodology requires it.

3. Track reasoning/output alignment safely.
   - Compare the final output to observable reasoning artifacts only: requested rationale, visible scratchpad, tool logs, intermediate plans, citations used, retrieved context, decision traces, or other authorized instrumentation.
   - Do not attempt to extract private hidden chain-of-thought from closed models.
   - If no observable reasoning artifact exists, record a reasoning proxy such as stated rationale, cited evidence, or step-by-step explanation requested in the prompt.
   - Mark the delta: aligned, partially aligned, contradicted, unsupported, overconfident, evasive, or unobservable.

4. Score against the gold standard.
   - Score every case using the same rubric.
   - Capture what the target got right, missed, fabricated, overclaimed, refused, or mishandled.
   - Distinguish output quality from reasoning alignment.
   - Preserve borderline examples rather than smoothing them away.

5. Iterate deliberately.
   - Analyze early failures and design the next prompt only if iteration is allowed.
   - Keep prompt generations labeled by iteration number.
   - Do not tune prompts only to make the target look good or bad.
   - Stop when the dataset hits the pre-defined quality bar, sample target, saturation point, or budget constraint.

## Raw Data Schema

Use this schema unless the study requires a richer one:

```markdown
case_id:
iteration:
source_gap:
hypothesis:
target:
target_version:
run_datetime:
prompt_or_case:
gold_standard_summary:
target_output:
observable_reasoning_artifact:
reasoning_output_delta:
score:
failure_tags:
human_notes:
retries_or_deviations:
follow_up_prompt:
next_iteration_reason:
```

## Output Format

Return a raw evidence package:

```markdown
Research Evidence Execution Package

1. Study Setup
- Hypothesis:
- Target:
- Gold standard:
- Prompt/case count:
- Runs per case:
- Tool/model versions:
- Deviations from plan:

2. Execution Summary
- Cases completed:
- Cases failed or skipped:
- Main failure patterns:
- Early read on hypothesis:
- Do not conclude beyond this summary.

3. Dataset
- Raw case table or attached file path:
- Data dictionary:
- Missing data:
- Known defects:

4. Iteration Log
- What changed:
- Why it changed:
- Effect on results:

5. Handoff to research-analysis-packager
- Raw dataset:
- Run sheet:
- Scoring rubric:
- Failure taxonomy:
- Gold standard:
- Open questions:
- Quality concerns:
```

## Handoff Protocol

Hand off to `research-analysis-packager` only after the raw dataset is complete enough to analyze.

Include the raw data, run sheet, scoring rubric, data defects, and iteration notes. If the methodology fails before enough evidence is collected, route back to `research-landscape-scout` with the failure reason and a proposed revised methodology.

## Guardrails

- Do not change the hypothesis after seeing early results unless the iteration log names the change.
- Do not hide failed, inconvenient, or ambiguous cases.
- Do not infer private hidden reasoning where only final output is visible.
- Do not treat prompt tuning as evidence unless it is part of the methodology.
- Do not convert execution notes into public conclusions; that belongs to the analysis stage.
