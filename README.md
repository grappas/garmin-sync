# Garmin → Zwift

Sends today's Garmin suggested workout (Daily Suggested Workout) from a device
connected by USB to intervals.icu, which forwards it to Zwift.
Runs on Windows and Linux, with a Polish and English interface.

## Download

**[⬇ Latest release](https://github.com/grappas/garmin-sync/releases/latest)**: ready-made
builds, nothing to install. Older versions are on the
[Releases](https://github.com/grappas/garmin-sync/releases) page.

| System | File | Direct link |
|---|---|---|
| Windows 10/11 (64-bit) | `GarminSync-windows-x64.exe` | [download](https://github.com/grappas/garmin-sync/releases/latest/download/GarminSync-windows-x64.exe) |
| Linux (x86_64) | `garmin-sync-linux-x86_64` | [download](https://github.com/grappas/garmin-sync/releases/latest/download/garmin-sync-linux-x86_64) |
| Checksums | `SHA256SUMS.txt` | [download](https://github.com/grappas/garmin-sync/releases/latest/download/SHA256SUMS.txt) |

### Windows
1. Download `GarminSync-windows-x64.exe` and put it anywhere (e.g. on the Desktop).
2. Double-click it. The app is not code-signed yet, so on first start Windows
   SmartScreen may say *“Windows protected your PC”*: click **More info → Run anyway**.
3. Continue with [Usage](#usage).

### Linux
1. Download `garmin-sync-linux-x86_64`, make it executable and run it:
   ```
   chmod +x garmin-sync-linux-x86_64
   ./garmin-sync-linux-x86_64
   ```
2. For MTP devices (e.g. Edge 540, newer watches) install `kioclient` (KDE:
   `kde-cli-tools`) or `gio` (GNOME: `glib2`/`libglib2.0-bin`). Older Garmins that
   show up as a USB drive need nothing extra.
3. The binary is built and tested on NixOS. If it does not start on your
   distribution, run the app from source with `./run-linux.sh` or build it with
   `./build-linux.sh` (see [Linux](#linux-1)).

### Verify the download (optional)
Put `SHA256SUMS.txt` next to the downloaded file and run:
- Linux: `sha256sum --ignore-missing -c SHA256SUMS.txt`
- Windows (PowerShell): `Get-FileHash .\GarminSync-windows-x64.exe` and compare
  the hash with the line in `SHA256SUMS.txt`.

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
