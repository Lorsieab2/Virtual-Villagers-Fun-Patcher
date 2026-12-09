"""Every file the patcher adds is in "Virtual Villagers Fun Patcher Files".

The owner (2026-10-04): "can we put all the patcher dlls and files into a
folder 'Virtual Villagers Fun Patcher Files' to clean up the game folders a
bit? all 5 games". So every companion DLL, VVFP Startup.dll, the images only
the companions read, the patch log and the transparency log go in that
folder beside the modified executable; the only exceptions are files the game
engine itself opens by its own path (src/patcher_files.py lists each, with
its reason). Pinned here:

* the rule itself: every catalog file is classified, DLLs and companion-read
  assets go in the folder, the in-place list is exactly the game-read files;
* the published layout, for every game with every public patch: the game
  folder gains only the modified executable, the folder and the documented
  in-place files, and the patch log and transparency log are in the folder;
* re-patching over a folder an older patcher made removes its LOOSE files
  (by the catalog's names; non-DLL files only when byte-identical), keeps the
  player's own, and leaves nothing twice -- and the mutation (no cleanup)
  keeps them;
* a source folder carrying loose copies is cleaned the same way;
* an output folder is refused, before anything is written, only when a file
  the GAME opens (the executable, its own files, a companion) would reach
  MAX_PATH; the patcher's own files (the logs, the hidden staging, backup and
  recovery folders, a re-patch's carried-over files) go through long paths,
  so real patches in every game (and 256 Villagers) at that limit work with
  Windows' long paths switched off (tests/classic_max_path.py), an older
  build's "<exe>.patch-log.json" becomes "VVFP Patch Log.json" on re-patch,
  and the readers find either;
* no shipped DLL can load a companion through the ANSI API or a bare name
  (import tables, sources), and the native path builder's own harness
  (Unicode folders, the buffer's edge, names that would leave the folder,
  real files and a real DLL in a Unicode folder).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from functools import lru_cache
from pathlib import Path

import pefile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import patcher_files  # noqa: E402
import vv_fun_patcher as vfp  # noqa: E402
from classic_max_path import classic_max_path  # noqa: E402

FOLDER = patcher_files.PATCHER_FILES_FOLDER
GAMES = ("vv1", "vv2", "vv3", "vv4", "vv5")
STOCK_DIR = ROOT / "research" / "stock-executables"
POPULATION_256 = {"vv3_population_256", "vv4_population_256", "vv5_population_256"}
CL = Path(r"C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC"
          r"\14.52.37025\bin\Hostx64\x86\cl.exe")


@lru_cache(maxsize=None)
def build_of(game: str):
    return next(b for b in vfp.load_builds() if b.id == game)


def stock_path(game: str) -> Path:
    return STOCK_DIR / build_of(game).input_name


STOCK_PRESENT = all(stock_path(g).is_file() for g in GAMES)
STOCK_ABSENT = "the stock executables are not in this checkout (research/stock-executables)"


def replaces_game_files(feature) -> bool:
    """An asset swap: it replaces the game's own files, which a folder holding
    only the stock executable does not have (they stay in place anyway)."""
    return any(item.get("preimage_sha256") for item in feature.raw.get("companion_files", []))


def without_missing_prerequisites(features, ids: list[str]) -> list[str]:
    """Drop every id whose prerequisites (its "dependencies") are not all kept, until nothing changes: a bundle
    such as Respecting the Legacy of Isola needs Guardians of Isola Rewrite, an asset swap left out above, and a
    player whose game folder lacks that piece could not tick the bundle either."""
    needs = {f.id: list(f.raw.get("dependencies") or []) for f in features}
    kept = list(ids)
    while True:
        chosen = set(kept)
        trimmed = [i for i in kept if all(d in chosen for d in needs.get(i, []))]
        if trimmed == kept:
            return kept
        kept = trimmed


def public_ids(game: str) -> list[str]:
    features = vfp.load_fun_patches()
    return without_missing_prerequisites(features, [
        p.id for p in features
        if p.game_id == game and not p.raw.get("catalog_hidden")
        and p.raw.get("catalog_enabled", True) and p.raw.get("enabled", True)
        and p.id not in POPULATION_256 and p.id not in vfp.ALTERNATIVE_FUN_PATCH_IDS
        and not replaces_game_files(p)])


def catalog_items(game: str | None = None):
    for feature in vfp._load_fun_patch_records():
        if game is not None and feature.raw.get("game_id") != game:
            continue
        for item in feature.raw.get("companion_files", []):
            yield feature, item


class TheRule(unittest.TestCase):

    def test_every_catalog_file_is_placed(self):
        destinations = {item["destination"] for _, item in catalog_items()}
        destinations.add(vfp.STARTUP_LOADER_DLL)
        for destination in sorted(destinations):
            with self.subTest(destination=destination):
                installed = vfp._safe_companion_destination(destination).as_posix()
                if destination.lower().endswith(".dll"):
                    self.assertEqual(installed, f"{FOLDER}/{destination.replace(chr(92), '/')}")
                elif patcher_files.stays_in_place(destination):
                    self.assertEqual(installed, destination.replace("\\", "/"))
                else:
                    self.assertTrue(installed.startswith(FOLDER + "/"), installed)

    def test_the_in_place_list_is_exactly_the_catalogs_game_read_files(self):
        """No stale entry, and no catalog file the game does not read left
        out of the folder."""
        catalog = {item["destination"].replace("\\", "/").casefold() for _, item in catalog_items()}
        in_place = {k.casefold() for k in patcher_files.GAME_READS_IN_PLACE}
        self.assertEqual(in_place - catalog, set())
        non_dll = {d for d in catalog if not d.endswith(".dll")}
        in_folders = {d for d in non_dll if d.startswith(tuple(f.casefold() for f in patcher_files.PATCHER_READ_FOLDERS))}
        self.assertEqual(non_dll - in_place - in_folders, {k.casefold() for k in patcher_files.PATCHER_READS})

    def test_an_unclassified_file_is_refused(self):
        with self.assertRaises(vfp.PatcherError):
            vfp._safe_companion_destination("Images/something_new.png")
        for unsafe in ("../x.dll", "C:/x.dll", "/x.dll", "a/../x.dll", ""):
            with self.subTest(unsafe=unsafe), self.assertRaises(vfp.PatcherError):
                vfp._safe_companion_destination(unsafe)

    def test_the_native_header_names_the_same_folder(self):
        header = (ROOT / "native" / "shared" / "patcher_files.h").read_text(encoding="utf-8")
        self.assertIn(f'#define VVFP_PATCHER_FILES_FOLDER "{FOLDER}"', header)
        self.assertEqual(vfp.STARTUP_LOADER_TAIL.decode("utf-16-le"),
                         FOLDER + "\\" + vfp.STARTUP_LOADER_DLL + "\0")

    def test_the_logs_are_in_the_folder(self):
        self.assertEqual(patcher_files.patch_log_relative_path("A - Modded.exe").as_posix(),
                         f"{FOLDER}/VVFP Patch Log.json")
        self.assertEqual(patcher_files.TRANSPARENCY_RELATIVE_PATH.as_posix(),
                         f"{FOLDER}/VVFP Transparency Log.txt")


SHIPPING_SOURCES = (
    "native/vvfp_startup", "native/shared", "native/vv1_origins_icons", "native/vv2_origins_icons",
    "native/vv3_full_mastery_candidate", "native/vv4_origins_icons", "native/vv5_task9_origins",
    "native/parentage_export", "native/population_export", "native/statistics_export",
    "native/save_reset_export", "native/vvfp_cause_of_death", "native/vvfp_fix_huts",
    "native/vvfp_golden_mushroom", "native/vvfp_story_upgrades", "native/vv1_parentage",
    "native/vvfp_work_first", "native/vvfp_lesson_cap", "native/vvfp_healers_study",
    "native/vvfp_pathfinding", "native/vv1_number_keys", "native/vv1_sort_by", "native/vv1_watering_builds",
    "native/vvfp_storytelling", "native/vvfp_game_log",
)
# The executable's own name decides the game's save folder, and the games
# derive it with GetModuleFileNameA; these keep the ANSI call so the
# companions name the very folder the game saves in (only the name, which
# the patcher writes in ASCII, is used -- never the folder's path).
SAVE_FOLDER_BASENAME_FUNCTIONS = {
    "native/shared/save_folder.c": 1,
    "native/shared/paid_purchases.h": 1,   # the save folder for a bought, undelivered barrel
    "native/vv1_origins_icons/vv1_origins_icons.c": 2,
    "native/vv1_parentage/vv1_crosscheck.inc": 1,
    "native/vv1_parentage/vv1_parentage.c": 1,
    "native/vv2_origins_icons/vv2_origins_icons.c": 1,
    "native/vv3_full_mastery_candidate/vv3_full_mastery_candidate.c": 1,
    "native/vv4_origins_icons/vv4_origins_icons.c": 1,
    "native/vv5_task9_origins/vv5_task9_origins.c": 1,
    "native/shared/save_data_path.h": 1,    # every per-save file's measured path (the fruit-tree schedule's too)
}


class NoCompanionIsFoundByTheAnsiApiOrABareName(unittest.TestCase):

    def shipped_dlls(self):
        sources = {item["source"] for _, item in catalog_items()
                   if str(item["destination"]).lower().endswith(".dll")}
        sources.add(vfp.STARTUP_LOADER_COMPANION["source"])
        return sorted(ROOT / s for s in sources if (ROOT / s).is_file())

    def test_no_shipped_dll_imports_an_ansi_or_plain_loader(self):
        for path in self.shipped_dlls():
            with self.subTest(dll=path.name):
                pe = pefile.PE(data=path.read_bytes())
                names = {i.name.decode() for e in pe.DIRECTORY_ENTRY_IMPORT for i in e.imports if i.name}
                self.assertEqual(names & {"LoadLibraryA", "LoadLibraryW", "LoadLibraryExA"}, set())

    def sources(self):
        for folder in SHIPPING_SOURCES:
            for path in sorted((ROOT / folder).glob("*")):
                if path.suffix in (".c", ".h", ".inc") and "harness" not in path.name:
                    yield path.relative_to(ROOT).as_posix(), path.read_text(encoding="utf-8")

    def test_no_shipped_source_loads_by_a_bare_name_or_an_ansi_path(self):
        for name, text in self.sources():
            code = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
            with self.subTest(source=name):
                self.assertNotRegex(code, r"\bLoadLibraryA?\s*\(")
                self.assertNotRegex(code, r"\bLoadLibraryW\s*\(")
                calls = len(re.findall(r"\bGetModuleFileNameA\s*\(", code))
                self.assertEqual(calls, SAVE_FOLDER_BASENAME_FUNCTIONS.get(name, 0))

    def test_only_the_header_loads_a_companion(self):
        loads = [name for name, text in self.sources()
                 if re.search(r"\bLoadLibraryExW\s*\(", re.sub(r"/\*.*?\*/", "", text, flags=re.S))]
        self.assertEqual(loads, ["native/shared/patcher_files.h"])

    @unittest.skipUnless(CL.exists(), "MSVC is not installed")
    def test_the_path_builder_harness(self):
        script = ROOT / "scripts" / "build_patcher_files_harness.ps1"
        result = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)],
                                capture_output=True, text=True, timeout=600)
        self.assertEqual(result.returncode, 0, result.stdout[-3000:] + result.stderr[-3000:])
        self.assertIn("all patcher_files checks passed", result.stdout)


def publish(test: unittest.TestCase, game: str, selection, *, prepare=None, overwrite=False,
            temp: Path | None = None):
    build = build_of(game)
    if temp is None:
        holder = tempfile.TemporaryDirectory()
        test.addCleanup(holder.cleanup)
        temp = Path(holder.name)
    source = temp / build.title
    if not source.exists():
        source.mkdir()
        shutil.copy2(stock_path(game), source / build.input_name)
        (source / "Images").mkdir()
        (source / "Images" / "stock_art.png").write_bytes(b"a stock image")
    if prepare is not None:
        prepare(source, temp)
    output, log_path = vfp.apply_patch(source / build.input_name, "collection_progression",
                                       fun_patch_ids=list(selection), overwrite=overwrite)
    return source, output, log_path, temp


def tree(folder: Path) -> dict[str, Path]:
    return {p.relative_to(folder).as_posix(): p for p in folder.rglob("*") if p.is_file()}


@unittest.skipUnless(STOCK_PRESENT, STOCK_ABSENT)
class ThePublishedLayout(unittest.TestCase):

    def test_every_game_with_every_public_patch(self):
        for game in GAMES:
            with self.subTest(game=game):
                source, output, log_path, _ = publish(self, game, public_ids(game))
                out = output.parent
                before, after = tree(source), tree(out)
                added = sorted(set(after) - set(before))
                in_place = {k.casefold() for k in patcher_files.GAME_READS_IN_PLACE}
                outside = [a for a in added if not a.startswith(FOLDER + "/") and a != output.name]
                self.assertEqual([a for a in outside if a.casefold() not in in_place
                                  and not patcher_files.stays_in_place(a)], [])
                # The two reports, in the folder; nothing of the patcher's loose.
                self.assertEqual(log_path, out / FOLDER / patcher_files.patch_log_name(output.name))
                self.assertTrue((out / patcher_files.TRANSPARENCY_RELATIVE_PATH).is_file())
                self.assertEqual([p for p in out.glob("*") if p.name.startswith("VVFP ")
                                  or p.name.endswith(".patch-log.json")], [])
                self.assertTrue((out / FOLDER / vfp.STARTUP_LOADER_DLL).is_file())
                log = json.loads(log_path.read_text(encoding="utf-8"))
                for record in log["companion_files"]:
                    relative = Path(record["path"]).relative_to(out).as_posix()
                    self.assertEqual(relative, vfp._safe_companion_destination(
                        relative.removeprefix(FOLDER + "/")).as_posix())
                self.assertEqual(log["transparency_log_path"], f"{FOLDER}/VVFP Transparency Log.txt")
                # Every DLL the build ships is in the folder.
                for name in after:
                    if name.lower().endswith(".dll"):
                        self.assertTrue(name.startswith(FOLDER + "/"), name)


def make_old_layout(out: Path) -> dict[str, bytes]:
    """Turn a published folder into what v1.35.58 left: every file of the
    patcher's folder loose beside the executable, the logs too."""
    moved = {}
    files = out / FOLDER
    for path in sorted(files.rglob("*"), reverse=True):
        if path.is_file():
            target = out / path.relative_to(files)
            target.parent.mkdir(parents=True, exist_ok=True)
            path.replace(target)
            moved[target.relative_to(out).as_posix()] = target.read_bytes()
    shutil.rmtree(files)
    return moved


