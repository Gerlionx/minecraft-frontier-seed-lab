# Operations

## First installation

1. Install or select Java 25 and the small Linux prerequisites listed in the README. The installer does not install system packages or Java.
2. Copy `frontier/config.env.example` to `frontier/config.env`, set paths/resources, and keep both service hosts loopback unless an approved private network requires otherwise.
3. Run `./scripts/install-frontier.sh`. It verifies pinned downloads, creates missing directories/configs, and never starts a server or task.
4. Review the Minecraft EULA, then set `eula=true` yourself. Do not commit this file.
5. Run `./frontier/scripts/seed-lab list`, stage a candidate with `create`, inspect the datapack enable order after world initialization, then explicitly start Paper.

## Console and server

```bash
./frontier/scripts/seed-lab list
./frontier/scripts/seed-lab ui
./frontier/scripts/seed-lab start
./frontier/scripts/seed-lab status
./frontier/scripts/seed-lab stop
```

`start` refuses to start if the selected candidate is not staged with both required datapacks. The default bind is loopback, authentication is online, and whitelist enforcement is enabled. Add authorized players only through the normal Paper whitelist workflow. Use `stop` and wait for the saved-dimensions log message before switching or transferring worlds.

The process launched by the CLI is detached from the terminal. SSH disconnect does not terminate the Paper process; reconnect by running `seed-lab ui`, `status`, or `progress`. Logs are at `frontier/logs/paper-console.log` by default. BlueMap rendering defaults to one render thread and DH to two scheduler workers; tune these only after measuring the host. Do not delete PID, FIFO, lock, preparation state, or logs while a process is active.

## Candidates and terrain

`create ID SEED RADIUS` stages only the required datapacks and metadata; it does not generate chunks. Radius is measured in blocks and cannot exceed both the candidate's configured radius and `SEED_LAB_MAX_RADIUS_BLOCKS`. The UI asks for workload approval before generation. Current UI presets are 1,024, 2,048, 3,072, 4,096, and any larger named preset admitted by the configured maximum; a nonstandard radius can be set in the CLI.

The verified 2,048-radius tasks processed 66,049 chunks for each dimension in the tested square, but duration varies with hardware, datapacks, storage and contention. Review available storage and the UI estimate before approval. Do not run large terrain, BlueMap, DH, or experimental GPU work simultaneously without measured reason and explicit approval.

For Overworld: `pregenerate [RADIUS]`, then monitor with `progress`; use `pause`, `resume`, or `cancel` as needed. Nether controls are separate: `nether-pregenerate`, `nether-progress`, `nether-pause`, `nether-resume`, `nether-cancel`, and `nether-render`. Cancellation preserves completed chunks. Never assume a completed Chunky task means its BlueMap map has finished rendering.

## BlueMap and Distant Horizons

Run the CLI `render` for Overworld after terrain generation. Use `nether-render` separately for Nether. Watch `bluemap` status and the live log until each map reports complete; confirm the map in a browser. BlueMap defaults to `http://127.0.0.1:8100/`.

Use the UI preparation workflow or `lod-start` after terrain is saved. The DH plugin is configured not to generate new Minecraft chunks. Monitor `lod-status`; stop gracefully with `lod-stop` when appropriate. DH database files are per-candidate caches and can be regenerated if lost, though doing so costs time.

## Troubleshooting and safe shutdown

- If a lock is held, identify the process holding it. Do not remove lock files while an operation is alive.
- If the CLI reports a process running but no server responds, inspect the PID and logs before taking action.
- If a map is blank, check the exact map ID, dimensions, tile responses, render status and log errors. Do not repeatedly delete `web/maps` or `rstate` while rendering.
- If datapacks are missing or order is wrong, stop Paper and correct the world datapack state before generating new chunks.
- If DH output is absent, confirm client/server protocol compatibility and existing terrain coverage.
- For a clean stop, use CLI `stop`, wait for Paper to save all dimensions, then verify the process exited before copying data or shutting down the host.

## World transfer

1. Stop Paper cleanly and verify all dimensions saved. Never copy a live world.
2. Archive the entire candidate world folder, including `level.dat`, `datapacks/`, `dimensions/`, `region/`, `entities/`, and `poi/` where present. Keep the candidate seed, enabled datapack list/order, radius, border, Minecraft/Paper version and generator settings alongside it.
3. Transfer over SSH/SFTP/rsync on an approved private network. Do not upload world data to GitHub.
4. On the destination, stop Paper, back up any same-ID destination world, install matching datapacks and versions, extract into the server's world root, then select and inspect it before start.
5. BlueMap rendered tiles and DH SQLite databases are optional caches. They may be transferred for time savings only when map IDs/protocols match; otherwise regenerate them. Never treat caches as authoritative terrain.

The eventual production Paper server is not part of this package or initial Hydra deployment. A future production transfer requires a separate approval and compatibility review.