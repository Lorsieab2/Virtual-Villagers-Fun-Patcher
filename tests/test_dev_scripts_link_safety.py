"""Links in the folders four dev and build scripts walk (src/vv_long_paths.py; the walker audit's dev-script items).

Path.rglob and shutil.copytree enter a Windows junction (Python 3.13 too), so:
- scripts/skin_tone_sheets.py publish_edits deleted every .png under assets/skin_tones/owner_edits/<game>, behind
  a junction too: files outside the repository.  It now walks with lp.walk, deletes and writes nothing through a
  link, and refuses when the folder it writes in, a file it writes or a picture under the game's folder is a link
  (lp.walk passes a linked picture by, which would leave it for the save to write through).  Real edits publish
  exactly as before.
- scripts/package_vv4_time_warp_only_game_folder.py copied into an existing destination (writing through any junction
  there) and copied a linked source in.  It now takes only a new or empty destination that is not a link, from a
  source that holds no link.
- scripts/food_tech_additions.py collection_files (the files it rewrites) and scripts/build_release.py's list of the
  event collection's files (the files a release ships) walk with lp.walk: nothing behind a junction, and the same
  result as before on a tree without one.

The junctions are real (mklink /J, which needs no administrator rights); a test skips when one cannot be made.  Each
is removed by itself (os.rmdir on the link) before its temporary folder is.  A file symbolic link needs a privilege
most accounts lack, so one test makes a real one (skipped when it cannot) and another reports chosen files as links.
Every folder is a temporary one.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

import food_tech_additions as food_tech  # noqa: E402
import package_vv4_time_warp_only_game_folder as package_vv4  # noqa: E402
import vv_long_paths as lp  # noqa: E402

try:
    import numpy as np
    from PIL import Image

    import skin_tone_sheets as sheets

    HAVE_SKIN = True
except ImportError:  # pragma: no cover - the skin tool needs numpy, scipy and Pillow, which the patcher does not
    HAVE_SKIN = False

WINDOWS = sys.platform == "win32"


def write(path: Path, data: bytes = b"data") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def tree(folder: Path) -> dict[str, bytes]:
    """Every file under `folder` (no link entered): {relative path: bytes}."""
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in lp.walk(folder)}


class LinkFolder(unittest.TestCase):
    """A temporary folder (under TEMP) and the junctions made in it, each removed by itself first."""

    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)

    def junction(self, link: Path, target: Path) -> Path:
        if not WINDOWS:
            self.skipTest("junctions are a Windows feature")
        link.parent.mkdir(parents=True, exist_ok=True)
        made = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], capture_output=True, text=True)
        if made.returncode != 0 or not os.path.lexists(link):
            self.skipTest(f"a junction could not be made here ({(made.stderr or made.stdout).strip()})")
        self.addCleanup(self._remove_link, link)
        return link

    @staticmethod
    def _remove_link(link: Path) -> None:
        # The link itself, never what it points to (never rmtree through it).
        if os.path.lexists(link):
            os.rmdir(link)

    def outside(self, name: str = "Outside") -> Path:
        """A folder outside the walked one, holding pictures and data no walk may reach."""
        folder = self.tmp / name
        write(folder / "secret.png", b"outside picture")
        write(folder / "deeper" / "also.png", b"outside picture 2")
        write(folder / "event.json", json.dumps({"collection": {"id": "outside-event"}}).encode())
        return folder


@unittest.skipUnless(HAVE_SKIN, "numpy, scipy or Pillow is missing")
class PublishEdits(LinkFolder):
    """publish_edits: the owner's edits are published and the old pictures deleted, never through a link."""

    def setUp(self) -> None:
        super().setUp()
        patch = mock.patch.object(sheets, "SHIPPED_EDITS", self.tmp / "no shipped edits")
        patch.start()
        self.addCleanup(patch.stop)

    def twin(self, name: str) -> tuple[Path, Path, Path]:
        """A made-up game of one sheet, the owner's edits of it, and an earlier publish: (images, edits, out)."""
        base = self.tmp / name
        images, edits, out = base / "Images", base / "edits", base / "owner_edits"
        art = np.zeros((25, 600, 4), np.uint8)
        art[5:12, 150:158] = (240, 190, 140, 255)              # the held baby's face
        art[12:20, 125:150] = (220, 230, 250, 255)             # its blanket
        images.mkdir(parents=True)
        Image.fromarray(art).save(images / "carrying.png")
        painted = np.zeros((25, 600, 4), np.uint8)
        painted[7, 152] = painted[15, 130] = (255, 255, 255, 255)
        (edits / "carrying").mkdir(parents=True)
        Image.fromarray(painted).save(edits / "carrying" / "skin_03.png")
        # The earlier publish: an old tone and a sheet no longer edited go; other files and games stay.
        write(out / "vv1" / "carrying" / "skin_05.png", b"old tone 5")
        write(out / "vv1" / "carrying" / "skin_03.png", b"old tone 3")
        write(out / "vv1" / "gone" / "mask.png", b"old mask")
        write(out / "vv1" / "notes.txt", b"kept")
        write(out / "vv2" / "carrying" / "skin_01.png", b"another game")
        return images, edits, out

    def publish(self, images: Path, edits: Path, out: Path) -> list[str]:
        return sheets.publish_edits(sheets.Art("vv1", images, edits, shipped=False), edits, out)

    def test_a_junction_under_the_game_folder_is_left_alone_and_the_rest_publishes_as_before(self):
        outside = self.outside()
        before = tree(outside)
        plain = self.twin("plain")
        linked = self.twin("linked")
        self.junction(linked[2] / "vv1" / "linked edits", outside)
        written = self.publish(*linked)
        self.assertEqual(tree(outside), before, "nothing outside the folder is deleted or written")
        self.assertEqual(written, self.publish(*plain))
        self.assertEqual(written, ["vv1/carrying/skin_03.png"])
        self.assertTrue(os.path.lexists(linked[2] / "vv1" / "linked edits"), "the link itself is left too")
        self.assertEqual(tree(linked[2]), tree(plain[2]), "deleted, written and pinned exactly as without the link")
        self.assertEqual(sorted(tree(plain[2])), ["manifest.json", "vv1/carrying/skin_03.png", "vv1/notes.txt",
                                                  "vv2/carrying/skin_01.png"])
        pins = json.loads((linked[2] / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(pins), ["vv1/carrying/skin_03.png", "vv2/carrying/skin_01.png"])

    def test_a_linked_game_folder_is_refused_and_nothing_changes(self):
        outside = self.outside()
        before = tree(outside)
        images, edits, out = self.twin("linked")
        lp.rmtree(out / "vv1")
        self.junction(out / "vv1", outside)
        with self.assertRaisesRegex(SystemExit, "is a link"):
            self.publish(images, edits, out)
        self.assertEqual(tree(outside), before)
        self.assertFalse((out / "manifest.json").exists())

    def test_a_linked_sheet_folder_is_refused_and_nothing_changes(self):
        outside = self.outside()
        before = tree(outside)
        images, edits, out = self.twin("linked")
        lp.rmtree(out / "vv1" / "carrying")
        self.junction(out / "vv1" / "carrying", outside)
        earlier = tree(out)
        with self.assertRaisesRegex(SystemExit, "carrying is a link"):
            self.publish(images, edits, out)
        self.assertEqual(tree(outside), before)
        self.assertEqual(tree(out), earlier, "not even the old pictures are deleted")

    @staticmethod
    def reported_as_links(*paths: Path):
        """lp.is_link reporting each of `paths` as a link too, whether asked of a path or of a listed DirEntry (a file
        symbolic link needs a privilege most accounts lack)."""
        real = lp.is_link
        links = {os.path.normcase(os.path.abspath(path)) for path in paths}

        def reported(item) -> bool:
            return os.path.normcase(os.path.abspath(lp.plain(os.fspath(item)))) in links or real(item)

        return mock.patch.object(lp, "is_link", reported)

    def test_a_picture_symlink_is_refused_and_nothing_changes(self):
        # A real file symbolic link: lp.walk passes it by, so without the check the save wrote through it.
        images, edits, out = self.twin("linked")
        outside = write(self.tmp / "Outside" / "target.png", b"outside picture")
        picture = out / "vv1" / "carrying" / "skin_03.png"
        picture.unlink()
        try:
            os.symlink(outside, picture)
        except OSError as exc:
            self.skipTest(f"a file symbolic link could not be made here ({exc})")
        earlier = tree(out)
        with self.assertRaises(SystemExit) as refused:
            self.publish(images, edits, out)
        self.assertIn(f"{picture} is a link", str(refused.exception))
        self.assertEqual(outside.read_bytes(), b"outside picture", "nothing is written through it")
        self.assertTrue(lp.is_link(picture), "the link itself is left")
        self.assertEqual(tree(out), earlier, "nothing is deleted or written")
        self.assertFalse((out / "manifest.json").exists())

    def test_an_output_reported_as_a_link_is_refused_before_any_delete_or_write(self):
        # Each chosen output reported as a link: a picture it writes, an old picture it deletes, one under a sheet no
        # longer edited, manifest.json, or two at once.  The picture it writes is a hard link to a file outside, so a
        # save through it changes that file.
        for chosen in (["vv1/carrying/skin_03.png"], ["vv1/carrying/skin_05.png"], ["vv1/gone/mask.png"],
                       ["manifest.json"], ["vv1/carrying/skin_03.png", "manifest.json"]):
            with self.subTest(chosen=chosen):
                name = " ".join(chosen).replace("/", " ")
                images, edits, out = self.twin(f"reported {name}")
                write(out / "manifest.json", b"earlier manifest")
                outside = write(self.tmp / f"Outside {name}" / "target.png", b"outside picture")
                picture = out / "vv1" / "carrying" / "skin_03.png"
                picture.unlink()
                try:
                    os.link(outside, picture)
                except OSError:
                    write(picture, b"outside picture")   # no hard link here: the picture itself shows any write
                earlier = tree(out)
                with self.reported_as_links(*(out / link for link in chosen)):
                    with self.assertRaises(SystemExit) as refused:
                        self.publish(images, edits, out)
                for link in chosen:
                    self.assertIn(str(out / link), str(refused.exception))
                self.assertIn("is a link" if len(chosen) == 1 else "are links", str(refused.exception))
                self.assertEqual(outside.read_bytes(), b"outside picture", "nothing is written through it")
                self.assertEqual(tree(out), earlier, "nothing is deleted or written")

    def test_write_manifest_refuses_a_linked_manifest(self):
        out = self.tmp / "owner_edits"
        write(out / "vv1" / "carrying" / "skin_03.png", b"picture")
        write(out / "manifest.json", b"earlier manifest")
        with self.reported_as_links(out / "manifest.json"):
            with self.assertRaisesRegex(SystemExit, "manifest.json is a link"):
                sheets.write_manifest(out)
        self.assertEqual((out / "manifest.json").read_bytes(), b"earlier manifest")


class PackageVV4(LinkFolder):
    """package_vv4_time_warp_only_game_folder: a new or empty destination, never a link; a source with no link."""

    def setUp(self) -> None:
        super().setUp()
        repo = self.tmp / "repo"
        candidate = repo / "outputs" / "candidate"
        exe = write(candidate / package_vv4.EXE_NAME, b"candidate exe")
        write(candidate / "vv4-time-warp-only-candidate.json", b"{}")
        write(repo / "docs" / "vv4-time-warp-only-candidate.md", b"notes")
        companion = write(repo / "data" / "candidates" / "companion.dll", b"companion")
        self.source = repo / "outputs" / "staging"
        for name in package_vv4.ROOT_FILES:
            write(self.source / name, name.encode())
        for name in package_vv4.ASSET_DIRS:
            write(self.source / name / "one.png", b"one")
            write(self.source / name / "deeper" / "two.png", b"two")
        values = {"ROOT": repo, "CANDIDATE": candidate, "DEPENDENCY_SOURCE": self.source, "COMPANION": companion,
                  "EXPECTED_EXE_SHA256": hashlib.sha256(exe.read_bytes()).hexdigest().upper(),
                  "EXPECTED_COMPANION_SHA256": hashlib.sha256(companion.read_bytes()).hexdigest().upper()}
        for name, value in values.items():
            patch = mock.patch.object(package_vv4, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.packaged = sorted([package_vv4.EXE_NAME, "vv4-time-warp-only-candidate.json",
                                "vv4-time-warp-only-candidate.md", package_vv4.COMPANION_NAME,
                                *package_vv4.ROOT_FILES,
                                *(f"{name}/{leaf}" for name in package_vv4.ASSET_DIRS
                                  for leaf in ("deeper/two.png", "one.png"))])

    def test_a_new_or_empty_destination_is_packaged(self):
        for destination in (self.tmp / "new" / "package", self.tmp / "empty"):
            with self.subTest(destination=destination.name):
                if destination.name == "empty":
                    destination.mkdir()
                manifest = package_vv4.package(destination)
                self.assertEqual(manifest["files"], self.packaged)
                self.assertEqual(sorted(tree(destination)),
                                 sorted(self.packaged + ["package-manifest.json", "SHA256SUMS.txt", "README.txt"]))

    def test_a_destination_with_anything_in_it_is_refused(self):
        destination = write(self.tmp / "used" / "kept.txt", b"kept").parent
        with self.assertRaisesRegex(ValueError, "must be an empty folder"):
            package_vv4.package(destination)
        self.assertEqual(tree(destination), {"kept.txt": b"kept"})

    def test_a_linked_destination_is_refused(self):
        target = self.tmp / "Outside"
        target.mkdir()
        destination = self.junction(self.tmp / "package", target)
        with self.assertRaisesRegex(ValueError, "destination is a link"):
            package_vv4.package(destination)
        self.assertEqual(list(target.iterdir()), [], "nothing is written through it")

    def test_a_source_holding_a_link_is_refused_and_names_it(self):
        outside = self.outside()
        link = self.junction(self.source / "Images" / "deeper" / "linked", outside)
        destination = self.tmp / "package"
        with self.assertRaises(ValueError) as refused:
            package_vv4.package(destination)
        self.assertIn("source holds a link", str(refused.exception))
        self.assertIn(str(link), str(refused.exception))
        self.assertFalse(destination.exists(), "nothing is copied")


class FoodTechCollectionFiles(LinkFolder):
    """food_tech_additions.collection_files: the collection files it rewrites, none behind a link."""

    def collection(self, name: str) -> Path:
        folder = self.tmp / name
        for relative, eid in (("a.json", "e1"), ("sub/b.json", "e2"), ("sub/deeper/c.json", "e3"),
                              ("manifest.json", "skipped"), ("shared_pools.json", "skipped")):
            write(folder / relative, json.dumps({"collection": {"id": eid}}).encode())
        write(folder / "sub" / "no id.json", b"{}")
        return folder

    def files(self, folder: Path) -> dict[str, str]:
        with mock.patch.object(food_tech, "COLLECTION_DIR", folder):
            return {eid: path.relative_to(folder).as_posix() for eid, path in food_tech.collection_files().items()}

    def test_a_junction_is_not_entered(self):
        linked = self.collection("linked")
        self.junction(linked / "sub" / "linked", self.outside())
        self.assertEqual(self.files(linked), {"e1": "a.json", "e2": "sub/b.json", "e3": "sub/deeper/c.json"})

    def test_the_same_files_as_rglob_on_a_tree_without_links(self):
        plain = self.collection("plain")
        expected = {}
        for path in sorted(plain.rglob("*.json")):
            if path.name not in ("manifest.json", "shared_pools.json"):
                eid = (json.loads(path.read_text(encoding="utf-8")).get("collection") or {}).get("id")
                if eid:
                    expected[eid] = path.relative_to(plain).as_posix()
        self.assertEqual(list(self.files(plain).items()), list(expected.items()))


class ReleaseEventCollectionFiles(LinkFolder):
    """build_release: the event collection's files a release ships, none behind a link."""

    @classmethod
    def setUpClass(cls) -> None:
        spec = importlib.util.spec_from_file_location("vvfp_build_release_links", ROOT / "scripts" / "build_release.py")
        cls.release = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.release)

    def collection(self, name: str) -> Path:
        root = self.tmp / name
        folder = root / "assets" / "event_collection"
        for relative in ("credits.txt", "vv1/manifest.txt", "vv1/events/e1.bin", "vv5/Events/E2.bin"):
            write(folder / relative)
        (folder / "empty").mkdir()
        return folder

    def listed(self, folder: Path) -> list[str]:
        with mock.patch.object(self.release, "ROOT", folder.parents[1]):
            return self.release._files_under(folder)

    def test_a_junction_is_not_entered(self):
        linked = self.collection("linked")
        self.junction(linked / "vv1" / "linked", self.outside())
        self.assertEqual(self.listed(linked), self.listed(self.collection("plain")))

    def test_the_same_list_as_rglob_on_a_tree_without_links(self):
        plain = self.collection("plain")
        expected = sorted(path.relative_to(plain.parents[1]).as_posix() for path in plain.rglob("*") if path.is_file())
        self.assertEqual(self.listed(plain), expected)
        self.assertEqual(len(expected), 4)


if __name__ == "__main__":
    unittest.main()
