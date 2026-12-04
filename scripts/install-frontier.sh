#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
DEFAULT_CONFIG="$PROJECT_ROOT/frontier/config.env"
CONFIG_FILE="${SEED_LAB_CONFIG:-$DEFAULT_CONFIG}"
if [[ ! -f "$CONFIG_FILE" ]]; then
  cp "$PROJECT_ROOT/frontier/config.env.example" "$CONFIG_FILE"
  printf 'Created %s; review it before continuing.\n' "$CONFIG_FILE"
fi
set -a
source "$CONFIG_FILE"
set +a

DATA_ROOT="${SEED_LAB_DATA_DIR:-$PROJECT_ROOT/frontier}"
SERVER_DIR="${SEED_LAB_SERVER_DIR:-$DATA_ROOT/server}"
DATAPACKS_DIR="${SEED_LAB_DATAPACKS_DIR:-$DATA_ROOT/datapacks}"
CANDIDATES_DIR="${SEED_LAB_CANDIDATES_DIR:-$DATA_ROOT/candidates}"
REGISTRY="${SEED_LAB_REGISTRY:-$DATA_ROOT/candidates.tsv}"
STATE_DIR="${SEED_LAB_STATE_DIR:-$DATA_ROOT/state}"
LOG_DIR="$(dirname -- "${SEED_LAB_LOG_FILE:-$DATA_ROOT/logs/paper-console.log}")"
JAVA="${SEED_LAB_JAVA:-}"
if [[ -z "$JAVA" ]]; then
  if [[ -n "${JAVA_HOME:-}" && -x "$JAVA_HOME/bin/java" ]]; then JAVA="$JAVA_HOME/bin/java"
  elif command -v java >/dev/null 2>&1; then JAVA="$(command -v java)"
  elif [[ -x "$HOME/.local/share/PrismLauncher/java/java-runtime-epsilon/bin/java" ]]; then JAVA="$HOME/.local/share/PrismLauncher/java/java-runtime-epsilon/bin/java"
  fi
fi

