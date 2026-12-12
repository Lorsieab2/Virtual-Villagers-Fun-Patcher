/* VVFP Recharge God Powers -- "Recharge God Powers", New Believers.

   The owner (2026-12-07): "please add an upgrade for 1,000 tech points to recharge God Powers in the tech screen
   menu", then "or make it 2,000".

   THE STOCK GAME (every address read from the stock executable with capstone).
     Divine Energy is the village manager's +0x17D64, kept between 0 and its cap +0x17D60 (the cap routine 0x425020,
     at most 1,000 in the stock game; more with "Max Divine Energy Continues to Increase",
     native/vvfp_divine_energy_cap).  The manager is the word 0x4DACE0 (the getter 0x425950 builds it when it is not
     there yet, so it is never called from here: tests/test_shipped_companions_never_build_the_game_object.py).  The
     game's own adder 0x424F80 (thiscall on the manager, (amount) ret 4) adds and keeps the result 0..cap.
     The tech points are the word 0x51D5F8; the game's own adder 0x4237B0 (thiscall on 0x51D5F8, (delta) ret 4) is
     what the Tech screen's own purchase uses with a negative delta (0x44169F..0x4416A7).
     The Tech screen (vtable 0x49A20C) is built by 0x4405F0 (esi the screen): its title, its bottom label (the
     message line 0x520F68's text, at x 500, y 742, redrawn by every draw at 0x441209..0x441217), then the Back
     button (0x440738: the button constructor 0x401BD0 with image 0x48 btn_done.png of the image manager 0x44FBB0,
     at x 40, y 722; its label string 0xDA in the colors 0x4CD2A0 / 0x4CD2A4 / 0x4CD2A8; attached by 0x40C680),
     then the six technologies' rows.  A button's click comes to the screen's handler (vtable slot 3, 0x4415F0) as
     (8, id): 0 Back, 1..6 a technology's purchase (sound 0x62, the price, "Not enough tech points" 0x88 on the
     message line, else 0x4237B0(-price), the level, sound 0x60), 7..12 its "?"; any other id above 12 does nothing
     (0x441608: cmp esi, 0xC / ja 0x4416E7).  The message line: 0x44EF60 copies a text into 0x520F68 (0xFF bytes)
     and keeps it 5 seconds (+0x100 = the clock 0x4036E0 on the manager + 5).

   WHAT THIS DOES (both sites, or none).
     * 0x440738 (push 0x14 / call 0x47BBDC, the Back button's allocation): first a "Recharge God Powers" button of
       the game's own, made as the Back button is -- the same constructor, label colors and attach -- with the
       picture the game's island-event dialogs make their answer buttons with (image 0x65, ultra_wide_button.png:
       the same carved stone as Back, three 401 x 42 frames), at x 562, y 674: centered under the right-hand panel
       (x 515..1010), above the bottom bar; id RG_BUTTON_ID.  The label is drawn by the game's button in the game's
       own font, in the player's language through "VVFP Translations.dll".
     * 0x441608 (cmp esi, 0xC / ja): the click on RG_BUTTON_ID buys the recharge; every other id goes on as stock.
     The purchase, on the game thread: the game's own click sound 0x62; then a Windows box owned by the game's
     window (modal: the game window takes no input and the game's loop waits until it is closed), never the Tech
     screen's message line (the owner, 2026-12-11: "pressing the recharge god powers button should bring up a windows
     confirmation prompt ... instead of a message in the game messages bar"):
       - the Divine Energy already at its cap: a box says so; nothing is charged;
       - fewer tech points than the price: a box says so; nothing is charged;
       - else "Buy Recharge God Powers for 2,000 tech points?" (OK / Cancel).  Cancel changes nothing.  OK: the
         game's adder 0x424F80(cap - Divine Energy) fills it to the cap; only once the Divine Energy reads the cap is
         the price taken through the game's own 0x4237B0(-price) and the game's purchase sound 0x60 plays.  The tech
         points never go below 0.
     The price is RG_PRICE (2,000), or 0 while "Story / Cheat Upgrades" makes the Origins upgrades free (the owner,
     2026-12-11: "the recharge god powers thing should cost 0 with the "upgrades cost 0 tech points" patch"): "VVFP
     Story Upgrades.dll"'s VvfpStoryActive(5) -- the answer the Origins companion shows and charges 0 by.
     It can be bought again and again, whenever the village has the price and less than full Divine Energy.
     Each purchase is logged: a "Village changed" record (the Parentage Export's village-wide record, kind 24) with
     "Divine Energy: <before> -> <after>", "Tech points: <before> -> <after>", "Cost: 2,000 tech points" (or "Cost:
     0 tech points (free with Story / Cheat Upgrades)") and "Changed by: Recharge God Powers", in the Births and
     Conceptions log at the next save -- when "VVFP Parentage Export.dll" has that record (WriteVillageWideRecord);
     without it nothing is logged and the purchase is the same.

   SAFETY.  Two sites, spliced at run time after their stock bytes are checked (native/shared/install_sites.h); no
   executable byte is patched.  The Origins companion's splices on the same screen (0x440A24, 0x4415F0) and Village
   Solidarity's (0x4407B7, 0x44121C, the vtable slot 0x49A218) are other places; both go on working beside this.
   Started by VVFP More Companions.dll (the third word, native/shared/startup_companions_3.h).  Nothing is written
   to a save or a file; no debug output. */
