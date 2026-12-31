"""New Believers' totems: the Rainbow Totem's messages (Fix Vanilla Bugs) and the Pain Totem's lasting lightning.

RAINBOW TOTEM (data/builds.json, vv5_fix_vanilla_bugs; the owner, 2026-12-30: "can you fix the vv5 bug where the
rainbow totem doesn't show the (name) sees a beautiful totem when a villager is hovered over it? ... and when clicked
on while its completed it still shows the 100% completed message"). The stock handler (0x43B920: 0 = a villager dropped
on it, 1 = held over it, 2 = clicked) says nothing for a villager held over the solved totem and always says how much
is dismantled when clicked. It is recoded in place in the order the other totems (0x43A5B0, 0x439540, 0x43C250,
0x433150, 0x433740) have, with their own calls; the 5 bytes it is longer are int3 padding behind it.

PAIN TOTEM (data/vv5_pain_totem_lightning_feature.json; the owner, 2026-12-30: "make the pain totem keep its visual
lightning when it's completed with the Guardians of Isola patch on? (it should no longer shock villagers if completed)
= optional patch, cosmetic-only, off by default"). The totem's update (0x43A240, slot 9 of its class) keeps a sound
(0x1D) and an effect (kind 7 at 508, 1235; its slot in this+0x14) while 0x43A090 says it is live: not solved and not
within 75 seconds of a lightning strike on it. Else it stops both. Here the "else" stops the sound as before and then, for a solved
totem, goes on with the stock code that keeps the effect. Whether a villager is shocked asks 0x43A090 itself (0x46D994)
or whether it is solved (0x43A64C), and neither is touched.
"""

from __future__ import annotations

import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXE = ROOT / "research" / "stock-executables" / "Virtual Villagers - New Believers.exe"
OUT = ROOT / "data" / "vv5_pain_totem_lightning_feature.json"
BUILDS = ROOT / "data" / "builds.json"
FIX_ID = "vv5_fix_vanilla_bugs"
BASE = 0x400000
START, END = 0x43B920, 0x43B9B0         # the handler and its int3 padding
SOLVED, PERCENT, SAY, SAY_NAME, DROP = 0x43AE80, 0x43B450, 0x44EF60, 0x44F060, 0x465580


def handler() -> bytes:
    code = bytearray()
    labels: dict[str, int] = {}
    jumps: list[tuple[int, str]] = []

    def raw(text: str) -> None:
        code.extend(bytes.fromhex(text))

    def call(target: int) -> None:
        code.extend(b"\xE8" + struct.pack("<i", target - (START + len(code) + 5)))

    def jump(opcode: str, label: str) -> None:
        raw(opcode + "00")
        jumps.append((len(code), label))

    raw("6A0C B908E05100")              # push 12 (the Rainbow Totem); mov ecx, the puzzles
    call(SOLVED)
    raw("84C0 8B442404")                # test al, al; mov eax, [esp+4] (what happened)
    jump("75", "solved")
    raw("85C0")
    jump("74", "drop")
    raw("48")
    jump("74", "held")
    raw("48")
    jump("75", "end")
    raw("B9E0E05100")                   # clicked: how much of it is dismantled
    call(PERCENT)
    raw("50 685F020000")
    jump("EB", "say")
    labels["held"] = len(code)          # "The Rainbow Totem should be torn down."
    raw("6AFF 6852020000")
    labels["say"] = len(code)
    raw("B9680F5200")
    call(SAY)
    labels["end"] = len(code)
    raw("B001 C3")
    labels["drop"] = len(code)          # as stock: eax is 0 here
    raw("8B4C2408 88442404 8D442404 50 68A3000000 C781541C000016000000")
    call(DROP)
    jump("EB", "end")
    labels["solved"] = len(code)        # held over the solved totem: "{name} sees the remnants of a totem."
    raw("48")
    jump("75", "end")
    raw("8B442408 6A00 FFB0901B0000 059C1B0000 50 6854020000 B9680F5200")
    call(SAY_NAME)
    jump("EB", "end")
    for at, label in jumps:
        code[at - 1] = (labels[label] - at) & 0xFF
    assert len(code) <= END - START, len(code)
    return bytes(code)


RAINBOW_DESCRIPTION = (
    " The Rainbow Totem answers like the other totems once it is solved: a villager held over it says the game's own "
    "\"{name} sees the remnants of a totem.\" (with Guardians of Isola Rewrite: \"{name} sees a beautiful totem.\"), "
    "and a click no longer says that 100% of it is done; before, holding a villager over it said nothing."
)
RAINBOW_CHANGE = (
    "The Rainbow Totem's area handler 0x43B920 (area 0x1E, puzzle 12) asks first whether the puzzle is solved. Solved: "
    "message 1 (a held villager) shows string 0x254 eSayRemainsOfATotem with the villager's name through 0x44F060, the "
    "call of The Hungry Totem's 0x4395CD; messages 0 and 2 (a drop, a click) do nothing. Stock showed nothing for a "
    "held villager and 0x25F eSayRainbowTotemRemaining, always 100, for a click. Not solved: every message as stock."
)

STOP_AT, RETARGET, UPDATE_END = 0x43A2D5, 0x43A28D, 0x43A320
KEEP_EFFECT = 0x43A287                  # `cmp [edi+14h], -1`: makes the effect when there is none


