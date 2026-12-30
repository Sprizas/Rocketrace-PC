"""Public Win32 APIs only. All positions are physical client pixels."""

import ctypes as c
import os
from ctypes import wintypes as w
from dataclasses import dataclass
from pathlib import PureWindowsPath


@dataclass(frozen=True)
class Window:
    hwnd: int
    pid: int
    title: str


if os.name == "nt":
    u = c.WinDLL("user32", use_last_error=True)
    k = c.WinDLL("kernel32", use_last_error=True)
    CALLBACK = c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)

    def bind(lib, name, result, *args):
        f = getattr(lib, name)
        f.restype = result
        f.argtypes = args
        return f

    bind(u, "IsWindowVisible", w.BOOL, w.HWND)
    bind(u, "IsIconic", w.BOOL, w.HWND)
    bind(u, "EnumWindows", w.BOOL, CALLBACK, w.LPARAM)
    bind(u, "GetWindowTextW", c.c_int, w.HWND, w.LPWSTR, c.c_int)
    bind(u, "GetWindowThreadProcessId", w.DWORD, w.HWND, c.POINTER(w.DWORD))
    bind(u, "GetForegroundWindow", w.HWND)
    bind(u, "SetForegroundWindow", w.BOOL, w.HWND)
    bind(u, "GetClientRect", w.BOOL, w.HWND, c.POINTER(w.RECT))
    bind(u, "ClientToScreen", w.BOOL, w.HWND, c.POINTER(w.POINT))
    bind(u, "WindowFromPoint", w.HWND, w.POINT)
    bind(u, "GetAncestor", w.HWND, w.HWND, w.UINT)
    bind(u, "SetCursorPos", w.BOOL, c.c_int, c.c_int)
    bind(u, "SendInput", w.UINT, w.UINT, c.c_void_p, c.c_int)
    bind(u, "RegisterHotKey", w.BOOL, w.HWND, c.c_int, w.UINT, w.UINT)
    bind(u, "UnregisterHotKey", w.BOOL, w.HWND, c.c_int)
    bind(u, "PeekMessageW", w.BOOL, c.POINTER(w.MSG), w.HWND, w.UINT, w.UINT, w.UINT)
    bind(k, "OpenProcess", w.HANDLE, w.DWORD, w.BOOL, w.DWORD)
    bind(
        k,
        "QueryFullProcessImageNameW",
        w.BOOL,
        w.HANDLE,
        w.DWORD,
        w.LPWSTR,
        c.POINTER(w.DWORD),
    )
    bind(k, "CloseHandle", w.BOOL, w.HANDLE)


def dpi_aware():
    if os.name == "nt":
        try:
            u.SetProcessDpiAwarenessContext(c.c_void_p(-4))
        except AttributeError:
            u.SetProcessDPIAware()


def process(hwnd):
    pid = w.DWORD()
    u.GetWindowThreadProcessId(hwnd, c.byref(pid))
    return pid.value


def roblox(pid):
    h = k.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return False
    try:
        path = c.create_unicode_buffer(32768)
        size = w.DWORD(len(path))
        return bool(
            k.QueryFullProcessImageNameW(h, 0, path, c.byref(size))
        ) and PureWindowsPath(path.value).name.lower() in (
            "robloxplayerbeta.exe",
            "windows10universal.exe",
            "robloxplayer.exe",
        )
    finally:
        k.CloseHandle(h)


def windows():
    result = []
    if os.name != "nt":
        return result

    @CALLBACK
    def add(hwnd, _):
        if u.IsWindowVisible(hwnd):
            title = c.create_unicode_buffer(512)
            u.GetWindowTextW(hwnd, title, len(title))
            pid = process(hwnd)
            if "roblox" in title.value.lower() and roblox(pid):
                result.append(Window(hwnd, pid, title.value))
        return True

    u.EnumWindows(add, 0)
    return result


def activate(win):
    if process(win.hwnd) == win.pid and roblox(win.pid):
        u.SetForegroundWindow(win.hwnd)


def focused(win):
    return (
        u.GetForegroundWindow() == win.hwnd
        and not u.IsIconic(win.hwnd)
        and process(win.hwnd) == win.pid
    )


def bounds(win):
    rect = w.RECT()
    origin = w.POINT()
    if not u.GetClientRect(win.hwnd, c.byref(rect)) or not u.ClientToScreen(
        win.hwnd, c.byref(origin)
    ):
        raise OSError("Roblox window unavailable")
    if rect.bottom < 360 or rect.right < 640 or rect.right < rect.bottom * 1.25:
        raise ValueError("Use a landscape Roblox client of at least 640 × 360")
    return origin.x, origin.y, origin.x + rect.right, origin.y + rect.bottom


def primary():
    return u.GetSystemMetrics(0), u.GetSystemMetrics(1)


class Mouse(c.Structure):
    _fields_ = [
        ("dx", w.LONG),
        ("dy", w.LONG),
        ("data", w.DWORD),
        ("flags", w.DWORD),
        ("time", w.DWORD),
        ("extra", c.c_size_t),
    ]


class Keyboard(c.Structure):
    _fields_ = [
        ("vk", w.WORD),
        ("scan", w.WORD),
        ("flags", w.DWORD),
        ("time", w.DWORD),
        ("extra", c.c_size_t),
    ]


class Data(c.Union):
    _fields_ = [("mi", Mouse), ("ki", Keyboard)]


class Input(c.Structure):
    _fields_ = [("type", w.DWORD), ("data", Data)]


def send(*events):
    buf = (Input * len(events))(*events)
    if u.SendInput(len(events), buf, c.sizeof(Input)) != len(events):
        raise OSError(
            "Windows rejected input. Check foreground window and privilege level."
        )


class Native:
    def __init__(self, win):
        self.win = win

    def valid(self, rect):
        return focused(self.win) and bounds(self.win) == rect

    def key(self, name, down):
        arrows = {"LEFT": 37, "UP": 38, "RIGHT": 39, "DOWN": 40}
        vk = arrows[name] if name in arrows else ord(name)
        sc = u.MapVirtualKeyW(vk, 0)
        if not sc:
            raise OSError("Invalid key")
        flags = 8 | (1 if name in arrows else 0) | (0 if down else 2)
        send(Input(1, Data(ki=Keyboard(0, sc, flags, 0, 0))))

    def pointer(self, x, y, click, rect):
        def clear():
            return (
                self.valid(rect)
                and u.GetAncestor(u.WindowFromPoint(w.POINT(x, y)), 2) == self.win.hwnd
            )

        if not clear() or not u.SetCursorPos(x, y):
            raise OSError("Roblox is covered or unfocused")
        if click:
            if not clear():
                raise OSError("Target changed before click")
            release = Input(0, Data(mi=Mouse(0, 0, 0, 4, 0, 0)))
            try:
                send(Input(0, Data(mi=Mouse(0, 0, 0, 2, 0, 0))), release)
            except OSError:
                send(release)
                raise


def hotkeys(closed, start, stop, log):
    """Use a dedicated thread message queue, no hooks."""
    active = []
    try:
        for i, vk in ((1, 0x77), (2, 0x78)):
            if u.RegisterHotKey(None, i, 0x4000, vk):
                active.append(i)
            else:
                log(f"F{i + 7} already registered. Use the GUI button.")
        msg = w.MSG()
        while not closed.wait(0.012):
            while u.PeekMessageW(c.byref(msg), None, 0x312, 0x312, 1):
                if msg.wParam == 2:
                    stop()
                elif msg.wParam == 1:
                    start()
    finally:
        for i in active:
            u.UnregisterHotKey(None, i)
