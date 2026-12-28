#!/usr/bin/env bash
# Build build/linux/garmin-sync: a single-file Linux binary (PyInstaller).
# Needs Python 3 with tkinter; on NixOS it is pulled in with nix-shell.
set -euo pipefail
cd "$(dirname "$0")"

if ! python3 -c 'import tkinter' 2>/dev/null; then
  if command -v nix-shell >/dev/null && [ -z "${GARMIN_SYNC_IN_NIX:-}" ]; then
    export GARMIN_SYNC_IN_NIX=1
    exec nix-shell -p 'python3.withPackages (ps: [ ps.tkinter ])' --run "$0"
  fi
  echo "Python bez tkintera / Python without tkinter. Zainstaluj / install:" >&2
  echo "  Debian/Ubuntu: sudo apt install python3-tk python3-venv" >&2
  echo "  Fedora:        sudo dnf install python3-tkinter" >&2
  echo "  Arch:          sudo pacman -S tk" >&2
  exit 1
fi

# NixOS keeps Tk apart from Tcl, so PyInstaller looks for Tk's scripts in the wrong
# place: point it at the directory next to the libtk that _tkinter links against.
if [ -z "${TK_LIBRARY:-}" ]; then
  libtk=$(ldd "$(python3 -c 'import _tkinter; print(_tkinter.__file__)')" \
          | awk '/libtk/ {print $3}')
  for d in "$(dirname "$libtk")"/tk[0-9]*; do
    [ -f "$d/tk.tcl" ] && export TK_LIBRARY="$d"
  done
fi

# --system-site-packages: keep tkinter from the system/Nix Python visible in the venv
B=build/linux
export PYTHONDONTWRITEBYTECODE=1  # no __pycache__ next to the sources
python3 -m venv --system-site-packages "$B/venv"
"$B/venv/bin/pip" install --quiet --upgrade pyinstaller
"$B/venv/bin/python" -m PyInstaller --noconfirm --onefile --name garmin-sync \
  --distpath "$B" --workpath "$B/work" --specpath "$B" garmin_sync.py

# everything stays in build/ (gitignored); nothing may be left next to the sources
rm -rf __pycache__

echo "OK: $(pwd)/$B/garmin-sync"
