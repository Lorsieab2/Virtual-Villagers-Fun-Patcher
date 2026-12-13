# Custom save folder location: plan

Status: **approved for building, option (a).** The owner answered the open questions on 2026-12-11 (section 11).
The first build (phase 1, section 10) is on branch `laptop/custom-save-folder`.

The owner, 2026-12-11:

> Custom Save Folder Location for each of the games or all of them. The default location = Documents\LDW\(Game
> Name) but I would like players to have the ability to select their own locations.

This plan is written for every LDW-engine patcher. The Virtual Families and Fish/Plant Tycoon patchers are expected
to copy it, so sections 1-8 and 10 talk about "the game" and "the engine". What is specific to Virtual Villagers
1-5 is in section 9, and section 8 lists what each copying patcher must re-check in its own games.

## Summary

- Setting a save folder is optional, per patched copy of a game. With nothing set, the game saves where it always
  has (`Documents\LDW\<game>`) and runs exactly as it does today.
- **Option (a)**: the player picks a folder, and the game makes its usual `LDW\<game>` folders **inside** it: pick
  `D:\My Saves`, and the saves go to `D:\My Saves\LDW\<game>`. The picked folder only replaces the "Documents" part.
  One folder can serve every game, because each game keeps its own `LDW\<game>` folder inside it.
- A new companion DLL, started first by the existing startup loader, answers every one of Windows' "where is
  Documents?" lookups with the picked folder for the whole game process, or none of them. The game and every
  patcher companion follow it. No executable is edited. When the folder cannot be used, the game saves in
  Documents for that session, and the player is told once at start.
- Changing the save folder is a **settings-only** change: a fast re-patch rewrites one small settings file per
  patched copy and nothing else, with no executable re-patch and no companion reinstall (section 2.4).
- Every patcher tool finds the save folders through **one** Python resolver (`src/vv_save_folder.py`), and every
  companion cuts the executable's name with **one** native helper (`native/shared/exe_stem.h`). Both cut at the
  **first** dot, as the game does.
- Existing saves are never moved or deleted automatically. When the folder changes, the patcher offers to **copy**
  them, and the originals stay where they were.

## For other patchers: the same approach everywhere

The owner, 2026-12-11: "re the custom save folder: all patchers MUST use the SAME APPROACH!" The Virtual Families
and Fish/Plant Tycoon patchers copy PR #994 (phase 1) and PR #996 (phase 2) as they are. What must be the same:

1. **The redirect** (`native/vvfp_save_folder/`: `vvfp_save_folder.c`, `save_root.h`, the `.def`). The owner's
   "Full coverage" decision (2026-12-11, every patcher):
   - It hot-patches **every Documents lookup** shell32 has, for the whole game process: `SHGetSpecialFolderPathA`,
     `SHGetSpecialFolderPathW`, `SHGetFolderPathA`, `SHGetFolderPathW`, `SHGetKnownFolderPath`,
     `SHGetKnownFolderIDList`, `SHGetSpecialFolderLocation` and `SHGetFolderLocation` (the 5 padding bytes and the
     `mov edi, edi` entry become `jmp handler` and `jmp $-5`; the original is entered past them).
   - **All or none.** The seven bytes of every entry are written by the shared writer,
     `native/shared/install_sites.h` (`vvfp_install_sites`), the one way any companion writes code: every entry is
     checked, and made writable, before any is written; if one is not a hot-patch point, or cannot be made
     writable, none is patched and the game runs stock. (Two entries can share a page: the protections are put
     back, in reverse order, only after all are written.) An entry another module of the process already
     hot-patched the same way (`jmp $-5` after `jmp handler`) is chained: a lookup the companion does not answer
     goes on to that module's handler, as it did before. A lookup this Windows
     does not export at all (`SHGetKnownFolderIDList` before Windows 8) has no caller to miss and is skipped. No
     import-table fallback.
   - Only the **current user's Documents** is answered: `CSIDL_PERSONAL` (`(csidl & ~0xFF00) == 5`, any
     `CSIDL_FLAG_*`) or `FOLDERID_Documents`, with no token (`NULL`; `-1` is the Default User and goes to Windows).
     Every other folder goes to Windows.
   - **W** answers are the save root as picked. **A** answers are its exact ANSI spelling (`WC_NO_BEST_FIT_CHARS`,
     no lost characters), else its 8.3 short name (`GetShortPathNameW`) spelled exactly. `SHGetKnownFolderPath`
     returns a `CoTaskMemAlloc` copy; the three item-ID-list forms return shell32's `ILCreateFromPathW` of the root
     (both freed by the caller as Windows' own answers are). The game adds `\LDW\<stem>`.
   - A missing root is made again, with its missing parents, at every lookup, like the stock game.
   - **On any failure, stock Documents, a log line and ONE notice at start.** At start the companion reads the
     choice, makes the root, finds its ANSI spelling and installs the hooks; if any step fails (an unusable choice
     file, a root that cannot be made or reached, no ANSI spelling or short name, a hook that cannot be installed),
     nothing is patched, the reason goes to the log, and the player sees once: "Your chosen save folder couldn't be
     used; this session saves to Documents\LDW\<game>." If the root stops being usable during play (a drive
     unplugged, a remade folder that lost its short name), every later lookup goes to Windows for the rest of the
     session, together, and that is logged (no window during play).
   - **Patcher-neutral, copied byte for byte.** The companion includes only `<windows.h>`, its own `save_root.h`
     and the shared writer `../shared/install_sites.h` (copied too, where a patcher lacks it), and names no game or
     patcher. It finds its files beside itself, named after its own DLL: the choice is
     `<its name>.txt` and the log `<its name> Log.txt`. So the only difference between patchers is the DLL's file
     name, which is the choice-file prefix: "VVFP Save Folder.dll" reads "VVFP Save Folder.txt" here; a patcher
     that names it "VFFP Save Folder.dll" gets "VFFP Save Folder.txt". The export is
     `VvfpStartup(int game, unsigned shipped)` (`__stdcall`), which the patcher's startup loader calls.
     `tests/test_save_folder_companion.py` checks the neutrality and, with any installed MSVC, every hook,
     all-or-none, the CSIDL/FOLDERID filter, the item-ID-list forms and the notice.
