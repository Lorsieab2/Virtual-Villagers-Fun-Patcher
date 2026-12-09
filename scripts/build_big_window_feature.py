"""Write the "Big Game Window" rows (the owner, 2026-12-05: "Wow I like how VF1's window's so big! I want that for all
games!!" -- and, with the AI 4K Filter off: "Always big").  One row per game whose window is smaller than New Believers'
(A New Home, The Lost Children, The Secret City, The Tree of Life), vv1..vv4_big_window, all from one DLL; New
Believers' own window is already 1024x768.  On by default (Default Patches and Owner's Defaults).

The companion "VVFP Big Window.dll" (native/vvfp_big_window) changes one entry of the game's import table at run time
(SDL_CreateWindow); native/vvfp_big_window/big_window_harness.c runs it with the game's own executable, the games'
SDL2.dll and the full screen mouse fix.

One command after the DLL's source changes: this script builds it (scripts/build_vvfp_big_window.ps1) and pins it by
SHA-256.  --no-build pins what is already built.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GAMES = (1, 2, 3, 4)   # New Believers already opens at 1024x768
NAME = "Big Game Window"
DLL_NAME = "VVFP Big Window.dll"
DLL = ROOT / "assets" / "big_window" / DLL_NAME
CREATE_WINDOW_CALL = {1: 0x40846A, 2: 0x4086FA, 3: 0x408D2A, 4: 0x408592}


def row_id(game: int) -> str:
    return f"vv{game}_big_window"


def description(game: int) -> str:
    return (
        "The game's window opens big: at New Believers' size, 1024x768, instead of 800x600, so it shows as big as "
        "New Believers' window (times your Windows scaling, as Windows scales the game). The game's picture is "
        "stretched over it the same plain way as in a bigger window or full screen, with no sharpening; full screen "
        "and the way back from it work as before, and the window returns to this size. **Needs Fix Vanilla Bugs** "
        "(its full screen mouse fix keeps the mouse on the right spot of the bigger picture): **without it the "
        "window keeps its normal size.** **On a screen too small for it, the window opens at the biggest size that "
        "fits.** **With Sharp Full Screen Picture (AI 4K Filter), the filter sizes the window itself** (as big, and "
        "sharp). **Not yet seen in a running game** (checked with the game's own executable, the games' own SDL2.dll "
        f"and the mouse fix). The companion is \"{DLL_NAME}\"; it never writes a save or a game file."
    )


def row(game: int, dll_sha: str) -> dict:
    return {
        "id": row_id(game),
        "enabled": True,
        "catalog_enabled": True,
        "catalog_hidden": False,
        "game_id": f"vv{game}",
        "name": NAME,
        "description": description(game),
        "output_tag": "Big Window",
        # Not a prerequisite (the patcher would untick this row with Fix Vanilla Bugs): the companion waits for the
        # mouse fix instead, and the description says so in bold.
        "dependencies": [],
        "behavior_changes": [
            f"The game's SDL_CreateWindow import (its one call, 0x{CREATE_WINDOW_CALL[game]:X}, opens the 800x600 "
            "window) makes the window 1024x768 instead; when the screen's work area cannot hold that window with its "
            "frame, the largest 4:3 size that fits, never below 800x600. The game is not made DPI aware: Windows "
            "scales the window as before. The game's minimum size (800x600), its logical size and its full-screen "
            "toggle (the window's size saved before full screen and put back after) are unchanged.",
            "Installed only when VVFP Fullscreen Mouse.dll (Fix Vanilla Bugs, started by VVFP Window Restore.dll, bit "
            "20 of the third word) is installed, so SDL_GetMouseState and the pointer warp map the window's pixels "
            "to the 800x600 picture exactly; started at bit 26, after VVFP Sharp Picture.dll (bit 24): when the 4K "
            "filter has taken the SDL_CreateWindow entry, nothing is installed.",
        ],
        "explicit_non_changes": [
            "No executable byte is patched and no byte of SDL2.dll: the companion changes one entry of the game's "
            "import table (SDL_CreateWindow), only when SDL2.dll reports 2.0.3, the window setup's one call reaches "
            "that import and it still holds SDL2.dll's own address.",
            "The game still draws its 800x600 picture; no file is read or written; game files, art and saves are "
            "untouched.",
        ],
        "companion_files": [
            {"source": f"assets/big_window/{DLL_NAME}", "destination": DLL_NAME, "sha256": dll_sha},
        ],
        "patches": [],
    }


def main() -> int:
    if "--no-build" not in sys.argv:
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                        str(ROOT / "scripts" / "build_vvfp_big_window.ps1")], check=True)
    sha = hashlib.sha256(DLL.read_bytes()).hexdigest().upper()
    for game in GAMES:
        out = ROOT / "data" / f"{row_id(game)}_feature.json"
        out.write_text(json.dumps(row(game, sha), indent=2, ensure_ascii=False) + "\n", encoding="utf-8",
                       newline="\n")
        print(out.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