@unittest.skipUnless(STOCK_PRESENT, STOCK_ABSENT)
class RepatchingAnOlderFolder(unittest.TestCase):

    def run_case(self, game, first, second, cleanup=True):
        source, output, _, temp = publish(self, game, first)
        out = output.parent
        loose = make_old_layout(out)
        (out / "my notes.txt").write_text("the player's own", encoding="utf-8")
        (out / "Images" / "my_art.png").write_bytes(b"the player's art")
        (out / "VVFP Notes.txt").write_text("a player file named like ours", encoding="utf-8")
        if not cleanup:
            original = vfp._patcher_owned_companion_keys
            self.addCleanup(setattr, vfp, "_patcher_owned_companion_keys", original)
            vfp._patcher_owned_companion_keys = lambda build, folder: set()
        _, output2, log2, _ = publish(self, game, second, overwrite=True, temp=temp)
        return loose, out, tree(out), log2

    def test_the_loose_files_go_and_the_players_stay(self):
        for game, first, second in (
            ("vv1", public_ids("vv1"), ["vv1_write_village_statistics"]),
            ("vv4", public_ids("vv4"), public_ids("vv4")),
        ):
            with self.subTest(game=game):
                loose, out, after, log = self.run_case(game, first, second)
                self.assertTrue(loose)
                in_place = {k.casefold() for k in patcher_files.GAME_READS_IN_PLACE}
                for relative in loose:
                    if relative.casefold() in in_place:
                        continue
                    self.assertNotIn(relative, after, "an older patcher's loose file was kept")
                self.assertEqual(after["my notes.txt"].read_text(encoding="utf-8"), "the player's own")
                self.assertEqual(after["Images/my_art.png"].read_bytes(), b"the player's art")
                self.assertIn("VVFP Notes.txt", after)
                self.assertIn(f"{FOLDER}/{vfp.STARTUP_LOADER_DLL}", after)
                # Nothing twice: no DLL both loose and in the folder.
                names = [Path(r).name for r in after if r.lower().endswith(".dll")]
                self.assertEqual(len(names), len(set(names)))

    def test_the_mutation_without_ownership_keeps_them(self):
        loose, out, after, _ = self.run_case("vv1", public_ids("vv1"), ["vv1_write_village_statistics"],
                                             cleanup=False)
        self.assertIn("VVFP Fix Huts.dll", after)
        self.assertIn("VVFP Transparency Log.txt", after)