2. **The choice file**: `<prefix> Save Folder.txt` beside the companion in the patcher's files folder (beside the
   executable). UTF-8, a byte-order mark skipped, `key=value` lines, `;` comments and blank lines ignored,
   `version=1` and `folder=<save root>` required; an empty `folder=` or no file is Documents; any other version, a
   relative or over-long path (150 characters), or a file that does not parse is unusable (the start notice).
   Written atomically (a temporary file, then a replace). Reader: `native/vvfp_save_folder/save_root.h`; the Python
   reader and writer follow the same rules. The file is at most 16,384 bytes (`SAVE_ROOT_FILE_CAP`).

   **The start notice in the copy's language** (the main VV chat's decision, 2026-12-12; the companion stays
   patcher-neutral). Two optional lines follow `folder=`:

       notice_title=<the notice's title, translated>
       notice_text=<its words, translated; the first %s is the folder this session saves in>

   - Each patcher writes them, UTF-8 and already translated through its own translation lookup, in the copy's
     in-game language (here: the copy's `Translation.txt`, `vv_save_folder.notice_for`). It writes them whenever it
     writes the choice file, and rewrites them, the folder unchanged, whenever the copy's language changes
     (`vv_save_folder.refresh_notice`, from `vv_translations.apply_choice`). English, or a string with no
     translation, writes no line.
   - Escapes: a line break is `\n`, a backslash `\\`; nothing else is escaped (a tab is written as a space; any
     other control character, and the line is not written).
   - Caps, in wide characters (UTF-16 units): the title 64, the text 1,024, counted after unescaping. A longer
     string is not written.
   - The companion (`save_root_notice` in `save_root.h`) uses a line only when it is there, non-empty, valid UTF-8,
     has no other escape and no raw control character, and fits its cap; it fills the first `%s` with
     `Documents\LDW\<game>`, adds the chosen folder on its own line, and shows the box with the W API. Any other
     line, or no line, shows its own English: "Save Folder" and "Your chosen save folder couldn't be used; this
     session saves to %s.". The lines never decide the choice: a bad one never stops the redirect. `version=1`
     stays (nothing had shipped).
   - The English is a translation template row (`vvfp.save_folder/vvfp_save_folder.give_up_at_start.s0` and
     `.s1`), so translators see it; the log stays English.

   **The save root used before** (the owner, 2026-12-12, for Copy Everything Here Now: section 6). A switch writes
   one more optional line, `previous=<the save root in use before it>` (empty = Documents). The companion ignores
   it, as it ignores every key it does not know; only the patcher reads it. A line that is not an absolute folder is
   "not known".
3. **The load order**: the startup loader starts the save folder companion **first**, before the Origins companion
   and every other one, and only when the choice file exists. It uses no companion bit. The companion's
   `VvfpStartup` does the hot-patch before `WinMain` runs.
4. **The name cut**: the engine ends the save folder's name at the **first** dot of the executable's file name.
   Native code cuts with `native/shared/exe_stem.h` (`vv_exe_stem_a`, `vv_exe_stem_w`, `vv_exe_stem_span_a`);
   `tests/test_exe_stem.py` fails on any other cut in shipped native code.
5. **The Python resolver** (`src/vv_save_folder.py`): `exe_stem`, `read_choice` / `parse_choice`, `write_choice` /
   `choice_text`, `normalize_root`, `save_root_for`, `save_folder_for`, `remember_roots` / `ldw_folders` (every save
   tool searches Documents' LDW **and** every picked root's), `check_root` (the checks when a folder is picked:
   refused when the game could not write it, or when its name has no exact ANSI spelling and no 8.3 short name;
   the one-line OneDrive note), `inventory` / `plan_switch` / `clash_lines` / `apply_switch` / `switch_log`
   (item 6),
   `is_backup_folder` (every scan skips Save Folder Backups) and `last_problem` (the companion log's last line,
   shown in the window). The window is `src/vv_save_folder_window.py`.
6. **The switch** (section 6 is the whole rule): only while the game is closed; **every file the game and the
   patcher keep for the copy** (section 6's inventory: the save folder with everything in it, the folder older
   companions named up to the executable's last dot, and the copy's earlier Save Folder Backups from every known
   root) is copied to the new root automatically, in the same layout under `LDW`; same-named files that differ get
   ONE question per switch (use the ones being copied / keep the ones already there / Cancel), and are first backed
   up to `<new root>\LDW\Save Folder Backups\<game> <yyyy-mm-dd hh-mm>\` and verified; identical ones are left
   as they are; every copy is verified (size and SHA-256); the choice file is written only after all of it
   verified, with `previous=`; nothing is ever deleted or moved; every step is logged; every scan skips Save Folder
   Backups. **Copy Everything Here Now** runs the same copy again, from the `previous=` root to the one in use,
   without switching.

What each patcher changes in its own code:

- Its startup loader starts the save folder companion first, when the choice file is there (item 3).
- Every companion that cuts the executable's name cuts with `exe_stem.h` (item 4). Nothing else changes in the
  companions: they ask Windows for Documents as before, and the redirect answers them.
- Every Python tool that builds or scans a save folder goes through the resolver (item 5): no `Path(exe).stem`, no
  `Documents / "LDW"` of its own.
- The patcher ships the companion with every build that has the loader, writes the choice file only when a folder
  is given (a re-patch keeps the copy's own file), and lists it among its setting files.
- It writes the notice lines in the copy's language with the choice file, and rewrites them when the copy's
  language changes (item 2): its own translation lookup, the same escapes and caps. Its template has the two
  English rows.
- It copies `native/vvfp_save_folder/` byte for byte (and `native/shared/install_sites.h`, if it lacks it) and only
  names the DLL `<its prefix> Save Folder.dll`.
- Its save-folder window switches folders as in item 6, and its save tools skip `LDW\Save Folder Backups`.
- Its inventory lists every place its game and its own tools keep files for a copy (section 6, "What a switch
  copies"), with a test per place; its window has Copy Everything Here Now, its label a template row.
- First check that the game finds Documents through one of the eight lookups (section 8).

## Terms

- **Save folder**: the folder that holds one game's saves, the game's own log, and everything the patcher keeps
  about those saves. Today it is `<Documents>\LDW\<stem>`.
- **Stem**: the game executable's file name with the extension removed, as the game itself removes it (section 1:
  the Virtual Villagers games cut at the *first* dot). A renamed executable (for example "... - Modded.exe") has its
  own stem, and so its own save folder.
- **Install**: one game executable the patcher manages. Two installs of the same game with different stems already
  have different save folders today.
- **Default folder**: `<Documents>\LDW\<stem>`, with Documents as Windows reports it (which may be inside OneDrive).
- **Save root**: the folder the player picked, standing in for Documents. The save folder is
  `<save root>\LDW\<stem>`.
- **Choice file**: the small per-install settings file that records the install's save root, "VVFP Save Folder.txt" in
  the patcher's files folder beside the executable (section 2.3).

## 1. What the games do today (the engine)

Static analysis of copies of the five Virtual Villagers executables (section 9 has the per-game detail). The main
PC found the same pattern in Fish Tycoon and Plant Tycoon.

The engine has **one function** that builds every save-folder path, `SavePath(file, installFolder)`:

1. `GetModuleFileNameA` gives the executable's path; the file name is taken after the last backslash and cut at the
   **first** dot, giving the stem.
2. When `installFolder` is 0: `SHGetSpecialFolderPathA(NULL, buf, CSIDL_PERSONAL, TRUE)`, then
   `CreateDirectoryA("<Documents>\LDW")` and `CreateDirectoryA("<Documents>\LDW\<stem>")` (their results ignored),
   then `\<file>` is appended.
3. When `installFolder` is 1, **or when `SHGetSpecialFolderPathA` fails**, the executable's own folder is used
   instead: the game silently saves into its install folder if Windows cannot report Documents.
4. The result is a 512-byte static buffer, rebuilt (and both folders re-created) for **every** file operation.

Only two kinds of file reach the Documents branch: the save slots (`"%s%d.ldw"`, the prefix being the game's title)
and the game's own log `ldwLog.txt`. Settings (`ldw.ini`, read with `GetPrivateProfileIntA/StringA`), images,
sounds and fonts all come from the install folder.

The save manager opens slots with the C runtime: load is `fopen(..., "rb")`; save first does
`remove(<slot + 20>)` and `rename(<slot>, <slot + 20>)` (a one-deep backup kept as slot number + 20), then
`fopen(..., "wb")`; delete is `remove(<slot>)`. The C runtime is **statically linked**, so these become
`CreateFileA`, `DeleteFileA` and `MoveFileA` calls through the **executable's own import table**. No save or log
access goes through SDL, FMOD or any other DLL, and the games import no wide (`W`) file API, no `FindFirstFileA`,
no `SHGetFolderPath` and no `SDL_GetPrefPath`.

What follows from this:

- Every save-folder access of the game passes through four imports of the executable: `CreateFileA`,
  `CreateDirectoryA`, `DeleteFileA` and `MoveFileA` (plus `GetFileAttributesA`, which the games use only for
  unzipping, but which a hook should cover anyway).
- Every one of them starts with the same prefix, `<what SHGetSpecialFolderPathA returned>\LDW\<stem>`.
- The game asks for Documents once per file operation, so a hook installed before `WinMain` sees every one.

## 2. What the player sees (patcher GUI)

### 2.1 The setting

A **Save Folder** setting in the patcher, for each patched copy it makes (each patched executable keeps its own
choice):

| Game (patched copy) | Saves go to | |
|---|---|---|
| A New Home - Modded | Documents\LDW\Virtual Villagers - Modded (default) | [Change...] [Open] |
| The Lost Children - Modded | D:\My Saves\LDW\Virtual Villagers - The Lost Children - Modded | [Change...] [Open] [Use Default] |

- **Change...** opens a folder picker. The player picks the folder that stands in for Documents (`D:\My Saves`), and
  the row shows where the saves will actually go (`D:\My Saves\LDW\<game>`), so nobody is surprised by the `LDW`
  level.
- **Use Default** clears the choice: the copy saves in Documents again.
- **Open** opens the save folder in File Explorer (creating nothing).
- Picking the same folder for several games is fine, and is the way to keep "all my games" in one place: each game
  still has its own `LDW\<game>` folder inside it.

### 2.2 When the player picks a folder

1. The folder is checked (section 7): it exists or can be created, it can be written, it is not inside a game
   install, it is not itself an `LDW` folder or inside one, its path is short enough, and the game can reach it
   through its ANSI calls (section 7.4).
2. A problem is shown in plain words and the choice is not saved. A removable or network drive gets no warning
   when it is picked (if it is not connected when the game starts, section 7.1 applies). OneDrive folders are
   allowed, with the owner's one-line note that cloud syncing can briefly lock save files.
3. Everything in the folder in use is copied and verified (section 6), with one question when the new folder
   already holds files of the same name.
4. The choice is saved, and it applies the next time the game starts. If the game is running, the patcher says so
   and asks the player to close it first (the same check the patcher already does before writing files beside the
   executable).

### 2.3 Where the choice is kept

- **The choice file is the source of truth for each install**: "Virtual Villagers Fun Patcher Files\VVFP Save Folder.txt"
  in the patcher's files folder beside the executable. The companion, every native helper and the Python resolver
  read it; nothing else decides where an install saves. It is per install, so a renamed or copied install never
  inherits another's folder by accident, and it travels with the install.
- Its format is UTF-8 text (a byte-order mark is accepted and ignored), `key=value` lines, `;` comment lines ignored:

  ```
  ; Virtual Villagers Fun Patcher: this install's save folder. Change it in the patcher.
  version=1
  folder=D:\My Saves
  ```

  `folder` is the absolute save root (the folder that stands in for Documents; the game adds `\LDW\<stem>`). An
  empty `folder=` means the default (Documents). An unknown `version`, or a file that cannot be parsed, is reported
  and never guessed at (section 7.1); a **missing** file means the default.
- The patcher writes it when the player picks a folder (the Save Folder window) or when a patch is given one,
  atomically: a temporary file in the same folder, then a replace. A re-patch keeps the copy's own file. No file
  means the default, and then the loader does not even load the companion.
- The patcher window remembers the save roots picked (`save_roots` in its settings), only so the save tools also
  search their LDW folders. The choice file always decides where a copy saves; the window shows what it says.

### 2.4 Changing the folder is a settings-only re-patch

The owner, 2026-12-11 (all chats): "repatching to change settings should be faster than a fresh patch of all games.
should probably cache the settings somewhere." (The general mechanism is `docs/wip/fast-repatch-plan.md`, being
written on the main PC; this section is what the save folder needs from it.)

- **The companion ships with every patched build that ships a companion** (that is, every build with the startup
  loader), whatever folder is chosen. "VVFP Save Folder.txt" is written when the player picks a folder (the Save
  Folder window) or when a patch is given one; a re-patch keeps the copy's own file. With no file the loader does not
  even load the companion; with `folder=` empty it loads, finds nothing to do and installs no hook. Either way the
  game runs exactly as today. So switching between the default and a custom folder never
  changes which DLLs a build has, what the loader stub carries, or any byte of the executable.
- **A save-folder change therefore re-patches by rewriting only the choice file** of each affected install: one
  install for each patched copy whose choice changed.
  No executable is re-patched, no companion DLL is copied again, nothing else beside the executable is touched. The
  fast re-patch compares the new settings with the cached ones; when the only difference is the save folder, this
  is all it does.
- The switch's copy (section 6) and the folder checks (section 7) still run first; they read the old folder from the
  current choice file.
- The change applies the next time the game starts. If that install's game is running, the patcher asks the player
  to close it first and writes nothing until then.
- **How it is read at startup**:
  - The companion reads the choice file **once**, in its `VvfpStartup`, before `WinMain` (it is started first;
    section 3), through the shared helper (section 4). It never re-reads it while the game runs, so a change made
    mid-game cannot split one session's saves between two folders.
  - Every other companion gets the folder from the same helper, which caches the first read for the whole process,
    so all of them agree with the companion.
  - The Python resolver (section 5) reads the choice file of an install each time a tool asks for its folder (it is
    a few bytes; no cache to go stale), and lists installs from the patcher's settings cache.
- An install patched by an older patcher build has no save-folder companion. The first save-folder change on such an
  install needs one ordinary re-patch to add it; from then on, every change is settings-only. The GUI says so.

## 3. How the game is pointed there (a companion DLL, never an exe edit)

A new companion, **"VVFP Save Folder.dll"**, built from `native/vvfp_save_folder/`. Nothing in any executable
changes for this feature: it uses the startup loader the patcher already adds, which loads companions by full path
from the patcher's files folder and calls their `VvfpStartup(game, shipped)` before the game's `WinMain`, before the
window, the title screen and the first save access.

- The loader must start **this companion first**, before the Origins companion and every other companion, so that
  everything after it sees the chosen folder. That is a change to `native/vvfp_startup/vvfp_startup.c` (a DLL): it
  starts "VVFP Save Folder.dll" first whenever "VVFP Save Folder.txt" is in the patcher's files folder. No companion bit
  is used (the words are full or nearly full); the settings file the patcher writes for every patched copy is the
  gate, and it travels with the copy.
- Every patched build that has the startup loader ships it, on the default folder too, where it stays idle
  (section 2.4), so changing the folder later never needs an executable re-patch.
- If the companion is missing or fails to load, the game uses the default folder, exactly as today; the patcher's
  tools then still read the chosen folder, so the patcher's **Check** (or the next patch) must report "the game is
  not using your save folder" rather than leave the two silently apart.

Two ways to do the redirect were weighed; the owner chose **(a)** (section 11), and every patcher uses it.

### Option (a): replace "Documents" (chosen)

The companion answers Windows' "where is Documents?" with the folder the player picked; the game still appends
`\LDW\<stem>`.

- At `VvfpStartup` the companion hot-patches all eight of shell32's Documents lookups, or none (the "For other
  patchers" section, item 1, is the whole rule).
- Every module in the process, the game and every companion, then gets the save root for the current user's
  Documents; every other folder goes to Windows.
- The companion does nothing (installs no hook, writes no log) when the choice file is missing or `folder=` is empty.

### Option (b): rewrite the save-folder prefix (rejected)

Hooking the game's own file calls (`CreateFileA` and the rest) and rewriting `<Documents>\LDW\<stem>` to an exact
folder was rejected (the owner, section 11): it needs every engine's file imports, and companions would not
follow it. No patcher builds it.

## 4. One shared native helper

Under option (a) the companions need no knowledge of the choice: they ask Windows for Documents as before, and the
redirect answers them. What they share is the name cut:

1. **`native/shared/exe_stem.h`** cuts the executable's file name at its **first** dot, as the engine does. Before
   phase 2, `save_folder.c`, `save_data_path.h` and most companions cut at the last dot (VV2 Origins Icons stripped
   only ".exe"), so an install named "Virtual Villagers 2.1 Modded.exe" saved in `LDW\Virtual Villagers 2` while the
   companions wrote to `LDW\Virtual Villagers 2.1 Modded`. The owner approved the fix (section 11).
2. Every companion and shared header that builds a path under LDW cuts with it (section 9.3 lists them; phase 2,
   PR #996).
3. **`tests/test_exe_stem.py`** fails when a shipped native source that asks for Documents does not cut with the
   helper, or keeps a cut of its own; it also compiles the helper at `/W4 /WX` and runs it.
4. `native/vvfp_save_folder/save_root.h` reads the choice file for the companion; nothing else in native code
   reads it.
5. The test harnesses keep `harness_redirect_documents.h`, which points the whole harness process's Documents at a
   throwaway folder. `tests/test_save_folder_companion.py` builds the companion from source and checks all eight
   answers in a host program (no file, an empty folder, a custom root, a non-ANSI root, a missing drive, an
   unusable file, an entry already changed by someone else, a root lost during play).

## 5. Every patcher tool that reads saves follows the choice

`src/vv_save_folder.py` answers "the save folder of this copy" from the copy's choice file (`save_folder_for`) and
"every LDW folder a game may save in" (`ldw_folders`: Documents' first, then every save root the patcher window
remembers). `vv_save_backup.find_save_folders`, which Back Up Saves, Restore Saves, Copy Player Slot and the other
save tools use, searches all of them; so do the Picture tools and the VV2 totem store. The patcher's older
`VVFP_LDW_SAVE_ROOT` test override is unchanged.

## 6. Switching folders: everything is copied, verified, and nothing is deleted

The owner, 2026-12-11 (every patcher): "anything that normally goes in the default saves folder gets copied to the
"custom" one", and, for files already there, "Ask each time". Then, 2026-12-12: "how about existing files and
backups and everythng? i want that too!": every file the game and the patcher keep for the copy, wherever it is,
and a button that copies again at any time. A switch is picking a folder, going back to the default, or going from
one folder to another; each works the same way, from the save root in use to the new one.

### What a switch copies (the inventory)

Everything below is found under the save root's `LDW` folder and copied to the new root's `LDW` in the **same
relative layout** (`vv_save_folder.inventory`; `tests/test_save_folder.py` `InventoryTests` has a test per row).
`<stem>` is the executable's name up to its first dot, as the engine cuts it.

| Where, under `<root>\LDW\` | What it is | Written by |
|---|---|---|
| `<stem>\<save><N>.ldw` | the save slots | the game |
| `<stem>\<save><N + 20>.ldw`, `<stem>\<save><N + 40>.ldw` | each slot's two older generations (slot + 20, slot + 40) | the game |
| `<stem>\ldwLog.txt` | the game's log | the game |
| `<stem>\Virtual Villagers Fun Patcher\Save <N>\Logs\...` | each save's logs: statistics, elders, the family tree, the retroactive logs, births, deaths and the rest | the companions, the patcher's log tools (`vv_save_layout.py`) |
| `<stem>\Virtual Villagers Fun Patcher\Save <N>\Data\...` | each save's `.dat` sidecars (masks, faith, the Heathen Tribe's puzzles and top-ups, purchases, cross-checks...) | the companions (`native/shared/save_data_path.h`) |
| `<stem>\Virtual Villagers Fun Patcher\Custom Island Events\` | the Custom Island Event library | `vv_cie_graph.library_folder` |
| `<stem>\Virtual Villagers Fun Patcher Logs\`, `<stem>\Virtual Villagers Fun Patcher Data\` | the older layouts, still read | older builds |
| `<stem>\vv1_parents_<N>.dat`, `vv1_doublers_<N>.dat`, `vvfp_masks_<N>.dat` ... | the oldest loose sidecars, still read | older companions |
| `<stem>\Backups\<yyyy-mm-dd hhmm>\`, `<stem>\Backups\Backups Index.txt` | Back Up Saves' backups and their index (and Restore's "(before restore)" ones) | `vv_save_backup.py` |
| `<stem>\` anything else | every other file and folder in the save folder | — |
| `<the executable's name up to its LAST dot>\` (when that is another folder) | what older companions wrote when they cut the name at the last dot (`paid_purchases.h`, `crosscheck_bridge.h` before #996) | older companions |
| `Save Folder Backups\<stem> <yyyy-mm-dd hh-mm>[ (n)]\` | the backups earlier switches made: from the root in use **and** from Documents' and every remembered root's `LDW` | `vv_save_folder.apply_switch` |

A file found twice (the same backup name under two roots) is copied once, from the root in use first. Nothing of
another game or another copy is taken (another `<stem>`, or another game's `Save Folder Backups` entries).

**Not copied, because it does not depend on the save root**: the patcher files folder beside the executable (the
choice file, the switch log, the companions' logs, `Translation\`, the settings), `Picture Studio Pictures` beside
the patcher, the PNGs Picture Studio saves wherever the player picks, and the unpatched game's own
`Documents\LDW\<title>` (another executable, which always uses Documents). They stay in use as they are.

### The rules

1. **Only while the game is closed.** The patcher refuses while the copy's executable is running.
2. **Everything in the inventory is copied**, automatically; there is no Yes/No offer.
3. **Files of the same name already in the new root: identical ones are left as they are** (counted, not asked
   about, not copied). **Different ones: ONE question per switch**, never one per file. It is a Windows message box
   that lists them, grouped (a file of the save folder, or a folder with its file count: one of the save folder's,
   the last-dot folder, `Save Folder Backups`), with the dates of both copies where they can be read. It offers:
   - **Yes**: use the files being copied (they replace those files);
   - **No**: keep the ones already in the new root;
   - **Cancel**: switch nothing.
4. **Either way, the new root's different files of the same name are first copied** to
   `<new root>\LDW\Save Folder Backups\<stem> <yyyy-mm-dd hh-mm>\`, in the same layout under `LDW` (a second backup
   in the same minute, or a name one of the copied backups already has, gets " (2)"), and each copy is verified
   (size and SHA-256).
5. **Then every file is copied and verified** (size and SHA-256), through a temporary file and a replace, either
   replacing the different same-named files or skipping them, as answered.
6. **Only then is the choice file written**, with `previous=` the root that was in use. Any failure (a backup or a
   copy that cannot be made or does not verify) stops the switch: the choice file is not written, the game keeps the
   root in use, and the patcher lists what failed and where the backups are.
7. **Nothing is ever deleted or moved.** The root in use is only read and stays as a backup; a replaced file's
   older copy is in Save Folder Backups. The patcher says plainly where the originals and the older copies are.
8. **Everything is logged** in `VVFP Save Folder Switch Log.txt` in the copy's patcher files folder (each switch,
   the counts copied, identical and different, the backup folder, the answer, every failure, a cancel).
9. **Save Folder Backups is never a save folder.** It sits in `LDW` beside the games' folders, not inside one, and
   every resolver scan skips it (`is_backup_folder`).

### Copy Everything Here Now

A button in the Save Folder window (the label is template row `vvfp.gui/save_folder.copy_now`). It runs the same
copy at any time **without switching**: from the root named by `previous=` to the root in use, for files made in
the old root later (an old shortcut that still ran the copy there, a backup taken there). The same rules: the game
closed, the same inventory, identical files left, ONE question for different ones (its Cancel is "copy nothing"),
those backed up first, every copy verified, nothing deleted, all logged with the prefix "Copy Everything Here Now:".
The choice file is not touched. A choice written before `previous=` existed, with a folder chosen, copies from
Documents; with no earlier root known it says there is nothing to copy. The result is a plain message box (copied,
identical, kept, where the backup is), and a failure says the copy is not complete and the originals are untouched.

Restore Original Game (or anything else that returns the install to vanilla) makes the vanilla game use Documents
again; the player can switch back to the default first, the same way.

## 7. Edge cases

### 7.1 The folder is missing when the game starts

A removable or network drive is not connected, or the folder was renamed or deleted.

- **It is made again, with new saves in it, like the stock game does** (the owner, section 11): the companion creates
  the save root with any missing parents, and the game then makes `LDW\<game>` inside it and starts fresh, exactly as
  the stock game does when its own folder is gone. No prompt.
- If it truly cannot be created (the drive is gone, or there is no write permission), nothing is redirected: the
  game saves in Documents, as the stock game would, the reason is logged, and the player is told once at start
  (the owner's "Full coverage" decision, 2026-12-11: never silently). The patcher's Save Folder window shows the
  log's last line.

### 7.2 No permission to write

- The patcher checks when the player picks the folder: create a uniquely named probe file, write, read back, delete.
  A folder that fails is refused with the reason.
- At start the companion checks that the folder exists or can be made and that the game can spell it (as in 7.1);
  a folder that exists but later lost its write permission makes the game's own save fail as it would in
  Documents. A write probe at every
  lookup would touch the folder on each of the game's many Documents lookups.
- Folders under `Program Files` (or any folder Windows virtualizes for non-administrators) are refused: Windows
  would quietly redirect the writes to the VirtualStore, and the player would never find the saves.

### 7.3 OneDrive and other synced folders

- Documents itself may already be in OneDrive (Known Folder Move). That changes nothing in this plan: the default
  is still whatever Windows reports, and the companion's fallback is exactly what the real call returns.
- A chosen folder under OneDrive is **allowed, with a short note** in the picker that cloud syncing can briefly lock
  save files (the owner, section 11). Known risks for the test list: files that are "online-only" make the game wait
  while they download, and playing on two computers at once can create conflict copies of a slot file.
- The patcher's atomic writes (write a temporary file, then replace) already retry when another process holds the
  file; sync clients do that briefly. Nothing new is needed, but the OneDrive case goes into the test list.

### 7.4 Non-ASCII paths (the games use ANSI "A" APIs)

- The choice file is UTF-8 and read with `MultiByteToWideChar(CP_UTF8, ...)`; the companion keeps the save root in
  UTF-16, and the W hooks return it as is, so wide-API companions and tools work with any folder name.
- The game asks through `SHGetSpecialFolderPathA`. The A hooks return the save root when it converts to the ANSI code
  page exactly (`WC_NO_BEST_FIT_CHARS`, no default character), else its 8.3 short name when that converts exactly
  (`GetShortPathNameW`; 8.3 names are ASCII), else nothing is redirected: the A and the W answers are both the real Documents, with the start notice.
- The patcher runs the same test when the folder is picked, and refuses a folder that has neither form (for example
  a Japanese folder name on a drive with 8.3 names turned off).

### 7.5 A folder inside the game's install

Refused. The install folder can be replaced by reinstalling, removed by the game's uninstaller, rebuilt by the
patcher, or virtualized by Windows when it is under `Program Files`; and the patcher's own files folder lives
there. Also refused, for the same reason: inside any other install the patcher knows, and the patcher's own folders.

### 7.6 Other cases

- **Several copies or games, one save root**: fine. Each copy's saves are in `<root>\LDW\<stem>`, and different
  copies have different stems (two copies with the same executable name already share a save folder today, in
  Documents too, and it stays that way).
- **An `LDW` folder (or a folder inside one) as the save root**: refused; it would make `...\LDW\LDW\<game>`.
- **A drive root** (`D:\`): allowed with a warning (it works, but it scatters files at the top of the drive).
- **Path length**: the chosen folder plus the longest path the patcher writes under it must fit `MAX_PATH` for the
  native companions (`save_data_path.h` measures this; its reserve, plus the deepest patcher layout). The patcher
  computes the limit and refuses a longer folder, with the number of characters to remove.
- **The executable is renamed after choosing**: the choice file stays with the install, so the custom folder still
  applies; the default (when no custom folder is set) follows the new stem as today.
- **Several copies of the game at once**: unchanged from today.
- **The game is already running when the setting changes**: the patcher asks to close it first (section 2.2).

## 8. What each copying patcher must re-check (Virtual Families, Fish Tycoon, Plant Tycoon)

The engine family is shared, but each game is checked on its own:

1. Does the save-path function match section 1 (Documents + `\LDW\` + the first-dot stem, and what fallback when
   Documents is not found)?
2. Which function does it ask for Documents? The redirect covers all eight of shell32's lookups; a game (or a DLL
   it saves through) that reads the registry or calls something else again is a question for the main VV chat,
   not a local change: every patcher keeps the same companion.
3. Are the eight shell32 entries hot-patchable on the 32-bit shell32 the game loads (the `mov edi, edi` entry after
   five padding bytes)? On Windows 11 they all are; `tests/test_save_folder_companion.py` checks it on the machine
   that runs it.
4. Which files live in the save folder (slots, backups, logs, photos, screenshots): all of them are copied.
5. Which companions and tools cut the executable's name themselves (they move onto `exe_stem.h` and the resolver).

## 9. Virtual Villagers 1-5 findings

### 9.1 The executables

Static analysis (pefile and capstone) of copies of the vanilla SDL2 builds; nothing was run, and no save was
opened. All five are 32-bit, image base 0x400000, with the C runtime statically linked. Addresses are virtual
addresses in the vanilla executables.

| Game | `SavePath` | its `SHGetSpecialFolderPathA` call | 512-byte path buffer | save-name builder (`"%s%d.ldw"`) | `remove` call (save manager) | `rename` call (save manager) | slot-file prefix |
|---|---|---|---|---|---|---|---|
| VV1 A New Home | 0x402930 | 0x4029BA | 0x48AEE8 | 0x402ED0 | 0x40312B | 0x4031A8 | "Virtual Villagers" |
| VV2 The Lost Children | 0x402BC0 | 0x402C4A | 0x4997C8 | 0x403160 | 0x4033BB | 0x403438 | "Virtual Villagers - The Lost Children" |
| VV3 The Secret City | 0x402CF0 | 0x402D7A | 0x4B30A8 | 0x403290 | 0x4034FB | 0x403578 | "Virtual Villagers - The Secret City" |
| VV4 The Tree of Life | 0x403040 | 0x4030DC | 0x4CB528 | 0x403670 | 0x40397D | 0x403A12 | "Virtual Villagers - The Tree of Life" |
| VV5 New Believers | 0x402FD0 | 0x40306C | 0x4DACE8 | 0x403600 | 0x40390D | 0x4039A2 | "Virtual Villagers - New Believers" |

The same in all five:

- `SavePath(file, installFolder)` is exactly the function of section 1: `GetModuleFileNameA` (510 characters),
  the last backslash, `strchr(name, '.')` (the **first** dot), `SHGetSpecialFolderPathA(NULL, buf, 5, TRUE)`,
  `CreateDirectoryA` of `\LDW` and of `\LDW\<stem>` (results ignored), and the install folder as the fallback.
- Its callers: eight with `installFolder = 1` (the image loader, `images\` and `..\images\`), one with
  `installFolder = 0` from the save-name builder, and three with `installFolder = 0` for `ldwLog.txt`. Nothing else
  reaches the Documents branch.
- The save manager: load `fopen(name, "rb")` and a check of the "ldwg" magic; save `remove(slot + 20)`,
  `rename(slot, slot + 20)`, `fopen(name, "wb")`; delete `remove(slot)`. So a slot N also has a one-deep backup
  `<prefix><N + 20>.ldw`, which the switch copies too.
- Imports that touch files: `CreateFileA` (the C runtime's `_sopen`, plus two zip-to-file paths of the bundled
  XUnzip that the game does not use: it only unzips to memory), `CreateDirectoryA` (`SavePath` and the XUnzip
  folder helper), `DeleteFileA` (`remove`), `MoveFileA` (`rename`), `GetFileAttributesA`, `SetFileTime` and
  `GetCurrentDirectoryA` (XUnzip only), `GetPrivateProfileIntA` (all) and `GetPrivateProfileStringA` (VV3-VV5) for
  section `ldw` of `ldw.ini` **in the install folder** (`ForceFullScreen`, `ForceWindowed`, `FullScreen`).
- Not imported by any of them: `FindFirstFileA`, `CopyFileA`, `RemoveDirectoryA`, `SHGetFolderPath*`,
  `SHGetKnownFolderPath`, `SDL_GetPrefPath`, or any wide file API. `SDL_RWFromFile`, `IMG_Load` and the FMOD loaders
  only ever get install-folder paths.
- VV4 and VV5 also import ADVAPI32 registry calls and ole32/OLEAUT32 (ATL hosting code). None of it touches the save
  folder.

All five games ask `SHGetSpecialFolderPathA(CSIDL_PERSONAL)`, so the redirect covers every save access.

### 9.2 Companion load order and the loader

- The patcher appends one small section to each executable it ships with companions (`_apply_startup_loader` in
  `src/vv_fun_patcher.py`). Its stub replaces the C runtime's `call WinMain`, loads "VVFP Startup.dll" from the
  patcher's files folder by full path, calls `VvfpStartup(game, shipped)` (or `VvfpStartupEx` with a second word)
  and then enters `WinMain`. That is before the window, the title screen, the slot menu, every load and the first
  `ldwLog.txt` write, so a hook armed there sees every save-folder access.
- `native/vvfp_startup/vvfp_startup.c` starts the game's Origins companion first, then the companions of
  `startup_companions.h` (first word, bits 1-29, **full**), `startup_companions_2.h` and `startup_companions_3.h`.
- The save folder companion is started by `vvfp_startup.c` before the Origins companion, when "VVFP Save
  Folder.txt" is in the patcher's files folder, and uses no companion bit (the lists are full or nearly full). The
  Origins companions ask for Documents themselves (9.3), so they start after the redirect is armed.
- The hot-patch is on shell32's entries, not on any import table, so it does not interact with the four companions
  that patch import tables (`vv1_parentage`, `vvfp_big_window`, `vvfp_fullscreen_mouse`, `vvfp_sharp_picture`); none
  of them hooks a Documents function.

### 9.3 Native code that finds the save folder itself

The shared helper `native/shared/save_folder.c` is already used by 35 files (the log exporters, Save Reset, Cause of
Death, Skin Tones, Original Look, Story Upgrades, Village Solidarity, the VV2 Totems and the shared per-save
headers). These build the path themselves instead, and all move onto the helper:

| Where | How it finds the folder | Used by |
|---|---|---|
| `native/shared/save_data_path.h` | `SHGetSpecialFolderPathA` + `\LDW\` + stem (last dot) | `vv1_parentage`, `vvfp_grave_masks`, `vvfp_heathen_aging`, `vvfp_heathen_life`, `vvfp_heathen_mausoleum`, `vvfp_vv3_both_factions`, `vvfp_vv4_fruit_supply`, and through `vv3_fruit_timers.h` `vvfp_vv3_trees_take_turns` and `vvfp_vv3_trees_together` |
| `native/shared/crosscheck_bridge.h` | `SHGetFolderPathW` + `\LDW\` | `vv1_origins_icons`, `vv3_full_mastery_candidate`, `vv4_origins_icons`, `vv5_task9_origins` |
| `native/shared/paid_purchases.h` | `SHGetFolderPathA` + `\LDW\` | `vv1_origins_icons`, `vv2_origins_icons`, `vv3_full_mastery_candidate`, `vv4_origins_icons`, `vvfp_story_upgrades` |
| `native/vv1_origins_icons/vv1_origins_icons.c` | `SHGetFolderPathA` (two places) + `\LDW\` | VV1 Origins |
| `native/vv1_parentage/vv1_parentage.c`, `vv1_crosscheck.inc` | `SHGetFolderPathA` + `\LDW\` | VV1 Parentage |
| `native/vv2_origins_icons/vv2_origins_icons.c` | `SHGetFolderPathA` + `\LDW\` | VV2 Origins |
| `native/vv3_full_mastery_candidate/vv3_full_mastery_candidate.c` | `SHGetSpecialFolderPathA` + `\LDW\` | VV3 Full Mastery ("VVFP VV3 Full Mastery Candidate.dll") |
| `native/vv4_origins_icons/vv4_origins_icons.c` | `SHGetSpecialFolderPathA` + `\LDW\` | VV4 Origins |
| `native/vv5_task9_origins/vv5_task9_origins.c` | `SHGetSpecialFolderPathA` | VV5 Origins ("VVFP Origins Icons.dll" for VV5) |
| `native/vvfp_faith_loss/vvfp_faith_loss.c` | `SHGetSpecialFolderPathA` | Faith Loss |
| `native/vvfp_faith_notice/vvfp_faith_notice.c` | `SHGetSpecialFolderPathA` | Faith Notice |
| `native/vvfp_game_log/vvfp_game_log.c` | `SHGetSpecialFolderPathW` + `\LDW\` + stem (**first** dot); reads the game's own `ldwLog.txt` | Game Log |
| `native/vvfp_grave_masks/vvfp_grave_masks.c` | `SHGetSpecialFolderPathA` | Grave Masks |
| `native/vvfp_last_names/vvfp_last_names.c` | `SHGetSpecialFolderPathA` | Last Names |
| `native/vvfp_number_names/vvfp_number_names.c` | `SHGetSpecialFolderPathA` | Number Names |

Some legacy-file readers in the Origins companions (`vv1_doublers_<N>.dat`, `vv1_parents_<N>.dat`, `vvfp_masks_<N>.dat`,
`v2_masks_<N>.dat`) build paths in the save folder root; they move too. Test harnesses (`*_harness.c`,
`harness_*.h`) keep calling the Documents functions; the guard test of section 4 exempts them.

Under option (a) every row of this table follows the save root without any change, because the companion
redirects Documents for the whole process. Moving them onto the helper is for the first-dot fix and for one rule
everywhere (phase 2, section 10), not for the redirect itself.

The stem rule is not consistent today: `vvfp_game_log.c` cuts at the first dot (like the game); `save_folder.c`
and `save_data_path.h` cut at the last dot.

### 9.4 Patcher tools that read or write the save folder

The tools' libraries already take the save folder as a parameter (`vv_log_tools`, `vv_family_tree`,
`vv_genealogy`, `vv_skin_tones`, `vv_copy_slot`, `vv_delete_slot`, `vv_move_slot`, `vv_move_to_save_folders`,
`vv_save_backup`, `vv_reconcile`, `vv_tribe_rename`, `vv_last_names`, `vv_original_look`, and the rest that read
`.ldw` files). The folders come from a handful of **finders**, and those are what change:

| Finder | How it finds the folder today | Used by |
|---|---|---|
| `vv_save_backup.documents_folder()` | `SHGetKnownFolderPath(FOLDERID_Documents)` | everything below that scans |
| `vv_save_backup.find_save_folders(title, documents)` | lists `Documents\LDW\<title> - Modded*` | Back Up Saves, Restore Saves, Backup Details, Rename Tribe, the log tools (Check / Repair), the startup questions, the Game Mechanics window, the family tree and genealogy window, the island event library, Copy Slot, the picture tools |
| `vv_pictures_common.save_folders(game, documents)` | `Documents\LDW\<title>` plus `find_save_folders` | Picture Studio and the picture tools |
| `vv_fun_patcher._ldw_save_roots()` and the functions built on it (`vanilla_save_folder_for`, `modded_save_folder_for`, `suggested_modded_save_folder`, `copy_vanilla_saves`) | `VVFP_LDW_SAVE_ROOT`, then `%OneDrive%` / `%OneDriveConsumer%` + `Documents\LDW`, then `~\OneDrive\Documents\LDW`, `~\Documents\LDW` | the expanded (256) build's save copy and its status |
| `vv_fun_patcher_gui._documents_folder()` | `SHGetFolderPathW(CSIDL_PERSONAL)`, then `~\Documents` | the after-patching folder confirmation (`Documents\LDW\<output exe stem>`) |
| `vv_vv2_totem_store.save_folder_of(exe)` | `SHGetFolderPathW(5)` + `LDW` + `Path(exe).stem` | the VV2 Totems removal warning |
| `vv_cie_library_window` (`save_folder`) | `documents_folder` + `find_save_folders` | the island event library |

What changes:

- One resolver module (for example `src/vv_save_folder.py`) answers `save_folder_for(exe)` (the install's folder:
  the custom one from settings, else the default with the game's first-dot stem) and `known_save_folders(title)`
  (every install's resolved folder for that game, plus what `find_save_folders` finds today under the default LDW,
  without duplicates). Every finder above becomes a thin call to it, and the scans stop being the only way a folder
  is found: a custom folder is never under `Documents\LDW`, so a scan alone would never list it.
- The patcher's settings keep, per install (its executable path), the custom folder. The tools read the same
  settings. The resolver is also how the tools learn which installs exist, so a custom folder is listed even when
  nothing has been saved there yet.
- `Path(exe).stem` (last dot) is replaced by the first-dot stem everywhere (the totem store, the folder
  confirmation).
- The tests' override stays: `VVFP_LDW_SAVE_ROOT` (the Python test root today) and, on the native side,
  `harness_redirect_documents.h` and `VVFP_HARNESS_LDW_DOCS`. There is no `VVFP_TEST_DOCUMENTS` on `main`.
- A guard test fails when any module other than the resolver calls the Documents APIs or joins `"LDW"` itself.

## 10. Build order

Phase 1 (this branch): everything the player sees, working end to end.

1. The companion (`native/vvfp_save_folder/`, "VVFP Save Folder.dll") and the loader change ("VVFP Startup.dll"
   starts it first); a test that builds it from source and checks all eight Documents lookups (default, custom,
   non-ANSI with and without a short name, a root that cannot be created, an unusable file, all-or-none, a root
   lost during play).
2. The Python resolver (`src/vv_save_folder.py`): the choice file, the first-dot stem, the save folder of a patched
   copy, and every save folder of a game for the tools; `VVFP_LDW_SAVE_ROOT` keeps working. Every finder of 9.4 goes
   through it, and the first-dot fix with a test.
3. The patcher: ship the companion with every build that has the loader, write "VVFP Save Folder.txt" when a
   folder is given, keep the copy's own file on a re-patch; the settings-only change of section 2.4 (the Save Folder
   window writes the file directly).
4. The GUI picker, the folder checks of section 7, the OneDrive note, the switch's verified copy (section 6).

Phase 2 (branch `laptop/save-folder-native`, its own draft PR): the native first-dot fix in `save_folder.c` and
`save_data_path.h`, and moving the 15 path builders of 9.3 onto the helper, with the native guard test. Under
option (a) phase 1 does not depend on it: every companion already follows the save root.

Binaries (the owner's two-computer rule, 2026-12-11): the laptop commits source only, compile-checked with its own
MSVC; the shipped DLLs ("VVFP Save Folder.dll", the rebuilt "VVFP Startup.dll" and phase 2's companions) are built
on the main PC with the pinned toolchain, which also writes `data/save_folder_companion.json` and re-pins
`STARTUP_LOADER_COMPANION`. Until then the patcher ships nothing new and builds exactly as before.

Testing in all five games (on copies of saves only, never the player's): default (unchanged behavior), a custom
root, a non-ASCII root, a OneDrive root, a missing drive, a read-only folder, a renamed executable, an executable
name with a dot.

## 11. The owner's answers (2026-12-11)

1. **Option (a)**: the player picks a folder, and the game makes its usual `LDW\<game name>` folders inside it (pick
   `D:\My Saves`, saves go to `D:\My Saves\LDW\<game name>`); the companion only replaces the Documents part, keeping
   wide-API handling so non-ANSI folders still work. (Relayed from the main VV chat; confirmed by the owner in the
   laptop chat: "follow whatever the main vv chat says". An earlier revision of this plan read a looser answer as
   (b); that reading is withdrawn.) Setting a folder is optional: "if nothing is set it goes to the game's defaults."
2. **Per patched copy**: "per patched exe". Each patched copy keeps its own choice.
3. **The first-dot bug**: "sure fix the first dot bug". Every resolver cuts the executable's name at the first dot,
   as the game does, with a test.
4. **A missing folder at game start**: "it remakes the folder with new saves in it like the stock game does now".
   Section 7.1.
5. **OneDrive**: allowed, with a short note in the picker that cloud syncing can briefly lock save files ("short
   note; tell vv chat and all chats too").
6. **The same approach for every patcher**: "re the custom save folder: all patchers MUST use the SAME APPROACH!"
   Then the owner's "Full coverage" decision (2026-12-11, relayed from the main VV chat), which supersedes earlier
   details where they differ: all eight Documents lookups or none; on any failure stock Documents, a log line and
   one notice at start (this replaces the earlier "a drive that is not connected: like stock, with no notice");
   the patcher refuses a folder with no ANSI form and no short name, or one that is not writable; the companion's
   source is patcher-neutral, so the other patchers copy it byte for byte.
7. **The switch copies everything**: "anything that normally goes in the default saves folder gets copied to the
   "custom" one" (no Yes/No offer; every file verified; the choice file written only after all verified; the
   originals never moved or deleted). Then **"Ask each time"** for files already in the new folder: one question per
   switch, a verified backup to `LDW\Save Folder Backups` first, and scans that skip it (section 6). Both
   2026-12-11, every patcher, relayed from the main VV chat.
8. **The start notice in the copy's language, written by the patcher** (the main VV chat, 2026-12-12, every
   patcher): anything shown to the player is translatable, and the companion stays patcher-neutral, so each
   patcher writes the translated title and words into the choice file (`notice_title=`, `notice_text=`; item 2 of
   "For other patchers") and the companion falls back to its English. The companion writes its hooks through
   `native/shared/install_sites.h`, the one writer every companion uses.
9. **The switch copies every file the copy has, and can copy again** (the owner, 2026-12-12: "how about existing
   files and backups and everythng? i want that too!", relayed by the coordinator, every patcher): the inventory
   in section 6 (the save folder with its backups and the patcher's files, the last-dot folder, earlier Save Folder
   Backups from every known root), and the Copy Everything Here Now button, under the same rules.

