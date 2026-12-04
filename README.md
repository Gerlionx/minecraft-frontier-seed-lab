# Minecraft Frontier Seed Lab

An isolated Minecraft 26.1.2 environment for registering seed candidates, staging datapacks, generating bounded inspection areas, rendering maps, and preparing Distant Horizons LOD data. Paper is the inspection/gameplay server. A separate Fabric/OpenCL profile is documented as experimental and is not represented as a proven GPU generator.

## Architecture

- `frontier/scripts/seed-lab` is the command-line manager; `frontier/scripts/seed-lab-ui.py` is the curses console.
- Paper 26.1.2 build 74 hosts candidate worlds and Chunky, BlueMap, and Distant Horizons Support.
- Candidate worlds are isolated by world directory. Candidate seed definitions live in `config/candidates.tsv`; runtime copies, world folders, state and logs live under the configured data directory.
- Terralith 2.6.2 and Tectonic/Terratonic 3.0.22 are downloaded from their official Modrinth releases at install time. They are not committed as binaries.
- The optional C2ME OpenCL experiment is a separate Fabric generation backend. OpenCL device enumeration succeeded on the local GTX 1080 Ti, but no C2ME GPU dispatch or comparative generation benchmark has been verified.

## Requirements

Linux, Bash, Python 3, Java 25, `curl`, `jq`, `sha256sum`, `sha512sum`, `flock`, `ss`, and `unzip`. `lscpu`, `free`, `nvidia-smi`, and `clinfo` are used for diagnostics when available. The curses UI uses only Python's standard library.

## Install

Clone this private repository, review `frontier/config.env.example`, and run:

```bash
cp frontier/config.env.example frontier/config.env
${EDITOR:-vi} frontier/config.env
./scripts/install-frontier.sh
```

The installer is repeatable and non-destructive: existing files are reused only when their pinned checksum matches; conflicting files cause a clear stop. It does not start Paper, accept the Minecraft EULA, create a world, or launch a generation task. See [Operations](docs/OPERATIONS.md) for the first-run approval steps.

## Console

```bash
./frontier/scripts/seed-lab list
./frontier/scripts/seed-lab ui
```

The CLI also supports candidate staging/selection, start/stop/status, bounded Chunky generation, pause/resume/cancel, Nether-specific terrain and BlueMap control, BlueMap rendering, DH LOD preparation, rename/retain/remove, and progress inspection. Use `./frontier/scripts/seed-lab help` for the live command list. The console asks for explicit approval before starting a terrain or LOD workload. A running Paper process is detached from the SSH session and can be monitored after reconnecting.

## Seed evaluation

Register or create a candidate, inspect the seed and workload estimate, then explicitly approve generation. The verified default maximum is a 2,048-block radius (4,096 × 4,096 blocks). It is configurable, but increasing it changes the resource risk and requires an explicit candidate limit and workload review. The preferred seed `-4274592348904552063` is recorded in the registry. Its historical showcase was Terralith and Tectonic on Minecraft 1.20.4, centered at (0,0) with a 7,500-block radius; the current 26.1.2 output is not claimed to reproduce it.

## Repository layout

- `frontier/scripts/`: operational CLI and interactive console.
- `config/`: versioned candidate definitions and optional GPU environment template.
- `config/templates/`: safe server/plugin configuration defaults.
- `scripts/install-frontier.sh`: pinned, checksum-verified dependency setup.
- `docs/`: implementation, version, operations, acceleration, and Hydra deployment records.
- `frontier/`: runtime root by default; downloaded jars, datapacks, worlds, caches, state and logs are ignored.

See [Versions](docs/VERSIONS.md), [Architecture](docs/ARCHITECTURE.md), [Operations](docs/OPERATIONS.md), and the self-contained [Hydra Copilot assignment](docs/HYDRA_DEPLOYMENT.md).