"""A worker thread never calls Tk (src/vv_tk_inbox.py).

A Tk call made on a worker thread can abort the whole patcher with a Tcl panic (exit code 3), for example when a
window is closed while its worker is still reading; after() is not thread-safe in this Tk build either.  The
workers put what they have for a window in a queue, and the window's main thread looks there, and stops looking
when the work ends or the window is destroyed.

Here the patcher's Tk interpreter is wrapped: every call into it from a thread other than the main one is noted
and refused, and there must be none.  A Tcl background error (an after() callback run on a destroyed window) is
noted too, and there must be none of those either.  Each worker path runs under it with its slow part stubbed:
the "Please wait" worker (a result, a failure, a cancelled read, a write that carries on), Check Saves & Logs and
Repair Saves & Logs' survey, the pickers' reconciliation, the Skin Tones preview, the Family Tree Maker's
background picture, the Picture tab's preview (the picture kit), and the translations' Download from GitHub list
and Recycle Bin check; each window that can close mid-work is closed mid-work.
"""
from __future__ import annotations

import ast
import gc
import queue
import struct
import sys
import tempfile
import threading
import time
import unittest
import zlib
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

try:
    import _tkinter
    import tkinter as tk
    from tkinter import ttk
except ImportError:  # pragma: no cover - platform without Tk
    tk = None

if tk is not None:
    import vv_family_tree as ft
    import vv_fun_patcher_gui as gui
    import vv_gdiplus
    import vv_genealogy_window as gw
    import vv_reconcile_view
    import vv_recycle
    import vv_skin_tone_preview
    import vv_tk_inbox
    import vv_translations
    import vv_translations_window as tw
    from picture_kit import filter_preview

from test_log_tools import FolderTest  # noqa: E402

REAL_CREATE = _tkinter.create if tk is not None else None
APP = None


class WatchedTk:
    """A Tk interpreter, wrapped: a call from any thread but the main one is noted in `off_main` and refused with
    tkinter's own error (RuntimeError), never made.  Every widget, Tk variable and picture made from the root
    shares its interpreter, so all of them are watched."""

    def __init__(self, real) -> None:
        self._real = real
        self.off_main: list[tuple[str, str, tuple]] = []

    def __getattr__(self, name):
        value = getattr(self._real, name)
        if not callable(value):
            return value

        def call(*args, **kwargs):
            if threading.current_thread() is not threading.main_thread():
                self.off_main.append((name, threading.current_thread().name, args[:2]))
                raise RuntimeError(f"Tk called off the main thread: {name}{args[:2]}")
            return value(*args, **kwargs)
        return call


def _watched_create(*args, **kwargs):
    return WatchedTk(REAL_CREATE(*args, **kwargs))


def setUpModule() -> None:
    global APP
    if tk is None:
        raise unittest.SkipTest("tkinter is not available")
    problem = None
    for _attempt in range(3):                   # Tk's own file reads fail now and then on a busy computer
        try:
            with mock.patch.object(_tkinter, "create", _watched_create), \
                    mock.patch.object(gui.App, "_ask_startup_questions", lambda self: None):
                APP = gui.App()
            break
        except tk.TclError as exc:
            problem = exc
    else:
        raise unittest.SkipTest(f"Tk could not start: {problem}")
    APP.withdraw()


def tearDownModule() -> None:
    if APP is not None:
        APP.destroy()
        vv_reconcile_view.wait_for_workers()


def _png() -> bytes:
    """A one-pixel PNG, for a picture Tk reads as data."""
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"\x00\x00\x00\x00")) + chunk(b"IEND", b""))


def _join(name: str) -> None:
    for thread in [t for t in threading.enumerate() if t.name == name]:
        thread.join(10)


