#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
CONFIG_FILE="${SEED_LAB_CONFIG:-$PROJECT_ROOT/frontier/config.env}"
if [[ -f "$CONFIG_FILE" ]]; then
  set -a
  source "$CONFIG_FILE"
  set +a
fi
GPU_CONFIG="$PROJECT_ROOT/config/gpu-opencl.env"
if [[ -f "$GPU_CONFIG" ]]; then
  set -a
  source "$GPU_CONFIG"
  set +a
fi

DATA_ROOT="${SEED_LAB_DATA_DIR:-$PROJECT_ROOT/frontier}"
SERVER_DIR="${SEED_LAB_SERVER_DIR:-$DATA_ROOT/server}"
DATAPACKS_DIR="${SEED_LAB_DATAPACKS_DIR:-$DATA_ROOT/datapacks}"
GPU_ROOT="${GPU_PROFILE_DIR:-$DATA_ROOT/gpu-lab}"
JAVA="${SEED_LAB_JAVA:-}"
if [[ -z "$JAVA" ]]; then
  if [[ -n "${JAVA_HOME:-}" && -x "$JAVA_HOME/bin/java" ]]; then JAVA="$JAVA_HOME/bin/java"
  elif command -v java >/dev/null 2>&1; then JAVA="$(command -v java)"
  elif [[ -x "$HOME/.local/share/PrismLauncher/java/java-runtime-epsilon/bin/java" ]]; then JAVA="$HOME/.local/share/PrismLauncher/java/java-runtime-epsilon/bin/java"
  fi
fi

for command_name in curl sha256sum sha512sum; do
  command -v "$command_name" >/dev/null 2>&1 || { printf 'Missing required command: %s\n' "$command_name" >&2; exit 2; }