#include <windows.h>
#include "../shared/install_sites.h"
#include "../shared/patcher_files.h"
#include "../shared/vvfp_translate.h"

#define RG_GAME 5
#define RG_PRICE 2000

#define RG_MAKE_SITE 0x440738u          /* push 0x14 / call 0x47BBDC: the Back button's allocation */
#define RG_MAKE_BACK 0x44073Fu
#define RG_CLICK_SITE 0x441608u         /* cmp esi, 0xC / ja 0x4416E7 */
#define RG_CLICK_STOCK_ON 0x441611u     /* the stock handler for ids 0..12 */
#define RG_CLICK_DONE 0x4416E7u         /* pop esi / xor al, al / pop edi / ret 8 */

#define RG_NEW 0x47BBDCu                /* cdecl(size): operator new */
#define RG_IMAGES 0x44FBB0u             /* cdecl: the image manager */
#define RG_IMAGE 0x44FA20u              /* thiscall(manager; id) ret 4: a button's picture */
#define RG_BUTTON_NEW 0x401BD0u         /* thiscall(button; id, picture, x, y, parent, 0) ret 0x18 */
#define RG_BUTTON_LABEL 0x4015D0u       /* thiscall(button; text, color, hover, pressed, 0) ret 0x14 */
#define RG_LABEL_COLORS 0x4CD2A0u      /* three words: color, hover, pressed (the Back button's) */
#define RG_ADD_CHILD 0x40C680u          /* thiscall(screen; child) ret 4 */
#define RG_WIDE_IMAGE 0x65              /* ultra_wide_button.png (the image table 0x4CEFB8, found by id: 3 frames) */
#define RG_BUTTON_ID 0x5247             /* 'RG': clear of the screen's own ids (0..13) and Solidarity's 0x534F */
#define RG_BUTTON_X 562                 /* (515 + 1010) / 2 - 401 / 2: centered under the right-hand panel */
#define RG_BUTTON_Y 674                 /* 674..716: above the bottom bar (y 722), below the lowest power (y 622) */
/* WHAT FITS (measured with the game's own glyph table of ldwBurweed27, the renderer's default font that a button's
   label uses: data/font_glyph_tables.json; tests/test_vv5_recharge_god_powers.py).  "Recharge God Powers" is 227
   pixels on one line; the Back button's 93-pixel stone cannot hold even "Recharge" alone (95 pixels), so the
   button is the game's own wide stone (401 pixels, drawn x 2..398), the label centered on it by the button itself
   (0x4012D0..0x40130E).  x 562..963, y 674..716 is clear of every control of the screen: the technologies' rows
   and their buttons (x < 510), Back (x 40..133, y 722..769), the message line (y 742) and the top frame's Origins
   button and Solidarity counter (y < 45). */

#define RG_MANAGER_WORD 0x4DACE0u       /* the village manager, once built (never the getter 0x425950) */
#define RG_ENERGY 0x17D64u
#define RG_CAP 0x17D60u
#define RG_ADD_ENERGY 0x424F80u         /* thiscall(manager; amount) ret 4, kept 0..cap */
#define RG_TECH 0x51D5F8u               /* the tech points */
#define RG_ADD_TECH 0x4237B0u           /* thiscall(&tech; delta) ret 4 */
#define RG_SOUNDS 0x51F440u
#define RG_SOUND 0x44C440u              /* thiscall(sounds; id) ret 4 */
#define RG_SOUND_CLICK 0x62
#define RG_SOUND_BOUGHT 0x60

