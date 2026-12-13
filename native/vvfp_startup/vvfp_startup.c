/* VVFP Startup -- every patcher companion loaded and armed at game start.

   WHY.  The Virtual Villagers games catch up the time that passed while
   they were closed when a village is loaded (and again after a Time Warp):
   births, deaths, burials, disappearances and island events happen in one
   batch before the village is first drawn.  The patcher's runtime
   companions used to be installed from the Origins companion's per-frame
   or per-draw paths -- in The Secret City only when a villager was first
   drawn -- so a recording hook could arm AFTER that catch-up and miss its
   events, which the logs then recovered later without their details.  The
   owner's rule: every patcher add-on starts as soon as the game is opened.

   HOW.  The patcher appends one small section to every executable it ships
   with a companion DLL (src/vv_fun_patcher.py, _apply_startup_loader).  Its
   stub replaces the C runtime's `call WinMain`: it loads this DLL by its
   full path in the "Virtual Villagers Fun Patcher Files" folder beside the
   executable (the wide API), calls VvfpStartup(game), and
   then enters WinMain exactly as before.  That is the first point that is
   both the game's own thread and outside the loader lock (DllMain is never
   used), and it precedes the window, the title screen, the slot menu and
   every load.

   WHAT.  VvfpStartup loads this game's companions by full path from the
   same folder (native/shared/patcher_files.h) -- the Origins companion first, whose own VvfpStartup loads
   and installs the runtime companions with its host table (Cause of Death,
   Story / Cheat Upgrades, Builders Fix Huts When Idle and Work First, the
   lesson caps, Healers Study, Improved Pathfinding, Watering Builds), then
   every other companion, each of which is loaded whether or not the others
   are present.  A companion that exports VvfpStartup(game, shipped) is
   asked to arm itself (the Origins companion passes the bits on to its
   install bridges, native/shared/startup_companions.h); the Golden Mushroom companion is asked to install through its
   per-game ordinal, exactly as the executable's own image-load stub asks
   later (a no-op then).  Nothing here, and nothing a VvfpStartup does,
   reads or writes the game's data or calls a game routine: at this point
   the game has initialised nothing.  Parts that need a village (ticks,
   drawing, prompts) stay on their own per-frame or per-event entries.

   ONLY THIS BUILD'S COMPANIONS.  The stub passes, beside the game number,
   a bit for each companion this build ships (bit 0 the Origins companion,
   bit 1 + i VVFP_STARTUP_COMPANIONS[i]), which the patcher writes from the
   selection (STARTUP_LOADER_COMPANIONS in src/vv_fun_patcher.py, in this
   order; append only).  A patcher DLL that is in the
   folder but not in this build -- left over from another build, or copied
   along with the game folder -- is never loaded.

   A SECOND WORD.  The first word is full (bits 1-29), so newer companions
   are numbered in a second (native/shared/startup_companions_2.h): a build
   that ships one calls VvfpStartupEx(game, shipped, shipped2), which starts
   the first word's companions exactly as VvfpStartup does and then the
   second's.  A build that ships none calls VvfpStartup as before.

   FAIL-SAFE.  A companion that is not shipped is skipped; one that fails
   to load, or lacks an export, is skipped and the rest still load; a call
   into a companion that faults is abandoned (structured exception
   handling) and the rest still start; and whatever happens here, the stub
   then runs the game's own WinMain. */
#include <windows.h>
#include <string.h>
#include "../shared/startup_companions.h"
#include "../shared/startup_companions_2.h"
#include "../shared/patcher_files.h"

#define VVFP_STARTUP_GAMES 5

/* Each game's Origins companion, loaded first (see above): bit 0. */
static const char *const ORIGINS[VVFP_STARTUP_GAMES + 1] = {
    NULL,
    "VVFP VV1 Origins Icons.dll",
    "VVFP VV2 Origins Icons.dll",
    "VVFP Origins Icons.dll",
    "VVFP VV4 Origins Icons.dll",
    "VVFP Origins Icons.dll",
};