class Watched:
    """Each test starts with nothing noted and ends with nothing noted: no Tk call off the main thread, and no
    after() callback run on a destroyed window (a Tcl background error)."""

    def start_watching(self) -> None:
        gc.collect()                            # earlier garbage freed here, on the main thread
        self.app = APP
        self.watch: WatchedTk = APP.tk
        self.watch.off_main.clear()
        self.bg_errors: list = []
        APP.tk.createcommand("bgerror", lambda *message: self.bg_errors.append(message))

    def assert_main_thread_only(self) -> None:
        self.pump(0.2)                          # whatever is still due runs, on the main thread
        gc.collect()
        self.assertEqual(self.watch.off_main, [], "a worker thread called Tk")
        self.assertEqual(self.bg_errors, [], "an after() callback ran on a destroyed window")

    def pump(self, seconds: float, until=None) -> bool:
        end = time.monotonic() + seconds
        while time.monotonic() < end and not (until is not None and until()):
            self.app.update()
            time.sleep(0.01)
        return until is not None and bool(until())

    def toplevel(self):
        top = tk.Toplevel(self.app)
        top.withdraw()
        return top


class WatchedTest(Watched, unittest.TestCase):
    def setUp(self) -> None:
        self.start_watching()


class TheCheckTests(WatchedTest):
    def test_a_worker_calling_tk_is_caught(self) -> None:
        variable = tk.StringVar(master=self.app)

        def worker() -> None:
            for call in (lambda: self.app.after(0, lambda: None), variable.get):
                try:
                    call()
                except RuntimeError:
                    pass
        thread = threading.Thread(target=worker, name="a worker calling Tk")
        thread.start()
        thread.join(10)
        self.assertEqual({who for _name, who, _args in self.watch.off_main}, {"a worker calling Tk"})
        self.assertEqual(len(self.watch.off_main), 2, self.watch.off_main)     # after() and the variable's get()
        self.assertEqual(self.watch.off_main[-1][0], "globalgetvar")
        self.watch.off_main.clear()

    def test_an_after_left_on_a_destroyed_window_is_caught(self) -> None:
        top = self.toplevel()
        top.after(10, lambda: None)
        top.destroy()
        self.pump(0.3)
        self.assertTrue(self.bg_errors)
        self.bg_errors.clear()

    def test_the_inbox_stops_with_its_window(self) -> None:
        top = self.toplevel()
        items, seen = queue.SimpleQueue(), []
        inbox = vv_tk_inbox.Inbox(top, items, lambda kind, value: seen.append((kind, value)), 20).start()
        items.put(("progress", 1))
        self.assertTrue(self.pump(5, lambda: seen))
        pending = inbox._after
        self.assertIsNotNone(pending)
        top.destroy()
        self.assertTrue(inbox.closed)
        self.assertNotIn(pending, self.app.tk.splitlist(self.app.tk.call("after", "info")))
        items.put(("progress", 2))
        self.pump(0.2)
        self.assertEqual(seen, [("progress", 1)])
        self.assert_main_thread_only()


class PleaseWaitTests(WatchedTest):
    def test_a_result_comes_back_on_the_main_thread(self) -> None:
        main = threading.get_ident()
        self.assertNotEqual(self.app._run_with_wait("working", threading.get_ident), main)
        self.assertEqual(self.app._run_with_wait("working", lambda: 21 * 2), 42)
        self.assert_main_thread_only()

    def test_a_failure_comes_back_on_the_main_thread(self) -> None:
        def boom():
            time.sleep(0.05)
            raise OSError("disk full")
        with self.assertRaises(OSError):
            self.app._run_with_wait("working", boom)
        self.assert_main_thread_only()

    def test_a_cancelled_read_ends_on_its_own_without_tk(self) -> None:
        release, done = threading.Event(), threading.Event()

        def work():
            release.wait(10)
            done.set()
            return "finished"

        def cancel() -> None:
            top = [w for w in self.app.winfo_children() if isinstance(w, tk.Toplevel)][-1]
            self.app.tk.call(top.protocol("WM_DELETE_WINDOW"))
        self.app.after(150, cancel)
        with self.assertRaises(gui.WaitCancelled):
            self.app._run_with_wait("Checking the logs…\n\nNothing is changed.", work)
        release.set()
        self.assertTrue(done.wait(10))
        self.assert_main_thread_only()

    def test_work_that_writes_carries_on_and_ends_on_the_main_thread(self) -> None:
        release = threading.Event()

        def work():
            release.wait(10)
            return "written"

        def cancel() -> None:
            top = [w for w in self.app.winfo_children() if isinstance(w, tk.Toplevel)][-1]
            self.app.tk.call(top.protocol("WM_DELETE_WINDOW"))
            self.app.after(300, release.set)
        self.app.after(150, cancel)
        self.assertEqual(self.app._run_with_wait("Repairing…\n\nThe save folder is backed up first.", work),
                         "written")
        self.assert_main_thread_only()


