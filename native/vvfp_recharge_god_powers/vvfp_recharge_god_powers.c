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
     * 0x440738 (push 0x14 / call 0x47BBDC, the Back button's allocation): first a "Refill" button of the game's
       own, made exactly as the Back button is -- the same picture (image 0x48), the same constructor, label colors
       and attach -- at x 891, y 722: the bottom right, Back's place mirrored; id RG_BUTTON_ID.  The label is drawn
       by the game's button in the game's own font, in the player's language through "VVFP Translations.dll".
     * 0x441608 (cmp esi, 0xC / ja): the click on RG_BUTTON_ID buys the recharge; every other id goes on as stock.
     The purchase, on the game thread: the game's own click sound 0x62; then
       - the Divine Energy already at its cap: nothing is charged; the message line says so;
       - fewer than RG_PRICE (2,000) tech points: nothing is charged; the message line says so;
       - else the game's adder 0x424F80(cap - Divine Energy) fills it to the cap; only once the Divine Energy reads
         the cap are the 2,000 tech points taken through the game's own 0x4237B0(-2000), the message line says it
         is done and the game's purchase sound 0x60 plays.  The tech points never go below 0.
     It can be bought again and again, whenever the village has 2,000 tech points and less than full Divine Energy.
     Each purchase is logged: a "Village changed" record (the Parentage Export's village-wide record, kind 24) with
     "Divine Energy: <before> -> <after>", "Tech points: <before> -> <after>" and "Changed by: Recharge God Powers",
     in the Births and Conceptions log at the next save -- when "VVFP Parentage Export.dll" has that record
     (WriteVillageWideRecord); without it nothing is logged and the purchase is the same.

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
#define RG_DONE_IMAGE 0x48              /* btn_done.png, the Back button's picture */
#define RG_BUTTON_ID 0x5247             /* 'RG': clear of the screen's own ids (0..13) and Solidarity's 0x534F */
#define RG_BUTTON_X 891                 /* 1024 - 40 - 93: Back's place (x 40, a 93-pixel frame) mirrored */
#define RG_BUTTON_Y 722
/* WHAT FITS (measured with the game's own glyph table of ldwBurweed27, the renderer's default font that a button's
   label and the message line use: data/font_glyph_tables.json; tests/test_vv5_recharge_god_powers.py).  The label
   is "Refill", 55 pixels in the 93-pixel frame ("Recharge" is 95: wider than the frame).  The message line is
   centered at x 500 (its label 0x40DD90, alignment 1, as the screen's title); the longest message here is 607
   pixels, x 197..803: clear of Back (x 40..133) and of this button (x 891..984). */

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
#define RG_MESSAGE 0x520F68u            /* the Tech screen's message line: text (0xFF bytes), +0x100 until when */
#define RG_MESSAGE_CAP 0xFF
#define RG_MESSAGE_UNTIL 0x100u
#define RG_CLOCK 0x4036E0u              /* thiscall(manager) -> seconds */
#define RG_MESSAGE_SECONDS 5

#define RG_VILLAGE_CHANGED 24           /* parentage_export.c's KIND_VILLAGE: "Village changed" */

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
typedef unsigned int (__fastcall *rg_clock_fn)(void *manager, void *edx);
typedef int (__stdcall *rg_wide_record_fn)(int game, int kind, const char *text);

static int g_installed;
static unsigned int g_bought;           /* purchases this session (the tests read it) */
static int g_last;                      /* the last click's answer (the tests read it) */
static char g_label[64];                /* the button keeps a pointer to its label: kept here */

enum { RG_BOUGHT = 1, RG_FULL = 2, RG_POOR = 3, RG_NO_VILLAGE = 4, RG_REFUSED = 5 };

static unsigned char *rg_manager(void) {
    return *(unsigned char **)(UINT_PTR)RG_MANAGER_WORD;
}

/* The message line, as 0x44EF60 sets it: the text, shown RG_MESSAGE_SECONDS seconds. */
static void rg_say(unsigned char *manager, const char *text) {
    char *line = (char *)(UINT_PTR)RG_MESSAGE;
    lstrcpynA(line, text, RG_MESSAGE_CAP);
    *(unsigned int *)(UINT_PTR)(RG_MESSAGE + RG_MESSAGE_UNTIL) =
        ((rg_clock_fn)(UINT_PTR)RG_CLOCK)(manager, NULL) + RG_MESSAGE_SECONDS;
}

static void rg_sound(int id) {
    ((rg_sound_fn)(UINT_PTR)RG_SOUND)((void *)(UINT_PTR)RG_SOUNDS, NULL, id);
}

/* The purchase's "Village changed" record, when the Parentage Export has the village-wide record. */
static void rg_log(int energy_before, int energy_after, int tech_before, int tech_after) {
    static rg_wide_record_fn write_wide;
    static int looked;
    char lines[256];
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
    wsprintfA(lines, "  Divine Energy: %d -> %d\n  Tech points: %d -> %d\n  Changed by: Recharge God Powers\n",
              energy_before, energy_after, tech_before, tech_after);
    write_wide(RG_GAME, RG_VILLAGE_CHANGED, lines);
}

static int rg_buy(void) {
    unsigned char *manager = rg_manager();
    int *tech = (int *)(UINT_PTR)RG_TECH;
    int cap, energy, tech_before;
    char text[RG_MESSAGE_CAP + 1];
    if (manager == NULL) {
        return RG_NO_VILLAGE;
    }
    rg_sound(RG_SOUND_CLICK);
    cap = *(int *)(manager + RG_CAP);
    energy = *(int *)(manager + RG_ENERGY);
    tech_before = *tech;
    if (energy >= cap) {
        rg_say(manager, vvfp_tr("vvfp.recharge/vvfp_recharge_god_powers.full",
                                "Divine Energy is already full: nothing was taken.", RG_MESSAGE_CAP));
        return RG_FULL;
    }
    if (tech_before < RG_PRICE) {
        rg_say(manager, vvfp_tr("vvfp.recharge/vvfp_recharge_god_powers.poor",
                                "Recharging needs 2,000 tech points: nothing was taken.",
                                RG_MESSAGE_CAP));
        return RG_POOR;
    }
    ((rg_add_fn)(UINT_PTR)RG_ADD_ENERGY)(manager, NULL, cap - energy);
    if (*(int *)(manager + RG_ENERGY) != cap) {
        /* The game's adder did not fill it (never in the stock game): nothing is charged. */
        rg_say(manager, vvfp_tr("vvfp.recharge/vvfp_recharge_god_powers.refused",
                                "Divine Energy could not be recharged: nothing was taken.", RG_MESSAGE_CAP));
        return RG_REFUSED;
    }
    ((rg_add_fn)(UINT_PTR)RG_ADD_TECH)(tech, NULL, -RG_PRICE);
    if (*tech < 0) {
        *tech = 0;
    }
    ++g_bought;
    rg_log(energy, cap, tech_before, *tech);
    lstrcpynA(text, vvfp_tr("vvfp.recharge/vvfp_recharge_god_powers.bought",
                            "God Powers recharged: 2,000 tech points spent.",
                            RG_MESSAGE_CAP), sizeof text);
    rg_say(manager, text);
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

/* In the Tech screen's constructor: the "Refill" button, made and attached as the Back button is. */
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
    picture = ((rg_image_fn)(UINT_PTR)RG_IMAGE)(manager, NULL, RG_DONE_IMAGE);
    button = ((rg_button_fn)(UINT_PTR)RG_BUTTON_NEW)(button, NULL, RG_BUTTON_ID, picture, RG_BUTTON_X, RG_BUTTON_Y,
                                                     screen, 0);
    if (button == NULL) {
        return;
    }
    lstrcpynA(g_label, vvfp_tr("vvfp.recharge/vvfp_recharge_god_powers.button", "Refill", sizeof g_label),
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
