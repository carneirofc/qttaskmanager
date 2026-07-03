"""Pure psutil views for the MCP server — read-only, no Qt.

Mirrors the shape of ``data.py`` but shaped for JSON responses over MCP. Nothing
here modifies, kills or deletes anything; every function only *observes* the
machine. Safe to call from the MCP server's own daemon thread.
"""
from __future__ import annotations

import os
import time
from collections import defaultdict

import psutil

_SORT_KEYS = {
    "cpu": ("cpu", True),
    "mem": ("mem_mb", True),
    "pid": ("pid", False),
    "name": ("name", False),
    "threads": ("threads", True),
}


def system_metrics() -> dict:
    """CPU / memory / disk / network snapshot for the whole machine."""
    vm = psutil.virtual_memory()
    sm = psutil.swap_memory()

    freq = None
    try:
        f = psutil.cpu_freq()
        freq = round(f.current, 1) if f else None
    except Exception:
        freq = None

    load_avg = None
    try:
        load_avg = list(psutil.getloadavg())  # not on all platforms
    except (AttributeError, OSError):
        load_avg = None

    disks = []
    for part in psutil.disk_partitions(all=False):
        try:
            u = psutil.disk_usage(part.mountpoint)
        except (PermissionError, OSError):
            continue
        disks.append({
            "device": part.device,
            "mountpoint": part.mountpoint,
            "fstype": part.fstype,
            "total": u.total,
            "used": u.used,
            "free": u.free,
            "percent": u.percent,
        })

    disk_io = None
    try:
        io = psutil.disk_io_counters()
        if io:
            disk_io = {"read_bytes": io.read_bytes, "write_bytes": io.write_bytes}
    except Exception:
        disk_io = None

    net_io = None
    try:
        n = psutil.net_io_counters()
        if n:
            net_io = {"bytes_sent": n.bytes_sent, "bytes_recv": n.bytes_recv}
    except Exception:
        net_io = None

    boot = psutil.boot_time()
    per_cpu = psutil.cpu_percent(percpu=True)

    return {
        "cpu_percent": psutil.cpu_percent(),
        "per_cpu": per_cpu,
        "cpu_count": len(per_cpu),
        "cpu_freq_mhz": freq,
        "load_avg": load_avg,
        "memory": {
            "total": vm.total,
            "available": vm.available,
            "used": vm.used,
            "percent": vm.percent,
        },
        "swap": {"total": sm.total, "used": sm.used, "percent": sm.percent},
        "disks": disks,
        "disk_io": disk_io,
        "net_io": net_io,
        "boot_time": boot,
        "uptime_seconds": round(time.time() - boot, 1),
        "process_count": len(psutil.pids()),
    }


def list_processes(
    name: str | None = None,
    sort_by: str = "cpu",
    limit: int = 50,
    min_cpu: float = 0.0,
    min_mem_mb: float = 0.0,
) -> list[dict]:
    """Filtered/sorted process rows. Unknown ``sort_by`` falls back to cpu."""
    needle = name.lower() if name else None
    rows: list[dict] = []
    for p in psutil.process_iter(
        ["pid", "name", "status", "cpu_percent", "memory_info",
         "username", "num_threads"]
    ):
        try:
            info = p.info
            nm = info["name"] or ""
            if needle and needle not in nm.lower():
                continue
            mem = info["memory_info"]
            mem_mb = round(mem.rss / 1024 / 1024, 1) if mem else 0.0
            cpu = info["cpu_percent"] or 0.0
            if cpu < min_cpu or mem_mb < min_mem_mb:
                continue
            rows.append({
                "pid": info["pid"],
                "name": nm,
                "status": info["status"] or "",
                "cpu": cpu,
                "mem_mb": mem_mb,
                "threads": info["num_threads"] or 0,
                "user": info["username"] or "",
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    key, reverse = _SORT_KEYS.get(sort_by, _SORT_KEYS["cpu"])
    rows.sort(key=lambda r: r[key], reverse=reverse)
    if limit and limit > 0:
        rows = rows[:limit]
    return rows


def process_detail(pid: int) -> dict:
    """Rich read-only per-process info, or ``{"error": …}`` if gone/denied."""
    try:
        p = psutil.Process(pid)
        with p.oneshot():
            mem = p.memory_info()
            try:
                parent = p.parent()
                parent_info = {"pid": parent.pid, "name": parent.name()} if parent else None
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                parent_info = None
            try:
                open_files = [f.path for f in p.open_files()]
            except (psutil.AccessDenied, OSError):
                open_files = []
            try:
                conns = [
                    {
                        "fd": c.fd,
                        "laddr": f"{c.laddr.ip}:{c.laddr.port}" if c.laddr else "",
                        "raddr": f"{c.raddr.ip}:{c.raddr.port}" if c.raddr else "",
                        "state": c.status or "",
                    }
                    for c in p.net_connections(kind="inet")
                ]
            except (psutil.AccessDenied, OSError):
                conns = []
            return {
                "pid": p.pid,
                "name": p.name(),
                "status": p.status(),
                "exe": _safe(p.exe),
                "cmdline": " ".join(_safe(p.cmdline, default=[]) or []),
                "cwd": _safe(p.cwd),
                "username": _safe(p.username),
                "create_time": p.create_time(),
                "cpu_percent": p.cpu_percent(None),
                "memory": {"rss": mem.rss, "vms": mem.vms},
                "num_threads": p.num_threads(),
                "parent": parent_info,
                "open_files": open_files,
                "connections": conns,
            }
    except psutil.NoSuchProcess:
        return {"error": f"No process with pid {pid}"}
    except psutil.AccessDenied:
        return {"error": f"Access denied to pid {pid}"}


def list_connections(
    state: str | None = None,
    pid: int | None = None,
    port: int | None = None,
) -> list[dict]:
    """Inet connections with optional state/pid/port filters."""
    want_state = state.upper() if state else None
    try:
        pid_name: dict[int, str] = {
            p.pid: p.info["name"] or "" for p in psutil.process_iter(["name"])
        }
    except Exception:
        pid_name = {}

    out: list[dict] = []
    try:
        for c in psutil.net_connections(kind="inet"):
            cpid = c.pid or 0
            cstate = c.status or ""
            if want_state and cstate.upper() != want_state:
                continue
            if pid is not None and cpid != pid:
                continue
            lport = c.laddr.port if c.laddr else None
            rport = c.raddr.port if c.raddr else None
            if port is not None and port not in (lport, rport):
                continue
            out.append({
                "pid": cpid,
                "name": pid_name.get(cpid, ""),
                "laddr": f"{c.laddr.ip}:{c.laddr.port}" if c.laddr else "",
                "raddr": f"{c.raddr.ip}:{c.raddr.port}" if c.raddr else "",
                "state": cstate,
                "family": "IPv6" if c.family.name == "AF_INET6" else "IPv4",
            })
    except psutil.AccessDenied:
        pass
    return out


def _safe(fn, default=""):
    """Call a psutil accessor, swallowing access/gone errors."""
    try:
        return fn()
    except (psutil.AccessDenied, psutil.NoSuchProcess, OSError):
        return default
