# Garmin → Zwift

[Polski](#polski) · [English](#english)

---

## Polski

Wysyła dzisiejszą sugestię treningu Garmina (Daily Suggested Workout) z urządzenia
podłączonego przez USB do intervals.icu, które przekazuje ją do Zwifta.
Działa na Windowsie i Linuksie, interfejs po polsku i angielsku.

### Użycie
1. Wklej klucz API intervals.icu i kliknij **Zapisz**. Klucz znajdziesz na
   <https://intervals.icu/settings>: przewiń na sam dół do **Developer Settings**
   i skopiuj **API Key** (jeśli go nie ma, kliknij **Generate**).
2. W intervals.icu połącz Zwift: **Settings → Connections → Zwift**.
3. Podłącz dowolne urządzenie Garmin kablem USB. Pojawi się przycisk **Sync**.
4. **Sync** kopiuje trening z `Garmin/Workouts/Guided` i dodaje go na dziś
   w intervals.icu. W Zwifcie będzie widoczny jako trening na dziś.

Klucz i wybrany język są zapisywane w:
- Linux: `~/.config/garmin-dsw/config`
- Windows: `%APPDATA%\garmin-dsw\config`

### Windows

**Uruchomienie:** `build\windows\GarminSync.exe`. Jeden plik, bez instalacji.

**Budowanie:**
1. Zainstaluj Pythona 3.10 lub nowszego z <https://www.python.org/downloads/>
   (zaznacz „Add python.exe to PATH”).
2. W katalogu projektu uruchom:
   ```
   build-windows.bat
   ```
3. Wynik: `build\windows\GarminSync.exe`.

### Linux

**Uruchomienie bez budowania:** `./run-linux.sh`
(na NixOS sam pobierze Pythona z tkinterem i kioclient przez `nix-shell`).

**Budowanie:**
1. Wymagany Python 3 z tkinterem:
   - Debian/Ubuntu: `sudo apt install python3-tk python3-venv`
   - Fedora: `sudo dnf install python3-tkinter`
   - Arch: `sudo pacman -S tk`
   - NixOS: nic, skrypt użyje `nix-shell`
2. W katalogu projektu uruchom:
   ```
   ./build-linux.sh
   ```
3. Wynik: `build/linux/garmin-sync`, jeden plik wykonywalny.

Plik zbudowany na jednej dystrybucji najlepiej uruchamiać na tej samej
(na NixOS jest powiązany z `/nix/store`).

**Urządzenia MTP** (np. Edge 540, nowsze zegarki) są czytane przez `kioclient` (KDE)
albo `gio` (GNOME). Jedno z nich musi być zainstalowane. Na NixOS bez nich
aplikacja użyje `nix-shell`. Starsze Garminy widoczne jako dysk USB działają bez
dodatkowych narzędzi.

**Środowisko Nix (flake):** `nix develop` daje Pythona z tkinterem, `kioclient`
i `gio`. W nim działa zarówno `python3 garmin_sync.py`, jak i `./build-linux.sh`.
Bez wchodzenia do powłoki: `nix develop -c ./build-linux.sh`.
Wersja nixpkgs jest przypięta w `flake.lock`; aktualizacja: `nix flake update`.

---

## English

Sends today's Garmin suggested workout (Daily Suggested Workout) from a device
connected by USB to intervals.icu, which forwards it to Zwift.
Runs on Windows and Linux, with a Polish and English interface.

### Usage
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

### Windows

**Run:** `build\windows\GarminSync.exe`. A single file, no install.

**Build:**
1. Install Python 3.10 or newer from <https://www.python.org/downloads/>
   (tick “Add python.exe to PATH”).
2. In the project folder run:
   ```
   build-windows.bat
   ```
3. Output: `build\windows\GarminSync.exe`.

### Linux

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

A binary built on one distribution is best run on the same one
(on NixOS it is tied to `/nix/store`).

**MTP devices** (e.g. Edge 540, newer watches) are read through `kioclient` (KDE)
or `gio` (GNOME). One of them must be installed. On NixOS without them the app
uses `nix-shell`. Older Garmins that show up as a USB drive need no extra tools.

**Nix environment (flake):** `nix develop` provides Python with tkinter, `kioclient`
and `gio`. Inside it both `python3 garmin_sync.py` and `./build-linux.sh` work.
Without entering the shell: `nix develop -c ./build-linux.sh`.
nixpkgs is pinned in `flake.lock`; to update: `nix flake update`.

---

## Files / Pliki

| | |
|---|---|
| `garmin_sync.py` | the app / aplikacja (Python standard library + tkinter only) |
| `build-windows.bat` | Windows build / budowanie na Windowsie |
| `build-linux.sh` | Linux build / budowanie na Linuksie |
| `flake.nix`, `flake.lock` | Nix dev environment / środowisko Nix (`nix develop`) |
| `run-linux.sh` | run on Linux without building / uruchomienie na Linuksie bez budowania |
| `build/linux/`, `build/windows/` | build output (gitignored) / wyniki budowania (w .gitignore) |