@unittest.skipUnless(STOCK_PRESENT, STOCK_ABSENT)
class ASourceFolderWithLooseCopies(unittest.TestCase):

    def test_they_are_removed_from_the_copy_only(self):
        game = "vv3"

        def seed(source: Path, _temp: Path) -> None:
            for _, item in catalog_items(game):
                if not str(item["destination"]).lower().endswith(".dll"):
                    continue
                src = ROOT / item["source"]
                if src.is_file():
                    shutil.copy2(src, source / item["destination"])
            shutil.copy2(ROOT / vfp.STARTUP_LOADER_COMPANION["source"], source / vfp.STARTUP_LOADER_DLL)

        source, output, log_path, _ = publish(self, game, ["vv3_builders_fix_huts"], prepare=seed)
        out = output.parent
        self.assertEqual([p.name for p in out.glob("VVFP *.dll")], [])
        self.assertTrue((out / FOLDER / "VVFP Fix Huts.dll").is_file())
        self.assertTrue(list(source.glob("VVFP *.dll")))          # the source is untouched
        log = json.loads(log_path.read_text(encoding="utf-8"))
        reasons = {r["path"]: r["reason"] for r in log["removed_unselected_companions"]}
        self.assertIn("VVFP Fix Huts.dll", reasons)
        self.assertIn("older patcher", reasons["VVFP Fix Huts.dll"])


