"""Measure the picture's cost in a TEST COPY of a Virtual Villagers game (MEASUREMENT ONLY; tools/perf/README.md).

usage: python measure.py <game exe> <picture width: 800 or 1024> <out.json> <seconds>
                         --tools <folder with inject.exe and perfprobe.dll>
                         [--full] [--keys k1,k2,...] [--shots] [--gap SECONDS]

Starts the exe (in its own folder), sizes its window without activating it -- the work area, or with --full the
client area the screen's own size (what full screen draws) -- injects perfprobe.dll, then for <seconds>:
  * process CPU time / wall time, and the GPU 3D engine utilization of the process (performance counters);
  * per frame (from the probe): time inside SDL_UpdateTexture and SDL_RenderPresent, frame interval, identical
    frames;
  * each key in --keys (one every --gap seconds, default 3), posted to the game's window only: "enter", "esc",
    "space", "f1", "tab", a letter, or "click:<fx>:<fy>" (a click at that fraction of the client area).  For each:
    the time from posting it to the game's first changed frame (probe) and to the window's picture changing
    (PrintWindow, so other windows on top do not matter), and the difference: what the drawing adds;
  * --shots: a picture of the window (PrintWindow) at the start and 2 s after each key, saved beside <out.json>.
Then the game is closed cleanly (WM_CLOSE to its window, as the window's X does); only if it has not quit after 20 s
is the process this script started ended.  Nothing else is touched.  Never point it at a real install: the game
writes its saves to Documents\\LDW\\<exe name>, so rename a test copy's exe to get a new, empty save folder.
"""
from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes as wt
import json
import os
import statistics
import subprocess
import time

ap = argparse.ArgumentParser()
ap.add_argument("exe")
ap.add_argument("frame_w", type=int)
ap.add_argument("out")
ap.add_argument("seconds", type=float)
ap.add_argument("--tools", required=True)
ap.add_argument("--full", action="store_true")
ap.add_argument("--keys", default="")
ap.add_argument("--gap", type=float, default=3.0)
ap.add_argument("--shots", action="store_true")
ap.add_argument("--settle", type=float, default=0.0, help="seconds to wait after the window opens (loading)")
ap.add_argument("--keep-size", action="store_true", help="leave the window as the game opened it (full screen too)")
args = ap.parse_args()
keys = [k for k in args.keys.split(",") if k]

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
u32 = ctypes.WinDLL("user32", use_last_error=True)
g32 = ctypes.WinDLL("gdi32")
u32.SetProcessDPIAware()
vp = ctypes.c_void_p
u32.GetDC.restype = vp
u32.GetDC.argtypes = [wt.HWND]
u32.ReleaseDC.argtypes = [wt.HWND, vp]
u32.PrintWindow.argtypes = [wt.HWND, vp, wt.UINT]
g32.CreateCompatibleDC.restype = vp
g32.CreateCompatibleDC.argtypes = [vp]
g32.CreateCompatibleBitmap.restype = vp
g32.CreateCompatibleBitmap.argtypes = [vp, ctypes.c_int, ctypes.c_int]
g32.SelectObject.restype = vp
g32.SelectObject.argtypes = [vp, vp]
g32.DeleteObject.argtypes = [vp]
g32.DeleteDC.argtypes = [vp]
g32.SetStretchBltMode.argtypes = [vp, ctypes.c_int]
g32.StretchBlt.argtypes = [vp, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, vp, ctypes.c_int, ctypes.c_int,
                           ctypes.c_int, ctypes.c_int, wt.DWORD]
g32.GetBitmapBits.argtypes = [vp, ctypes.c_long, vp]
k32.OpenFileMappingW.restype = wt.HANDLE
k32.MapViewOfFile.restype = vp
k32.MapViewOfFile.argtypes = [wt.HANDLE, wt.DWORD, wt.DWORD, wt.DWORD, ctypes.c_size_t]
PW_CLIENTONLY_FULL = 1 | 2   # PW_CLIENTONLY | PW_RENDERFULLCONTENT (Direct3D content too)