class CheckSavesAndLogsTests(WatchedTest):
    def test_the_game_folders_are_read_on_the_main_thread(self) -> None:
        """They come from the folder boxes' Tk variables: read in the worker, they were Tk calls off the main
        thread."""
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "Virtual Villagers - A New Home - Modded"
            old_exe = self.app.exe_var.get()
            self.app.exe_var.set(str(Path(tmp) / "Game" / "Virtual Villagers - A New Home.exe"))
            expected = self.app._game_folders_for(folder)
            seen, shown = {}, []

            def check_logs(_folder, _slot, _number, game_folders):
                seen["thread"], seen["folders"] = threading.current_thread(), game_folders
                time.sleep(0.1)
                return SimpleNamespace(summary="nothing confirmed wrong")
            try:
                with mock.patch.object(gui.vv_log_tools, "check_logs", check_logs), \
                        mock.patch.object(gui.App, "_numbering_report", staticmethod(lambda *_a: ["== names"])), \
                        mock.patch.object(gui, "_regrab", lambda _window: None), \
                        mock.patch.object(gui.messagebox, "showerror") as error, \
                        mock.patch.object(self.app, "_show_log_report", lambda *a: shown.append(a)):
                    self.app._check_logs(self.app, folder, 1, SimpleNamespace(slot=1, name="Hut"))
            finally:
                self.app.exe_var.set(old_exe)
        error.assert_not_called()
        self.assertIsNot(seen["thread"], threading.main_thread())
        self.assertEqual(seen["folders"], expected)
        self.assertEqual(len(shown), 1)
        self.assertEqual(shown[0][-1], ["== names"])
        self.assert_main_thread_only()


class RepairSurveyTests(Watched, FolderTest):
    def setUp(self) -> None:
        FolderTest.setUp(self)
        self.start_watching()

    def test_the_survey_reads_no_tk_variable(self) -> None:
        folder = self.make_folder("huttest", 3, "Modded")
        info = SimpleNamespace(slot=1, name="Hut")
        reached = []
        with mock.patch.object(gui.vv_save_backup, "running_game_count", lambda _folder: 0), \
                mock.patch.object(self.app, "_missing_last_names_at_repair", lambda *a: []), \
                mock.patch.object(self.app, "_repair_checklist", lambda *a, **k: reached.append(a) or None), \
                mock.patch.object(gui.messagebox, "showerror") as error:
            self.app._repair_logs(self.app, folder, 3, info)
        error.assert_not_called()
        self.assertEqual(len(reached), 1, "the survey did not reach the checklist")
        self.assert_main_thread_only()


