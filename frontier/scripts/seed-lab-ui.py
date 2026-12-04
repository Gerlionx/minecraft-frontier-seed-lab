#!/usr/bin/env python3
"""Interactive terminal console for the local Minecraft Frontier seed lab."""

from __future__ import annotations

import curses
import fcntl
import json
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import textwrap
import time
import unicodedata
import urllib.request
import webbrowser
from contextlib import contextmanager
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_FILE = Path(os.environ.get("SEED_LAB_CONFIG", PROJECT_ROOT / "frontier" / "config.env")).expanduser()


def load_config(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    try:
        for line in path.read_text(errors="replace").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("export "):
                line = line[7:].lstrip()
            if "=" not in line:
                continue
            key, value = line.split("=", 1)
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            values[key.strip()] = value
    except OSError:
        pass
    return values


CONFIG = load_config(CONFIG_FILE)


def configured(name: str, default: str) -> str:
    return os.environ.get(name, CONFIG.get(name, default))


ROOT = Path(configured("SEED_LAB_DATA_DIR", str(PROJECT_ROOT / "frontier"))).expanduser()
SERVER = Path(configured("SEED_LAB_SERVER_DIR", str(ROOT / "server"))).expanduser()
STATE = Path(configured("SEED_LAB_STATE_DIR", str(ROOT / "state"))).expanduser()
LOG = Path(configured("SEED_LAB_LOG_FILE", str(ROOT / "logs" / "paper-console.log"))).expanduser()
REGISTRY = Path(configured("SEED_LAB_REGISTRY", str(ROOT / "candidates.tsv"))).expanduser()
CANDIDATES = Path(configured("SEED_LAB_CANDIDATES_DIR", str(ROOT / "candidates"))).expanduser()
PROPERTIES = SERVER / "server.properties"
CLI = PROJECT_ROOT / "frontier" / "scripts" / "seed-lab"
LOCK = STATE / "operation.lock"
UI_LOCK = STATE / "ui.lock"
PREP_STATE = STATE / "preparation.json"
INSTANCE = configured("SEED_LAB_PRISM_INSTANCE", "MinecraftFrontier-26.1.2")
MINECRAFT_HOST = configured("SEED_LAB_MINECRAFT_HOST", "127.0.0.1")
MINECRAFT_PORT = int(configured("SEED_LAB_MINECRAFT_PORT", "25565"))
BLUEMAP_HOST = configured("SEED_LAB_BLUEMAP_HOST", "127.0.0.1")
BLUEMAP_PORT = int(configured("SEED_LAB_BLUEMAP_PORT", "8100"))
MAX_RADIUS_BLOCKS = int(configured("SEED_LAB_MAX_RADIUS_BLOCKS", "2048"))
if MAX_RADIUS_BLOCKS < 512:
    raise ValueError("SEED_LAB_MAX_RADIUS_BLOCKS must be at least 512")
BLUE_MAP_URL = f"http://{BLUEMAP_HOST}:{BLUEMAP_PORT}/"
SIZES = tuple(size for size in (1024, 2048, 3072, 4096, 10000, 15000) if size <= MAX_RADIUS_BLOCKS * 2)
if MAX_RADIUS_BLOCKS * 2 >= 1024 and MAX_RADIUS_BLOCKS * 2 not in SIZES:
    SIZES = tuple(sorted((*SIZES, MAX_RADIUS_BLOCKS * 2)))
PILOT_CPS = None
_CHUNK_CACHE: dict[str, tuple[float, int]] = {}
_ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def clean(text: str) -> str:
    return _ANSI.sub("", text).replace("\r", "")


def properties() -> dict[str, str]:
    result: dict[str, str] = {}
    try:
        for line in PROPERTIES.read_text(errors="replace").splitlines():
            if "=" in line:
                key, value = line.split("=", 1)
                result[key] = value
    except OSError:
        pass
    return result


def selected_id() -> str:
    return properties().get("level-name", "world")


def read_meta(candidate_id: str) -> dict[str, str]:
    path = CANDIDATES / f"{candidate_id}.meta"
    result: dict[str, str] = {}
    try:
        for line in path.read_text(errors="replace").splitlines():
            if "=" in line:
                key, value = line.split("=", 1)
                result[key] = value
    except OSError:
        pass
    return result


def candidates() -> list[dict[str, str]]:
    rows = []
    try:
        lines = REGISTRY.read_text(errors="replace").splitlines()
    except OSError:
        return rows
    for line in lines:
        if not line or line.startswith("#") or line.startswith("id|"):
            continue
        fields = line.split("|")
        if len(fields) < 4:
            continue
        candidate_id, seed, radius, kind = fields[:4]
        meta = read_meta(candidate_id)
        rows.append({
            "id": candidate_id,
            "seed": meta.get("seed", seed),
            "radius": meta.get("radius_blocks", radius),
            "kind": meta.get("kind", kind),
            "status": meta.get("status", "not created"),
            "name": meta.get("name", candidate_id),
            "created": "yes" if (SERVER / candidate_id / "level.dat").exists() else "no",
        })
    return rows


def world_dimension(candidate_id: str) -> str:
    try:
        candidate = next((item for item in candidates() if item["id"] == candidate_id), None)
        radius = int(read_meta(candidate_id).get("radius_blocks", candidate["radius"] if candidate else "0"))
    except ValueError:
        radius = 0
    if candidate_id == selected_id():
        try:
            radius = int((STATE / "active-radius-blocks").read_text().strip())
        except (OSError, ValueError):
            pass
    return f"{radius * 2:,} x {radius * 2:,} blocks" if radius else "unknown"


def server_running() -> bool:
    try:
        with socket.create_connection((MINECRAFT_HOST, MINECRAFT_PORT), timeout=0.25):
            return True
    except OSError:
        return False


def log_offset() -> int:
    try:
        return LOG.stat().st_size
    except OSError:
        return 0


def read_log(offset: int = 0) -> str:
    try:
        with LOG.open("rb") as stream:
            stream.seek(max(0, offset))
            return clean(stream.read().decode("utf-8", errors="replace"))
    except OSError:
        return ""


def console_query(command: str, timeout: float = 2.5) -> str:
    """Issue a read-only Paper command and return only the resulting log tail."""
    start = log_offset()
    run_cli("send", command, timeout=4)
    deadline = time.monotonic() + timeout
    output = ""
    while time.monotonic() < deadline:
        output = read_log(start)
        low = output.lower()
        if command == "chunky progress" and any(s in low for s in ("task running", "task paused", "no tasks running", "task finished")):
            break
        if command == "bluemap" and "bluemap status" in low and ("maps are updated" in low or "currently being updated" in low):
            break
        if command.startswith("dhs pregen status") and ("generation progress" in low or "no generation" in low or "generation is complete" in low):
            break
        if command == "list" and "players online" in low:
            break
        time.sleep(0.1)
    return output


def run_cli(*args: str, input_text: str | None = None, timeout: float | None = 30) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["SEED_LAB_UI"] = "1"
    return subprocess.run(
        [str(CLI), *args],
        cwd=PROJECT_ROOT,
        input=input_text,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=timeout,
        env=env,
        check=False,
    )


@contextmanager
def operation_lock():
    STATE.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(LOCK, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError("Another seed-lab operation is active. Finish or close that console first.") from exc
        yield
    finally:
        os.close(descriptor)


def ui_lock() -> int:
    STATE.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(UI_LOCK, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as exc:
        os.close(descriptor)
        raise RuntimeError("The interactive console is already open in another terminal.") from exc
    return descriptor


def write_prep(candidate_id: str, radius: int, stage: str, offset: int) -> None:
    STATE.mkdir(parents=True, exist_ok=True)
    data = {"candidate": candidate_id, "radius": radius, "stage": stage, "log_offset": offset, "updated": time.time()}
    temp = PREP_STATE.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2) + "\n")
    temp.replace(PREP_STATE)


def read_prep() -> dict:
    try:
        return json.loads(PREP_STATE.read_text())
    except (OSError, ValueError):
        return {}


def chunks_saved(candidate_id: str) -> int | None:
    region_dirs = [
        SERVER / candidate_id / "dimensions/minecraft/overworld/region",
        SERVER / candidate_id / "region",
    ]
    region_dir = next((path for path in region_dirs if path.is_dir()), None)
    if region_dir is None:
        return 0 if (SERVER / candidate_id / "level.dat").exists() else None
    try:
        newest = max((path.stat().st_mtime for path in region_dir.glob("*.mca")), default=0.0)
    except OSError:
        newest = 0.0
    cached = _CHUNK_CACHE.get(candidate_id)
    if cached and cached[0] >= newest:
        return cached[1]
    count = 0
    try:
        for path in region_dir.glob("*.mca"):
            with path.open("rb") as stream:
                header = stream.read(4096)
            if len(header) < 4096:
                continue
            count += sum(1 for (slot,) in struct.iter_unpack(">I", header) if slot)
    except OSError:
        return None
    _CHUNK_CACHE[candidate_id] = (newest, count)
    return count


def measured_cps() -> float | None:
    text = read_log()
    matches = re.findall(r"Task finished .*?Processed: (\d+) chunks .*?Total time: (\d+):(\d+):(\d+)", text)
    for match in reversed(matches):
        chunks, hours, minutes, seconds = map(int, match)
        elapsed = hours * 3600 + minutes * 60 + seconds
        if chunks and elapsed:
            return chunks / elapsed
    return None


def estimate(size: int) -> tuple[int, str]:
    chunk_side = size // 16 + 1
    count = chunk_side * chunk_side
    cps = PILOT_CPS or measured_cps()
    if not cps:
        return count, "estimate unavailable (no measured Chunky throughput)"
    seconds = count / cps
    if seconds < 3600:
        pretty = f"{max(1, round(seconds / 60))} min"
    else:
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        pretty = f"{hours} h {minutes:02d} min"
    return count, f"~{pretty} at measured {cps:.1f} chunks/s; estimate only"


def process_resources() -> tuple[str, str]:
    try:
        result = subprocess.run(
            ["ps", "-eo", "pcpu,rss,args", "--no-headers"],
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=2,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return "unavailable", "unavailable"
    cpu = 0.0
    rss = 0
    found = False
    for line in result.stdout.splitlines():
        if "java" not in line.lower():
            continue
        if "paper-26.1.2-74.jar" not in line and INSTANCE not in line:
            continue
        parts = line.strip().split(None, 2)
        if len(parts) < 3:
            continue
        try:
            cpu += float(parts[0])
            rss += int(parts[1])
            found = True
        except ValueError:
            continue
    if not found:
        return "0% (server/client idle)", "0 MiB (server/client idle)"
    return f"{cpu:.1f}% process CPU", f"{rss / 1024:.0f} MiB RSS"


def parse_chunky(text: str) -> tuple[str, str]:
    lines = [line for line in clean(text).splitlines() if "[Chunky]" in line]
    if not lines:
        return "No status response", ""
    line = lines[-1]
    running = re.search(r"Task running .*?Processed: (\d+) chunks \((\d+(?:\.\d+)?)%\), ETA: ([^,]+), Rate: ([^,]+)", line)
    if running:
        return f"Running: {running.group(1)} chunks, {running.group(2)}%", f"ETA {running.group(3)} at {running.group(4)}"
    finished = re.search(r"Task finished .*?Processed: (\d+) chunks \(([^)]+)\), Total time: (.+)$", line)
    if finished:
        return f"Complete: {finished.group(1)} chunks ({finished.group(2)})", f"Total {finished.group(3)}"
    if "no tasks running" in line.lower():
        return "Idle; no task running", ""
    return line.split("]", 1)[-1].strip(), ""


def chunky_history(radius: int) -> tuple[str, int | None, str]:
    """Recover the latest matching Chunky task state after the UI detaches."""
    path = SERVER / "plugins/Chunky/tasks.log"
    try:
        lines = path.read_text(errors="replace").splitlines()
    except OSError:
        return "unknown", None, ""
    latest = None
    for line in lines:
        event = re.search(r"\]\s+(started|paused|completed)\b", line)
        task_radius = re.search(r"\bradius=(\d+)\b", line)
        if not event or not task_radius or int(task_radius.group(1)) != radius:
            continue
        chunk_match = re.search(r"\bchunks=(\d+)\b", line)
        time_match = re.search(r"\btime=(\S+)", line)
        latest = (event.group(1), int(chunk_match.group(1)) if chunk_match else None, time_match.group(1) if time_match else "")
    return latest if latest else ("unknown", None, "")


def parse_map(text: str) -> tuple[str, str, bool]:
    lines = clean(text).splitlines()
    joined = "\n".join(lines)
    progress = re.findall(r"progress: ([\d.]+)%", joined)
    remaining = re.findall(r"remaining time: ([^\n]+)", joined)
    map_active = "currently being updated" in joined
    thread_busy = "render-thread is running" in joined
    active = map_active or thread_busy
    if map_active:
        state = f"Rendering {progress[-1] + '%' if progress else '...'}"
    elif thread_busy:
        state = "Render thread active"
    elif re.search(r"maps are updated", joined):
        state = "Idle; maps are updated"
    elif "render-thread is idle" in joined:
        state = "Idle"
    else:
        state = "No status response"
    return state, (f"Remaining {remaining[-1]}" if remaining else ""), active


def parse_dh(text: str) -> tuple[str, str, bool]:
    joined = clean(text)
    progress = re.findall(r"Generation progress: ([\d.]+)%", joined)
    processed = re.findall(r"Processed LODs: (.+)", joined)
    complete = "generation is complete" in joined.lower()
    active = "generating lods for view distance" in joined.lower() and not complete
    if complete:
        state = "Complete (plugin reported)"
    elif active:
        state = f"Processing {progress[-1] + '%' if progress else '...'}"
    elif processed:
        state = f"Last report: {processed[-1]}"
    else:
        state = "No status response"
    return state, "", active


def players() -> str:
    if not server_running():
        return "Server stopped"
    text = console_query("list", 1.2)
    match = re.findall(r"There are \d+ of a max of \d+ players online(?:: (.*))?", clean(text))
    if match:
        return match[-1].strip() or "No players online"
    return "Unknown (no plugin response)"


def dashboard_data(query_plugins: bool = True) -> dict[str, str]:
    running = server_running()
    candidate_id = selected_id()
    meta = read_meta(candidate_id)
    chunk_count = chunks_saved(candidate_id)
    disk = shutil.disk_usage(ROOT)
    cpu, memory = process_resources()
    data = {
        "server": "RUNNING" if running else "STOPPED",
        "candidate": candidate_id,
        "seed": meta.get("seed", "unknown"),
        "dimensions": world_dimension(candidate_id),
        "chunks": f"{chunk_count:,} saved overworld chunks" if chunk_count is not None else "unavailable (world data not found)",
        "cpu": cpu,
        "memory": memory,
        "disk": f"{disk.free / (1024**3):.1f} GiB free",
        "players": "Server stopped" if not running else "checking...",
        "terrain": "Server stopped" if not running else "checking...",
        "map": "Server stopped" if not running else "checking...",
        "dh": "Server stopped" if not running else "checking...",
    }
    if running and query_plugins:
        terrain, terrain_eta = parse_chunky(console_query("chunky progress"))
        try:
            radius = int((STATE / "active-radius-blocks").read_text().strip())
        except (OSError, ValueError):
            radius = int(meta.get("radius_blocks", "0"))
        history_state, saved_chunks, _ = chunky_history(radius)
        if history_state == "paused":
            terrain = f"Paused by Chunky at {saved_chunks:,} chunks" if saved_chunks is not None else "Paused by Chunky"
            terrain_eta = "press p in the task monitor to resume"
        elif history_state == "completed" and terrain.startswith("Idle"):
            terrain = f"Complete: {saved_chunks:,} chunks" if saved_chunks is not None else "Complete (Chunky task history)"
        map_state, map_eta, _ = parse_map(console_query("bluemap"))
        dh_state, _, _ = parse_dh(console_query(f"dhs pregen status {candidate_id}"))
        data["terrain"] = f"{terrain}; {terrain_eta}".rstrip("; ")
        data["map"] = f"{map_state}; {map_eta}".rstrip("; ")
        data["dh"] = dh_state
        data["players"] = players()
    return data


def safe_add(window, y: int, x: int, text: str, attr: int = 0) -> None:
    height, width = window.getmaxyx()
    if y < 0 or y >= height or x >= width or x < 0:
        return
    clipped = str(text)[: max(0, width - x - 1)]
    try:
        window.addstr(y, x, clipped, attr)
    except curses.error:
        pass


def initialize_colors() -> None:
    curses.start_color()
    curses.use_default_colors()
    curses.init_pair(1, curses.COLOR_CYAN, -1)
    curses.init_pair(2, curses.COLOR_GREEN, -1)
    curses.init_pair(3, curses.COLOR_YELLOW, -1)
    curses.init_pair(4, curses.COLOR_RED, -1)
    curses.init_pair(5, curses.COLOR_WHITE, -1)
    curses.init_pair(6, curses.COLOR_BLUE, -1)


def header(window, title: str, subtitle: str = "") -> int:
    window.erase()
    height, width = window.getmaxyx()
    safe_add(window, 0, 2, "FRONTIER  /  SEED LAB", curses.color_pair(1) | curses.A_BOLD)
    safe_add(window, 1, 2, title, curses.color_pair(5) | curses.A_BOLD)
    if subtitle:
        safe_add(window, 2, 2, subtitle, curses.color_pair(6))
    safe_add(window, 3, 1, "-" * max(0, width - 3), curses.color_pair(1))
    if height > 2:
        window.refresh()
    return 5


def choose(window, title: str, options: list[str], subtitle: str = "Arrow keys / j-k move  Enter select  Esc back") -> int | None:
    if not options:
        return None
    selected = 0
    top = 0
    while True:
        start = header(window, title, subtitle)
        height, width = window.getmaxyx()
        visible = max(1, height - start - 3)
        if selected < top:
            top = selected
        elif selected >= top + visible:
            top = selected - visible + 1
        for index in range(top, min(len(options), top + visible)):
            attr = curses.color_pair(1) | curses.A_BOLD if index == selected else curses.color_pair(5)
            prefix = "> " if index == selected else "  "
            safe_add(window, start + index - top, 3, prefix + options[index], attr)
        safe_add(window, height - 2, 2, f"{selected + 1}/{len(options)}", curses.color_pair(6))
        window.refresh()
        key = window.getch()
        if key in (curses.KEY_UP, ord("k")):
            selected = (selected - 1) % len(options)
        elif key in (curses.KEY_DOWN, ord("j")):
            selected = (selected + 1) % len(options)
        elif key in (curses.KEY_ENTER, 10, 13):
            return selected
        elif key in (27, ord("q"), ord("Q")):
            return None


def message(window, title: str, body: str, error: bool = False) -> None:
    window.timeout(-1)
    start = header(window, title)
    height, width = window.getmaxyx()
    color = curses.color_pair(4) if error else curses.color_pair(5)
    y = start
    for paragraph in body.splitlines() or [""]:
        words = paragraph.split()
        line = ""
        for word in words:
            if line and len(line) + len(word) + 1 >= width - 6:
                safe_add(window, y, 3, line, color)
                y += 1
                line = word
            else:
                line = f"{line} {word}".strip()
        if line and y < height - 3:
            safe_add(window, y, 3, line, color)
            y += 1
        if y >= height - 3:
            break
    safe_add(window, height - 2, 2, "Press any key to continue", curses.color_pair(3))
    window.refresh()
    window.getch()


def prompt(window, title: str, label: str, initial: str = "") -> str | None:
    window.timeout(-1)
    start = header(window, title)
    height, width = window.getmaxyx()
    safe_add(window, start, 3, label, curses.color_pair(5))
    safe_add(window, start + 2, 3, "> ", curses.color_pair(1) | curses.A_BOLD)
    window.refresh()
    curses.echo()
    curses.curs_set(1)
    try:
        raw = window.getstr(start + 2, 5, max(1, width - 8))
    except curses.error:
        raw = b""
    finally:
        curses.noecho()
        curses.curs_set(0)
    value = raw.decode("utf-8", errors="replace").strip()
    return value or (initial if initial else None)


def normalize_seed_input(value: str) -> str | None:
    normalized = unicodedata.normalize("NFKC", value).strip()
    normalized = normalized.translate(str.maketrans({"−": "-", "–": "-", "—": "-", "﹣": "-"}))
    normalized = normalized.lstrip(":").strip().replace(",", "").replace("_", "")
    normalized = "".join(normalized.split())
    if not re.fullmatch(r"[+-]?\d+", normalized):
        return None
    number = int(normalized)
    if not -(1 << 63) <= number <= (1 << 63) - 1:
        return None
    return str(number)


def confirm(window, title: str, details: str) -> bool:
    selected = 0
    while True:
        start = header(window, title, "Review workload and effects before continuing")
        height, width = window.getmaxyx()
        content_width = max(20, width - 8)
        wrapped = []
        for paragraph in details.splitlines():
            wrapped.extend(textwrap.wrap(paragraph, content_width) if paragraph else [""])
        detail_limit = max(1, height - start - 7)
        for index, line in enumerate(wrapped[:detail_limit]):
            safe_add(window, start + index, 3, line, curses.color_pair(5))
        if len(wrapped) > detail_limit:
            safe_add(window, start + detail_limit - 1, 3, "...", curses.color_pair(3))
        options_y = height - 5
        options = ["No, go back", "Yes, continue"]
        for index, option in enumerate(options):
            attr = curses.color_pair(1) | curses.A_BOLD if index == selected else curses.color_pair(5)
            safe_add(window, options_y + index, 3, ("> " if index == selected else "  ") + option, attr)
        safe_add(window, height - 2, 2, "Arrows / j-k move  Enter select  Esc cancel  (default: No)", curses.color_pair(6))
        window.refresh()
        key = window.getch()
        if key in (curses.KEY_UP, curses.KEY_DOWN, ord("j"), ord("k")):
            selected = 1 - selected
        elif key in (curses.KEY_ENTER, 10, 13):
            return selected == 1
        elif key in (27, ord("q"), ord("Q")):
            return False


def busy_command(window, title: str, command: tuple[str, ...], timeout: float | None = None) -> tuple[int, str]:
    env = os.environ.copy()
    env["SEED_LAB_UI"] = "1"
    proc = subprocess.Popen(
        [str(CLI), *command], cwd=ROOT.parent, env=env,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    started = time.monotonic()
    while proc.poll() is None:
        start = header(window, title, "The server console remains independent; closing this UI will not stop Paper.")
        elapsed = int(time.monotonic() - started)
        safe_add(window, start, 3, f"Working... {elapsed}s", curses.color_pair(3))
        safe_add(window, start + 2, 3, "Please wait for the command to finish.", curses.color_pair(5))
        window.refresh()
        time.sleep(0.25)
        if timeout and time.monotonic() - started > timeout:
            proc.terminate()
            output, _ = proc.communicate(timeout=5)
            return 124, output + "\nCommand timed out."
    output, _ = proc.communicate()
    return proc.returncode or 0, clean(output)


def size_choice(window, max_radius: int, allow_pilot: bool = False) -> int | None:
    options = [size for size in SIZES if size // 2 <= max_radius]
    labels = [f"{size:,} x {size:,} blocks" for size in options]
    if allow_pilot and max_radius < 512:
        pilot_size = max_radius * 2
        options.insert(0, pilot_size)
        labels.insert(0, f"Existing pilot footprint: {pilot_size:,} x {pilot_size:,} blocks")
    if not options:
        message(window, "World size unavailable", "This candidate was staged below the smallest inspection size. Add a new candidate with a larger selected size; no world data was changed.", True)
        return None
    selection = choose(window, "Choose inspection size", labels, "Dimensions are blocks; this approval controls generation workload.")
    return options[selection] if selection is not None else None


def estimate_text(size: int) -> str:
    chunks, estimate_value = estimate(size)
    return f"Expected approximately {chunks:,} chunks. {estimate_value}."


def load_saved_chunks(candidate_id: str) -> int | None:
    return chunks_saved(candidate_id)


def candidates_screen(window, allow_manage: bool = True) -> str | None:
    while True:
        rows = candidates()
        options = [
            f"{row['id']:<23} seed {row['seed']:<22} {world_dimension(row['id']):<22} {row['status']}"
            for row in rows
        ] + ["+ Add a new seed candidate", "Back"]
        index = choose(window, "Registered candidates", options, "Enter candidate to create, select or manage  Esc back")
        if index is None or index == len(rows) + 1:
            return None
        if index == len(rows):
            add_candidate(window)
            continue
        row = rows[index]
        unprepared = not (CANDIDATES / f"{row['id']}.meta").exists()
        actions = ["Create world from this seed"] if unprepared else []
        actions.append("Select candidate")
        if allow_manage:
            actions.extend(["Retain candidate", "Rename candidate", "Delete candidate"])
        actions.append("Back")
        action = choose(window, row["id"], actions, f"Seed {row['seed']}  /  {world_dimension(row['id'])}  /  {row['status']}")
        if action is None or actions[action] == "Back":
            continue
        action_name = actions[action]
        if action_name == "Create world from this seed":
            if not confirm(window, "Create candidate world", f"Stage {row['id']} with its registered seed and datapacks? This only prepares the candidate files; it does not generate terrain or create chunks."):
                continue
            try:
                with operation_lock():
                    result = run_cli("create", row["id"])
                message(window, "Candidate prepared" if result.returncode == 0 else "Candidate could not be prepared", clean(result.stdout), result.returncode != 0)
            except (RuntimeError, subprocess.TimeoutExpired) as exc:
                message(window, "Candidate could not be prepared", str(exc), True)
        elif action_name == "Select candidate":
            if not confirm(window, "Select candidate", f"Select {row['id']} (seed {row['seed']})? Paper must be stopped before switching."):
                continue
            try:
                with operation_lock():
                    result = run_cli("select", row["id"])
                message(window, "Candidate selected" if result.returncode == 0 else "Selection failed", clean(result.stdout), result.returncode != 0)
            except (RuntimeError, subprocess.TimeoutExpired) as exc:
                message(window, "Selection failed", str(exc), True)
            if not allow_manage:
                return row["id"]
        elif action_name == "Retain candidate":
            try:
                with operation_lock():
                    result = run_cli("retain", row["id"])
                message(window, "Candidate retained" if result.returncode == 0 else "Retain failed", clean(result.stdout), result.returncode != 0)
            except RuntimeError as exc:
                message(window, "Retain failed", str(exc), True)
        elif action_name == "Rename candidate":
            new_name = prompt(window, "Rename candidate", "New candidate name (lowercase letters, digits, hyphens, underscores):")
            if not new_name:
                continue
            new_name = re.sub(r"[^a-z0-9_-]+", "-", new_name.lower()).strip("-_")[:41]
            if not new_name or not confirm(window, "Confirm rename", f"Rename {row['id']} to {new_name}? Paper must be stopped; world and cache data will be moved, not deleted."):
                continue
            try:
                with operation_lock():
                    result = run_cli("rename", row["id"], new_name)
                message(window, "Candidate renamed" if result.returncode == 0 else "Rename failed", clean(result.stdout), result.returncode != 0)
            except (RuntimeError, subprocess.TimeoutExpired) as exc:
                message(window, "Rename failed", str(exc), True)
        elif action_name == "Delete candidate":
            if not confirm(window, "Delete candidate", f"Permanently remove {row['id']} from the seed register and delete its world, BlueMap tiles, DH cache and metadata? This cannot be undone."):
                continue
            typed = prompt(window, "Confirm deletion", f"Type y to permanently delete {row['id']} (anything else cancels):")
            try:
                with operation_lock():
                    has_candidate_files = (
                        (CANDIDATES / f"{row['id']}.meta").exists()
                        or (SERVER / row["id"]).exists()
                        or (SERVER / "web/maps" / row["id"].replace("-", "_")).exists()
                        or (SERVER / "plugins/DHSupport" / f"{row['id']}.sqlite").exists()
                        or (SERVER / "plugins/BlueMap/maps" / f"{row['id']}.conf").exists()
                        or (SERVER / "plugins/BlueMap/maps" / f"{row['id']}-nether.conf").exists()
                        or (SERVER / "plugins/BlueMap/maps" / f"{row['id']}-end.conf").exists()
                    )
                    if server_running() and (selected_id() == row["id"] or has_candidate_files):
                        if not stop_active_server(window, locked=True):
                            continue
                    result = run_cli("remove", row["id"], input_text=f"{typed or ''}\n")
                message(window, "Candidate deleted" if result.returncode == 0 else "Deletion cancelled/failed", clean(result.stdout), result.returncode != 0)
            except (RuntimeError, subprocess.TimeoutExpired) as exc:
                message(window, "Deletion failed", str(exc), True)


def add_candidate(window) -> None:
    name = prompt(window, "Add a new seed", "Candidate name:")
    if not name:
        return
    candidate_id = re.sub(r"[^a-z0-9_-]+", "-", name.lower()).strip("-_")[:41]
    if not candidate_id:
        message(window, "Invalid name", "Use at least one letter or number in the candidate name.", True)
        return
    raw_seed = prompt(window, "Add a new seed", "Minecraft seed (signed 64-bit integer):")
    seed = normalize_seed_input(raw_seed or "")
    if seed is None:
        message(window, "Invalid seed", f"Received {raw_seed!r}. Enter a signed 64-bit integer from -9223372036854775808 to 9223372036854775807. No files were staged.", True)
        return
    size = size_choice(window, 2048)
    if size is None:
        return
    details = f"Candidate {candidate_id}\nSeed {seed}\nDimensions {size:,} x {size:,} blocks\n{estimate_text(size)}\nOnly datapacks and metadata will be staged; no chunks will be generated."
    if not confirm(window, "Review candidate", details):
        return
    try:
        with operation_lock():
            result = run_cli("create", candidate_id, seed, str(size // 2))
        message(window, "Candidate staged" if result.returncode == 0 else "Could not add seed", clean(result.stdout), result.returncode != 0)
    except (RuntimeError, subprocess.TimeoutExpired) as exc:
        message(window, "Could not add seed", str(exc), True)


def stop_active_server(window, locked: bool = False) -> bool:
    if not server_running():
        return True
    chunky_active, map_active, dh_active = current_work_status(selected_id())
    if chunky_active or map_active or dh_active:
        message(window, "Active processing prevents stopping", "Chunky, BlueMap, or DH Support reports active work. Pause/cancel it from the monitor first; Paper was left running.", True)
        return False
    if not confirm(window, "Stop Minecraft server", "Request a clean Paper stop and wait for saved dimensions? This does not delete the world."):
        return False
    try:
        if locked:
            result = run_cli("stop")
        else:
            with operation_lock():
                result = run_cli("stop")
        if result.returncode != 0:
            message(window, "Stop failed", clean(result.stdout), True)
            return False
    except (RuntimeError, subprocess.TimeoutExpired) as exc:
        message(window, "Stop failed", str(exc), True)
        return False
    deadline = time.monotonic() + 120
    while server_running() and time.monotonic() < deadline:
        start = header(window, "Stopping Paper", "Waiting for the Minecraft server to save all dimensions.")
        safe_add(window, start, 3, "The server process is independent of this console.", curses.color_pair(3))
        window.refresh()
        time.sleep(0.5)
    if server_running():
        message(window, "Stop still in progress", f"Paper has not released port {MINECRAFT_PORT} yet. The server was not killed; check the Paper log before switching worlds.", True)
        return False
    message(window, "Server stopped", "Paper stopped cleanly; saved world data is preserved.")
    return True


def server_menu(window) -> None:
    running = server_running()
    options = ["Stop Paper cleanly", "Back"] if running else ["Start Paper", "Back"]
    selected = choose(window, "Minecraft server", options, f"Paper at {MINECRAFT_HOST}:{MINECRAFT_PORT} is {'running' if running else 'stopped'}")
    if selected is None or selected == len(options) - 1:
        return
    if running:
        stop_active_server(window)
        return
    try:
        with operation_lock():
            code, output = busy_command(window, "Starting Paper", ("start",), timeout=240)
        message(window, "Paper ready" if code == 0 else "Paper did not start", output, code != 0)
    except (RuntimeError, subprocess.TimeoutExpired) as exc:
        message(window, "Paper did not start", str(exc), True)


def current_work_status(candidate_id: str) -> tuple[bool, bool, bool]:
    if not server_running():
        return False, False, False
    chunky, _ = parse_chunky(console_query("chunky progress", 1.5))
    map_state, _, map_active = parse_map(console_query("bluemap", 1.5))
    recent = read_log()
    latest_start = recent.rfind("Generating LODs for view distance")
    latest_done = recent.rfind("Generation is complete.")
    dh_active = latest_start > latest_done and latest_start >= 0
    try:
        radius = int((STATE / "active-radius-blocks").read_text().strip())
    except (OSError, ValueError):
        radius = int(read_meta(candidate_id).get("radius_blocks", "0"))
    task_state, _, _ = chunky_history(radius)
    chunky_busy = chunky.startswith("Running:") or "paused" in chunky.lower() or task_state == "paused"
    return chunky_busy, map_active or "render thread active" in map_state.lower(), dh_active


def refuse_if_busy(window, candidate_id: str) -> bool:
    chunky_active, map_active, dh_active = current_work_status(candidate_id)
    if chunky_active or map_active or dh_active:
        message(window, "Another task is active", "Chunky, BlueMap, or DH Support is already processing this world. Monitor or cancel that task before starting another operation.", True)
        return True
    return False


def ensure_candidate_active(window, candidate_id: str) -> bool:
    if server_running() and selected_id() != candidate_id:
        chunky_active, map_active, dh_active = current_work_status(selected_id())
        if chunky_active or map_active or dh_active:
            message(window, "Active work prevents switching", "Chunky, BlueMap, or DH still reports active processing for the current world. Finish, pause, or cancel that work before switching; Paper was left running.", True)
            return False
        if not stop_active_server(window, locked=True):
            return False
    if not server_running() and selected_id() != candidate_id:
        result = run_cli("select", candidate_id)
        if result.returncode != 0:
            message(window, "Candidate activation failed", clean(result.stdout), True)
            return False
    if not server_running():
        code, output = busy_command(window, "Starting Paper", ("start",), timeout=240)
        if code != 0:
            message(window, "Paper did not start", output, True)
            return False
    if selected_id() != candidate_id:
        message(window, "Wrong world active", f"Paper is running {selected_id()}, not {candidate_id}. No generation was started.", True)
        return False
    return True


def persist_active_radius(radius: int) -> None:
    (STATE / "active-radius-blocks").write_text(f"{radius}\n")


def process_keys(window, stage: str, candidate_id: str, paused: bool) -> tuple[str, bool]:
    key = window.getch()
    if key in (ord("q"), ord("Q"), 27):
        return "detach", paused
    if key in (ord("p"), ord("P")):
        if stage == "chunky":
            command = "resume" if paused else "pause"
            result = run_cli(command)
            return ("continue" if result.returncode == 0 else "error"), not paused
        if stage == "bluemap":
            command = "bluemap unfreeze" if paused else "bluemap freeze"
            map_id = candidate_id.replace("-", "_")
            result = run_cli("send", f"{command} {map_id}")
            if result.returncode == 0 and paused:
                run_cli("send", f"bluemap update {map_id}")
            return ("continue" if result.returncode == 0 else "error"), not paused
    if key in (ord("r"), ord("R")) and paused and stage == "chunky":
        result = run_cli("resume")
        return ("continue" if result.returncode == 0 else "error"), False
    if key in (ord("c"), ord("C")):
        if stage == "chunky":
            run_cli("cancel")
        elif stage == "bluemap":
            run_cli("send", f"bluemap freeze {candidate_id.replace('-', '_')}")
        elif stage == "dh":
            run_cli("lod-stop")
        return "cancel", paused
    return "", paused


def stage_screen(window, title: str, message_text: str, stage: str, candidate_id: str, paused: bool = False, status: str = "") -> None:
    start = header(window, title, message_text)
    height, _ = window.getmaxyx()
    color = curses.color_pair(3) if paused else curses.color_pair(2)
    safe_add(window, start, 3, status or "Waiting for the plugin to report status...", color)
    controls = "p pause  /  r resume  /  c cancel and preserve completed work  /  q detach UI"
    if stage == "dh":
        controls = "c cancel LOD task  /  q detach UI  (DH pause/resume is not supported by this plugin)"
    elif stage == "bluemap":
        controls = "p freeze/unfreeze  /  c cancel by freezing map  /  q detach UI"
    safe_add(window, height - 2, 2, controls, curses.color_pair(6))
    window.refresh()


def monitor_chunky(window, candidate_id: str, radius: int, offset: int, initially_paused: bool = False) -> str:
    write_prep(candidate_id, radius, "chunky", offset)
    history_state, history_chunks, history_time = chunky_history(radius)
    seen_start = initially_paused or history_state in ("started", "paused")
    paused = initially_paused
    last_query = 0.0
    last_persist = time.monotonic()
    last_output = ""
    started = time.monotonic()
    estimated_chunks, _ = estimate(radius * 2)
    cps = measured_cps() or 8.5
    timeout = max(600, estimated_chunks / cps * 2 + 600)
    window.timeout(350)
    while True:
        appended = read_log(offset)
        if appended:
            offset += len(appended.encode("utf-8", errors="replace"))
            lines = appended.splitlines()
            for line in lines:
                if "[Chunky]" in line and "Task running" in line:
                    seen_start = True
                    last_output = line.split("]", 1)[-1].strip()
                if "[Chunky]" in line and "Task finished" in line and "100.00%" in line:
                    write_prep(candidate_id, radius, "chunky", offset)
                    window.timeout(-1)
                    return "complete"
                if "[Chunky]" in line and re.search(r"\b(error|failed|exception)\b", line, re.I):
                    window.timeout(-1)
                    message(window, "Terrain generation failed", line, True)
                    return "failed"
        now = time.monotonic()
        if now - last_query > 3:
            last_query = now
            current = console_query("chunky progress", 1.2)
            if "Task running" in current:
                seen_start = True
                paused = False
                last_output = parse_chunky(current)[0] + "; " + parse_chunky(current)[1]
            else:
                history_state, history_chunks, history_time = chunky_history(radius)
                if history_state == "paused":
                    seen_start = True
                    paused = True
                    count_text = f" at {history_chunks:,} chunks" if history_chunks is not None else ""
                    duration_text = f" after {history_time}" if history_time else ""
                    last_output = f"Paused by Chunky{count_text}{duration_text}; press p to resume"
                elif history_state == "completed":
                    write_prep(candidate_id, radius, "bluemap", log_offset())
                    window.timeout(-1)
                    return "complete"
                elif seen_start and "No tasks running" in current:
                    time.sleep(0.2)
        if time.monotonic() - last_persist > 5:
            write_prep(candidate_id, radius, "chunky", offset)
            last_persist = time.monotonic()
        if not paused and time.monotonic() - started > timeout:
            window.timeout(-1)
            message(window, "Terrain generation timed out", "Chunky did not report completion within twice the estimate plus ten minutes. The task was not force-killed; inspect the server log and resume or cancel safely.", True)
            return "failed"
        stage_screen(window, "Terrain generation", f"Chunky is processing {candidate_id} ({radius * 2:,} x {radius * 2:,} blocks).", "chunky", candidate_id, paused, last_output)
        was_paused = paused
        action, paused = process_keys(window, "chunky", candidate_id, paused)
        if action == "cancel":
            write_prep(candidate_id, radius, "cancelled", offset)
            window.timeout(-1)
            return "cancelled"
        if action == "detach":
            write_prep(candidate_id, radius, "chunky", offset)
            window.timeout(-1)
            return "detached"
        if action == "error":
            window.timeout(-1)
            message(window, "Chunky control failed", "The plugin did not accept the requested pause/resume command. Check recent logs; no later stage was started.", True)
            return "failed"
        if action == "continue":
            last_output = "Paused" if paused else "Resumed"
            if was_paused and not paused:
                started = time.monotonic()


def monitor_bluemap(window, candidate_id: str, radius: int, offset: int, already_started: bool = False) -> str:
    map_id = candidate_id.replace("-", "_")
    write_prep(candidate_id, radius, "bluemap", offset)
    last_query = 0.0
    status_text = "Starting BlueMap update..."
    paused = False
    ready_count = 0
    last_ready_at = 0.0
    started = time.monotonic()
    window.timeout(350)
    while True:
        now = time.monotonic()
        request_log = read_log(offset)
        request_confirmed = already_started or (
            f"Created new update-task for map {map_id}" in request_log
            or f"Nothing changed" in request_log
        )
        if now - last_query > 2.0:
            last_query = now
            output = console_query("bluemap", 1.5)
            state, eta, active = parse_map(output)
            if state != "No status response":
                status_text = f"{state}; {eta}".rstrip("; ")
                if request_confirmed and "maps are updated" in output and not active:
                    if ready_count and now - last_ready_at >= 1.5:
                        write_prep(candidate_id, radius, "dh", log_offset())
                        window.timeout(-1)
                        return "complete"
                    ready_count += 1
                    last_ready_at = now
                else:
                    ready_count = 0
        if time.monotonic() - started > 60 and not request_confirmed:
            write_prep(candidate_id, radius, "failed", log_offset())
            window.timeout(-1)
            message(window, "BlueMap did not confirm the update", f"No update-task acknowledgement was logged for {map_id}. DH was not started; inspect Paper logs.", True)
            return "failed"
        stage_screen(window, "BlueMap rendering", f"Rendering candidate map {map_id}.", "bluemap", candidate_id, paused, status_text)
        action, paused = process_keys(window, "bluemap", candidate_id, paused)
        if action == "cancel":
            write_prep(candidate_id, radius, "cancelled", log_offset())
            window.timeout(-1)
            return "cancelled"
        if action == "detach":
            write_prep(candidate_id, radius, "bluemap", log_offset())
            window.timeout(-1)
            return "detached"
        if action == "error":
            window.timeout(-1)
            message(window, "BlueMap control failed", "BlueMap did not accept the freeze/unfreeze command. The world and generated chunks are preserved.", True)
            return "failed"


def reload_bluemap(window, candidate_id: str) -> tuple[bool, bool]:
    status = console_query("bluemap", timeout=1.0)
    state, _, active = parse_map(status)
    if state != "No status response":
        return True, active
    offset = log_offset()
    result = run_cli("send", "bluemap reload")
    if result.returncode != 0:
        message(window, "BlueMap reload command failed", clean(result.stdout), True)
        return False, False
    started = time.monotonic()
    map_id = candidate_id.replace("-", "_")
    while time.monotonic() - started < 90:
        fresh = read_log(offset)
        if "There are no valid maps configured" in fresh:
            message(window, "BlueMap still has no valid maps", f"BlueMap rejected the candidate config for {map_id}. Check the map files in plugins/BlueMap/maps; no later stage was started.", True)
            return False, False
        status = console_query("bluemap", timeout=1.0)
        state, _, active = parse_map(status)
        if state != "No status response":
            return True, active
        stage_screen(window, "Reloading BlueMap", f"Loading map configs for {candidate_id} before rendering.", "bluemap", candidate_id, False, state)
        window.timeout(100)
        key = window.getch()
        window.timeout(350)
        if key in (ord("q"), ord("Q"), 27):
            message(window, "BlueMap reload continues", "Paper was not stopped. Reopen preparation to continue after BlueMap finishes loading.")
            return False, False
        time.sleep(0.5)
    message(window, "BlueMap did not become ready", "BlueMap did not report a valid map status within 90 seconds. Chunky is complete; DH was not started.", True)
    return False, False


def monitor_dh(window, candidate_id: str, radius: int, offset: int, already_started: bool = False) -> str:
    write_prep(candidate_id, radius, "dh", offset)
    started = time.monotonic()
    last_query = 0.0
    status_text = "Waiting for DH Support..."
    seen_start = already_started
    window.timeout(350)
    while True:
        appended = read_log(offset)
        if appended:
            offset += len(appended.encode("utf-8", errors="replace"))
            if "Generating LODs for view distance" in appended:
                seen_start = True
            if seen_start and "Generation is complete." in appended:
                write_prep(candidate_id, radius, "complete", offset)
                window.timeout(-1)
                return "complete"
            if seen_start and re.search(r"\[.*(?:ERROR|Exception|failed).*\]", appended, re.I):
                window.timeout(-1)
                message(window, "Distant Horizons preparation failed", appended[-1200:], True)
                return "failed"
        if time.monotonic() - last_query > 3:
            last_query = time.monotonic()
            output = console_query(f"dhs pregen status {candidate_id}", 1.2)
            state, _, active = parse_dh(output)
            if state != "No status response":
                status_text = state
                if "Generating LODs for view distance" in output:
                    seen_start = True
                if seen_start and "Generation is complete." in output:
                    write_prep(candidate_id, radius, "complete", offset + len(output.encode()))
                    window.timeout(-1)
                    return "complete"
        if time.monotonic() - started > 8 * 3600:
            window.timeout(-1)
            message(window, "DH preparation still running", "No completion was reported after eight hours. The server task was left alone; inspect status and resume monitoring.", True)
            return "failed"
        stage_screen(window, "Distant Horizons preparation", f"Preparing bounded LOD data for {candidate_id}.", "dh", candidate_id, False, status_text)
        action, _ = process_keys(window, "dh", candidate_id, False)
        if action == "cancel":
            write_prep(candidate_id, radius, "cancelled", offset)
            window.timeout(-1)
            return "cancelled"
        if action == "detach":
            write_prep(candidate_id, radius, "dh", offset)
            window.timeout(-1)
            return "detached"


def choose_candidate_size(window, title: str) -> tuple[dict[str, str], int] | None:
    rows = candidates()
    if not rows:
        message(window, title, "No candidates are registered.")
        return None
    options = [f"{row['id']:<23} seed {row['seed']:<22} up to {int(row['radius']) * 2:,} x {int(row['radius']) * 2:,} blocks" for row in rows]
    index = choose(window, title, options, "Choose a prepared candidate; no world is selected or generated yet.")
    if index is None:
        return None
    row = rows[index]
    try:
        maximum = int(row["radius"])
    except ValueError:
        maximum = 0
    size = size_choice(window, maximum, allow_pilot=True)
    return (row, size) if size else None


def prepare_world(window, resume: bool = False) -> None:
    saved = read_prep() if resume else {}
    if saved and saved.get("stage") not in ("complete", "cancelled"):
        row = next((item for item in candidates() if item["id"] == saved.get("candidate")), None)
        if row and confirm(window, "Resume preparation", f"Resume {row['id']} at stage {saved.get('stage')} with {int(saved.get('radius', 128)) * 2:,} x {int(saved.get('radius', 128)) * 2:,} blocks? Existing plugin work and caches will be preserved."):
            candidate, radius = row, int(saved.get("radius", 128))
        else:
            return
    else:
        selected = choose_candidate_size(window, "Prepare World for Exploration")
        if not selected:
            return
        candidate, size = selected
        radius = size // 2
    count, estimate_value = estimate(radius * 2)
    details = (
        f"Candidate: {candidate['id']}\nSeed: {candidate['seed']}\n"
        f"Dimensions: {radius * 2:,} x {radius * 2:,} blocks\n"
        f"Approximate Chunky target: {count:,} chunks\n{estimate_value}\n\n"
        "The workflow will stop/switch Paper only if safe, then run Chunky, BlueMap and DH sequentially."
    )
    if not resume and not confirm(window, "Approve preparation workload", details):
        return
    try:
        with operation_lock():
            if not ensure_candidate_active(window, candidate["id"]):
                return
            if not resume and refuse_if_busy(window, candidate["id"]):
                return
            persist_active_radius(radius)
            current = read_prep() if resume else {}
            stage = current.get("stage", "chunky") if resume else "chunky"
            if stage in ("prepared", "stopped"):
                stage = "chunky"
            if stage == "failed":
                stage = "bluemap"
            offset = int(current.get("log_offset", log_offset())) if resume else log_offset()
            if stage == "chunky":
                saved_chunky = read_log(offset) if resume else ""
                if resume and re.search(r"\[Chunky\].*Task finished .*100\.00%", saved_chunky):
                    stage = "bluemap"
                history_state, history_chunks, history_time = chunky_history(radius) if resume else ("unknown", None, "")
                if resume and history_state == "completed":
                    stage = "bluemap"
                progress_status = console_query("chunky progress", 1.2) if resume and stage == "chunky" else ""
                initially_paused = resume and ("task paused" in progress_status.lower() or history_state == "paused")
                active_chunky = resume and (
                    any(marker in progress_status.lower() for marker in ("task running", "task paused"))
                    or history_state == "paused"
                )
                if stage == "chunky" and not active_chunky:
                    offset = log_offset()
                    write_prep(candidate["id"], radius, "chunky", offset)
                    code, output = busy_command(window, "Starting terrain generation", ("pregenerate", str(radius)), timeout=20)
                    if code != 0:
                        write_prep(candidate["id"], radius, "failed", offset)
                        message(window, "Chunky could not start", output, True)
                        return
                if stage == "chunky":
                    result = monitor_chunky(window, candidate["id"], radius, offset, initially_paused=initially_paused)
                    if result != "complete":
                        if result == "failed":
                            write_prep(candidate["id"], radius, "chunky", offset)
                        if result == "detached":
                            message(window, "Preparation detached", "Chunky continues independently. Reopen Prepare World for Exploration to resume monitoring.")
                        return
                    stage = "bluemap"
                    write_prep(candidate["id"], radius, "bluemap", log_offset())
            if stage == "bluemap":
                already_rendering = False
                if resume:
                    ready, already_rendering = reload_bluemap(window, candidate["id"])
                    if not ready:
                        write_prep(candidate["id"], radius, "bluemap", log_offset())
                        return
                offset = log_offset()
                if not already_rendering:
                    code, output = busy_command(window, "Starting BlueMap rendering", ("render",), timeout=15)
                    if code != 0:
                        write_prep(candidate["id"], radius, "bluemap", offset)
                        message(window, "BlueMap could not start", output, True)
                        return
                result = monitor_bluemap(window, candidate["id"], radius, offset, already_started=already_rendering)
                if result != "complete":
                    if result == "detached":
                        message(window, "Preparation detached", "BlueMap work continues independently. Reopen Prepare World for Exploration to resume monitoring.")
                    return
                stage = "dh"
            if stage == "dh":
                existing = read_prep()
                previous_offset = int(existing.get("log_offset", 0)) if resume else -1
                log_after_start = read_log(previous_offset) if previous_offset >= 0 else ""
                full_log = read_log()
                latest_start = full_log.rfind("Generating LODs for view distance")
                latest_done = full_log.rfind("Generation is complete.")
                if resume and "Generation is complete." in log_after_start:
                    stage = "complete"
                elif resume and latest_start > latest_done and latest_start >= 0:
                    result = monitor_dh(window, candidate["id"], radius, previous_offset, already_started=True)
                    if result != "complete":
                        if result == "detached":
                            message(window, "Preparation detached", "DH Support work continues independently. Reopen Prepare World for Exploration to resume monitoring.")
                        return
                    stage = "complete"
                else:
                    offset = log_offset()
                    write_prep(candidate["id"], radius, "dh", offset)
                    code, output = busy_command(window, "Starting Distant Horizons preparation", ("lod-start",), timeout=15)
                    if code != 0:
                        write_prep(candidate["id"], radius, "dh", offset)
                        message(window, "Distant Horizons could not start", output, True)
                        return
                    result = monitor_dh(window, candidate["id"], radius, offset)
                    if result != "complete":
                        return
            write_prep(candidate["id"], radius, "complete", log_offset())
            message(window, "World ready for exploration", f"{candidate['id']} is ready. Chunky completed, BlueMap reported all maps updated, and DH Support reported LOD generation complete.\n\nOpen BlueMap or launch Minecraft from the main menu.")
    except (RuntimeError, subprocess.TimeoutExpired, OSError) as exc:
        message(window, "Preparation stopped", f"{exc}\n\nNo later stage was started. Completed chunks, map tiles and DH cache are preserved.", True)


def generate_terrain(window) -> None:
    selected = choose_candidate_size(window, "Generate terrain")
    if not selected:
        return
    candidate, size = selected
    radius = size // 2
    count, estimated = estimate(size)
    if not confirm(window, "Approve terrain workload", f"Generate {candidate['id']}\nDimensions {size:,} x {size:,} blocks\nApproximate target {count:,} chunks\n{estimated}\nNo BlueMap or DH task will run simultaneously."):
        return
    try:
        with operation_lock():
            if not ensure_candidate_active(window, candidate["id"]):
                return
            if refuse_if_busy(window, candidate["id"]):
                return
            persist_active_radius(radius)
            offset = log_offset()
            code, output = busy_command(window, "Starting Chunky", ("pregenerate", str(radius)), timeout=20)
            if code != 0:
                message(window, "Chunky could not start", output, True)
                return
            result = monitor_chunky(window, candidate["id"], radius, offset)
            if result == "complete":
                write_prep(candidate["id"], radius, "complete", log_offset())
                message(window, "Terrain generation complete", "Chunky reported completion. Generated chunks remain saved; BlueMap and DH were not started.")
            elif result == "detached":
                message(window, "Terrain monitor detached", "Chunky continues independently. Reopen Prepare World for Exploration to resume monitoring.")
            elif result == "cancelled":
                message(window, "Terrain generation cancelled", "Chunky cancellation was requested. Already generated chunks remain saved.")
    except (RuntimeError, subprocess.TimeoutExpired, OSError) as exc:
        message(window, "Generation stopped", str(exc), True)


def monitor_screen(window) -> None:
    window.timeout(3500)
    while True:
        data = dashboard_data()
        start = header(window, "Environment dashboard", "Live values from Paper plugin responses, region files, process table, BlueMap and filesystem.")
        height, width = window.getmaxyx()
        rows = [
            ("PAPER", f"{data['server']}  |  {MINECRAFT_HOST}:{MINECRAFT_PORT}"),
            ("WORLD", f"{data['candidate']}  |  seed {data['seed']}  |  {data['dimensions']}"),
            ("SAVED", data["chunks"]),
            ("CHUNKY", data["terrain"]),
            ("BLUEMAP", data["map"]),
            ("DISTANT HORIZONS", data["dh"]),
            ("PLAYERS", data["players"]),
            ("PROCESS", f"{data['cpu']}  |  {data['memory']}"),
            ("DISK", data["disk"]),
        ]
        for index, (label, value) in enumerate(rows):
            y = start + index
            if y >= height - 3:
                break
            safe_add(window, y, 3, f"{label:<18}", curses.color_pair(1) | curses.A_BOLD)
            safe_add(window, y, 22, value, curses.color_pair(2) if "RUNNING" in value or "Complete" in value else curses.color_pair(5))
        safe_add(window, height - 2, 2, "r refresh now  /  q back", curses.color_pair(6))
        window.refresh()
        key = window.getch()
        if key in (ord("q"), ord("Q"), 27):
            window.timeout(-1)
            return


def render_map(window) -> None:
    if not server_running():
        message(window, "Paper is stopped", "Start the selected world before requesting a BlueMap update.", True)
        return
    candidate_id = selected_id()
    if not confirm(window, "Render BlueMap", f"Unfreeze and request a BlueMap update for {candidate_id}? Terrain generation is not started."):
        return
    try:
        with operation_lock():
            if refuse_if_busy(window, candidate_id):
                return
            offset = log_offset()
            write_prep(candidate_id, int(read_meta(candidate_id).get("radius_blocks", "128")), "bluemap", offset)
            code, output = busy_command(window, "Requesting BlueMap update", ("render",), timeout=15)
            if code != 0:
                message(window, "BlueMap request failed", output, True)
                return
            radius = int(read_meta(candidate_id).get("radius_blocks", "128"))
            result = monitor_bluemap(window, candidate_id, radius, offset)
            if result == "complete":
                write_prep(candidate_id, radius, "complete", log_offset())
                message(window, "BlueMap rendering complete", f"BlueMap reports all maps updated for {candidate_id}.")
            elif result == "detached":
                message(window, "BlueMap monitor detached", "The render task was left running. Reopen Prepare World for Exploration to resume monitoring.")
            elif result == "cancelled":
                message(window, "BlueMap update cancelled", "The map was frozen; completed tiles and generated chunks are preserved.")
    except (RuntimeError, subprocess.TimeoutExpired) as exc:
        message(window, "BlueMap request failed", str(exc), True)


def lod_menu(window) -> None:
    if not server_running():
        message(window, "Paper is stopped", "Start the selected world before generating LODs.", True)
        return
    candidate_id = selected_id()
    radius_file = STATE / "active-radius-blocks"
    try:
        radius = int(radius_file.read_text().strip()) if radius_file.exists() else int(read_meta(candidate_id).get("radius_blocks", "0"))
    except ValueError:
        radius = 0
    chunks = radius // 16
    if not confirm(window, "Generate Distant Horizons LODs", f"Generate DH LODs for {candidate_id}, bounded to a {radius * 2:,}-block square ({chunks}-chunk radius). Plugin configuration disables new Minecraft chunk generation."):
        return
    try:
        with operation_lock():
            if refuse_if_busy(window, candidate_id):
                return
            offset = log_offset()
            code, output = busy_command(window, "Starting DH Support", ("lod-start",), timeout=15)
            if code != 0:
                message(window, "DH task could not start", output, True)
                return
            result = monitor_dh(window, candidate_id, radius, offset)
            if result == "complete":
                message(window, "DH LOD generation complete", "The plugin reported completion. Existing cache and completed work are preserved.")
            elif result == "detached":
                message(window, "DH monitor detached", "The LOD task was left running. Reopen Prepare World for Exploration to resume monitoring.")
            elif result == "cancelled":
                message(window, "DH cancellation requested", "The stop command was sent. Completed LOD cache is preserved.")
    except (RuntimeError, subprocess.TimeoutExpired, OSError) as exc:
        message(window, "DH task failed", str(exc), True)


def logs_screen(window) -> None:
    window.timeout(-1)
    while True:
        height, width = window.getmaxyx()
        start = header(window, "Recent errors and logs", str(LOG.relative_to(ROOT.parent.parent)))
        try:
            lines = LOG.read_text(errors="replace").splitlines()
        except OSError as exc:
            lines = [f"Log unavailable: {exc}"]
        cleaned = [clean(line) for line in lines]
        filtered = [line for line in cleaned if re.search(r"WARN|ERROR|Exception|failed|Failure", line, re.I)]
        view = (filtered[-(height - start - 3):] if filtered else cleaned[-(height - start - 3):])
        for index, line in enumerate(view):
            safe_add(window, start + index, 2, line, curses.color_pair(4) if re.search(r"ERROR|Exception|failed", line, re.I) else curses.color_pair(5))
        safe_add(window, height - 2, 2, "e errors/warnings  /  a all recent lines  /  q back", curses.color_pair(6))
        window.refresh()
        key = window.getch()
        if key in (ord("q"), ord("Q"), 27):
            return
        if key in (ord("e"), ord("E")):
            continue
        if key in (ord("a"), ord("A")):
            filtered = []
            # A one-shot all-log view is displayed below and returns to the filter on the next key.
            start = header(window, "Recent server log", "Latest Paper console lines")
            for index, line in enumerate(cleaned[-(height - start - 3):]):
                safe_add(window, start + index, 2, line)
            safe_add(window, height - 2, 2, "Press any key to return", curses.color_pair(6))
            window.refresh()
            window.getch()


def open_browser(window) -> None:
    try:
        webbrowser.open(BLUE_MAP_URL, new=2)
        message(window, "BlueMap opened", f"{BLUE_MAP_URL}\nThe browser opens the local map service; it is not exposed publicly.")
    except Exception as exc:  # desktop browser integration is platform-specific
        message(window, "Could not open browser", f"Open this local URL manually: {BLUE_MAP_URL}\n{exc}", True)


def launch_prism(window) -> None:
    try:
        subprocess.Popen(
            ["prismlauncher", "--launch", INSTANCE, "--server", f"{MINECRAFT_HOST}:{MINECRAFT_PORT}", "--show-window"],
            cwd=ROOT.parent.parent,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        message(window, "Minecraft launch requested", f"Prism was asked to launch {INSTANCE} and connect to {MINECRAFT_HOST}:{MINECRAFT_PORT}. The game process is independent of this console.")
    except OSError as exc:
        message(window, "Could not launch Prism", str(exc), True)


def manage_worlds(window) -> None:
    candidates_screen(window, allow_manage=True)


def manage_nether(window) -> None:
    if not server_running():
        message(window, "Paper is stopped", "Start the selected world before managing Nether terrain or its BlueMap map.", True)
        return
    candidate_id = selected_id()
    if candidate_id == "world":
        message(window, "No candidate selected", "Select the active seed candidate before managing Nether terrain.", True)
        return
    radius = int(read_meta(candidate_id).get("radius_blocks", "2048"))
    while True:
        nether_status = console_query("chunky progress", 1.2)
        options = [
            "Start or resume Nether terrain",
            "Pause Nether terrain",
            "Cancel Nether terrain",
            "Monitor Nether progress",
            "Render Nether BlueMap",
            "Back",
        ]
        action = choose(window, "Nether terrain and BlueMap", options,
                        f"Candidate {candidate_id}  /  {radius * 2:,} x {radius * 2:,} blocks  /  real-time Nether controls")
        if action is None or action == len(options) - 1:
            return
        try:
            with operation_lock():
                if action == 0:
                    if "Task running for minecraft:the_nether" in nether_status:
                        message(window, "Nether task already running", "Chunky is already generating the Nether. Use Monitor Nether progress or Pause Nether terrain.", True)
                        continue
                    if "Task paused for minecraft:the_nether" in nether_status:
                        result = run_cli("nether-resume")
                    else:
                        if not confirm(window, "Start Nether terrain", f"Start a {radius * 2:,} x {radius * 2:,}-block Nether square for {candidate_id}? The Overworld task and map are not restarted."):
                            continue
                        result = run_cli("nether-pregenerate", str(radius))
                    message(window, "Nether terrain control requested" if result.returncode == 0 else "Nether control failed", clean(result.stdout), result.returncode != 0)
                elif action == 1:
                    result = run_cli("nether-pause")
                    message(window, "Nether pause requested" if result.returncode == 0 else "Pause failed", clean(result.stdout), result.returncode != 0)
                elif action == 2:
                    if not confirm(window, "Cancel Nether terrain", "Cancel Nether Chunky only? Completed Nether chunks are preserved."):
                        continue
                    result = run_cli("nether-cancel")
                    message(window, "Nether cancellation requested" if result.returncode == 0 else "Cancellation failed", clean(result.stdout), result.returncode != 0)
                elif action == 3:
                    result = run_cli("nether-progress")
                    message(window, "Nether progress", clean(result.stdout), result.returncode != 0)
                elif action == 4:
                    if not confirm(window, "Render Nether BlueMap", f"Unfreeze and update the Nether map for {candidate_id}? This does not generate Nether chunks."):
                        continue
                    result = run_cli("nether-render")
                    message(window, "Nether render update requested" if result.returncode == 0 else "Nether render failed", clean(result.stdout), result.returncode != 0)
        except (RuntimeError, subprocess.TimeoutExpired) as exc:
            message(window, "Nether control failed", str(exc), True)


def main(stdscr) -> None:
    global PILOT_CPS
    initialize_colors()
    curses.curs_set(0)
    stdscr.keypad(True)
    PILOT_CPS = measured_cps()
    menu = [
        "Environment dashboard",
        "Browse registered seed candidates",
        "Create / add a new seed",
        "Select a candidate world",
        "Start or stop Minecraft server",
        "Generate terrain",
        "Monitor generation progress",
        "Render BlueMap",
        "Manage Nether terrain and map",
        "Generate Distant Horizons LODs",
        "Open BlueMap in browser",
        "Launch dedicated Prism Minecraft instance",
        "Manage saved candidate worlds",
        "View recent errors and logs",
        "Prepare World for Exploration",
        "Exit",
    ]
    while True:
        current = selected_id()
        status = f"Paper {'RUNNING' if server_running() else 'STOPPED'}  /  selected {current}"
        index = choose(stdscr, "Management console", menu, status + "  /  Arrow keys move  Enter select")
        if index is None or index == len(menu) - 1:
            return
        if index == 0:
            monitor_screen(stdscr)
        elif index == 1:
            candidates_screen(stdscr, allow_manage=True)
        elif index == 2:
            add_candidate(stdscr)
        elif index == 3:
            candidates_screen(stdscr, allow_manage=False)
        elif index == 4:
            server_menu(stdscr)
        elif index == 5:
            generate_terrain(stdscr)
        elif index == 6:
            monitor_screen(stdscr)
        elif index == 7:
            render_map(stdscr)
        elif index == 8:
            manage_nether(stdscr)
        elif index == 9:
            lod_menu(stdscr)
        elif index == 10:
            open_browser(stdscr)
        elif index == 11:
            launch_prism(stdscr)
        elif index == 12:
            manage_worlds(stdscr)
        elif index == 13:
            logs_screen(stdscr)
        elif index == 14:
            saved = read_prep()
            prepare_world(stdscr, resume=bool(saved and saved.get("stage") not in ("complete", "cancelled")))


def entrypoint() -> int:
    try:
        descriptor = ui_lock()
    except RuntimeError as exc:
        print(f"seed-lab: {exc}", file=sys.stderr)
        return 2
    try:
        curses.wrapper(main)
    except KeyboardInterrupt:
        print("\nSeed-lab console closed. Paper and plugin tasks were not stopped.")
    finally:
        os.close(descriptor)
    return 0


if __name__ == "__main__":
    raise SystemExit(entrypoint())