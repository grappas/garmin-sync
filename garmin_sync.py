#!/usr/bin/env python3
"""Garmin -> intervals.icu (-> Zwift): send today's Garmin suggested workout.

Window app (tkinter, standard library only) for Linux and Windows.
- remembers the intervals.icu API key
- watches for any Garmin device on USB (vendor id 091e)
- "Sync" copies the suggested workout (Garmin/Workouts/Guided/*.fit) off the
  device and plans it for today in intervals.icu, which forwards it to Zwift.
"""

from __future__ import annotations

import base64
import datetime
import json
import os
import queue
import shlex
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

APP = "Garmin → Zwift"
GARMIN_VID = "091e"
UA = "garmin-dsw-sync/1.1"  # Cloudflare rejects Python's default UA (error 1010)
WIN = sys.platform == "win32"
POLL_S = 3
KEY_URL = "https://intervals.icu/settings"  # API key: "Developer Settings" at the bottom

TEXT = {
    "pl": {
        "key_label": "Klucz API intervals.icu:",
        "key_help": "Jak zdobyć klucz: zaloguj się na stronie poniżej, przewiń na sam dół do "
                    "sekcji „Developer Settings” i skopiuj „API Key” (jeśli go nie ma, kliknij "
                    "„Generate”). Wklej go tutaj i kliknij Zapisz.",
        "show": "pokaż",
        "save": "Zapisz",
        "lang": "Język:",
        "enter_key": "Wpisz klucz i kliknij Zapisz",
        "checking": "Sprawdzam klucz…",
        "connected": "✓ Połączono: {who}",
        "saved": "Zapisano klucz w {path}",
        "device_box": "Urządzenie Garmin",
        "searching": "Szukam urządzenia…",
        "plug_in": "Podłącz urządzenie Garmin kablem USB…",
        "detected": "Wykryto: {names}",
        "sending": "Wysyłam…",
        "need_key": "Najpierw zapisz klucz API intervals.icu.",
        "working": "Kopiuję trening z urządzenia i wysyłam do intervals.icu…",
        "error": "Błąd: {msg}",
        "done": "✓ Wysłano „{name}” na dziś{extra}. Otwórz Zwift — trening będzie na dziś.",
        "minutes": "{n} min",
        "load": "obciążenie {n}",
        "err_key": "intervals.icu odrzuciło klucz API (HTTP {code})",
        "err_http": "intervals.icu: HTTP {code} {body}",
        "err_net": "brak połączenia z intervals.icu: {reason}",
        "err_no_tool": "brak narzędzia MTP: zainstaluj kioclient (KDE) albo gio (GNOME)",
        "err_copy": "kopiowanie z urządzenia się nie udało",
        "err_copy_slow": "kopiowanie z urządzenia trwało zbyt długo",
        "err_legacy": "{names} łączy się przez własnościowy protokół USB Garmina, który nie daje "
                      "dostępu do plików. Jeśli zegarek ma w ustawieniach „Tryb USB” (System → "
                      "Tryb USB), przełącz go na MTP albo „Pamięć masowa” i podłącz ponownie.",
        "err_not_found": "nie znalazłem sugestii treningu na urządzeniu (Garmin/Workouts/Guided). "
                         "Zsynchronizuj urządzenie z Garmin Connect.",
    },
    "en": {
        "key_label": "intervals.icu API key:",
        "key_help": "How to get the key: log in on the page below, scroll to the very bottom "
                    "to “Developer Settings” and copy the “API Key” (if there is none, click "
                    "“Generate”). Paste it here and click Save.",
        "show": "show",
        "save": "Save",
        "lang": "Language:",
        "enter_key": "Paste the key and click Save",
        "checking": "Checking the key…",
        "connected": "✓ Connected: {who}",
        "saved": "Key saved to {path}",
        "device_box": "Garmin device",
        "searching": "Looking for a device…",
        "plug_in": "Connect a Garmin device with a USB cable…",
        "detected": "Detected: {names}",
        "sending": "Sending…",
        "need_key": "Save your intervals.icu API key first.",
        "working": "Copying the workout from the device and sending it to intervals.icu…",
        "error": "Error: {msg}",
        "done": "✓ Sent “{name}” for today{extra}. Open Zwift — it is today's workout.",
        "minutes": "{n} min",
        "load": "load {n}",
        "err_key": "intervals.icu rejected the API key (HTTP {code})",
        "err_http": "intervals.icu: HTTP {code} {body}",
        "err_net": "cannot reach intervals.icu: {reason}",
        "err_no_tool": "no MTP tool found: install kioclient (KDE) or gio (GNOME)",
        "err_copy": "copying from the device failed",
        "err_copy_slow": "copying from the device took too long",
        "err_legacy": "{names} connects over Garmin's proprietary USB protocol, which gives no "
                      "access to files. If the watch has a “USB Mode” setting (System → USB Mode), "
                      "switch it to MTP or “Mass Storage” and reconnect.",
        "err_not_found": "no suggested workout found on the device (Garmin/Workouts/Guided). "
                         "Sync the device with Garmin Connect.",
    },
}
LANGS = {"pl": "Polski", "en": "English"}


