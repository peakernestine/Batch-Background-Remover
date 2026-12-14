#!/bin/bash
set -e
cd "$(dirname "$0")"
trap 'echo "Setup stopped. Read the message above, then press Return to close."; read -r _' ERR
if [[ ! -x .studio/bin/python ]]; then
  if command -v python3.11 >/dev/null; then
    python3.11 -m venv .studio
  elif [[ -x /usr/local/bin/python3.11 ]]; then
    /usr/local/bin/python3.11 -m venv .studio
  elif [[ -x /opt/homebrew/bin/python3.11 ]]; then
    /opt/homebrew/bin/python3.11 -m venv .studio
  elif command -v python3.12 >/dev/null; then
    python3.12 -m venv .studio
  else
    echo "Install Python 3.11 or 3.12 first."
    read -r _
    exit 1
  fi
fi
if ! cmp -s requirements.txt .studio/installed.txt; then
  echo "Setting up Batch Studio v1.0 in this folder…"
  .studio/bin/python -m pip install --upgrade pip
  .studio/bin/python -m pip install --prefer-binary --only-binary=numba,llvmlite,onnxruntime -r requirements.txt
  .studio/bin/python -m pip check
  cp requirements.txt .studio/installed.txt
fi
.studio/bin/python app.py
