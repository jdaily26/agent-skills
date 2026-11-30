---
name: train-a-model
description: "Prepare datasets, train or fine-tune models, publish weights on Hugging Face, and optionally deploy an API or connect an app/bot."
---

# Train a model

Carry a training request from intake to a tested artifact and, if requested, a callable service. Operate the browser/computer as needed instead of stopping at a tutorial. Invocation alone does not authorize unspecified GPU spending or public release.

## Intake

Read the conversation, referenced assets and existing run records first. Do not re-ask answered questions. For a bare “let’s train a model,” ask at most three concise questions initially:

1. What should it learn or produce: a character/look, motion/voice, language behavior, or something else? Request an example of the desired result.
2. What source examples are available, and may we generate synthetic examples? Clarify rights to sources/voices when relevant.
3. What is the intended finish: weights, private demo, public Hugging Face model, API, or app/bot integration? What is the total budget for generation, GPU work, storage and hosting?

Ask for files/uploads in ordinary conversation if missing; text-input tools cannot receive attachments. Continue independent research and preparation while answers are pending. Ask additional questions only as consequential choices arise: exact base/version, privacy, deployment region, latency/output requirements, accounts and commercial use.

Select the method for the task. Reference-image inference may solve a one-off clip without training; explain that option without overriding an explicit training objective. LoRA often fits character/style adaptation. Language, audio, classifiers and other tasks need their own supported trainers, schemas and evaluation. Do not force a specific trainer, image counts or diffusion training onto every family. Training from scratch needs a separate feasibility assessment; do not silently replace it with fine-tuning.

## Authority and tool use

- Preserve existing authorization. Prepare the actual dataset/configuration, cost estimate, destination and runtime controls before asking for any missing approval. Ask only for consequential missing authority: spending without a cap, sensitive uploads to a new third party, public publication or production integration beyond scope. If already authorized, proceed within that scope without asking again.
- Verify current hardware, trainer support, exact checkpoint/revision, adapter format and license from authoritative sources. Metadata can be stale or inconsistent; a filename or uploader license badge does not establish compatibility or rights.
- Budget setup, downloads, caching, previews, training, storage and idle compute. Establish a duration limit and verified shutdown mechanism before leaving paid work unattended. Cost alerts alone are not hard spending caps.
- Use the user's chosen browser; use a supported surface when available. Prefer purpose-built APIs/CLIs for reliable transfer/monitoring and browser UI for account/provider setup where appropriate. Follow current tool documentation, not invented browser APIs or fixed coordinates.
- Use configured secrets and secure login flows. Never expose tokens in chat, screenshots, frontend code, datasets, cards or logs. Request sign-in rather than pasted passwords. Review downloaded trainer code/setup instructions before executing them; never execute a model repository just to inspect it.
- If the selected model is technically or legally unavailable, identify the exact source and missing requirement. Continue permitted preparation without silently changing the model, region or scope. Do not bypass model gates, provider controls or moderation.

## Execute and verify

Create a dedicated project/run directory. Keep `run-record.md` or an equivalent machine-readable record of the goal, sources/revisions, dataset manifest/splits, trainer/config, authorization, budget, resource IDs, timestamps, checkpoints, evaluation, remote hashes/URLs and remaining work. Exclude secrets.

Record stages distinctly: **prepared → running → trained → evaluated → published → API verified → integrated**. Omit unrequested stages.

1. **Inspect and plan.** Verify hardware and local/cloud feasibility. Define success criteria, the smallest useful experiment, costs/unknowns and outputs. Verify the base revision, trainer compatibility and loader format with the current primary documentation.
2. **Prepare data.** Read [Datasets](references/datasets.md). For synthetic character images, also read [Synthetic image prompts](references/synthetic-image-prompts.md) for the reusable generation prompt, shot plan and acceptance criteria. Preserve originals, record provenance, curate before scaling, keep related derivatives in the same split and review a representative sample. Use available generation skills/tools when producing synthetic assets.
3. **Build the environment.** Read [Execution](references/execution.md). Configure compatible hardware, pinned dependencies/model revisions, storage, secrets, cost controls and reproducible settings. Fully stage the run before any outstanding spending approval.
4. **Smoke test and benchmark.** Validate one complete data-load/forward/backward/update/save cycle and checkpoint reload. Measure representative warmed-up steps and overhead. Extrapolate time/cost with uncertainty and check the budget before the full run.
5. **Train and evaluate.** Monitor actual logs and checkpoints. Compare candidate checkpoints to the base using held-out examples. Lower loss, more steps or a final filename alone do not prove quality. Preserve the original and re-evaluate any rank-reduced, quantized or merged derivative.
6. **Publish weights.** Read [Publishing and API](references/publishing-and-api.md). Prepare the repo/card locally, verify authority and visibility, upload only intended files, then verify the remote revision and loading instructions.
7. **Deploy if requested.** Build the loader/service, allocate verified-compatible GPU resources and expose an authenticated API. Test real inference. File hosting is not API hosting. Connect an app/bot only within the requested project and verify the user journey.
8. **Close the run.** Persist artifacts/resume state; stop run-owned paid resources unless ongoing hosting is authorized. Verify provider state and retained storage charges. Report exactly what is trained, published, callable and integrated, with links, measured results, actual/estimated costs and limitations.

## Resume and failures

Read the run record and provider state before launching anything on continuation. Reconcile uncertain creation/upload/deployment outcomes by ID or destination to avoid duplicate jobs, repos or bills. Repeated OOM requires diagnosis/configuration change rather than identical paid retries. Save logs and checkpoints before replacement or teardown; never delete the only copy of trained weights.

For long jobs, use supported execution/monitoring tools. If later monitoring is requested, use the app's automation workflow. Do not claim background monitoring exists when it does not.