class ReconcileViewTests(WatchedTest):
    def setUp(self) -> None:
        super().setUp()
        self.addCleanup(vv_reconcile_view.wait_for_workers)

    def _watch(self, dialog, wait, done: list, written: list, folder: Path = Path("F")):
        """The pickers' run on `dialog`, its reconciliation stubbed: it runs `wait` first, and each report
        written goes in `written`."""
        var = tk.StringVar(master=dialog)
        rec = SimpleNamespace(summary=lambda: "Records, logs and files agree.")

        def reconcile(*_args):
            wait()
            return rec

        def export(made):
            written.append(made)
            return folder / "Logs" / "Reconciliation.txt"
        self.patches = [mock.patch.object(vv_reconcile_view.vv_reconcile, "reconcile", reconcile),
                        mock.patch.object(vv_reconcile_view.vv_reconcile, "export", export)]
        for patch in self.patches:
            patch.start()
            self.addCleanup(patch.stop)
        vv_reconcile_view.watch(dialog, var, folder, 1, 1, on_done=done.append)
        return var

    def test_the_summary_is_shown_by_the_main_thread(self) -> None:
        dialog, release, done, written = self.toplevel(), threading.Event(), [], []
        var = self._watch(dialog, lambda: release.wait(10), done, written)
        self.assertEqual(var.get(), vv_reconcile_view.WAITING)
        release.set()
        self.assertTrue(self.pump(10, lambda: done))
        self.assertEqual(var.get(), f"Records, logs and files agree. Report: {Path('Logs') / 'Reconciliation.txt'}.")
        self.assertEqual(written, done, "a run that ends normally writes its report")
        dialog.destroy()
        self.assert_main_thread_only()

    @staticmethod
    def _worker() -> threading.Thread:
        """The one reconciliation worker running (each test's cleanup waits for the ones before)."""
        (worker,) = [t for t in threading.enumerate() if t.name == "vvfp-reconcile"]
        return worker

    def test_a_picker_closed_mid_work_writes_nothing(self) -> None:
        dialog, done, written = self.toplevel(), [], []
        ready, run = threading.Event(), {}

        def until_destroyed() -> None:          # still reconciling until the window is destroyed
            ready.wait(10)
            run["stop"].wait(10)                # set by the window's <Destroy>, and by nothing else here
        self._watch(dialog, until_destroyed, done, written)
        run["stop"] = dialog._vv_reconcile_stop
        worker = self._worker()
        ready.set()
        self.pump(0.2)
        self.assertTrue(worker.is_alive())
        dialog.destroy()                        # the run is stopped and its poll cancelled
        self.assertTrue(run["stop"].is_set())
        self.assertTrue(vv_reconcile_view.wait_for_workers(10))
        self.pump(0.5)
        self.assertEqual(written, [], "a run stopped by the window closing writes no report")
        self.assertEqual(done, [])
        self.assert_main_thread_only()

    def test_closing_mid_work_never_waits_for_the_worker(self) -> None:
        dialog, release, done, written = self.toplevel(), threading.Event(), [], []
        self.addCleanup(release.set)
        self._watch(dialog, lambda: release.wait(10), done, written)
        worker = self._worker()
        self.pump(0.2)
        self.assertTrue(worker.is_alive())
        started = time.monotonic()
        dialog.destroy()                        # the worker is still in its read
        self.assertLess(time.monotonic() - started, 0.5, "closing the window waited for its worker")
        self.assertTrue(worker.is_alive())
        release.set()                           # the read ends after the window has gone
        self.assertTrue(vv_reconcile_view.wait_for_workers(10))
        self.pump(0.5)
        self.assertEqual(written, [], "a run whose window closed writes no report")
        self.assertEqual(done, [])
        self.assert_main_thread_only()

    def test_wait_for_workers_waits_for_a_running_worker_within_its_cap(self) -> None:
        dialog, release, done, written = self.toplevel(), threading.Event(), [], []
        self.addCleanup(release.set)
        self._watch(dialog, lambda: release.wait(10), done, written)
        worker = self._worker()
        started = time.monotonic()
        self.assertFalse(vv_reconcile_view.wait_for_workers(0.3), "still running: given up at its cap")
        self.assertLess(time.monotonic() - started, 3)
        self.assertTrue(worker.is_alive())
        timer = threading.Timer(0.3, release.set)
        timer.start()
        self.assertTrue(vv_reconcile_view.wait_for_workers(10))
        timer.join(10)
        self.assertFalse(worker.is_alive())
        self.assertEqual(len(written), 1, "the run ended normally: its report is written")
        self.assertTrue(self.pump(10, lambda: done))
        dialog.destroy()
        self.assert_main_thread_only()


