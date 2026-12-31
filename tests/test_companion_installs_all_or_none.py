"""Every companion installs ALL of its sites, or NONE of them.

The owner (2026-10-24), after a review found a partial-install bug: "I do not
want any half-assed patches.  Fix them please!!!"  Every companion DLL that
writes into the game's code at run time now goes through one writer,
native/shared/install_sites.h: every site checked, every site made writable,
then every site written, every protection restored and the instruction cache
flushed -- and if any VirtualProtect fails, nothing has been written.

This runs each SHIPPED companion (or, for a shared header with no companion
of its own, its test build) in an emulator beside the executable the patcher
renders for its row, and:

* lets the install succeed once, to count its VirtualProtect calls and learn
  the fully installed image;
* then, for EVERY one of those calls in turn, makes that one call fail and
  installs again on a fresh process: no byte of the game's image may be
  written at all (a write that is "put back" afterwards counts -- the memory
  hook sees it), the export reports "not installed", every page's protection
  is what it was, and no page is ever left writable and executable;
* calls the install once more after the failure: the image is then either
  untouched or exactly the fully installed one -- never part of it;
* renders the game's whole public catalog and checks the install still goes
  in, so "all or none" never turns a feature off beside the other rows.

A mutation run against the companions as they were before (their per-site
writes) fails here: tests/test_companion_installs_all_or_none.py with
VVFP_ALL_OR_NONE_DLL_DIR pointing at the old DLLs (see the PR).
"""
from __future__ import annotations

import functools
import os
import struct
import sys
import unittest
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import vv_fun_patcher as patcher  # noqa: E402

try:
    import pefile  # noqa: F401
    from unicorn import UC_HOOK_MEM_WRITE

    from story_emulator import HEAP, RETURN, Process

    HAVE_EMULATOR = True
except ImportError:  # pragma: no cover - environment dependent
    HAVE_EMULATOR = False
    # Stand-ins so the module still defines Machine and the emulator cases
    # skip (_skip_reason) while OneWriterTests run without pefile/unicorn.
    Process = object
    HEAP = RETURN = 0
    UC_HOOK_MEM_WRITE = None

TEST_BUILD_ABSENT = "test builds are not in the release source archive (tests/test_dlls)"
# A mutation run points this at a folder holding older builds of the DLLs.
DLL_DIR = os.environ.get("VVFP_ALL_OR_NONE_DLL_DIR")

PAGE_EXECUTE_READ = 0x20
PAGE_EXECUTE_READWRITE = 0x40
PAGE_READWRITE = 0x04
PAGE = 0x1000
FAKE_MODULE = 0x0C000000


@functools.lru_cache(maxsize=None)
def _builds():
    return {build.id: build for build in patcher.load_builds()}


def stock_path(game: int) -> Path:
    return ROOT / "inputs" / f"vv{game}-stock-copy" / _builds()[f"vv{game}"].input_name


@functools.lru_cache(maxsize=None)
def render(game: int, ids: tuple[str, ...], mode: str) -> bytes:
    data, _ = patcher.render_patched_bytes(stock_path(game), _builds()[f"vv{game}"], mode,
                                           list(ids))
    return bytes(data)


def with_requirements(game: int, rows: list[str]) -> tuple[str, ...]:
    """The rows and everything they require, dependency first."""
    by_id = {p.id: p for p in patcher.load_fun_patches()}
    chosen: list[str] = []

    def add(row: str) -> None:
        if row in chosen:
            return
        for dependency in patcher._dependency_ids(by_id[row]):
            if dependency in by_id:
                add(dependency)
        chosen.append(row)

    for row in rows:
        add(row)
    return tuple(patcher.resolve_fun_patch_ids(chosen, game_id=f"vv{game}"))


@functools.lru_cache(maxsize=None)
def whole_catalog(game: int) -> tuple[str, ...]:
    """Every public row of the game, an alternative row left out (it is never
    built with the row it replaces)."""
    prefix = f"vv{game}_"
    rows = [p for p in patcher.load_public_fun_patches() if p.id.startswith(prefix)]
    chosen = [p.id for p in rows if p.id not in patcher.ALTERNATIVE_FUN_PATCH_IDS]
    return tuple(patcher.resolve_fun_patch_ids(chosen, game_id=f"vv{game}"))


