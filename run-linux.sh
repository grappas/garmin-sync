#!/usr/bin/env bash
# Start the app. On NixOS pulls Python with tkinter (+ kioclient for MTP) via nix-shell.
here="$(cd "$(dirname "$0")" && pwd)"
if python3 -c 'import tkinter' 2>/dev/null; then
  exec python3 "$here/garmin_sync.py" "$@"
fi
exec nix-shell -p 'python3.withPackages (ps: [ ps.tkinter ])' kdePackages.kde-cli-tools \
  --run "python3 '$here/garmin_sync.py' $*"