class SkinTonesPreviewTests(WatchedTest):
    def _open(self, release: threading.Event):
        top = self.toplevel()
        frame = ttk.Frame(top)
        frame.pack()
        made = SimpleNamespace(image=SimpleNamespace(to_png=_png), rows=[("Tone", 2, 5)], names=[("1", 5, 10)],
                               background=(0, 0, 0, 255))

        def preview(*_args, **_kwargs):
            release.wait(10)
            return made
        images = Path(tempfile.mkdtemp(dir=self.tmp.name))   # a folder of its own: never in the session's cache
        for patch in (mock.patch.object(vv_skin_tone_preview, "images_folder", lambda *_a: images),
                      mock.patch.object(vv_skin_tone_preview, "preview", preview)):
            patch.start()
            self.addCleanup(patch.stop)
        self.app._skin_tones_preview(frame, 1)
        return top, frame, images

    def setUp(self) -> None:
        super().setUp()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_the_picture_is_made_off_the_main_thread_and_shown_on_it(self) -> None:
        release = threading.Event()
        top, frame, images = self._open(release)
        release.set()

        def canvases(widget):
            return [w for w in widget.winfo_children() if isinstance(w, tk.Canvas)] + [
                c for w in widget.winfo_children() for c in canvases(w)]
        self.assertTrue(self.pump(10, lambda: canvases(frame)))
        self.assertIn(images, self.app._skin_tone_previews)
        top.destroy()
        self.assert_main_thread_only()

    def test_a_guide_closed_mid_work_is_left_alone(self) -> None:
        release = threading.Event()
        top, _frame, images = self._open(release)
        self.pump(0.3)
        top.destroy()
        release.set()
        self.pump(0.5)
        self.assertNotIn(images, self.app._skin_tone_previews)
        self.assert_main_thread_only()


class BackgroundOnly(gw.TreeEditor if tk is not None else object):
    """The Family Tree Maker's background picture alone: an editor window with no tree."""

    def __init__(self, master) -> None:
        tk.Toplevel.__init__(self, master)
        self.withdraw()
        self.backdrop_key, self.photos, self.z, self.drawn = None, {}, 1.0, 0

    def _draw_tree(self) -> None:
        self.drawn += 1


class FamilyTreeBackgroundTests(WatchedTest):
    def _draw(self, release: threading.Event):
        editor = BackgroundOnly(self.app)
        written = []

        def save_scene(_scene, _pictures, temp, scale):
            release.wait(10)
            Path(temp).write_bytes(_png())
            written.append(Path(temp))
            return True
        for patch in (mock.patch.object(vv_gdiplus, "available", lambda: True),
                      mock.patch.object(vv_gdiplus, "save_scene", save_scene)):
            patch.start()
            self.addCleanup(patch.stop)
        item = ft.Backdrop("#000000", "#ffffff")
        key = ("#000000", "#ffffff", "None", "cover", 0, 100, 80, 1.0)
        editor._make_backdrop(item, ft.Scene(100, 80, "#000000"), key)
        return editor, written

    def test_the_picture_is_drawn_off_the_main_thread_and_shown_on_it(self) -> None:
        release = threading.Event()
        editor, written = self._draw(release)
        release.set()
        self.assertTrue(self.pump(10, lambda: editor.drawn))
        self.assertIn("backdrop", editor.photos)
        self.assertFalse(written[0].exists())
        editor.destroy()
        self.assert_main_thread_only()

    def test_an_editor_closed_mid_work_is_left_alone(self) -> None:
        release = threading.Event()
        editor, written = self._draw(release)
        self.pump(0.2)
        editor.destroy()
        release.set()
        _join("Family Tree background")
        self.pump(0.3)
        self.assertEqual(editor.drawn, 0)
        self.assertFalse(written[0].exists(), "the picture drawn for a closed editor was left behind")
        self.assert_main_thread_only()