def short_base(test: unittest.TestCase) -> Path:
    """A fresh, short folder for the deep-path tests, whatever TEMP is.

    The deep-path cases are built to the character from this folder's length, so a long TEMP (CI's, or an agent's
    scratch folder of 100+ characters) would leave no room for a folder that still fits: TEMP itself when its path
    is short, else a folder at the top of TEMP's drive (removed afterwards)."""
    temp = Path(os.path.abspath(tempfile.gettempdir()))
    for parent in (temp, Path(temp.anchor)):
        if len(str(parent)) > 40:
            continue
        try:
            base = Path(tempfile.mkdtemp(prefix="vlp", dir=parent))
        except OSError:
            continue
        test.addCleanup(shutil.rmtree, patcher_files.long_path(base), True)
        return base
    test.skipTest("no short folder to work in")


def selection_256(game: str) -> list[str]:
    """Every public patch, and 256 Villagers where the game has it."""
    extra = [f"{game}_population_256"] if f"{game}_population_256" in POPULATION_256 else []
    return public_ids(game) + extra


def game_files(game: str, ids: list[str], source: Path | None = None) -> tuple[list[str], str, str]:
    """The files of the build the game opens, its executable's name and its output folder's name."""
    build = build_of(game)
    features = vfp._attach_automatic_companions(game, vfp._selected_fun_patches(build, ids))
    mode = "collection_progression"
    name = vfp._output_name(build, mode, features)
    folder = vfp.output_folder_for(Path("x") / build.input_name, build, mode, features, Path("x")).name
    return vfp._game_opened_relatives(features, name, source), name, folder


def root_at_the_limit(base: Path, folder_name: str, relatives: list[str]) -> Path:
    """An output root whose game files' longest path is exactly MAX_PATH - 1 characters."""
    longest = max(len(r) for r in relatives)
    room = patcher_files.MAX_PATH - 1 - len(str(base)) - 1 - len(folder_name) - 1 - longest - 1
    return base / ("d" * room)


def fake_old_build(folder: Path, exe_name: str) -> Path:
    """What an older patcher left: the patch log under "<exe>.patch-log.json"."""
    files = patcher_files.long_path(folder / FOLDER)
    old = files / patcher_files.legacy_patch_log_name(exe_name)
    (files / patcher_files.PATCH_LOG_FILENAME).replace(old)
    return patcher_files.plain_path(old)


