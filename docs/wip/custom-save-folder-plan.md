# Custom save folder location: plan

Status: **plan only, for review.** Nothing is built until the owner (or the main VV chat) approves it. The owner
answered the open questions on 2026-12-11; section 11 records the answers, and the sections they touch follow them.

The owner, 2026-12-11:

> Custom Save Folder Location for each of the games or all of them. The default location = Documents\LDW\(Game
> Name) but I would like players to have the ability to select their own locations.

This plan is written for every LDW-engine patcher. The Virtual Families and Fish/Plant Tycoon patchers are expected
to copy it, so sections 1-8 and 10 talk about "the game" and "the engine". What is specific to Virtual Villagers
1-5 is in section 9, and section 8 lists what each copying patcher must re-check in its own games.

## Summary

- The player can keep the default folder (`Documents\LDW\<game>`), choose one base folder for all games (each game
  then gets `<base>\<game>`), or choose an exact folder for one game. On the default folder the game runs exactly
  as it does today.
- Changing the save folder is a **settings-only** change: a fast re-patch rewrites one small settings file per
  install and nothing else, with no executable re-patch and no companion reinstall (section 2.4).
- The game is pointed at the chosen folder by a new companion DLL, loaded first by the existing startup loader. It
  never edits an executable.
- **Option (b)**, rewriting the game's own file calls so that its save folder becomes exactly the chosen folder
  (the owner's answer, section 11). Option (a), replacing "Documents" for the whole process, is smaller but cannot do what the owner
  asked for (an exact folder per game), and it puts the chosen path through the game's ANSI buffer.
- Every companion DLL and every patcher tool finds the save folder through **one** resolver: one native helper
  (`native/shared/save_folder.c`, extended) and one Python function. Nothing else may build the path.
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
- **Choice file**: the small per-install settings file that records the install's save folder, "Save Folder.txt" in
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

A **Save Folder** section in the patcher, with one row per install it manages:

| Game (install) | Save folder | |
|---|---|---|
| A New Home | Default: Documents\LDW\Virtual Villagers | [Change...] [Open] |
| The Lost Children - Modded | D:\Games\VV Saves\The Lost Children (custom) | [Change...] [Open] [Use Default] |

and above the rows one choice for all games:

- **Each game in the default folder** (Documents\LDW\<game>), the default.
- **All games under one folder**: the player picks a base folder once; each install then uses `<base>\<stem>`,
  mirroring the LDW layout, so games and renamed installs never share a folder. (Different games' slot files have
  different names, but `ldwLog.txt` and the patcher's own folders would collide.)
- A row's **Change...** overrides the rule for that install with an **exact** folder: the folder the player picks
  *is* the save folder (the saves go straight into it, not into a subfolder of it).

Each row shows the folder that will be used, in full, and **Open** opens it in File Explorer. **Use Default**
removes the override. The rule for all games and each row's override are both kept; a row with no override follows
the rule.

### 2.2 When the player picks a folder

1. The folder is checked (section 7): it exists or can be created, it can be written, it is not inside a game
   install, it is not another install's save folder, it is not under the Documents\LDW folder of another game, its
   path is short enough, and (option (a) only) it can be written in the ANSI code page.
2. A problem is shown in plain words and the choice is not saved. OneDrive folders are fine and get no warning (the
   owner uses them); a network folder or a removable drive gets a short note and the player can go on.
3. If the old save folder holds saves, the copy offer appears (section 6).
4. The choice is saved, and it applies the next time the game starts. If the game is running, the patcher says so
   and asks the player to close it first (the same check the patcher already does before writing files beside the
   executable).

### 2.3 Where the choice is kept

- **The choice file is the source of truth for each install**: "Virtual Villagers Fun Patcher Files\Save Folder.txt"
  in the patcher's files folder beside the executable. The companion, every native helper and the Python resolver
  read it; nothing else decides where an install saves. It is per install, so a renamed or copied install never
  inherits another's folder by accident, and it travels with the install.
- Its format is UTF-8 text (a byte-order mark is accepted and ignored), `key=value` lines, `;` comment lines ignored:

  ```
  ; Virtual Villagers Fun Patcher: this install's save folder. Change it in the patcher.
  version=1
  folder=D:\Games\VV Saves\The Lost Children
  ```

  `folder` is the exact, absolute, resolved save folder (a base-folder rule is already resolved to `<base>\<stem>`).
  An empty `folder=` means the default folder. An unknown `version`, or a file that cannot be parsed, is reported
  and never guessed at (section 7.1); a **missing** file means the default.
- The patcher writes it for every install it patches (with `folder=` empty on the default), atomically: a temporary
  file in the same folder, then a replace. So the file always exists after a patch, and changing the folder only
  ever rewrites it.
- The patcher's own settings cache keeps the rule for all games, the base folder and the per-install overrides,
  so the GUI can show and edit them and a fast re-patch can tell what changed (section 2.4). The cache is a copy for
  the GUI; when it and an install's choice file disagree (for example the player restored the install folder from a
  backup), the choice file wins and the GUI shows what it says.

### 2.4 Changing the folder is a settings-only re-patch

The owner, 2026-12-11 (all chats): "repatching to change settings should be faster than a fresh patch of all games.
should probably cache the settings somewhere." (The general mechanism is `docs/wip/fast-repatch-plan.md`, being
written on the main PC; this section is what the save folder needs from it.)

