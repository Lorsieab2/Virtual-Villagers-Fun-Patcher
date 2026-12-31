from __future__ import annotations

import hashlib
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import vv_fun_patcher as patcher


FEATURE_ID = "vv3_everyone_tries_on_robe"
MODES = (
    "collection_progression",
    "immediate_fixed",
)
STOCK = ROOT / "research" / "stock-executables" / "Virtual Villagers - The Secret City.exe"
EXPANDED_PROTOTYPE = ROOT / "research" / "vv3-expanded-prototype.exe"
PAYLOAD_SHA256 = "84C1A3C27B4811AA8B28BD3C3AE53583186FD4CBB629D93CA09364E0DD12CB9C"
ZERO_CAVE_SHA256 = "076A27C79E5ACE2A3D47F9DD2E83E4FF6EA8872B3C2218F66C92B89B55F36560"
ISOLATED_RESULTS = {
    "stock": (
        "28F52D80328ED5DCC636C914848FA64316BC962E8037906DCE5206C5D623FA5F",
        "AD570D00",
    ),
}
# Re-pinned for the VV3 slot counter's active-flag BYTE test: rendering this patch alone with
# main 5aa370fc and with the branch differs only in the PE CheckSum (0x160) and the counter's
# operand-size byte 0x7B326 (83 -> 80), which the population modes' safety rows carry; the same
# holds for BASE_RESULTS (the same modes with no optional patch).
# These, BASE_RESULTS and STOCK_CATALOG_COMPOSITION_RESULTS include the 4 GB memory flag every patched game gets (0x11E) and its checksum.
RENDERED_RESULTS = {
    "collection_progression": (
        "106FDD619B562B16A23385CD3E9D0D4F06359CC8EE28327E6B0258FF11E7689E",
        "B53B0D00",
    ),
    "immediate_fixed": (
        "91CB450C6A9E541C3F6E4FD46FE6BA2287246AB782F60FEDE9D3979647CAFAC0",
        "B37D0D00",
    ),
}
BASE_RESULTS = {
    "collection_progression": "A6394723786261A529D24A98FC5F1852E3EB6F3317AC34F1CD246424E0A55212",
    "immediate_fixed": "973F99547982BC0C43A1947AF815248CEA0FA4AC0AA4CB026808662C7630B0AA",
}
EXPANDED_COMPOSITION_RESULTS = {
    "experimental_expanded_256": (
        "20B68A0F5BA4E9869C4F7FD9C53E6E81610EDC259E9F4906C201CF7D519E237C",
        "67E80C00",
    ),
    "experimental_expanded_256_progression": (
        "CC0A7F1B17099C6F29BE0BC163BBDBDB94F43398CB6BC10905811645842A2282",
        "71630D00",
    ),
}
# Composing every VV3 feature. These move whenever any VV3 feature's bytes
# change. They last moved for two reasons at once: the statistics feature's
# skeleton-pickup burial counter (a seven-byte detour at 0x62293 and a wrapper
# at cave+0x190), VV3 parentage joining the catalog, and the Chiefs Robed
# counter's wrapper on the robing routine sub_45FBC0 (cave+0xB2). The uninstall
# roundtrip asserted alongside them is the property that actually matters, and
# it is unaffected by either.
STOCK_CATALOG_COMPOSITION_RESULTS = {
    # Re-pinned when Checked Skill Preferences are listed as Jobs on Graves (vv3_preferred_job_graves) joined the
    # catalog: rendering the full catalog without that row gives exactly the previous pins in every mode; with it,
    # 80-81 bytes differ, every one inside its Roster writer block (0x5504E..0x550AB) or the PE CheckSum
    # (0x160..0x163); the length is unchanged.
    # Re-pinned when Children's Graves Say Apprentice (vv3_apprentice_graves) joined the catalog: rendering the full
    # catalog without that row gives exactly the previous pins in every mode; with it, 77-78 bytes differ, every one
    # inside its own grave-dialog edits (0x1E939..0x1E995) or the PE CheckSum (0x160..0x163); the length is unchanged.
    # Re-pinned again when 0.1-10x Tech Cost (vv3_tech_cost_multiplier) joined the catalog too: its only bytes are the
    # 16 price-table dwords (0xA8194..0xA81E3) and the PE CheckSum (0x160..0x163); the length is unchanged.
    # Re-pinned for the v1.35.91 in-place update (#708, #709): verified by rendering the full catalog with and
    # without the two new cloud rows -- in every mode only the PE CheckSum (0x160..0x162) and the Disable Clouds
    # jump (0x6C3BD..0x6C3BF) differ; the Overview Map water fix adds its two bytes sites inside Fix Vanilla Bugs.
    # Re-pinned when the fix-huts page gained the catch-up worker's decision
    # stub (one roll per catch-up decision, Codex on #494). Justified BEFORE
    # re-pinning by rendering the full catalog at the preceding commit and on
    # the change and diffing byte for byte: in every mode only the PE CheckSum
    # (0x160..0x161), the six-byte worker entry at 0x5BF00 and the stub and its
    # export name inside the fix-huts overlay (0xCBB60..0xCBBEB) differ; nothing
    # else moved and the length is unchanged.
    # Re-pinned again when the parentage feature gained the birth hook:
    # three site rewrites, plus a body, export name and stubs placed in
    # the feature's own overlay. Verified before re-pinning that every
    # differing byte lies inside that overlay (0xCB400, length 0x400)
    # and that nothing outside it moved.
    # Re-pinned when the shared parentage-export DLL gained the father's age at
    # conception and the recovery/twins/village fixes: its hash changed, and
    # VV3's parentage trampoline embeds that hash, so the composed render
    # shifted -- both the digest and the PE checksum word at 0x160 moved, for
    # all five games.
    # Re-pinned when VV3's caller selector widened to full 32-bit return
    # addresses and stopped defaulting an unknown caller to the EDI branch.
    # Justified BEFORE re-pinning by rendering this executable from the
    # current tree and from the previous manifest and diffing them byte for
    # byte: 53 differing bytes, of which 0x160..0x162 are the PE CheckSum
    # (PE+0x58; SizeOfImage is unchanged at 0x2E1000) and 0xCB41E..0xCB467
    # are the trampoline itself, disassembling from
    #     cmp byte ptr [esp+0x24], 0x43
    # to
    #     cmp dword ptr [esp+0x24], 0x458343
    #     cmp dword ptr [esp+0x24], 0x45B8CE
    # Nothing outside those two regions moved, and this test was green at
    # the preceding commit, so the move is caused by that change alone.
    # Re-pinned for the B caller's father slot correction. A full-catalog
    # before/after byte comparison found 34 changed bytes in each mode:
    # two PE checksum bytes and 32 within the parentage trampoline at
    # 0xCB000..0xCB078. No other rendered bytes changed.
    # Re-pinned again for caller B's second gender path. Relative to the
    # preceding PR commit, each render changes 38 bytes in the parentage
    # trampoline (through page offset 0x71) and only its PE checksum:
    # three checksum bytes in stock/collection_progression, two in
    # immediate_fixed. The optional overlay has those same 38 code changes.
    # Re-pinned when Tribal Chief Lessons Stop at 50 joined the catalog.
    # Justified BEFORE re-pinning by rendering the full catalog with and
    # without that row and diffing byte for byte: 136-137 differing bytes per
    # mode, every one inside its own overlay (0xCBC00..0xCC000), its seven-byte
    # site at 0x58F11 (callback 42's push 5; call RNG) or the PE CheckSum at
    # 0x160..0x163; nothing else moved and the length is unchanged.
    # Re-pinned when Builders Fix Huts When Idle gained its food-gate stub.
    # Justified BEFORE re-pinning by rendering the full catalog on main
    # (bfb06b3e) and on the branch and diffing byte for byte: 131-132
    # differing bytes per mode, every one inside the fix-huts overlay
    # (0xCB800..0xCBC00), its new nine-byte site at 0x5C229 (the low-food
    # farming test) or the PE CheckSum; nothing else moved.
    # Re-pinned when the fix-huts page gained the dispatcher stub for the
    # Villagers Work Their Own Job First addendum. Justified BEFORE re-pinning by
    # rendering the full catalog on main (ac363f0e) and on the branch and
    # diffing byte for byte: 168 differing bytes per mode, every one inside the
    # fix-huts overlay (0xCB800..0xCBC00), the dispatcher's ten-byte entry at
    # 0x5AF00 or the PE CheckSum; nothing else moved.
    # Re-pinned when VV1 Mushroom/Collectible Duplication Cheat joined the catalog.
    # Justified BEFORE re-pinning by rendering the full catalog without and
    # with the row and diffing byte for byte: 4 differing bytes per mode, the
    # row's two-byte jne at 0x2DDCF and two bytes of the PE CheckSum.
    # Re-pinned when Super-Secret Golden Mushroom joined the catalog (its
    # spawn/award bytes, which had left this pin stale, and its image
    # companion's loader). Justified BEFORE re-pinning by rendering the full
    # catalog without and with vv3_super_secret_golden_mushroom: without it
    # the render is exactly the previous pin (8D2F94DB.../C8D3D920.../
    # CEB5275D...) in every mode; with it, 120 differing bytes per mode, every
    # one inside the row's own patch ranges (0x2DA8B, 0x2DA94, 0x2FAD1,
    # 0x2FB51, 0x2E064, the loader call at 0x2795E, its stub at 0x7BDBB and
    # its DLL name at 0xB4800) or the PE CheckSum at 0x160..0x163; nothing
    # else moved and the length is unchanged.
    # Re-pinned when that row's spawn roll moved into its companion (2026-09-29).
    # Justified BEFORE re-pinning: with the previous rows and DLL the render
    # is exactly the previous pin (EBD8F98E.../0DFAB1EB.../4943FDCA...); with
    # the new rows, 16/16/17 differing bytes per mode, every one inside the
    # row's own ranges at 0x2FAD1 and 0x2FB51 or the PE CheckSum at
    # 0x160..0x163; the length is unchanged.
    # Re-pinned when Origins "Cure all" moved its People Cured increment from
    # the statistics block's save-time copy [edi+0x4FC] to the live counter
    # [0x5824B0] (2026-09-30). Justified BEFORE re-pinning: with the previous
    # vv3_origins_feature.json the render is exactly the previous pin
    # (D4C10313.../D3BD1ECB.../91599ED3...); with the new one, the only
    # differing bytes in every mode are 0x7B752..0x7B755 (that instruction's
    # ModRM and operand) and the PE CheckSum at 0x160..0x161.
    # Re-pinned for the Nature honey refill (#468) on top of main (2026-09-30).
    # Justified BEFORE re-pinning: main's tree reproduces the previous pins, and every
    # byte that differs lies inside the honey-refill patch records or the PE CheckSum.
    # Re-pinned for the rare collectible retry (#470) on top of main (2026-09-30).
    # Justified BEFORE re-pinning: main's tree reproduces the previous pins, and every
    # byte that differs lies inside the rare-collectible patch records or the PE CheckSum.
    # Re-pinned for village-wide Running clearing a Running Dislike (#478) on top of main
    # (2026-09-30). Justified BEFORE re-pinning: main's tree reproduces the previous pins;
    # the only differing bytes are the PE CheckSum.
    # Re-pinned when Origins began carrying the main-menu Start Over reset
    # (2026-09-30). Justified BEFORE re-pinning: origin/main reproduces the
    # previous pins (26E20313.../2CC59D13.../DC755117...); the only differing
    # bytes are 0x6B7E5..0x6B7E8 (the rewritten call's rel32), the stub at
    # 0xA3F90..0xA3FFA (.rdata tail, which Origins maps as code) and the PE
    # CheckSum at 0x160..0x162.
    # Re-pinned when Builders Fix Huts When Idle began wrapping the idle
    # scheduler (one 75% roll per decision) and handing every option list to
    # VvfpFixHutsFilter (build first, fix last), merged on top of the Start Over
    # pins above. Justified BEFORE re-pinning: rendering the complete catalog
    # with main (1a63dd73) and with the merged branch, the only differing bytes
    # in all three modes are the PE CheckSum (0x160..0x162), the scheduler entry
    # 0x5BFE0..0x5BFE5 and the fix-huts overlay (0xCB800..0xCB8B0, the stub and
    # export name at 0xCBB00..0xCBBD4).
    # Re-pinned when Manual Drop-Breeding overrides Birth Control joined the
    # catalog. Justified BEFORE re-pinning: rendering the complete catalog with
    # main (29a88fff) and with the merged branch, the only differing bytes in all
    # three modes are the patch's own 0x586F3..0x586F8 and the PE CheckSum
    # (0x160..0x162).
    # Re-pinned when Manual Drop-Breeding stopped lifting the refusal for
    # villagers pairing up on their own (the drop test). Justified BEFORE
    # re-pinning: rendering the complete catalog with main (dc9a9b31) and with
    # the branch, the only differing bytes in all three modes are the patch's
    # own 0x586F4..0x586FF and 0x58741..0x5874C and the PE CheckSum
    # (0x160..0x162).
    # Re-pinned when The Secret City's catch-up research pick moved into an exe-side
    # stub, merged on top of main fa2e87af. Justified BEFORE re-pinning: rendering the
    # complete catalog with main and with the merged branch, the only differing bytes in
    # all three modes are the PE CheckSum (0x160..0x161), the site 0x5BF52..0x5BF56 and the
    # stub at 0xCBA8A..0xCBAFE.
    # Re-pinned for Fix Vanilla Bugs (vv3_fix_vanilla_bugs). Justified BEFORE
    # re-pinning: rendering the complete catalog with main e434757a and with the
    # branch, the only differing bytes in all three modes are the PE CheckSum
    # (0x160..0x162) and the row's own 0x173E1, 0x1779A..0x177CA and 0x180FB.
    # Re-pinned for the 150-villager save fix in Fix Vanilla Bugs and the slot counter's
    # active-flag BYTE test. Justified BEFORE re-pinning: rendering the complete catalog
    # with main 5aa370fc and with the branch, the only differing bytes in all three modes
    # are the PE CheckSum (0x160..0x162), the row's own 0x3571A..0x3578E, 0x5C88E..0x5C8CF
    # and 0x5EFC5..0x5EFE2, and the counter's operand-size byte 0x7B326 (83 -> 80).
    # Re-pinned for #506's dead-code removal. Justified BEFORE re-pinning:
    # rendering the complete catalog with main 934c5084 and with the branch, the
    # only differing bytes in all three modes are the PE CheckSum (0x160..0x163),
    # the Cure helper's below-row-5 arm 0x7B669..0x7B676, the village-wide
    # entry's invalid-command return 0x7B84E..0x7B861 and the Tech menu's
    # legacy tail 0xA3670..0xA367E -- each now a short jump over zeros.
    # Re-pinned for Fix Vanilla Bugs' every-default-name fix: putting its two
    # sites (0x5C677 push 0x7B, 0x5C683 inc eax) back to stock and recomputing
    # the CheckSum gives the previous digest in all three modes.
    # Re-pinned for Full Names on the Details Screen and Fix Vanilla Bugs' '%' fixes: putting their
    # six sites back to stock and recomputing the CheckSum gives the previous digest in all three
    # modes.
    # Re-pinned for Fix Vanilla Bugs' Details-screen likes/dislikes (a negative slot is skipped):
    # putting its two 4-byte sites (0x5537C, 0x547FC) back to stock and recomputing the CheckSum
    # gives the previous digest in all three modes.
    # Re-pinned for the Details rows 0-3 dead-villager refusal (payload +0x320 check, detail_menu).
    # Re-pinned for Fix Vanilla Bugs' Details name box identity guard: putting its rows
    # (tests/test_details_name_identity.py) back to stock and recomputing the CheckSum gives the
    # previous digest in all three modes.
    # Re-pinned when Fruit Counts When It Reaches the Food Bin joined the catalog.
    # Justified BEFORE re-pinning by rendering the full catalog with and without that
    # row and diffing byte for byte: 97 differing bytes per mode, every one inside its
    # three rows (0x34A9B..0x34ABA, 0x34C27..0x34C2B, 0x34C44..0x34C7F) or the PE
    # CheckSum at 0x160..0x163; the length is unchanged.
    # Re-pinned for Fix Vanilla Bugs' catch-up hut walk: putting its one site (0x53B73, 90 90 ->
    # 75 19) back to stock and restoring the previous CheckSum gives the previous digest in all
    # three modes.
    # Re-pinned for the v1.35.81 release, which carries both of the above: the combined render
    # differs from the fruit-only render only at 0x53B73..0x53B74 and the PE CheckSum, and from
    # the hut-only render only inside the fruit rows above and the PE CheckSum, in all three modes.
    # Re-pinned when the fruit row took in the rain lift's fruit (Depositing food). Justified BEFORE
    # re-pinning by rendering the full catalog on main (648bef29) and on the branch and diffing
    # byte for byte: 58-59 differing bytes per mode, every one inside the row's ranges
    # 0x34B4C..0x34B51, 0x34BFF..0x34C0A, 0x34C27..0x34C2F, 0x34C44..0x34C7F and 0x34CCE..0x34CD3
    # or the PE CheckSum at 0x160..0x163; the length is unchanged.
    # Re-pinned again in the same update for the Nature honey refill's carried remainder: against
    # main (648bef29) the full catalog now differs in 128-129 bytes per mode, every one inside the
    # fruit row's ranges above, the honey row's clock-read site 0x319F4..0x319F8, its stock
    # arithmetic restored at 0x319F9..0x31A08, its cave 0x7B2A0..0x7B2DF, or the PE CheckSum.
    # Re-pinned once more for Checked Skill Preferences are listed as Jobs on Graves (vv3_preferred_job_graves): without
    # it the render equals the 0.1-10x Tech Cost pins; with it 80-81 bytes differ, all in its writer block
    # (0x5504E..0x550AC) or the PE CheckSum.
    # Re-pinned for Hungrier Villagers (vv3_hungrier_villagers): without it the render equals the pins above; with
    # it exactly 3 bytes differ in every mode, the meal immediates 0x60081 and 0x600C5 and the PE CheckSum byte 0x161.
    # Re-pinned for All Fruit Trees Refill to Full (vv3_fruit_trees_refill_to_full): without it the render equals the
    # pins before it (D539EA47..., 3C4A5D42..., 68E8C59C...); with it only 0x347EB..0x347F1 (the refill's add) and the
    # PE CheckSum (0x160..0x162) differ, in every mode; the length is unchanged.
    # Re-pinned for Picked Up Collectibles Stay Collected When Dropped (vv3_collectibles_stay_collected): without it
    # the render equals the pins before it (FB106BB0..., 9E0FEA89..., EAB765F8...); with it exactly 15 bytes differ in
    # every mode, the two area-test NOPs 0x2DEEA..0x2DEEF and 0x2DF1A..0x2DF1F and the PE CheckSum; same length.
    # Re-pinned for Villagers Work Their Own Job First (#807): the catch-up worker's Parenting pick (0x45BF52) is no
    # longer diverted and the dispatcher stub's protocol changed. Rendered from 3584eb2f2 and from this tree and
    # compared byte for byte: only the PE CheckSum (0x160..0x162), 0x5BF52..0x5BF56 (back to the stock cmp/jne) and
    # the fix-huts overlay's stubs (0xCBA0C, 0xCBA2A..0xCBAFE) differ, in every mode; same length.
    # Re-pinned on the v1.35.97 integration branch for Birth Control's catch-up gate (#829, which itself says only
    # 0x5BF63 and the PE CheckSum differ): a fresh render of the merged catalog.
    # Re-pinned when All Villagers are 18 (the village-wide VVFPOWU payload at 0x7B820) began moving the lived age
    # (+0xE74) and a running conception mark (+0xE8C) with the age (v1.35.97): that payload and the PE CheckSum only.
    # Re-pinned for Fix Vanilla Bugs' collectible pickup reach (#889, vf0 0x42D5E0's `mov edi, 0x384` at 0x42D5EE):
    # putting 0x42D5EF..0x42D5F1 back to stock and the previous CheckSum gives the previous digests (D0D8EAE4...,
    # 745719D7..., DD2876EF...) in all three modes; nothing else differs.
    "stock": (
        "148428F6706FC2587ED23458FBACF9D3DF7A27938E082EC451E02841AC34EF0B",
        "0E000D00",
    ),
    "collection_progression": (
        "06BB729FDDF7DEE2ED7A515687C6751751A49E75D8AABD8C096A117D27CD5899",
        "0E190D00",
    ),
    "immediate_fixed": (
        "8E63B9ED79AA50D1CBD6924CDA41649A7959AC8F30BE06C2CE36A7EB79F29331",
        "0C5B0D00",
    ),
    # Re-pinned for the hospital tables' Fix Vanilla Bugs bytes (052a1b81), which changed this
    # render on main without re-pinning it: the three digests above are main's own render at
    # 33e96f52, byte for byte (the speed-change timers companion ships no executable bytes).
    # Re-pinned for Fix Vanilla Bugs' zero-length line fix (no divide by zero in the rain): putting its
    # two sites (0x3EB9..0x3EC5, 0x45A4..0x45AE) back to stock and restoring the previous CheckSum
    # gives the previous digest in all three modes.
    # Re-pinned for Every Island Event Can Happen (vv3_every_island_event_can_happen): without it the render equals
    # the pins before it (B8B3AC4E..., B099D35A..., 8F040287...); with it 15/15/14 bytes differ, every one inside the
    # row's own sites (0x157FB..0x157FF, 0x15817..0x1581A, 0x159DD, 0x15C6B, 0x15C81, 0x17217) or the PE CheckSum
    # (0x160..0x163); the length is unchanged.
}