/* The Golden Mushroom companion installs through the export whose ordinal
   is the game number, in all five games (The Lost Children's, ordinal 2,
   installs only the finds record: its own sheet holds the art).  An older
   companion without ordinal 2 answers NULL there and nothing is called. */
static const char GOLDEN_MUSHROOM[] = "VVFP Golden Mushroom.dll";

/* The player's save root (native/vvfp_save_folder, docs/wip/custom-save-folder-plan.md): started before every
   other companion, so that each of them, and the game, sees the chosen folder as Documents.  It is not in the
   companion bits: the patcher ships it with "VVFP Save Folder.txt", and that file -- written for every build that
   ships it, removed with it -- is what starts it.  Without the file nothing is loaded. */
static const char SAVE_FOLDER[] = "VVFP Save Folder.dll";
static const char SAVE_FOLDER_CHOICE[] = "VVFP Save Folder.txt";

typedef void (__stdcall *vvfp_startup_fn)(int game, unsigned int shipped);
typedef int (__stdcall *vvfp_golden_install_fn)(void);

/* Load `name` from the patcher's folder beside the executable, by its full
   path (native/shared/patcher_files.h: the wide API, never the search
   order); NULL when it is not there or does not load. */
static HMODULE load_beside_executable(const char *name) {
    return vvfp_load_patcher_dll(name);   /* NULL when not shipped: that row is off */
}

/* Load `name`; ask it to arm itself when it exports VvfpStartup (the Golden
   Mushroom companion: its per-game install ordinal).  A fault inside the
   companion abandons that companion only. */
static void start(int game, unsigned int shipped, const char *name) {
    HMODULE module = load_beside_executable(name);
    vvfp_startup_fn startup;
    vvfp_golden_install_fn install;
    if (module == NULL) {
        return;
    }
    if (strcmp(name, GOLDEN_MUSHROOM) == 0) {
        install = (vvfp_golden_install_fn)GetProcAddress(module, MAKEINTRESOURCEA(game));
        if (install != NULL) {
            __try {
                (void)install();
            } __except (EXCEPTION_EXECUTE_HANDLER) {
            }
        }
        return;
    }
    startup = (vvfp_startup_fn)GetProcAddress(module, "VvfpStartup");
    if (startup != NULL) {
        __try {
            startup(game, shipped);
        } __except (EXCEPTION_EXECUTE_HANDLER) {
        }
    }
}

/* Called once, by the executable's startup stub before WinMain, with the
   executable's own game number (1-5) and this build's companion bits. */
void __stdcall VvfpStartup(int game, unsigned int shipped) {
    size_t i;
    if (vvfp_patcher_file_exists(SAVE_FOLDER_CHOICE)) {
        start(game, shipped, SAVE_FOLDER);
    }
    if (shipped & 1u) {
        start(game, shipped, ORIGINS[game]);
    }
    for (i = 0; i < VVFP_STARTUP_COMPANION_COUNT; ++i) {
        if (shipped & (1u << (i + 1))) {
            start(game, shipped, VVFP_STARTUP_COMPANIONS[i]);
        }
    }
}

/* The same, then the second word's companions (native/shared/startup_companions_2.h): called instead of
   VvfpStartup by the stub of a build that ships any of them.  Each is handed the first word, as every
   companion is. */
void __stdcall VvfpStartupEx(int game, unsigned int shipped, unsigned int shipped2) {
    size_t i;
    VvfpStartup(game, shipped);
    for (i = 0; i < VVFP_STARTUP_COMPANION_COUNT_2 && i < 32; ++i) {
        if (shipped2 & (1u << i)) {
            start(game, shipped, VVFP_STARTUP_COMPANIONS_2[i]);
        }
    }
}

BOOL WINAPI DllMain(HINSTANCE instance, DWORD reason, LPVOID reserved) {
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(instance);
    }
    return TRUE;
}
