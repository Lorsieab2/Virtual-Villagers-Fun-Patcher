"""The patcher window's "?" guides (data/how_to_use.json).

The owner: "there should be a little How to Use button for every feature in
the entire patcher. Just a brief, simple to understand guide."  Every public
patch, population mode, button, tool and setting has one short plain guide:
what it does, how to use it, and what to watch out for.

The guides are data, kept in one file that ships with the patcher, keyed by
the same ids the patcher already uses -- a patch by its patch id, a
population mode by its mode id, everything else by a control key.  They are
not put into the patch manifests: many of those are generated or carry
certified hashes, and a guide is presentation text that must never change
what a patch does.  tests/test_how_to_use.py refuses a public patch, mode or
control without a guide, so a new feature cannot ship without one.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUIDES_PATH = ROOT / "data" / "how_to_use.json"

# Guides stay short: the owner asked for "brief, simple to understand".
# 9 since 2026-11-19: the Default Patches guide's ninth line (the v1.35.97 merge); the owner's rule is never to drop
# text for length, and the guide window scrolls.
# 10 since 2026-11-22: the four Heathen aging patches and Revive Buried/Disappeared Villagers joined the Default Patches guide (never drop text).
# 11 since 2026-11-26: New Believers' Fix Vanilla Bugs guide's eleventh line (the frozen picture after full screen or a
# maximized window comes back; never drop text).
# 14 since 2026-11-28: the owner's own warning at the top of the Owner's Defaults guide (never drop text).
MAX_LINES = 14
MAX_LINE_CHARS = 180
# 1,000 since 2026-11-11: the Default Patches guide must name every default-off patch, and the list grew past 900;
# 1,100 since 2026-11-12, when the two Island Events Scale patches joined that list; 1,150 since 2026-11-12, when
# Scrolling Popups joined it; 1,200 the same day, when The Aspiring Adventurer (More Island Events) joined it.
# 1,250 since 2026-11-16, when the island event controls (Content Notes, the Content Filters, No Safeguards for Island
# Events) joined it.
# (1,250 also covers Every Island Event Can Happen, 2026-11-17.)
# (and Village Solidarity, 2026-11-17; and Birth Control in The Tree of Life and New Believers, 2026-11-19.)
# 1,450 since 2026-11-19, when the v1.35.97 merge put every PR's default-off patches into it (1,405); never drop text.
# 1,500 since 2026-11-21, when Practicing Devotion Builds Faith and Divine Energy joined it (1,482).
# 1,550 since 2026-11-22, when the four Heathen aging patches and Revive Buried/Disappeared Villagers joined it (1,514).
# 1,600 since 2026-11-25, when Max Divine Energy Continues to Increase joined it (1,570).
# 1,650 since 2026-12-07, when No Racing or Jumping Contest joined it (1,628).
# 1,750 since 2026-12-07, when the two grave mask patches (New Believers) joined it too (1,706); All Children Collect
# a Dropped-On Item joined the same day (1,745).
# 1,800 since 2026-12-12, when Adjustable Max Divine Energy joined it (1,778).
# 1,850 since 2026-12-30, when The Restored Pain Totem Keeps Its Lightning joined it (1,823).
# 1,900 since 2026-12-31, when Fraternal Twins and Triplets joined it (1,853).
MAX_GUIDE_CHARS = 1900


# A guide line that starts with this is shown in red and bold (the owner, 2026-11-28: the Owner's Defaults warning
# "Not recommended for new players!"); the marker itself is never shown.
WARNING_PREFIX = "!! "


def is_warning(line: str) -> bool:
    return line.startswith(WARNING_PREFIX)


def plain(line: str) -> str:
    """The line as shown, without the red-and-bold marker."""
    return line[len(WARNING_PREFIX):] if is_warning(line) else line


@dataclass(frozen=True)
class Guide:
    title: str
    lines: tuple[str, ...]

    @property
    def text(self) -> str:
        return "\n\n".join(plain(line) for line in self.lines)


def patch_key(patch_id: str) -> str:
    return f"patch:{patch_id}"


def mode_key(mode_id: str) -> str:
    return f"mode:{mode_id}"


@lru_cache(maxsize=1)
def _load() -> dict:
    return json.loads(GUIDES_PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def guide_lines() -> dict[str, tuple[str, ...]]:
    """Every guide by key: ``patch:<id>``, ``mode:<id>`` or a control key.

    A patch id listed twice is an error, so two guides can never compete for
    one patch.
    """
    data = _load()
    result: dict[str, tuple[str, ...]] = {}
    for entry in data["patches"]:
        for patch_id in entry["ids"]:
            key = patch_key(patch_id)
            if key in result:
                raise ValueError(f"{patch_id} has more than one guide in {GUIDES_PATH.name}")
            result[key] = tuple(entry["guide"])
    for mode_id, lines in data["modes"].items():
        result[mode_key(mode_id)] = tuple(lines)
    for control, entry in data["controls"].items():
        result[control] = tuple(entry["guide"])
    return result


def control_title(key: str) -> str:
    return _load()["controls"][key]["title"]


def guide(key: str, title: str | None = None) -> Guide:
    """The guide for ``key``; KeyError when there is none.

    ``title`` names the window: a patch or mode passes its own display name,
    a control uses the title stored with its guide.
    """
    lines = guide_lines()[key]
    if title is None:
        title = control_title(key)
    return Guide(title=title, lines=lines)