def lightning() -> tuple[bytes, int]:
    """The update's "not live" half, and where its epilogue now is."""
    code = bytearray()

    def raw(text: str) -> None:
        code.extend(bytes.fromhex(text))

    def call(target: int) -> None:
        code.extend(b"\xE8" + struct.pack("<i", target - (STOP_AT + len(code) + 5)))

    def short(opcode: int, target: int) -> None:
        distance = target - (STOP_AT + len(code) + 2)
        assert -128 <= distance <= 127, distance
        code.extend(bytes((opcode, distance & 0xFF)))

    call(0x41DA00)                      # how many of sound 0x1D play (its push is before the branch here)
    raw("85C0")
    short(0x7E, STOP_AT + 30)
    raw("6A1D B900E04D00")
    call(0x41D5A0)                      # stop one, and ask again
    raw("6A1D B900E04D00")
    short(0xEB, STOP_AT)
    assert len(code) == 30
    raw("6A0B B908E05100")              # the Pain Totem (11) solved: keep the lightning
    call(SOLVED)
    raw("84C0")
    short(0x75, KEEP_EFFECT)
    raw("837F1401")                     # as stock: remove the effect
    short(0x74, STOP_AT + 69)
    raw("FF7714 B930C45100")
    call(0x41E380)
    raw("834F14FF")
    assert len(code) == 69
    raw("5F 59 C3")
    end = STOP_AT + 69
    code.extend(b"\xCC" * (UPDATE_END - STOP_AT - len(code)))
    assert len(code) == UPDATE_END - STOP_AT
    return bytes(code), end


def patch(stock: bytes, va: int, after: bytes, purpose: str) -> dict:
    offset = va - BASE
    return {"offset": f"0x{offset:X}", "before": stock[offset:offset + len(after)].hex().upper(),
            "after": after.hex().upper(), "purpose": purpose}


def rainbow(stock: bytes) -> None:
    after = handler()
    mine = patch(stock, START, after,
                 "The Rainbow Totem's drop / held over / clicked handler (0x43B920, area 0x1E), recoded in place with "
                 "5 bytes of the int3 padding after it: it asks first whether the puzzle is solved.")
    assert mine["before"].endswith("CC" * (len(after) - 0x88))
    builds = json.loads(BUILDS.read_text(encoding="utf-8"))
    row = next(p for p in builds["fun_patches"] if p["id"] == FIX_ID)
    # After the Blind Totem's and the hovel's hover lines: those and the last ones' tests read theirs by place.
    rest = [p for p in row["patches"] if p["offset"] != mine["offset"]]
    at = max(i for i, p in enumerate(rest) if p["purpose"].startswith("Hovel hover line")) + 1
    row["patches"] = rest[:at] + [mine] + rest[at:]
    tail = " **Needs no other patch.**"
    if RAINBOW_DESCRIPTION not in row["description"]:
        assert row["description"].endswith(tail)
        row["description"] = row["description"][:-len(tail)] + RAINBOW_DESCRIPTION + tail
    row["behavior_changes"] = [c for c in row["behavior_changes"]
                               if not c.startswith("The Rainbow Totem's area handler")] + [RAINBOW_CHANGE]
    text = json.dumps(builds, indent=2, ensure_ascii=False) + "\n"
    BUILDS.write_text(text, encoding="utf-8", newline="\r\n" if b"\r\n" in BUILDS.read_bytes() else "\n")
    print("updated data/builds.json", len(after), "bytes")


def pain(stock: bytes) -> None:
    code, end = lightning()
    row = {
        "id": "vv5_pain_totem_lightning",
        "enabled": True,
        "catalog_enabled": True,
        "catalog_hidden": False,
        "game_id": "vv5",
        "name": "The Restored Pain Totem Keeps Its Lightning",
        "description": (
            "**Needs Guardians of Isola Rewrite, in which your villagers restore the Pain Totem; ticking this ticks "
            "it.** For looks only: once the Pain Totem is finished, the lightning round it stays. **It no longer "
            "shocks anyone**, just as in the original game, and it makes no sound. In a village where the totem is "
            "already finished the lightning comes back. Before the totem is finished, everything is as before. **Off "
            "by default and in Owner's Defaults.**"
        ),
        "output_tag": "Pain Totem Lightning",
        "dependencies": ["vv5_guardians_of_isola_rewrite"],
        "conflicts": [],
        "behavior_changes": [
            "The Pain Totem's update (0x43A240, puzzle 11): when the totem is not live, its sound is stopped as in the "
            "stock game; then, when the puzzle is solved, the lightning effect (kind 7 at 508, 1235) is kept or made "
            "by the stock code at 0x43A287 instead of being removed. One of the game's 16 effect places stays in use, "
            "as it is before the totem is solved.",
        ],
        "explicit_non_changes": [
            "Who is shocked: 0x43A090 (never once solved, nor for 75 seconds after lightning strikes the totem), the area check 0x46D994, "
            "the drop handler 0x43A5B0 and the shock 0x43A380 are the base game's own.",
            "The unsolved totem: its sound, its lightning and their pause after a lightning strike are as stock.",
            "The update is recoded in place; no code cave is claimed. No picture, text, puzzle, save or "
            "villager-record byte is written; no villager is created, removed, renamed or counted.",
        ],
        "companion_files": [],
        "patches": [
            patch(stock, RETARGET, struct.pack("<i", end - (RETARGET + 4)),
                  "the update's jump to its epilogue, which moved"),
            patch(stock, STOP_AT, code,
                  "the update's \"not live\" half: stop the sound; solved: keep the lightning; else remove it"),
        ],
    }
    OUT.write_text(json.dumps(row, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("wrote", OUT.relative_to(ROOT))


def main() -> None:
    stock = EXE.read_bytes()
    rainbow(stock)
    pain(stock)


if __name__ == "__main__":
    main()