#define RG_VILLAGE_CHANGED 24           /* parentage_export.c's KIND_VILLAGE: "Village changed" */
#define RG_STORY_DLL "VVFP Story Upgrades.dll"
#define RG_BOX_FLAGS (MB_TOPMOST | MB_SETFOREGROUND)
#define RG_TEXT 600                     /* every box's text, formatted: the longest English is under 200 bytes */

static const unsigned char MAKE_STOCK[7] = { 0x6A, 0x14, 0xE8, 0x9D, 0xB4, 0x03, 0x00 };
static const unsigned char CLICK_STOCK[9] = { 0x83, 0xFE, 0x0C, 0x0F, 0x87, 0xD6, 0x00, 0x00, 0x00 };

typedef void *(__cdecl *rg_new_fn)(unsigned int size);
typedef void *(__cdecl *rg_get_fn)(void);
typedef void *(__fastcall *rg_image_fn)(void *manager, void *edx, int id);
typedef void *(__fastcall *rg_button_fn)(void *button, void *edx, int id, void *picture, int x, int y, void *parent,
                                         int zero);
typedef void (__fastcall *rg_label_fn)(void *button, void *edx, const char *text, unsigned int color,
                                       unsigned int hover, unsigned int pressed, int zero);
typedef void (__fastcall *rg_child_fn)(void *screen, void *edx, void *child);
typedef void (__fastcall *rg_add_fn)(void *self, void *edx, int amount);
typedef void (__fastcall *rg_sound_fn)(void *sounds, void *edx, int id);
typedef int (__stdcall *rg_wide_record_fn)(int game, int kind, const char *text);
typedef int (__stdcall *rg_story_active_fn)(int game);

static int g_installed;
static unsigned int g_bought;           /* purchases this session (the tests read it) */
static int g_last;                      /* the last click's answer (the tests read it) */
static char g_label[64];                /* the button keeps a pointer to its label: kept here */

enum { RG_BOUGHT = 1, RG_FULL = 2, RG_POOR = 3, RG_NO_VILLAGE = 4, RG_REFUSED = 5, RG_CANCELLED = 6 };

static unsigned char *rg_manager(void) {
    return *(unsigned char **)(UINT_PTR)RG_MANAGER_WORD;
}

static void rg_sound(int id) {
    ((rg_sound_fn)(UINT_PTR)RG_SOUND)((void *)(UINT_PTR)RG_SOUNDS, NULL, id);
}

/* The price now: 0 while "Story / Cheat Upgrades" makes the Origins upgrades free (VvfpStoryActive(5): the row is
   in and "Story / Cheat Upgrades cost Tech Points" is off -- what the Origins companion shows and charges 0 by),
   else RG_PRICE.  The Story DLL is loaded by the Origins companion; it is only looked for, never loaded here. */
static int rg_price(void) {
    HMODULE story = GetModuleHandleA(RG_STORY_DLL);
    rg_story_active_fn active =
        story != NULL ? (rg_story_active_fn)(void *)GetProcAddress(story, "VvfpStoryActive") : NULL;
    return active != NULL && active(RG_GAME) != 0 ? 0 : RG_PRICE;
}

/* "2,000" or "0". */
static void rg_amount(char *out, int value) {
    if (value >= 1000) {
        wsprintfA(out, "%d,%03d", value / 1000, value % 1000);
    } else {
        wsprintfA(out, "%d", value);
    }
}

/* The game's own window, for the boxes to belong to: a box owned by it keeps it disabled while open, so no click
   reaches the game until the box is closed.  The foreground window when it is this thread's (the game's thread: a
   click on the Tech screen is handled there), else this thread's first visible top-level window. */
static BOOL CALLBACK rg_first_window(HWND window, LPARAM found) {
    if (IsWindowVisible(window) && GetWindow(window, GW_OWNER) == NULL) {
        *(HWND *)found = window;
        return FALSE;
    }
    return TRUE;
}

static HWND rg_owner(void) {
    HWND window = GetForegroundWindow();
    if (window != NULL && GetWindowThreadProcessId(window, NULL) == GetCurrentThreadId()) {
        return window;
    }
    window = NULL;
    EnumThreadWindows(GetCurrentThreadId(), rg_first_window, (LPARAM)&window);
    return window;
}

