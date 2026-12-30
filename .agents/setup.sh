#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BLENDER_VERSION="5.3.1"
BLENDER_SERIES="5.3"
BLENDER_DIR="/opt/blender-${BLENDER_VERSION}"
BLENDER_URL="https://download.blender.org/release/Blender${BLENDER_SERIES}/blender-${BLENDER_VERSION}-linux-x64.tar.xz"

if command -v python3 >/dev/null 2>&1; then
  PYTHON="python3"
elif command -v python >/dev/null 2>&1; then
  PYTHON="python"
else
  echo "Error: Python 3.10+ is required." >&2
  exit 1
fi

SUDO=""
if [ "$(id -u)" -ne 0 ] && command -v sudo >/dev/null 2>&1; then
  SUDO="sudo"
fi

# 1. System packages on Linux (FFmpeg + download/extract tools if missing).
if [ "$(uname -s)" = "Linux" ] && command -v apt-get >/dev/null 2>&1; then
  apt_pkgs=()
  command -v ffmpeg >/dev/null 2>&1 || apt_pkgs+=(ffmpeg)
  command -v curl >/dev/null 2>&1 || apt_pkgs+=(curl)
  command -v xz >/dev/null 2>&1 || apt_pkgs+=(xz-utils)
  if [ "${#apt_pkgs[@]}" -gt 0 ]; then
    echo "Installing system packages: ${apt_pkgs[*]}"
    $SUDO env DEBIAN_FRONTEND=noninteractive apt-get update -qq
    $SUDO env DEBIAN_FRONTEND=noninteractive apt-get install -y "${apt_pkgs[@]}"
  fi
fi

# 2. Python packages from requirements.txt (only install when something is missing).
if ! "$PYTHON" -c "import numpy, scipy, PIL, cv2, soundfile, pocketsphinx, edge_tts" >/dev/null 2>&1; then
  echo "Installing Python packages from requirements.txt..."
  "$PYTHON" -m pip install --no-input -r "$ROOT/requirements.txt"
fi

# 3. Blender 5.3.1 on Linux x86_64 (Ubuntu apt ships 4.0.2, which is too old).
if [ "$(uname -s)" = "Linux" ] && [ "$(uname -m)" = "x86_64" ]; then
  current_blender_ver=""
  if command -v blender >/dev/null 2>&1; then
    current_blender_ver="$(blender --version 2>/dev/null | awk 'NR==1{print $2}' || true)"
  fi
  if [ "$current_blender_ver" != "$BLENDER_VERSION" ]; then
    echo "Installing Blender ${BLENDER_VERSION}..."
    tmp_tar="$(mktemp /tmp/blender-XXXXXX.tar.xz)"
    trap 'rm -f "$tmp_tar"' EXIT
    curl -fSL -o "$tmp_tar" "$BLENDER_URL"
    $SUDO mkdir -p "$BLENDER_DIR"
    $SUDO tar -xJf "$tmp_tar" -C "$BLENDER_DIR" --strip-components=1
    $SUDO ln -sfn "$BLENDER_DIR/blender" /usr/local/bin/blender
    rm -f "$tmp_tar"
    trap - EXIT
  fi
fi

# 4. Personal config files (gitignored): strip any UTF-8 BOM and keep working edge-tts voice.
"$PYTHON" - "$ROOT" <<'PY'
import json
import os
import sys

root = sys.argv[1]

def read_no_bom(path):
    data = open(path, "rb").read()
    return data[3:] if data.startswith(b"\xef\xbb\xbf") else data

keys_src = os.path.join(root, "keys.example.env")
keys_dst = os.path.join(root, "keys.env")
if not os.path.exists(keys_dst) and os.path.exists(keys_src):
    open(keys_dst, "wb").write(read_no_bom(keys_src))
elif os.path.exists(keys_dst):
    cleaned = read_no_bom(keys_dst)
    if cleaned != open(keys_dst, "rb").read():
        open(keys_dst, "wb").write(cleaned)

settings_src = os.path.join(root, "settings.example.json")
settings_dst = os.path.join(root, "settings.json")
changed = False
if not os.path.exists(settings_dst) and os.path.exists(settings_src):
    cfg = json.loads(read_no_bom(settings_src).decode("utf-8"))
    changed = True
elif os.path.exists(settings_dst):
    raw = open(settings_dst, "rb").read()
    cleaned = raw[3:] if raw.startswith(b"\xef\xbb\xbf") else raw
    if cleaned != raw:
        changed = True
    cfg = json.loads(cleaned.decode("utf-8"))
else:
    cfg = None

if cfg is not None:
    voice = cfg.setdefault("voice", {})
    if voice.get("provider", "edge") == "edge" and voice.get("edge_voice") in (None, "", "en-US-AndrewNeural"):
        voice["edge_voice"] = "en-US-GuyNeural"
        changed = True
    if changed:
        with open(settings_dst, "w", encoding="utf-8", newline="\n") as f:
            json.dump(cfg, f, indent=2)
            f.write("\n")
PY

# 5. Verify everything passes setup_check.py.
"$PYTHON" "$ROOT/setup_check.py"