class Machine(Process):
    """The story emulator with what the installers need: tracked page
    protections (VirtualQuery answers from them), one VirtualProtect that can
    be made to fail, VirtualAlloc/VirtualFree, and a hook on every write into
    the game's image."""

    def __init__(self, exe: bytes, dll: Path, *, present: tuple[str, ...] = ()):
        self.fail_protect: int | None = None
        self.protect_calls = 0
        self.protect_log: list[tuple[int, int, int, int, int]] = []   # (index, address, new, writes before, old)
        self.prot: dict[int, int] = {}
        self.image_writes: list[tuple[int, int]] = []
        self.flushed: list[tuple[int, int]] = []
        self.present = present            # patcher DLL names that "exist"
        super().__init__(exe, dll)
        pe = self._exe_pe
        self.exe_base = pe.OPTIONAL_HEADER.ImageBase
        self.exe_size = (pe.OPTIONAL_HEADER.SizeOfImage + PAGE - 1) & ~(PAGE - 1)
        for page in range(self.exe_base, self.exe_base + self.exe_size, PAGE):
            self.prot[page] = PAGE_EXECUTE_READ
        self.mu.hook_add(UC_HOOK_MEM_WRITE, self._on_write, begin=self.exe_base,
                         end=self.exe_base + self.exe_size - 1)

    # ---- memory ---------------------------------------------------------
    def _on_write(self, mu, access, address, size, value, user):
        self.image_writes.append((address, size))

    def image(self) -> bytes:
        return self.read(self.exe_base, self.exe_size)

    def protection(self, address: int) -> int:
        page = address & ~(PAGE - 1)
        if page in self.prot:
            return self.prot[page]
        return PAGE_READWRITE

    def _api_VirtualQuery(self):
        address, buffer, length = self.arg(0), self.arg(1), self.arg(2)
        region = None
        for begin, end, _ in self.mu.mem_regions():
            if begin <= address <= end:
                region = (begin, end)
        if region is None:
            return 0, 12
        page = address & ~(PAGE - 1)
        prot = self.protection(address)
        # The run of pages from here with the same protection, as Windows does.
        end = page
        while end <= region[1] and self.protection(end) == prot:
            end += PAGE
        info = struct.pack("<7I", page, region[0], prot, end - page, 0x1000, prot, 0x1000000)
        self.write(buffer, info[:length])
        return min(length, 28), 12

    def _api_VirtualProtect(self):
        address, size, new, old_out = self.arg(0), self.arg(1), self.arg(2), self.arg(3)
        index = self.protect_calls
        self.protect_calls += 1
        self.protect_log.append((index, address, new, len(self.image_writes), self.protection(address)))
        if index == self.fail_protect:
            return 0, 16
        first = address & ~(PAGE - 1)
        self.put32(old_out, self.protection(address))
        for page in range(first, address + max(size, 1), PAGE):
            self.prot[page] = new
        return 1, 16

    def _api_VirtualAlloc(self):
        size, protect = self.arg(1), self.arg(3)
        at = self.alloc(size)
        for page in range(at, at + size, PAGE):
            self.prot[page] = protect
        return at, 16

    def _api_VirtualFree(self):
        address = self.arg(0)
        for page in [p for p in self.prot if address <= p < address + 0x100000 and p >= HEAP]:
            del self.prot[page]
        return 1, 12

    def _api_FlushInstructionCache(self):
        self.flushed.append((self.arg(1), self.arg(2)))
        return 1, 12

    # A companion another companion needs (Island Events' Parentage Export)
    # "exists" only when the case names it.
    def _api_GetFileAttributesW(self):
        name = self.wstring(self.arg(0))
        return (0x20 if any(name.endswith(p) for p in self.present) else 0xFFFFFFFF), 4

    def _api_LoadLibraryExW(self):
        name = self.wstring(self.arg(0))
        self.loaded.append(name)
        return (FAKE_MODULE if any(name.endswith(p) for p in self.present) else 0), 12

    def _api_LoadLibraryW(self):
        name = self.wstring(self.arg(0))
        self.loaded.append(name)
        return (FAKE_MODULE if any(name.endswith(p) for p in self.present) else 0), 4

    def _api_GetProcAddress(self):
        return (RETURN if self.arg(0) == FAKE_MODULE else 0), 8

    def _api_GetModuleHandleW(self):
        return 0, 4

    def _api_InitializeCriticalSection(self):
        return 0, 4

    def _api_EnterCriticalSection(self):
        return 0, 4

    def _api_LeaveCriticalSection(self):
        return 0, 4

    def _api_CreateFileW(self):
        return 0xFFFFFFFF, 28                    # INVALID_HANDLE_VALUE: nothing on disk

    def _api_CreateFileA(self):
        return 0xFFFFFFFF, 28

    def _api_CreateDirectoryW(self):
        return 0, 8

    def _api_CreateDirectoryA(self):
        return 0, 8

    def _api_GetLocalTime(self):
        self.write(self.arg(0), bytes(16))
        return 0, 4

    def _api_GetTickCount(self):
        return 1000, 0

    # The original looks companion's look between frames (native/vvfp_original_look): a message hook on the
    # game's own thread and a thread timer, set after its splices.
    def _api_GetCurrentThreadId(self):
        return 0x1234, 0

    def _api_SetWindowsHookExA(self):
        return 0x77, 16

    def _api_SetTimer(self):
        return 1, 16

    def _api_QueryPerformanceFrequency(self):
        self.write(self.arg(0), struct.pack("<Q", 1000000))
        return 1, 4

    def _api_QueryPerformanceCounter(self):
        self.write(self.arg(0), struct.pack("<Q", 1))
        return 1, 4

    # ---- checks ---------------------------------------------------------
    def wx_pages(self) -> list[int]:
        return sorted(p for p, prot in self.prot.items() if prot == PAGE_EXECUTE_READWRITE)

    def changed_protections(self) -> list[int]:
        return sorted(p for p in range(self.exe_base, self.exe_base + self.exe_size, PAGE)
                      if self.prot.get(p) != PAGE_EXECUTE_READ)


@dataclass
class Case:
    name: str
    dll: str                                   # relative to ROOT
    games: tuple[int, ...]
    rows: Callable[[int], list[str]]
    call: Callable[[Machine, int], int]
    reports: bool = True                       # the export returns whether it is installed
    mode: str = "collection_progression"
    present: tuple[str, ...] = ()
    test_build: bool = False
    # Sites the companion installs as a group of their own, after the others ((va, length) per game): all of that
    # group or none of it, never stopping the rest (the Golden Mushroom's finds record; its own tests cover it).
    own_group: Callable[[int], list[tuple[int, int]]] = lambda g: []

    def dll_path(self) -> Path:
        if DLL_DIR:
            return Path(DLL_DIR) / Path(self.dll).name
        return ROOT / self.dll


def _startup(m: Machine, game: int) -> int:
    return m.export("VvfpStartup", game, 0)