def system_lang() -> str:
    if WIN:
        try:
            import ctypes
            return "pl" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x15 else "en"
        except Exception:  # noqa: BLE001
            return "en"
    for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        if os.environ.get(var):
            return "pl" if os.environ[var].lower().startswith("pl") else "en"
    return "en"


_lang = system_lang()


def t(key: str, **kw) -> str:
    return TEXT[_lang][key].format(**kw)


# --------------------------------------------------------------------- config
def config_path() -> Path:
    if WIN:
        base = Path(os.environ.get("APPDATA", Path.home()))
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "garmin-dsw" / "config"


def load_config() -> dict:
    cfg = {"ATHLETE_ID": "0", "API_KEY": ""}
    p = config_path()
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                cfg[k.strip()] = v.strip()
    return cfg


def save_config(cfg: dict) -> None:
    p = config_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    text = "# intervals.icu -> Settings -> Developer Settings\n"
    text += "".join(f"{k}={v}\n" for k, v in cfg.items())
    p.write_text(text, encoding="utf-8")
    if not WIN:
        p.chmod(0o600)


# ------------------------------------------------------------------ FIT parse
_BASE = {0x00: "B", 0x01: "b", 0x02: "B", 0x83: "h", 0x84: "H", 0x85: "i",
         0x86: "I", 0x88: "f", 0x89: "d", 0x0A: "B", 0x8B: "H", 0x8C: "I",
         0x8E: "q", 0x8F: "Q", 0x90: "Q", 0x0D: "B"}


def parse_fit(data: bytes) -> list[tuple[int, dict]]:
    """Minimal FIT reader: [(global_msg_num, {field_num: value})]."""
    hsize = data[0]
    end = hsize + struct.unpack_from("<I", data, 4)[0]
    pos, defs, out = hsize, {}, []
    while pos < end:
        h = data[pos]
        pos += 1
        if h & 0x80:                       # compressed timestamp header
            local = (h >> 5) & 3
        elif h & 0x40:                     # definition message
            local, dev = h & 0x0F, h & 0x20
            endian = "<" if data[pos + 1] == 0 else ">"
            gnum = struct.unpack_from(endian + "H", data, pos + 2)[0]
            n = data[pos + 4]
            pos += 5
            fields = [tuple(data[pos + 3 * i: pos + 3 * i + 3]) for i in range(n)]
            pos += 3 * n
            devsize = 0
            if dev:
                nd = data[pos]
                pos += 1
                devsize = sum(data[pos + 3 * i + 1] for i in range(nd))
                pos += 3 * nd
            defs[local] = (gnum, endian, fields, devsize)
            continue
        else:
            local = h & 0x0F
        gnum, endian, fields, devsize = defs[local]
        vals = {}
        for fnum, size, bt in fields:
            raw = data[pos: pos + size]
            pos += size
            if bt == 0x07:
                vals[fnum] = raw.split(b"\0", 1)[0].decode("utf-8", "replace")
            else:
                fmt = _BASE.get(bt, "B")
                if struct.calcsize(fmt) == size:
                    vals[fnum] = struct.unpack(endian + fmt, raw)[0]
        pos += devsize
        out.append((gnum, vals))
    return out


SPORTS = {1: "Run", 2: "Ride", 5: "Swim", 11: "Walk", 15: "Rowing", 17: "Hike"}


