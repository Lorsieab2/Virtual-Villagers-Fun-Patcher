/* VVFP No Racing -- "No Racing or Jumping Contest", The Tree of Life and New Believers.

   The owner (2026-12-07): "default off patches to disable Racing! and Jumping Contest! when two children are dropped
   on each other." -- "the no racing and jumping contest must be one patch!" -- "that one is off in owners defaults."

   THE STOCK GAME (every address read from the stock executables with capstone).
     Only The Tree of Life and New Believers have the two games: their executables carry "Racing!"
     (eString_Racing) and "Jumping contest" / "Jumping contest!" (eString_JumpingContest); A New Home, The Lost
     Children and The Secret City carry neither, and their drop of a child on a child starts no contest.

     A villager dropped on another goes through the village input handler's villager drop (The Tree of Life
     0x440C60, called from 0x441065; New Believers 0x443BF0, called from 0x444201).  It finds the villager under the
     drop, sends a sick one for healing, and then, when BOTH are under 14 (age below 280, +0x1B8C: The Tree of Life
     0x440CFF..0x440D1A, New Believers 0x443DFD..0x443E12), clears both villagers' steps (VV4 0x468C60, VV5 0x473440)
     and draws the game's rand(3) (VV4 0x4036D0, VV5 0x403660):
       0: both get Racing! (VV4 behaviour 0xBF, VV5 0x83);
       1: both get Jumping contest (VV4 0x43, VV5 0x49);
       2: the village's children's Jumping contest is started (VV4 0x4671A0 on 0x50E568, VV5 0x470C60 on 0x554148,
          with 0x43 / 0x49).
     Every other pair of ages goes on past that block (VV4 0x440DC9, VV5 0x443EC4).  A child dropped on a 14-17
     year old falls through every case: The Tree of Life returns doing nothing (0x440EF2); New Believers returns 0
     (0x444038), and its caller then treats the drop as a drop on the ground there (0x44420A: the area dispatcher
     0x4794A0 with 0), exactly as for a drop on nobody.

   WHAT THIS DOES.  The first instruction pair of that block -- `mov ecx, edi / call <clear steps>` (7 bytes; VV4
   0x440D20, VV5 0x443E18) -- becomes a jump to the game's own fall-through for a child dropped on a 14-17 year old:
   The Tree of Life 0x440EF2 (nothing), New Believers 0x444038 (returns 0: a drop on the ground there).  So a child
   dropped on a child is never given Racing! or Jumping contest and starts no contest; neither child's steps are
   cleared, nothing is reserved and the game's rand is not drawn.  The sick child's healing before it, and every
   other pair of ages after it, are untouched.  The jump enters the routine's own epilogue with the stack and the
   saved registers exactly as the block's other exits leave them.

   SAFETY.  Two sites (one per game), written at run time only after their stock bytes are checked
   (native/shared/install_sites.h); no executable byte is patched by the patcher.  Started by VVFP More
   Companions.dll (the third word, native/shared/startup_companions_3.h).  Nothing is written to a save, a record or
   a file; no text is shown; no debug output. */
#include <windows.h>
#include "../shared/install_sites.h"

#define NR_SITE_LENGTH 7

typedef struct nr_site {
    int game;
    unsigned int va;                        /* mov ecx, edi / call <clear steps> */
    unsigned char stock[NR_SITE_LENGTH];
    unsigned char patched[NR_SITE_LENGTH];  /* jmp <fall-through> / nop / nop */
} nr_site;

static const nr_site SITES[] = {
    /* The Tree of Life: 0x440D20 mov ecx, edi / call 0x468C60 -> jmp 0x440EF2 */
    { 4, 0x440D20u, { 0x8B, 0xCF, 0xE8, 0x39, 0x7F, 0x02, 0x00 }, { 0xE9, 0xCD, 0x01, 0x00, 0x00, 0x90, 0x90 } },
    /* New Believers: 0x443E18 mov ecx, edi / call 0x473440 -> jmp 0x444038 */
    { 5, 0x443E18u, { 0x8B, 0xCF, 0xE8, 0x21, 0xF6, 0x02, 0x00 }, { 0xE9, 0x1B, 0x02, 0x00, 0x00, 0x90, 0x90 } },
};

static int g_installed;

/* 1 when the site is installed, else 0 (the tests' emulation reads it). */
int __stdcall VvfpNoRacingInstalled(void) {
    return g_installed;
}

/* Called once by VVFP More Companions.dll before WinMain, on the game's own thread. */
void __stdcall VvfpStartup(int game, unsigned int shipped) {
    vvfp_site_write site;
    int i;
    (void)shipped;
    if (g_installed) {
        return;
    }
    for (i = 0; i < (int)(sizeof SITES / sizeof SITES[0]); ++i) {
        if (SITES[i].game == game) {
            vvfp_site_bytes(&site, SITES[i].va, NR_SITE_LENGTH, SITES[i].stock, SITES[i].patched);
            if (vvfp_install_sites(&site, 1)) {
                g_installed = 1;
            }
            return;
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
