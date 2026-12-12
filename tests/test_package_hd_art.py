"""src/package_hd_art.py: BC3 copies made from the committed PNGs, and the patch-time install (only pictures whose
game file is the one the art was made from; index.txt for the DLL)."""
from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from PIL import Image  # noqa: E402

import package_hd_art  # noqa: E402

try:   # the BC3 encoder's (the build PC has it; CI does not)
    import numpy  # noqa: F401
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class PackageHdArtTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        base = Path(self._tmp.name)
        self.art, self.game, self.dest = base / "art", base / "game", base / "dest"
        (self.game / "Images").mkdir(parents=True)
        self.art.mkdir()
        pictures = []
        for name, size, kind in (("bg.png", 512, "whole"), ("face.png", 16, "whole"), ("gone.png", 16, "whole"),
                                 ("modded.png", 16, "whole")):
            source = f"Images/{name}"
            original = b"original " + name.encode()
            if name != "gone.png":
                (self.game / "Images" / name).write_bytes(b"a mod's picture" if name == "modded.png" else original)
            file = source.replace("/", "__") + ".png"
            Image.frombytes("RGBA", (size * 2, size * 2), os.urandom(size * size * 16)).save(self.art / file)
            pictures.append({"file": file, "source": source, "source_sha256": _sha(original), "scale": 2,
                             "kind": kind, "logical_w": size, "logical_h": size, "texture_w": size * 2,
                             "texture_h": size * 2, "gutter": 0, "cell_w": size, "cell_h": size, "cols": 1, "rows": 1,
                             "png_sha256": _sha((self.art / file).read_bytes())})
        listing = {"format": package_hd_art.FORMAT, "version": 1, "game": "vv1", "scale": 2, "pictures": pictures}
        (self.art / "listing.json").write_text(json.dumps(listing), encoding="utf-8")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    @unittest.skipUnless(HAS_NUMPY, "the BC3 encoder needs numpy")
    def test_bc3_made_once_and_records_its_png(self) -> None:
        self.assertEqual(package_hd_art.make_bc3(self.art)["made"], 1)
        dds = self.art / "bc3" / "Images__bg.png.dds"
        listing = package_hd_art.read_listing(self.art)
        self.assertEqual(package_hd_art.dds_png_sha256(dds), listing["pictures"][0]["png_sha256"])
        self.assertEqual(dds.stat().st_size, 128 + (1024 // 4) ** 2 * 16)
        self.assertEqual(package_hd_art.make_bc3(self.art), {"made": 0, "kept": 1, "worst_mean_error": 0.0})
        shipped = {p.relative_to(self.art).as_posix() for p in package_hd_art.shipped_files(self.art)}
        self.assertEqual(shipped, {"listing.json", "bc3/Images__bg.png.dds", "Images__bg.png.png", "Images__face.png.png",
                                   "Images__gone.png.png", "Images__modded.png.png"})

    @unittest.skipUnless(HAS_NUMPY, "the BC3 encoder needs numpy")
    def test_install_keeps_only_matching_pictures(self) -> None:
        package_hd_art.make_bc3(self.art)
        (self.dest).mkdir()
        (self.dest / "stale.png").write_bytes(b"old")
        result = package_hd_art.install(self.art, self.game, self.dest)
        self.assertEqual(result["pictures"], 2)
        self.assertEqual(sorted(result["left_out"]), ["Images/gone.png", "Images/modded.png"])
        self.assertEqual(sorted(p.name for p in self.dest.iterdir()),
                         ["Images__bg.png.dds", "Images__face.png.png", "index.txt", "listing.json"])
        lines = (self.dest / "index.txt").read_text(encoding="ascii").splitlines()
        fnv = f"{package_hd_art.fnv1a32(b'original bg.png'):08X}"
        self.assertEqual(lines[0].split("\t"), ["P", "bg.png", "Images__bg.png.dds", "0", "512", "512", "1024", "1024",
                                                "512", "512", "1", "1", "0", fnv])
        self.assertEqual(lines[1].split("\t")[:3], ["P", "face.png", "Images__face.png.png"])

    def test_install_without_bc3_uses_the_png_and_refuses_a_changed_png(self) -> None:
        (self.art / "Images__face.png.png").write_bytes(b"not the art")
        result = package_hd_art.install(self.art, self.game, self.dest)
        self.assertIn("Images/face.png", result["left_out"])
        self.assertTrue((self.dest / "Images__bg.png.png").is_file())


if __name__ == "__main__":
    unittest.main()