def workout_info(data: bytes) -> dict:
    """Name, intervals.icu type and approx. duration of a FIT workout file."""
    name, sport, steps = "Trening", 2, []
    for gnum, v in parse_fit(data):
        if gnum == 26:                     # workout
            name = v.get(8) or name
            sport = v.get(4, sport)
        elif gnum == 27:                   # workout_step
            steps.append(v)
    secs, dur = 0.0, []
    for s in steps:
        dtype, dval = s.get(1), s.get(2) or 0
        if dtype == 0:                     # time (ms)
            d = dval / 1000
        elif dtype == 6:                   # repeat_until_steps_cmplt
            d = (max(s.get(4, 1) or 1, 1) - 1) * sum(dur[dval:])
        else:
            d = 0
        dur.append(d)
        secs += d
    return {"name": name, "type": SPORTS.get(sport, "Ride"), "minutes": round(secs / 60)}


# ---------------------------------------------------------------- intervals
def api(key: str, path: str, body=None):
    url = "https://intervals.icu/api/v1" + path
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method="POST" if data else "GET")
    req.add_header("Authorization",
                   "Basic " + base64.b64encode(f"API_KEY:{key}".encode()).decode())
    req.add_header("User-Agent", UA)
    if data:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise RuntimeError(t("err_key", code=e.code))
        raise RuntimeError(t("err_http", code=e.code,
                             body=e.read()[:200].decode(errors="replace")))
    except urllib.error.URLError as e:
        raise RuntimeError(t("err_net", reason=e.reason))


def upload(cfg: dict, fit: bytes, info: dict) -> dict:
    day = datetime.date.today()
    # same external_id as the CLI script for rides, so the two never duplicate
    ext = f"garmin-dsw-{day}" + ("" if info["type"] == "Ride" else f"-{info['type']}")
    event = {
        "category": "WORKOUT",
        "type": info["type"],
        "start_date_local": f"{day}T00:00:00",
        "external_id": ext,
        "filename": "adc_wrkt.fit",
        "file_contents_base64": base64.b64encode(fit).decode(),
    }
    res = api(cfg["API_KEY"], f"/athlete/{cfg.get('ATHLETE_ID', '0')}"
                              "/events/bulk?upsert=true", [event])
    return res[0] if res else {}


# ------------------------------------------------------------------- devices
def _run(cmd: list[str], timeout=120) -> subprocess.CompletedProcess:
    kw = {}
    if WIN:
        kw["creationflags"] = 0x08000000   # CREATE_NO_WINDOW
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                          encoding="utf-8", errors="replace", **kw)


# Suggested-workout files: Edge (adc_wrkt.fit), watches (dws-cy.fit = cycling,
# dws-ru.fit = running, ...). Cycling first: the target is Zwift.
FIT_PRIORITY = ("adc_wrkt", "dws-cy")


def _pick_fit(names: list[str]) -> str | None:
    fits = sorted(n for n in names if n.lower().endswith(".fit"))
    for prefix in FIT_PRIORITY:
        for n in fits:
            if n.lower().startswith(prefix):
                return n
    return fits[0] if fits else None


