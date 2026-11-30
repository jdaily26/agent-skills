---
name: clone-anyone
description: "Generate identity-consistent photo variations from an authorized reference image."
---

# Clone Anyone

Use this skill when the user gives you one reference photo and wants a batch of believable new photos of the same person.

Default deliverable:
- `20` new images
- one output folder beside the reference photo
- one contact sheet for quick review
- one manifest JSON with the prompts used

## Read First

Always read:
1. `references/prompt-banks.md`

Only load anything else if the task truly needs it.

## Required Inputs

- one reference photo path

Optional but useful:
- `subject` hint, for example `teen boy`, `young woman`, `man in his 20s`
- output count override
- bank override: `natural-diverse` or `evening-camera`
- any hard constraints such as `more evening`, `more candid`, `no smile`, `more phone-camera`, `indoors only`

If the user gives only the photo, proceed with:
- count = `20`
- bank = `natural-diverse`
- subject = `the same person`

## Core Rule

The reference photo is for identity only.

Every output must:
- preserve the same face
- preserve the same apparent age range as the reference
- preserve the same hairline and general facial structure
- avoid aging the person up or down unless the user explicitly asks

Do not drift into:
- generic AI face
- glamour-portrait polish
- studio beauty lighting unless explicitly requested
- perfect symmetry or poreless skin

## Generate and review
From this skill directory run `python3 scripts/generate_clone_batch.py --reference INPUT --out-dir OUTPUT` in a fresh output folder. Add --count, --subject, --constraints or --bank as needed. Read the resulting manifest. For each entry attach the ORIGINAL authorized image to the available reference-image editing tool and submit its prompt. Save the actual image under its assigned filename and update its status. Resume only missing or rejected edits. If no image tool is available, return the prompt manifest as preparation.

Inspect each result against the source for face, age, hairline, framing and plausible lighting. Redo failed edits within scope. Run `python3 scripts/contact_sheet.py OUTPUT` from the skill directory to assemble the review sheet with FFmpeg. Deliver accepted images, the manifest, contact sheet and actual count.
