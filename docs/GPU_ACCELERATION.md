# GPU Acceleration Status

## What exists

The separate local experiment stages three isolated profiles: Paper 26.1.2 + Chunky Paper 1.5.66 (CPU baseline), Fabric 26.1.2 + C2ME + Fabric Chunky 1.5.3 (CPU comparison), and the same Fabric stack plus C2ME OpenCL (GPU candidate). Matching datapack copies and seed/settings are intended for controlled runs. Profile ports are 25576-25578. The experimental profiles are not the operational Frontier Paper server. `scripts/prepare-gpu-lab.sh` stages these profiles and pinned mods under the configured data directory; it does not accept EULAs, start a server, create a world, or launch a benchmark.

The exact staged versions and hashes are in [VERSIONS](VERSIONS.md). The local host has a GTX 1080 Ti, NVIDIA driver 580.178.04, and an isolated NVIDIA OpenCL runtime 580.178.04. A private probe enumerated the GPU as an OpenCL 3.0 device with FP64 support.

## What is not verified

No C2ME generation process has been run. There is no C2ME log confirming device selection, queue creation, or accelerated noise/biome stages. Benchmark CSVs contain headers only. No Paper transfer test has been completed. Therefore there are **no GPU speedup, throughput, output-equivalence, stability, or terrain-difference results** to report.

OpenCL availability is a prerequisite check, not proof that the mod dispatched work. Do not describe the backend as successfully tested acceleration until a clean isolated benchmark provides logs and comparable measurements.

## Hydra evaluation requirements

Inspect actual hardware, driver, supported OpenCL version/extensions, FP64 if required, available disk, concurrent workload and memory before selecting settings. Do not copy the GTX 1080 Ti runtime or ICD path. Prefer a supported system OpenCL implementation; do not install a driver or runtime without approval. Use the `config/gpu-opencl.env.example` as a record of operator-selected device/runtime paths, not as a claim that the current launcher consumes every option.

Keep CPU Paper/Chunky available as fallback. Benchmark only after the operational world/render tasks are quiescent and the owner explicitly approves. Use a disposable technical pilot first, sequential runs, same seed/datapacks/area, raw logs, and per-second CPU/GPU/memory/disk measurements. Confirm C2ME dispatch in application logs. Do not generate the preferred large seed or transfer an experimental world to Paper without approval.