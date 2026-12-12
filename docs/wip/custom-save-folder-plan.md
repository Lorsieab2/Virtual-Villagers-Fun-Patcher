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
- A new companion DLL, started first by the existing startup loader, answers Windows' "where is Documents?" with the
  picked folder for the whole game process. The game and every patcher companion follow it. No executable is edited.
- Changing the save folder is a **settings-only** change: a fast re-patch rewrites one small settings file per
  patched copy and nothing else, with no executable re-patch and no companion reinstall (section 2.4).
- Every patcher tool finds the save folders through **one** Python resolver, and the companions through one native
  helper (`native/shared/save_folder.c`). Both cut the executable's name at its **first** dot, as the game does.
- Existing saves are never moved or deleted automatically. When the folder changes, the patcher offers to **copy**
  them, and the originals stay where they were.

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
   (the main VV chat, 2026-12-11: a drive that is not connected is handled like the stock game, with no extra
   notice). OneDrive folders are allowed, with the owner's one-line note that cloud syncing can briefly lock save
   files.
3. If the old save folder holds saves, the copy offer appears (section 6).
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
- The patcher writes it for every install it patches (with `folder=` empty on the default), atomically: a temporary
  file in the same folder, then a replace. So the file always exists after a patch, and changing the folder only
  ever rewrites it.
- The patcher's own settings cache keeps each patched copy's choice, so the GUI can show and edit it and a fast
  re-patch can tell what changed (section 2.4). The cache is a copy for
  the GUI; when it and an install's choice file disagree (for example the player restored the install folder from a
  backup), the choice file wins and the GUI shows what it says.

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
- The copy offer (section 6) and the folder checks (section 7) still run first; they read the old folder from the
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
- Every patched build ships it, on the default folder too, where it stays idle (section 2.4). So every patched
  build has the startup loader, even when the player chose no other companion, and changing the folder later never
  needs an executable re-patch.
- If the companion is missing or fails to load, the game uses the default folder, exactly as today; the patcher's
  tools then still read the chosen folder, so the patcher's **Check** (or the next patch) must report "the game is
  not using your save folder" rather than leave the two silently apart.

The two ways to do the redirect were weighed; the owner chose **(a)** (section 11). (b) stays described here for
the patchers that copy this plan, and for a later reason to revisit it.

### Option (a): replace "Documents" (chosen)

The companion hooks `SHGetSpecialFolderPathA` so that `CSIDL_PERSONAL` answers with the folder the player picked;
the game still appends `\LDW\<stem>`.

- **How**: hot-patch shell32's own `SHGetSpecialFolderPathA/W` and `SHGetFolderPathA/W` for the whole process, the
  way `native/shared/harness_redirect_documents.h` already does for the test harnesses. The game and every companion
  then see the new "Documents" with no change to any of them.
- **The player's choice means**: "use this folder instead of Documents". Saves end up in `<chosen>\LDW\<stem>`.
- For it: about four small hooks; no path rewriting; companions follow automatically; the game creates its own
  folders.
- Against it:
  - It cannot do what the owner asked: the player cannot pick the game's folder itself, only a folder two levels
    above it, and the `LDW\<stem>` levels always appear inside it. (One-folder-for-all-games maps onto it naturally,
    but an exact per-game folder does not.)
  - The chosen path goes into the game's ANSI buffer (`SHGetSpecialFolderPathA`). It must be representable in the
    player's ANSI code page and shorter than `MAX_PATH` with room for `\LDW\<stem>\<file>`; a folder with, say,
    Japanese characters on an English Windows cannot be used at all.
  - It changes "Documents" for everything in the game's process, including any companion that writes somewhere
    under Documents for another reason.
  - The Python tools still need the resolver (section 5), so the "no per-tool work" advantage is only native.

### Option (b): rewrite the save-folder prefix (not chosen)

The companion hooks the game's file calls and rewrites the prefix `<Documents>\LDW\<stem>` to exactly the chosen
folder.

