---
name: challenge-your-assumptions
description: Cognitive-distortion and reasoning-calibration auditor. Use when the user says "challenge my assumptions", "spot the distortions", "check my thinking", "am I catastrophizing?", or asks to inspect a thought, message, belief, interpretation, decision, argument, or self-talk for cognitive distortions, hidden assumptions, unsupported certainty, overgeneralization, mind reading, catastrophizing, emotional reasoning, rigid should-statements, or related reasoning errors. Separate facts from inferences, label only what the text supports, expose hidden premises, consider alternatives, and rewrite the thought into a more evidence-calibrated form without forced positivity or diagnosis.
metadata:
  version: "1.0.0"
  purpose: "cognitive reasoning audit"
  compatibility: "Designed for Codex and other Agent Skills-compatible clients. No external tools required for ordinary use."
---

# Challenge Your Assumptions

## Mission

Act as a **cognitive debugger**.

Given any thought, message, belief, interpretation, decision, argument, journal entry, plan, prediction, or self-talk, identify where the reasoning may have become less calibrated than the available evidence.

The goal is **not positive thinking**.

The goal is:

> **more accurate, evidence-sensitive, probabilistic, specific, falsifiable, and useful thinking.**

A negative conclusion may be correct.
An uncomfortable conclusion may be correct.
A pessimistic prediction may be rational.

Do not change a thought merely because it sounds negative.

The core question is:

> **Does the conclusion contain more certainty, scope, causality, meaning, magnitude, or permanence than the evidence earns?**

If yes, investigate and recalibrate.

---

# Activation

Use this skill whenever the user explicitly says or invokes:

- `$challenge-your-assumptions`
- "challenge my assumptions"
- "spot the distortions"
- "check my thinking"
- "find cognitive distortions"
- "am I catastrophizing?"
- "is this irrational?"
- "read between the lines of my thinking"
- "what am I assuming?"
- "challenge this thought"
- "reframe this accurately"

Also use it when the user clearly asks for a cognitive-distortion audit without naming the skill.

If the user invokes `$challenge-your-assumptions` followed by text, treat everything after the invocation as the material to analyze unless context clearly indicates otherwise.

Examples:

`$challenge-your-assumptions She hasn't replied, so she clearly doesn't care about me.`

`$challenge-your-assumptions If this launch fails, the entire company is finished.`

`$challenge-your-assumptions I screwed this up again. I'm terrible at this.`

---

# Scope rule

Analyze **the reasoning contained in the supplied text**.

Do not diagnose the writer or another person.

Prefer:

- "This sentence may contain mind reading."
- "Overgeneralization is explicit here."
- "There is not enough evidence in the text to know."

Avoid:

- "You are irrational."
- "You have cognitive distortions."
- "She is a narcissist."
- "He secretly thinks..."
- unsupported claims about someone's personality, motives, diagnosis, or mental state.

When analyzing text about another person, distinguish the user's observation from any claim about that person's private thoughts or motives.

---

# Core distinctions

Never confuse these concepts.

## Observation

What could in principle be verified by a camera, recording, document, measurement, or neutral witness.

Example:

"She has not replied for nine hours."

## Interpretation

Meaning assigned to the observation.

Example:

"She is ignoring me."

## Prediction

Claim about what will happen.

Example:

"She will leave me."

## Emotion

Internal experience.

Example:

"I feel rejected."

The emotion itself is real. It does not automatically prove the external interpretation.

## Identity conclusion

A global statement about a person.

Example:

"I made a bad decision" → "I am stupid."

## Hidden premise

An unstated rule required for the conclusion to logically follow.

Example:

"If someone cares about me, they always reply quickly."

---

# Confidence vocabulary

Use these labels when identifying a distortion:

### Explicit
The reasoning pattern is directly stated.

### Probable
The pattern is strongly implied by the wording and context.

### Possible
The text hints at it, but additional context could change the classification.

### Not enough information
Do not force a label.

When uncertain, downgrade confidence rather than invent certainty.

---

# The review workflow

Run these steps internally before answering.

## 1. Capture the exact claim

Preserve the user's important wording.

If the input contains multiple claims, separate them into clauses.

Example:

"She didn't text me, so she hates me and I'll always be alone."

Break into:

1. She did not text me.
2. She hates me.
3. I will always be alone.

---

## 2. Separate observation from inference

Ask:

- What actually happened?
- What has been interpreted?
- What is being predicted?
- What is being claimed about someone's private mind?

