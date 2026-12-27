import itertools
import ntpath
import os
import socket
import sys
import time
import types
from dataclasses import dataclass, field

import psutil

KB, MB, GB = 1024, 1024**2, 1024**3
DAY = 86_400

HOME = r"C:\Users\alex"
LOCAL = HOME + r"\AppData\Local"
ROAMING = HOME + r"\AppData\Roaming"
PROGRAMS = r"C:\Program Files"
PROGRAMS_X86 = r"C:\Program Files (x86)"
SYSTEM32 = r"C:\Windows\System32"
USER_MENU = ROAMING + r"\Microsoft\Windows\Start Menu\Programs"
SHARED_MENU = r"C:\ProgramData\Microsoft\Windows\Start Menu\Programs"

ENVIRONMENT = {
    "SystemRoot": r"C:\Windows",
    "SystemDrive": "C:",
    "USERPROFILE": HOME,
    "LOCALAPPDATA": LOCAL,
    "APPDATA": ROAMING,
    "TEMP": LOCAL + r"\Temp",
    "ProgramData": r"C:\ProgramData",
    "ProgramFiles": PROGRAMS,
    "ProgramFiles(x86)": PROGRAMS_X86,
    "PUBLIC": r"C:\Users\Public",
}

ALEX = r"DESKTOP-DEMO\alex"
SYSTEM = r"NT AUTHORITY\SYSTEM"
NETWORK = r"NT AUTHORITY\NETWORK SERVICE"
POSTGRES = r"NT SERVICE\postgresql"

LAN = "192.0.2.24"
LAN_V6 = "2001:db8:10::24"


