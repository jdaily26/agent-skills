# Dataset preparation

Read when curating, generating or reviewing data. Select the schema for the actual task: images/captions, conversations, preference pairs, labeled examples, clips or audio. Verify the trainer's current format instead of assuming every fine-tune uses image/text pairs.

## Character pilot

For an authorized character identity LoRA, 40 curated training images plus 8 independent evaluation images is a proposed first experiment, not an official minimum. A useful starting mix is 16 face, 12 upper-body and 12 full-body training images, spanning front, both profiles and three-quarter views. Adapt to the objective and available variety.

Keep identity consistent while varying controllable factors: clothes, background, light, pose and expression. Do not train identity exclusively in one outfit/on one black backdrop unless that coupling is intended. For an outfit/style task, deliberately change what is held constant. One image plus many crops is not many independent examples. Do not infer race, personality or private desires from appearances.

Maintain a manifest: path/hash, source, concept identifier, caption/label, modality, provenance/permissions, synthetic generator/version where applicable, parent reference/clip group, split and quality decision. Keep private provenance private and omit unnecessary personal identifiers.

## Synthetic data

For character images, use [Synthetic image prompts](synthetic-image-prompts.md). Forty carefully reviewed, consistent and varied photos can be more useful than 100 images with identity drift, artifacts or repetition. This is a curation principle, not a measured performance guarantee or a universal dataset size.

1. Establish canonical references and accepted identity/behavior. Resolve conflicting references before bulk generation.
2. Verify that source assets and the generating service permit intended downstream training/use. Synthetic output is not automatically unrestricted; voice availability does not imply permission to train on it.
3. Generate and inspect a small representative batch first. Use the original references rather than repeatedly conditioning on prior generations. Review likeness, anatomy and controllability before scaling. Existing user-approved references can anchor routine selection without approval on every file.
4. Generate diverse candidates. Reject identity drift, artifacts, wrong labels, near duplicates and unrequested explicit content. Adjacent video frames and duplicate files do not add independent coverage.
5. Caption actual evidence using a consistent unique trigger when appropriate, such as `subject_token`, and describe changeable factors.
6. Keep lineage groups together when splitting: original/crops, neighboring frames and near-duplicate generations. Sharing a canonical identity reference alone does not make independently composed images one duplicate group. Evaluation should use materially different compositions. Avoid repeatedly tuning on the final held-out test set.
7. Preserve originals, transforms and rejected candidates separately. Deliver a contact sheet or representative data/label samples, accepted counts and rejection reasons.

Entirely synthetic data can support a pilot but can reinforce the source generator's errors and limited variation. Synthetic evaluation does not prove real-world generalization. Expand the dataset to address measured failures instead of automatically increasing counts.

## Motion and voice

Start with stills when the base supplies adequate general motion and the objective is identity. A later pilot of 5–10 reviewed short clips is a hypothesis, not a universal requirement. Check temporal identity, feet, hands, clothing and motion. Use the trainer's supported lengths, fps, dimensions, audio rate/channels and caption pairing; validate converted files.

Voice requires a defined target, authorized sources and suitable transcripts/captions, with tests for pronunciation, similarity and expression. Document audio removal where appropriate to prevent unintended soundtrack learning. Still-image training does not establish distinctive voice or movement.

Before paid training verify decoding, dimensions/durations, labels, counts per concept, corrupt files, duplicates, split leakage and private-data exposure. Refresh relevant caches after changes. Report evaluation counts separately from training counts.
