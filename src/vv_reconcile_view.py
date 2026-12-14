"""The read-only reconciliation, run whenever a patcher window opens a village (src/vv_reconcile.py).

Every tribe picker (Check Saves & Logs, Repair Saves & Logs, Rename Tribe, the Family Tree Maker and
the other village windows) calls `watch` when a tribe is chosen: the reconciliation runs off the
window's thread, its one-line summary appears in the picker, and its report is written to the save's
own "Virtual Villagers Fun Patcher\\Save <n>\\Logs\\Reconciliation" folder (an older save's
"...Logs\\Save <n>\\Reconciliation" while it is written there) -- except by Check Saves & Logs and Repair
Saves & Logs' picker, which only read (`export=False`; Repair writes it once Repair is pressed).  It never
changes the save, a log or a data file.

A run that is dropped (another village chosen, no village chosen, the window closed, the patcher exiting)
writes nothing: its stop flag is looked at under the export gate right before the report is written.  When
the window is destroyed its worker is also waited for (at most JOIN_SECONDS), and the patcher waits for any
still running at exit (`wait_for_workers`), so no report is ever written after the window or the patcher
has gone.
"""
from __future__ import annotations

import queue
import struct
import threading
import time
from pathlib import Path

import vv_reconcile
import vv_tk_inbox

WAITING = "Reconciling this village's records, logs and files (read-only)..."
POLL_MS = 150
JOIN_SECONDS = 10.0                 # how long a destroyed window waits for its worker

# Every report write, and the stop check right before it, is made under this gate: a run whose stop flag is
# set before it gets here writes nothing.
_EXPORT_GATE = threading.Lock()
_WORKERS: set[threading.Thread] = set()     # the workers started (wait_for_workers); main thread only


def watch(widget, var, folder: Path, game: int, slot: int, on_done=None, export: bool = True) -> None:
    """Reconcile (folder, game, slot) in the background and show the summary in `var` (a Tk variable
    owned by `widget`).  Choosing the same village again does not run it twice; choosing another one
    while it runs drops the first result, and its report is not written.  `export` False: the report is not
    written (Check Saves & Logs and Repair Saves & Logs' picker only read; Repair writes it when Repair is
    pressed)."""
    key = (str(folder), game, slot)
    if getattr(widget, "_vv_reconcile_key", None) == key:
        return
    widget._vv_reconcile_key = key
    _drop(widget)                               # another village was chosen: the first run is dropped
    if not getattr(widget, "_vv_reconcile_bound", False):
        def destroyed(event) -> None:           # the window closed: its run is dropped and waited for
            if event.widget is widget:
                forget(widget, wait=True)
        widget.bind("<Destroy>", destroyed, add="+")
        widget._vv_reconcile_bound = True
    var.set(WAITING)
    items: queue.SimpleQueue = queue.SimpleQueue()
    stop = threading.Event()                    # set when this run is dropped

    def work() -> None:                         # the worker: plain values in, the queue out, no Tk
        box: dict = {}
        try:
            rec = vv_reconcile.reconcile(Path(folder), game, slot)
        except (vv_reconcile.ReconcileError, OSError, ValueError, KeyError, IndexError, struct.error) as exc:
            items.put(("error", exc))
            return
        if export:
            with _EXPORT_GATE:
                if stop.is_set():               # dropped meanwhile: nothing is written
                    return
                try:
                    box["path"] = vv_reconcile.export(rec)
                except OSError as exc:
                    box["export_error"] = exc
        box["result"] = rec
        items.put(("done", box))

    def show(kind: str, value) -> bool:         # the main thread, once the worker is done
        if getattr(widget, "_vv_reconcile_key", None) != key:
            return True                         # another village was chosen meanwhile
        if kind == "error":
            var.set(f"Reconciliation: could not run ({value}). Nothing was changed.")
            return True
        rec = value["result"]
        text = rec.summary()
        if "path" in value:
            try:                                # the save's own folder, or an older save's "...Logs\Save <n>"
                where = Path(value["path"]).relative_to(Path(folder))
            except ValueError:
                where = Path(value["path"]).name
            text += f" Report: {where}."
        elif "export_error" in value:
            text += f" (The report could not be written: {value['export_error']}.)"
        var.set(text)
        if on_done is not None:
            on_done(rec)
        return True

    thread = threading.Thread(target=work, name="vvfp-reconcile", daemon=True)
    _WORKERS.difference_update([t for t in _WORKERS if not t.is_alive()])
    _WORKERS.add(thread)
    widget._vv_reconcile_stop = stop
    widget._vv_reconcile_thread = thread
    thread.start()
    # Looked at every POLL_MS on the window's own thread; stopped when the window is destroyed (closed
    # meanwhile: nothing to show).
    widget._vv_reconcile_inbox = vv_tk_inbox.Inbox(widget, items, show, POLL_MS).start()


def forget(widget, wait: bool = False) -> None:
    """No village chosen: the next choice runs again (a reconciliation still running is dropped, and writes
    nothing).  `wait` (the window is being destroyed): its worker is also waited for, at most JOIN_SECONDS."""
    widget._vv_reconcile_key = None
    thread = _drop(widget)
    if wait and thread is not None:
        thread.join(JOIN_SECONDS)


def _drop(widget) -> threading.Thread | None:
    """The widget's run, if any: its stop flag set and its poll cancelled.  Returns its worker."""
    stop = getattr(widget, "_vv_reconcile_stop", None)
    if stop is not None:
        stop.set()
    running = getattr(widget, "_vv_reconcile_inbox", None)
    if running is not None:
        running.stop()
    return getattr(widget, "_vv_reconcile_thread", None)


def wait_for_workers(timeout: float = JOIN_SECONDS) -> bool:
    """Wait, at most `timeout` seconds in all, for every reconciliation still running (the patcher's exit, so
    no report is cut off or written once it has gone).  True when none is left running."""
    deadline = time.monotonic() + timeout
    running = [thread for thread in _WORKERS if thread.is_alive()]
    for thread in running:
        thread.join(max(0.0, deadline - time.monotonic()))
    return not any(thread.is_alive() for thread in running)
