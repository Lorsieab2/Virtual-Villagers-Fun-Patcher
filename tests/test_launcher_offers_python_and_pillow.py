"""The launcher .bat finds a Python that works, and offers to install Python or Pillow when missing -- only on a Yes.

Every run is of a copy of the .bat in a temporary folder, with a stand-in for the patcher's window, for winget and for
pip, so nothing is installed and no window opens."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import venv
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
BAT = "Launch Virtual Villagers Fun Patcher.bat"
DECLINED = "patcher_no_pillow_prompt.txt"


@unittest.skipUnless(os.name == "nt", "a Windows batch file")
class LauncherTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.base = Path(self._temp.name)
        self.folder = self.base / "a patcher (copy) & more"
        (self.folder / "src").mkdir(parents=True)
        bat = (ROOT / BAT).read_bytes()
        self.assertEqual(bat.count(b"%ProgramFiles%"), 1)     # Windows sets this one itself, whatever the env below says
        (self.folder / BAT).write_bytes(bat.replace(b"%ProgramFiles%", b"%TEST_PROGRAM_FILES%"))
        (self.folder / "src" / "vv_fun_patcher_gui.py").write_text("print('WINDOW OPENED')\n", encoding="ascii")
        self.bin, self.site, self.local = self.base / "bin", self.base / "site", self.base / "local"
        for path in (self.bin, self.site / "pip", self.local):
            path.mkdir(parents=True)
        self.pip("Path(__file__).resolve().parents[1].joinpath('PIL.py').write_text('')")

    def pip(self, body: str) -> None:
        (self.site / "pip" / "__init__.py").write_text("", encoding="ascii")
        (self.site / "pip" / "__main__.py").write_text(
            f"import sys\nfrom pathlib import Path\nprint('PIP', *sys.argv[1:])\n{body}\n", encoding="ascii")

    def pillow(self, there: bool) -> None:
        (self.site / "PIL.py").write_text("" if there else "raise ImportError('no Pillow')\n", encoding="ascii")

    def run_bat(self, answers: str, python: bool = True) -> str:
        system = Path(os.environ["SystemRoot"]) / "System32"
        paths = [str(self.bin)] + ([str(Path(sys.base_prefix))] if python else []) + [str(system)]
        env = {k: v for k, v in os.environ.items() if k.upper() not in ("PATH", "PYTHONPATH", "LOCALAPPDATA", "PYTHONHOME")}
        env.update(PATH=";".join(paths), PYTHONPATH=str(self.site), LOCALAPPDATA=str(self.local),
                   TEST_PROGRAM_FILES=str(self.base / "Program Files"))
        done = subprocess.run(f'"{system / "cmd.exe"}" /d /s /c ""{self.folder / BAT}""', cwd=self.folder, env=env, input=answers,
                              capture_output=True, text=True, timeout=60)
        self.code = done.returncode
        return done.stdout + done.stderr

    def winget(self, body: str = "") -> None:
        (self.bin / "winget.cmd").write_text(f"@echo WINGET %*\r\n{body}\r\n", encoding="ascii")

    def test_everything_there_asks_nothing(self) -> None:
        self.pillow(True)
        out = self.run_bat("")
        self.assertIn("WINDOW OPENED", out)
        self.assertNotIn("[Y/N]", out)

    def test_pillow_yes_installs_it_with_the_same_python_and_opens(self) -> None:
        self.pillow(False)
        out = self.run_bat("Y")
        self.assertIn("PIP install pillow", out)
        self.assertIn("WINDOW OPENED", out)
        self.assertNotIn("[Y/N]", self.run_bat(""))

    def test_pillow_no_installs_nothing_opens_and_is_remembered(self) -> None:
        self.pillow(False)
        out = self.run_bat("N")
        self.assertIn("[Y/N]", out)
        self.assertNotIn("PIP", out)
        self.assertIn("WINDOW OPENED", out)
        self.assertTrue((self.folder / DECLINED).is_file())
        out = self.run_bat("")
        self.assertNotIn("[Y/N]", out)
        self.assertIn("WINDOW OPENED", out)

    def test_pillow_that_does_not_install_still_opens_and_asks_again(self) -> None:
        self.pillow(False)
        self.pip("sys.exit(1)")
        out = self.run_bat("Y\n")
        self.assertIn("could not be installed", out)
        self.assertIn("WINDOW OPENED", out)
        self.assertFalse((self.folder / DECLINED).exists())

    def test_no_python_no_installs_nothing_and_says_where_to_get_it(self) -> None:
        self.winget()
        out = self.run_bat("N\n", python=False)
        self.assertIn("Python 3.10 or newer", out)
        self.assertNotIn("WINGET", out)
        self.assertIn("https://www.python.org/downloads/", out)
        self.assertNotIn("WINDOW OPENED", out)
        self.assertEqual(self.code, 1)

    def test_no_python_yes_runs_winget(self) -> None:
        self.winget()
        out = self.run_bat("Y\n", python=False)
        self.assertIn("WINGET install --id Python.Python.3.13 --exact --source winget --scope user", out)
        self.assertIn("still not found", out)

    def made_python(self, there: Path) -> str:
        """The batch lines that put a python.exe that needs no PATH into `there`."""
        if not (self.base / "made").exists():
            venv.create(self.base / "made", with_pip=False, symlinks=False)
        return (f"@mkdir \"{there}\"\r\n@copy \"{self.base}\\made\\Scripts\\python*.exe\" \"{there}\" >nul\r\n"
                f"@copy \"{self.base}\\made\\pyvenv.cfg\" \"{there}\" >nul")

    def test_a_python_just_installed_is_used_at_once(self) -> None:
        self.pillow(True)
        for there in (self.local / "Programs" / "Python" / "Python313", self.local / "Python" / "pythoncore-3.15-64",
                      self.base / "Program Files" / "Python314"):
            with self.subTest(there=there.name):
                self.winget(self.made_python(there))
                out = self.run_bat("Y", python=False)
                self.assertIn("WINGET", out)
                self.assertIn("WINDOW OPENED", out)
                shutil.rmtree(there)

    def test_py_may_not_install_a_python_by_itself(self) -> None:
        (self.bin / "py.bat").write_text("@echo %PYTHON_MANAGER_AUTOMATIC_INSTALL%>\"%~dp0asked.txt\"\r\n@exit /b 1\r\n",
                                         encoding="ascii")
        self.run_bat("\n", python=False)
        self.assertEqual((self.bin / "asked.txt").read_text(encoding="ascii").strip(), "false")

    def test_a_python_started_by_a_batch_file_comes_back_to_the_launcher(self) -> None:
        self.pillow(False)
        (self.bin / "python.bat").write_text(f"@\"{Path(sys.base_prefix) / 'python.exe'}\" %*\r\n", encoding="ascii")
        out = self.run_bat("Y", python=False)
        self.assertIn("PIP install pillow", out)
        self.assertIn("WINDOW OPENED", out)

    def test_no_winget_does_not_ask(self) -> None:
        out = self.run_bat("\n", python=False)
        self.assertNotIn("[Y/N]", out)
        self.assertIn("https://www.python.org/downloads/", out)

    def test_a_python_that_only_points_to_the_store_is_not_python(self) -> None:
        (self.bin / "python.bat").write_text("@echo Python was not found\r\n@exit /b 9009\r\n", encoding="ascii")
        out = self.run_bat("\n", python=False)
        self.assertNotIn("WINDOW OPENED", out)


class PillowMessageTests(unittest.TestCase):
    def test_no_text_names_a_command_that_needs_py(self) -> None:
        for name in ("src/vv_fun_patcher.py", "How to Use.txt"):
            self.assertNotIn("py -m pip", (ROOT / name).read_text(encoding="utf-8"), name)

    def test_the_patcher_and_the_launcher_name_the_same_file(self) -> None:
        sys.path.insert(0, str(ROOT / "src"))
        import vv_fun_patcher as patcher
        self.assertEqual(patcher.NO_PILLOW_PROMPT, patcher.ROOT / DECLINED)
        self.assertIn(f'set "NO_PILLOW={DECLINED}"', (ROOT / BAT).read_text(encoding="ascii"))

    def test_a_patch_that_needed_pillow_makes_the_launcher_ask_again(self) -> None:
        sys.path.insert(0, str(ROOT / "src"))
        import vv_fun_patcher as patcher
        for needed in (0, 3):
            with self.subTest(needed=needed), tempfile.TemporaryDirectory() as temp:
                said_no = Path(temp) / DECLINED
                said_no.write_text("no", encoding="ascii")
                done = {"damaged": [], "derived_need_pillow": needed}
                with (mock.patch.object(patcher, "NO_PILLOW_PROMPT", said_no),
                      mock.patch.object(patcher, "PATCH_WARNINGS", []) as warnings,
                      mock.patch.object(patcher, "sharp_picture_hd", return_value=4),
                      mock.patch.object(patcher, "sharp_picture_hd_in_effect", return_value=4),
                      mock.patch.object(patcher, "sharp_picture_hd_toned", return_value={}),
                      mock.patch.object(patcher.package_hd_art, "install", return_value=done)):
                    patcher._copy_sharp_picture_hd_art(Path(temp) / "files", "vv1", Path(temp) / "game")
                self.assertEqual(said_no.exists(), not needed)
                self.assertEqual(any(BAT in w for w in warnings), bool(needed))


if __name__ == "__main__":
    unittest.main()