/* A box titled with the button's own label (set when the button was made, before any click). */
static int rg_box(const char *text, UINT type) {
    return vvfp_message_box(rg_owner(), text, g_label, type | RG_BOX_FLAGS);
}

/* The purchase's "Village changed" record, when the Parentage Export has the village-wide record. */
static void rg_log(int energy_before, int energy_after, int tech_before, int tech_after, int price) {
    static rg_wide_record_fn write_wide;
    static int looked;
    char lines[320];
    char amount[16];
    if (!looked) {
        HMODULE module;
        looked = 1;
        module = vvfp_patcher_dll("VVFP Parentage Export.dll");
        write_wide = module != NULL ? (rg_wide_record_fn)(void *)GetProcAddress(module, "WriteVillageWideRecord")
                                    : NULL;
    }
    if (write_wide == NULL) {
        return;
    }
    rg_amount(amount, price);
    wsprintfA(lines, "  Divine Energy: %d -> %d\n  Tech points: %d -> %d\n  Cost: %s tech points%s\n"
                     "  Changed by: Recharge God Powers\n",
              energy_before, energy_after, tech_before, tech_after, amount,
              price == 0 ? " (free with Story / Cheat Upgrades)" : "");
    write_wide(RG_GAME, RG_VILLAGE_CHANGED, lines);
}

static int rg_buy(void) {
    unsigned char *manager = rg_manager();
    int *tech = (int *)(UINT_PTR)RG_TECH;
    int cap, energy, tech_before, price;
    char text[RG_TEXT];
    char amount[16];
    if (manager == NULL) {
        return RG_NO_VILLAGE;
    }
    rg_sound(RG_SOUND_CLICK);
    price = rg_price();
    rg_amount(amount, price);
    cap = *(int *)(manager + RG_CAP);
    energy = *(int *)(manager + RG_ENERGY);
    tech_before = *tech;
    if (energy >= cap) {
        wsprintfA(text, vvfp_tr("vvfp.recharge/vvfp_recharge_god_powers.full",
                                "Divine Energy is already full (%d of %d). Nothing was bought, and no tech points were taken.",
                                300), energy, cap);
        rg_box(text, MB_OK | MB_ICONINFORMATION);
        return RG_FULL;
    }
    if (tech_before < price) {
        wsprintfA(text, vvfp_tr("vvfp.recharge/vvfp_recharge_god_powers.poor",
                                "Recharge God Powers costs %s tech points, and your village has %d. Nothing was bought.",
                                300), amount, tech_before);
        rg_box(text, MB_OK | MB_ICONINFORMATION);
        return RG_POOR;
    }
    wsprintfA(text, vvfp_tr("vvfp.recharge/vvfp_recharge_god_powers.confirm",
                            "Buy Recharge God Powers for %s tech points?\r\n\r\nIt fills Divine Energy from %d to its maximum, %d.\r\n\r\nPress OK to confirm, or Cancel.",
                            400), amount, energy, cap);
    if (rg_box(text, MB_OKCANCEL | MB_ICONQUESTION) != IDOK) {
        return RG_CANCELLED;
    }
    /* The game waited while the box was open; read it all again before buying. */
    manager = rg_manager();
    if (manager == NULL) {
        return RG_NO_VILLAGE;
    }
    cap = *(int *)(manager + RG_CAP);
    energy = *(int *)(manager + RG_ENERGY);
    tech_before = *tech;
    if (energy >= cap || tech_before < price) {
        return energy >= cap ? RG_FULL : RG_POOR;
    }
    ((rg_add_fn)(UINT_PTR)RG_ADD_ENERGY)(manager, NULL, cap - energy);
    if (*(int *)(manager + RG_ENERGY) != cap) {
        /* The game's adder did not fill it (never in the stock game): nothing is charged. */
        rg_box(vvfp_tr("vvfp.recharge/vvfp_recharge_god_powers.refused",
                       "Divine Energy could not be recharged. Nothing was bought, and no tech points were taken.",
                       300),
               MB_OK | MB_ICONWARNING);
        return RG_REFUSED;
    }
    if (price != 0) {
        ((rg_add_fn)(UINT_PTR)RG_ADD_TECH)(tech, NULL, -price);
        if (*tech < 0) {
            *tech = 0;
        }
    }
    ++g_bought;
    rg_log(energy, cap, tech_before, *tech, price);
    rg_sound(RG_SOUND_BOUGHT);
    return RG_BOUGHT;
}

