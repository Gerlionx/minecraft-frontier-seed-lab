# Hydra Deployment Assignment for Remote Copilot

This document is the complete implementation brief for a separate Copilot session running on Hydra. It authorizes preparation planning and a small disposable pilot only. It does **not** authorize a large candidate generation, public service exposure, world migration, or changes to unrelated Hydra services. Do not begin deployment until the owner explicitly asks that separate session to proceed.

## Objective and current truth

Hydra is intended as a dedicated Minecraft world-generation laboratory, not a production server. The project is this repository, `minecraft-frontier-seed-lab`. Preserve Paper as the inspection/gameplay server. Use the existing management console remotely. Keep the local Minecraft client and shaders on the owner's workstation.

The local reference uses Paper 26.1.2 build 74, Java 25, Terralith 2.6.2, Tectonic/Terratonic 3.0.22, Chunky Paper 1.5.66, BlueMap 5.30, and Distant Horizons Support 0.14.0. Exact hashes and sources are in `docs/VERSIONS.md`. The local CLI/UI, candidate workflow, bounded generation, Paper/BlueMap/DH integration, and loopback defaults are implemented. The current CLI/UI maximum is 2,048 blocks of radius (4,096 square diameter), configurable through `SEED_LAB_MAX_RADIUS_BLOCKS`; preserve that ceiling on initial Hydra deployment.

The GPU experiment is not a verified generator. A GTX 1080 Ti OpenCL probe succeeded locally, but no C2ME GPU dispatch or benchmark has been recorded. Fabric/C2ME/OpenCL is a separate experimental backend. Keep CPU Paper/Chunky operational and do not claim GPU acceleration works on Hydra until application logs and measurements prove it.

The preferred seed `-4274592348904552063` is registered only. Its historical showcase was Minecraft 1.20.4 with Terralith and Tectonic, centered at zero with radius 7,500 blocks; current terrain is not claimed to match. Do not generate that seed during deployment.

## Hard prohibitions

- Do not connect to, modify, or install anything on Hydra until the owner explicitly starts this deployment phase.
- Do not stop or change existing Hydra services, firewall rules, SSH policy, GPU drivers, or system configuration without approval.
- Do not install Prism, Minecraft GUI clients, Iris, Sodium, shaders, a desktop, WorldPainter, extra servers, PostgreSQL, Redis, Kubernetes, Docker, dashboards, or unrelated monitoring software.
- Do not expose Minecraft, BlueMap, or management services publicly. Do not disable existing security controls or install a VPN automatically.
- Do not accept the EULA for the owner. Do not start a large generation task. Only a small disposable pilot is permitted until separate approval.
- Never delete, overwrite, or migrate existing worlds. Never invent benchmark, compatibility, or GPU-dispatch results.

## Stage 1: discover and report

Before installation, report and preserve the outputs of non-destructive checks:

```bash
uname -a
cat /etc/os-release
lscpu
free -h
df -h
lsblk -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINTS,ROTA
nvidia-smi
clinfo -l
java -version
```

Also inspect CPU affinity/limits, actual GPU model and VRAM, driver and OpenCL implementation, Java 25 availability, filesystem free space and type, existing ports/processes, existing Minecraft services, available memory, and current workloads. Missing optional commands are evidence gaps, not permission to install packages. Do not print secrets, SSH keys, tokens, or private environment values. Stop and ask the owner if storage, hardware compatibility, firewall, or resource ownership is unclear.

## Stage 2: minimal installation plan

Clone this private repository to a new dedicated directory. Do not reuse a similarly named directory or modify another repository. Select a separate runtime data directory outside the clone if storage layout calls for it. Configure `frontier/config.env` with explicit absolute data/server/state/log paths, Java executable, memory allocation based on measured available RAM, loopback hosts, unused local ports, and the existing 2,048 radius ceiling. Keep credentials and machine-specific values out of Git.

Use `scripts/install-frontier.sh` after reviewing it. It installs only Paper 26.1.2 build 74, Chunky, BlueMap, DH Support and the two pinned datapacks; downloads are checksum-verified. It detects hardware but does not install Java, GPU drivers, OpenCL runtimes, or system packages. If required commands/Java are absent, produce the minimal package prerequisite list and ask before installing them. Reuse compatible installed software.

Do not let the installer overwrite existing files with mismatched hashes. Preserve existing Hydra data and configurations. Do not start Paper until EULA acceptance has been handled directly by the owner and the candidate workflow is staged safely. Do not start a server automatically from boot.

## Stage 3: configure and verify the CPU baseline

Keep Paper bound to `127.0.0.1`; preserve online authentication and whitelist enforcement. Keep BlueMap bound to `127.0.0.1`. Use unused ports after inspection; defaults are Minecraft 25565 and BlueMap 8100 but may be changed in `frontier/config.env`. Retain one Paper server only. Configure BlueMap's server bind and its candidate-specific Overworld/Nether/End map configs. Configure DH Support to use existing chunks only (`generate_new_chunks: false`) and a per-candidate database. Confirm datapack enable order from Paper's actual loaded-pack output before any generated chunks.

