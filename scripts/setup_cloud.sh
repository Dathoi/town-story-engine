#!/usr/bin/env bash
# Idempotent one-command setup for Town Story Engine on Ubuntu (e.g. Antigravity cloud workspaces).
# Usage: bash scripts/setup_cloud.sh
#
# Notes:
# - In Antigravity cloud VMs, sudo is restricted to apt-get, so Blender is installed
#   under $HOME/.local/blender instead of /opt/blender.
# - Do NOT install Blender via apt on Ubuntu 24.04: apt only provides 4.0.2, while
#   setup_check.py requires Blender 4.2+.
# - This script never creates or modifies secrets in keys.env.

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BLENDER_VERSION="4.2.23"
BLENDER_URL="https://download.blender.org/release/Blender4.2/blender-${BLENDER_VERSION}-linux-x64.tar.xz"
BLENDER_DIR="${HOME}/.local/blender"
BLENDER_BIN="${BLENDER_DIR}/blender"
LOCAL_BIN="${HOME}/.local/bin"

APT_PACKAGES=(
  ffmpeg
  libxi6
  libxxf86vm1
  libxfixes3
  libxrender1
  libgl1
  libxkbcommon0
  libsm6
  libice6
  libxcursor1
  libxinerama1
  libxrandr2
)

# Prefer python, fall back to python3
if command -v python >/dev/null 2>&1; then
  PY="python"
else
  PY="python3"
fi

echo "==> Installing ffmpeg and headless Blender graphics libraries via apt-get..."
MISSING_APT=()
for pkg in "${APT_PACKAGES[@]}"; do
  if ! dpkg -s "$pkg" >/dev/null 2>&1; then
    MISSING_APT+=("$pkg")
  fi
done
if [ "${#MISSING_APT[@]}" -gt 0 ]; then
  sudo apt-get update -qq
  sudo apt-get install -y "${MISSING_APT[@]}"
else
  echo "    All required apt packages are already installed."
fi

echo "==> Checking Blender ${BLENDER_VERSION} LTS at ${BLENDER_BIN}..."
NEED_BLENDER=1
if [ -x "$BLENDER_BIN" ]; then
  if "$BLENDER_BIN" --version 2>/dev/null | head -n 1 | grep -q "Blender ${BLENDER_VERSION}"; then
    NEED_BLENDER=0
    echo "    Blender ${BLENDER_VERSION} LTS is already installed; skipping download."
  fi
fi

if [ "$NEED_BLENDER" -eq 1 ]; then
  TMP_DIR="$(mktemp -d)"
  trap 'rm -rf "$TMP_DIR"' EXIT
  echo "    Downloading ${BLENDER_URL}..."
  curl -fsSL "$BLENDER_URL" -o "${TMP_DIR}/blender.tar.xz"
  echo "    Extracting to ${BLENDER_DIR}..."
  rm -rf "$BLENDER_DIR"
  mkdir -p "$BLENDER_DIR" "$LOCAL_BIN"
  tar -xf "${TMP_DIR}/blender.tar.xz" -C "$BLENDER_DIR" --strip-components=1
  rm -rf "$TMP_DIR"
  trap - EXIT
fi

mkdir -p "$LOCAL_BIN"
ln -sf "$BLENDER_BIN" "${LOCAL_BIN}/blender"
echo "    Symlinked ${LOCAL_BIN}/blender -> ${BLENDER_BIN}"

echo "==> Installing Python packages from requirements.txt..."
"$PY" -m pip install -r "${REPO_ROOT}/requirements.txt"

echo "==> Configuring settings.json..."
SETTINGS_FILE="${REPO_ROOT}/settings.json"
SETTINGS_EXAMPLE="${REPO_ROOT}/settings.example.json"
if [ ! -f "$SETTINGS_FILE" ]; then
  cp "$SETTINGS_EXAMPLE" "$SETTINGS_FILE"
  echo "    Created settings.json from settings.example.json."
fi

"$PY" - "$SETTINGS_FILE" "$BLENDER_BIN" <<'PY'
import json
import sys
from pathlib import Path

settings_path = Path(sys.argv[1])
blender_path = sys.argv[2]

data = json.loads(settings_path.read_text(encoding="utf-8-sig"))
if data.get("blender") != blender_path:
    data["blender"] = blender_path
    settings_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(f"    Updated settings.json blender path to {blender_path}")
else:
    print(f"    settings.json blender path already set to {blender_path}")
PY

echo "==> Running verification checks..."
cd "$REPO_ROOT"
"$PY" setup_check.py
"$PY" make_video.py cast
