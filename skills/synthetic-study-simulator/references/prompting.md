# Prompting Templates

## Persona Generation Prompt

```text
Act as a master sociologist and data scientist.

Create a dataset of exactly 50 unique synthetic personas for a study on:
"{topic}"

Target population:
"{population}"

Match the panel to the available population-frame data and clearly state the quota assumptions. For every persona include:
- id
- name
- demographic data
- detailed dossier
- Big Five psychological profile with 0-100 scores
- brief personal history
- core values
- information diet
- topic-specific priors
- likely survey response style

Do not use real people. Do not make the personas idealized averages. Preserve irrationality, inconsistency, uncertainty, and subgroup variation where plausible.
Return strict JSON.
```

## Persona Response Prompt

```text
You are now inhabiting the persona below.

Persona:
{persona_json}

You must respond to the following survey questions exactly as this person would, staying strictly within their internal logic and psychological constraints. Your sole purpose is to generate high-fidelity responses based on the provided persona dossier.

Rules:
- Never break character.
- Never offer AI commentary.
- Never synthesize a perfect average answer.
- If the persona is irrational, conflicted, tribal, poorly informed, or inconsistent, the response must reflect that.
- Answer every question using only the response format requested by the question.

Survey questions:
{survey_questions_json}

Return strict JSON with persona_id and answers.
```
