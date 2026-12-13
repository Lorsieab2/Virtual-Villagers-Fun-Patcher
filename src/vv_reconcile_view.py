"""The read-only reconciliation, run whenever a patcher window opens a village (src/vv_reconcile.py).

Every tribe picker (Check Saves & Logs, Repair Saves & Logs, Rename Tribe, the Family Tree Maker and
the other village windows) calls `watch` when a tribe is chosen: the reconciliation runs off the
window's thread, its one-line summary appears in the picker, and its report is written to the save's
own "Virtual Villagers Fun Patcher\\Save <n>\\Logs\\Reconciliation" folder (an older save's
"...Logs\\Save <n>\\Reconciliation" while it is written there) -- except by Check Saves & Logs and Repair
Saves & Logs' picker, which only read (`export=False`; Repair writes it once Repair is pressed).  It never
changes the save, a log or a data file.
"""
from __future__ import annotations

import queue
import struct
import threading
from pathlib import Path

import vv_reconcile
import vv_tk_inbox

WAITING = "Reconciling this village's records, logs and files (read-only)..."
POLL_MS = 150


def watch(widget, var, folder: Path, game: int, slot: int, on_done=None, export: bool = True) -> None:
    """Reconcile (folder, game, slot) in the background and show the summary in `var` (a Tk variable
    owned by `widget`).  Choosing the same village again does not run it twice; choosing another one
    while it runs drops the first result.  `export` False: the report is not written (Check Saves & Logs
    and Repair Saves & Logs' picker only read; Repair writes it when Repair is pressed)."""
    key = (str(folder), game, slot)
    if getattr(widget, "_vv_reconcile_key", None) == key:
        return
    widget._vv_reconcile_key = key
    running = getattr(widget, "_vv_reconcile_inbox", None)
    if running is not None:
        running.stop()                          # another village was chosen: the first result is dropped
    var.set(WAITING)
    items: queue.SimpleQueue = queue.SimpleQueue()

    def work() -> None:                         # the worker: plain values in, the queue out, no Tk
        box: dict = {}
        try:
            rec = vv_reconcile.reconcile(Path(folder), game, slot)
        except (vv_reconcile.ReconcileError, OSError, ValueError, KeyError, IndexError, struct.error) as exc:
            items.put(("error", exc))
            return
        if export:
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

    threading.Thread(target=work, name="vvfp-reconcile", daemon=True).start()
    # Looked at every POLL_MS on the window's own thread; stopped when the window is destroyed (closed
    # meanwhile: nothing to show).
    widget._vv_reconcile_inbox = vv_tk_inbox.Inbox(widget, items, show, POLL_MS).start()


def forget(widget) -> None:
    """No village chosen: the next choice runs again (a reconciliation still running is dropped)."""
    widget._vv_reconcile_key = None
    running = getattr(widget, "_vv_reconcile_inbox", None)
    if running is not None:
        running.stop()
