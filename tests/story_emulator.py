"""A small x86 emulator for the Story / Cheat Upgrades tests.

Maps a rendered game executable and "VVFP Story Upgrades.test.dll" into one
unicorn address space, the way the game process holds them, and lets a test
call the DLL's exports and run the executable's own code.

* The DLL's imports are bound to stubs: the memory APIs its installer uses
  (VirtualQuery, VirtualProtect, FlushInstructionCache, GetCurrentProcess)
  answer from the emulated memory; GetTickCount and MessageBoxA are scripted;
  anything else stops the run with an error, so a test can never pass through
  an API it did not expect.
* Game routines a test does not want to run (the random generator, a clock)
  are replaced by Python stubs registered with `stub`.
"""
from __future__ import annotations

import struct
from pathlib import Path
from typing import Callable

import pefile
from unicorn import (
    UC_ARCH_X86,
    UC_HOOK_CODE,
    UC_MODE_32,
    UC_PROT_ALL,
    Uc,
)
from unicorn.x86_const import (
    UC_X86_REG_EAX,
    UC_X86_REG_EBP,
    UC_X86_REG_EBX,
    UC_X86_REG_ECX,
    UC_X86_REG_EDI,
    UC_X86_REG_EDX,
    UC_X86_REG_EFLAGS,
    UC_X86_REG_EIP,
    UC_X86_REG_ESI,
    UC_X86_REG_ESP,
)

STACK_TOP = 0x0FF00000
STACK_SIZE = 0x00100000
API_STUBS = 0x0E000000
HEAP = 0x20000000
HEAP_SIZE = 0x04000000
RETURN = 0x0D000000       # a `hlt`-free landing address the runs stop at

REGS = {
    "eax": UC_X86_REG_EAX, "ebx": UC_X86_REG_EBX, "ecx": UC_X86_REG_ECX,
    "edx": UC_X86_REG_EDX, "esi": UC_X86_REG_ESI, "edi": UC_X86_REG_EDI,
    "ebp": UC_X86_REG_EBP, "esp": UC_X86_REG_ESP, "eip": UC_X86_REG_EIP,
    "eflags": UC_X86_REG_EFLAGS,
}


class EmulationError(AssertionError):
    pass


def _page(n: int) -> int:
    return (n + 0xFFF) & ~0xFFF