class PicturePreviewTests(WatchedTest):
    """The Picture tab's preview (src/picture_kit/filter_preview.py, the shared kit)."""

    def _pane(self, release: threading.Event):
        top = self.toplevel()
        game = gui.PICTURE_GAMES[0][0]

        def scene(_folder):
            release.wait(10)
            return None                         # the kit's test picture
        pane = filter_preview.PreviewPane(top, scene, lambda: gui.App._upscaling_preview_settings(self.app, game),
                                          lambda: "Game folder", screen=(640, 480))
        pane.pack()
        pane.changed()
        return top, pane

    def test_the_preview_is_drawn_off_the_main_thread_and_shown_on_it(self) -> None:
        release = threading.Event()
        top, pane = self._pane(release)
        self.pump(0.3)
        release.set()
        self.assertTrue(self.pump(20, lambda: pane._shown))
        top.destroy()
        self.assert_main_thread_only()

    def test_a_preview_closed_mid_work_is_left_alone(self) -> None:
        release = threading.Event()
        top, pane = self._pane(release)
        self.pump(0.3)
        top.destroy()
        release.set()
        if pane._worker is not None:
            pane._worker.join(20)
        self.pump(0.3)
        self.assertEqual(pane._shown, 0)
        self.assert_main_thread_only()


class TranslationsTests(WatchedTest):
    def test_the_download_list_is_read_and_shown_on_the_main_thread(self) -> None:
        """Download from GitHub reads its list with no worker thread: nothing of it runs off the main thread."""
        top = self.toplevel()
        remote = SimpleNamespace(language="French", translator="Someone", changed_text="2026-12-01",
                                 status="Not installed")
        readers = []

        def list_game(number):
            readers.append(threading.current_thread())
            return [remote]
        window = SimpleNamespace(number=1, top=top, _regrab=lambda: None, load=lambda: None,
                                 reapply_all=lambda done: None, _say=lambda text: None)
        dialog = tw.DownloadDialog(window, SimpleNamespace(list_game=list_game))
        self.assertEqual(readers, [threading.main_thread()])
        self.assertEqual(dialog.rows(), [("French", "Someone", "2026-12-01", "Not installed")])
        dialog.close()
        top.destroy()
        self.assert_main_thread_only()

    def test_the_recycle_bin_check_never_calls_tk(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            thread = vv_recycle.prepare_recycle_bin(Path(tmp) / "a translation.txt")
            if thread is not None:
                thread.join(30)
        self.assert_main_thread_only()


class WorkHoldsNoWindowTests(unittest.TestCase):
    """What runs on a worker thread closes over plain values: never `self` (a window or the App), whose Tk
    variables it could read, and which it could be the last to hold when the window has closed."""

    FILES = ("vv_fun_patcher_gui.py", "vv_genealogy_window.py", "vv_reconcile_view.py", "vv_copy_slot_window.py",
             "vv_translations.py", "vv_translations_window.py", "vv_recycle.py", "picture_kit/filter_preview.py")

    @staticmethod
    def _bodies(tree: ast.AST):
        """(line, the code a worker runs) for each Thread(target=...) and each work given to _run_with_wait."""
        parents = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}

        def local(node, name):
            scope = node
            while scope in parents:
                scope = parents[scope]
                if isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    for found in ast.walk(scope):
                        if isinstance(found, ast.FunctionDef) and found.name == name:
                            return found
            return None

        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", None)
            if name == "Thread":
                work = next((k.value for k in node.keywords if k.arg == "target"), None)
            elif name == "_run_with_wait" and len(node.args) >= 2:
                work = node.args[1]
            else:
                continue
            if isinstance(work, ast.Name):
                work = local(node, work.id) or work
            yield node.lineno, work

    def test_no_worker_holds_self(self) -> None:
        checked = 0
        for relative in self.FILES:
            source = (ROOT / "src" / relative).read_text(encoding="utf-8")
            for line, work in self._bodies(ast.parse(source)):
                if isinstance(work, ast.Name):          # handed in by the caller (checked where it is made)
                    continue
                checked += 1
                with self.subTest(file=relative, line=line):
                    self.assertNotIn("self", {n.id for n in ast.walk(work) if isinstance(n, ast.Name)},
                                     f"{relative}:{line}: work on a worker thread holds `self`")
        self.assertGreater(checked, 50)


if __name__ == "__main__":
    unittest.main()
