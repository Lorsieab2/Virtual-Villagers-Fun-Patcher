/* THE EARTHQUAKE REACHES THE LATER CHIEF AND MASTERS (New Believers).  The owner, 2026-12-30: "after the last heathen
   has been completed and the first chief has been converted, all heathens including further chiefs should be able to be
   converted via earthquakes! I have a bug where a second chief spawned and they can't be converted with earthquakes".

   The Earthquake God Power (CEarthQuakeSpell 0x41F6E0) raises every living villager's Faith by 2 to 8 but skips the
   roles 12 to 17 (0x41F76B..0x41F78D), each of which is one puzzle's own Heathen in the stock game.  A role only ever
   came with a new village there; the patcher gives the real ones again after their puzzles are over -- "VVFP Heathen
   Aging.dll" a new Chief and new Masters in a regrown camp (pass_role), "VVFP Heathens Keep Masks.dll" a Retired Chief
   who goes back to the Heathens at The Spa -- and preaching refuses those roles too, so nobody could convert them.

   Now, once The Last Heathen (puzzle 25) is solved, the skip no longer holds for a
   living Heathen (the faction byte +0x1CEC), whatever the role: Faith +2 to +8 and the two-hour preaching wait, as for
   any Heathen, by the game's own code after the test; above 0 the game converts them (0x468020 -> 0x4668B0).  Before
   that, and for a believer (the Retired Chief), the skip is the stock one.

   v1.35.113 asked for The Heathen Chief (16) as well.  The owner, 2026-12-31: "once the last heathen is complete both
   earthquakes [and the] fog of doom should convert heathens" -- and a Chief who died before his puzzle was solved left
   The Last Heathen solved without it.

   Both companions above include this; the first one started writes the one site and the other finds it taken.  It is
   never part of either's own all-or-none set. */
#ifndef VVFP_LATER_HEATHENS_QUAKE_H
#define VVFP_LATER_HEATHENS_QUAKE_H

#define LQ_SITE 0x41F76Bu
static const unsigned char LQ_STOCK[6] = { 0x8B, 0x86, 0xFC, 0x1C, 0x00, 0x00 };   /* mov eax, [esi+0x1CFC] */

/* esi: the villager's record.  ecx is free here (set at 0x41F79D before its next use), eax takes the role, and the
   flags are set by the compare at 0x41F771.  0x51E008 + 8n: puzzle n's progress; 0x51DF30 + 4n: what it needs
   (0x43AE80). */
static __declspec(naked) void lq_stub(void) {
    __asm {
        mov eax, dword ptr [esi + 0x1CFC]
        cmp byte ptr [esi + 0x1CEC], 0
        je go_on
        mov ecx, 0x51E0D0               /* 25, The Last Heathen */
        mov ecx, dword ptr [ecx]
        cmp ecx, dword ptr ds:[0x51DF94]
        jl go_on
        xor eax, eax                    /* no puzzle's Heathen any more: an ordinary one */
    go_on:
        push 0x41F771
        ret
    }
}

static void lq_install(void) {
    vvfp_site_write site;
    if (vvfp_site_holds(LQ_SITE, LQ_STOCK, (int)sizeof LQ_STOCK)) {
        vvfp_site_branch(&site, LQ_SITE, (int)sizeof LQ_STOCK, LQ_STOCK, 0xE9, (const void *)lq_stub);
        (void)vvfp_install_sites(&site, 1);
    }
}

#endif
