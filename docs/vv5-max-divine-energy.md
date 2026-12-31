# Adjustable Max Divine Energy (New Believers)

The owner, 2026-12-12: "hey after the last heathen + all collections and tech upgrades, etc can you raise the max vv5
divine energy to a round 2000? thanks", then "actually make a patch for adjustable max divine energy with slider. for
owner's defaults = 9999 after all the things i just said".

Row `vv5_adjustable_max_divine_energy`, "Adjustable Max Divine Energy". Off by default and in Select All; Owner's
Defaults ticks it with the slider at 9,999. Companion: the existing "VVFP Divine Energy Cap.dll"
(`native/vvfp_divine_energy_cap`), shared with "Max Divine Energy Continues to Increase". Tests:
`tests/test_vv5_max_divine_energy.py`.

Addresses are image virtual addresses in the stock New Believers executable (SHA-256 `92946781...C65D`); its
`.text` is mapped 1:1 (VA = file offset + 0x400000).

## 1. The stock cap

Every update of the village (`0x4425A3`) runs the cap routine `0x425020` on the village manager (`edi`):

| Step | Code | Contribution |
|---|---|---|
| Believers | `0x425029..0x425036` | 5 x (`0x4713F0` + 2): every living believer and each baby a believer carries, plus 10 |
| Tribute Statue stage 1 | `0x425042` (`0x4271C0`, `ecx 0x51D950`) | +50 |
| Tribute Statue stage 2 | `0x425054` | +50 |
| The Tribute Statue puzzle (14) | `0x425067` (`0x43AE80`, `ecx 0x51E008`) | +100 |
| Spirituality (tech 5) 2 | `0x42507B` (`0x423600`, `ecx 0x51D5CC`) | +50 |
| Spirituality 3 | `0x42508F` | +50 |
| First collectible set (ids from `0x68`) | `0x42509F` (`0x413F50`) | +3 per piece below 24 (69 with 23), a flat +90 at 24 |
| Clamp | `0x4250B4` | at most 1,000 |
| Floor | `0x4250C3` | at least 0 |
| Store | `0x4250D0` | `+0x17D60` |
| "Full energy" switch | `0x4250C9` / `0x4250D8` | while byte `+0x17E11` is set: exactly 1,000 |
| Energy clamp | `0x4250E2..0x4250F4` | the Divine Energy `+0x17D64` kept at most the cap (adder `0x424F80`) |

With every bonus the cap is 5N + 400 for N believers (and carried babies): 1,000 is reached at 120 believers.
**The stock final maximum is 1,000.** New Believers' stock population ceiling is 150 (135 + 0..15 from
collections), so a full village with everything is 1,150 before the clamp.

Heathens: conversion changes a Heathen's faction in place; a converted Heathen is a believer and is counted by
`0x4713F0` (+5 each). There is no Heathen-specific term, and The Last Heathen (puzzle 25) adds nothing to the cap.
The owner's "after the last heathen + all collections and tech upgrades" is therefore the full village: 1,000 in the
normal game (about 1,160 with "Max Divine Energy Continues to Increase", which is where "a round 2000" came from).

Other writers of the cap: the village reset (`0x424826`: cap and energy 40) and a new village (`0x425DAA`: cap 50,
then the adder's 50); the next update recomputes it. `+0x17E11` is only ever cleared (`0x424807`) and lies outside the
saved part of the manager: a dormant switch.

Readers of the cap (a full byte search for `+0x17D60`): Blessings Day (`0x414B58`, energy = cap); the adder and
subtractor (`0x424FAF` / `0x424FFF`); the Tech screen's selected-power text (`0x440E71`, cap at least the cost or
"This God Power Is Locked."), its sparkles (`0x440ED6`: cap / 50 + 10 percent a frame; `0x440F20`: rand(cap / 80) + 3
for the effect spawner `0x41D460`), its lit icons (`0x441107`, `0x44147E`, `0x441569`, cap at least the table
`0x49A19C`: 10, 25, 50, 100, 150, 300, 400, 500, 600, 700, 800); the HUD's number (`0x4423CA`) and the bar's call
(`0x443201`). Readers of the energy: the power buttons (`0x422E60`, energy at least the cost `0x498840`), the HUD
number (`0x442398`), the bar, the tutorial top-up (`0x44E64A`).

## 2. Design

**Until the Tribute Statue is finished the cap is the normal game's.** The owner, 2026-12-30: "why is my divine energy max
at 400 in vv5? No matter what patch enabled, it should follow the vanilla scaling (until the statue is fully complete)".
At `0x4250E2`, every update, the companion asks the game's own test `0x43AE80` whether The Tribute Statue (puzzle 14: all
three stages) is solved. Before that it stores the formula held at 1,000, with either row or both; everything below applies
once it is solved.

The slider M (1,000 .. 9,999) sets the final maximum: **the whole stock cap curve is stretched by M / 1,000**. At
`0x4250E2`, after both store paths, the companion stores

    cap' = min(9,999, round_half_up(cap x M / 1,000))