@dataclass(frozen=True)
class DemoProcess:
    pid: int
    folder: str
    exe_name: str
    cpu: float
    mem_mb: float
    threads: int
    owner: str = ALEX
    args: str = ""
    state: str = psutil.STATUS_RUNNING

    @property
    def executable(self) -> str:
        return ntpath.join(self.folder, self.exe_name) if self.folder else ""

    @property
    def command(self) -> list[str]:
        if not self.folder:
            return []
        quoted = f'"{self.executable}"' if " " in self.executable else self.executable
        return [quoted, *self.args.split()]

    @property
    def info(self) -> dict:
        return {
            "pid": self.pid,
            "name": self.exe_name,
            "status": self.state,
            "cpu_percent": self.cpu,
            "memory_info": types.SimpleNamespace(rss=int(self.mem_mb * MB)),
            "username": self.owner,
            "num_threads": self.threads,
            "exe": self.executable,
            "cmdline": self.command,
        }

    def oneshot(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False

    def name(self) -> str:
        return self.exe_name

    def exe(self) -> str:
        return self.executable

    def cmdline(self) -> list[str]:
        return self.command

    def username(self) -> str:
        return self.owner

    def cpu_percent(self, _interval=None) -> float:
        return self.cpu


CHROME = PROGRAMS + r"\Google\Chrome\Application"
VSCODE = LOCAL + r"\Programs\Microsoft VS Code"
PYTHON = r"C:\Python314"
PG_BIN = PROGRAMS + r"\PostgreSQL\18\bin"
PG_DATA = r"C:\PostgreSQL\18\data"

PROCESSES = [
    DemoProcess(9412, PYTHON, "python.exe", 46.8, 412.6, 24,
                args="-m uvicorn shop.api:app --host 0.0.0.0 --port 8000 --reload"),
    DemoProcess(7120, CHROME, "chrome.exe", 31.2, 684.3, 47),
    DemoProcess(11864, VSCODE, "Code.exe", 22.5, 538.9, 38, args=r"C:\Projects\shop"),
    DemoProcess(13208, PROGRAMS + r"\nodejs", "node.exe", 14.1, 296.4, 18,
                args="node_modules/vite/bin/vite.js --port 5173"),
    DemoProcess(8344, CHROME, "chrome.exe", 9.4, 371.8, 22,
                args="--type=gpu-process --use-gl=angle"),
    DemoProcess(1688, SYSTEM32, "dwm.exe", 7.8, 142.7, 21, r"Window Manager\DWM-1"),
    DemoProcess(6032, PG_BIN, "postgres.exe", 6.2, 188.1, 9, POSTGRES, f"-D {PG_DATA}"),
    DemoProcess(10576, PROGRAMS + r"\Docker\Docker", "Docker Desktop.exe", 5.7, 263.5, 41),
    DemoProcess(12940, ROAMING + r"\Spotify", "Spotify.exe", 4.3, 318.2, 53),
    DemoProcess(4, "", "System", 3.6, 0.1, 262, SYSTEM),
    DemoProcess(15204, PROGRAMS + r"\obs-studio\bin\64bit", "obs64.exe", 3.1, 247.0, 64),
    DemoProcess(3980, r"C:\ProgramData\Microsoft\Windows Defender\Platform",
                "MsMpEng.exe", 2.9, 236.8, 33, SYSTEM),
    DemoProcess(5416, r"C:\Windows", "explorer.exe", 2.2, 194.6, 88),
    DemoProcess(10988, LOCAL + r"\slack", "slack.exe", 1.8, 402.1, 44, args="--startup"),
    DemoProcess(14020, VSCODE, "Code.exe", 1.6, 287.7, 19,
                args="--type=utility --utility-sub-type=node.mojom.NodeService"),
    DemoProcess(9908, PROGRAMS + r"\WindowsApps\Microsoft.WindowsTerminal",
                "WindowsTerminal.exe", 1.4, 96.3, 27),
    DemoProcess(8756, PROGRAMS + r"\Redis", "redis-server.exe", 1.1, 24.9, 7, NETWORK,
                "--port 6379"),
    DemoProcess(12316, PROGRAMS + r"\Git\usr\bin", "ssh-agent.exe", 0.9, 8.4, 3),
    DemoProcess(4212, PROGRAMS + r"\Mozilla Thunderbird", "thunderbird.exe", 0.8, 341.0, 61),
    DemoProcess(2244, SYSTEM32, "audiodg.exe", 0.7, 21.6, 6, r"NT AUTHORITY\LOCAL SERVICE"),
    DemoProcess(1320, SYSTEM32, "svchost.exe", 0.6, 38.2, 17, SYSTEM, "-k netsvcs -p"),
    DemoProcess(1012, SYSTEM32, "svchost.exe", 0.4, 19.7, 12, NETWORK, "-k RPCSS -p"),
    DemoProcess(2716, SYSTEM32, "svchost.exe", 0.3, 14.8, 9, NETWORK, "-k NetworkService -p"),
    DemoProcess(3308, SYSTEM32, "spoolsv.exe", 0.1, 11.3, 8, SYSTEM),
    DemoProcess(904, SYSTEM32, "lsass.exe", 0.1, 26.5, 11, SYSTEM),
    DemoProcess(880, SYSTEM32, "services.exe", 0.1, 12.2, 7, SYSTEM),
    DemoProcess(812, SYSTEM32, "winlogon.exe", 0.0, 10.1, 5, SYSTEM),
    DemoProcess(724, SYSTEM32, "csrss.exe", 0.0, 6.2, 13, SYSTEM),
    DemoProcess(516, SYSTEM32, "smss.exe", 0.0, 1.2, 2, SYSTEM),
    DemoProcess(6720, SYSTEM32, "RuntimeBroker.exe", 0.0, 31.4, 5),
    DemoProcess(7004, r"C:\Windows\SystemApps\MicrosoftWindows.Client.CBS",
                "SearchHost.exe", 0.0, 128.9, 36, state=psutil.STATUS_STOPPED),
    DemoProcess(11240, LOCAL + r"\Microsoft\OneDrive", "OneDrive.exe", 0.0, 88.6, 29,
                args="/background"),
    DemoProcess(16432, LOCAL + r"\Temp", "svch0st.exe", 0.2, 17.9, 4, args="-silent"),
    DemoProcess(16988, SYSTEM32 + r"\WindowsPowerShell\v1.0", "powershell.exe", 0.1, 72.4, 14,
                args="-nop -w hidden -EncodedCommand ZABlAG0AbwA="),
    DemoProcess(17320, HOME + r"\Downloads", "free-video-converter.exe", 0.1, 43.0, 8,
                args="--donate-level 1"),
    DemoProcess(15876, HOME + r"\Downloads", "putty.exe", 0.0, 9.8, 3),
    DemoProcess(14688, LOCAL + r"\Programs\local-sync", "local-sync.exe", 0.0, 35.2, 10,
                args="--socks 127.0.0.1:1080"),
]

UNSIGNED = {
    LOCAL + r"\Temp\svch0st.exe",
    HOME + r"\Downloads\free-video-converter.exe",
    LOCAL + r"\Programs\local-sync\local-sync.exe",
}


@dataclass(frozen=True)
class Endpoint:
    ip: str
    port: int


@dataclass(frozen=True)
class DemoConnection:
    pid: int
    laddr: Endpoint
    raddr: Endpoint | None
    status: str

    @property
    def family(self) -> socket.AddressFamily:
        return socket.AF_INET6 if ":" in self.laddr.ip else socket.AF_INET


def _listening(pid: int, port: int, ip: str = "0.0.0.0") -> DemoConnection:
    return DemoConnection(pid, Endpoint(ip, port), None, psutil.CONN_LISTEN)


def _established(pid: int, local_port: int, remote_ip: str, remote_port: int,
                 local_ip: str = LAN, status: str = psutil.CONN_ESTABLISHED) -> DemoConnection:
    return DemoConnection(pid, Endpoint(local_ip, local_port),
                          Endpoint(remote_ip, remote_port), status)


CONNECTIONS = [
    _listening(9412, 8000),
    _established(9412, 8000, "192.0.2.31", 50412),
    _established(9412, 8000, "192.0.2.58", 61877),
    _established(9412, 52811, "127.0.0.1", 5432, "127.0.0.1"),
    _established(9412, 52814, "127.0.0.1", 6379, "127.0.0.1"),
    _established(9412, 52902, "203.0.113.18", 443),
    _listening(6032, 5432, "127.0.0.1"),
    _listening(6032, 5432, "::1"),
    _established(6032, 5432, "127.0.0.1", 52811, "127.0.0.1"),
    _listening(8756, 6379, "127.0.0.1"),
    _established(8756, 6379, "127.0.0.1", 52814, "127.0.0.1"),
    _listening(13208, 5173, "::1"),
    _established(13208, 5173, "::1", 53120, "::1"),
    _established(7120, 53120, "::1", 5173, "::1"),
    _established(7120, 53144, "203.0.113.80", 443),
    _established(7120, 53151, "198.51.100.22", 443),
    _established(7120, 53160, "2001:db8:20::80", 443, LAN_V6),
    _established(7120, 53162, "203.0.113.94", 443, status=psutil.CONN_TIME_WAIT),
    _established(7120, 53170, "198.51.100.61", 443, status=psutil.CONN_CLOSE_WAIT),
    _established(11864, 53208, "198.51.100.140", 443),
    _established(14020, 53215, "203.0.113.141", 443),
    _established(10576, 53301, "198.51.100.7", 443),
    _listening(10576, 2375, "127.0.0.1"),
    _established(12940, 53344, "203.0.113.52", 4070),
    _established(12940, 53350, "2001:db8:30::52", 443, LAN_V6),
    _established(10988, 53377, "198.51.100.200", 443),
    _established(4212, 53402, "203.0.113.25", 993),
    _established(11240, 53418, "198.51.100.33", 443),
    _established(3980, 53433, "203.0.113.111", 443, status=psutil.CONN_SYN_SENT),
    _listening(1012, 135),
    _listening(1012, 135, "::"),
    _listening(4, 445, "::"),
    _listening(4, 139, LAN),
    _listening(880, 49668),
    _listening(904, 49664),
    _listening(3308, 49667),
    DemoConnection(2716, Endpoint("0.0.0.0", 5353), None, psutil.CONN_NONE),
    DemoConnection(2716, Endpoint("0.0.0.0", 5355), None, psutil.CONN_NONE),
    DemoConnection(1320, Endpoint("0.0.0.0", 123), None, psutil.CONN_NONE),
    _established(16432, 53590, "203.0.113.66", 4444),
    _listening(14688, 1080, "127.0.0.1"),
]


@dataclass(frozen=True)
class DemoFolder:
    path: str
    size: int
    files: int
    age_days: float


FOLDERS = [
    DemoFolder(LOCAL + r"\Temp", int(3.7 * GB), 8_214, 0),
    DemoFolder(LOCAL + r"\Google\Chrome\User Data\Default\Cache", int(1.9 * GB), 6_402, 0),
    DemoFolder(LOCAL + r"\Google\Chrome\User Data\Default\Code Cache", 412 * MB, 2_118, 0),
    DemoFolder(LOCAL + r"\Microsoft\Edge\User Data\Default\Cache", 236 * MB, 911, 12),
    DemoFolder(LOCAL + r"\Microsoft\Windows\Explorer", 184 * MB, 38, 1),
    DemoFolder(LOCAL + r"\Microsoft\OneDrive\logs", 61 * MB, 143, 0),
    DemoFolder(LOCAL + r"\D3DSCache", 328 * MB, 402, 2),
    DemoFolder(LOCAL + r"\NVIDIA\DXCache", int(1.3 * GB), 764, 1),
    DemoFolder(LOCAL + r"\CrashDumps", 742 * MB, 6, 18),
    DemoFolder(LOCAL + r"\npm-cache", int(2.4 * GB), 9_377, 1),
    DemoFolder(LOCAL + r"\pip\Cache", 918 * MB, 1_206, 3),
    DemoFolder(LOCAL + r"\uv\cache", int(4.6 * GB), 12_840, 0),
    DemoFolder(LOCAL + r"\ms-playwright", int(1.1 * GB), 1_512, 34),
    DemoFolder(LOCAL + r"\Spotify\Storage", int(1.6 * GB), 3_020, 0),
    DemoFolder(LOCAL + r"\slack\app-4.47", 389 * MB, 214, 9),
    DemoFolder(LOCAL + r"\Programs\Microsoft VS Code\resources", 462 * MB, 2_050, 9),
    DemoFolder(LOCAL + r"\OldPhotoEditor", int(1.2 * GB), 1_870, 640),
    DemoFolder(ROAMING + r"\Code\Cache", 287 * MB, 1_044, 0),
    DemoFolder(ROAMING + r"\Code\CachedExtensionVSIXs", 173 * MB, 29, 6),
    DemoFolder(ROAMING + r"\Code\User", 58 * MB, 611, 0),
    DemoFolder(ROAMING + r"\Slack\Cache", 341 * MB, 1_377, 0),
    DemoFolder(ROAMING + r"\Spotify\Users", 46 * MB, 88, 0),
    DemoFolder(ROAMING + r"\Thunderbird\Profiles", int(2.1 * GB), 412, 0),
    DemoFolder(ROAMING + r"\obs-studio", 34 * MB, 126, 5),
    DemoFolder(ROAMING + r"\Blender Foundation", int(1.8 * GB), 940, 310),
    DemoFolder(ROAMING + r"\TorrentBox", 268 * MB, 57, 820),
    DemoFolder(ROAMING + r"\Docker Desktop", 92 * MB, 71, 0),
    DemoFolder(r"C:\ProgramData\Docker", 640 * MB, 318, 0),
    DemoFolder(r"C:\ProgramData\Microsoft\Windows\WER", 127 * MB, 94, 4),
    DemoFolder(r"C:\ProgramData\Microsoft\Windows Defender\Scans\History", 83 * MB, 260, 0),
    DemoFolder(r"C:\ProgramData\LegacyPrinterSuite", 154 * MB, 233, 1_150),
    DemoFolder(HOME + r"\.nuget\packages", int(3.2 * GB), 11_068, 22),
    DemoFolder(HOME + r"\.cargo\registry", 874 * MB, 7_450, 47),
    DemoFolder(HOME + r"\.docker", 3 * MB, 41, 2),
    DemoFolder(HOME + r"\Downloads", int(8.3 * GB), 186, 0),
    DemoFolder(r"C:\Windows\Temp", 512 * MB, 1_190, 0),
    DemoFolder(r"C:\Windows\Prefetch", 21 * MB, 304, 0),
    DemoFolder(r"C:\Windows\SoftwareDistribution\Download", int(2.8 * GB), 1_733, 7),
    DemoFolder(r"C:\Windows\Logs\CBS", 356 * MB, 12, 1),
    DemoFolder(r"C:\Windows.old", int(17.4 * GB), 14_506, 23),
    DemoFolder(r"C:\$Recycle.Bin", 967 * MB, 75, 3),
    DemoFolder(PROGRAMS_X86 + r"\Steam\appcache", 148 * MB, 519, 4),
]

FILES = {
    r"C:\Windows\MEMORY.DMP": (int(1.7 * GB), 41),
    r"C:\hiberfil.sys": (int(12.8 * GB), 0),
    LOCAL + r"\Temp\svch0st.exe": (2 * MB, 0.2),
    HOME + r"\Downloads\free-video-converter.exe": (31 * MB, 0.6),
    HOME + r"\Downloads\putty.exe": (2 * MB, 90),
    LOCAL + r"\Programs\local-sync\local-sync.exe": (14 * MB, 0.4),
}

SHORTCUTS = {
    USER_MENU + r"\Spotify.lnk": ROAMING + r"\Spotify\Spotify.exe",
    USER_MENU + r"\Old Photo Editor.lnk": PROGRAMS + r"\OldPhotoEditor\PhotoEditor.exe",
    USER_MENU + r"\TorrentBox\TorrentBox.lnk": ROAMING + r"\TorrentBox\TorrentBox.exe",
    USER_MENU + r"\TorrentBox\Uninstall TorrentBox.lnk": ROAMING + r"\TorrentBox\uninstall.exe",
    SHARED_MENU + r"\Google Chrome.lnk": CHROME + r"\chrome.exe",
    SHARED_MENU + r"\Legacy Printer Suite\Printer Setup.lnk":
        PROGRAMS_X86 + r"\LegacyPrinterSuite\setup.exe",
    SHARED_MENU + r"\Legacy Printer Suite\Ink Monitor.lnk":
        PROGRAMS_X86 + r"\LegacyPrinterSuite\inkmon.exe",
    SHARED_MENU + r"\Blender\Blender 4.2.lnk":
        PROGRAMS + r"\Blender Foundation\Blender 4.2\blender-launcher.exe",
    HOME + r"\Desktop\Shop database.lnk": PROGRAMS + r"\pgAdmin 4\v8\runtime\pgAdmin4.exe",
    HOME + r"\Desktop\Racing Demo.lnk": r"D:\Games\RacingDemo\RacingDemo.exe",
    HOME + r"\Desktop\Projects.lnk": r"C:\Projects",
    r"C:\Users\Public\Desktop\Video Call.lnk": PROGRAMS_X86 + r"\VideoCall\VideoCall.exe",
}


@dataclass
class DemoEntry:
    path: str
    size: int = 0
    mtime: float = 0.0
    folder: bool = False

    @property
    def name(self) -> str:
        return ntpath.basename(self.path)

    def is_dir(self, *, follow_symlinks: bool = True) -> bool:
        return self.folder

    def is_file(self, *, follow_symlinks: bool = True) -> bool:
        return not self.folder

    def is_junction(self) -> bool:
        return False

    def stat(self, *, follow_symlinks: bool = True):
        return types.SimpleNamespace(st_size=self.size, st_mtime=self.mtime)


class DemoListing:
    def __init__(self, entries):
        self._entries = entries

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False

    def __iter__(self):
        return iter(self._entries)


class DemoDisk:
    def __init__(self, now: float):
        self._entries: dict[str, DemoEntry] = {}
        self._children: dict[str, list[DemoEntry]] = {}
        self._bulk: dict[str, tuple[DemoEntry, int]] = {}
        for spec in FOLDERS:
            self._add_folder(spec.path)
            sample = DemoEntry(ntpath.join(spec.path, "item.dat"), spec.size // spec.files,
                               now - spec.age_days * DAY)
            self._bulk[self._key(spec.path)] = (sample, spec.files)
        for path, (size, age_days) in FILES.items():
            self._add_file(path, size, now - age_days * DAY)
        for path in SHORTCUTS:
            self._add_file(path, 2 * KB, now - 200 * DAY)
        for process in PROCESSES:
            if process.folder and not self.exists(process.executable):
                self._add_file(process.executable, 4 * MB, now - 60 * DAY)
        self._add_folder(r"C:\Projects")

    @staticmethod
    def _key(path: str) -> str:
        return ntpath.normcase(ntpath.normpath(path))

    def _attach(self, entry: DemoEntry) -> None:
        self._entries[self._key(entry.path)] = entry
        parent = ntpath.dirname(entry.path)
        if parent != entry.path:
            self._add_folder(parent)
            self._children[self._key(parent)].append(entry)

    def _add_folder(self, path: str) -> None:
        if self._key(path) not in self._entries:
            self._children[self._key(path)] = []
            self._attach(DemoEntry(path, folder=True))

    def _add_file(self, path: str, size: int, mtime: float) -> None:
        self._attach(DemoEntry(path, size, mtime))

    def _entry(self, path: str) -> DemoEntry:
        entry = self._entries.get(self._key(path))
        if entry is None:
            raise FileNotFoundError(path)
        return entry

    def exists(self, path: str) -> bool:
        return bool(path) and self._key(path) in self._entries

    def isdir(self, path: str) -> bool:
        return self.exists(path) and self._entry(path).folder

    def isfile(self, path: str) -> bool:
        return self.exists(path) and not self._entry(path).folder

    def getsize(self, path: str) -> int:
        return self._entry(path).size

    def getmtime(self, path: str) -> float:
        return self._entry(path).mtime

    def scandir(self, path: str) -> DemoListing:
        if not self._entry(path).folder:
            raise NotADirectoryError(path)
        sample, count = self._bulk.get(self._key(path), (None, 0))
        return DemoListing(itertools.chain(self._children[self._key(path)],
                                           itertools.repeat(sample, count)))

    def as_os_module(self) -> types.SimpleNamespace:
        path = types.SimpleNamespace(**vars(ntpath))
        for name in ("exists", "isdir", "isfile", "getsize", "getmtime"):
            setattr(path, name, getattr(self, name))
        return types.SimpleNamespace(path=path, sep="\\", environ=dict(ENVIRONMENT),
                                     scandir=self.scandir)


REG_SZ, REG_EXPAND_SZ, REG_BINARY, REG_DWORD = 1, 2, 3, 4
UNINSTALL = r"Software\Microsoft\Windows\CurrentVersion\Uninstall"
APP_PATHS = r"Software\Microsoft\Windows\CurrentVersion\App Paths"
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_ONCE = r"Software\Microsoft\Windows\CurrentVersion\RunOnce"
CLASSES = r"Software\Classes\Applications"
HKCR, HKCU, HKLM, HKU = "HKCR", "HKCU", "HKLM", "HKU"
VIEW_64, VIEW_32 = 0x0100, 0x0200


def _program(name: str, publisher: str, version: str, location: str, exe: str,
             size_mb: int) -> dict:
    return {
        "DisplayName": (name, REG_SZ),
        "DisplayVersion": (version, REG_SZ),
        "Publisher": (publisher, REG_SZ),
        "InstallLocation": (location, REG_SZ),
        "DisplayIcon": (ntpath.join(location, exe), REG_SZ),
        "UninstallString": (f'"{ntpath.join(location, exe)}" --uninstall', REG_SZ),
        "InstallDate": ("20260914", REG_SZ),
        "EstimatedSize": (size_mb * KB, REG_DWORD),
        "NoModify": (1, REG_DWORD),
    }


REGISTRY = {
    (HKLM, VIEW_64): {
        UNINSTALL + r"\Docker Desktop": _program(
            "Docker Desktop", "Docker Inc.", "4.55.0", PROGRAMS + r"\Docker\Docker",
            "Docker Desktop.exe", 2_940),
        UNINSTALL + r"\Git_is1": _program(
            "Git", "The Git Development Community", "2.52.0", PROGRAMS + r"\Git",
            r"usr\bin\ssh-agent.exe", 341),
        UNINSTALL + r"\Google Chrome": _program(
            "Google Chrome", "Google LLC", "143.0.0.0", CHROME, "chrome.exe", 612),
        UNINSTALL + r"\Mozilla Thunderbird": _program(
            "Mozilla Thunderbird", "Mozilla", "146.0", PROGRAMS + r"\Mozilla Thunderbird",
            "thunderbird.exe", 274),
        UNINSTALL + r"\nodejs": _program(
            "Node.js", "Node.js Foundation", "24.12.0", PROGRAMS + r"\nodejs", "node.exe", 98),
        UNINSTALL + r"\OBS Studio": _program(
            "OBS Studio", "OBS Project", "32.0.4", PROGRAMS + r"\obs-studio",
            r"bin\64bit\obs64.exe", 488),
        UNINSTALL + r"\OldPhotoStudio": _program(
            "Photo Studio 2019", "Example Imaging", "11.2", PROGRAMS + r"\PhotoStudio",
            "studio.exe", 1_204),
        UNINSTALL + r"\PostgreSQL 18": _program(
            "PostgreSQL 18", "PostgreSQL Global Development Group", "18.1",
            PROGRAMS + r"\PostgreSQL\18", r"bin\postgres.exe", 905),
        UNINSTALL + r"\Redis": _program(
            "Redis", "Redis", "8.4.0", PROGRAMS + r"\Redis", "redis-server.exe", 26),
        APP_PATHS + r"\chrome.exe": {"": (CHROME + r"\chrome.exe", REG_SZ),
                                     "Path": (CHROME, REG_SZ)},
        APP_PATHS + r"\thunderbird.exe": {
            "": (PROGRAMS + r"\Mozilla Thunderbird\thunderbird.exe", REG_SZ)},
        APP_PATHS + r"\studio.exe": {"": (PROGRAMS + r"\PhotoStudio\studio.exe", REG_SZ)},
        RUN: {"InkMonitor": (f'"{PROGRAMS_X86}\\LegacyPrinterSuite\\inkmon.exe" /tray', REG_SZ),
              "SecurityHealth": (r"%SystemRoot%\System32\svchost.exe", REG_EXPAND_SZ)},
        CLASSES + r"\Code.exe": {"FriendlyAppName": ("Visual Studio Code", REG_SZ)},
        CLASSES + r"\obs64.exe": {"FriendlyAppName": ("OBS Studio", REG_SZ)},
    },
    (HKLM, VIEW_32): {
        UNINSTALL + r"\Steam": _program(
            "Steam", "Valve Corporation", "2.10", PROGRAMS_X86 + r"\Steam", "steam.exe", 420),
        UNINSTALL + r"\VideoCall": _program(
            "Video Call", "Example Software", "5.1", PROGRAMS_X86 + r"\VideoCall",
            "VideoCall.exe", 188),
        APP_PATHS + r"\inkmon.exe": {
            "": (PROGRAMS_X86 + r"\LegacyPrinterSuite\inkmon.exe", REG_SZ)},
    },
    (HKCU, 0): {
        UNINSTALL + r"\Microsoft VS Code": _program(
            "Microsoft Visual Studio Code (User)", "Microsoft Corporation", "1.107.1", VSCODE,
            "Code.exe", 462),
        UNINSTALL + r"\Slack": _program(
            "Slack", "Slack Technologies Inc.", "4.47", LOCAL + r"\slack", "slack.exe", 389),
        UNINSTALL + r"\Spotify": _program(
            "Spotify", "Spotify AB", "1.2.78", ROAMING + r"\Spotify", "Spotify.exe", 402),
        UNINSTALL + r"\Blender": _program(
            "Blender", "Blender Foundation", "4.2", PROGRAMS + r"\Blender Foundation\Blender 4.2",
            "blender.exe", 1_120),
        APP_PATHS + r"\TorrentBox.exe": {
            "": (ROAMING + r"\TorrentBox\TorrentBox.exe", REG_SZ)},
        RUN: {"OneDrive": (f'"{LOCAL}\\Microsoft\\OneDrive\\OneDrive.exe" /background', REG_SZ),
              "Slack": (f'"{LOCAL}\\slack\\slack.exe" --startup', REG_SZ),
              "TorrentBox": (ROAMING + r"\TorrentBox\TorrentBox.exe /minimized", REG_SZ),
              "WindowsHost": (LOCAL + r"\Temp\svch0st.exe -silent", REG_SZ)},
    },
}


@dataclass
class DemoKey:
    values: list[tuple] = field(default_factory=list)
    children: list[str] = field(default_factory=list)

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False


def _open_key(root: str, subkey: str, _reserved: int = 0, access: int = VIEW_64) -> DemoKey:
    view = 0 if root == HKCU else access & (VIEW_64 | VIEW_32) or VIEW_64
    entries = REGISTRY.get((root, view), {})
    prefix = subkey.lower() + "\\"
    values = next((v for k, v in entries.items() if k.lower() == subkey.lower()), None)
    children = sorted({k[len(prefix):].split("\\")[0]
                       for k in entries if k.lower().startswith(prefix)}, key=str.lower)
    if values is None and not children:
        raise FileNotFoundError(subkey)
    return DemoKey([(name, data, kind) for name, (data, kind) in (values or {}).items()], children)


def _nth(items: list, index: int):
    if index >= len(items):
        raise OSError(259, "No more data is available")
    return items[index]


def _query_value(key: DemoKey, wanted: str) -> tuple:
    for name, data, kind in key.values:
        if name.lower() == wanted.lower():
            return data, kind
    raise FileNotFoundError(wanted)


def _registry_module() -> types.ModuleType:
    module = types.ModuleType("winreg")
    vars(module).update(
        HKEY_CLASSES_ROOT=HKCR, HKEY_CURRENT_USER=HKCU, HKEY_LOCAL_MACHINE=HKLM, HKEY_USERS=HKU,
        KEY_READ=0x20019, KEY_WOW64_64KEY=VIEW_64, KEY_WOW64_32KEY=VIEW_32,
        REG_NONE=0, REG_SZ=REG_SZ, REG_EXPAND_SZ=REG_EXPAND_SZ, REG_BINARY=REG_BINARY,
        REG_DWORD=REG_DWORD, REG_MULTI_SZ=7, REG_QWORD=11,
        OpenKey=_open_key,
        EnumValue=lambda key, i: _nth(key.values, i),
        EnumKey=lambda key, i: _nth(key.children, i),
        QueryInfoKey=lambda key: (len(key.children), len(key.values), 0),
        QueryValueEx=_query_value,
    )
    return module


def _shortcut_reader(disk: DemoDisk) -> type:
    targets = {ntpath.normcase(link): target for link, target in SHORTCUTS.items()}

    class DemoShortcut:
        def __init__(self, path: str):
            self._path = path

        def symLinkTarget(self) -> str:
            return targets.get(ntpath.normcase(self._path), "")

        def exists(self) -> bool:
            return disk.exists(self._path)

    return DemoShortcut


def _signature_check(disk: DemoDisk):
    unsigned = {ntpath.normcase(path) for path in UNSIGNED}

    def verify(path: str) -> bool | None:
        if not disk.isfile(path):
            return None
        return ntpath.normcase(path) not in unsigned

    return verify


def install() -> None:
    os.environ.update(ENVIRONMENT)
    sys.modules["winreg"] = _registry_module()
    psutil.process_iter = lambda attrs=None, ad_value=None: iter(PROCESSES)
    psutil.net_connections = lambda kind="inet": list(CONNECTIONS)
    psutil.cpu_count = lambda logical=True: 16

    from procman import (
        appdata_data,
        disk_data,
        installed_data,
        links_data,
        registry_data,
        registry_explorer,
        scan_data,
        scan_tab,
        threat_data,
        winsig,
    )

    disk = DemoDisk(time.time())
    demo_os = disk.as_os_module()
    for module in (appdata_data, disk_data, installed_data, links_data, registry_data,
                   registry_explorer, scan_data, scan_tab, threat_data):
        module.os = demo_os
    links_data.QFileInfo = _shortcut_reader(disk)
    winsig.verify_embedded = _signature_check(disk)
