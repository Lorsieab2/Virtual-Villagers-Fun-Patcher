"""The release ships the HD art as its own ZIPs (GitHub refuses a release file of 2 GiB or more; the art of all five
games is over 3 GB), and the patcher handles art that was not downloaded.

- scripts/build_release.py: every ZIP is refused at 2,000,000,000 bytes or more; one art ZIP a game (a scale for a
  game in SHARP_PICTURE_HD_ART_BY_SCALE) holds exactly that game's art at the patcher folder's own paths; the patcher
  ZIP holds none.
- src/vv_fun_patcher.py: HD Graphics chosen without its art (any game, either scale, Owner's Defaults' 4x included)
  never fails a patch: "Sharp Picture.ini" is the one written with HD Disabled (the game's own picture, with the AI 4K
  Filter as set) and the patch's warnings name the ZIP to download.  Nothing reaches for the network.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import package_hd_art  # noqa: E402
import vv_fun_patcher as patcher  # noqa: E402

GAMES = ("vv1", "vv2", "vv3", "vv4", "vv5")


def load_release_module(name: str = "vvfp_build_release_hd_art"):
    path = ROOT / "scripts" / "build_release.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-c", "user.name=test", "-c", "user.email=test@example.invalid", "-c", "core.autocrlf=false",
                    *args], cwd=repo, check=True, capture_output=True)


def write_art(folder: Path, game_file: bytes, scale: int, pictures: int = 1) -> None:
    """A small art folder: listing.json and its PNG-named files (grid sheets: never BC3)."""
    folder.mkdir(parents=True, exist_ok=True)
    entries = []
    for i in range(pictures):
        data = f"art {folder.as_posix()} {i}".encode()
        (folder / f"Images__p{i}.png.png").write_bytes(data)
        entries.append({"source": f"Images/p{i}.png", "file": f"Images__p{i}.png.png", "kind": "grid",
                        "logical_w": 8, "logical_h": 8, "texture_w": 8 * scale, "texture_h": 8 * scale,
                        "cell_w": 8, "cell_h": 8, "cols": 1, "rows": 1, "gutter": 0,
                        "source_sha256": hashlib.sha256(game_file).hexdigest(),
                        "png_sha256": hashlib.sha256(data).hexdigest()})
    (folder / "listing.json").write_text(json.dumps({"format": package_hd_art.FORMAT, "scale": scale,
                                                     "pictures": entries}), encoding="utf-8")


class SizeGateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.release = load_release_module()
        self._temp = tempfile.TemporaryDirectory()
        self.folder = Path(self._temp.name)

    def tearDown(self) -> None:
        self._temp.cleanup()

    def test_the_limit_is_two_billion_bytes(self) -> None:
        self.assertEqual(self.release.RELEASE_ASSET_LIMIT, 2_000_000_000)
        self.assertLessEqual(self.release.HD_ART_ZIP_PLAN, 1_900_000_000)

    def test_a_file_at_the_limit_is_refused_and_one_byte_under_passes(self) -> None:
        self.release.RELEASE_ASSET_LIMIT = 100
        at, under = self.folder / "at.zip", self.folder / "under.zip"
        at.write_bytes(bytes(100))
        under.write_bytes(bytes(99))
        with self.assertRaisesRegex(RuntimeError, "at.zip is 100 bytes"):
            self.release._assert_release_asset_size(at)
        self.assertEqual(self.release._assert_release_asset_size(under), 99)

    def test_a_real_two_gib_file_is_refused(self) -> None:
        big = self.folder / "big.zip"
        with open(big, "wb") as f:
            f.truncate(2_000_000_000)   # no data written: the size alone is checked
        with self.assertRaisesRegex(RuntimeError, "must be under 2,000,000,000"):
            self.release._assert_release_asset_size(big)

    def test_art_planned_over_the_plan_is_refused_before_anything_is_written(self) -> None:
        self.release.HD_ART_ZIP_PLAN = 10
        self.release.ROOT = self.folder
        (self.folder / "a.png").write_bytes(bytes(11))
        with self.assertRaisesRegex(RuntimeError, "SHARP_PICTURE_HD_ART_BY_SCALE"):
            self.release._assert_hd_art_zips_planned({"x.zip": ["a.png"]})
        self.release._assert_hd_art_zips_planned({"x.zip": []})


class RealArtZipTests(unittest.TestCase):
    """The repository's own art: what each art ZIP holds, and that the patcher ZIP holds none."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.release = load_release_module()
        cls.release.HD_ART_BC3 = False       # the .dds are made at build time; the PNGs are what is committed
        cls.zips = cls.release.hd_art_zips()

    def test_one_zip_a_game_named_as_the_patcher_names_it(self) -> None:
        expected = {patcher.sharp_picture_hd_art_zip(game, scale) for game in GAMES for scale in (2, 4)}
        self.assertEqual(set(self.zips), expected)
        for name in self.zips:
            self.assertNotIn(" ", name)          # GitHub turns a space into a dot
            self.assertTrue(name.endswith(".zip"))

    def test_each_zip_holds_exactly_its_games_art_at_the_patchers_paths(self) -> None:
        for game in GAMES:
            names = {patcher.sharp_picture_hd_art_zip(game, scale) for scale in (2, 4)}
            files = sorted(f for name in names for f in self.zips[name])
            expected = sorted(p.relative_to(ROOT).as_posix() for scale in (2, 4)
                              for p in package_hd_art.shipped_files(ROOT / "assets" / "hd_art" / game / f"{scale}x")
                              if p.suffix != ".dds")
            with self.subTest(game=game):
                self.assertEqual(files, expected)
                self.assertTrue(all(f.startswith(f"assets/hd_art/{game}/") for f in files))
                self.assertIn(f"assets/hd_art/{game}/4x/listing.json", files)
                self.assertIn(f"assets/hd_art/{game}/2x/listing.json", files)

    def test_every_zip_is_planned_under_the_limit(self) -> None:
        self.release._assert_hd_art_zips_planned(self.zips)

    def test_the_patcher_zip_holds_no_hd_art(self) -> None:
        self.assertEqual([f for f in self.release.FILES if f.startswith("assets/hd_art/")], [])
        self.release._assert_no_hd_art(self.release.FILES)
        with self.assertRaisesRegex(RuntimeError, "must not hold HD art"):
            self.release._assert_no_hd_art(["README.md", "assets/hd_art/vv1/4x/listing.json"])