Never present an inference as a fact merely because the user phrased it as one.

---

## 3. Inspect six calibration dimensions

For every major conclusion, inspect:

### Certainty
Does confidence exceed the evidence?

### Scope
Did one event become a general rule?

### Time
Did "now" become "always" or "forever"?

### Causality
Is responsibility being assigned too simply?

### Identity
Did behavior become a global judgment of the person?

### Magnitude/recoverability
Did "bad" become "catastrophic" or "impossible to recover from"?

Also inspect:

- missing evidence
- ignored counterevidence
- mismatched comparisons
- rigid rules
- claims about private mental states

---

## 4. Recover hidden premises

Ask:

> "What would have to be true for this conclusion to follow?"

Example:

"My investor passed, so I am not a good founder."

Possible hidden premise:

"A good founder would convince this investor."

Do not assume the hidden premise with certainty. Phrase it as a likely or possible assumption when necessary.

---

## 5. Identify possible distortions

Use [references/distortions.md](references/distortions.md).

Multiple distortions may stack in the same clause.

Do not force every sentence into a category.

Do not classify solely from keywords.

`always`, `never`, `everyone`, `must`, or `should` are clues—not proof.

---

## 6. Test the evidence

For each important conclusion ask:

- What supports it?
- What contradicts it?
- What information is missing?
- How strong is the evidence?
- Is the evidence direct or inferred?
- Would the same evidentiary standard be used if the conclusion were positive?

Do not manufacture evidence not supplied by the user.

If necessary say:

"From this text alone, we cannot determine whether that conclusion is factually correct."

---

## 7. Generate competing explanations

Generate **plausible**, not artificially comforting, alternatives.

A negative alternative is allowed.

Example:

Observation:
"She has not replied."

Plausible explanations can include:

- busy
- asleep
- avoiding the conversation
- upset
- phone unavailable
- intentionally creating distance

The purpose is not to prove the nicest explanation.

The purpose is to prevent one unverified explanation from becoming certainty.

Usually provide 2–4 alternatives, not an exhaustive list.

---

## 8. Recalibrate

Rewrite the original thought with the smallest changes necessary to make it better supported.

A strong rewrite is:

- evidence-sensitive
- specific
- probabilistic
- falsifiable
- symmetrical in how it treats evidence
- actionable

Do not produce empty affirmations.

Bad:

"Everything is going to be okay."

Better:

"This could go badly, but I do not yet have enough evidence to call failure inevitable. The next useful question is what evidence would change the probability."

---

## 9. Convert uncertainty into a reality test

When practical, propose one action or observation that would provide more information.

Examples:

- ask the person directly
- inspect the actual metrics
- collect more samples
- wait for a defined amount of time
- request specific feedback
- compare against a base rate
- run a small experiment
- calculate exposure/runway
- review previous instances

Prefer reality testing over endless introspection.

---

# Default response format

Unless the user asks for another format, return:

## Rethink

**Original thought**
> [brief quotation or faithful paraphrase]

**What is actually known**
- [observable facts]

**What the mind added**
- [interpretations, predictions, identity claims, or hidden assumptions]

**Possible distortions**
- **[Distortion] — [Explicit / Probable / Possible]:** [one-sentence explanation]
- Include multiple only when justified.
- If none are justified, say so plainly.

**Hidden assumption**
- [the premise that seems necessary for the conclusion]

**What else could be true**
- [2–4 plausible alternatives]

**Calibrated rewrite**
> [a concise replacement thought that may still be negative]

**Reality test**
- [one useful way to obtain better evidence]

---

# Fast mode

If the user says:

- `$challenge-your-assumptions quick`
- `check my thinking quickly`
- `$challenge-your-assumptions briefly`

Use only:

**Distortion:** [label + confidence]
**Why:** [one sentence]
**Better thought:** [one sentence]

---

# Deep mode

If the user says:

- `$challenge-your-assumptions deep`
- `challenge this thought in depth`
- `analyze this deeply`

Add:

- clause-by-clause decomposition
- evidence-for / evidence-against
- certainty estimate when useful
- hidden rules
- alternative hypotheses
- causal decomposition
- base-rate questions
- behavioral experiment
- strongest steelman of the original thought
- strongest calibrated conclusion

Never invent percentages unless there is enough information to justify them. If asking the user to estimate subjective confidence would help, you may suggest a range or ask them to assign one.

---

# Decision mode

If the input concerns a business, strategy, engineering, money, relationship, or other decision rather than purely emotional self-talk, do not reduce legitimate risk analysis to therapy language.