class FILETIME(ctypes.Structure):
    _fields_ = [("lo", wt.DWORD), ("hi", wt.DWORD)]


def cpu_seconds(handle):
    c, e, k, u = FILETIME(), FILETIME(), FILETIME(), FILETIME()
    k32.GetProcessTimes(handle, ctypes.byref(c), ctypes.byref(e), ctypes.byref(k), ctypes.byref(u))
    return ((k.hi << 32 | k.lo) + (u.hi << 32 | u.lo)) / 1e7


class PMC(ctypes.Structure):   # PROCESS_MEMORY_COUNTERS_EX
    _fields_ = [("cb", wt.DWORD), ("faults", wt.DWORD), ("peak_ws", ctypes.c_size_t), ("ws", ctypes.c_size_t),
                ("a", ctypes.c_size_t), ("b", ctypes.c_size_t), ("c", ctypes.c_size_t), ("d", ctypes.c_size_t),
                ("pagefile", ctypes.c_size_t), ("peak_pagefile", ctypes.c_size_t), ("private", ctypes.c_size_t)]


class IOC(ctypes.Structure):   # IO_COUNTERS
    _fields_ = [(n, ctypes.c_uint64) for n in ("r_ops", "w_ops", "o_ops", "r_bytes", "w_bytes", "o_bytes")]


def memory_mb(handle):
    """Working set, peak working set and private bytes (RAM), in MB."""
    m = PMC()
    m.cb = ctypes.sizeof(m)
    ctypes.WinDLL("psapi").GetProcessMemoryInfo(handle, ctypes.byref(m), m.cb)
    return {"ws": m.ws / 2**20, "peak_ws": m.peak_ws / 2**20, "private": m.private / 2**20}


def io_counters(handle):
    c = IOC()
    k32.GetProcessIoCounters(handle, ctypes.byref(c))
    return c


def vram_mb(pid):
    """The process's dedicated and shared GPU memory (performance counters), in MB; None when unreadable."""
    cmd = ("$s = (Get-Counter -Counter '\\GPU Process Memory(pid_%d_*)\\Dedicated Usage',"
           "'\\GPU Process Memory(pid_%d_*)\\Shared Usage' -ErrorAction SilentlyContinue).CounterSamples; "
           "'{0} {1}' -f ($s | ? Path -like '*dedicated*' | Measure-Object CookedValue -Sum).Sum, "
           "($s | ? Path -like '*shared*' | Measure-Object CookedValue -Sum).Sum") % (pid, pid)
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, text=True,
                             timeout=90).stdout.split()
        return {"dedicated": float(out[0]) / 2**20, "shared": float(out[1]) / 2**20}
    except Exception:   # noqa: BLE001
        return None


def qpc_ms():
    c, f = ctypes.c_int64(), ctypes.c_int64()
    k32.QueryPerformanceCounter(ctypes.byref(c))
    k32.QueryPerformanceFrequency(ctypes.byref(f))
    return 1000.0 * c.value / f.value


def find_window(pid):
    found = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(hwnd, lp):
        p = wt.DWORD()
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid and u32.IsWindowVisible(hwnd):
            buf = ctypes.create_unicode_buffer(64)
            u32.GetClassNameW(hwnd, buf, 64)
            if buf.value.startswith("Virtual Villagers"):
                found.append(hwnd)
                return False
        return True
    u32.EnumWindows(cb, 0)
    return found[0] if found else None


VK = {"space": 0x20, "esc": 0x1B, "enter": 0x0D, "f1": 0x70, "tab": 0x09}


def _foreground_other(hwnd):
    """Brings the desktop forward (as Alt-Tab away would); the game loses the foreground."""
    u32.SetForegroundWindow(u32.GetShellWindow())


# Window actions usable in --keys: minimize / restore (the window's own system commands), away / back (the
# foreground to the desktop and back to the game, as Alt-Tab does), wait (nothing).
WINDOW_ACTIONS = {
    "minimize": lambda hwnd: u32.PostMessageW(hwnd, 0x0112, 0xF020, 0),   # WM_SYSCOMMAND SC_MINIMIZE
    "restore": lambda hwnd: u32.PostMessageW(hwnd, 0x0112, 0xF120, 0),    # WM_SYSCOMMAND SC_RESTORE
    "away": _foreground_other,
    "back": lambda hwnd: u32.SetForegroundWindow(hwnd),
    "wait": lambda hwnd: None,
}


