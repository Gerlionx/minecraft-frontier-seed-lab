#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd)"
CONFIG_FILE="${SEED_LAB_CONFIG:-$SCRIPT_DIR/config.env}"
if [[ -f "$CONFIG_FILE" ]]; then
  set -a
  source "$CONFIG_FILE"
  set +a
fi
ROOT="${SEED_LAB_DATA_DIR:-$SCRIPT_DIR}"
SERVER_DIR="${SEED_LAB_SERVER_DIR:-$ROOT/server}"
JAVA="${SEED_LAB_JAVA:-}"
if [[ -z "$JAVA" ]]; then
  if [[ -n "${JAVA_HOME:-}" && -x "$JAVA_HOME/bin/java" ]]; then
    JAVA="$JAVA_HOME/bin/java"
  elif [[ -x "$HOME/.local/share/PrismLauncher/java/java-runtime-epsilon/bin/java" ]]; then
    JAVA="$HOME/.local/share/PrismLauncher/java/java-runtime-epsilon/bin/java"
  else
    JAVA="$(command -v java || true)"
  fi
fi
JAVA_XMS="${SEED_LAB_JAVA_XMS:-1G}"
JAVA_XMX="${SEED_LAB_JAVA_XMX:-5G}"
MINECRAFT_HOST="${SEED_LAB_MINECRAFT_HOST:-127.0.0.1}"
PAPER_JAR="${SEED_LAB_PAPER_JAR:-$SERVER_DIR/paper-26.1.2-74.jar}"

if ! grep -Fxq "server-ip=$MINECRAFT_HOST" "$SERVER_DIR/server.properties"; then
  printf 'Refusing to start: server-ip must be %s.\n' "$MINECRAFT_HOST" >&2
  exit 1
fi

cd "$SERVER_DIR"
[[ -x "$JAVA" ]] || { printf 'Java executable not found: %s\n' "${JAVA:-unset}" >&2; exit 1; }
exec "$JAVA" "-Xms$JAVA_XMS" "-Xmx$JAVA_XMX" -jar "$PAPER_JAR" --nogui