class LinuxDevices:
    def __init__(self):
        self.legacy: list[str] = []  # devices on Garmin's own USB protocol (no files)

    def detect(self) -> list[str]:
        found, legacy = [], []
        for d in Path("/sys/bus/usb/devices").glob("*"):
            try:
                if (d / "idVendor").read_text().strip() != GARMIN_VID:
                    continue
                pid = (d / "idProduct").read_text().strip()
            except OSError:
                continue
            try:
                name = (d / "product").read_text().strip()
            except OSError:
                name = ""
            if not name:  # some devices report no USB name; mass storage has a model
                for m in d.glob("*:*/host*/target*/*/model"):
                    try:
                        name = "Garmin " + m.read_text().strip()
                        break
                    except OSError:
                        pass
            name = name or f"Garmin ({GARMIN_VID}:{pid})"
            classes = set()
            for i in d.glob("*:*"):
                try:
                    classes.add((i / "bInterfaceClass").read_text().strip())
                except OSError:
                    pass
            # 06 = MTP/still image, 08 = mass storage; only vendor-specific (ff) means
            # Garmin's proprietary protocol, which gives no access to files
            if classes and not classes & {"06", "08"}:
                legacy.append(name)
            found.append(name)
        self.legacy = legacy
        return found

    # -- USB mass storage (older Garmins): a mounted drive with a GARMIN folder
    def _mounts(self):
        try:
            lines = Path("/proc/mounts").read_text().splitlines()
        except OSError:
            return
        for line in lines:
            mnt = line.split()[1].replace("\\040", " ")
            if mnt.startswith(("/run/media/", "/media/", "/mnt")):
                yield Path(mnt)

    def _mount_garmin_drives(self) -> list[str]:
        """Mount unmounted Garmin USB drives with udisks (no root; desktops without
        an automounter, e.g. Hyprland). Returns the block devices it mounted."""
        if not shutil.which("udisksctl") or not shutil.which("lsblk"):
            return []
        try:
            out = _run(["lsblk", "-J", "-o", "PATH,VENDOR,LABEL,MOUNTPOINT,TRAN,TYPE"]).stdout
            devs = json.loads(out).get("blockdevices", [])
        except (OSError, ValueError, subprocess.SubprocessError):
            return []
        flat = []
        for d in devs:
            flat.append((d, d))
            flat += [(c, d) for c in d.get("children") or []]
        mounted = []
        for d, parent in flat:
            garmin = ((parent.get("vendor") or "").strip().lower() == "garmin"
                      or (d.get("label") or "").upper() == "GARMIN")
            if garmin and parent.get("tran") == "usb" and not d.get("mountpoint") \
                    and d.get("type") in ("disk", "part") and not d.get("children"):
                r = _run(["udisksctl", "mount", "-b", d["path"], "--no-user-interaction"])
                if r.returncode == 0:
                    mounted.append(d["path"])
        return mounted

    def _from_drive(self, dest: Path) -> Path | None:
        mounted = self._mount_garmin_drives()
        try:
            return self._copy_from_mounts(dest)
        finally:
            for dev in mounted:  # leave the device as we found it, safe to unplug
                _run(["udisksctl", "unmount", "-b", dev, "--no-user-interaction"])

    def _copy_from_mounts(self, dest: Path) -> Path | None:
        for mnt in self._mounts():
            for g in (mnt / "GARMIN", mnt / "Garmin"):
                guided = g / "Workouts" / "Guided"
                if not guided.is_dir():
                    guided = g / "WORKOUTS" / "GUIDED"
                if guided.is_dir():
                    name = _pick_fit([p.name for p in guided.iterdir()])
                    if name:
                        shutil.copyfile(guided / name, dest / name)
                        return dest / name
        return None

    # -- MTP through KDE KIO or GNOME gio
    def _tool(self):
        for exe in ("kioclient6", "kioclient", "kioclient5"):
            if shutil.which(exe):
                return "kio", [exe]
        if shutil.which("gio"):
            return "gio", ["gio"]
        if shutil.which("nix-shell"):
            return "kio", ["nix-shell", "-p", "kdePackages.kde-cli-tools", "--run"]
        return None, None

    def _call(self, base, args):
        if base[0] == "nix-shell":
            return _run(base + [shlex.join(["kioclient", *args])])
        return _run(base + args)

    def _ls(self, kind, base, uri) -> list[str]:
        r = self._call(base, ["ls", uri] if kind == "kio" else ["list", uri])
        return [n.strip().rstrip("/") for n in r.stdout.splitlines()
                if n.strip() not in ("", ".", "..")]

    def _from_mtp(self, dest: Path) -> Path | None:
        kind, base = self._tool()
        if not kind:
            raise RuntimeError(t("err_no_tool"))
        if kind == "kio":
            roots = [f"mtp:/{d}" for d in self._ls(kind, base, "mtp:/")]
            join = lambda u, n: f"{u}/{n}"
            copy = lambda u, p: ["--overwrite", "--noninteractive", "copy", u, f"file://{p}"]
        else:
            r = self._call(base, ["mount", "-li"])
            roots = sorted({l.split("=", 1)[1].strip().rstrip("/") for l in r.stdout.splitlines()
                            if "activation_root=mtp://" in l})
            for u in roots:
                self._call(base, ["mount", u + "/"])
            join = lambda u, n: f"{u}/{urllib.parse.quote(n)}"
            copy = lambda u, p: ["copy", u, str(p)]
        for root in roots:
            for storage in self._ls(kind, base, root):
                st = join(root, storage)
                for g in (n for n in self._ls(kind, base, st) if n.lower() == "garmin"):
                    for w in (n for n in self._ls(kind, base, join(st, g)) if n.lower() == "workouts"):
                        guided = join(join(join(st, g), w), "Guided")
                        name = _pick_fit(self._ls(kind, base, guided))
                        if name:
                            out = dest / name
                            self._call(base, copy(join(guided, name), out))
                            if out.exists() and out.stat().st_size:
                                return out
                            raise RuntimeError(t("err_copy"))
        return None

    def fetch(self, dest: Path) -> Path:
        got = self._from_drive(dest)
        if not got and self.legacy and len(self.legacy) == len(self.detect()):
            raise RuntimeError(t("err_legacy", names=", ".join(self.legacy)))
        got = got or self._from_mtp(dest)
        if not got:
            raise RuntimeError(t("err_not_found"))
        return got