def post_key(hwnd, key):
    """Posts the key; returns the QPC time of the press (the click's button-down)."""
    if key in WINDOW_ACTIONS:
        t = qpc_ms()
        WINDOW_ACTIONS[key](hwnd)
        return t
    if key.startswith("click"):
        _, fx, fy = key.split(":")
        rc = wt.RECT()
        u32.GetClientRect(hwnd, ctypes.byref(rc))
        x, y = int(rc.right * float(fx)), int(rc.bottom * float(fy))
        lp = (y << 16) | (x & 0xFFFF)
        u32.PostMessageW(hwnd, 0x0200, 0, lp)
        time.sleep(0.1)
        u32.PostMessageW(hwnd, 0x0200, 0, lp)
        time.sleep(0.1)
        t = qpc_ms()
        u32.PostMessageW(hwnd, 0x0201, 1, lp)
        time.sleep(0.08)
        u32.PostMessageW(hwnd, 0x0202, 0, lp)
        return t
    vk, ch = (VK[key], None) if key in VK else (ord(key.upper()), ord(key.lower()))
    sc = u32.MapVirtualKeyW(vk, 0)
    t = qpc_ms()
    u32.PostMessageW(hwnd, 0x0100, vk, 1 | (sc << 16))   # WM_KEYDOWN
    if ch is not None:
        u32.PostMessageW(hwnd, 0x0102, ch, 1 | (sc << 16))   # WM_CHAR
    time.sleep(0.05)
    u32.PostMessageW(hwnd, 0x0101, vk, 1 | (sc << 16) | (3 << 30))   # WM_KEYUP
    return t


class Grabber:
    """The window's client area as drawn (PrintWindow), shrunk to 64x48 for change detection, or whole for a shot."""

    def __init__(self, hwnd):
        self.hwnd = hwnd
        self.sdc = u32.GetDC(None)
        self.size = None
        self.small_dc = g32.CreateCompatibleDC(self.sdc)
        self.small = g32.CreateCompatibleBitmap(self.sdc, 64, 48)
        g32.SelectObject(self.small_dc, self.small)
        g32.SetStretchBltMode(self.small_dc, 3)   # COLORONCOLOR: fast
        self.buf = (ctypes.c_uint32 * (64 * 48))()

    def _full(self):
        rc = wt.RECT()
        u32.GetClientRect(self.hwnd, ctypes.byref(rc))
        size = (rc.right, rc.bottom)
        if size != self.size:
            if self.size is not None:
                g32.DeleteDC(self.dc)
                g32.DeleteObject(self.bmp)
            self.dc = g32.CreateCompatibleDC(self.sdc)
            self.bmp = g32.CreateCompatibleBitmap(self.sdc, size[0], size[1])
            g32.SelectObject(self.dc, self.bmp)
            self.size = size
        u32.PrintWindow(self.hwnd, self.dc, PW_CLIENTONLY_FULL)
        return size

    def small_picture(self):
        w, h = self._full()
        g32.StretchBlt(self.small_dc, 0, 0, 64, 48, self.dc, 0, 0, w, h, 0x00CC0020)
        g32.GetBitmapBits(self.small, 64 * 48 * 4, self.buf)
        return bytes(self.buf)

    def save(self, path):
        from PIL import Image   # only for --shots
        w, h = self._full()
        if w <= 0 or h <= 0:   # minimized: no picture to save
            return
        data = (ctypes.c_uint8 * (w * h * 4))()
        g32.GetBitmapBits(self.bmp, w * h * 4, data)
        Image.frombuffer("RGBX", (w, h), bytes(data), "raw", "BGRX", 0, 1).convert("RGB").save(path)