class LongPaths(unittest.TestCase):

    def test_long_path_and_back(self):
        if os.name != "nt":
            self.skipTest("Windows only")
        self.assertEqual(str(patcher_files.long_path(r"C:\a\b")), "\\\\?\\C:\\a\\b")
        self.assertEqual(str(patcher_files.long_path(r"\\server\share\a")), "\\\\?\\UNC\\server\\share\\a")
        once = patcher_files.long_path(r"C:\a\b")
        self.assertEqual(patcher_files.long_path(once), once)
        self.assertEqual(patcher_files.plain_path(once), Path(r"C:\a\b"))
        self.assertEqual(patcher_files.plain_path(patcher_files.long_path(r"\\server\share\a")),
                         Path(r"\\server\share\a"))
        self.assertTrue(patcher_files.long_path("relative").is_absolute())

    def test_the_patch_log_name_is_short_and_never_repeats_the_title(self):
        for title in ("A - Modded.exe", "Virtual Villagers - The Tree of Life - Modded 256.exe"):
            self.assertEqual(patcher_files.patch_log_name(title), "VVFP Patch Log.json")
        self.assertEqual(patcher_files.legacy_patch_log_name("A - Modded.exe"), "A - Modded.patch-log.json")
        self.assertTrue(patcher_files.is_patch_log_name("vvfp patch log.JSON"))
        self.assertTrue(patcher_files.is_patch_log_name("A - Modded.patch-log.json"))
        self.assertFalse(patcher_files.is_patch_log_name("my notes.json"))
        exe = Path("G") / "A - Modded.exe"
        self.assertEqual(patcher_files.patch_log_candidates(exe),
                         [Path("G") / FOLDER / "VVFP Patch Log.json", Path("G") / FOLDER / "A - Modded.patch-log.json"])

    def test_the_emulation_refuses_a_plain_long_path(self):
        """The guard the deep tests run under: a plain path of MAX_PATH characters fails, the prefixed one works."""
        if os.name != "nt":
            self.skipTest("Windows only")
        base = short_base(self)
        deep = base / ("x" * 130) / ("y" * 130) / "f.txt"
        with classic_max_path() as refused:
            with self.assertRaises(OSError):
                deep.parent.mkdir(parents=True)
            long = patcher_files.long_path(deep)
            long.parent.mkdir(parents=True)
            long.write_text("kept", encoding="utf-8")
            self.assertFalse(deep.is_file())
            self.assertTrue(long.is_file())
            with self.assertRaises(OSError):
                deep.read_text(encoding="utf-8")
        self.assertTrue(refused)


