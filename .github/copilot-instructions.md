# Project Instructions

- Preserve the Paper inspection-server architecture and the separate experimental Fabric generation backend.
- Respect the owner's decisions and existing Hydra/local infrastructure. Do not install unrelated software or add dependencies without a concrete need.
- Never delete, overwrite, migrate, or regenerate a world without explicit authorization. Never interrupt a running generation or render task.
- Never start large generation, BlueMap, or DH jobs without explicit workload approval. Initial Hydra deployment is limited to a small disposable technical pilot.
- Never expose Minecraft, BlueMap, SSH management, or other services publicly without explicit authorization. Keep service binds loopback and prefer approved private networking or SSH tunnels.
- Preserve exact software versions and checksums unless an upgrade is approved. Do not call OpenCL enumeration proof of C2ME GPU dispatch; report measured results only.
- Keep runtime worlds, caches, player data, credentials, downloaded binaries, and machine-specific configuration out of Git.
- Maintain concise documentation and verify all claims against the actual code, configuration, logs, or measurements.
- When asked to deploy on Hydra, read and follow `docs/HYDRA_DEPLOYMENT.md` first. Do not connect or deploy until the owner explicitly authorizes that separate deployment task.