_PS_DETECT = r"""
[Console]::OutputEncoding=[Text.Encoding]::UTF8
$usb = @(Get-CimInstance Win32_PnPEntity -Filter "DeviceID LIKE 'USB\\VID_091E&PID_%'" |
  Where-Object { $_.DeviceID -notmatch '&MI_' } |
  ForEach-Object { [pscustomobject]@{ name = $_.Name; id = $_.DeviceID } })
# mass-storage Garmins (e.g. Instinct 2) show up as "USB Mass Storage Device"; the disk has the model
$disks = @(Get-CimInstance Win32_DiskDrive -Filter "PNPDeviceID LIKE 'USBSTOR\\%VEN_GARMIN%'" |
  ForEach-Object { $_.Model })
ConvertTo-Json -Compress -Depth 3 -InputObject ([pscustomobject]@{ usb = $usb; disks = $disks })
"""

_PS_FETCH = r"""
[Console]::OutputEncoding=[Text.Encoding]::UTF8
$ErrorActionPreference = 'Stop'
$dest = $args[0]
$sh = New-Object -ComObject Shell.Application
function Child($folder, $name) {
  foreach ($i in $folder.Items()) { if ($i.IsFolder -and $i.Name -ieq $name) { return $i.GetFolder } }
  return $null
}
foreach ($dev in $sh.Namespace(17).Items()) {
  $f = $dev.GetFolder; if (-not $f) { continue }
  # drive letter: GARMIN is in its root; MTP device: one level down, per storage
  $roots = if ($dev.IsFileSystem) { @($f) } else { @($f.Items() | Where-Object IsFolder | ForEach-Object { $_.GetFolder }) }
  foreach ($r in $roots) {
    if (-not $r) { continue }
    $g = Child $r 'Garmin'; if (-not $g) { continue }
    $w = Child $g 'Workouts'; if (-not $w) { continue }
    $gd = Child $w 'Guided'; if (-not $gd) { continue }
    $items = @($gd.Items() | Where-Object { -not $_.IsFolder })
    $item = $items | Where-Object { $_.Name -like 'adc_wrkt*' } | Select-Object -First 1
    if (-not $item) { $item = $items | Where-Object { $_.Name -like 'dws-cy*' } | Select-Object -First 1 }
    if (-not $item) { $item = $items | Select-Object -First 1 }
    if (-not $item) { continue }
    $sh.Namespace($dest).CopyHere($item, 4 + 16 + 1024)
    for ($t = 0; $t -lt 120; $t++) {
      Start-Sleep -Milliseconds 500
      $out = Get-ChildItem -LiteralPath $dest -File | Where-Object Length -gt 0 | Select-Object -First 1
      if ($out) { Start-Sleep -Milliseconds 500; Write-Output $out.FullName; exit 0 }
    }
    Write-Error 'TIMEOUT'
  }
}
exit 3
"""