@unittest.skipIf(shutil.which("git") is None, "git is not available")
class BuildTests(unittest.TestCase):
    """main() against a throwaway git repository with two games' art (never this checkout)."""

    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.repo = Path(self._temp.name) / "repo"
        self.repo.mkdir()
        (self.repo / "README.md").write_text("committed\n", encoding="utf-8")
        for game in ("vv1", "vv4"):
            for scale in (2, 4):
                write_art(self.repo / "assets" / "hd_art" / game / f"{scale}x", b"game", scale, pictures=2)
        _git(self.repo, "init", "-q")
        _git(self.repo, "add", ".")
        _git(self.repo, "commit", "-q", "-m", "initial")
        self.release = load_release_module("vvfp_build_release_hd_art_build")
        self.release.ROOT = self.repo
        self.release.OUTPUTS = self.repo / "outputs"
        self.release.FILES = ["README.md"]
        self.release.HD_ART_BC3 = False

    def tearDown(self) -> None:
        self._temp.cleanup()

    def _outputs(self) -> list[str]:
        out = self.repo / "outputs"
        return sorted(p.name for p in out.iterdir()) if out.exists() else []

    def test_the_build_makes_the_patcher_zip_and_one_art_zip_a_game(self) -> None:
        self.assertEqual(self.release.main(), 0)
        art1, art4 = (patcher.sharp_picture_hd_art_zip(g, 4) for g in ("vv1", "vv4"))
        self.assertEqual(self._outputs(), sorted([self.release.NAME, self.release.SOURCE_NAME, art1, art4,
                                                  Path(self.release.NAME).stem + ".manifest.json"]))
        with zipfile.ZipFile(self.repo / "outputs" / self.release.NAME) as z:
            self.assertEqual(z.namelist(), ["README.md"])
        with zipfile.ZipFile(self.repo / "outputs" / self.release.SOURCE_NAME) as z:
            self.assertFalse([n for n in z.namelist() if "/assets/hd_art/" in n])
        for game, name in (("vv1", art1), ("vv4", art4)):
            with zipfile.ZipFile(self.repo / "outputs" / name) as z:
                members = sorted(z.namelist())
                self.assertEqual(members, sorted(
                    f"assets/hd_art/{game}/{scale}x/{leaf}" for scale in (2, 4)
                    for leaf in ("listing.json", "Images__p0.png.png", "Images__p1.png.png")))
                self.assertEqual(z.getinfo(f"assets/hd_art/{game}/4x/Images__p0.png.png").compress_type,
                                 zipfile.ZIP_STORED)
        manifest = json.loads((self.repo / "outputs" / (Path(self.release.NAME).stem + ".manifest.json"))
                              .read_text(encoding="utf-8"))
        self.assertEqual([a["file"] for a in manifest["hd_art_archives"]], sorted([art1, art4]))
        for archive in [manifest, manifest["source_archive"], *manifest["hd_art_archives"]]:
            path = self.repo / "outputs" / archive["file"]
            self.assertEqual(archive["size"], path.stat().st_size)
            self.assertEqual(archive["sha256"], hashlib.sha256(path.read_bytes()).hexdigest().upper())

    def test_extracting_an_art_zip_into_the_patcher_folder_makes_it_ready(self) -> None:
        self.assertEqual(self.release.main(), 0)
        patcher_folder = Path(self._temp.name) / "patcher"
        with zipfile.ZipFile(self.repo / "outputs" / self.release.NAME) as z:
            z.extractall(patcher_folder)
        with zipfile.ZipFile(self.repo / "outputs" / patcher.sharp_picture_hd_art_zip("vv4", 4)) as z:
            z.extractall(patcher_folder)
        saved = patcher.SHARP_PICTURE_HD_ART
        patcher.SHARP_PICTURE_HD_ART = patcher_folder / "assets" / "hd_art"
        try:
            self.assertTrue(patcher.sharp_picture_hd_art_ready("vv4", 4))
            self.assertTrue(patcher.sharp_picture_hd_art_ready("vv4", 2))
            self.assertFalse(patcher.sharp_picture_hd_art_ready("vv1", 4))
        finally:
            patcher.SHARP_PICTURE_HD_ART = saved

    def test_a_zip_over_the_limit_fails_the_build_and_leaves_no_zip(self) -> None:
        self.release.RELEASE_ASSET_LIMIT = 300     # the patcher ZIP passes; an art ZIP does not
        with self.assertRaisesRegex(RuntimeError, "a release file must be under 300"):
            self.release.main()
        self.assertEqual(self._outputs(), [])

    def test_a_game_split_by_scale_gets_one_zip_a_scale(self) -> None:
        saved = patcher.SHARP_PICTURE_HD_ART_BY_SCALE
        patcher.SHARP_PICTURE_HD_ART_BY_SCALE = frozenset({"vv4"})
        try:
            zips = self.release.hd_art_zips()
        finally:
            patcher.SHARP_PICTURE_HD_ART_BY_SCALE = saved
        self.assertEqual(sorted(zips), sorted([
            f"Virtual-Villagers-Fun-Patcher-{self.release.VERSION}-HD-Art-Virtual-Villagers-1.zip",
            f"Virtual-Villagers-Fun-Patcher-{self.release.VERSION}-HD-Art-Virtual-Villagers-4-2x.zip",
            f"Virtual-Villagers-Fun-Patcher-{self.release.VERSION}-HD-Art-Virtual-Villagers-4-4x.zip"]))
        for scale in (2, 4):
            files = zips[f"Virtual-Villagers-Fun-Patcher-{self.release.VERSION}-HD-Art-Virtual-Villagers-4-{scale}x.zip"]
            self.assertTrue(files and all(f.startswith(f"assets/hd_art/vv4/{scale}x/") for f in files))


