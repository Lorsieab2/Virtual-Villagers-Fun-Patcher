"""The launcher .bat finds a Python that works, and offers to install Python or Pillow when missing -- only on a Yes.

Every run is of a copy of the .bat in a temporary folder, with a stand-in for the patcher's window, for winget and for
pip, so nothing is installed and no window opens."""
from __future__ import annotations

import os
import re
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
UNINSTALL = "Uninstall Python and Pillow.bat"
NOT_FOUND = -1978335212                    # what winget ends with when a package is not installed (it is negative)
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
        shutil.copyfile(ROOT / UNINSTALL, self.folder / UNINSTALL)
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

    def run_bat(self, answers: str, python: bool = True, bat: str = BAT) -> str:
        system = Path(os.environ["SystemRoot"]) / "System32"
        paths = [str(self.bin)] + ([str(Path(sys.base_prefix))] if python else []) + [str(system)]
        env = {k: v for k, v in os.environ.items() if k.upper() not in ("PATH", "PYTHONPATH", "LOCALAPPDATA", "PYTHONHOME")}
        env.update(PATH=";".join(paths), PYTHONPATH=str(self.site), LOCALAPPDATA=str(self.local),
                   TEST_PROGRAM_FILES=str(self.base / "Program Files"))
        (self.base / "keys.txt").write_text(answers, encoding="ascii")
        with open(self.base / "keys.txt", "rb") as keys:
            done = subprocess.run(f'"{system / "cmd.exe"}" /d /s /c ""{self.folder / bat}""', cwd=self.folder, env=env, stdin=keys,
                              capture_output=True, text=True, errors="replace", timeout=60)
        self.code = done.returncode
        return done.stdout + done.stderr

    def winget(self, body: str = "", has_python: bool = False, fails: bool = False) -> None:
        """A stand-in: `list` finds Python 3.13 or not; anything else is named, does `body`, and works or fails."""
        (self.bin / "winget.cmd").write_text(
            f"@if \"%1\"==\"list\" exit /b {0 if has_python else NOT_FOUND}\r\n@echo WINGET %*\r\n{body}\r\n@exit /b {NOT_FOUND if fails else 0}\r\n",
            encoding="ascii")

    @property
    def record(self) -> Path:
        return self.local / "Virtual Villagers Fun Patcher"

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

    # "Uninstall Python and Pillow.bat"

    def installed(self, python: bool = True, pillow: bool = True) -> None:
        self.record.mkdir(parents=True, exist_ok=True)
        if python:
            (self.record / "python.txt").write_text("Python.Python.3.13", encoding="ascii")
        if pillow:
            (self.record / "pillow.txt").write_text(str(Path(sys.base_prefix) / "python.exe"), encoding="utf-8")

    def test_the_launcher_records_what_it_installed(self) -> None:
        self.pillow(False)
        self.assertIn(UNINSTALL, self.run_bat("Y"))
        exe = Path((self.record / "pillow.txt").read_text(encoding="utf-8").strip())
        self.assertTrue(exe.samefile(Path(sys.base_prefix) / "python.exe"))
        self.assertFalse((self.record / "python.txt").exists())
        self.pillow(False)
        self.run_bat("Y")
        self.assertEqual(len((self.record / "pillow.txt").read_text(encoding="utf-8").splitlines()), 2)
        self.winget()
        self.run_bat("Y\n", python=False)
        self.assertTrue((self.record / "python.txt").is_file())

    def test_the_launcher_records_nothing_it_did_not_install(self) -> None:
        self.pillow(False)
        self.run_bat("N")
        (self.folder / DECLINED).unlink()
        self.pip("sys.exit(1)")
        self.run_bat("Y\n")
        for more in ({"has_python": True}, {"fails": True}):
            self.winget(**more)
            self.run_bat("Y\n", python=False)
        self.assertFalse(self.record.exists())

    def test_uninstall_with_nothing_installed_asks_nothing_and_removes_nothing(self) -> None:
        self.winget(has_python=True)
        out = self.run_bat("\n", bat=UNINSTALL)
        self.assertIn("nothing to remove", out)
        for never in ("[Y/N]", "WINGET", "PIP"):
            self.assertNotIn(never, out)

    def test_uninstall_yes_to_both(self) -> None:
        self.installed()
        self.winget()
        out = self.answers("Y", "Y")
        self.assertIn("PIP uninstall --yes pillow", out)
        self.assertIn("WINGET uninstall --id Python.Python.3.13 --exact --source winget", out)
        self.assertLess(out.index("PIP"), out.index("WINGET"))
        self.assertFalse(self.record.exists())

    def test_uninstall_no_to_both_keeps_both(self) -> None:
        self.installed()
        self.winget()
        out = self.answers("N", "N")
        self.assertEqual(out.count("[Y/N]"), 2)
        self.assertNotIn("PIP", out)
        self.assertNotIn("WINGET", out)
        self.assertEqual(len(list(self.record.iterdir())), 2)

    def test_uninstall_only_pillow_never_offers_a_python_that_was_there(self) -> None:
        self.installed(python=False)
        self.winget(has_python=True)
        out = self.answers("Y")
        self.assertIn("PIP uninstall", out)
        self.assertNotIn("Uninstall Python 3.13", out)
        self.assertNotIn("WINGET", out)

    def python_313(self) -> Path:
        """A python.exe where winget puts one, and a winget whose uninstall takes it away."""
        there = self.local / "Programs" / "Python" / "Python313"
        venv.create(self.base / "made", with_pip=False, symlinks=False)
        shutil.copytree(self.base / "made" / "Scripts", there)
        shutil.copy(self.base / "made" / "pyvenv.cfg", there)
        self.winget(f"@rmdir /s /q \"{there}\"")
        return there / "python.exe"

    def test_uninstall_python_takes_its_own_pillow_first(self) -> None:
        self.installed()
        (self.record / "pillow.txt").write_text(f"{self.python_313()}\n", encoding="utf-8")
        out = self.answers("N", "Y")
        self.assertEqual(out.count("PIP uninstall"), 1)
        self.assertLess(out.index("PIP uninstall"), out.index("WINGET uninstall"))
        self.assertFalse(self.record.exists())

    def test_uninstall_python_keeps_the_pillow_of_another_python(self) -> None:
        self.python_313()
        self.installed()                                      # Pillow is in another Python than the one that goes
        out = self.answers("N", "Y")
        self.assertIn("WINGET uninstall", out)
        self.assertNotIn("PIP", out)
        self.assertEqual([p.name for p in self.record.iterdir()], ["pillow.txt"])

    def test_uninstall_pillow_from_every_python_it_was_installed_in(self) -> None:
        self.installed(python=False)
        with open(self.record / "pillow.txt", "a", encoding="utf-8") as record:
            record.write(f"\n{self.python_313()}\n{self.base / 'gone' / 'python.exe'}\n")
        out = self.answers("Y")
        self.assertEqual(out.count("PIP uninstall --yes pillow"), 2)
        self.assertFalse(self.record.exists())

    def test_uninstall_that_fails_says_so_and_can_be_tried_again(self) -> None:
        self.installed()
        self.winget(fails=True)
        self.pip("sys.exit(1)")
        out = self.answers("Y", "Y")
        self.assertIn("Pillow could not be removed", out)
        self.assertIn("Python could not be removed", out)
        self.assertEqual(len(list(self.record.iterdir())), 2)

    def test_uninstall_finds_a_python_in_a_folder_with_accents(self) -> None:
        there = self.local / "Zo\u00eb \u6751" / "Python313"
        venv.create(self.base / "made", with_pip=False, symlinks=False)
        shutil.copytree(self.base / "made" / "Scripts", there)
        shutil.copy(self.base / "made" / "pyvenv.cfg", there)
        self.record.mkdir()
        (self.record / "pillow.txt").write_text(str(there / "python.exe"), encoding="utf-8")
        self.assertIn("PIP uninstall --yes pillow", self.answers("Y"))

    def test_uninstall_when_that_python_is_gone(self) -> None:
        self.installed(python=False)
        (self.record / "pillow.txt").write_text(str(self.base / "gone" / "python.exe"), encoding="utf-8")
        out = self.run_bat("\n", bat=UNINSTALL)
        self.assertNotIn("[Y/N]", out)
        self.assertFalse(self.record.exists())

    def answers(self, *keys: str) -> str:
        return self.run_bat("".join(f"{key}\n" for key in keys), bat=UNINSTALL)

    def test_only_a_y_is_a_yes(self) -> None:
        self.installed()
        self.winget()
        for key in ("", "n", "maybe", '"', "& echo HACKED", "!ANSWER!", "%PATH%"):
            with self.subTest(key=key):
                out = self.answers(key, key)
                self.assertEqual(out.count("[Y/N]"), 2)
                for never in ("PIP", "WINGET", "HACKED"):
                    self.assertNotIn(never, out)
        self.assertIn("PIP uninstall", self.answers("yes", "n"))

    def test_a_python_that_crashes_is_not_used(self) -> None:
        (self.bin / "python.bat").write_text("@exit /b -1073741515\r\n", encoding="ascii")
        self.assertNotIn("WINDOW OPENED", self.run_bat("\n", python=False))

    def test_neither_asks_with_choice_which_beeps(self) -> None:
        for bat in (BAT, UNINSTALL):
            lines = (ROOT / bat).read_text(encoding="ascii").lower().splitlines()
            self.assertFalse([line for line in lines if re.match(r"(call )?choice\b", line.strip())], bat)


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