- **The companion ships with every patched build**, whatever folder is chosen, and its startup-loader bit is always
  set. On the default folder it reads the choice file, finds `folder=` empty (or no file), and does nothing: no hook
  is installed, and the game runs exactly as today. So switching between the default and a custom folder never
  changes which DLLs a build has, which bits the loader stub carries, or any byte of the executable.
- **A save-folder change therefore re-patches by rewriting only the choice file** of each affected install: one
  install for a per-install override, every install for a change of the rule for all games or of the base folder.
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
  everything after it sees the chosen folder. That is a change to `native/vvfp_startup/vvfp_startup.c` (a DLL), plus
  one new bit appended to the companion list (append only, per `startup_companions.h`).
- Every patched build ships it, on the default folder too, where it stays idle (section 2.4). So every patched
  build has the startup loader, even when the player chose no other companion, and changing the folder later never
  needs an executable re-patch.
- If the companion is missing or fails to load, the game uses the default folder, exactly as today; the patcher's
  tools then still read the chosen folder, so the patcher's **Check** (or the next patch) must report "the game is
  not using your save folder" rather than leave the two silently apart.

The two ways to do the redirect. The owner's answer (section 11: the player sets the save location itself) is (b);
(a) stays here for the patchers that copy this plan:

### Option (a): replace "Documents"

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

### Option (b): rewrite the save-folder prefix (chosen)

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
  - It is what the owner asked for: the exact folder for each game, or one base for all.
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

**Chosen: (b).** It matches the owner's words (pick the whole game folder), it is the only option that
works for non-ANSI and long folder names, and it confines the change to the game's own save files. The extra hooks
are mechanical and the import list is short and known for every game. The one-helper rule of section 4 is worth
doing under either option.

## 4. One shared native helper

`native/shared/save_folder.{h,c}` already exists as "the one place that answers where does this game keep its
save", with `vv_save_folder`, `vv_save_folder_w`, `vv_save_subfolder` and `vv_save_subfolder_w`. This plan makes it
the **only** place, and teaches it the choice:

1. **Read the choice file once** per process (cached; the companions are single-threaded at start, but an
   `InitOnceExecuteOnce` keeps it safe): `<exe folder>\Virtual Villagers Fun Patcher Files\Save Folder.txt`, in the
   format of section 2.3. No file, or an empty `folder=`, means the default. A file that cannot be read or parsed,
   or that names a folder that cannot be used, is **not** silently replaced by the default (section 7.1).
2. `vv_save_folder_w` returns the chosen folder (or the default) and creates it. `vv_save_folder` (narrow) returns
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
- When the player changes an install's folder and the **old** folder holds anything of that install (the slot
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