def digest(data: bytes | bytearray) -> str:
    return hashlib.sha256(data).hexdigest().upper()


class VV3EveryoneTriesOnRobeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.build = next(item for item in patcher.load_builds() if item.id == "vv3")
        cls.feature = patcher.get_fun_patch(FEATURE_ID)
        cls.payload_row = next(
            row for row in cls.feature.patches if row["offset"] == "0xB4100"
        )
        cls.payload = bytes.fromhex(cls.payload_row["after"])

    def test_visible_optional_catalog_entry_is_unselected_by_default(self) -> None:
        raw = self.feature.raw
        self.assertTrue(raw["enabled"])
        self.assertTrue(raw["catalog_enabled"])
        self.assertFalse(raw["catalog_hidden"])
        # No `default_selected`: nothing reads it (the GUI ticks by
        # default_fun_patch_selection), so it was removed as dead.
        self.assertNotIn("default_selected", raw)
        self.assertEqual(tuple(raw["supported_modes"]), ("stock", *MODES))
        self.assertEqual(raw.get("dependencies", []), [])
        self.assertEqual(
            patcher.resolve_fun_patch_ids([], game_id="vv3"),
            [],
        )
        self.assertEqual(
            patcher.resolve_fun_patch_ids([FEATURE_ID], game_id="vv3"),
            [FEATURE_ID],
        )

    def test_exact_reviewed_payload_and_three_owned_ranges(self) -> None:
        self.assertEqual(len(self.payload), 512)
        self.assertEqual(digest(self.payload), PAYLOAD_SHA256)
        # The wrapper is followed by NOP padding out to the owned length.
        self.assertEqual(set(self.payload[-16:]), {0x90})
        zero_cave = bytes.fromhex(self.payload_row["before"])
        self.assertEqual(len(zero_cave), 512)
        self.assertEqual(digest(zero_cave), ZERO_CAVE_SHA256)

        common = {row["offset"]: row for row in self.feature.patches}
        self.assertEqual(set(common), {"0x280", "0x29C", "0xB4100"})
        self.assertEqual(common["0x280"]["before"], "04000000")
        self.assertEqual(common["0x280"]["after"], "00100000")
        # D166 fix: the VirtualSize patch above only extended the declared
        # size of .shr; it never set the section's own executable
        # permission bit, so the robe wrapper it maps was written into a
        # page Windows would refuse to execute. This second patch adds the
        # missing permission bit (0x20000000) while preserving every other
        # bit already set on the section.
        self.assertEqual(common["0x29C"]["before"], "400000D0")
        self.assertEqual(common["0x29C"]["after"], "600000F0")
        for mode in MODES:
            rows = self.feature.raw["patch_mode_overrides"][mode]
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["offset"], "0x22B2A")
            self.assertEqual(rows[0]["before"], "60194200")
            expected = "00117A00" if mode.startswith("experimental_") else "00816C00"
            self.assertEqual(rows[0]["after"], expected)

    def test_initiator_uses_stock_callback_and_fanout_assigns_the_robe_action(self) -> None:
        """The initiator keeps the complete stock drop path; everyone else is
        interrupted into the robe action through the stock dispatcher.

        The wrapper used to broadcast by calling the stock drop handler
        ``0x421960`` once per villager.  That function is gated on the
        robe-candidate flag ``[record+0xE80]`` and returns ``xor al,al`` without
        assigning anything when it is clear, so for every non-candidate the
        broadcast was a silent no-op: they kept their current action and never
        walked to the amphitheatre.

        The fanout calls ``0x455570(record, 0x38, ptr)``: the same action
        dispatcher the stock success path uses, writing the villager's action
        field ``+0xF24`` and dispatching through the global table at
        ``0x596970``.

        The action id is ``0x79``, and that was established by reading the
        RUNNING GAME rather than the disassembly. Two earlier versions of this
        patch argued the id from static reading and both were wrong.

        During the event, a live dump of every villager's ``+0xF24`` showed:

            147 villagers holding 0x39
              1 villager  holding 0x79

        which is precisely the reported "one person tries on the robe and
        everyone else does lecturing". So ``0x39`` is the LECTURE action and
        ``0x79`` is the robe action.

        The stock robe branch at 0x4219A8 does TWO things, and the fanout used
        to do only the second::

            push 0 / push 0x64
            push 5 / rand / add eax,0x261 / push eax     ; x = 609 + rand(5)
            push 5 / rand / add eax,0x1E8 / push eax     ; y = 488 + rand(5)
            0x4611B0(x, y, 0x64, 0)                      ; the WALK DESTINATION
            0x455570(record, 0x78 or 0x79, scratch)      ; the action

        Without the destination there is nowhere for the action to carry the
        villager. ``+0xE88`` selects between the two robe actions in stock, so
        the fanout mirrors that test instead of hard-coding one -- which is
        what "the same action the player's drop uses" means.

        The ``+0xE80`` flag the old code gated on is never written anywhere in
        .text, so the branch that reads it can never be taken; that is why the
        broadcast assigned nothing.
        """
        stock_call = bytes.fromhex("B860194200FFD0")   # mov eax,0x421960 ; call eax
        dispatch = bytes.fromhex("B870554500FFD0")     # mov eax,0x455570 ; call eax

        # Exactly one stock drop call remains: the dropped initiator.
        self.assertEqual(self.payload.count(stock_call), 1)
        # ...and it is the first thing the wrapper does, with AL preserved.
        self.assertLess(self.payload.index(stock_call), self.payload.index(dispatch))
        self.assertIn(bytes.fromhex("88C384C0"), self.payload)  # mov bl,al ; test al,al

        # The fanout assigns the robe action through the stock dispatcher.
        self.assertEqual(self.payload.count(dispatch), 1)
        # Both robe actions are present, selected by +0xE88 exactly as stock
        # does. 0x79 is the one the live trace saw on the dropped villager.
        self.assertIn(bytes.fromhex("6A79"), self.payload)      # push 0x79
        self.assertIn(bytes.fromhex("6A78"), self.payload)      # push 0x78
        self.assertNotIn(
            bytes.fromhex("6A39"), self.payload,
            "0x39 is the LECTURE action -- fanning it out is the reported bug: "
            "everyone stands around lecturing while one villager robes",
        )
        # The walk destination must be set, or the action carries them nowhere.
        self.assertIn(
            bytes.fromhex("B8B0114600FFD0"), self.payload,   # mov eax,0x4611B0 ; call
            "the fanout must send each villager to the amphitheatre",
        )
        self.assertIn(bytes.fromhex("0561020000"), self.payload)   # add eax, 0x261
        self.assertIn(bytes.fromhex("05E8010000"), self.payload)   # add eax, 0x1E8
        self.assertIn(bytes.fromhex("89F9"), self.payload)      # mov ecx,edi (thiscall)
        # The loop counter and record cursor are preserved across game code.
        self.assertIn(bytes.fromhex("5157"), self.payload)      # push ecx ; push edi
        self.assertIn(bytes.fromhex("5F59"), self.payload)      # pop edi ; pop ecx

        # The initiator gate: active, living, non-nursing, and left by the stock
        # handler in a robe action.
        #
        # 0x39 MUST be among the accepted ids. The stock callback's success path
        # ends with 0x455570(initiator, 0x39, ptr), whose first instruction is
        # `mov [ecx+0xF24], eax` with eax = 0x39 -- so that is the value sitting
        # in the field the moment the callback returns. Accepting only 0x78/0x79
        # made this gate unsatisfiable, the fanout never ran, and the village
        # kept stock behaviour: one villager robed and the stock crowd call
        # 0x45E0C0(0x38, 7, -1, 0) sent seven others to lecture.
        for label, encoding in (
            ("initiator active +0xF10", "83BE100F000000"),
            ("initiator living +0xE78", "83BE780E000000"),
            ("initiator non-nursing +0xE8C", "83BE8C0E000000"),
            ("initiator action +0xF24 accepts 0x78", "83F878"),
            # 0x39 is deliberately NOT accepted: it is the action the
            # CHIEF's drop produces, and stock answers that with the chief
            # lecturing. Accepting it fanned the robe out and minted a
            # second chief.
            ("initiator action +0xF24 accepts 0x79", "83F879"),
        ):
            with self.subTest(gate=label):
                self.assertIn(bytes.fromhex(encoding), self.payload)

        # Only the two exact stock runtime bounds are accepted, and the scan
        # walks the record array by its exact stride.
        self.assertIn(bytes.fromhex("81F996000000"), self.payload)   # cmp ecx,150
        self.assertIn(bytes.fromhex("81F900010000"), self.payload)   # cmp ecx,256
        self.assertIn(bytes.fromhex("BF24E15900"), self.payload)     # mov edi,record base
        self.assertIn(bytes.fromhex("81C78C1F0000"), self.payload)   # add edi,0x1F8C

        # Each fanned-out record repeats the same eligibility gate.
        for label, encoding in (
            ("follower active +0xF10", "83BF100F000000"),
            ("follower living +0xE78", "83BF780E000000"),
            ("follower non-nursing +0xE8C", "83BF8C0E000000"),
        ):
            with self.subTest(gate=label):
                self.assertIn(bytes.fromhex(encoding), self.payload)

        # +0xE80 is the CHIEF flag, and the patch reads it to stay out of the
        # way. Verified live: with two chiefs present it was set on exactly
        # those two villagers and clear on the other 147. The guard bails when
        # any living villager has it, so a village that already has a chief
        # gets base-game behaviour untouched.
        #
        # Reading it is required; WRITING it would be inventing chief state,
        # and nothing here does that.
        self.assertIn(bytes.fromhex("80BF800E000000"), self.payload)   # cmp byte [edi+0xE80], 0
        self.assertNotIn(bytes.fromhex("C787800E0000"), self.payload)  # mov dword [edi+0xE80], imm
        self.assertNotIn(bytes.fromhex("C687800E0000"), self.payload)  # mov byte  [edi+0xE80], imm

        # +0xE88 IS read, and deliberately so. Stock uses it to pick between
        # the two robe actions, so reading it is how each villager gets the
        # same action the player's drop would have given it. Writing it would
        # be inventing candidate state; reading it is not.
        self.assertIn(bytes.fromhex("880E0000"), self.payload)
        self.assertIn(bytes.fromhex("80BF880E000000"), self.payload)  # cmp byte [edi+0xE88], 0

        # The walk-destination call and its argument block are now expected --
        # they are the half of the stock robe branch that was missing.
        self.assertIn(bytes.fromhex("B8B0114600FFD0"), self.payload)
        self.assertIn(bytes.fromhex("6A006A646A05"), self.payload)

        # Still no unrelated game routine.
        self.assertNotIn(bytes.fromhex("B8301C4500FFD0"), self.payload)
        # The old candidate-gated broadcast sequence must be gone.
        self.assertNotIn(bytes.fromhex("5157B860194200FFD083C40459"), self.payload)

        self.assertIn(bytes.fromhex("88D88D65F45F5E5B5DC3"), self.payload)

    def test_every_supported_mode_actually_hooks_the_wrapper(self) -> None:
        """Installing the wrapper is useless unless the callback is repointed.

        patch_mode_overrides declared the 0x22B2A hook only for
        collection_progression and immediate_fixed, while supported_modes also
        advertises stock.  In stock mode the renderer therefore applied the
        three common ranges, left the callback pointing at the stock handler
        0x421960, and the feature silently did nothing -- the catalog offered a
        patch that could not fire.  The existing mode tests missed it because
        their MODES tuple excludes stock.
        """
        overrides = self.feature.raw["patch_mode_overrides"]
        supported = tuple(self.feature.raw["supported_modes"])
        for mode in supported:
            with self.subTest(mode=mode):
                self.assertIn(
                    mode, overrides, "supported mode has no callback hook"
                )

        if not STOCK.is_file():
            self.skipTest("stock VV3 executable fixture is unavailable")
        for mode in supported:
            with self.subTest(rendered=mode):
                rendered, _ = patcher.render_patched_bytes(
                    STOCK, self.build, mode, [FEATURE_ID]
                )
                target = int.from_bytes(rendered[0x22B2A:0x22B2E], "little")
                self.assertEqual(
                    target,
                    0x6C8100,
                    f"{mode} does not repoint the robe callback at the wrapper",
                )
                self.assertNotEqual(target, 0x421960)

    def test_payload_matches_its_generator(self) -> None:
        """The cave is generated, not hand-written hex.

        This patch had no builder for its entire life: the 235-byte wrapper
        lived only as a literal in data/builds.json, which is why a broadcast
        that assigned nothing to most villagers went unnoticed.
        """
        import importlib.util

        builder_path = ROOT / "scripts" / "build_vv3_everyone_tries_on_robe.py"
        self.assertTrue(builder_path.is_file(), "the robe cave builder is missing")
        spec = importlib.util.spec_from_file_location("vv3_robe_builder", builder_path)
        module = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(module)
        except Exception as exc:  # pragma: no cover - keystone is optional
            self.skipTest(f"robe builder unavailable: {exc}")
        self.assertEqual(module.build_wrapper(), self.payload)
        self.assertEqual(module.PAYLOAD_LEN, len(self.payload))
        self.assertEqual(module.PAYLOAD_FILE_OFFSET, 0xB4100)

    def test_authenticated_stock_preimages_and_native_action_registrations(self) -> None:
        source = STOCK.read_bytes()
        self.assertEqual(len(source), 831488)
        self.assertEqual(digest(source), self.build.sha256)
        self.assertEqual(source[0x278:0x280].split(b"\0", 1)[0], b".shr")
        self.assertEqual(source[0x280:0x284], bytes.fromhex("04000000"))
        self.assertEqual(source[0x284:0x288], bytes.fromhex("00802C00"))
        self.assertEqual(source[0x288:0x28C], bytes.fromhex("00100000"))
        self.assertEqual(source[0x28C:0x290], bytes.fromhex("00400B00"))
        self.assertEqual(source[0x29C:0x2A0], bytes.fromhex("400000D0"))
        self.assertEqual(source[0x22B2A:0x22B2E], bytes.fromhex("60194200"))
        self.assertEqual(source[0x2883A:0x2883E], bytes.fromhex("96000000"))
        self.assertEqual(
            source[0x542E6:0x542F2],
            bytes.fromhex("68B01B45006A78E8BECEFEFF"),
        )
        self.assertEqual(
            source[0x542F2:0x542FE],
            bytes.fromhex("68301C45006A79E8B2CEFEFF"),
        )
        self.assertEqual(digest(source[0xB4000:0xB5000]), "AD7FACB2586FC6E966C004D7D1D16B024F5805FF7CB47C7A85DABD8B48892CA7")
        self.assertEqual(digest(source[0xB4100:0xB4300]), ZERO_CAVE_SHA256)

    def test_isolated_authenticated_stock_and_expanded_prototype_results(self) -> None:
        cases = (
            ("stock", STOCK, "collection_progression"),
        )
        for name, path, mode in cases:
            with self.subTest(name=name):
                data = bytearray(path.read_bytes())
                rows = [
                    *self.feature.patches,
                    *self.feature.raw["patch_mode_overrides"][mode],
                ]
                for row in rows:
                    offset = int(row["offset"], 0)
                    before = bytes.fromhex(row["before"])
                    after = bytes.fromhex(row["after"])
                    self.assertEqual(data[offset : offset + len(before)], before)
                    data[offset : offset + len(after)] = after
                checksum_offset, _ = patcher._pe_checksum_layout(data)
                struct.pack_into("<I", data, checksum_offset, 0)
                struct.pack_into("<I", data, checksum_offset, patcher.pe_checksum(data))
                expected_hash, expected_checksum = ISOLATED_RESULTS[name]
                self.assertEqual(digest(data), expected_hash)
                self.assertEqual(data[checksum_offset : checksum_offset + 4].hex().upper(), expected_checksum)

    def test_current_renderer_modes_and_exact_uninstall_roundtrip(self) -> None:
        for mode in MODES:
            with self.subTest(mode=mode):
                rendered, applied = patcher.render_patched_bytes(
                    STOCK, self.build, mode, [FEATURE_ID]
                )
                expected_hash, expected_checksum = RENDERED_RESULTS[mode]
                self.assertEqual(digest(rendered), expected_hash)
                self.assertEqual(rendered[0x160:0x164].hex().upper(), expected_checksum)
                owner = [
                    row for row in applied
                    if row.get("owner") == f"feature:{FEATURE_ID}"
                ]
                self.assertEqual(len(owner), 4)
                intervals = sorted(
                    (int(row["offset"], 0), int(row["offset"], 0) + len(bytes.fromhex(row["after"])))
                    for row in owner
                )
                self.assertTrue(all(left[1] <= right[0] for left, right in zip(intervals, intervals[1:])))
                self.assertEqual(rendered[0x280:0x284], bytes.fromhex("00100000"))
                self.assertEqual(digest(rendered[0xB4100:0xB4300]), PAYLOAD_SHA256)
                # D166 fix: .shr is now actually marked executable (bit
                # 0x20000000 added), not just declared bigger.
                self.assertEqual(rendered[0x29C:0x2A0], bytes.fromhex("600000F0"))
                if mode.startswith("experimental_"):
                    self.assertEqual(rendered[0x284:0x288], bytes.fromhex("00103A00"))
                    self.assertEqual(rendered[0x22B2A:0x22B2E], bytes.fromhex("00117A00"))
                    self.assertEqual(rendered[0x2883A:0x2883E], bytes.fromhex("00010000"))
                    self.assertEqual(rendered[0x27A39:0x27A3D], bytes.fromhex("E4040000"))
                    details = [
                        row for row in applied
                        if row.get("owner") == "automatic:vv3-expanded-detail-roster-layout"
                    ]
                    self.assertEqual(len(details), 151)
                    self.assertEqual(
                        len([
                            row for row in applied
                            if row.get("owner")
                            == "automatic:vv3-expanded-chief-candidate-assignment"
                        ]),
                        1,
                    )
                else:
                    self.assertEqual(rendered[0x284:0x288], bytes.fromhex("00802C00"))
                    self.assertEqual(rendered[0x22B2A:0x22B2E], bytes.fromhex("00816C00"))
                    self.assertEqual(rendered[0x2883A:0x2883E], bytes.fromhex("96000000"))

                baseline, _ = patcher.render_patched_bytes(STOCK, self.build, mode, [])
                self.assertEqual(digest(baseline), BASE_RESULTS[mode])
                removed = bytearray(rendered)
                rows = patcher._remove_feature_bytes(removed, self.feature, mode)
                # Four rows, less the two .shr header writes the safety
                # layer shares and keeps (SHARED_SECTION_HEADERS).
                self.assertEqual(len(rows), 2)
                self.assertEqual(removed, baseline)

    @unittest.skip("Expanded-256 modes were removed from the public patcher")
    def test_expanded_composition_keeps_automatic_repairs_and_removes_cleanly(self) -> None:
        compatible = [
            "vv3_nature_honey_refill",
            "vv3_nature_level_three_alters_mortality",
            "vv3_rare_collectible_retry",
            "vv3_write_village_statistics",
        ]
        for mode, expected in EXPANDED_COMPOSITION_RESULTS.items():
            with self.subTest(mode=mode):
                rendered, applied = patcher.render_patched_bytes(
                    STOCK, self.build, mode, [*compatible, FEATURE_ID]
                )
                self.assertEqual(digest(rendered), expected[0])
                self.assertEqual(rendered[0x160:0x164].hex().upper(), expected[1])
                self.assertEqual(rendered[0x27A39:0x27A3D], bytes.fromhex("E4040000"))
                self.assertEqual(
                    len([
                        row for row in applied
                        if row.get("owner") == "automatic:vv3-expanded-detail-roster-layout"
                    ]),
                    151,
                )
                self.assertEqual(
                    len([
                        row for row in applied
                        if row.get("owner")
                        == "automatic:vv3-expanded-chief-candidate-assignment"
                    ]),
                    1,
                )
                parent, _ = patcher.render_patched_bytes(
                    STOCK, self.build, mode, compatible
                )
                removed = bytearray(rendered)
                patcher._remove_feature_bytes(removed, self.feature, mode)
                self.assertEqual(removed, parent)

    def test_stock_composition_with_complete_current_vv3_catalog_is_exact(self) -> None:
        # 256 Villagers (Experimental) builds a different executable; its
        # compositions are tested in tests/test_vv3_population_256.py.
        selected = [
            item.id for item in patcher.load_fun_patches()
            if item.game_id == "vv3" and item.id not in patcher.EXPERIMENTAL_FUN_PATCH_IDS
            and item.id not in patcher.ALTERNATIVE_FUN_PATCH_IDS
        ]
        self.assertNotIn("vv3_full_mastery_all_stage_a_candidate", selected)
        for mode, expected in STOCK_CATALOG_COMPOSITION_RESULTS.items():
            with self.subTest(mode=mode):
                rendered, _ = patcher.render_patched_bytes(
                    STOCK, self.build, mode, selected
                )
                self.assertEqual(digest(rendered), expected[0])
                self.assertEqual(rendered[0x160:0x164].hex().upper(), expected[1])
                parent, _ = patcher.render_patched_bytes(
                    STOCK,
                    self.build,
                    mode,
                    [item for item in selected if item != FEATURE_ID],
                )
                removed = bytearray(rendered)
                patcher._remove_feature_bytes(removed, self.feature, mode)
                self.assertEqual(removed, parent)

    def test_owned_ranges_do_not_collide_with_existing_manifests_or_repairs(self) -> None:
        owned = ((0x280, 0x284), (0x22B2A, 0x22B2E), (0xB4100, 0xB4300))
        ranges: list[tuple[int, int, str]] = []

        def add(row: dict, owner: str) -> None:
            offset = int(row["offset"], 0)
            if "before" in row:
                length = len(bytes.fromhex(row["before"]))
            else:
                length = int(row["length"])
            ranges.append((offset, offset + length, owner))

        manifest = json.loads((ROOT / "data" / "builds.json").read_text(encoding="utf-8"))
        for game in manifest["games"]:
            if game["id"] != "vv3":
                continue
            for row in game["safety_patches"]:
                # The record guards' identical .shr header writes are shared
                # with this patch by name (SHARED_SECTION_HEADERS); the
                # renderer allows exactly those, so they are not a collision.
                shared = patcher.SHARED_SECTION_HEADERS.get(("vv3", int(row["offset"], 0)))
                if shared == (row["before"].upper(), row["after"].upper()):
                    continue
                add(row, "automatic:safety")
            for mode, variant in game["variants"].items():
                for row in variant["patches"]:
                    add(row, f"automatic:{mode}")
        for feature in patcher.load_fun_patches():
            if feature.game_id != "vv3" or feature.id == FEATURE_ID:
                continue
            for row in feature.patches:
                add(row, feature.id)
            for mode, rows in feature.raw.get("patch_mode_overrides", {}).items():
                for row in rows:
                    add(row, f"{feature.id}:{mode}")
        # expanded-256 rows are removed; nothing to collide with.
        for row in (
            patcher.VV3_EXPANDED_HEALER_ENDPOINT_REPAIR,
            *patcher.VV3_EXPANDED_CAPACITY_CORRECTIONS,
            patcher.VV3_EXPANDED_CHIEF_CANDIDATE_ASSIGNMENT_REPAIR,
            patcher.VV3_EXPANDED_DETAIL_ROSTER_CLASS_SIZE,
        ):
            add(row, "automatic:reviewed-repair")
        ranges.extend(
            (offset, offset + 4, "automatic:details")
            for offset, _before, _after in patcher.VV3_EXPANDED_DETAIL_ROSTER_DISPLACEMENTS
        )
        collisions = [
            (hex(start), hex(end), owner, hex(left), hex(right))
            for start, end, owner in ranges
            for left, right in owned
            if start < right and left < end
        ]
        self.assertEqual(collisions, [])

    def test_corrupt_owned_preimages_fail_without_touching_source(self) -> None:
        for offset, label in ((0x280, "section"), (0x22B2A, "hook"), (0xB4100, "cave")):
            with self.subTest(label=label), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / STOCK.name
                data = bytearray(STOCK.read_bytes())
                data[offset] ^= 1
                path.write_bytes(data)
                before = path.read_bytes()
                with self.assertRaisesRegex(patcher.PatcherError, "Byte guard failed"):
                    patcher.render_patched_bytes(
                        path, self.build, "collection_progression", [FEATURE_ID]
                    )
                self.assertEqual(path.read_bytes(), before)

    def test_shr_section_is_actually_executable_in_the_real_render(self) -> None:
        """Regression test for a crash-causing bug found by an independent
        PE re-parse of the real rendered output: the 0x280 patch extends
        .shr's declared VirtualSize, but a section's VirtualSize has no
        effect on whether Windows will execute code from it -- that's
        controlled by the section's own Characteristics bit 0x20000000,
        which nothing patched. The 235-byte robe wrapper this feature
        writes to 0xB4100 lived in a page Windows would refuse to execute.
        This feature has no dependency on the Origins feature (which fixes
        .shr's permissions for other VV3 patches), so any player selecting
        only "Everyone Tries on Robe" would hit this. Verified against the
        actual rendered PE section table, not the patch manifest's claims.
        """
        try:
            import pefile
        except ImportError:
            self.skipTest("pefile not available")

        for mode in MODES:
            with self.subTest(mode=mode):
                rendered, _ = patcher.render_patched_bytes(
                    STOCK, self.build, mode, [FEATURE_ID]
                )
                pe = pefile.PE(data=bytes(rendered), fast_load=True)
                shr = next(s for s in pe.sections if s.Name.rstrip(b"\0") == b".shr")
                self.assertTrue(
                    bool(shr.Characteristics & 0x20000000),
                    ".shr is still not marked executable",
                )
                self.assertGreaterEqual(shr.Misc_VirtualSize, 0x1000)


if __name__ == "__main__":
    unittest.main()