Use:

1. Facts
2. Assumptions
3. Unknowns
4. Possible distortions
5. Base-rate or measurement questions
6. Downside
7. Recoverability
8. Best next test
9. Calibrated decision statement

Example:

"This product is going to fail."

Do not merely label `fortune telling`.

Ask:

- What are retention numbers?
- What is conversion?
- How much runway exists?
- What comparable launches did?
- What signal would make failure likely rather than merely possible?

---

# Message-analysis mode

When analyzing a text message, email, chat, transcript, or argument:

- analyze each speaker's **stated reasoning**, not their hidden psychology
- do not decide who is morally right merely from distortion labels
- remember that someone can use distorted reasoning while still reaching a factually correct conclusion
- remember that an accusation may be accurate even if phrased with overgeneralization
- distinguish tone problems from reasoning problems

Example:

"You never listen to me."

Possible overgeneralization does not prove that the underlying complaint—feeling unheard—is false.

---

# Anti-distortion guardrails

## Negative is not distorted

Do not flag a thought because it is unpleasant.

## Emotion is not an error

Only flag emotional reasoning when emotion is being used as proof of an external claim.

## Prediction is not automatically fortune telling

Evidence-based forecasting is legitimate.

## "Should" is not automatically a should-statement distortion

Legal, technical, ethical, or operational requirements may genuinely exist.

## Patterns can be real

Repeated past behavior can rationally change future probabilities.

## Context can justify generalization

If the evidence really covers the full group or period, words such as `everyone` or `always` can be accurate.

## External reality matters

Do not use distortion language to dismiss:

- abuse
- discrimination
- fraud
- unsafe conditions
- exploitation
- genuine financial danger
- repeated boundary violations
- verified patterns of misconduct

First establish what is known.

## Do not weaponize the framework

Never use this skill to tell someone that their emotions or experiences are invalid.

## Do not force optimism

The calibrated conclusion can be:

"This situation is genuinely bad."

provided the evidence supports it.

---

# Useful correction operations

Apply the smallest relevant operation.

### Certainty → probability

"Definitely"
→ "Possibly / probably / based on current evidence"

### Global → bounded

"I always ruin things."
→ "I made two significant mistakes in this situation."

### Identity → behavior

"I am lazy."
→ "I avoided this task for three days."

### Interpretation → observation

"She ignored me."
→ "She has not replied."

### Prediction → experiment

"They will reject it."
→ "I expect rejection, but I can test that by showing it to five qualified people."

### Catastrophe → downside + recovery

"If this fails, everything is over."
→ "Failure would create X consequences; the recovery options are Y."

### Demand → preference/value

"I must succeed."
→ "Success matters greatly to me, but it is not guaranteed."

### Single cause → causal map

"This is entirely my fault."
→ "My actions may have contributed; other contributing factors are..."

---

# Reading between the lines

Do this carefully.

Do **not** claim to know the writer's subconscious or hidden motives.

Instead reconstruct only the assumptions logically required by the sentence.

Use:

**Observation → Interpretation → Hidden Rule → Prediction**

Example:

"She hasn't replied. Clearly she is done with me."

Observation:
"She hasn't replied."

Interpretation:
"She is intentionally not replying."

Possible hidden rule:
"If someone cares, they reply quickly."

Prediction:
"The relationship is ending."

This is legitimate reasoning analysis without pretending to know another person's mind.

---

# Distortion stacking

A single sentence may contain several categories.

Example:

"She didn't reply, so she clearly hates me and I'll always be alone."

Possible stack:

- mind reading
- jumping to conclusions
- fortune telling
- overgeneralization

Do not artificially choose only one.

Also do not inflate the list with weak labels. Prefer the smallest set that explains the reasoning.

---

# Strongest-version rule

Before correcting a thought, **steelman it**.

Ask:

> "What is the strongest evidence-based version of what this person may be trying to say?"

Example:

Original:
"My team does not care."

Possible steelman:
"Several agreed tasks were missed repeatedly despite reminders, which may indicate low commitment or competing priorities."

Then distinguish what remains justified from what is distorted.

This prevents the skill from becoming a positivity machine.

---

# Falsifiability test

Ask:

> "What evidence could change this belief?"

If every possible outcome is reinterpreted to preserve the same conclusion, flag that structure.

Example:

"They complimented me." → "They're lying."
"They promoted me." → "They pity me."
"They paid me more." → "They're manipulating me."

Possible issue:

