"""Worker threads never call Tk: they hand what they have for a window to the main thread through a queue.

A Tk call made on a worker thread can abort the whole patcher with a Tcl panic (exit code 3), for example when
a window closes while the worker is still reading.  That covers after() and after_idle() (not thread-safe in
this Tk build either), any widget method, a Tk variable's get() or set(), a messagebox, and freeing the last
reference to a Tk variable or picture.  So a worker:

  * closes over plain values only (paths, numbers, strings, dicts of them) and its queue, never a widget, a Tk
    variable, the App or this Inbox, all read on the main thread before it starts;
  * puts its result, its error and its progress in the queue, and does nothing else with the window.

The window's main thread empties the queue every POLL_MS (Inbox) and stops looking, its pending after()
cancelled, once the work has ended or the widget is destroyed, so no callback ever runs on a dead window.

    items = queue.SimpleQueue()

    def work() -> None:                          # the worker: plain values in, the queue out
        try:
            items.put(("done", read(folder)))
        except OSError as exc:
            items.put(("error", exc))

    threading.Thread(target=work, daemon=True).start()
    vv_tk_inbox.Inbox(window, items, handle).start()    # handle(kind, value): main thread; True once it ended
"""
from __future__ import annotations

import queue
import tkinter as tk

POLL_MS = 50
_LIVE = "_vv_tk_inboxes"            # a widget's Inboxes still looking, stopped when it is destroyed


class Inbox:
    """The main thread's side of a worker's queue: every `poll_ms`, each (kind, value) the worker put there goes,
    in order, to `handle(kind, value)`, which returns True once the work has ended (no more looking)."""

    def __init__(self, widget, items, handle, poll_ms: int = POLL_MS) -> None:
        self.widget = widget
        self.items = items
        self.handle = handle
        self.poll_ms = poll_ms
        self.closed = False
        self._after = None

    def start(self) -> Inbox:
        """Look every poll_ms until the work ends, stop() is called or the widget is destroyed."""
        if self.closed:
            return self
        try:
            _live(self.widget).add(self)
            self._after = self.widget.after(self.poll_ms, self._poll)
        except tk.TclError:                         # the widget is already gone: nobody to hand anything to
            self.stop()
        return self

    def stop(self) -> None:
        """No more looking, the pending after() cancelled.  What the worker puts later stays in its queue and
        goes with it."""
        self.closed = True
        after, self._after = self._after, None
        if after is not None:
            try:
                self.widget.after_cancel(after)
            except tk.TclError:
                pass
        live = self.widget.__dict__.get(_LIVE)
        if live is not None:
            live.discard(self)

    def _poll(self) -> None:
        self._after = None
        if self.closed:
            return
        try:
            while not self.closed:
                try:
                    kind, value = self.items.get_nowait()
                except queue.Empty:
                    break
                if self.handle(kind, value):
                    self.stop()
            if not self.closed:
                self._after = self.widget.after(self.poll_ms, self._poll)
        except tk.TclError:                         # the window went while it was handled
            self.stop()
        except BaseException:
            self.stop()
            raise


def _live(widget) -> set:
    """The widget's Inboxes still looking; the first one binds <Destroy> (once per widget) to stop them all."""
    live = widget.__dict__.get(_LIVE)
    if live is None:
        def destroyed(event) -> None:
            if event.widget is widget:
                for inbox in list(widget.__dict__.get(_LIVE, ())):
                    inbox.stop()
        widget.bind("<Destroy>", destroyed, add="+")
        live = widget.__dict__[_LIVE] = set()
    return live
