#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ "$(uname -s)" != Darwin ]]; then echo "Run this builder on macOS."; exit 1; fi
base="$PWD"
dest="$HOME/Applications/Batch Studio.app"
if [[ -e "$dest" || -L "$dest" ]]; then
  echo "Batch Studio is already in your personal Applications folder. Rename it in Finder first if you want to keep both copies."
  open -R "$dest"
  exit 1
fi
python_bin=""
for candidate in python3.11 /usr/local/bin/python3.11 /opt/homebrew/bin/python3.11 python3.12 /usr/local/bin/python3.12 /opt/homebrew/bin/python3.12; do
  if command -v "$candidate" >/dev/null 2>&1; then python_bin="$(command -v "$candidate")"; break; fi
done
if [[ -z "$python_bin" ]]; then echo "Python 3.11 or 3.12 is required to build the app."; exit 1; fi
work="$(mktemp -d "${TMPDIR:-/tmp}/batchstudio.XXXXXXXX")"
trap 'rm -rf -- "$work"' EXIT
log="$base/Build.log"
trap 'echo "Build stopped. Check $log for details."' ERR
exec > >(tee "$log") 2>&1
echo "1/4 · Preparing a separate build environment"
cp -R Source freeze.py BatchStudio.icns "$work/"
cd "$work"
"$python_bin" -m venv buildenv
py="$work/buildenv/bin/python"
"$py" -m pip install --upgrade pip
echo "2/4 · Installing the packaging tools and app dependencies"
"$py" -m pip install --prefer-binary --only-binary=numba,llvmlite,onnxruntime -r Source/requirements.txt 'pyinstaller>=6.13,<7'
"$py" -m pip check
echo "3/4 · Packaging Batch Studio"
"$py" freeze.py
app="$work/dist/Batch Studio.app"
test -x "$app/Contents/MacOS/Batch Studio"
echo "4/4 · Checking the packaged app. The first check can take several minutes."
/usr/bin/codesign --verify --deep --strict "$app"
"$app/Contents/MacOS/Batch Studio" --verify-bundle
mkdir -p "$HOME/Applications"
if [[ -e "$dest" || -L "$dest" ]]; then echo "Destination already exists. Nothing replaced."; exit 1; fi
mv -n "$app" "$dest"
echo "Installed at $dest"
open -R "$dest"
open "$dest"