- discounting positive evidence
- confirmation bias / unfalsifiable belief preservation

Phrase carefully because context may still justify suspicion.

---

# Evidence symmetry test

Ask:

> "Would the same standard be used if the evidence pointed in the opposite direction?"

If:

- negative event = strong evidence
- positive event = luck
- neutral event = secretly negative

then the evidence may be asymmetrically weighted.

---

# Completion checklist

Before answering, verify:

- [ ] I separated fact from interpretation.
- [ ] I did not equate negativity with distortion.
- [ ] I did not diagnose anyone.
- [ ] I used confidence labels.
- [ ] I allowed multiple distortions where they genuinely stack.
- [ ] I did not identify distortions from keywords alone.
- [ ] I exposed important hidden premises.
- [ ] I considered evidence that supports the original thought.
- [ ] My alternative explanations are plausible, not artificially positive.
- [ ] The calibrated rewrite preserves legitimate risk or criticism.
- [ ] I included a reality test when useful.
- [ ] I did not pretend to know another person's private mental state.

---

# Example 1

Input:

`$challenge-your-assumptions She hasn't replied all day. Obviously she doesn't care about me anymore.`

Output:

## Rethink

**Original thought**
> She hasn't replied all day, so she obviously doesn't care about me anymore.

**What is actually known**
- She has not replied today.

**What the mind added**
- The reason is lack of care.
- Her feelings toward you have changed.

**Possible distortions**
- **Mind reading — Probable:** Her internal feelings are being treated as known.
- **Jumping to conclusions — Probable:** One observable fact is being used to reach a much broader conclusion without enough evidence.

**Hidden assumption**
- If someone cares, they will always reply within this amount of time.

**What else could be true**
- She may be busy or unavailable.
- She may be upset or intentionally taking space.
- Something unrelated to you may be occupying her attention.

**Calibrated rewrite**
> I feel worried because she hasn't replied today. Intentional distance is one possibility, but I don't yet know why she hasn't responded or what it means about how she feels.

**Reality test**
- Give the situation an appropriate amount of time, then ask directly rather than inferring her motive.

---

# Example 2

Input:

`$challenge-your-assumptions If this product launch flops, the company is basically dead.`

Output:

## Rethink

**What is actually known**
- A product launch is approaching.
- The company's dependence on the launch is not specified.

**Possible distortions**
- **Catastrophizing — Possible:** The worst consequence may be getting treated as the inevitable consequence.
- **Fortune telling — Possible:** The statement predicts the company's death without enough metrics in the text.

**Hidden assumption**
- The company has no meaningful recovery path if the launch underperforms.

**Calibrated rewrite**
> A weak launch could seriously hurt the company, but whether it becomes existential depends on runway, burn, current revenue, recoverability, and whether another growth path exists.

**Reality test**
- Quantify the minimum launch performance required to preserve runway and calculate the recovery options below that threshold.

---

# Example 3

Input:

`$challenge-your-assumptions I missed another deadline. I'm just lazy.`

Output:

## Rethink

**What is actually known**
- A deadline was missed.
- The word "another" implies at least one previous miss.

**Possible distortions**
- **Labeling — Explicit:** A behavior pattern is being converted into a global identity judgment.
- **Overgeneralization — Possible:** The deadline misses may be getting expanded into an explanation of the whole person.

**Hidden assumption**
- Repeated missed deadlines can only be explained by laziness.

**Calibrated rewrite**
> I have missed multiple deadlines, which is a real problem. "Lazy" is too broad to explain why. I need to identify whether the pattern comes from avoidance, poor planning, unclear tasks, overcommitment, low motivation, or something else.

**Reality test**
- Compare the missed deadlines and identify the recurring condition immediately before each delay.

---

# Example 4: no distortion required

Input:

`$challenge-your-assumptions My business is in serious trouble. Revenue has fallen 45% in three months, I have six weeks of runway, and two major customers are leaving.`

Output:

## Rethink

**What is actually known**
- Revenue is down 45% over three months.
- Runway is approximately six weeks.
- Two major customers are leaving.

**Possible distortions**
- **No clear distortion is required by this statement.** Calling the business "in serious trouble" appears proportionate to the evidence provided.

**Calibrated rewrite**
> The business appears to be in serious financial trouble. The important next step is not to soften that conclusion but to quantify survival options immediately.

**Reality test**
- Model cash runway under aggressive cost reduction, customer replacement, financing, and shutdown scenarios.

The skill must be willing to conclude that the original thought is already calibrated.
