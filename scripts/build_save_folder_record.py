"""Build "VVFP Save Folder.dll" (the player's save root, native/vvfp_save_folder) and write its companion record,
data/save_folder_companion.json (source, destination, SHA-256).

The owner (2026-12-11) asked for a save folder of the player's choosing for each game (docs/wip/
custom-save-folder-plan.md, option (a)).  The patcher ships this companion with every build that ships a companion
(vv_fun_patcher._attach_save_folder), never by a catalog record; VVFP Startup.dll starts it first when
"VVFP Save Folder.txt" is beside it.

One command after the DLL's source changes: this script builds it (scripts/build_vvfp_save_folder.ps1) and pins it.
--no-build pins what is already built.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DLL_NAME = "VVFP Save Folder.dll"
DLL = ROOT / "assets" / "save_folder" / DLL_NAME
RECORD = ROOT / "data" / "save_folder_companion.json"


def record(dll_sha: str) -> dict:
    return {"source": f"assets/save_folder/{DLL_NAME}", "destination": DLL_NAME, "sha256": dll_sha}


def main() -> None:
    if "--no-build" not in sys.argv[1:]:
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                        str(ROOT / "scripts" / "build_vvfp_save_folder.ps1")], check=True)
    dll_sha = hashlib.sha256(DLL.read_bytes()).hexdigest().upper()
    RECORD.write_text(json.dumps(record(dll_sha), indent=2) + "\n", encoding="utf-8", newline="\n")
    print("wrote", RECORD.relative_to(ROOT))


if __name__ == "__main__":
    main()