done
[[ -x "$JAVA" ]] || { echo 'Java 25 is required; set SEED_LAB_JAVA.' >&2; exit 2; }
JAVA_VERSION=$("$JAVA" -version 2>&1 | head -n 1)
[[ "$JAVA_VERSION" =~ (version\ \"25\.|openjdk\ 25|java\ 25) ]] || { printf 'Expected Java 25, found: %s\n' "$JAVA_VERSION" >&2; exit 2; }
[[ -f "$SERVER_DIR/paper-26.1.2-74.jar" && -f "$SERVER_DIR/plugins/Chunky-Paper-1.5.66.jar" ]] || { echo 'Run scripts/install-frontier.sh first; pinned Paper and Chunky artifacts are required.' >&2; exit 2; }
[[ -f "$DATAPACKS_DIR/Terralith_26.1_v2.6.2.zip" && -f "$DATAPACKS_DIR/tectonic_3.0.22.zip" ]] || { echo 'Pinned datapacks are missing; run scripts/install-frontier.sh first.' >&2; exit 2; }

fetch_checked() {
  local url="$1" destination="$2" expected="$3" temporary actual
  if [[ -e "$destination" ]]; then
    actual=$(sha512sum "$destination" | awk '{print $1}')
    [[ "$actual" == "$expected" ]] || { printf 'Refusing to overwrite mismatched file %s (sha512 %s).\n' "$destination" "$actual" >&2; return 2; }
    printf 'Verified existing %s\n' "$destination"
    return
  fi
  temporary="$destination.part.$$"
  trap 'rm -f -- "$temporary"' RETURN
  curl --fail --location --retry 3 --retry-delay 2 --output "$temporary" "$url"
  actual=$(sha512sum "$temporary" | awk '{print $1}')
  [[ "$actual" == "$expected" ]] || { printf 'Checksum mismatch for %s: %s\n' "$url" "$actual" >&2; return 2; }
  mv -- "$temporary" "$destination"
  trap - RETURN
  printf 'Installed and verified %s\n' "$destination"
}

copy_exact() {
  local source="$1" destination="$2"
  if [[ -e "$destination" ]]; then
    cmp -s "$source" "$destination" || { printf 'Refusing to replace non-matching datapack: %s\n' "$destination" >&2; return 2; }
  else
    cp -- "$source" "$destination"
  fi
}

mkdir -p "$GPU_ROOT/downloads" "$GPU_ROOT/paper/plugins" "$GPU_ROOT/fabric-cpu/mods" "$GPU_ROOT/fabric-opencl/mods"
FABRIC_INSTALLER="$GPU_ROOT/downloads/fabric-installer-1.1.2.jar"
fetch_checked 'https://maven.fabricmc.net/net/fabricmc/fabric-installer/1.1.2/fabric-installer-1.1.2.jar' "$FABRIC_INSTALLER" 3cbe7b69498c44d814fc95e71cd9ce9c12c45a9e1dcf01085cb3e9aaf6fe63134b701065167be1fa6e4c2df19dfa5400bc5b6b1b7fb5e99e334d24dcdca55c20

for profile in fabric-cpu fabric-opencl; do
  profile_dir="$GPU_ROOT/$profile"
  if [[ -e "$profile_dir/fabric-server-launch.jar" ]]; then
    [[ -f "$profile_dir/server.jar" ]] || { printf 'Incomplete Fabric profile exists at %s; refusing to overwrite it.\n' "$profile_dir" >&2; exit 2; }
  else
    [[ ! -e "$profile_dir/world/level.dat" ]] || { printf 'World already exists at %s/world; refusing to reinstall.\n' "$profile_dir" >&2; exit 2; }
    "$JAVA" -jar "$FABRIC_INSTALLER" server -dir "$profile_dir" -mcversion 26.1.2 -loader 0.20.1 -downloadMinecraft
  fi
  mkdir -p "$profile_dir/mods" "$profile_dir/world/datapacks"
  [[ -e "$profile_dir/eula.txt" ]] || printf 'eula=false\n' > "$profile_dir/eula.txt"
  if [[ ! -e "$profile_dir/server.properties" ]]; then
    port=25577
    [[ "$profile" == fabric-opencl ]] && port=25578
    sed -e "s/^server-port=.*/server-port=$port/" "$PROJECT_ROOT/config/templates/server.properties" > "$profile_dir/server.properties"
  fi
  copy_exact "$DATAPACKS_DIR/Terralith_26.1_v2.6.2.zip" "$profile_dir/world/datapacks/Terralith_26.1_v2.6.2.zip"
  copy_exact "$DATAPACKS_DIR/tectonic_3.0.22.zip" "$profile_dir/world/datapacks/tectonic_3.0.22.zip"
done

for profile in fabric-cpu fabric-opencl; do
  mods="$GPU_ROOT/$profile/mods"
  fetch_checked 'https://cdn.modrinth.com/data/VSNURh3q/versions/EvkQdUa2/c2me-fabric-mc26.1.2-0.4.0-alpha.0.78.jar' "$mods/c2me-fabric-mc26.1.2-0.4.0-alpha.0.78.jar" 425ee9377ff97e7cd580e2580021e8dd29c8a9b78e0a0e7dfc7d8d8b9cf798b763af022633a396ec4395c64af167d578abab4d0488bee9bb98db77b314972907
  fetch_checked 'https://cdn.modrinth.com/data/Ps1zyz6x/versions/gYbHVCz8/ScalableLux-0.2.0%2Bfabric.2b63825-all.jar' "$mods/ScalableLux-0.2.0+fabric.2b63825-all.jar" 48565a4d8a1cbd623f0044086d971f2c0cf1c40e1d0b6636a61d41512f4c1c1ddff35879d9dba24b088a670ee254e2d5842d13a30b6d76df23706fa94ea4a58b
  fetch_checked 'https://cdn.modrinth.com/data/P7dR8mSH/versions/1Tj1Vv5F/fabric-api-0.155.4%2B26.1.2.jar' "$mods/fabric-api-0.155.4+26.1.2.jar" db6bf7e28e8f1fb26bcd17408f82f747f61556b77a4b2635aa67fb22815523dba1bdfd1e05d8be126c154a4dc3e9988ab56adbdf06481a7d3168289981e3c60b
  fetch_checked 'https://cdn.modrinth.com/data/fALzjamp/versions/4Eotm6ov/Chunky-Fabric-1.5.3.jar' "$mods/Chunky-Fabric-1.5.3.jar" b83bfe7b218d0aa6232af977ae741dc1f82b10e50cd12bb759f65cf416b8b62beccb543e587ef0b9670abe03815660f8e091bc6823624d65cf07300571573516
done

fetch_checked 'https://cdn.modrinth.com/data/qtPMklut/versions/M0V3BZYW/c2me-fabric-opts-accel-opencl-mc26.1.2-0.4.0-alpha.0.78.jar' "$GPU_ROOT/fabric-opencl/mods/c2me-fabric-opts-accel-opencl-mc26.1.2-0.4.0-alpha.0.78.jar" 6f466cade86d9e4dfab558a17f6f86ab95872c718587ae1e78b02288a23e2d61cd62560a321dcd1a80550e9427496d70f2fba5fbabc20f766e9d2c16607f9a13

if [[ -e "$GPU_ROOT/paper/paper-26.1.2-74.jar" ]]; then
  [[ "$(readlink -f "$GPU_ROOT/paper/paper-26.1.2-74.jar")" == "$(readlink -f "$SERVER_DIR/paper-26.1.2-74.jar")" ]] || { echo 'GPU Paper profile contains a different server jar; refusing to overwrite it.' >&2; exit 2; }
else
  ln -s "$SERVER_DIR/paper-26.1.2-74.jar" "$GPU_ROOT/paper/paper-26.1.2-74.jar"
fi
if [[ -e "$GPU_ROOT/paper/plugins/Chunky-Paper-1.5.66.jar" ]]; then
  [[ "$(readlink -f "$GPU_ROOT/paper/plugins/Chunky-Paper-1.5.66.jar")" == "$(readlink -f "$SERVER_DIR/plugins/Chunky-Paper-1.5.66.jar")" ]] || { echo 'GPU Paper profile contains a different Chunky jar; refusing to overwrite it.' >&2; exit 2; }
else
  ln -s "$SERVER_DIR/plugins/Chunky-Paper-1.5.66.jar" "$GPU_ROOT/paper/plugins/Chunky-Paper-1.5.66.jar"
fi
mkdir -p "$GPU_ROOT/paper/world/datapacks"
copy_exact "$DATAPACKS_DIR/Terralith_26.1_v2.6.2.zip" "$GPU_ROOT/paper/world/datapacks/Terralith_26.1_v2.6.2.zip"
copy_exact "$DATAPACKS_DIR/tectonic_3.0.22.zip" "$GPU_ROOT/paper/world/datapacks/tectonic_3.0.22.zip"
[[ -e "$GPU_ROOT/paper/eula.txt" ]] || printf 'eula=false\n' > "$GPU_ROOT/paper/eula.txt"
if [[ ! -e "$GPU_ROOT/paper/server.properties" ]]; then
  sed -e 's/^server-port=.*/server-port=25576/' "$PROJECT_ROOT/config/templates/server.properties" > "$GPU_ROOT/paper/server.properties"
fi

printf '\nExperimental profiles staged under %s. No profile was started; EULA remains false and no benchmark world/task was created.\n' "$GPU_ROOT"
printf 'OpenCL profile still requires target-host driver/device verification and owner approval before any run.\n'