static void __cdecl rg_clicked(void) {
    __try {
        g_last = rg_buy();
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        g_last = 0;
    }
}

/* In the Tech screen's constructor: the "Recharge God Powers" button, made and attached as the Back button is, on
   the game's wide answer-button stone. */
static void rg_make_button(unsigned char *screen) {
    const unsigned int *colors = (const unsigned int *)(UINT_PTR)RG_LABEL_COLORS;
    void *button, *manager, *picture;
    if (screen == NULL) {
        return;
    }
    button = ((rg_new_fn)(UINT_PTR)RG_NEW)(0x14);
    manager = ((rg_get_fn)(UINT_PTR)RG_IMAGES)();
    if (button == NULL || manager == NULL) {
        return;
    }
    picture = ((rg_image_fn)(UINT_PTR)RG_IMAGE)(manager, NULL, RG_WIDE_IMAGE);
    button = ((rg_button_fn)(UINT_PTR)RG_BUTTON_NEW)(button, NULL, RG_BUTTON_ID, picture, RG_BUTTON_X, RG_BUTTON_Y,
                                                     screen, 0);
    if (button == NULL) {
        return;
    }
    lstrcpynA(g_label,
              vvfp_tr("vvfp.recharge/vvfp_recharge_god_powers.button", "Recharge God Powers", sizeof g_label),
              sizeof g_label);
    ((rg_label_fn)(UINT_PTR)RG_BUTTON_LABEL)(button, NULL, g_label, colors[0], colors[1], colors[2], 0);
    ((rg_child_fn)(UINT_PTR)RG_ADD_CHILD)(screen, NULL, button);
}

static void __cdecl rg_make(unsigned char *screen) {
    __try {
        rg_make_button(screen);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
    }
}

/* At 0x440738: esi the Tech screen being built.  The button first, then the stock allocation of the Back button
   (its `push 0x14` stays on the stack for the stock `add esp, 4` at 0x440741). */
__declspec(naked) static void rg_make_stub(void) {
    __asm {
        pushfd
        pushad
        push esi
        call rg_make
        add esp, 4
        popad
        popfd
        push 0x14
        mov eax, RG_NEW
        call eax
        push RG_MAKE_BACK
        ret
    }
}

/* At 0x441608: esi the clicked id, edi the screen; [esp] the saved esi, [esp+4] the saved edi. */
__declspec(naked) static void rg_click_stub(void) {
    __asm {
        cmp esi, RG_BUTTON_ID
        jne stock
        pushfd
        pushad
        call rg_clicked
        popad
        popfd
        push RG_CLICK_DONE
        ret
    stock:
        cmp esi, 0x0C
        ja nothing
        push RG_CLICK_STOCK_ON
        ret
    nothing:
        push RG_CLICK_DONE
        ret
    }
}

/* 1 when both sites are installed (for the tests' emulation), else 0. */
int __stdcall VvfpRechargeGodPowersInstalled(void) {
    return g_installed;
}

/* Purchases this session (which 0) or the last click's answer (which 1: 1 bought, 2 already full, 3 too few tech
   points, 4 no village, 5 refused), for the tests' emulation. */
int __stdcall VvfpRechargeGodPowersState(int which) {
    return which ? g_last : (int)g_bought;
}

/* Called once by VVFP More Companions.dll before WinMain, on the game's own thread. */
void __stdcall VvfpStartup(int game, unsigned int shipped) {
    vvfp_site_write sites[2];
    (void)shipped;
    if (g_installed || game != RG_GAME) {
        return;
    }
    vvfp_site_branch(&sites[0], RG_MAKE_SITE, (int)sizeof MAKE_STOCK, MAKE_STOCK, 0xE9, (const void *)rg_make_stub);
    vvfp_site_branch(&sites[1], RG_CLICK_SITE, (int)sizeof CLICK_STOCK, CLICK_STOCK, 0xE9,
                     (const void *)rg_click_stub);
    if (vvfp_install_sites(sites, 2)) {
        g_installed = 1;
    }
}

BOOL WINAPI DllMain(HINSTANCE instance, DWORD reason, LPVOID reserved) {
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(instance);
    }
    return TRUE;
}
