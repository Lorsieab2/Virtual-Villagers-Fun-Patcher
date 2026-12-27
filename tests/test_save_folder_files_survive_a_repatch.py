"""A re-patch keeps every file the save folder feature writes in the patcher's folder.

The copy's choice ("VVFP Save Folder.txt"), the companion's own log ("VVFP Save Folder Log.txt") and the patcher's
record of every switch ("VVFP Save Folder Switch Log.txt") are the player's: everything must be logged, and a log
that a re-patch dropped would lose the history of where the copy's saves have been.  They are carried over by
"Replace the whole copied folder" (apply_patch with overwrite=True) like any other file the patcher does not own,
whether the new build ships the save folder companion or not.
"""
from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import patcher_files  # noqa: E402
import vv_fun_patcher as vfp  # noqa: E402
import vv_save_folder  # noqa: E402

STOCK_VV1 = ROOT / "research" / "stock-executables" / "Virtual Villagers - A New Home.exe"
# A companion-only VV1 patch: the build ships a companion, so it ships the save folder companion too.
COMPANION_PATCH = "vv1_number_keys"
SAVE_FOLDER_FILES = {
    vv_save_folder.CHOICE_FILE: "C:\\Saves Somewhere\n",
    vv_save_folder.LOG_FILE: "2026-12-12 10:00:00  the folder could not be used\n",
    vv_save_folder.SWITCH_LOG: "2026-12-12 10:00:00  switched from Documents to C:\\Saves Somewhere\n",
}


@unittest.skipUnless(STOCK_VV1.is_file(), "stock VV1 executable not present")
class SaveFolderFilesSurviveARepatchTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.base, True)
        game = self.base / "game"
        game.mkdir()
        self.source = game / STOCK_VV1.name
        shutil.copy2(STOCK_VV1, self.source)
        self.addCleanup(vfp.set_save_folder_choice, vfp.save_folder_choice())
        vfp.set_save_folder_choice(None)

    def _apply(self, root: Path, patch_ids, overwrite: bool) -> Path:
        output, _ = vfp.apply_patch(
            self.source,
            patch_mode="stock",
            overwrite=overwrite,
            fun_patch_ids=list(patch_ids),
            output_root=root,
        )
        return output.parent

    def _check(self, second_patch_ids) -> None:
        out = self.base / "out"
        folder = self._apply(out, (COMPANION_PATCH,), overwrite=False)
        patcher_folder = folder / patcher_files.PATCHER_FILES_FOLDER
        patcher_folder.mkdir(exist_ok=True)
        for name, text in SAVE_FOLDER_FILES.items():
            (patcher_folder / name).write_text(text, encoding="utf-8")
        folder = self._apply(out, second_patch_ids, overwrite=True)
        for name, text in SAVE_FOLDER_FILES.items():
            with self.subTest(file=name):
                path = folder / patcher_files.PATCHER_FILES_FOLDER / name
                self.assertTrue(path.is_file(), f"a re-patch dropped {name}")
                self.assertEqual(path.read_text(encoding="utf-8"), text)

    def test_a_repatch_with_the_same_patches_keeps_them(self):
        self._check((COMPANION_PATCH,))

    def test_a_repatch_with_no_companion_keeps_them(self):
        self._check(())


if __name__ == "__main__":
    unittest.main()