class DeepOutputFolders(unittest.TestCase):
    """The owner, 2026-11-09: "also fix the path too long bug when trying to patch games!" The patcher refused
    "...\\Virtual Villagers - The Tree of Life - Modded 256" because the patch log, named after the game
    ("...\\Virtual Villagers Fun Patcher Files\\Virtual Villagers - The Tree of Life - Modded 256.patch-log.json"),
    would pass 259 characters. Now only the files the GAME opens are measured (it cannot open a longer path); the
    patcher's own files go through long_path and never stop a patch."""

    def test_the_boundary_is_the_games_own_longest_file(self):
        base = short_base(self)
        relatives, name, folder_name = game_files("vv4", selection_256("vv4"))
        root = root_at_the_limit(base, folder_name, relatives)
        out = root / folder_name
        longest = max(relatives, key=len)
        self.assertEqual(len(str(out / longest)), patcher_files.MAX_PATH - 1)
        features = vfp._attach_automatic_companions("vv4", vfp._selected_fun_patches(build_of("vv4"),
                                                                                   selection_256("vv4")))
        vfp._require_patcher_files_path_fits(out, features, name)                       # 259: fits
        # The old check refused it: the patch log under its old name was longer still.
        old_log = out / FOLDER / patcher_files.legacy_patch_log_name(name)
        self.assertGreaterEqual(len(str(old_log)), patcher_files.MAX_PATH)
        with self.assertRaises(vfp.PatcherError) as raised:
            vfp._require_patcher_files_path_fits(root.parent / (root.name + "d") / folder_name, features, name)
        message = str(raised.exception)
        self.assertIn("too long", message)
        self.assertIn(longest, message)
        self.assertIn("a path of 260 characters, 1 more than the 259", message)
        self.assertIn(f"at most {len(str(root))} characters", message)           # one shorter than it was
        self.assertIn("Nothing was written", message)

    def test_the_patchers_own_files_never_refuse(self):
        """Its logs, the hidden staging / backup / recovery folders and a re-patch's carried-over player files are
        the patcher's to read and write (long_path), so a folder whose game files fit is never refused for them."""
        base = short_base(self)
        out = base / ("o" * (patcher_files.MAX_PATH - 1 - len(str(base)) - 1 - 1 - len("g.exe")))
        self.assertEqual(len(str(out / "g.exe")), patcher_files.MAX_PATH - 1)
        for deeper in (out / patcher_files.TRANSPARENCY_RELATIVE_PATH, out / patcher_files.patch_log_relative_path()):
            self.assertGreaterEqual(len(str(deeper)), patcher_files.MAX_PATH)
        player = patcher_files.long_path(out / "Backups" / ("b" * 120) / "save.ldw")
        player.parent.mkdir(parents=True)
        player.write_bytes(b"the player's")
        vfp._require_patcher_files_path_fits(out, [], "g.exe")
        # A short output folder: an unresolved failure's evidence, kept one level deeper in the recovery folder
        # beside it, would pass the limit (Codex, PR #648, measured it); it is the patcher's, so it fits.
        short = base / "o"
        name = "g" * (patcher_files.MAX_PATH - 1 - len(str(short)) - 1 - len(".exe")) + ".exe"
        self.assertEqual(len(str(short / name)), patcher_files.MAX_PATH - 1)
        evidence = vfp._publish_sibling(base, "recovery", "0" * 8) / "failed-publication" / name
        self.assertGreaterEqual(len(str(evidence)), patcher_files.MAX_PATH)
        vfp._require_patcher_files_path_fits(short, [], name)

    def test_a_recovery_report_records_a_member_deeper_than_max_path(self):
        """Codex (PR #752): an unresolved failure's retained backup can hold a player file deeper than MAX_PATH;
        the recovery report must record its owned path (not null) and pass its own validation, with Windows'
        long paths switched off."""
        base = short_base(self)
        recovery = vfp._publish_sibling(base, "recovery", "0" * 8)
        retained = recovery / vfp.RECOVERY_RETAINED_FOLDERS[0]
        # Deeper than MAX_PATH from this base, whatever TEMP's length (short_base may be only a few characters).
        fixed = len(str(retained)) + len("/Backups/" + "b" * 120 + "//save.ldw")
        rel = "Backups/" + "b" * 120 + "/" + "c" * max(60, patcher_files.MAX_PATH + 1 - fixed) + "/save.ldw"
        member = patcher_files.long_path(retained / rel)
        member.parent.mkdir(parents=True)
        member.write_bytes(b"the player's")
        self.assertGreaterEqual(len(str(retained / rel)), patcher_files.MAX_PATH)
        destination = base / "o"
        destination.mkdir()
        records = [{"relative_path": rel, "original_path": str(destination / rel),
                    "sha256": hashlib.sha256(b"the player's").hexdigest().upper(), "size": 12}]
        with classic_max_path():
            report = vfp._write_recovery_report(
                recovery, "install", records, retained,
                destination_root=destination,
                destination_snapshot=vfp._capture_tree_snapshot(destination),
                restored_snapshot=vfp._capture_tree_snapshot(retained),
                destination_precondition=vfp._capture_tree_snapshot(destination))
        payload = json.loads(patcher_files.long_path(report).read_bytes().decode("utf-8"))
        (entry,) = payload["members"]
        self.assertEqual(entry["backup_relative_path"], f"{vfp.RECOVERY_RETAINED_FOLDERS[0]}/{rel}")
        self.assertEqual(entry["backup_size"], 12)

    def test_the_games_own_files_count_too(self):
        base = short_base(self)
        source = base / "s"
        (source / "Sounds" / ("x" * 60)).mkdir(parents=True)
        (source / "Sounds" / ("x" * 60) / ("y" * 60 + ".ogg")).write_bytes(b"")
        # An earlier build's reports in the source are not the game's: never measured.
        (source / FOLDER).mkdir()
        (source / FOLDER / ("r" * 150 + patcher_files.PATCH_LOG_SUFFIX)).write_bytes(b"{}")
        out = base / ("o" * (145 - len(str(base)) - 1))
        vfp._require_patcher_files_path_fits(out, [], "g.exe")                      # without them: fits
        with self.assertRaises(vfp.PatcherError) as raised:
            vfp._require_patcher_files_path_fits(out, [], "g.exe", source)
        self.assertIn("Sounds", str(raised.exception))
        (source / "Sounds" / ("x" * 60) / ("y" * 60 + ".ogg")).unlink()
        vfp._require_patcher_files_path_fits(out, [], "g.exe", source)              # the reports alone: fits

    def test_windows_utf16_units_are_counted(self):
        """An emoji is two WCHARs to Windows; a path Python measures as 259 characters is then 260 units and must
        be refused."""
        base = short_base(self)
        name = "g.exe"
        room = patcher_files.MAX_PATH - 1 - len(str(base)) - 1 - 1 - len(name)       # <base>\<folder>\<exe>
        fits = base / ("o" * room)
        vfp._require_patcher_files_path_fits(fits, [], name)
        emoji = base / ("o" * (room - 1) + "\U0001F600")   # same len(), one more unit
        self.assertEqual(len(str(emoji)), len(str(fits)))
        with self.assertRaises(vfp.PatcherError):
            vfp._require_patcher_files_path_fits(emoji, [], name)

    def test_publish_siblings_are_short_and_fixed_length(self):
        parent = Path(os.path.abspath(tempfile.gettempdir()))
        for kind in ("stage", "backup", "failed", "recovery"):
            sibling = vfp._publish_sibling(parent, kind)
            self.assertEqual(sibling.parent, parent)
            self.assertRegex(sibling.name, r"^\.vvfp-%s-[0-9a-f]{8}$" % kind)
        self.assertNotEqual(vfp._publish_sibling(parent, "stage"), vfp._publish_sibling(parent, "stage"))

    def test_reports_from_an_earlier_build_in_the_source_are_dropped(self):
        """A source folder the patcher produced carries that build's reports (loose from an older patcher, a
        patch log under another executable name, or under today's name); the staged copy drops the signed ones
        and keeps a player's look-alike."""
        staging = short_base(self)
        signed = json.dumps({"patcher": "Virtual Villagers Fun Patcher"})
        inner = staging / patcher_files.PATCHER_FILES_FOLDER
        inner.mkdir()
        (staging / patcher_files.TRANSPARENCY_FILENAME).write_text("old", encoding="utf-8")
        (staging / ("Old - Modded" + patcher_files.PATCH_LOG_SUFFIX)).write_text(signed, encoding="utf-8")
        (inner / ("Other" + patcher_files.PATCH_LOG_SUFFIX)).write_text(signed, encoding="utf-8")
        (inner / patcher_files.PATCH_LOG_FILENAME).write_text(signed, encoding="utf-8")
        mine = staging / ("Mine" + patcher_files.PATCH_LOG_SUFFIX)
        mine.write_text('{"patcher": "someone else"}', encoding="utf-8")
        removed = vfp._remove_unselected_companions(staging, build_of("vv1"), [])
        self.assertEqual(
            sorted(item["path"] for item in removed),
            sorted([
                patcher_files.TRANSPARENCY_FILENAME,
                "Old - Modded" + patcher_files.PATCH_LOG_SUFFIX,
                f"{patcher_files.PATCHER_FILES_FOLDER}/Other{patcher_files.PATCH_LOG_SUFFIX}",
                f"{patcher_files.PATCHER_FILES_FOLDER}/{patcher_files.PATCH_LOG_FILENAME}",
            ]),
        )
        self.assertTrue(mine.is_file())

    @unittest.skipUnless(STOCK_PRESENT, STOCK_ABSENT)
    def test_nothing_is_written(self):
        game = "vv1"
        temp = short_base(self)
        source = temp / "s"
        source.mkdir()
        shutil.copy2(stock_path(game), source / build_of(game).input_name)
        deep = temp / ("d" * (patcher_files.MAX_PATH - len(str(temp)) - 20))
        with self.assertRaises(vfp.PatcherError) as raised:
            vfp.apply_patch(source / build_of(game).input_name, "collection_progression",
                            fun_patch_ids=["vv1_builders_fix_huts"], output_root=deep)
        self.assertIn("too long", str(raised.exception))
        self.assertFalse(deep.exists())

    @unittest.skipUnless(STOCK_PRESENT, STOCK_ABSENT)
    def test_apply_all_checks_every_game_before_publishing_any(self):
        """A later game too long for MAX_PATH must stop the bulk build before
        the first game is published, not after."""
        from unittest import mock

        base = short_base(self)
        sources = {}
        for game in GAMES:
            folder = base / game
            folder.mkdir()
            shutil.copy2(stock_path(game), folder / build_of(game).input_name)
            sources[game] = folder
        calls = []

        def refuse_the_last(*args, **kwargs):
            calls.append(args)
            if len(calls) == len(GAMES):
                raise vfp.PatcherError("too long")

        with mock.patch.object(vfp, "_require_patcher_files_path_fits", refuse_the_last), \
                mock.patch.object(vfp, "apply_patch") as publish:
            with self.assertRaises(vfp.PatcherError):
                vfp.apply_all(sources, output_root=base / "out")
        publish.assert_not_called()


