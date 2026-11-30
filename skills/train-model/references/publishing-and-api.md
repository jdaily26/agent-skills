# Publish and serve

Read for Hugging Face releases, APIs or app/bot integration.

## Publishing weights

A repository stores files. An adapter needs a compatible base and loader; it is not a standalone service. Usually publish the adapter and reference the authorized upstream base instead of copying it. Verify exact license/derivative/territorial conditions and source permissions. An uploader's permissive label cannot establish upstream rights.

Prepare weights in the actual supported format, README/model card, required LICENSE/NOTICE files, reproducible configuration and selected examples. Exclude private datasets, secrets, private paths and sensitive logs. Publicly released weights can be downloaded; deletion cannot recall copies.

The card should identify task, base/revision, format/quantization, tested loader/version, trigger if applicable, load instructions, measured settings, data provenance/synthetic proportion, preprocessing/training configuration, evaluation, limitations and applicable license. Label generated examples. Do not claim voice identity from still-only training or physical physical capabilities from a generated video.

If public release is not authorized, stage locally or use an authorized private destination. If already explicitly requested and scoped, publish without redundant approval. Resolve account/organization/name if unknown. Update the intended repository rather than creating duplicates.

Use UI or authenticated CLI/API, then verify remote visibility, revision, hashes/sizes and rendered card/examples. Test the documented loading path. Report any missing runtime validation; a successful upload does not establish inference capability.

## API deployment

- A Gradio GPU Space can provide a browser demo and exposed functions. Verify schema, runtime/GPU, auth, privacy, quotas and queues.
- A dedicated endpoint/custom container or another GPU host can serve a controlled deployment. Verify actual model and adapter-loader compatibility before promising support.
- An existing provider may load an adapter if documented; accepting a reference image does not prove custom-LoRA support.

Package a proven loader with base, required encoders/VAEs and selected adapter. Pin revisions and cache models at startup rather than transferring weights per request. Document external preprocessing services and their cost/privacy dependencies.

For slow/video jobs implement a bounded asynchronous queue: submit → job ID → status → result. Define concurrency, timeout, error handling, cancellation if supported and output storage/expiry. A callable API is not automatically real-time streaming; measure latency first.

Keep credentials server-side. Configure authentication, user limits, total spending controls, input/output bounds and handling required by the model/provider. Verify cold starts, shutdown behavior and residual costs. Keep private weights private; do not change visibility just to fix authentication.

Verify a real request with the selected adapter, decoded output, authentication failure, job completion and output retrieval. Record endpoint/schema, artifact and measured latency without secrets. A 200 response, ready badge or placeholder sample is insufficient.

## App/bot integration

Inspect and reuse the requested project's backend, authentication, queue and storage. Client → application backend → authenticated model service. Expose useful creative controls rather than tensors/training settings by default. Verify the real signed-in journey from input through progress to playable/viewable output and failure handling.

Keep weights published, service live, app connected and production deployed as separate states. Model publication does not authorize deployment of unrelated app changes.

## Current documentation starting points

Refresh at execution time; support, pricing and quotas change:
- https://huggingface.co/docs/hub/models-uploading
- https://huggingface.co/docs/hub/spaces-api-endpoints
- https://huggingface.co/docs/hub/spaces-gpus
- https://huggingface.co/docs/inference-endpoints/guides/custom_container
- https://huggingface.co/docs/inference-providers/index