class WindowsDevices:
    def __init__(self):
        self.legacy: list[str] = []  # devices on Garmin's own USB protocol (no files)

    def _ps(self, script: str, *args: str) -> subprocess.CompletedProcess:
        return _run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                     "-Command", "& {" + script + "}", *args])

    def detect(self) -> list[str]:
        out = self._ps(_PS_DETECT).stdout.strip()
        data = json.loads(out) if out else {}
        usb = data.get("usb") or []
        usb = [usb] if isinstance(usb, dict) else usb
        disks = data.get("disks") or []
        disks = [disks] if isinstance(disks, str) else list(disks)
        found, legacy = [], []
        for dev in usb:
            name = (dev.get("name") or "").strip()
            if "garmin" not in name.lower() and disks:  # generic name: use the disk model
                name = disks.pop(0).replace(" USB Device", "").strip()
            name = name or "Garmin"
            if "&PID_0003" in (dev.get("id") or "").upper():  # Garmin's proprietary protocol
                legacy.append(name)
            found.append(name)
        self.legacy = legacy
        return found

    def fetch(self, dest: Path) -> Path:
        r = self._ps(_PS_FETCH, str(dest))
        if r.returncode == 3:
            if self.legacy and len(self.legacy) == len(self.detect()):
                raise RuntimeError(t("err_legacy", names=", ".join(self.legacy)))
            raise RuntimeError(t("err_not_found"))
        if r.returncode != 0:
            if "TIMEOUT" in r.stderr:
                raise RuntimeError(t("err_copy_slow"))
            raise RuntimeError(t("err_copy") + (": " + r.stderr.strip() if r.stderr.strip() else ""))
        return Path(r.stdout.strip().splitlines()[-1])


DEVICES = WindowsDevices() if WIN else LinuxDevices()


def sync(cfg: dict) -> str:
    with tempfile.TemporaryDirectory(prefix="garmin-dsw-") as tmp:
        fit = DEVICES.fetch(Path(tmp)).read_bytes()
    info = workout_info(fit)
    e = upload(cfg, fit, info)
    mins = round((e.get("moving_time") or 0) / 60) or info["minutes"]
    load = e.get("icu_training_load")
    extra = ", ".join(x for x in (t("minutes", n=mins) if mins else "",
                                  t("load", n=load) if load else "") if x)
    return t("done", name=e.get("name") or info["name"], extra=f" ({extra})" if extra else "")