require() { command -v "$1" >/dev/null 2>&1 || { printf 'Missing required command: %s\n' "$1" >&2; exit 2; }; }
for command_name in curl jq sha256sum sha512sum; do require "$command_name"; done
[[ "$(uname -s)" == Linux ]] || { echo 'This installer supports Linux only.' >&2; exit 2; }
[[ -x "$JAVA" ]] || { echo 'Java 25 is required; set SEED_LAB_JAVA or install a compatible runtime.' >&2; exit 2; }
JAVA_VERSION=$("$JAVA" -version 2>&1 | head -n 1)
[[ "$JAVA_VERSION" =~ (version\ \"25\.|openjdk\ 25|java\ 25) ]] || { printf 'Expected Java 25, found: %s\n' "$JAVA_VERSION" >&2; exit 2; }
for configured_port in "${SEED_LAB_MINECRAFT_PORT:-25565}" "${SEED_LAB_BLUEMAP_PORT:-8100}"; do
  [[ "$configured_port" =~ ^[0-9]+$ ]] && (( configured_port >= 1 && configured_port <= 65535 )) || { printf 'Invalid TCP port: %s\n' "$configured_port" >&2; exit 2; }
done

printf 'Host: %s\n' "$(uname -a)"
command -v lscpu >/dev/null 2>&1 && lscpu | rg '^(Architecture|CPU\(s\)|Core\(s\) per socket|Socket\(s\)):' || true
command -v free >/dev/null 2>&1 && free -h || true
df -h "$DATA_ROOT" 2>/dev/null || df -h "$PROJECT_ROOT"
command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv || echo 'NVIDIA GPU query unavailable; CPU Paper path remains available.'
command -v clinfo >/dev/null 2>&1 && clinfo -l || true
printf 'Java: %s (%s)\n' "$JAVA" "$JAVA_VERSION"
printf 'Runtime data root: %s\n' "$DATA_ROOT"

mkdir -p "$SERVER_DIR/plugins/BlueMap/maps" "$SERVER_DIR/plugins/DHSupport" "$DATAPACKS_DIR" "$CANDIDATES_DIR" "$STATE_DIR" "$LOG_DIR"

fetch_checked() {
  local url="$1" destination="$2" algorithm="$3" expected="$4" temporary actual
  if [[ -e "$destination" ]]; then
    actual=$("$algorithm" "$destination" | awk '{print $1}')
    [[ "$actual" == "$expected" ]] || { printf 'Refusing to overwrite mismatched existing file: %s\nExpected %s, found %s\n' "$destination" "$expected" "$actual" >&2; return 2; }
    printf 'Verified existing %s\n' "$destination"
    return
  fi
  temporary="$destination.part.$$"
  trap 'rm -f -- "$temporary"' RETURN
  curl --fail --location --retry 3 --retry-delay 2 --output "$temporary" "$url"
  actual=$("$algorithm" "$temporary" | awk '{print $1}')
  [[ "$actual" == "$expected" ]] || { printf 'Checksum mismatch for %s: expected %s, found %s\n' "$url" "$expected" "$actual" >&2; return 2; }
  mv -- "$temporary" "$destination"
  trap - RETURN
  printf 'Installed and verified %s\n' "$destination"
}

PAPER_API='https://fill.papermc.io/v3/projects/paper/versions/26.1.2/builds'
PAPER_JSON=$(curl --fail --silent --show-error --header 'User-Agent: minecraft-frontier-seed-lab/1.0 (https://github.com/Gerlionx/minecraft-frontier-seed-lab)' "$PAPER_API")
PAPER_URL=$(jq -er 'first(.[] | select(.id == 74 and .channel == "STABLE") | .downloads."server:default".url)' <<< "$PAPER_JSON")
PAPER_SHA=$(jq -er 'first(.[] | select(.id == 74 and .channel == "STABLE") | .downloads."server:default".checksums.sha256)' <<< "$PAPER_JSON")
[[ "$PAPER_SHA" == 1d70b1dab9cf4a6de615209a536f3a45a2186240253c428213ce2188ab95e5f7 ]] || { echo 'Paper build metadata checksum differs from the verified manifest; refusing install.' >&2; exit 2; }
fetch_checked "$PAPER_URL" "$SERVER_DIR/paper-26.1.2-74.jar" sha256sum "$PAPER_SHA"

fetch_checked 'https://cdn.modrinth.com/data/fALzjamp/versions/RBuKjN4k/Chunky-Paper-1.5.66.jar' "$SERVER_DIR/plugins/Chunky-Paper-1.5.66.jar" sha512sum c67b14569b8624d8d4ca550f0a064703e144d388073b4c34a913c3bd34ea39351bef504542101d7f85b499b4de95c24d027a62ee64aad3f9a7051ae4bec80c52
fetch_checked 'https://cdn.modrinth.com/data/swbUV1cr/versions/kSz1wwu8/bluemap-5.30-paper.jar' "$SERVER_DIR/plugins/bluemap-5.30-paper.jar" sha512sum 824c835e4691639fe94484919e4e7e3b1b52822a76f619b2291459173bb76cdb78057255da44589ede762c4c85e9ba6d4181c5ef24aa79941ddcc80bc4abcdd9
fetch_checked 'https://cdn.modrinth.com/data/IjY7seTG/versions/R1UjEyjz/DistantHorizonsSupport-0.14.0.jar' "$SERVER_DIR/plugins/DistantHorizonsSupport-0.14.0.jar" sha512sum b210b81df67ee36fa048406096fbc90805af81d978d6aa53f0bda91f4120d76b1b4fe6367b980b3c2036eac233c30cf86f881cf5c574b809c8635607c9ff991a
fetch_checked 'https://cdn.modrinth.com/data/8oi3bsk5/versions/f1lDwn23/Terralith_26.1_v2.6.2.zip' "$DATAPACKS_DIR/Terralith_26.1_v2.6.2.zip" sha512sum 14a7282b35cad17e0e3579b1ea33c311be576b8cb53d0e8bfecfcdaac41da25100910c0356c6c9e8a03f8928e22be7b22b5c1c6d36985cc132b1caff3d800496
fetch_checked 'https://cdn.modrinth.com/data/lWDHr9jE/versions/dRHdgYqL/tectonic_3.0.22.zip' "$DATAPACKS_DIR/tectonic_3.0.22.zip" sha512sum 3fd3c1830ee3ec1742df80e49e079179b5c86b487d5ac335ac182ca43d3053cc378c36da7cad3816d1acf55eb35991d4b5eb4473a52eb1726764b97d7b4f2eb2

if [[ ! -e "$SERVER_DIR/server.properties" ]]; then
  sed -e "s/^server-ip=.*/server-ip=${SEED_LAB_MINECRAFT_HOST:-127.0.0.1}/" \
      -e "s/^server-port=.*/server-port=${SEED_LAB_MINECRAFT_PORT:-25565}/" \
      "$PROJECT_ROOT/config/templates/server.properties" > "$SERVER_DIR/server.properties"
fi
[[ -e "$SERVER_DIR/eula.txt" ]] || printf 'eula=false\n' > "$SERVER_DIR/eula.txt"
if [[ ! -e "$SERVER_DIR/plugins/BlueMap/webserver.conf" ]]; then
  sed -e "s/^ip:.*/ip: \"${SEED_LAB_BLUEMAP_HOST:-127.0.0.1}\"/" \
      -e "s/^port:.*/port: ${SEED_LAB_BLUEMAP_PORT:-8100}/" \
      "$PROJECT_ROOT/config/templates/bluemap-webserver.conf" > "$SERVER_DIR/plugins/BlueMap/webserver.conf"
fi
if [[ ! -e "$SERVER_DIR/plugins/BlueMap/core.conf" ]]; then
  sed "s/^render-thread-count:.*/render-thread-count: ${SEED_LAB_BLUEMAP_RENDER_THREADS:-1}/" \
      "$PROJECT_ROOT/config/templates/bluemap-core.conf" > "$SERVER_DIR/plugins/BlueMap/core.conf"
fi
if [[ ! -e "$SERVER_DIR/plugins/DHSupport/config.yml" ]]; then
  sed "s/^scheduler_threads:.*/scheduler_threads: ${SEED_LAB_DH_WORKER_THREADS:-2}/" \
      "$PROJECT_ROOT/config/templates/dh-support.yml" > "$SERVER_DIR/plugins/DHSupport/config.yml"
fi
if [[ ! -e "$REGISTRY" ]]; then
  mkdir -p "$(dirname -- "$REGISTRY")"
  cp "$PROJECT_ROOT/config/candidates.tsv" "$REGISTRY"
fi
printf '\nPrepared. No EULA was accepted, no server was started, and no world/task was created.\n'
printf 'Next: review %s, accept the Minecraft EULA yourself, stage a candidate, then explicitly start Paper.\n' "$CONFIG_FILE"