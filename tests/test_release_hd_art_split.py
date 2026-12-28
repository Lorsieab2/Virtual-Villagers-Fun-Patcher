"""The release's HD art is in the patcher's own ZIP, packed to fit in one release file (GitHub refuses 2 GiB or more).

- scripts/build_release.py: the ZIP holds the packed art of every game and scale at the patcher folder's own paths, and
  is refused at 2,000,000,000 bytes or more.
- src/vv_fun_patcher.py: the packed art installs the same pictures; HD Graphics chosen with art missing (any game,
  either scale, Owner's Defaults' 4x included) never fails a patch: "Sharp Picture.ini" is the one written with HD
  Disabled (the game's own picture, with the AI 4K Filter as set) and the patch's warnings say what to do.  Nothing
  reaches for the network.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile
import zlib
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


def png(width: int, height: int, seed: int) -> bytes:
    """A small 8-bit RGBA PNG."""
    lines = b"".join(b"\0" + bytes((seed * 37 + x * 5 + y * 11) % 256 for x in range(width * 4)) for y in range(height))
    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">II", width, height) + b"\x08\x06\0\0\0")
            + chunk(b"IDAT", zlib.compress(lines)) + chunk(b"IEND", b""))


def write_art(folder: Path, game_file: bytes, scale: int, pictures: int = 1) -> None:
    """A small art folder: listing.json and its PNGs (grid sheets: never BC3)."""
    folder.mkdir(parents=True, exist_ok=True)
    entries = []
    for i in range(pictures):
        data = png(8 * scale, 8 * scale, i)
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


class CommittedArtTests(unittest.TestCase):
    def test_every_game_and_scale_has_art_to_pack(self) -> None:
        release = load_release_module()
        self.assertEqual([f"{a.parent.name}/{a.name}" for a in release.hd_art_folders()],
                         [f"{game}/{scale}x" for game in GAMES for scale in (2, 4)])

    def test_the_build_list_names_no_art_itself(self) -> None:
        release = load_release_module()
        release._assert_no_hd_art(release.FILES)
        with self.assertRaisesRegex(RuntimeError, "must not name HD art"):
            release._assert_no_hd_art(["README.md", "assets/hd_art/vv1/4x/listing.json"])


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
        (self.repo / ".gitignore").write_text("outputs/\n", encoding="utf-8")
        _git(self.repo, "add", ".")
        _git(self.repo, "commit", "-q", "-m", "ignore outputs")

    def tearDown(self) -> None:
        self._temp.cleanup()

    def _outputs(self) -> list[str]:
        out = self.repo / "outputs"
        return sorted(p.name for p in out.iterdir() if p.is_file()) if out.exists() else []

    def test_the_patcher_zip_holds_every_games_packed_art(self) -> None:
        self.assertEqual(self.release.main(), 0)
        self.assertEqual(self._outputs(), sorted([self.release.NAME, self.release.SOURCE_NAME,
                                                  Path(self.release.NAME).stem + ".manifest.json"]))
        with zipfile.ZipFile(self.repo / "outputs" / self.release.NAME) as z:
            self.assertEqual(sorted(z.namelist()), sorted(["README.md"] + [
                f"assets/hd_art/{game}/{scale}x/{leaf}" for game in ("vv1", "vv4") for scale in (2, 4)
                for leaf in ("listing.json", "Images__p0.png.png.xz", "Images__p1.png.png.xz")]))
            self.assertEqual(z.getinfo("assets/hd_art/vv1/4x/Images__p0.png.png.xz").compress_type, zipfile.ZIP_STORED)
            members = z.namelist()
        with zipfile.ZipFile(self.repo / "outputs" / self.release.SOURCE_NAME) as z:
            self.assertFalse([n for n in z.namelist() if "/assets/hd_art/" in n])
        manifest = json.loads((self.repo / "outputs" / (Path(self.release.NAME).stem + ".manifest.json"))
                              .read_text(encoding="utf-8"))
        self.assertEqual(manifest["entries"], members)
        for archive in (manifest, manifest["source_archive"]):
            path = self.repo / "outputs" / archive["file"]
            self.assertEqual(archive["size"], path.stat().st_size)
            self.assertEqual(archive["sha256"], hashlib.sha256(path.read_bytes()).hexdigest().upper())

    def test_the_extracted_zip_has_its_art_and_installs_it(self) -> None:
        self.assertEqual(self.release.main(), 0)
        folder = Path(self._temp.name) / "patcher"
        with zipfile.ZipFile(self.repo / "outputs" / self.release.NAME) as z:
            z.extractall(folder)
        saved = patcher.SHARP_PICTURE_HD_ART
        patcher.SHARP_PICTURE_HD_ART = folder / "assets" / "hd_art"
        try:
            for game in GAMES:
                for scale in (2, 4):
                    self.assertEqual(patcher.sharp_picture_hd_art_ready(game, scale), game in ("vv1", "vv4"))
        finally:
            patcher.SHARP_PICTURE_HD_ART = saved
        game = Path(self._temp.name) / "game"
        (game / "Images").mkdir(parents=True)
        for i in range(2):
            (game / "Images" / f"p{i}.png").write_bytes(b"game")
        done = package_hd_art.install(folder / "assets" / "hd_art" / "vv4" / "4x", game, Path(self._temp.name) / "hd")
        self.assertEqual((done["pictures"], done["damaged"]), (2, []))

    def test_a_zip_over_the_limit_fails_the_build_and_leaves_no_zip(self) -> None:
        self.release.RELEASE_ASSET_LIMIT = 300
        with self.assertRaisesRegex(RuntimeError, "a release file must be under 300"):
            self.release.main()
        self.assertEqual(self._outputs(), [])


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
                    self.assertIn("is missing from this copy of the patcher", warnings[0])
                    self.assertIn(f"assets\\hd_art\\{game}\\{scale}x", warnings[0])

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
            self.assertIn(f"assets\\hd_art\\{game}\\4x", warning)

    def test_one_games_art_there_the_others_not(self) -> None:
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

    def test_one_scale_there_the_other_not(self) -> None:
        write_art(self.art / "vv2" / "4x", b"game", 4)
        patcher.set_sharp_picture_hd(4, "vv2")
        self.assertIn(b"HDScale=4\r\n", (self._patch("vv2") / patcher.SHARP_PICTURE_INI).read_bytes())
        patcher.set_sharp_picture_hd(2, "vv2")
        files = self._patch("vv2")
        self.assertEqual((files / patcher.SHARP_PICTURE_INI).read_bytes(), self._disabled_ini("vv2"))
        self.assertFalse((files / "HD Art" / "4x").exists())     # the other scale's art is not left behind
        self.assertIn("assets\\hd_art\\vv2\\2x", patcher.patch_warnings()[-1])

    def test_a_damaged_listing_never_fails_the_patch(self) -> None:
        (self.art / "vv1" / "4x").mkdir(parents=True)
        (self.art / "vv1" / "4x" / "listing.json").write_text("{not json", encoding="utf-8")
        patcher.set_sharp_picture_hd(4, "vv1")
        files = self._patch("vv1")
        self.assertEqual((files / patcher.SHARP_PICTURE_INI).read_bytes(), self._disabled_ini("vv1"))
        self.assertFalse((files / "HD Art" / "4x").exists())
        self.assertIn("could not be installed", patcher.patch_warnings()[-1])
        self.assertIn("extract the patcher's whole ZIP again", patcher.patch_warnings()[-1])

    def test_missing_pictures_are_counted_in_a_warning(self) -> None:
        write_art(self.art / "vv1" / "4x", b"game", 4, pictures=2)
        (self.art / "vv1" / "4x" / "Images__p1.png.png").unlink()
        patcher.set_sharp_picture_hd(4, "vv1")
        files = self._patch("vv1")
        self.assertIn(b"HDScale=4", (files / patcher.SHARP_PICTURE_INI).read_bytes())
        self.assertEqual(len(patcher.patch_warnings()), 1)
        self.assertIn("1 of the HD pictures are missing or damaged", patcher.patch_warnings()[0])

    def test_hd_disabled_says_nothing(self) -> None:
        patcher.set_sharp_picture_hd(0)
        for game in GAMES:
            self._patch(game)
        self.assertEqual(patcher.patch_warnings(), [])

    def test_the_window_says_what_to_do(self) -> None:
        import vv_fun_patcher_gui as gui
        write_art(self.art / "vv1" / "2x", b"game", 2)
        write_art(self.art / "vv1" / "4x", b"game", 4)
        self.assertEqual(gui.picture_hd_missing_scales("vv1"), [])
        self.assertEqual(gui.picture_hd_missing_text("vv1"), "")
        for game in GAMES[1:]:
            self.assertEqual(gui.picture_hd_missing_scales(game), [2, 4])
            text = gui.picture_hd_missing_text(game)
            self.assertIn(f"\"assets\\hd_art\\{game}\"", text)
            self.assertIn("extract the whole ZIP again", text)
            self.assertNotIn("{", text)

    def test_nothing_reaches_for_the_network(self) -> None:
        source = "".join(Path(patcher.__file__).read_text(encoding="utf-8").partition(
            "SHARP_PICTURE_HD_ART_TITLES")[1:])
        section = source[:source.index("def _write_sharp_picture_choice(")]
        for word in ("urllib", "http", "socket", "requests", "urlopen"):
            self.assertNotIn(word, section)


if __name__ == "__main__":
    unittest.main()
