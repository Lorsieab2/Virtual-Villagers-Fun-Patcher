"""A temporary folder's shortest spelling, for tests of the save's own folder.

The save's own folder is used only when its path fits the games' MAX_PATH (src/vv_save_layout.py
`_fits`); otherwise the older layout is.  Tests that build save folders under TEMP and expect the
save's own folder would, under a long TEMP, quietly test the older layout instead and fail.  Rooting
them at the temp folder's 8.3 short name (Windows, where the volume keeps them) keeps the paths the
product measures short; it is the same folder, so cleanup is unchanged.  Tests only.
"""
from __future__ import annotations

import sys


def short_spelling(path: str) -> str:
    """``path`` under its 8.3 short name on Windows where the volume keeps one, otherwise as given."""
    if sys.platform != "win32":
        return path
    try:
        import ctypes

        buffer = ctypes.create_unicode_buffer(1024)
        length = ctypes.windll.kernel32.GetShortPathNameW(str(path), buffer, len(buffer))
    except (AttributeError, OSError):
        return path
    return buffer.value if 0 < length < len(buffer) else path