def _golden_record_site(game: int) -> list[tuple[int, int]]:
    """The Golden Mushroom's finds record site: the row's last runtime detour (tests/test_golden_mushroom_art.py)."""
    row = next(p for p in patcher.load_fun_patches() if p.id == f"vv{game}_super_secret_golden_mushroom")
    last = row.raw["runtime_detours"][-1]
    return [(int(last["va"], 16), len(last["stock_bytes"]) // 2)]


def _founders_names_site(game: int) -> list[tuple[int, int]]:
    """Last Names' choose-your-founders name call and the Mausoleum's three grave-name calls (The Tree of Life, New
    Believers), each group written on its own after the naming detour: the row's founders and Mausoleum runtime
    detours (scripts/build_last_names_features.py)."""
    row = next(p for p in patcher.load_fun_patches() if p.id == f"vv{game}_last_names")
    return [(int(d["va"], 16), len(d["stock_bytes"]) // 2) for d in row.raw["runtime_detours"]
            if "founders" in d["routine"] or "Mausoleum" in d["routine"]]


def _quake_site(game: int) -> list[tuple[int, int]]:
    """The Earthquake's role read (New Believers, native/shared/later_heathens_quake.h): one site, written on its own
    after Heathen Aging's and Heathens Keep Masks' own groups (tests/test_later_heathens_quake.py)."""
    row = next(p for p in patcher.load_fun_patches() if p.id == "vv5_heathens_keep_masks_when_converted")
    site, = [d for d in row.raw["runtime_detours"] if int(d["va"], 16) == 0x41F76B]
    return [(0x41F76B, len(site["stock_bytes"]) // 2)]


def _serve_pier_holes(m: Machine) -> None:
    """The pier holes companion's PNG header reads, answered from assets/vv4_pier_holes (Images\\vvfp_*.png)."""
    folder = ROOT / "assets" / "vv4_pier_holes"
    handles: dict[int, list] = {}

    def create(p):
        name = p.wstring(p.arg(0)).rpartition("\\")[2]
        path = folder / name
        if not name.startswith("vvfp_") or not path.is_file():
            return 0xFFFFFFFF, 28
        handle = 0x200 + 4 * len(handles)
        handles[handle] = [path.read_bytes(), 0]
        return handle, 28

    def read(p):
        data, at = handles[p.arg(0)]
        piece = data[at:at + p.arg(2)]
        p.write(p.arg(1), piece)
        handles[p.arg(0)][1] = at + len(piece)
        p.put32(p.arg(3), len(piece))
        return 1, 20

    m.api_handlers["CreateFileW"] = create
    m.api_handlers["ReadFile"] = read
    m.api_handlers["CloseHandle"] = lambda p: (1, 4)


def _with_origins(*rows: str):
    return lambda g: [f"vv{g}_origins_village_wide_upgrades"] + [r.format(g=g) for r in rows]


CASES = [
    Case("VV1 Easier Healing", "assets/easier_healing/VVFP VV1 Easier Healing.dll", (1,),
         lambda g: ["vv1_easier_healing_mastery"], _startup, reports=False),
    Case("VV1 Research At Max", "assets/research_at_max/VVFP VV1 Research At Max.dll", (1,),
         lambda g: ["vv1_continue_research_at_max_technologies"], _startup, reports=False),
    Case("VV1 Watering Builds", "assets/watering/VVFP VV1 Watering Builds.dll", (1,),
         lambda g: ["vv1_watering_trains_building"],
         lambda m, g: m.export("VvfpVv1WateringBuildsInstall")),
    Case("Cause of Death", "assets/cause_of_death/VVFP Cause of Death.dll", (1, 2, 3, 4, 5),
         lambda g: [f"vv{g}_cause_of_death"], lambda m, g: m.export("VvfpCauseInstall", g, 0)),
    Case("VV3 Chief Hospital", "assets/chief_hospital/VVFP VV3 Chief Hospital.dll", (3,),
         lambda g: ["vv3_chief_hospital_supervision"], _startup, reports=False),
    Case("Fix Huts", "assets/fix_huts/VVFP Fix Huts.dll", (1, 2, 4, 5),
         lambda g: [f"vv{g}_builders_fix_huts"], lambda m, g: m.export("VvfpFixHutsInstall", g)),
    Case("Game Log", "assets/game_log/VVFP Game Log.dll", (1, 2, 3, 4, 5),
         lambda g: [f"vv{g}_game_log"], _startup, reports=False),
    Case("Golden Mushroom", "assets/golden_mushroom/VVFP Golden Mushroom.dll", (1, 3, 4, 5),
         lambda g: [f"vv{g}_super_secret_golden_mushroom"],
         lambda m, g: m.export(f"VvfpGoldenMushroomVv{g}"), own_group=lambda g: _golden_record_site(g)),
    Case("Healers Study", "assets/healers_study/VVFP Healers Study.dll", (1, 2),
         lambda g: [f"vv{g}_healers_study_regardless_of_food"],
         lambda m, g: m.export("VvfpHealersStudyInstall", g)),
    Case("Island Events", "assets/island_events/VVFP Island Events.dll", (1, 2, 3, 4, 5),
         lambda g: [f"vv{g}_island_events"], _startup, reports=False,
         present=("VVFP Parentage Export.dll",)),
    Case("Last Names", "assets/last_names/VVFP Last Names.dll", (1, 2, 3, 4, 5),
         lambda g: [f"vv{g}_last_names"], _startup, reports=False, own_group=lambda g: _founders_names_site(g)),
    # Custom Stuff: the names' own detour (without Last Names, whose wrapper asks it otherwise) and the likes' sites.
    Case("Custom Names", "assets/custom_names/VVFP Custom Names.dll", (1, 2, 3, 4, 5),
         lambda g: [f"vv{g}_custom_stuff"], _startup, reports=False),
    Case("Custom Likes", "assets/custom_likes/VVFP Custom Likes.dll", (1, 2, 3, 4, 5),
         lambda g: [f"vv{g}_custom_stuff"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpCustomLikesInstalled"))[1]),
    Case("Lesson Cap", "assets/lesson_cap/VVFP Lesson Cap.dll", (1, 2),
         lambda g: ["vv1_school_lessons_cap_50" if g == 1 else "vv2_teaching_children_cap_50"],
         lambda m, g: m.export("VvfpLessonCapInstall", g)),
    Case("Improved Pathfinding", "assets/pathfinding/VVFP Improved Pathfinding.dll", (1, 2),
         lambda g: [f"vv{g}_improved_pathfinding"], lambda m, g: m.export("VvfpPathfindingInstall", g)),
    Case("Story Upgrades", "assets/story_upgrades/VVFP Story Upgrades.dll", (1, 2, 3, 4, 5),
         _with_origins("vv{g}_story_cheat_upgrades"), lambda m, g: m.export("VvfpStoryArm", g)),
    Case("Storytelling", "assets/storytelling/VVFP Storytelling.dll", (1, 2),
         lambda g: [f"vv{g}_storytelling"], _startup, reports=False),
    Case("VV2 Totems", "assets/vv2_totems/VVFP VV2 Totems.dll", (2,),
         lambda g: ["vv2_totems_out_of_entries"], _startup, reports=False),
    Case("VV3 Both Factions", "assets/both_factions/VVFP VV3 Both Factions.dll", (3,),
         lambda g: ["vv3_both_factions"], _startup, reports=False),
    Case("VV3 Trees Refill Together", "assets/fruit_trees/VVFP VV3 Trees Refill Together.dll", (3,),
         lambda g: ["vv3_fruit_trees_refill_together"], _startup, reports=False),
    Case("VV3 Trees Take Turns", "assets/fruit_trees/VVFP VV3 Trees Take Turns.dll", (3,),
         lambda g: ["vv3_fruit_trees_take_turns"], _startup, reports=False),
    Case("Speed Change Timers", "assets/speed_timers/VVFP Speed Change Timers.dll", (3, 4),
         lambda g: [f"vv{g}_fix_vanilla_bugs"], _startup, reports=False),
    # A New Home's Fix Vanilla Bugs: the Golden Child and island events (started by the Speed
    # Change Timers companion the row ships with it).
    Case("VV1 Golden Child Safe", "assets/golden_child_safe/VVFP VV1 Golden Child Safe.dll", (1,),
         lambda g: ["vv1_fix_vanilla_bugs"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpGoldenChildSafeInstalled"))[1]),
    # Fix Vanilla Bugs (The Lost Children, The Tree of Life, New Believers): the last head and body rows.
    Case("Appearance Rolls", "assets/appearance_rolls/VVFP Appearance Rolls.dll", (2, 4, 5),
         lambda g: [f"vv{g}_fix_vanilla_bugs"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpAppearanceRollsInstalled"))[1]),
    # Fix Vanilla Bugs (The Lost Children): the shoreline band handler's entry.
    Case("Stuck Walks", "assets/stuck_walks/VVFP Stuck Walks.dll", (2,),
         lambda g: [f"vv{g}_fix_vanilla_bugs"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpStuckWalksInstalled"))[1]),
    # Fix Vanilla Bugs (A New Home: the three calls of the walk give-up clear; The Secret City, The Tree of Life,
    # New Believers: the walk step's call of the route finder).
    Case("Keep Carried", "assets/keep_carried/VVFP Keep Carried.dll", (1, 3, 4, 5),
         lambda g: [f"vv{g}_fix_vanilla_bugs"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpKeepCarriedInstalled"))[1]),
    # Push Clouds Away on the Overview Map (The Secret City): three overview vtable slots and the cloud draw call.
    Case("Push Clouds", "assets/push_clouds/VVFP Push Clouds.dll", (3,),
         lambda g: [f"vv{g}_push_overview_clouds"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpPushCloudsInstalled"))[1]),
    # Louder Wind Flutes (The Tree of Life): the sound loader's call of FSOUND_Sample_Load (fmod.dll stood in for:
    # its functions answer from the fake module, as GetProcAddress does here).
    Case("Louder Wind Flutes", "assets/vv4_louder_flutes/VVFP VV4 Louder Flutes.dll", (4,),
         lambda g: [f"vv{g}_louder_wind_flutes"],
         lambda m, g: (m.api_handlers.__setitem__(
             "GetModuleHandleA",
             lambda p: ((FAKE_MODULE if p.cstring(p.arg(0)).lower() == "fmod.dll" else 0), 4)),
             m.export("VvfpStartup", g, 0), m.export("VvfpLouderFlutesInstalled"))[2]),
    # Island Events Scale With Population (A New Home, The Tree of Life, New Believers): every amount site's call.
    Case("Island Events Scale", "assets/island_events_scale/VVFP Island Events Scale.dll", (1, 4, 5),
         lambda g: [f"vv{g}_island_events_scale_with_population"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpIslandEventsScaleInstalled"))[1]),
    # Empty the Stew Pot from the Science Hut Door (The Lost Children): the drop's expecting test and the completion
    # dispatcher's first bytes.
    Case("VV2 Empty Stew", "assets/vv2_empty_stew/VVFP VV2 Empty Stew.dll", (2,),
         lambda g: ["vv2_empty_stew_pot"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpVv2EmptyStewInstalled"))[1]),
    # Picked Up Collectibles Stay Collected When Dropped (A New Home, The Lost Children): the pick's epilogue and the
    # end-of-trip award call (VV1), the two jobs' award-step calls (VV2).
    Case("Collectibles Stay Collected", "assets/collectibles_stay_collected/VVFP Collectibles Stay Collected.dll",
         (1, 2), lambda g: [f"vv{g}_collectibles_stay_collected"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpCollectiblesStayCollectedInstalled"))[1]),
    # Adults Dropped on Mushrooms or Collectibles Are Confused (all five games): the drop's adult area call (VV1), the
    # adult dispatcher's Confused call (VV2), the drop's mushroom / collectible do-action calls (VV3-VV5).
    Case("Adult Confused", "assets/adult_confused/VVFP Adult Confused.dll", (1, 2, 3, 4, 5),
         lambda g: [f"vv{g}_adult_confused"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpAdultConfusedInstalled"))[1]),
    # Scrolling Popups (all five games): the mouse dispatcher's call, the popups' size calls, their text calls.
    Case("Scrolling Popups", "assets/scrolling_popups/VVFP Scrolling Popups.dll", (1, 2, 3, 4, 5),
         lambda g: [f"vv{g}_scrolling_popups"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpScrollingPopupsInstalled"))[1]),
    # Fix Vanilla Bugs (The Lost Children .. New Believers): the justified paragraph's and the line fit's long-word steps.
    # Fix Vanilla Bugs (The Secret City .. New Believers): the string table loader's epilogue / cookie-check call.
    # (A New Home, The Lost Children write table pointers only, all or none through the same writer.)
    Case("Text Fixes", "assets/text_fixes/VVFP Text Fixes.dll", (3, 4, 5),
         lambda g: [f"vv{g}_fix_vanilla_bugs"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpTextFixesInstalled"))[1]),
    Case("Long Words", "assets/long_words/VVFP Long Words.dll", (2, 3, 4, 5),
         lambda g: [f"vv{g}_fix_vanilla_bugs"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpLongWordsInstalled"))[1]),
    # Fix Vanilla Bugs (The Tree of Life): the frog block's jump to the companion's leaps on the river's water.
    Case("VV4 Frogs", "assets/vv4_frogs/VVFP VV4 Frogs.dll", (4,),
         lambda g: [f"vv{g}_fix_vanilla_bugs"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpVv4FrogsInstalled"))[1]),
    # Fix Vanilla Bugs (A New Home, The Lost Children): the four herb cases of the completion routine (A New Home),
    # the study continuation's plant pick (The Lost Children).
    Case("Herb Study", "assets/herb_study/VVFP Herb Study.dll", (1, 2),
         lambda g: [f"vv{g}_fix_vanilla_bugs"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpHerbStudyInstalled"))[1]),
    # More Children Behaviors (all five games): every call of the child pastime pick (three in The
    # Secret City).
    Case("Children Play", "assets/children_play/VVFP Children Play.dll", (1, 2, 3, 4, 5),
         lambda g: [f"vv{g}_children_play"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpChildrenPlayInstalled"))[1]),
    # All Children Collect a Dropped-On Item (all five games): the drop's item job calls (A New Home, The Lost
    # Children) or the item dispatcher call and the collectible manager's three vtable entries (the later games).
    Case("All Children Collect", "assets/all_children_collect/VVFP All Children Collect.dll", (1, 2, 3, 4, 5),
         lambda g: [f"vv{g}_all_children_collect"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpAllChildrenCollectInstalled"))[1]),
    # Change Sex and Gender Presentation (all five games): every read of the sex field in the villager draw routines.
    Case("Gender Presentation", "assets/gender_presentation/VVFP Gender Presentation.dll", (1, 2, 3, 4, 5),
         lambda g: [f"vv{g}_gender_presentation"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpGenderPresentationInstalled", g))[1]),
    # Practicing Devotion Builds Faith and Divine Energy (New Believers): the skill check's entry.
    Case("Devotion Faith", "assets/devotion_faith/VVFP Devotion Faith.dll", (5,),
         lambda g: [f"vv{g}_devotion_builds_faith"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpDevotionFaithInstalled"))[1]),
    # Villagers Dropped on an Unfinished Statue May Honor (New Believers): the statue handler's Confused dispatch.
    Case("Statue Honoring", "assets/statue_honoring/VVFP Statue Honoring.dll", (5,),
         lambda g: [f"vv{g}_unfinished_statue_drops_honor"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpStatueHonoringInstalled"))[1]),
    # No Racing or Jumping Contest (The Tree of Life, New Believers): the child-on-child drop's contest block.
    Case("No Racing", "assets/no_racing/VVFP No Racing.dll", (4, 5),
         lambda g: [f"vv{g}_no_racing_or_jumping_contest"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpNoRacingInstalled"))[1]),
    # Time Controls: the clock's epoch read and load write, the Options screen's Done attach and two vtable slots.
    Case("Time Controls", "assets/time_controls/VVFP Time Controls.dll", (1, 2, 3, 4, 5),
         lambda g: [f"vv{g}_time_controls"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpTimeControlsInstalled"))[1]),
    # Fraternal Twins and Triplets: the one spot of the twin copy routine.
    Case("Fraternal Twins", "assets/fraternal_twins/VVFP Fraternal Twins.dll", (1, 2, 3, 4, 5),
         lambda g: [f"vv{g}_fraternal_twins"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpFraternalTwinsInstalled"))[1]),
    # Recharge God Powers (New Believers): the Tech screen's Back button allocation and its click handler's id test.
    Case("Recharge God Powers", "assets/recharge_god_powers/VVFP Recharge God Powers.dll", (5,),
         lambda g: [f"vv{g}_recharge_god_powers"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpRechargeGodPowersInstalled"))[1]),
    # Polish the Tribute Statue (New Believers): the Building case's pick and its option test.
    Case("Statue Polishing", "assets/statue_polishing/VVFP Statue Polishing.dll", (5,),
         lambda g: [f"vv{g}_polish_finished_statue"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpStatuePolishingInstalled"))[1]),
    # X Buttons to Remove Chosen Founders (The Tree of Life, New Believers): the candidate generator's entry and the
    # "Select 5 villagers" screen's command handler and draw slots.
    Case("Founder X Buttons", "assets/founder_x_buttons/VVFP Founder X Buttons.dll", (4, 5),
         lambda g: [f"vv{g}_founder_x_buttons"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpFounderXInstalled"))[1]),
    # Max Divine Energy Continues to Increase (New Believers): the cap routine's clamp and +0x17E11 store, the bar's call.
    Case("Divine Energy Cap", "assets/divine_energy_cap/VVFP Divine Energy Cap.dll", (5,),
         lambda g: [f"vv{g}_max_divine_energy_increases"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpDivineEnergyCapInstalled"))[1]),
    # Esteemed Elders in Every Game (A New Home, The Lost Children, The Tree of Life, New Believers): the panel's title,
    # the burial's epitaph.
    Case("Esteemed Elders", "assets/esteemed_elders/VVFP Esteemed Elders.dll", (1, 2, 4, 5),
         lambda g: [f"vv{g}_esteemed_elders"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpEsteemedEldersInstalled"))[1]),
    # The four Heathen aging rows (New Believers): the age credit's and the life tick's Heathen tests, to-a-Heathen
    # and The Spa's and The Cracked Mask's faction calls (the tribe row's flag file present).
    Case("Heathen Aging", "assets/heathen_aging/VVFP Heathen Aging.dll", (5,),
         lambda g: [f"vv{g}_heathen_tribe_evolution"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpHeathenAgingInstalled"))[1],
         present=("VVFP Heathen Tribe Evolution.txt",), own_group=lambda g: _quake_site(g)),
    # The Heathens' graves at the mud hut (New Believers): the burial's roster write, the carry walk, the Heathen
    # AI's entry, the believers' body finder, the screen's four roster reads, its opener, the two lcmap loads, the
    # save's roster copy, the new village's clear and the load's roster read (the Former Villagers skeleton row's
    # flag file present; the Heathen Tribe Expansion row ships it too).
    Case("Heathen Mausoleum", "assets/heathen_mausoleum/VVFP Heathen Mausoleum.dll", (5,),
         lambda g: [f"vv{g}_former_villager_heathens_leave_skeletons"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpHeathenMausoleumInstalled"))[1],
         present=("VVFP Heathen Skeletons Former.txt",)),
    # Heathen Masks on the Shrine to the Ancestors and Masks on the Mausoleum's Graves (New Believers): the Mausoleum
    # screen's head draw and the roster writer's entry (either row's flag file present).
    Case("Grave Masks", "assets/grave_masks/VVFP Grave Masks.dll", (5,),
         lambda g: [f"vv{g}_shrine_grave_masks", f"vv{g}_mausoleum_grave_masks"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpGraveMasksInstalled"))[1],
         present=("VVFP Shrine Grave Masks.txt",)),
    # More Frequent Island Events (all five games): the trigger's draws of the next wait (two in New Believers).
    Case("Island Frequency", "assets/island_frequency/VVFP Island Frequency.dll", (1, 2, 3, 4, 5),
         lambda g: [f"vv{g}_more_frequent_island_events"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpIslandFrequencyInstalled"))[1]),
    # The Aspiring Adventurer (all five games): its draw, popup and answer sites.
    Case("More Island Events", "assets/more_island_events/VVFP More Island Events.dll", (1, 2, 3, 4, 5),
         lambda g: [f"vv{g}_more_island_events"],
         lambda m, g: (m.export("VvfpStartup", g, 0), int(m.export("VvfpMoreIslandEventsInstalled") == g))[1]),
    # Cloth Sacks for Yellow Fruit (The Tree of Life): the drop dispatcher's and the job events' entries, the
    # Farming dispatcher's option test and the carried item's draw call.
    Case("Cloth Sacks", "assets/cloth_sacks/VVFP VV4 Cloth Sacks.dll", (4,),
         lambda g: [f"vv{g}_cloth_sacks_for_yellow_fruit"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpClothSacksInstalled"))[1]),
    # Up to 99 Cutting Tools/Soap/Cloth (The Tree of Life): the two caps, the use-up clamp, the two stack draws.
    Case("Supply Cap", "assets/supply_cap/VVFP VV4 Supply Cap.dll", (4,),
         lambda g: [f"vv{g}_up_to_99_supplies"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpSupplyCapInstalled"))[1]),
    # Fix Vanilla Bugs (The Tree of Life): no tool harvest from an empty bush (the harvest's tool use).
    Case("Empty Sources", "assets/empty_sources/VVFP VV4 Empty Sources.dll", (4,),
         lambda g: [f"vv{g}_fix_vanilla_bugs"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpEmptySourcesInstalled"))[1]),
    # Popup When Believers Become Heathens (New Believers): the life tick's drift call and the drift's four
    # loss rolls' calls of rand.
    Case("Faith Notice", "assets/faith_notice/VVFP Faith Notice.dll", (5,),
         lambda g: [f"vv{g}_heathen_conversion_notice"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpFaithNoticeInstalled"))[1]),
    # Faith Loss is Doubled/Gains Halved (New Believers): the tail cave's call of the rule.
    Case("Faith Loss", "assets/faith_loss/VVFP Faith Loss.dll", (5,),
         lambda g: [f"vv{g}_faith_loss_doubled_gains_halved"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpFaithLossInstalled"))[1]),
    # Yellow Fruit Trees are No Longer Unlimited (The Tree of Life): eight jumps and two Cooking Pit vtable slots.
    Case("VV4 Fruit Supply", "assets/fruit_supply/VVFP VV4 Fruit Supply.dll", (4,),
         lambda g: [f"vv{g}_yellow_fruit_trees_limited"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpYellowFruitInstalled"))[1]),
    # Heathens Keep Their Masks When Converted (New Believers): the conversion's role test and The Defector's setter call.
    # Fix Vanilla Bugs (The Tree of Life): the ten broken-pier hole entries of the sprite table (its pictures served
    # from the row's own files in Images).
    Case("VV4 Pier Holes", "assets/vv4_pier_holes/VVFP VV4 Pier Holes.dll", (4,),
         lambda g: [f"vv{g}_fix_vanilla_bugs"],
         lambda m, g: (_serve_pier_holes(m), m.export("VvfpStartup", g, 0),
                       int(m.export("VvfpPierHolesInstalled") == 10))[2]),
    Case("Heathens Keep Masks", "assets/heathens_keep_masks/VVFP Heathens Keep Masks.dll", (5,),
         lambda g: [f"vv{g}_heathens_keep_masks_when_converted"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpHeathensKeepMasksInstalled"))[1],
         own_group=lambda g: _quake_site(g)),
    # Fog of Doom Lets Red and Orange Heathens Listen (New Believers): the drop handler's mask test.
    Case("Fog Listening", "assets/fog_listening/VVFP Fog Listening.dll", (5,),
         lambda g: [f"vv{g}_fog_of_doom_every_heathen_listens"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpFogListeningInstalled"))[1]),
    # Skin Tones (The Secret City, The Tree of Life, New Believers so far): the draws' sites.
    Case("Skin Tones", "assets/skin_tones/VVFP Skin Tones.dll", (3, 4, 5),
         lambda g: [f"vv{g}_skin_tones"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpSkinToneDrawn", g))[1]),
    Case("Difficulty Settings", "assets/difficulty/VVFP Difficulty.dll", (4, 5),
         lambda g: [f"vv{g}_difficulty_settings"], _startup, reports=False),
    Case("VV1 Genetics", "assets/genetics/VVFP VV1 Genetics.dll", (1,),
         lambda g: ["vv1_genetics"], _startup, reports=False),
    # Grey Hair at 55 (A New Home): the 29 head-sheet reads and the two engine draws.
    Case("VV1 Grey Hair", "assets/vv1_grey_hair/VVFP VV1 Grey Hair.dll", (1,),
         lambda g: ["vv1_grey_hair"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpGreyHairInstalled"))[1]),
    # Change Appearance's head look (every game's Origins row): the age compares the old heads hang on.
    Case("Head Look", "assets/head_look/VVFP Head Look.dll", (2, 3, 4, 5),
         lambda g: [f"vv{g}_enable_origins_exclusive_features"],
         lambda m, g: (m.export("VvfpStartup", g, 0), m.export("VvfpHeadLookInstalled", g))[1]),
    # The original looks (each game's Original Looks row): the game's own writers of a villager's body.
    Case("Original Look", "assets/original_look/VVFP Original Look.dll", (2, 3, 4, 5),
         lambda g: [f"vv{g}_original_look"], _startup, reports=False),
    Case("Work First", "assets/work_first/VVFP Work First.dll", (1, 2, 4, 5),
         lambda g: [f"vv{g}_builders_and_healers_work_first"],
         lambda m, g: m.export("VvfpWorkFirstInstall", g)),
    # The Origins companions' island-timer keeper (native/shared/
    # island_timer_keep.h) through its own test build, which carries the
    # same header and every game's sites.
    Case("Island Event Timer (Origins companions)", "tests/test_dlls/VVFP Island Event Timer.test.dll",
         (1, 2, 3, 4, 5), _with_origins("vv{g}_story_cheat_upgrades"),
         lambda m, g: m.export("ItkProbeInstall", g), test_build=True),
]


def _skip_reason(case: Case, game: int) -> str | None:
    if not HAVE_EMULATOR:
        return "unicorn/pefile not installed"
    if not stock_path(game).is_file():
        return "stock executable not present (inputs/)"
    if not case.dll_path().is_file():
        return TEST_BUILD_ABSENT if case.test_build else f"{case.dll} missing"
    return None


class AllOrNoneTests(unittest.TestCase):
    maxDiff = None

    def machine(self, case: Case, game: int, exe: bytes) -> Machine:
        return Machine(exe, case.dll_path(), present=case.present)

    def check_clean(self, m: Machine, what: str) -> None:
        self.assertEqual(m.changed_protections(), [], f"{what}: a game page kept a changed protection")
        self.assertEqual(m.wx_pages(), [], f"{what}: a page is writable and executable")

    def run_case(self, case: Case) -> None:
        ran = False
        for game in case.games:
            reason = _skip_reason(case, game)
            if reason:
                continue
            ran = True
            # The row with what it requires (Work First needs Fix Huts, ...).
            ids = with_requirements(game, case.rows(game))
            exe = render(game, ids, case.mode)
            own = case.own_group(game)

            def in_own(va: int, n: int = 1, own=own) -> bool:
                return any(va < a + size and a < va + n for a, size in own)

            def outside_own(image: bytes, base: bytes, own=own, m_base=None) -> bytes:
                # The image with the separate group's bytes as in `base` (that group is checked on its own).
                out = bytearray(image)
                for a, size in own:
                    o = a - (m_base or 0)
                    out[o:o + size] = base[o:o + size]
                return bytes(out)

            with self.subTest(companion=case.name, game=game):
                # 1. The install goes in: every site, protections back, cache flushed.
                m = self.machine(case, game, exe)
                stock = m.image()
                result = case.call(m, game)
                installed = m.image()
                calls = m.protect_calls
                if case.reports:
                    self.assertEqual(result, 1, "the install goes in on the row's own executable")
                self.assertNotEqual(installed, stock, "the install writes its sites")
                self.check_clean(m, "installed")
                changed = [i for i in range(len(stock)) if stock[i] != installed[i]]
                for offset in changed:
                    va = m.exe_base + offset
                    self.assertTrue(any(a <= va < a + n for a, n in m.flushed),
                                    f"0x{va:X} written but its instruction cache never flushed")
                self.assertGreater(calls, 0)
                in_image = range(m.exe_base, m.exe_base + m.exe_size)
                late_unlocks = [(i, hex(a)) for i, a, new, before, old in m.protect_log
                                if a in in_image and new == PAGE_EXECUTE_READWRITE
                                and old != PAGE_EXECUTE_READWRITE and before > 0 and not in_own(a)]
                self.assertEqual(late_unlocks, [],
                                 "a site was made writable after another was already written")
                # Every call that can still refuse the install: each one made
                # before the first byte of the game is written (after that
                # come only the restores of what was unlocked).
                failable = [i for i, _, _, before, _ in m.protect_log if before == 0]
                self.assertTrue(failable)
                # 2. Each of them in turn refused: nothing written at all.
                for k in failable:
                    m = self.machine(case, game, exe)
                    m.fail_protect = k
                    result = case.call(m, game)
                    with self.subTest(failing_virtualprotect=k):
                        self.assertEqual([w for w in m.image_writes if not in_own(*w)], [],
                                         "a site was written (even if put back) although the install failed")
                        self.assertEqual(outside_own(m.image(), stock, m_base=m.exe_base), stock,
                                         "the game's code is untouched")
                        if case.reports:
                            self.assertEqual(result, 0, "the install reports itself not installed")
                        self.check_clean(m, f"VirtualProtect #{k} refused")
                        # 3. Asked again: all of it or none of it, never part.
                        case.call(m, game)
                        again = outside_own(m.image(), stock, m_base=m.exe_base)
                        self.assertIn(again, (stock, outside_own(installed, stock, m_base=m.exe_base)),
                                      "a later call left the feature in part")
                        self.check_clean(m, "asked again")
        if not ran:
            self.skipTest(_skip_reason(case, case.games[0]) or "nothing to run")

    def run_catalog(self, case: Case) -> None:
        ran = False
        for game in case.games:
            if _skip_reason(case, game):
                continue
            own = case.rows(game)
            by_id = {p.id: p for p in patcher.load_public_fun_patches()}
            conflicts = {c for r in own if r in by_id for c in patcher.conflict_ids(by_id[r])}
            chosen = [i for i in whole_catalog(game) if i not in conflicts] + own
            ids = tuple(patcher.resolve_fun_patch_ids(list(dict.fromkeys(chosen)), game_id=f"vv{game}"))
            ran = True
            with self.subTest(companion=case.name, game=game):
                exe = render(game, ids, case.mode)
                m = self.machine(case, game, exe)
                stock = m.image()
                result = case.call(m, game)
                if case.reports:
                    self.assertEqual(result, 1, "with every other row, the install still goes in")
                self.assertNotEqual(m.image(), stock, "with every other row, the install still writes its sites")
                self.check_clean(m, "whole catalog")
        if not ran:
            self.skipTest(_skip_reason(case, case.games[0]) or "nothing to run")


def _add(case: Case) -> None:
    slug = "".join(c if c.isalnum() else "_" for c in case.name.lower()).strip("_")
    setattr(AllOrNoneTests, f"test_{slug}_installs_every_site_or_none",
            lambda self, c=case: self.run_case(c))
    setattr(AllOrNoneTests, f"test_{slug}_installs_beside_the_whole_catalog",
            lambda self, c=case: self.run_catalog(c))


for _case in CASES:
    _add(_case)


class OneWriterTests(unittest.TestCase):
    """No companion writes the game's code except through the shared writer."""

    def test_every_runtime_writer_uses_install_sites(self):
        native = ROOT / "native"
        offenders = []
        for path in sorted(native.rglob("*")):
            if path.suffix not in {".c", ".h", ".inc"} or "harness" in path.name or path.name == "install_sites.h":
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            if "PAGE_EXECUTE_READWRITE, &" in text:
                offenders.append(str(path.relative_to(ROOT)))
        # VV1 Number Keys is fixed in its own PR (#607).
        offenders = [o for o in offenders if "vv1_number_keys" not in o]
        self.assertEqual(offenders, [], "a companion unlocks game code outside native/shared/install_sites.h")

    def test_the_writer_unlocks_every_site_before_writing_any(self):
        text = (ROOT / "native" / "shared" / "install_sites.h").read_text(encoding="utf-8")
        body = text[text.index("static int vvfp_install_sites("):]
        body = body[:body.index("\n}\n")]
        unlock = body.index("PAGE_EXECUTE_READWRITE")
        write = body.index("memcpy(")
        self.assertLess(body.index("vvfp_site_holds("), unlock, "every site is checked first")
        self.assertLess(unlock, write, "every site is made writable before any is written")
        self.assertIn("for (i = count; i-- > 0;)", body, "protections are restored last first")
        self.assertIn("FlushInstructionCache(", body)


if __name__ == "__main__":
    unittest.main()