Verify exact versions/checksums, Paper starts and shuts down cleanly, the whitelist is enabled, datapacks load, Chunky accepts a tiny technical task, BlueMap loads and renders that pilot, DH protocol is compatible with the approved local client version, and DH produces LODs without creating Minecraft chunks. Keep tasks sequential to avoid CPU, disk, BlueMap and DH contention.

Initial pilot: use a disposable candidate and a small area no larger than 512 × 512 blocks, centered at zero. Ask the owner before running even this pilot. Never use the preferred seed for the technical pilot. Record exact config, elapsed time, chunk count, disk delta, logs, server resource use, map result and LOD result. Stop and report if a compatibility error appears; do not silently upgrade any component.

## Stage 4: optional GPU compatibility assessment

Only after the owner separately approves GPU testing and the CPU baseline is verified, use `scripts/prepare-gpu-lab.sh` to stage isolated Paper/Fabric profiles. The script does not start them or accept EULAs. Then:

1. Review `docs/GPU_ACCELERATION.md` and the experimental versions in `docs/VERSIONS.md`.
2. Identify Hydra's GPU/driver/OpenCL support and compatible device; do not copy local GTX 1080 Ti paths or install drivers automatically.
3. Keep the OpenCL Fabric profile separate from Paper, in an isolated runtime directory and unused loopback port. Do not expose it to multiplayer.
4. Start with the small disposable pilot and preserve a CPU-only fallback. Confirm C2ME's own device/queue/stage logs. OpenCL enumeration or GPU utilization alone is not proof of dispatch.
5. Compare same seed, datapacks, dimensions and warm/cold conditions in sequential runs; collect raw logs and per-second CPU, GPU, VRAM, RAM, disk throughput and elapsed generation data. Record failures and terrain differences. Do not expand the pilot without approval.

Do not claim verified GPU acceleration if dispatch logs or reproducible measurements are missing. Do not transfer a Fabric-generated world into Paper until stopped, copied, validated and approved.

## Persistent operations and remote access

The existing CLI launches Paper detached with `nohup`, a PID file, FIFO console input, and persistent logs. Test this with a disposable pilot: start from SSH, disconnect, reconnect, inspect `seed-lab status`/`progress`, and perform a graceful stop. Do not add tmux/systemd unless this mechanism is shown insufficient and the owner approves. Never duplicate a running task after reconnecting; inspect server and Chunky state first.

Require the owner to identify the existing authorized SSH/private-network endpoint. Do not store credentials in repository config. Prefer their current SSH access. The server and BlueMap remain loopback-only on Hydra. From the local workstation, use a tunnel such as:

```bash
ssh -NT \
  -L 25575:127.0.0.1:25565 \
  -L 8101:127.0.0.1:8100 \
  hydra
```

`hydra` is an SSH config alias supplied by the owner; do not guess hostnames or credentials. If local or remote ports differ, map the actual Hydra loopback ports. If the local Seed Lab occupies 25565/8100, keep the tunnel-side ports 25575/8101. The owner's existing Prism client connects to `127.0.0.1:25575`; the local browser opens `http://127.0.0.1:8101/`. For defaults with no conflicts, use `127.0.0.1:25565` and `http://127.0.0.1:8100/`. Confirm these exact values after deployment and write them in the final report. Do not open firewall ports.

Keep online authentication and whitelist protection enabled. Add the owner's approved Minecraft account through the normal whitelist workflow. Verify the local client reaches the server through the tunnel and receives DH data before ending the pilot.

## World storage and transfer

Keep candidate worlds in the configured runtime data directory on storage selected after capacity/performance inspection. Never include world data, BlueMap tiles, DH databases or logs in Git. For a future transfer, stop Paper cleanly, confirm all dimensions saved, archive the complete world including datapacks and dimension folders, transfer only over approved secure file transfer, and verify seed/version/datapacks/border before use. Production server migration is explicitly out of scope.

## Acceptance evidence and stop point

Report each criterion as pass/fail/not tested with log or command evidence:

- Exact pinned dependencies installed and checksums verified.
- Management UI and CLI work on Hydra.
- Paper starts/stops cleanly, loopback-only, online authentication and whitelist on.
- Correct datapacks load in verified order before terrain generation.
- Chunky operates on the disposable pilot.
- BlueMap map registration and pilot terrain render are visible.
- DH Support protocol and pilot LOD generation work without new chunks.
- Detached generation survives SSH disconnection; progress is reconnectable; logs persist.
- SSH tunnels provide private Minecraft and BlueMap access; no service is public.
- Existing unrelated services remain unaffected.
- GPU backend: mark unverified unless dispatch and controlled benchmark evidence pass.

Stop after the small technical pilot. Do not generate the preferred seed, 4,096 × 4,096 or larger areas, migrate worlds, install additional services, or change hardware/driver setup without explicit owner approval. Leave the project ready for review and hand the owner the exact access endpoints and unresolved prerequisites.