def stock_source(base: Path, game: str) -> Path:
    build = build_of(game)
    source = base / build.title
    source.mkdir()
    shutil.copy2(stock_path(game), source / build.input_name)
    return source / build.input_name


def written_files(folder: Path) -> list[Path]:
    """Every file under `folder`, plain paths (found through long_path)."""
    long = patcher_files.long_path(folder)
    return [patcher_files.plain_path(p) for p in long.rglob("*") if p.is_file()]


@unittest.skipUnless(STOCK_PRESENT, STOCK_ABSENT)
class DeepOutputFoldersPatch(unittest.TestCase):
    """Real patches into folders the old check refused, with Windows' long paths switched off (classic_max_path):
    every game, every public patch, and 256 Villagers where the game has it."""

    def test_every_game_patches_at_the_limit(self):
        for game in GAMES:
            ids = selection_256(game)
            with self.subTest(game=game, villagers=256 if len(ids) > len(public_ids(game)) else 150):
                base = short_base(self)
                exe = stock_source(base, game)
                relatives, name, folder_name = game_files(game, ids, exe.parent)
                root = root_at_the_limit(base, folder_name, relatives)
                out = root / folder_name
                # The old check refused this folder for the old patch log's name.
                self.assertGreaterEqual(len(str(out / FOLDER / patcher_files.legacy_patch_log_name(name))),
                                        patcher_files.MAX_PATH)
                with classic_max_path() as refused:
                    output, log_path = vfp.apply_patch(exe, "collection_progression", fun_patch_ids=ids,
                                                       output_root=root)
                self.assertEqual(refused, [])
                self.assertEqual(output, out / name)
                self.assertEqual(log_path, out / FOLDER / patcher_files.PATCH_LOG_FILENAME)
                log = json.loads(patcher_files.long_path(log_path).read_text(encoding="utf-8"))
                self.assertEqual(log["output_path"], str(output))
                self.assertTrue(patcher_files.long_path(out / patcher_files.TRANSPARENCY_RELATIVE_PATH).is_file())
                # Every file the game opens is where it can open it.
                for relative in relatives:
                    if (out / relative).is_file() or relative == name:
                        self.assertLess(len(str(out / relative)), patcher_files.MAX_PATH, relative)
                self.assertTrue((out / max(relatives, key=len)).is_file())
                self.assertEqual([p.name for p in root.iterdir() if p.name.startswith(".vvfp-")], [])

    def test_a_deep_output_is_written_whole_or_refused_up_front(self):
        """The owner, 2026-10-26: "make sure no staging file or file runs into a 'path too long' error". Real
        patches just inside and just past the limit either write every file -- each one the game opens under
        MAX_PATH, no hidden .vvfp-* folder left -- or are refused before anything is written."""
        game = "vv1"
        base = short_base(self)
        exe = stock_source(base, game)
        ids = ["vv1_builders_fix_huts"]
        relatives, name, folder_name = game_files(game, ids, exe.parent)
        at_limit = root_at_the_limit(base, folder_name, relatives)
        outcomes = set()
        for extra in (-1, 0, 1, 2):
            root = base / ("d" * (len(at_limit.name) + extra))
            try:
                with classic_max_path() as refused:
                    vfp.apply_patch(exe, "collection_progression", fun_patch_ids=ids, output_root=root)
            except vfp.PatcherError as raised:
                self.assertIn("too long", str(raised))
                self.assertFalse(root.exists(), "a refused patch wrote something")
                outcomes.add("refused")
                continue
            self.assertEqual(refused, [])
            out = root / folder_name
            for relative in relatives:
                if (out / relative).is_file():
                    self.assertLess(len(str(out / relative)), patcher_files.MAX_PATH, relative)
            self.assertTrue(written_files(root))
            self.assertEqual([p.name for p in base.iterdir() if p.name.startswith(".vvfp-")], [])
            outcomes.add("written")
            shutil.rmtree(patcher_files.long_path(root))
        self.assertEqual(outcomes, {"written", "refused"})

    def patched_at_the_limit(self, game: str = "vv4"):
        ids = selection_256(game)
        base = short_base(self)
        exe = stock_source(base, game)
        relatives, name, folder_name = game_files(game, ids, exe.parent)
        root = root_at_the_limit(base, folder_name, relatives)
        output, _ = vfp.apply_patch(exe, "collection_progression", fun_patch_ids=ids, output_root=root)
        return exe, ids, root, output.parent, name

    def test_a_repatch_moves_the_old_log_name_and_carries_deep_files(self):
        """Over a build an older patcher made (its "<exe>.patch-log.json", naming a companion since retired) with a
        player's file deeper than MAX_PATH: the re-patch drops the old log and the retired companion, writes
        "VVFP Patch Log.json", and carries the player's file over -- all with long paths switched off."""
        exe, ids, root, out, name = self.patched_at_the_limit()
        old_log = fake_old_build(out, name)
        self.assertGreaterEqual(len(str(old_log)), patcher_files.MAX_PATH)
        retired = out / FOLDER / "VVFP Retired Feature.dll"
        retired.write_bytes(b"MZ")
        data = json.loads(patcher_files.long_path(old_log).read_text(encoding="utf-8"))
        data["companion_files"].append({"feature": "vv4_retired", "path": str(retired), "sha256": "00"})
        patcher_files.long_path(old_log).write_text(json.dumps(data), encoding="utf-8")
        player = out / "My Backups" / ("b" * 150) / "Virtual Villagers - The Tree of Life0.ldw"
        self.assertGreaterEqual(len(str(player)), patcher_files.MAX_PATH)
        patcher_files.long_path(player).parent.mkdir(parents=True)
        patcher_files.long_path(player).write_bytes(b"the player's own")
        with classic_max_path() as refused:
            _, log_path = vfp.apply_patch(exe, "collection_progression", fun_patch_ids=ids, output_root=root,
                                          overwrite=True)
        self.assertEqual(refused, [])
        files = {p.relative_to(out).as_posix() for p in written_files(out)}
        self.assertNotIn(f"{FOLDER}/{old_log.name}", files)
        self.assertIn(f"{FOLDER}/{patcher_files.PATCH_LOG_FILENAME}", files)
        self.assertFalse(retired.exists())
        self.assertEqual(patcher_files.long_path(player).read_bytes(), b"the player's own")
        self.assertEqual(log_path, out / FOLDER / patcher_files.PATCH_LOG_FILENAME)
        self.assertEqual([p.name for p in root.iterdir() if p.name.startswith(".vvfp-")], [])

    def test_a_failed_publish_restores_a_deep_tree(self):
        """A publish that fails after the swap moves the failed tree aside and puts the prior one back, byte for
        byte, deep files and all, with long paths switched off."""
        from unittest import mock
        exe, ids, root, out, name = self.patched_at_the_limit()
        player = out / "My Backups" / ("b" * 150) / "kept.txt"
        patcher_files.long_path(player).parent.mkdir(parents=True)
        patcher_files.long_path(player).write_bytes(b"kept")
        before = vfp._capture_tree_snapshot(out)
        with classic_max_path() as refused, \
                mock.patch.object(vfp, "_verify_final_companion_records", side_effect=vfp.PatcherError("injected")):
            with self.assertRaises(vfp.PatcherError):
                vfp.apply_patch(exe, "collection_progression", fun_patch_ids=ids, output_root=root, overwrite=True)
        self.assertEqual(refused, [])
        self.assertTrue(vfp._tree_snapshot_matches(out, before))
        self.assertEqual([p.name for p in root.iterdir() if p.name.startswith(".vvfp-")], [])

    def test_the_readers_find_a_deep_log(self):
        """Check Saves & Logs' patch list (vv_game_mechanics) reads the log at any depth, under either name."""
        import vv_game_mechanics as gm
        exe, ids, root, out, name = self.patched_at_the_limit()
        output = out / name
        digest = vfp.sha256(output).lower()
        with classic_max_path():
            found, words, problems = gm._from_logs(output, digest)
        self.assertIn("log of the run", words)
        self.assertEqual(problems, [])
        self.assertTrue(found)
        old_log = fake_old_build(out, name)
        self.assertGreaterEqual(len(str(old_log)), patcher_files.MAX_PATH)
        with classic_max_path():
            again, words, problems = gm._from_logs(output, digest)
        self.assertEqual(again, found)
        self.assertIn("log of the run", words)


if __name__ == "__main__":
    unittest.main()
