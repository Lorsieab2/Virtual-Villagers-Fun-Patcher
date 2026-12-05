"""Pictures reach Tk as bytes, never through Tk's own file reader.

Tk's `image create photo -file` now and then failed on Windows with an empty TclError on a file that was there and
whole (the Virtual Families patchers' Family Tree editor test failed about one run in eight from it). Every picture
load in the patcher goes through vv_tree_editor_tools.load_photo, which reads the bytes in Python."""
import re
import sys
import tkinter as tk
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import vv_tree_editor_tools  # noqa: E402

FILE_LOAD = re.compile(r"PhotoImage\([^)]*\bfile\s*=")


class PhotoLoadsAsData(unittest.TestCase):
    def test_no_tk_file_reads_left_in_src(self):
        found = [f"{p.name}:{n}" for p in sorted((ROOT / "src").glob("*.py"))
                 for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1) if FILE_LOAD.search(line)]
        self.assertEqual(found, [], "use vv_tree_editor_tools.load_photo, not PhotoImage(file=...)")

    def test_load_photo_reads_a_picture_and_reports_a_missing_one(self):
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"no display: {exc}")
        try:
            root.withdraw()
            photo = vv_tree_editor_tools.load_photo(root, ROOT / "assets" / "Island.png")
            self.assertGreater(photo.width(), 0)
            self.assertGreater(photo.height(), 0)
            with self.assertRaises(tk.TclError):
                vv_tree_editor_tools.load_photo(root, ROOT / "assets" / "no such picture.png")
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