so every step above contributes M / 1,000 times its stock amount, the stock final 1,000 becomes exactly M, and the
game's own energy clamp that follows keeps the Divine Energy at most cap'. The routine recomputes the cap from the
village on every update, so nothing compounds. A ratio was chosen over "raise only the final clamp" because with a
raised clamp alone the cap would sit at 1,000-ish levels for most of a game and then the last steps would have to
jump; scaling every step keeps the normal game's shape (a believer is worth 5 x M / 1,000).

* **God Powers.** Costs are unchanged. The game lets a power be used whenever the energy reaches its cost; the cap
  only limits how much is stored. The Tech screen's lit icons and descriptions compare the cap with the costs; they
  read the stretched cap, so they stay truthful: with a larger cap a village can store enough for a costly power
  sooner, and the screen shows it as usable exactly when it is affordable. (Hooking those readers to the stock cap
  would show powers as locked that the player can already afford.)
* **The bar** (`0x450380`) sizes its frame by the cap up to 1,000 and divides by the clamped cap. The companion passes
  it the stock-equivalent cap (the largest stock cap whose stretch is at most cap'; exact below the ceiling because a
  stretch of 1x or more never skips a whole number), with the energy and the chosen power's cost in the same share of
  it, so the bar looks exactly as in the normal game for the same village. Above 1,000 (with the other row) the
  first row's fit follows.
* **The Tech screen's sparkles** get the stock-equivalent cap too: at 9,999 the chance would be 209 percent (every
  frame).
* **With "Max Divine Energy Continues to Increase"** in the same build, the companion also writes that row's clamp and
  switch sites, so the stretched cap keeps growing past M, up to 9,999 (four digits). Owner's Defaults ticks both, at
  9,999: the cap reaches 9,999 at 120 believers and stays there.
* **M = 1,000** is the normal game: alone, nothing is written; with the other row, that row's four sites only.

| Mode | Sites |
|---|---|
| no file (the older row alone) | `0x4250B4`, `0x4250D8`, `0x4250E2`, `0x44321E` |
| M = 1,000, with the older row | the same four |
| M = 1,000, alone | none |
| M > 1,000, alone | `0x4250E2`, `0x440ED6`, `0x440F20`, `0x44321E` |
| M > 1,000, with the older row | those four and `0x4250B4`, `0x4250D8` |

All sites are written through `native/shared/install_sites.h`, all or none. The patcher writes
"VVFP Max Divine Energy.txt" beside the companion (`max_energy=M`, `keep_growing=0|1`) only when the row is in the
build (`src/vv_fun_patcher.py` `_write_max_divine_energy_choice`); a re-patch without the row drops it
(`src/patcher_files.py` `PATCHER_SETTINGS`).

Values at each step (all bonuses, 150 believers):

| M | one believer | statue stage | puzzle | Spirituality level | full set | final (alone) | final (with the older row) |
|---|---|---|---|---|---|---|---|
| 1,000 | 5 | 50 | 100 | 50 | 90 | 1,000 | 1,150 |
| 2,000 | 10 | 100 | 200 | 100 | 180 | 2,000 | 2,300 |
| 5,000 | 25 | 250 | 500 | 250 | 450 | 5,000 | 5,750 |
| 9,999 | 50 | 500 | 1,000 | 500 | 900 | 9,999 | 9,999 |

## 3. Four digits on screen

The HUD's labels are made at `0x4455B4` ("/" at x 795, centered), `0x445627` (the energy, x 766, right-aligned) and
`0x4456A1` (the cap, x 820, left-aligned) by `0x40DD90(parent, x, y 10, text, align, font, 1.0)`; the alignment
code at `0x40D229` puts align 0 at x, 1 at x - w / 2, 2 at x - w. The numbers are `"%i"` (`0x49A0A8`). The widest
four-digit number is 52 pixels in ldwBurweed27 ("4444"; 44 for "9999") and 40 in ldwarialbold; "/" is 12 at most. So
the energy spans at least 714..766 and the cap 820..872: both grow away from the slash and stay inside the bar's frame
(617..989). No layout change is needed. The patcher's own messages (Recharge God Powers' boxes) print the numbers
with `%d`, any width.

## 4. Cheats and other patches

* The game's dormant `+0x17E11` "full energy" switch: stretched like the stock 1,000, so it gives M.
* Recharge God Powers fills the energy to the cap through the game's adder: to the stretched cap.
* Story / Cheat Upgrades' Pick Island Event: Blessings Day copies the cap into the energy (the stretched cap); the
  +10 / -20 energy events go through the clamped adder.
* 0.1-10x Divine Energy Gain multiplies the income; the two stack (more income, larger store).
* Origins, collection and tech cheats change the formula's inputs; each is then stretched by the same ratio.
* No Custom Island Event action touches Divine Energy.

## 5. On the main PC

`python scripts/build_divine_energy_cap_feature.py` builds the DLL (pinned MSVC) and writes both rows with its pin:
`data/vv5_max_divine_energy_increases_feature.json` (re-pinned) and the new
`data/vv5_adjustable_max_divine_energy_feature.json`.
