# Synthetic character images: generation and curation

Read before generating a character identity dataset. These prompts are starting points, not guarantees of likeness. Adapt the images to the verified trainer's input requirements. For other tasks, preserve the curation principles but choose appropriate examples and labels.

## Decide what should stay constant

For identity training, hold the approved face, apparent adult age, body proportions and defining features consistent. Vary clothes, background, camera framing, pose, expression and lighting. Avoid binding the character to one outfit or a black background unless that is the requested target. For outfit or style training, change the invariants accordingly.

Choose a small set of mutually consistent, user-approved canonical references. Identify their roles: identity, outfit, pose or style. Resolve conflicting appearances before scaling. Do not invent ethnicity or personality labels from appearance.

## Start with a six-image pilot

Generate each image separately from the canonical references. Do not use a contact sheet as a training image or repeatedly use the previous generated face as the next identity reference. Chain generation can accumulate errors. Keep the prompt/settings and reference IDs for each candidate.

| Image | Framing and view | Expression or pose | Clothing, background and light |
| --- | --- | --- | --- |
| 1 | Face, front | Neutral, eyes toward camera | Plain top, gray studio, soft frontal light |
| 2 | Face, left three-quarter | Small closed-mouth smile | Different top, simple interior, side window light |
| 3 | Face, right profile | Relaxed mouth | Plain top, uncluttered outdoor setting, open shade |
| 4 | Upper body, right three-quarter | Looking toward camera, hands relaxed and visible | Casual shirt, neutral wall, diffuse daylight |
| 5 | Full body, front | Standing naturally, feet fully visible | Simple everyday outfit, plain studio, soft even light |
| 6 | Full body, left three-quarter | Mild weight shift, arms separated from torso | Different outfit, quiet interior, gentle side light |

Review the pilot against the original references before generating more. If identity or anatomy is inconsistent, refine the references or generation settings and retry the failing views. Do not scale a failing pilot or spend on training to compensate for obviously defective inputs.

For the first identity experiment, propose **40 accepted training images plus 8 held-out evaluation images**. Count accepted examples, not generation attempts. Forty good images can be preferable to 100 inconsistent ones; there is no benefit in keeping weak images merely to reach a quota.

Build the 40-image plan from 16 face, 12 upper-body and 12 full-body examples. Include front, left/right three-quarter and left/right profile views where identity remains readable. Distribute neutral expressions, small smiles and natural variation across framings. Spread several outfits, backgrounds and lighting conditions across different views rather than coupling each view to one outfit. Preserve normal skin texture and include useful everyday conditions, not only glamour portraits. Track coverage in the manifest; generate to fill gaps rather than making arbitrary variations.

Keep the 8 evaluation images independently composed, with unseen combinations of clothing, setting and pose. Keep crops, near duplicates and sibling edits of one composition in a single split. Sharing the same canonical identity reference is expected and is not by itself leakage. If selecting checkpoints with these evaluation images, reserve an additional untouched final test set when feasible; otherwise describe the result as validation, not an independent final test.

## Reusable generation prompt

Replace every bracketed field with a specific choice before sending. Attach the actual references using the generation tool's supported reference mechanism; mentioning a filename alone does not supply an image. Use one shot specification per image. This prompt describes an identity dataset, not a requirement to reproduce one clothing style.

```text
Create one photorealistic reference photograph of the same adult character shown in the attached canonical identity references.

Reference roles: [identify which supplied images establish identity; identify any separate outfit or pose references]. Use the identity references to preserve the character's face shape, eye shape and spacing, nose, lips, jawline, skin tone, apparent adult age, hair color and established body proportions. Preserve distinctive visible features. A pose or clothing reference must not replace the character's identity.

For this image only:
Framing: [face / upper body / full body].
View: [front / character's left three-quarter / character's right profile / other specific view].
Pose and gaze: [one natural pose and clear gaze direction].
Expression: [neutral / small closed-mouth smile / another restrained expression].
Clothing: [specific outfit appropriate to the requested character].
Hair arrangement: [specific arrangement consistent with the canonical hair].
Setting: [simple, believable background].
Lighting: [naturalistic direction, softness and source].

Render realistic skin texture, natural facial asymmetry and believable anatomy. Keep the face in focus and recognizably the same person. Use natural photographic perspective without wide-angle distortion or beauty-filter smoothing. Maintain realistic hands and limbs. For full-body framing, include the entire head and both feet with comfortable margins; keep hands readable and avoid accidental limb overlaps. For a close-up, keep the full face inside the frame.

Produce a single clean photograph, not a collage, character sheet or comparison panel. No captions, trigger words, watermarks, invented logos or checkerboard transparency pattern. Preserve any specifically requested garment branding. Do not introduce other people, unrequested props, nudity or a different character. The requested background should be part of the photograph.
```

Do not expect prompt text alone to control output resolution; set dimensions/aspect ratio through the tool when supported. Use the actual image-generation skill/tool instructions for edits and references. Where a provider has a separate negative-prompt field, place exclusions there only if supported; do not invent parameters.

## Accept, reject and caption

Inspect each candidate at useful size beside the canonical references; then inspect a contact sheet for patterns across the batch.

- **Identity:** same face, adult age presentation and established proportions across views. Reject a polished image of a different-looking person. Do not rely solely on an automated face-similarity score.
- **Anatomy and image quality:** plausible hands, eyes, teeth and limbs where visible; no melted jewelry, duplicated features, inconsistent seams or upscaling artifacts. Accept ordinary texture, not obvious generation defects.
- **Useful coverage:** reject near duplicates and repetitive crops. Select complementary views and conditions. Do not remove every difficult view merely because front-facing portraits look prettier.
- **Target fidelity:** the approved subject and intended features. Avoid accidental correlation of the identity with a logo, background or outfit. If the shot is usable but differs from the requested clothes or pose, caption what was actually produced; regenerate if the mismatch leaves a coverage gap. A wrong identity is a rejection, not a caption correction.
- **Provenance and splits:** record source references, generator/version, prompt/settings, synthetic status, duplicate family, quality decision and rejection reason. Keep accepted, rejected and held-out files separate; publish only authorized data.

Caption the accepted result after reviewing it. Follow the trainer's actual format; for caption-based identity LoRA training, use the same unique trigger consistently and describe variable visible elements. Do not copy a desired prompt into a caption without checking the result. Do not add invisible personality, emotion or demographic assumptions.

Example caption, only if it matches the rendered image:

```text
subject_token, profile view in open shade, wearing a rain jacket against a plain wall.
```

Deliver the accepted counts by framing/view, a review contact sheet, manifest and captions before training. State remaining coverage gaps and synthetic-data limitations. Add more data in response to measured failures; do not promise that reaching 40 images guarantees a good model. Synthetic-only evaluation measures consistency within that source distribution and does not establish real-world likeness or generalization.
