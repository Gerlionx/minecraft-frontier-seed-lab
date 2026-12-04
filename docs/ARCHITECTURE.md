# Architecture

## Operational Paper path

The Seed Lab CLI and curses UI run on Linux and manage a Paper 26.1.2 build 74 server. Paper remains the inspection/gameplay server and is bound to `127.0.0.1:25565` by default. `online-mode=true` and `white-list=true` are preserved. No public bind is configured by default.

Each candidate has a registry record, metadata file, dedicated world directory, datapacks, BlueMap map IDs, and a distinct Distant Horizons SQLite database. The selected candidate is represented by Paper's `level-name` and `level-seed`. Candidate switching requires Paper to be stopped cleanly. Removal has explicit confirmation and retains protected candidates.

The CLI owns start/stop, selection, candidate staging, boundary configuration, Chunky tasks, BlueMap freeze/update, and DH commands. The curses UI wraps those operations with approval prompts, status monitoring, pause/resume/cancel, locks, and resumable preparation state. Paper is launched detached with `nohup`, a private FIFO for console commands, a PID file, and persistent logs. Reopening the console reconnects to the same runtime state.

Chunky 1.5.66 performs Overworld and explicit Nether pregeneration. BlueMap 5.30 stores generated map tiles and serves its webapp on loopback port 8100 by default. BlueMap rendering is a separate workload and can take hours. Distant Horizons Support 0.14.0 creates LODs only from existing chunks (`generate_new_chunks: false`); its database is runtime data and is never part of Git.

## Generation profiles and bounds

The default maximum candidate radius is 2,048 blocks (4,096-block square diameter). UI presets are bounded by that configured maximum. The CLI also accepts a candidate-specific radius up to the configured maximum. Raising the maximum is an explicit operator choice and does not increase a candidate's own approved radius. World border and Chunky bounds are set to the selected radius. Estimates are advisory, not a guarantee of duration or disk use. BlueMap render threads and DH scheduler threads are configurable in `frontier/config.env`; defaults are one and two, respectively. Chunky uses its own plugin defaults in the verified setup.

The preferred seed is `-4274592348904552063`. Its historical showcase used Minecraft 1.20.4, Terralith and Tectonic, center (0,0), radius 7,500 blocks. Current 26.1.2 terrain is not asserted to match it.

## Experimental Fabric/OpenCL path

The optional generation experiment is separate from Paper: Fabric Loader 0.20.1, Fabric API 0.155.4, C2ME 0.4.0-alpha.0.78, its matching OpenCL module, ScalableLux 0.2.0, and Chunky Fabric 1.5.3. It uses its own profile, world, data directory and ports; generated worlds must be cleanly stopped and validated before transfer to Paper. The private NVIDIA runtime used locally is excluded and must not be copied to another GPU host.

Verified evidence currently stops at OpenCL device enumeration on a GTX 1080 Ti. No C2ME dispatch or generation benchmark has been verified. CPU Paper/Chunky remains the supported operational path and fallback.

## Storage boundary

Tracked files contain source, candidate definitions, templates, scripts, checksums and documentation. Runtime server jars, plugins, datapacks, worlds, player data, region files, BlueMap tiles, DH databases, logs, Java runtimes, local environment files and GPU runfiles are excluded. The default runtime directory is `frontier/`; `frontier/config.env` can move server, data, state, candidate and log paths without changing source code.