class Process:
    def __init__(self, exe: bytes, dll: Path | None = None):
        self.mu = Uc(UC_ARCH_X86, UC_MODE_32)
        self.messages: list[str] = []
        self.message_answer = 1           # IDOK
        self.tick = 0
        self.stubs: dict[int, Callable[["Process"], tuple[int, int]]] = {}
        self.calls: list[tuple[int, list[int]]] = []
        # A test can answer an API itself: name -> fn(proc) -> (eax, popped).
        self.api_handlers: dict[str, Callable[["Process"], tuple[int, int]]] = {}
        self.api_calls: list[str] = []
        self.exe_path = b"C:\\Games\\Village\\Game.exe"
        self.loaded = []
        self._exe_pe = pefile.PE(data=exe)
        self._map_pe(self._exe_pe)
        self.mu.mem_map(STACK_TOP - STACK_SIZE, STACK_SIZE)
        self.mu.mem_map(HEAP, HEAP_SIZE)
        self.mu.mem_map(RETURN, 0x1000)
        self.mu.mem_write(RETURN, b"\xC3" * 0x10)
        # FS has base 0 here: the games' SEH prologues (`mov eax, fs:[0]`)
        # read and write page 0, which stands in for the thread's TIB.
        self.mu.mem_map(0, 0x1000)
        self._heap_next = HEAP
        self.exports: dict[str, int] = {}
        if dll is not None:
            self._load_dll(dll)
        # Kept so a caller that runs long game code can swap it for ranged hooks (tests/farmers_emulation_vv4.py,
        # tests/test_faith_loss_marks.py).
        self.code_hook = self.mu.hook_add(UC_HOOK_CODE, self._on_code)

    # ---- mapping -------------------------------------------------------
    def _map_pe(self, pe: pefile.PE) -> None:
        base = pe.OPTIONAL_HEADER.ImageBase
        size = _page(pe.OPTIONAL_HEADER.SizeOfImage)
        self.mu.mem_map(base, size, UC_PROT_ALL)
        self.mu.mem_write(base, pe.get_memory_mapped_image()[:size])
        self.image_base = base

    def _load_dll(self, path: Path) -> None:
        pe = pefile.PE(str(path))
        base = pe.OPTIONAL_HEADER.ImageBase
        size = _page(pe.OPTIONAL_HEADER.SizeOfImage)
        self.mu.mem_map(base, size, UC_PROT_ALL)
        self.mu.mem_write(base, pe.get_memory_mapped_image()[:size])
        self.dll_base = base
        self.dll_size = size
        self.mu.mem_map(API_STUBS, 0x10000)
        self.api_names: dict[int, str] = {}
        slot = 0
        for entry in pe.DIRECTORY_ENTRY_IMPORT:
            for imp in entry.imports:
                stub = API_STUBS + slot * 16
                slot += 1
                self.mu.mem_write(stub, b"\xC3")
                self.api_names[stub] = imp.name.decode()
                self.mu.mem_write(imp.address, struct.pack("<I", stub))
        # The game's own imports too, so game code a test runs that calls
        # one (a hook's GetModuleHandleA) reaches a stub, never garbage.
        for entry in getattr(self._exe_pe, "DIRECTORY_ENTRY_IMPORT", []):
            for imp in entry.imports:
                if not imp.name:
                    continue
                stub = API_STUBS + slot * 16
                slot += 1
                self.mu.mem_write(stub, b"\xC3")
                self.api_names[stub] = imp.name.decode()
                self.mu.mem_write(imp.address, struct.pack("<I", stub))
        for symbol in pe.DIRECTORY_ENTRY_EXPORT.symbols:
            if symbol.name:
                self.exports[symbol.name.decode()] = base + symbol.address

    # ---- memory helpers ------------------------------------------------
    def read(self, va: int, n: int) -> bytes:
        return bytes(self.mu.mem_read(va, n))

    def write(self, va: int, data: bytes) -> None:
        self.mu.mem_write(va, data)

    def u32(self, va: int) -> int:
        return struct.unpack("<I", self.read(va, 4))[0]

    def put32(self, va: int, value: int) -> None:
        self.write(va, struct.pack("<I", value & 0xFFFFFFFF))

    def alloc(self, n: int) -> int:
        at = self._heap_next
        self._heap_next = _page(at + n + 0x10)
        self.write(at, bytes(n))
        return at

    def reg(self, name: str) -> int:
        return self.mu.reg_read(REGS[name])

    def set_reg(self, name: str, value: int) -> None:
        self.mu.reg_write(REGS[name], value & 0xFFFFFFFF)

    def mapped(self, va: int, n: int) -> bool:
        for begin, end, _ in self.mu.mem_regions():
            if begin <= va and va + n - 1 <= end:
                return True
        return False

    # ---- stubs ---------------------------------------------------------
    def stub(self, va: int, fn: Callable[["Process"], tuple[int, int]]) -> None:
        """Replace the routine at `va`: fn returns (eax, bytes of arguments
        the callee pops -- 0 for cdecl)."""
        self.stubs[va] = fn

    def arg(self, i: int) -> int:
        """Argument i (0-based) of the routine just entered."""
        return self.u32(self.reg("esp") + 4 + 4 * i)

    def _return(self, value: int, pop: int) -> None:
        esp = self.reg("esp")
        ret = self.u32(esp)
        self.set_reg("eax", value)
        self.set_reg("esp", esp + 4 + pop)
        self.set_reg("eip", ret)

    def _on_code(self, mu, address, size, user_data):
        if address in self.stubs:
            value, pop = self.stubs[address](self)
            self._return(value, pop)
            return
        name = getattr(self, "api_names", {}).get(address)
        if name is None:
            return
        self.api_calls.append(name)
        if name in self.api_handlers:
            value, pop = self.api_handlers[name](self)
            self._return(value, pop)
            return
        handler = getattr(self, "_api_" + name, None)
        if handler is None:
            mu.emu_stop()
            raise EmulationError(f"unexpected API call: {name}")
        value, pop = handler()
        self._return(value, pop)

    # The APIs the installer and the probes reach.
    def _api_VirtualQuery(self):
        address, buffer, length = self.arg(0), self.arg(1), self.arg(2)
        region = None
        for begin, end, _ in self.mu.mem_regions():
            if begin <= address <= end:
                region = (begin, end)
        if region is None:
            return 0, 12
        info = struct.pack("<7I", address & ~0xFFF, region[0], 0x40,
                           region[1] + 1 - (address & ~0xFFF), 0x1000, 0x40, 0x1000000)
        self.write(buffer, info[:length])
        return min(length, 28), 12

    # The big tables grow on the process heap (vvfp_story_upgrades.c story_grow); the pieces file and a pack are
    # read into memory of their own (VirtualAlloc).  Each block is a fresh zeroed one from the emulated heap.
    def _api_GetProcessHeap(self):
        return 0x00100000, 0

    def _api_HeapAlloc(self):
        size = self.arg(2)
        at = self.alloc(size + 4)
        self.put32(at, size)
        return at + 4, 12

    def _api_HeapReAlloc(self):
        old, size = self.arg(2), self.arg(3)
        have = self.u32(old - 4) if old else 0
        at = self.alloc(size + 4)
        self.put32(at, size)
        if old:
            self.write(at + 4, self.read(old, min(have, size)))
        return at + 4, 16

    def _api_HeapFree(self):
        return 1, 12

    # The collection's split files and the procedural pieces are listed with FindFirstFileW: the emulated folder
    # holds none of them.
    def _api_FindFirstFileW(self):
        return 0xFFFFFFFF, 8

    def _api_FindNextFileW(self):
        return 0, 8

    def _api_FindClose(self):
        return 1, 4

    def _api_VirtualAlloc(self):
        return self.alloc(self.arg(1)), 16

    def _api_VirtualFree(self):
        return 1, 12

    def _api_VirtualProtect(self):
        self.put32(self.arg(3), 0x20)
        return 1, 16

    def _api_FlushInstructionCache(self):
        return 1, 12

    def _api_GetCurrentProcess(self):
        return 0xFFFFFFFF, 0

    def _api_GetTickCount(self):
        return self.tick, 0

    def _api_GetCurrentProcessId(self):
        # a fixed id: Heathen Aging seeds its own xorshift with it at start (Heathen Tribe Expansion's flag)
        return 0x1234, 0
    # A fixed clock (2022-06-20 UTC) for the Revive snapshots' departure and source times; local time is UTC.
    FILETIME_NOW = 133_000_000_000_000_000

    def _api_GetSystemTimeAsFileTime(self):
        self.write(self.arg(0), struct.pack("<Q", self.FILETIME_NOW))
        return 0, 4

    def _api_FileTimeToLocalFileTime(self):
        self.write(self.arg(1), self.read(self.arg(0), 8))
        return 1, 8

    def _api_LocalFileTimeToFileTime(self):
        # the Unaccounted Revive snapshot's time: the roster's local stamp as UTC (cod_revive.inc)
        self.write(self.arg(1), self.read(self.arg(0), 8))
        return 1, 8

    def _api_FileTimeToSystemTime(self):
        import datetime
        ticks = struct.unpack("<Q", self.read(self.arg(0), 8))[0]
        t = datetime.datetime(1601, 1, 1) + datetime.timedelta(microseconds=ticks // 10)
        self.write(self.arg(1), struct.pack("<8H", t.year, t.month, t.isoweekday() % 7, t.day, t.hour, t.minute,
                                            t.second, t.microsecond // 1000))
        return 1, 8

    def _api_MessageBoxA(self):
        self.messages.append(self.cstring(self.arg(1)))
        return self.message_answer, 16

    # A box whose text may hold a translation (native/shared/vvfp_translate.h vvfp_message_box).
    def _api_MessageBoxW(self):
        self.messages.append(self.wstring(self.arg(1)))
        return self.message_answer, 16

    # The companion resolves the game's own folder and the optional
    # companions beside it; by default nothing else is shipped.
    def _api_GetModuleFileNameA(self):
        buffer, size = self.arg(1), self.arg(2)
        path = self.exe_path[: size - 1]
        self.write(buffer, path + b"\0")
        return len(path), 12

    def _api_LoadLibraryA(self):
        self.loaded.append(self.cstring(self.arg(0)))
        return 0, 4

    # The title store (v1.35.73: a rebase loads the table first) asks for the Documents folder.  The
    # emulated machine has none, so the store keeps no file and nothing is read or written.
    def _api_SHGetSpecialFolderPathA(self):
        return 0, 16

    # The companions find the patcher's files with the wide API, by full path
    # in "Virtual Villagers Fun Patcher Files" beside the executable
    # (native/shared/patcher_files.h); by default nothing is shipped there.
    def _api_GetModuleFileNameW(self):
        buffer, size = self.arg(1), self.arg(2)
        path = self.exe_path.decode("latin-1")[: size - 1]
        self.write(buffer, path.encode("utf-16-le") + b"\0\0")
        return len(path), 12

    def _api_LoadLibraryExW(self):
        self.loaded.append(self.wstring(self.arg(0)))
        return 0, 12

    def _api_LoadLibraryW(self):
        self.loaded.append(self.wstring(self.arg(0)))
        return 0, 4

    def _api_GetFileAttributesW(self):
        return 0xFFFFFFFF, 4             # INVALID_FILE_ATTRIBUTES: not there

    # A file opened by its path (the Story companion's installed patches' list, story_graph.inc
    # cg_installed_load): by default not there.  A test that needs a file answers it itself.
    def _api_CreateFileW(self):
        return 0xFFFFFFFF, 28            # INVALID_HANDLE_VALUE

    # native/shared/save_layout.h asks which of a file's two names is there (and when each was
    # written); by default neither is.
    def _api_GetFileAttributesExW(self):
        return 0, 12                     # FALSE, and GetLastError says ERROR_FILE_NOT_FOUND

    def _api_GetLastError(self):
        return 2, 0                     # ERROR_FILE_NOT_FOUND

    # MultiByteToWideChar(code page, flags, source, source bytes, out, out chars):
    # the companions widen a narrow path or name.  CP_UTF8 (65001) decodes as
    # UTF-8, any other page (CP_ACP, a Western machine) as Windows-1252.  A
    # source length of -1 means NUL-terminated, the NUL counted; an out size of
    # 0 asks for the size; too small an out buffer fails (0), as Windows does.
    def _api_MultiByteToWideChar(self):
        page, source, count, out, room = self.arg(0), self.arg(2), self.arg(3), self.arg(4), self.arg(5)
        if count == 0xFFFFFFFF:
            raw = self.cstring(source).encode("latin-1") + b"\0"
        else:
            raw = self.read(source, count)
        text = raw.decode("utf-8" if page == 65001 else "cp1252", errors="replace")
        wide = text.encode("utf-16-le")
        chars = len(wide) // 2
        if room == 0:
            return chars, 24
        if chars > room:
            return 0, 24
        self.write(out, wide)
        return chars, 24

    # The user32/kernel32 string helpers the companion formats text with.
    def _api_wsprintfA(self):
        out, fmt = self.arg(0), self.cstring(self.arg(1))
        index = [2]

        def value():
            index[0] += 1
            return self.arg(index[0] - 1)

        return self._format_a(out, fmt, value), 0

    def _api_wvsprintfA(self):
        """wvsprintfA(out, fmt, va_list): the arguments read from the list (native/shared/save_data_path.h's
        measured path); stdcall, three arguments."""
        out, fmt, args = self.arg(0), self.cstring(self.arg(1)), self.arg(2)
        index = [0]

        def value():
            index[0] += 1
            return self.u32(args + 4 * (index[0] - 1))

        return self._format_a(out, fmt, value), 12

    def _api_wvsprintfW(self):
        """wvsprintfW(out, fmt, va_list): the wide twin (native/shared/save_data_path.h's vv_path_format_w);
        %s and %ls are wide strings, %hs a narrow one; stdcall, three arguments."""
        out, fmt, args = self.arg(0), self.wstring(self.arg(1)), self.arg(2)
        index = [0]

        def value():
            index[0] += 1
            return self.u32(args + 4 * (index[0] - 1))

        return self._format_a(out, fmt, value, wide=True), 12

    def _format_a(self, out: int, fmt: str, next_value: Callable[[], int], wide: bool = False) -> int:
        text = ""
        i = 0
        while i < len(fmt):
            c = fmt[i]
            if c != "%":
                text += c
                i += 1
                continue
            i += 1
            # A zero-padded width ("%04d") is the one flag the companions use.
            pad = ""
            while fmt[i] in "0123456789":
                pad += fmt[i]
                i += 1
            # wsprintf's size prefixes: "l" a wide string, "h" a narrow one, whichever the call's own width.
            size = ""
            if fmt[i] in "lh":
                size = fmt[i]
                i += 1
            spec = fmt[i]
            i += 1
            if spec == "%":
                text += "%"
                continue
            value = next_value()
            if spec in "di":
                number = str(value - (1 << 32) if value & 0x80000000 else value)
                text += number.rjust(int(pad), "0") if pad.startswith("0") else number.rjust(int(pad or 0))
            elif spec == "u":
                text += str(value).rjust(int(pad), "0") if pad.startswith("0") else str(value).rjust(int(pad or 0))
            elif spec == "s":
                text += self.wstring(value) if size == "l" or (wide and size != "h") else self.cstring(value)
            elif spec == "c":
                text += chr(value & 0xFFFF if wide else value & 0xFF)
            else:
                raise EmulationError(f"wsprintf{'W' if wide else 'A'}: unsupported %{spec}")
        if wide:
            self.write(out, text.encode("utf-16-le") + b"\0\0")
            return len(text)
        raw = text.encode("latin-1")
        self.write(out, raw + b"\0")
        return len(raw)

    def _api_lstrcpynA(self):
        out, source, size = self.arg(0), self.arg(1), self.arg(2)
        raw = self.cstring(source).encode("latin-1")[: max(size - 1, 0)]
        if size > 0:
            self.write(out, raw + b"\0")
        return out, 12

    def _api_lstrcpyA(self):
        self.write(self.arg(0), self.cstring(self.arg(1)).encode("latin-1") + b"\0")
        return self.arg(0), 8

    def _api_lstrcatA(self):
        joined = self.cstring(self.arg(0)) + self.cstring(self.arg(1))
        self.write(self.arg(0), joined.encode("latin-1") + b"\0")
        return self.arg(0), 8

    def _api_lstrlenA(self):
        return len(self.cstring(self.arg(0))), 4

    # The wide folder helpers (native/shared, e.g. the save-folder length checks) measure a path.
    def _api_lstrlenW(self):
        return (len(self.wstring(self.arg(0))) if self.arg(0) else 0), 4

    # The wide copies native/shared/per_save.h and per_save_data.h build paths with.
    def _api_lstrcpyW(self):
        self.write(self.arg(0), self.wstring(self.arg(1)).encode("utf-16-le") + b"\0\0")
        return self.arg(0), 8

    def _api_lstrcatW(self):
        joined = self.wstring(self.arg(0)) + self.wstring(self.arg(1))
        self.write(self.arg(0), joined.encode("utf-16-le") + b"\0\0")
        return self.arg(0), 8

    def _api_lstrcpynW(self):
        out, source, size = self.arg(0), self.arg(1), self.arg(2)
        if size > 0:
            text = self.wstring(source)[: size - 1]
            self.write(out, text.encode("utf-16-le") + b"\0\0")
        return out, 12

    # native/shared/per_save.h compares path prefixes: CompareStringW(locale, flags, s1, n1, s2, n2),
    # a count of -1 meaning up to the NUL; CSTR_LESS_THAN 1, CSTR_EQUAL 2, CSTR_GREATER_THAN 3.
    def _api_CompareStringW(self):
        flags = self.arg(1)

        def text(va, n):
            whole = self.wstring(va)
            return whole if n == 0xFFFFFFFF else whole[:n]

        a, b = text(self.arg(2), self.arg(3)), text(self.arg(4), self.arg(5))
        if flags & 1:                   # NORM_IGNORECASE
            a, b = a.lower(), b.lower()
        return (2 if a == b else (1 if a < b else 3)), 24

    # The wide Documents lookup (native/shared/save_folder.c): as with the ANSI one, the emulated
    # machine has no Documents folder, so nothing is read or written there.
    def _api_SHGetSpecialFolderPathW(self):
        return 0, 16

    def _api_lstrcmpiA(self):
        a, b = self.cstring(self.arg(0)).lower(), self.cstring(self.arg(1)).lower()
        return (0 if a == b else (1 if a > b else 0xFFFFFFFF)), 8

    def _api_lstrcmpA(self):
        a, b = self.cstring(self.arg(0)), self.cstring(self.arg(1))
        return (0 if a == b else (1 if a > b else 0xFFFFFFFF)), 8

    def _api_GetModuleHandleA(self):
        return 0, 4                     # no optional companion is loaded

    def _api_GetModuleHandleW(self):
        # The game itself for NULL; no optional companion (e.g. "VVFP Translations.dll", which
        # native/shared/vvfp_translate.h looks for: absent, every text stays English).
        return (0x400000 if self.arg(0) == 0 else 0), 4

    loaded: list = []

    def wstring(self, va: int, limit: int = 2048) -> str:
        out = bytearray()
        while len(out) < 2 * limit and self.mapped(va + len(out), 2):
            pair = self.read(va + len(out), 2)
            if pair == b"\0\0":
                break
            out += pair
        return out.decode("utf-16-le")

    def cstring(self, va: int, limit: int = 0x400000) -> str:
        """The NUL-ended string at `va` (as Windows' own string routines read it: no length cap of their own; the
        practically unlimited island-event texts are 100,000 bytes and more), read a page at a time."""
        out = bytearray()
        while len(out) < limit:
            at = va + len(out)
            if not self.mapped(at, 1):
                break
            chunk = min(0x1000 - (at & 0xFFF), limit - len(out))
            if not self.mapped(at, chunk):
                chunk = 1
            data = self.read(at, chunk)
            end = data.find(b"\0")
            if end >= 0:
                out += data[:end]
                break
            out += data
        return out.decode("latin-1")

    # ---- running -------------------------------------------------------
    # A runaway is stopped after `limit` instructions.  Unicorn counts them with a hook on every instruction, which
    # roughly halves its speed; a harness that runs the game's own long routines thousands of times (the Heathen
    # camp's walk picker, tests/test_vv5_heathen_life.py) sets this instead: a runaway is then stopped after this
    # many microseconds, and the stop is still an EmulationError (the run did not reach `until`).
    time_limit_us: int | None = None

    def _emulate(self, start: int, until: int, limit: int) -> None:
        if self.time_limit_us:
            self.mu.emu_start(start, until, timeout=self.time_limit_us)
        else:
            self.mu.emu_start(start, until, count=limit)

    def call(self, address: int, args: list[int] = (), *, ecx: int | None = None,
             regs: dict[str, int] | None = None, until: int = RETURN,
             limit: int = 40_000_000) -> int:
        """Call `address` with stdcall/cdecl stack `args` (and ECX for
        thiscall); run until it returns to RETURN (or reaches `until`).  The default step limit has room for
        copying the Story companion's records whole (a question is ~1.9 MB since the simple editor's text grew,
        2026-11-17)."""
        esp = STACK_TOP - 0x1000
        for value in reversed(list(args)):
            esp -= 4
            self.put32(esp, value)
        esp -= 4
        self.put32(esp, RETURN)
        self.set_reg("esp", esp)
        if ecx is not None:
            self.set_reg("ecx", ecx)
        for name, value in (regs or {}).items():
            self.set_reg(name, value)
        self._emulate(address, until, limit)
        if self.reg("eip") != until:
            raise EmulationError(f"stopped at 0x{self.reg('eip'):X}, not 0x{until:X}")
        return self.reg("eax")

    def run(self, start: int, until: int, *, limit: int = 40_000_000) -> None:
        """Run from `start` (registers and stack as the test left them)."""
        self._emulate(start, until, limit)
        if self.reg("eip") != until:
            raise EmulationError(f"stopped at 0x{self.reg('eip'):X}, not 0x{until:X}")

    def export(self, name: str, *args: int) -> int:
        return self.call(self.exports[name], list(args))