- **The missing folder is made again**, the way the stock game already re-makes `Documents\LDW\<stem>` on every save
  (the owner's answer, section 11). The companion creates the chosen folder, with any missing parent folders, at
  start, and its `CreateDirectoryA` hook does it again on every save-folder access, exactly where the game itself
  would. No prompt, and no switch to the default folder: the player would otherwise see empty slots, start a new
  village, and later have two diverging sets of saves.
- If it cannot be made at all (the drive or network share is not connected), the game behaves as the stock game does
  when it cannot write its save folder. Proposed on top of that, so the player knows why: one short notice at start
  naming the folder, and the patcher's tools say "The save folder D:\... can't be reached" (section 5).

### 7.2 No permission to write

- The patcher checks when the player picks the folder: create a uniquely named probe file, write, read back, delete.
  A folder that fails is refused with the reason.
- The companion checks the same at start (the folder can change permissions between the two) and shows the same
  kind of notice as 7.1, because the game ignores write failures and would lose progress silently.
- Folders under `Program Files` (or any folder Windows virtualizes for non-administrators) are refused: Windows
  would quietly redirect the writes to the VirtualStore, and the player would never find the saves.

### 7.3 OneDrive and other synced folders

- Documents itself may already be in OneDrive (Known Folder Move). That changes nothing in this plan: the default
  is still whatever Windows reports, and option (b)'s prefix is computed from exactly what the game's own call
  returns.
- A chosen folder under OneDrive is **accepted without a warning** (the owner's answer, section 11; the owner uses
  OneDrive). Known risks for the test list, not for a dialog: files that are "online-only" make the game wait while
  they download, and playing on two computers at once can create conflict copies of a slot file. The GUI's help text
  may mention "Always keep on this device" for the folder.
- The patcher's atomic writes (write a temporary file, then replace) already retry when another process holds the
  file; sync clients do that briefly. Nothing new is needed, but the OneDrive case goes into the test list.

### 7.4 Non-ASCII paths (the games use ANSI "A" APIs)

- Option (b): any folder name works. The game only ever sees the real Documents path; the hooks open the rewritten
  path with the wide API. The choice file is UTF-8 and read with `MultiByteToWideChar(CP_UTF8, ...)`.
- Option (a): the chosen folder must convert to the player's ANSI code page exactly
  (`WideCharToMultiByte(CP_ACP, WC_NO_BEST_FIT_CHARS, ...)` with no default character used); otherwise the patcher
  refuses it and says why.
- Either way: narrow companion code that cannot represent the folder fails cleanly (section 4.2) and is moved to the
  wide API.
- A Documents path that is itself not ANSI-representable is a pre-existing problem of the vanilla game; under (b),
  choosing an ASCII folder is a way for such a player to get working saves.

### 7.5 A folder inside the game's install

Refused. The install folder can be replaced by reinstalling, removed by the game's uninstaller, rebuilt by the
patcher, or virtualized by Windows when it is under `Program Files`; and the patcher's own files folder lives
there. Also refused, for the same reason: inside any other install the patcher knows, and the patcher's own folders.

### 7.6 Other cases

- **Two installs, one folder**: refused (two installs of the same game would overwrite each other's slots; two
  different games would share `ldwLog.txt` and the patcher's folders). One-folder-for-all-games avoids this by
  construction (`<base>\<stem>`).
- **The LDW folder itself, or another game's LDW folder** as an exact folder: refused (it would mix with the other
  games' folders).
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

Under option (b), the Game Log companion matters most: it reads the game's own `ldwLog.txt`, which the redirect
moves into the chosen folder. Under option (a) every row of this table would follow automatically, but only because
the redirect is process-wide.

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

## 10. Build order (after approval)

1. The shared helper: choice file, default, first-dot stem, wide and narrow forms; harness tests.
2. The Python resolver and its tests; `VVFP_LDW_SAVE_ROOT` keeps working.
3. The companion (`native/vvfp_save_folder/`), the loader change (load it first) and the new companion bit; harness
   tests with the five games' import tables.
4. Move every companion and shared header listed in 9.3 onto the helper; the native guard test.
5. Move every tool listed in 9.4 onto the resolver; the Python guard test.
6. The GUI section, the folder checks of section 7, the choice file, and the settings-only fast re-patch of
   section 2.4 (with `docs/wip/fast-repatch-plan.md`).
7. The copy offer and its verification.
8. Testing in all five games (on copies of saves only): default (unchanged behavior, byte for byte), one folder for
   all, a per-game folder, a non-ASCII folder, a OneDrive folder, a missing drive, a read-only folder, a renamed
   executable, an executable name with a dot.

## 11. The owner's answers (2026-12-11)

1. **How the player picks**: "the player should optionally set the save location if they want it to be different;
   if nothing is set it goes to the game's defaults." So the setting is optional and empty by default (an empty
   `folder=`, section 2.3), and what the player sets is the save location itself: **option (b)**.
2. **Per install or per game**: "per patched exe". One choice per patched executable (section 2.1's rows), as this
   plan keys it.
3. **The first-dot bug**: "sure fix the first dot bug". Section 4.4: the helper, `save_data_path.h` and the Python
   side cut the stem at the first dot, as the game does.
4. **A missing folder at game start**: "the game should remake the missing folder if it cannot be found (like the
   stock game already does)". Section 7.1.
5. **OneDrive**: "onedrive folders are acceptable (i personally use them)". Accepted without a warning; section 7.3.

Still open (small): what the player sees when the folder cannot be re-made because its drive is not connected.
Section 7.1 proposes one notice at start, otherwise the stock game's behavior.