# ------------------------------------------------------------------------ UI
def main() -> None:
    global _lang
    import tkinter as tk
    import webbrowser
    from tkinter import ttk

    cfg = load_config()
    if cfg.get("LANG") in TEXT:
        _lang = cfg["LANG"]
    ui: queue.Queue = queue.Queue()
    state = {"busy": False, "devices": None, "status": None, "acct": None}
    labels = []  # (widget, option, text key) re-translated on language change

    root = tk.Tk()
    root.title(APP)
    root.minsize(460, 0)
    pad = {"padx": 12, "pady": 6}

    def tr(widget, key, option="text"):
        labels.append((widget, option, key))
        widget.config(**{option: t(key)})
        return widget

    # --- language
    top = ttk.Frame(root)
    top.pack(fill="x", padx=12, pady=(8, 0))
    lang_var = tk.StringVar(value=LANGS[_lang])
    lang_box = ttk.Combobox(top, textvariable=lang_var, values=list(LANGS.values()),
                            state="readonly", width=9)
    lang_box.pack(side="right")
    tr(ttk.Label(top), "lang").pack(side="right", padx=6)

    # --- token
    box = ttk.LabelFrame(root, text="intervals.icu")
    box.pack(fill="x", **pad)
    tr(ttk.Label(box), "key_label").grid(row=0, column=0, columnspan=3, sticky="w",
                                         padx=8, pady=(6, 0))
    tr(ttk.Label(box, wraplength=420, justify="left", foreground="#555"), "key_help").grid(
        row=1, column=0, columnspan=3, sticky="w", padx=8, pady=(2, 0))
    link = tk.Label(box, text=KEY_URL, fg="#1a5fb4", cursor="hand2",
                    font=("TkDefaultFont", 9, "underline"))
    link.grid(row=2, column=0, columnspan=3, sticky="w", padx=8)
    link.bind("<Button-1>", lambda _e: webbrowser.open(KEY_URL))
    key_var = tk.StringVar(value=cfg.get("API_KEY", ""))
    entry = ttk.Entry(box, textvariable=key_var, show="•", width=34)
    entry.grid(row=3, column=0, sticky="we", padx=8, pady=4)
    show_var = tk.BooleanVar(value=False)
    tr(ttk.Checkbutton(box, variable=show_var,
                       command=lambda: entry.config(show="" if show_var.get() else "•")),
       "show").grid(row=3, column=1, padx=4)
    save_btn = tr(ttk.Button(box), "save")
    save_btn.grid(row=3, column=2, padx=8)
    acct = ttk.Label(box, text="", foreground="gray")
    acct.grid(row=4, column=0, columnspan=3, sticky="w", padx=8, pady=(0, 6))
    box.columnconfigure(0, weight=1)

    # --- device
    dbox = tr(ttk.LabelFrame(root), "device_box")
    dbox.pack(fill="x", **pad)
    dev_lbl = ttk.Label(dbox, text=t("searching"))
    dev_lbl.pack(side="left", padx=8, pady=10)
    sync_btn = ttk.Button(dbox, text="Sync")

    status = ttk.Label(root, text="", wraplength=430, justify="left")
    status.pack(fill="x", **pad)

    # Messages are stored as (key, kwargs) or raw text so they re-translate.
    def render(lbl, msg):
        if msg is None:
            lbl.config(text="")
            return
        kind, key, kw, color = msg
        lbl.config(text=t(key, **kw) if kind == "key" else key, foreground=color)

    def set_status(key, ok=None, raw=False, **kw):
        color = {True: "#1a7f37", False: "#c62828"}.get(ok, "")
        state["status"] = ("raw" if raw else "key", key, kw, color)
        render(status, state["status"])

    def set_acct(key, color="gray", raw=False, **kw):
        state["acct"] = ("raw" if raw else "key", key, kw, color)
        render(acct, state["acct"])

    def show_devices(names, force=False):
        if names == state["devices"] and not force:
            return
        state["devices"] = names
        if names is None:
            dev_lbl.config(text=t("searching"))
        elif names:
            dev_lbl.config(text=t("detected", names=", ".join(names)))
            sync_btn.pack(side="right", padx=8, pady=6)
        else:
            dev_lbl.config(text=t("plug_in"))
            sync_btn.pack_forget()

    def change_lang(_e=None):
        global _lang
        _lang = next(k for k, v in LANGS.items() if v == lang_var.get())
        cfg["LANG"] = _lang
        save_config(cfg)
        for w, opt, key in labels:
            w.config(**{opt: t(key)})
        render(status, state["status"])
        render(acct, state["acct"])
        show_devices(state["devices"], force=True)
        if state["busy"]:
            sync_btn.config(text=t("sending"))
    lang_box.bind("<<ComboboxSelected>>", change_lang)

    def bg(fn, done):
        """Run fn in a thread; done(result_or_exception) on the UI thread."""
        def work():
            try:
                res = fn()
            except Exception as exc:  # noqa: BLE001 — shown to the user
                res = exc
            ui.put(lambda: done(res))
        threading.Thread(target=work, daemon=True).start()

    def check_key():
        key = key_var.get().strip()
        if not key:
            set_acct("enter_key")
            return
        set_acct("checking")

        def done(res):
            if isinstance(res, Exception):
                set_acct(str(res), "#c62828", raw=True)
            else:
                set_acct("connected", "#1a7f37", who=res.get("name") or res.get("id"))
        bg(lambda: api(key, "/athlete/0"), done)

    def save():
        cfg["API_KEY"] = key_var.get().strip()
        save_config(cfg)
        set_status("saved", path=config_path())
        check_key()
    save_btn.config(command=save)
    entry.bind("<Return>", lambda _e: save())

    def do_sync():
        if state["busy"]:
            return
        if not cfg.get("API_KEY"):
            set_status("need_key", False)
            return
        state["busy"] = True
        sync_btn.config(state="disabled", text=t("sending"))
        set_status("working")

        def done(res):
            state["busy"] = False
            sync_btn.config(state="normal", text="Sync")
            if isinstance(res, Exception):
                set_status(t("error", msg=res), False, raw=True)
            else:
                set_status(res, True, raw=True)
        bg(lambda: sync(dict(cfg)), done)
    sync_btn.config(command=do_sync)

    def poll():
        while True:
            try:
                names = DEVICES.detect()
            except Exception:  # noqa: BLE001 — keep polling
                names = []
            ui.put(lambda n=names: show_devices(n))
            time.sleep(POLL_S)
    threading.Thread(target=poll, daemon=True).start()

    def pump():
        while not ui.empty():
            ui.get_nowait()()
        root.after(100, pump)
    pump()
    check_key()
    root.mainloop()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--info":  # debug: describe a FIT file
        print(workout_info(Path(sys.argv[2]).read_bytes()))
    else:
        main()
