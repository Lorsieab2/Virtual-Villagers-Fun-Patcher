"""Skin Tones makes its sheets with no extra package (Codex, PR #900): players install plain Python ("No extra packages",
README), so vv_skin_tone_art reads and writes PNG with the patcher's own pure-Python code (vv_picture_image), never
Pillow.  Here Pillow is blocked while a made-up game folder's sheets are toned."""
from __future__ import annotations

import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SCRIPT = textwrap.dedent(r"""
    import sys
    sys.modules["PIL"] = None                     # as on a player's plain Python: any Pillow import fails
    sys.path.insert(0, sys.argv[1])
    from pathlib import Path
    import vv_picture_image as pi
    import vv_skin_tone_art as art
    images, out = Path(sys.argv[2]), Path(sys.argv[3])
    for name in ("male_heads00.png", "female_heads00.png"):
        sheet = pi.Image(320, 1950)
        for i in range(0, len(sheet.data), 4):
            x, y = (i // 4) % 320, (i // 4) // 320
            if 10 <= x % 40 < 30 and 10 <= y % 65 < 55:
                sheet.data[i:i + 4] = bytes((215, 160, 118, 255))
        (images / name).write_bytes(sheet.to_png())
    written = art.write_tone_sheets(5, images, out, edits=[], tones=[3, 10], names=["male_heads00.png"])
    print(len(written))
    made = art.read_rgba(out / written[-1])
    print(made[0], made[1], made[2][10 * 320 + 15] != (215, 160, 118, 255))
""")


class NoPillow(unittest.TestCase):
    def test_tone_sheets_are_made_without_pillow(self):
        with tempfile.TemporaryDirectory() as tmp:
            images, out = Path(tmp) / "Images", Path(tmp) / "out"
            images.mkdir()
            done = subprocess.run([sys.executable, "-I", "-c", SCRIPT, str(ROOT / "src"), str(images), str(out)],
                                  capture_output=True, text=True, timeout=600)
            self.assertEqual(done.returncode, 0, done.stderr)
            lines = done.stdout.split()
            self.assertEqual(lines[0], "2", "one sheet in two tones")
            self.assertEqual(lines[1:], ["320", "1950", "True"], "the right size, and the skin was toned")

    def test_the_shipped_skin_tone_code_never_imports_pillow(self):
        for name in ("vv_skin_tone_art.py", "vv_skin_tones.py"):
            text = (ROOT / "src" / name).read_text(encoding="utf-8")
            self.assertNotIn("from PIL", text, name)
            self.assertNotIn("import PIL", text, name)


if __name__ == "__main__":
    unittest.main()