- **How**: at `VvfpStartup` the companion computes the prefix the game will build: the real
  `SHGetSpecialFolderPathA(CSIDL_PERSONAL)` + `\LDW\` + the stem (with the game's own first-dot rule). It then patches
  the game executable's import table **in memory** (the loaded image, never the file) for the file imports the game
  has (for Virtual Villagers: `CreateFileA`, `CreateDirectoryA`, `DeleteFileA`, `MoveFileA`, `GetFileAttributesA`).
  Each hook:
  - compares the start of the path with the prefix, case-insensitively, and only at a path boundary (the prefix
    followed by `\` or the end of the string, so `...\LDW\Virtual Villagers` never matches
    `...\LDW\Virtual Villagers - The Lost Children`);
  - on a match, converts the path to UTF-16, replaces the prefix with the chosen folder and calls the **wide** API
    (`CreateFileW` and so on); `MoveFileA` rewrites both of its paths;
  - `CreateDirectoryA` on exactly the prefix creates the chosen folder (its missing parent folders too, as long as
    the drive or share exists); `CreateDirectoryA("<Documents>\LDW")` alone is answered "already exists" and does
    nothing, so no empty LDW folder appears in Documents;
  - passes everything else through untouched (install files, `ldw.ini`, anything not under the prefix).
- **The player's choice means**: "this is the game's save folder". It also covers one-folder-for-all-games, because
  the patcher resolves the base folder to `<base>\<stem>` for each install before writing the choice file.
- For it:
  - The player picks the game's folder itself, not a folder two levels above it.
  - The game's ANSI buffer still holds the real Documents path, so the chosen folder can have any characters
    (it is only ever used with the wide API) and its length never touches the game's 512-byte buffer.
  - Only the game's own save-folder accesses change; nothing else in the process is redirected.
- Against it:
  - More hooks, and each engine's list of file imports must be known (section 8). If a game opened saves through a
    DLL (SDL, a dynamically linked C runtime), that DLL's imports would need the same hooks. None of the five
    Virtual Villagers games does.
  - Companions are not redirected by these hooks (they call `SHGetSpecialFolderPath*` themselves). They must all
    resolve the folder through the shared helper (section 4). That migration is needed under option (a) too for the
    Python side and for correctness when the companion is absent, so it is not extra work in practice.

**Chosen: (a)** (the owner, section 11). How phase 1 builds it:

- The companion hot-patches shell32's own `SHGetSpecialFolderPathA/W` and `SHGetFolderPathA/W` at `VvfpStartup`,
  the technique `harness_redirect_documents.h` already uses (5-byte padding plus the 2-byte `mov edi, edi` entry).
  Every module in the process, the game and every companion, then gets the save root for `CSIDL_PERSONAL` (any
  flags); every other folder goes to the real function. All four entries are checked first and patched only
  together; if one is not patchable none is, because a partial redirect would split the game's saves from the
  companions' files. There is no import-table fallback for the same reason.
- The **W** answers are the save root as picked, any characters. The **A** answers are the save root when it
  converts to the ANSI code page exactly; otherwise its 8.3 short name when that converts exactly (8.3 names are
  ASCII). When the A form has no spelling, the A and the W answers are both the real Documents, so the game and
  the companions never part (section 7.4: the patcher does not let such a folder be picked).
- `fCreate` (the game passes TRUE) and `CSIDL_FLAG_CREATE` create the save root, with any missing parents. If the
  save root cannot be created or written, the call goes to the real function: the game saves in Documents, exactly
  as the stock game does (section 7.1).
- The companion does nothing (installs no hook) when the choice file is missing or `folder=` is empty.

## 4. One shared native helper

`native/shared/save_folder.{h,c}` already exists as "the one place that answers where does this game keep its
save", with `vv_save_folder`, `vv_save_folder_w`, `vv_save_subfolder` and `vv_save_subfolder_w`. This plan makes it
the **only** place, and teaches it the choice:

1. **Read the choice file once** per process (cached; the companions are single-threaded at start, but an
   `InitOnceExecuteOnce` keeps it safe): `<exe folder>\Virtual Villagers Fun Patcher Files\VVFP Save Folder.txt`, in the
   format of section 2.3. No file, or an empty `folder=`, means the default. A file that cannot be read or parsed,
   or that names a folder that cannot be used, is **not** silently replaced by the default (section 7.1).
2. `vv_save_folder_w` returns `<save root>\LDW\<stem>` (or the default) and creates it. `vv_save_folder` (narrow) returns
   it only when it converts to the ANSI code page exactly (no best-fit or default characters); otherwise it fails
   (returns 0), as it already does when a path would not fit. A narrow caller then reports that it could not write,
   instead of writing to a `?`-mangled path. The narrow callers that matter are moved to the wide form.
3. New: `vv_save_folder_default_w` (the default, for the companion's prefix and for the patcher's copy offer) and
   `vv_save_folder_is_custom`.
4. **Fix the stem rule** to match the game: cut at the **first** dot, not the last. Today `save_folder.c` and
   `save_data_path.h` cut at the last dot, so an install named, for example, "Virtual Villagers 2.1 Modded.exe" has
   its saves in `LDW\Virtual Villagers 2` while the patcher writes its files to `LDW\Virtual Villagers 2.1 Modded`.
   `vvfp_game_log.c` already uses the first dot; the Python side's `Path(exe).stem` (section 9.4) uses the last.
   This is a bug today, independent of this feature; the owner approved the fix (section 11).
5. Every companion and shared header that finds the folder itself is moved onto the helper: anything calling
   `SHGetSpecialFolderPath*`, `SHGetFolderPath*` or `SHGetKnownFolderPath`, or building `"\\LDW\\"`. Section 9.3 lists
   them. `save_data_path.h`'s `vv_save_data_path_from(docs, exe, ...)` becomes `vv_save_data_path_in(folder, ...)`.
6. A **guard test** fails the build when any native source other than `save_folder.c` and the test harness headers
   calls those Documents functions or contains `\LDW\`, so the rule stays true.
7. The test harnesses keep working unchanged: `harness_redirect_documents.h` redirects Documents to a throwaway
   folder, and the default path follows it. New harness cases cover a choice file (custom folder, missing folder,
   unwritable folder, non-ANSI folder, a folder name with a dot in the stem).

## 5. Every patcher tool that reads saves follows the choice

One Python resolver answers "the save folder of this install" from that install's choice file (section 2.3), and
"every save folder of this game" for the tools that let the player pick a village (the installs come from the
patcher's settings cache). The default keeps the tests' existing override
(`VVFP_LDW_SAVE_ROOT`). Every tool goes through it; none builds `Documents\LDW\...` or scans `Documents\LDW`
itself. Section 9.4 lists the finders the tools use today; each becomes a call to the resolver. A test greps `src/`
for any other `LDW` path construction, like the native guard test.

The tools must also cope with an unreachable custom folder: they say "The save folder D:\... can't be reached" and
offer **Open settings**, rather than showing an empty village list (which looks like lost saves).

## 6. Existing saves: copy, never move

- Nothing is ever moved or deleted automatically, at any point: not when the setting changes, not when the game
  starts, not when the patcher is updated, not when the player returns to the default.
- When the player changes a copy's save root, the save folder moves from `<old root>\LDW\<stem>` to
  `<new root>\LDW\<stem>`. When the **old** save folder holds anything of that copy (the slot
  files `<prefix><N>.ldw` including the slot + 20 backups, `ldwLog.txt`, the patcher's "Virtual Villagers Fun
  Patcher" folder and the older-layout patcher folders), the patcher shows:

  > Your saves for The Lost Children are in Documents\LDW\Virtual Villagers - The Lost Children.
  > [Copy them to the new folder] [Start with an empty folder] [Cancel]
  > The originals stay where they are.

- **Copy** copies the whole tree with long-path-safe calls (`src/vv_long_paths.py`), then checks every file's size
  and hash before reporting success. It never overwrites: if the new folder already holds a file of the same name,
  the copy stops before writing anything and lists the clashes, and the player chooses another folder or empties it
  themselves.
- After copying, the message says where the originals still are and that they are no longer used by the game.
- The same offer appears when going back to the default (copy from the custom folder to the default).
- **Restore Original Game** (or anything else that returns the install to vanilla) warns that the vanilla game will
  use the default folder again, and offers the same copy back.

## 7. Edge cases

### 7.1 The folder is missing when the game starts

A removable or network drive is not connected, or the folder was renamed or deleted.

- **It is made again, with new saves in it, like the stock game does** (the owner, section 11): the companion creates
  the save root with any missing parents, and the game then makes `LDW\<game>` inside it and starts fresh, exactly as
  the stock game does when its own folder is gone. No prompt.
- If it truly cannot be created (the drive is gone, or there is no write permission), the companion answers with the
  real Documents, so the game saves where the stock game would, with no notice (the main VV chat, 2026-12-11).
  The one exception: when Windows cannot report Documents either, the stock game would silently save in its install
  folder; then the companion shows one notice at start, naming the folder that could not be reached.

### 7.2 No permission to write

- The patcher checks when the player picks the folder: create a uniquely named probe file, write, read back, delete.
  A folder that fails is refused with the reason.
- At start the companion checks only that the folder exists or can be made (as in 7.1); a folder that exists but
  later lost its write permission makes the game's own save fail as it would in Documents. A write probe at every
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
  (`GetShortPathNameW`; 8.3 names are ASCII), else the real Documents.
- The patcher runs the same test when the folder is picked, and refuses a folder that has neither form (for example
  a Japanese folder name on a drive with 8.3 names turned off), naming a nearby folder that would work.
- Narrow companion code that cannot represent the folder fails cleanly (section 4.2).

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

1. Does the save-path function match section 1 (Documents + `\LDW\` + stem, with which dot rule, and what fallback
   when Documents is not found)?
2. Which file imports reach the save folder (`FindFirstFileA` for listing saves, `CopyFileA`, `RemoveDirectoryA`,
   `GetFileAttributesExA`, `SetFileAttributesA` and so on)? Every one of them needs a hook under option (b).
3. Is the C runtime statically linked? If the game imports `fopen` from `msvcrt.dll` (or similar), the hooks go on
   that DLL's kernel32 imports, or on the CRT functions the game imports.
4. Does anything open save files through another DLL (Fish Tycoon's SDL 1.2 `SDL_RWFromFile`, for example)?
5. Which files live in the save folder (slots, backups, logs, photos, screenshots), for the copy offer.
6. Does the patcher already have a shared save-folder helper, and which of its companions and tools build the path
   themselves?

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
  `<prefix><N + 20>.ldw`, which the copy offer must include.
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

So for option (b) the hooks on the executable's import table are `CreateFileA`, `CreateDirectoryA`, `DeleteFileA`
and `MoveFileA`, plus `GetFileAttributesA` for safety, in every game.

### 9.2 Companion load order and the loader

- The patcher appends one small section to each executable it ships with companions (`_apply_startup_loader` in
  `src/vv_fun_patcher.py`). Its stub replaces the C runtime's `call WinMain`, loads "VVFP Startup.dll" from the
  patcher's files folder by full path, calls `VvfpStartup(game, shipped)` (or `VvfpStartupEx` with a second word)
  and then enters `WinMain`. That is before the window, the title screen, the slot menu, every load and the first
  `ldwLog.txt` write, so a hook armed there sees every save-folder access.
- `native/vvfp_startup/vvfp_startup.c` starts the game's Origins companion first, then the companions of
  `startup_companions.h` (first word, bits 1-29, **full**), `startup_companions_2.h` and `startup_companions_3.h`.
- The save-folder companion needs a new entry in the newest list that has room (append only), **and** a change to
  `vvfp_startup.c` so it is started before the Origins companion, not in list order. The Origins companions resolve
  the save folder themselves (9.3), so they must start after the redirect is armed and the helper's choice is read.
- Four companions already patch import tables in the game process (`vv1_parentage`, `vvfp_big_window`,
  `vvfp_fullscreen_mouse`, `vvfp_sharp_picture`), none of them for a file import, so there is no hook to chain with
  today. The new companion should use one shared import-patching helper (`native/shared/`, generalizing the one in
  `harness_redirect_documents.h`) that remembers the previous pointer, so a later companion hooking the same import
  chains instead of replacing.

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
   starts it first); a harness test that loads it with a choice file and checks the four Documents calls (default,
   custom, non-ANSI with and without a short name, a root that cannot be created).
2. The Python resolver (`src/vv_save_folder.py`): the choice file, the first-dot stem, the save folder of a patched
   copy, and every save folder of a game for the tools; `VVFP_LDW_SAVE_ROOT` keeps working. Every finder of 9.4 goes
   through it, and the first-dot fix with a test.
3. The patcher: ship the companion with every build that has the loader, write "VVFP Save Folder.txt" when a
   folder is given, keep the copy's own file on a re-patch; the settings-only change of section 2.4 (the Save Folder
   window writes the file directly).
4. The GUI picker, the folder checks of section 7, the OneDrive note, the copy offer.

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