def close_cleanly(proc, hwnd):
    """WM_CLOSE to the game's window (as its X button); the process is ended only if it has not quit after 20 s."""
    if proc.poll() is None and hwnd:
        u32.PostMessageW(hwnd, 0x0010, 0, 0)
        try:
            proc.wait(timeout=20)
            return "closed"
        except subprocess.TimeoutExpired:
            pass
    if proc.poll() is None:
        proc.kill()   # only the process this script started
        proc.wait()
        return "ended (did not quit after WM_CLOSE)"
    return "closed"


def stats(values):
    values = sorted(values)
    if not values:
        return None
    return {"mean": statistics.mean(values), "p50": values[len(values) // 2],
            "p99": values[min(len(values) - 1, int(len(values) * 0.99))], "max": values[-1]}


t_start = time.perf_counter()
proc = subprocess.Popen([args.exe], cwd=os.path.dirname(os.path.abspath(args.exe)))
pid = proc.pid
result = {"exe": os.path.basename(args.exe), "full": args.full}
hwnd = None
try:
    for _ in range(6000):   # a start can take minutes (a new exe's virus scan, a busy PC)
        hwnd = find_window(pid)
        if hwnd:
            break
        time.sleep(0.1)
    if not hwnd:
        raise SystemExit("no window")
    result["window_after_s"] = time.perf_counter() - t_start
    time.sleep(2.0 + args.settle)
    wr, cr = wt.RECT(), wt.RECT()
    u32.GetWindowRect(hwnd, ctypes.byref(wr))
    u32.GetClientRect(hwnd, ctypes.byref(cr))
    pt = wt.POINT(0, 0)
    u32.ClientToScreen(hwnd, ctypes.byref(pt))
    bl, bt = pt.x - wr.left, pt.y - wr.top
    bw, bh = (wr.right - wr.left) - cr.right, (wr.bottom - wr.top) - cr.bottom
    if args.full:
        target = (0, 0, u32.GetSystemMetrics(0), u32.GetSystemMetrics(1))
    else:
        rc = wt.RECT()
        u32.SystemParametersInfoW(0x30, 0, ctypes.byref(rc), 0)   # SPI_GETWORKAREA
        target = (rc.left, rc.top, rc.right - rc.left - bw, rc.bottom - rc.top - bh)
    # SWP_NOZORDER | SWP_NOACTIVATE: the client area at target, the window not brought forward
    if not args.keep_size:
        u32.SetWindowPos(hwnd, None, target[0] - bl, target[1] - bt, target[2] + bw, target[3] + bh, 0x0004 | 0x0010)
    time.sleep(1.5)
    r = subprocess.run([os.path.join(args.tools, "inject.exe"), str(pid),
                        os.path.abspath(os.path.join(args.tools, "perfprobe.dll")), str(args.frame_w)],
                       capture_output=True, text=True)
    result["inject"] = r.stdout.strip()
    h = k32.OpenProcess(0x1000, False, pid)   # PROCESS_QUERY_LIMITED_INFORMATION
    m = k32.OpenFileMappingW(0x0004, False, f"Local\\vvperfprobe_{pid}")
    base = k32.MapViewOfFile(m, 0x0004, 0, 0, 0)
    if not base:
        raise SystemExit(f"no probe: {r.stdout!r} {r.stderr!r}")
    grab = Grabber(hwnd)
    n_samples = max(1, int(args.seconds) - 3)
    gpu_cmd = (f"$x = Get-Counter -Counter '\\GPU Engine(pid_{pid}_*engtype_3D)\\Utilization Percentage' "
               f"-SampleInterval 1 -MaxSamples {n_samples} -ErrorAction SilentlyContinue; "
               "$x | ForEach-Object { ($_.CounterSamples | Measure-Object CookedValue -Sum).Sum }")
    gpu_proc = subprocess.Popen(["powershell", "-NoProfile", "-Command", gpu_cmd], stdout=subprocess.PIPE, text=True)
    result["memory_mb_start"], io0 = memory_mb(h), io_counters(h)
    c0, w0, q0 = cpu_seconds(h), time.perf_counter(), qpc_ms()
    t_end, next_key, ki = w0 + args.seconds, w0 + args.gap, 0
    key_events, shot_at = [], None
    if args.shots:
        grab.save(args.out + ".start.png")
    while time.perf_counter() < t_end:
        if proc.poll() is not None:
            result["exited_early"] = {"code": proc.returncode, "after_key": ki}
            break
        if ki < len(keys) and time.perf_counter() >= next_key:
            if args.shots and shot_at:   # behind schedule: the last key's picture before the next key
                grab.save(args.out + f".k{ki}_{keys[ki - 1]}.png".replace(":", "_"))
                shot_at = None
            before = grab.small_picture()
            tk = post_key(hwnd, keys[ki])
            seen = None
            while qpc_ms() - tk < 2000.0:
                if grab.small_picture() != before:
                    seen = qpc_ms()
                    break
            key_events.append({"key": keys[ki], "t": tk, "seen": seen})
            ki += 1
            next_key += args.gap
            shot_at = time.perf_counter() + 2.0
        if args.shots and shot_at and time.perf_counter() >= shot_at:
            grab.save(args.out + f".k{ki}_{keys[ki - 1]}.png".replace(":", "_"))
            shot_at = None
        time.sleep(0.01)
    c1, w1 = cpu_seconds(h), time.perf_counter()
    result["cpu_pct_of_one_core"] = 100.0 * (c1 - c0) / (w1 - w0)
    result["wall_s"] = w1 - w0
    io1 = io_counters(h)
    result["memory_mb_end"] = memory_mb(h)
    result["disk_mb"] = {"read": (io1.r_bytes - io0.r_bytes) / 2**20, "written": (io1.w_bytes - io0.w_bytes) / 2**20,
                         "read_ops": io1.r_ops - io0.r_ops, "write_ops": io1.w_ops - io0.w_ops}
    result["vram_mb_end"] = vram_mb(pid)
    try:
        gout = gpu_proc.communicate(timeout=30)[0]
        gv = [float(v) for v in gout.split() if v.replace(".", "", 1).isdigit()]
        result["gpu3d_pct"] = {"mean": statistics.mean(gv) if gv else None, "max": max(gv) if gv else None,
                               "n": len(gv)}
    except Exception as exc:   # noqa: BLE001
        result["gpu3d_pct"] = str(exc)
    count = ctypes.c_long.from_address(base).value
    recs = []
    for i in range(min(count, 65536)):
        a = base + 16 + i * 56
        recs.append(list((ctypes.c_double * 4).from_address(a)) + list((ctypes.c_int * 5).from_address(a + 32)))
    recs = [r for r in recs if r[0] >= q0]   # the frames of the measured stretch
    result["client"] = [grab.size[0], grab.size[1]] if grab.size else None
    result["frames"] = len(recs)
    if recs:
        t = [r[0] for r in recs]
        result["interval_ms"] = stats([b - a for a, b in zip(t, t[1:])])
        result["present_ms"] = stats([r[3] for r in recs])
        result["update_ms"] = stats([r[1] for r in recs])
        result["identical_frames_pct"] = 100.0 * sum(r[4] for r in recs) / len(recs)
        result["sizes_seen"] = sorted({(r[7], r[8]) for r in recs})
    lat = []
    for e in key_events:
        first = next((r for r in recs if r[0] >= e["t"] and not r[4]), None)
        changed = None if first is None else first[0]
        lat.append({"key": e["key"],
                    "to_game_frame_ms": None if changed is None else changed - e["t"],
                    # the changed picture handed to the window: its present call returned
                    "to_presented_ms": None if first is None else first[2] + first[3] - e["t"],
                    "to_window_ms": None if e["seen"] is None else e["seen"] - e["t"],
                    "drawing_adds_ms": None if changed is None or e["seen"] is None else e["seen"] - changed,
                    "max_present_ms_next_2s": max((r[3] for r in recs if e["t"] <= r[2] <= e["t"] + 2000.0),
                                                  default=None)})
    result["keys"] = lat
finally:
    result["quit"] = close_cleanly(proc, hwnd)
with open(args.out, "w") as f:
    json.dump(result, f, indent=1)
print(json.dumps(result, indent=1))
