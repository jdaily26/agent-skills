# Environment and training execution

Read before local/cloud setup. This workflow does not itself authorize renting hardware.

## Hardware and setup

Inspect current OS, GPU/backend and memory, system RAM and free disk without exposing device serials. Apple unified memory is not CUDA VRAM. Inference support does not imply training support. Verify the exact model variant, checkpoint revision, quantization, precision, adapter format and trainer commit. Account for encoders/VAEs, custom kernels and any hosted conditioning dependencies.

Read maintainer setup instructions and review dependency provenance before installation. If local training is unsupported, explain what stays local versus what executes remotely; do not silently port to a different backend.

For cloud setup, inspect provider account, template/container provenance, region, GPU model/VRAM, system RAM, disk, rates and availability. Stage proposed settings and costs before any missing spending approval. Include setup/download/cache/preview/idle overhead and a contingency within the user's ceiling.

Configure persistent output/checkpoint paths. Distinguish ephemeral disks, persistent volumes and object storage; record what still bills after shutdown. Set a run-duration limit and verify the timeout/shutdown mechanism. Billing alerts alone do not terminate jobs.

After authorized creation, record resource ID and verify actual hardware. Configure secrets privately, install pinned dependencies, download authorized components/data, verify hashes/disk space and save resolved configuration. Do not expose an unauthenticated training dashboard or terminal publicly.

## Smoke test and estimation

Complete a real data-load/forward/backward/update cycle, save a checkpoint and reload it in a compatible inference pipeline. A dashboard's ready badge is insufficient.

Measure 50–100 representative warmed-up steps when practical and within budget; a shorter costly pilot is acceptable if labeled. Separate caching/compilation from steady-state timing. Benchmark modalities separately or proportionally: still timing does not predict clip timing. Clarify optimizer updates versus microbatches.

For simple uniform single-GPU data:

`updates ≈ epochs × examples × repeats / (microbatch size × gradient accumulation)`

Confirm reported totals: rounding, bucketing, dropped batches, distributed sampling and mixed modalities change the count. Accumulation combines gradients; it does not eliminate microbatch computation. Compare examples/second for different batch sizes.

`remaining wall time ≈ measured remaining work + previews/saving/other overhead`

`remaining cost ≈ remaining wall time × live rate + storage/transfer`

Report ranges and a benchmark-derived estimate, not a generic promise. Reassess before exceeding the approved ceiling.

## Full run

Use the current task-specific preset as a baseline. Record dataset version, seed, repetitions, resolution/sequence/clip length, batch/accumulation, rank/alpha if relevant, precision, learning rate/schedule, trainable layers, optimizer, cache, preview and checkpoint intervals.

Speed priorities: adequate free accelerator memory, modest resolution/sequence/clip length, valid caches, fast storage, supported efficient kernels, restrained previews and quality-based early stopping. Offloading and gradient checkpointing trade memory for additional work. Quantization effects depend on hardware. Halving rank may shrink the adapter without halving training time; higher learning rate does not accelerate hardware.

Monitor real logs, throughput, memory/OOM, checkpoint output and spend. Lower loss alone does not establish useful quality. Diagnose failures before retries; preserve logs and resumable state. Adapter weights may lack optimizer/scheduler state needed for an exact resume.

Evaluate against a base-only comparison with held-out prompts/examples. For characters check likeness, prompt following, varied angles/clothes/backgrounds, anatomy and motion; use appropriate metrics for other tasks. Compare multiple seeds when randomness matters. Separate measured results, subjective judgments and training loss.

Retain selected original weights/configuration/evidence. Lower-rank approximation, quantization, removing modules and archive compression are different operations; zeroing dense entries normally does not reduce file size. Re-evaluate any compressed or merged copy, including loader compatibility. Adapter compression does not shrink the separate base.

Verify downloaded artifact hashes before stopping run-owned compute. Read back stopped/terminated state and retained billable storage. Preserve an ongoing endpoint only when hosting and its spend are authorized.