class MissingArtFallbackTests(unittest.TestCase):
    """HD Graphics chosen without its art: the patch goes on with HD off for that game, and says so."""

    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.base = Path(self._temp.name)
        self.art = self.base / "patcher" / "assets" / "hd_art"
        self.art.mkdir(parents=True)
        self.game = self.base / "game"
        (self.game / "Images").mkdir(parents=True)
        for i in range(2):
            (self.game / "Images" / f"p{i}.png").write_bytes(b"game")
        self.saved_art = patcher.SHARP_PICTURE_HD_ART
        self.saved_hd = dict(patcher._sharp_picture_hd)
        patcher.SHARP_PICTURE_HD_ART = self.art
        patcher.clear_patch_warnings()

    def tearDown(self) -> None:
        patcher.SHARP_PICTURE_HD_ART = self.saved_art
        patcher._sharp_picture_hd.clear()
        patcher._sharp_picture_hd.update(self.saved_hd)
        patcher.clear_patch_warnings()
        self._temp.cleanup()

    def _files(self, game: str) -> Path:
        files = self.base / f"out-{game}" / "Virtual Villagers Fun Patcher"
        files.mkdir(parents=True, exist_ok=True)
        return files

    def _patch(self, game: str) -> Path:
        """What the patch writes for the game's picture: the ini (as _write_sharp_picture_choice), then the art."""
        files = self._files(game)
        (files / patcher.SHARP_PICTURE_INI).write_bytes(patcher.sharp_picture_ini_text(game))
        patcher._copy_sharp_picture_hd_art(files, game, self.game)
        return files

    def _disabled_ini(self, game: str) -> bytes:
        return patcher.sharp_picture_ini_text(game, hd=0)

    def test_each_game_and_scale_without_art_patches_with_hd_off_and_says_so(self) -> None:
        for game in GAMES:
            for scale in (2, 4):
                with self.subTest(game=game, scale=scale):
                    patcher.clear_patch_warnings()
                    patcher.set_sharp_picture_hd(scale, game)
                    files = self._files(game)
                    (files / "HD Art" / "2x").mkdir(parents=True, exist_ok=True)   # an older patch's art
                    (files / "HD Art" / "4x").mkdir(parents=True, exist_ok=True)
                    self._patch(game)
                    ini = (files / patcher.SHARP_PICTURE_INI).read_bytes()
                    self.assertNotIn(b"HDScale", ini)
                    self.assertEqual(ini, self._disabled_ini(game))
                    self.assertFalse((files / "HD Art" / "2x").exists())
                    self.assertFalse((files / "HD Art" / "4x").exists())
                    warnings = patcher.patch_warnings()
                    self.assertEqual(len(warnings), 1)
                    self.assertIn(f"HD Graphics {scale}x", warnings[0])
                    self.assertIn("not downloaded", warnings[0])
                    self.assertIn(patcher.sharp_picture_hd_art_zip(game, scale), warnings[0])

    def test_owners_defaults_4x_with_no_art_at_all(self) -> None:
        patcher.set_sharp_picture_hd(patcher.SHARP_PICTURE_HD_OWNERS_DEFAULT)
        self.assertEqual(patcher.SHARP_PICTURE_HD_OWNERS_DEFAULT, 4)
        for game in GAMES:
            self.assertEqual(patcher.sharp_picture_hd(game), 4)
            self.assertEqual(patcher.sharp_picture_hd_in_effect(game), 0)
            files = self._patch(game)
            self.assertEqual((files / patcher.SHARP_PICTURE_INI).read_bytes(), self._disabled_ini(game))
            self.assertFalse((files / "HD Art" / "4x").exists())
        self.assertEqual(len(patcher.patch_warnings()), 5)
        for game, warning in zip(GAMES, patcher.patch_warnings()):
            self.assertIn(patcher.sharp_picture_hd_art_zip(game, 4), warning)

    def test_one_game_downloaded_the_others_not(self) -> None:
        for scale in (2, 4):
            write_art(self.art / "vv3" / f"{scale}x", b"game", scale, pictures=2)
        patcher.set_sharp_picture_hd(4)
        files = self._patch("vv3")
        self.assertIn(b"HDScale=4\r\n", (files / patcher.SHARP_PICTURE_INI).read_bytes())
        self.assertTrue((files / "HD Art" / "4x" / "index.txt").is_file())
        self.assertEqual(patcher.patch_warnings(), [])
        files = self._patch("vv5")
        self.assertNotIn(b"HDScale", (files / patcher.SHARP_PICTURE_INI).read_bytes())
        self.assertEqual(len(patcher.patch_warnings()), 1)

    def test_one_scale_downloaded_the_other_not(self) -> None:
        write_art(self.art / "vv2" / "4x", b"game", 4)
        patcher.set_sharp_picture_hd(4, "vv2")
        self.assertIn(b"HDScale=4\r\n", (self._patch("vv2") / patcher.SHARP_PICTURE_INI).read_bytes())
        patcher.set_sharp_picture_hd(2, "vv2")
        files = self._patch("vv2")
        self.assertEqual((files / patcher.SHARP_PICTURE_INI).read_bytes(), self._disabled_ini("vv2"))
        self.assertFalse((files / "HD Art" / "4x").exists())     # the other scale's art is not left behind
        self.assertIn(patcher.sharp_picture_hd_art_zip("vv2", 2), patcher.patch_warnings()[-1])

    def test_a_damaged_listing_never_fails_the_patch(self) -> None:
        (self.art / "vv1" / "4x").mkdir(parents=True)
        (self.art / "vv1" / "4x" / "listing.json").write_text("{not json", encoding="utf-8")
        patcher.set_sharp_picture_hd(4, "vv1")
        files = self._patch("vv1")
        self.assertEqual((files / patcher.SHARP_PICTURE_INI).read_bytes(), self._disabled_ini("vv1"))
        self.assertFalse((files / "HD Art" / "4x").exists())
        self.assertIn("could not be installed", patcher.patch_warnings()[-1])
        self.assertIn(patcher.sharp_picture_hd_art_zip("vv1", 4), patcher.patch_warnings()[-1])

    def test_hd_disabled_says_nothing(self) -> None:
        patcher.set_sharp_picture_hd(0)
        for game in GAMES:
            self._patch(game)
        self.assertEqual(patcher.patch_warnings(), [])

    def test_the_window_names_the_zip_to_download(self) -> None:
        import vv_fun_patcher_gui as gui
        write_art(self.art / "vv1" / "2x", b"game", 2)
        write_art(self.art / "vv1" / "4x", b"game", 4)
        self.assertEqual(gui.picture_hd_missing_scales("vv1"), [])
        self.assertEqual(gui.picture_hd_missing_text("vv1"), "")
        for game in GAMES[1:]:
            self.assertEqual(gui.picture_hd_missing_scales(game), [2, 4])
            text = gui.picture_hd_missing_text(game)
            self.assertIn(f"\"{patcher.sharp_picture_hd_art_zip(game, 4)}\"", text)
            self.assertIn("release page", text)
            self.assertNotIn("{zip}", text)

    def test_nothing_reaches_for_the_network(self) -> None:
        source = "".join(Path(patcher.__file__).read_text(encoding="utf-8").partition(
            "SHARP_PICTURE_HD_ART_BY_SCALE")[1:])
        section = source[:source.index("def _write_sharp_picture_choice(")]
        for word in ("urllib", "http", "socket", "requests", "urlopen"):
            self.assertNotIn(word, section)


if __name__ == "__main__":
    unittest.main()
