# Garmin → Zwift

Sends today's Garmin suggested workout (Daily Suggested Workout) from a device
connected by USB to intervals.icu, which forwards it to Zwift.
Runs on Windows and Linux, with a Polish and English interface.

## Download

Ready-made builds are on the [Releases](https://github.com/grappas/garmin-sync/releases) page:

- **Windows:** `GarminSync-windows-x64.exe`. A single file, no install.
- **Linux:** `garmin-sync-linux-x86_64`. Built on NixOS; on other distributions,
  build it yourself (see below) if it does not start.

## Usage

1. Paste your intervals.icu API key and click **Save**. Get it at
   <https://intervals.icu/settings>: scroll to the very bottom to **Developer Settings**
   and copy the **API Key** (if there is none, click **Generate**).
2. Connect Zwift in intervals.icu: **Settings → Connections → Zwift**.
3. Connect any Garmin device with a USB cable. A **Sync** button appears.
4. **Sync** copies the workout from `Garmin/Workouts/Guided` and plans it for today
   in intervals.icu. Zwift shows it as today's workout.

The key and the chosen language are stored in:
- Linux: `~/.config/garmin-dsw/config`
- Windows: `%APPDATA%\garmin-dsw\config`

## Windows

**Build:**
1. Install Python 3.10 or newer from <https://www.python.org/downloads/>
   (tick “Add python.exe to PATH”).
2. In the project folder run:
   ```
   build-windows.bat
   ```
3. Output: `build\windows\GarminSync.exe`.

## Linux

**Run without building:** `./run-linux.sh`
(on NixOS it pulls Python with tkinter and kioclient through `nix-shell`).

**Build:**
1. Python 3 with tkinter is required:
   - Debian/Ubuntu: `sudo apt install python3-tk python3-venv`
   - Fedora: `sudo dnf install python3-tkinter`
   - Arch: `sudo pacman -S tk`
   - NixOS: nothing, the script uses `nix-shell`
2. In the project folder run:
   ```
   ./build-linux.sh
   ```
3. Output: `build/linux/garmin-sync`, a single executable.

A binary built on one distribution is best run on the same one.

**Nix environment (flake):** `nix develop` provides Python with tkinter, `kioclient`
and `gio`. Inside it both `python3 garmin_sync.py` and `./build-linux.sh` work.
Without entering the shell: `nix develop -c ./build-linux.sh`.
nixpkgs is pinned in `flake.lock`; to update: `nix flake update`.

**MTP devices** (e.g. Edge 540, newer watches) are read through `kioclient` (KDE)
or `gio` (GNOME). One of them must be installed. On NixOS without them the app
uses `nix-shell`. Older Garmins that show up as a USB drive need no extra tools.

## Files

| | |
|---|---|
| `garmin_sync.py` | the app (Python standard library + tkinter only) |
| `build-windows.bat` | Windows build |
| `build-linux.sh` | Linux build |
| `flake.nix`, `flake.lock` | Nix dev environment (`nix develop`) |
| `run-linux.sh` | run on Linux without building |
| `build/linux/`, `build/windows/` | build output (gitignored) |

## License

MIT, see [LICENSE](LICENSE).
