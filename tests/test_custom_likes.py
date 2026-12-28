"""Custom Stuff's likes and dislikes, all five games ("VVFP Custom Likes.dll", native/vvfp_custom_likes; the owner,
2026-12-27: "there should be an optional (effects) dropdown for each that allows players to give their custom like or
dislike one of the vanilla like/dislike effects to it ... or nothing (purely cosmetic)").

THE STORE, by native/vvfp_custom_likes/custom_likes_harness.c on real files and records laid out as each game's own:
the chance, the stand-ins, twins, a restart, a rename, an event that takes one away, a packed load, founders moved on
the "Select 5 villagers" screen, a failed write, Start Over.

THE GAMES' OWN CODE, emulated on each stock executable: the companion's sites go in; after the game's own pick a
villager's list holds the effect's word and the Details screen's line shows the player's; and no code of any game asks
for one of the words that stand for "nothing" (CARRIERS), so a purely cosmetic word does nothing.

Not verified here: the live effect in a running game.
"""
from __future__ import annotations

import functools
import re
import struct
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import vv_custom_stuff as cs  # noqa: E402

try:
    from story_emulator import STACK_TOP
    from test_companion_installs_all_or_none import HAVE_EMULATOR, Machine, render, stock_path
except ImportError:  # pragma: no cover - environment dependent
    HAVE_EMULATOR = False

DLL = ROOT / "assets" / "custom_likes" / "VVFP Custom Likes.dll"
SOURCE = ROOT / "native" / "vvfp_custom_likes" / "vvfp_custom_likes.c"
HARNESS = ROOT / "scripts" / "build_custom_likes_harness.ps1"
CARRIERS = {"green", "red", "yellow", "bananas", "sunlight", "crab meat", "whale meat", "papaya", "flies"}

# stride, likes, dislikes, places
LAYOUT = {1: (0x3D8, 0x398, 0x3A8, 4), 2: (0xE48C, 0x5F0, 0x6E8, 62), 3: (0x1F8C, 0xFB4, 0xFC0, 3),
          4: (0x2E3C, 0x1E60, 0x1E6C, 3), 5: (0x2F44, 0x1F5C, 0x1F68, 3)}
PICKED = {1: (0x43C596, 8), 2: (0x44CB16, 7), 3: (0x45644D, 5), 4: (0x45F1BD, 5), 5: (0x4684AC, 5)}
SHOWN = {1: ((0x4492ED,), (0x44932F,)), 2: ((0x465687,), (0x4656C9,)), 3: ((0x46DB84,), (0x46DB9B,)),
         4: ((0x43BB25, 0x447BD0), (0x43BB39, 0x447BE7)), 5: ((0x43E515, 0x44B0E4), (0x43E529, 0x44B0FB))}
TABLE_POINTER = {1: 0x48B614, 2: 0x499F24}                      # -> the records
TABLE = {3: 0x59E110 + 0x14, 4: 0x50E568 + 0x44, 5: 0x554148 + 0x48}
BUILD = {3: 0x455350, 4: 0x45D770, 5: 0x464FB0}                 # a line's routine: its first two calls fetch the words
BOUND = {3: 0x4548F0, 4: 0x45D330, 5: 0x464B30}                 # push the roll's bound; call the game's rand
# "is word N in this list": likes and dislikes.
ASKS = {1: (0x4372E0, 0x437230, 0x437310), 2: (0x4454E0, 0x445510, 0x445430), 3: (0x4547B0,), 4: (0x45D1F0,),
        5: (0x464F90,)}
# The games' own "add this word" and the two rolls, which ask whether a word they were handed or drew is there already.
OWN_ASKS = {1: (), 2: (), 3: (0x454896, 0x4548FF, 0x45490D, 0x45543F), 4: (0x45D2D6, 0x45D33F, 0x45D34D, 0x45D87F),
            5: (0x464AD6, 0x464B3F, 0x464B4D, 0x4650BF)}


def _run_harness() -> subprocess.CompletedProcess:
    return subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(HARNESS)],
                          capture_output=True, text=True, timeout=600)


class TheStore(unittest.TestCase):
    def test_the_harness_passes(self) -> None:
        try:
            result = _run_harness()
        except FileNotFoundError:
            self.skipTest("PowerShell is not installed")
        out = result.stdout + result.stderr
        if result.returncode != 0 and "cl.exe" in out and "not recognized" in out:
            self.skipTest("the compiler is not installed")
        self.assertEqual(result.returncode, 0, out[-4000:])
        self.assertIn("failures: 0", out)
        self.assertNotIn("[FAIL]", out)
        for game in cs.GAMES:
            for proven in ("every word is equally likely", "never one word twice, nor one number in both lists",
                           "a villager who was there keeps the game's word", "a twin has the same words",
                           "after a restart they are back", "a renamed villager keeps them",
                           "a dislike an event took away takes its word with it",
                           "after a packed load each word is on its villager",
                           "moved founders keep their own words",
                           "a loaded villager never gets a gone candidate's word",
                           "a write that fails leaves the file as it was",
                           "Start Over deletes that save's file and no other's"):
                self.assertIn(f"[PASS] VV{game} {proven}", out)


class TheWords(unittest.TestCase):
    def test_the_stand_ins_are_the_same_words_in_every_game(self) -> None:
        body = SOURCE.read_text("utf-8")
        numbers = [int(n) for n in re.search(r"CARRIERS\[\] = \{([^}]*)\}", body)[1].split(",")]
        for game in cs.GAMES:
            words = cs.stock_entries(game, "likes")
            self.assertEqual({words[n] for n in numbers}, CARRIERS)
            self.assertFalse(CARRIERS & set(cs.effect_choices(game)), "a stand-in for nothing has an effect")

    def test_the_layout_holds_every_word_of_each_game(self) -> None:
        rows = re.findall(r"^    \{ 0x[^\n]*?(\d+) \},$",
                          SOURCE.read_text("utf-8").split("LAYOUT[6]")[1].split("};")[0], re.M)
        self.assertEqual([int(n) for n in rows], [len(cs.stock_entries(g, "likes")) for g in cs.GAMES])


@functools.lru_cache(maxsize=None)
def _exe(game: int) -> bytes:
    return render(game, (f"vv{game}_custom_stuff",), "stock")


@unittest.skipUnless(HAVE_EMULATOR, "pefile/unicorn not installed")
class TheGames(unittest.TestCase):
    def machine(self, game: int, lists: bytes) -> "Machine":
        m = Machine(_exe(game), DLL)

        def open_(p):
            ours = p.wstring(p.arg(0)).endswith("\\Virtual Villagers Fun Patcher Files\\Custom Stuff\\"
                                                "Likes and Dislikes.txt")
            return (0xF00D if ours else 0xFFFFFFFF), 28

        def read(p):
            p.write(p.arg(1), lists[:p.arg(2)])
            p.put32(p.arg(3), len(lists))
            return 1, 20

        m.api_handlers["CreateFileW"] = open_
        m.api_handlers["ReadFile"] = read
        m.api_handlers["CloseHandle"] = lambda p: (1, 4)
        m.export("VvfpStartup", game, 0)
        self.assertEqual(m.export("VvfpCustomLikesInstalled"), 1)
        return m

    @staticmethod
    def target(m, va: int) -> int:
        return (va + 5 + struct.unpack("<i", bytes(m.read(va + 1, 4)))[0]) & 0xFFFFFFFF

    def line(self, m, game: int, va: int, record: int, index: int, offset: int) -> bytes:
        """The Details screen's call at `va`, as the game makes it."""
        if game <= 2:
            out = m.alloc(256)
            m.call(self.target(m, va), [index, out], ecx=record - index * LAYOUT[game][0])
        else:
            out = m.call(self.target(m, va), [], ecx=record + offset)
        return bytes(m.read(out, 200)).split(b"\0")[0]

    def test_a_new_villager_gets_the_word_the_effect_and_the_line(self) -> None:
        # Nearly every word is the player's, so the game's own pick (5) becomes one.
        many = b"".join(b"w%03d = %%d\n" % i for i in range(990))
        for game in cs.GAMES:
            if not stock_path(game).is_file():
                self.skipTest("stock executables not present")
            words = cs.stock_entries(game, "likes")
            running = words.index("running")
            stride, likes, dislikes, places = LAYOUT[game]
            with self.subTest(game=game):
                m = self.machine(game, many.replace(b"%d", str(running).encode()))
                none = b"\xff" * 4 * (places - 1)
                if game <= 2:
                    base = m.alloc(stride * 2)
                    m.put32(TABLE_POINTER[game], base)
                else:
                    base = TABLE[game]
                    text = m.alloc(4096)
                    m.write(text, ", ".join(words).encode() + b"\0")
                    calls = [va for va in range(BUILD[game], BUILD[game] + 0x30) if m.read(va, 1) == b"\xe8"][:2]
                    m.stub(self.target(m, calls[0]), lambda p: (1, 0))
                    m.stub(self.target(m, calls[1]), lambda p: (text, 4))
                    rolls = iter([99, 1, 7] + [99, 50] * 50)     # one dislike, word 7 (of the bound it asks for)
                    m.stub(self.target(m, BOUND[game] + 2), lambda p: (next(rolls) % p.arg(0), 0))
                record = base + stride
                m.write(record, b"\0" * stride)
                m.write(record + likes, struct.pack("<i", 5) + none)
                m.write(record + dislikes, struct.pack("<i", 6) + none)
                va, size = PICKED[game]
                if game <= 2:
                    m.set_reg("esp", STACK_TOP - 0x2000)
                    kept = {"esi": record, "ebx": 0x1234, "edi": 0x5678, "ebp": 0x9ABC, "ecx": 7, "edx": 8}
                    for name, value in kept.items():
                        m.set_reg(name, value)
                    m.run(va, va + size)
                    self.assertEqual({name: m.reg(name) for name in kept}, kept, "every register as the game left it")
                    self.assertEqual(m.reg("esp"), STACK_TOP - 0x2000)
                else:
                    m.call(self.target(m, va), [record + likes], ecx=record + dislikes)
                like = struct.unpack("<i", bytes(m.read(record + likes, 4)))[0]
                self.assertEqual(like, running, "the list holds the effect's own word")
                for call in SHOWN[game][0]:
                    self.assertRegex(self.line(m, game, call, record, 1, likes), rb"^ w\d\d\d$")
                dislike = struct.unpack("<i", bytes(m.read(record + dislikes, 4)))[0]
                self.assertNotEqual(dislike, running, "never one word in both lists")
                for call in SHOWN[game][1]:
                    shown = self.line(m, game, call, record, 1, dislikes)
                    self.assertEqual(shown.decode(), "" if dislike < 0 else " " + words[dislike], "the game's own")

    def test_with_no_lists_every_word_is_the_games(self) -> None:
        for game in (1, 2):
            if not stock_path(game).is_file():
                self.skipTest("stock executables not present")
            with self.subTest(game=game):
                m = self.machine(game, b"# nothing\n")
                stride, likes, dislikes, places = LAYOUT[game]
                base = m.alloc(stride)
                m.put32(TABLE_POINTER[game], base)
                m.write(base + likes, struct.pack("<i", 5) + b"\xff" * 4 * (places - 1))
                m.write(base + dislikes, struct.pack("<i", 6) + b"\xff" * 4 * (places - 1))
                before = bytes(m.read(base, stride))
                m.set_reg("esp", STACK_TOP - 0x2000)
                m.set_reg("esi", base)
                m.run(PICKED[game][0], sum(PICKED[game]))
                self.assertEqual(bytes(m.read(base, stride)), before)

    def test_no_game_asks_for_a_word_that_stands_for_nothing(self) -> None:
        try:
            import capstone
            import pefile
        except ImportError:
            self.skipTest("capstone not installed")
        cap = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
        for game in cs.GAMES:
            if not stock_path(game).is_file():
                self.skipTest("stock executables not present")
            words = cs.stock_entries(game, "likes")
            pe = pefile.PE(str(stock_path(game)), fast_load=True)
            base = pe.OPTIONAL_HEADER.ImageBase
            code = pe.get_memory_mapped_image()
            section = pe.sections[0]
            start, end = section.VirtualAddress, section.VirtualAddress + section.Misc_VirtualSize
            asked: dict[int, int] = {}
            with self.subTest(game=game):
                for at in range(start, end - 5):
                    if code[at] != 0xE8:
                        continue
                    to = base + at + 5 + struct.unpack_from("<i", code, at + 1)[0]
                    if to not in ASKS[game] or base + at in OWN_ASKS[game]:
                        continue
                    number = None
                    for back in range(30, 1, -1):        # a decode that lands on the call
                        got = list(cap.disasm(code[at - back:at + 5], base + at - back))
                        if not got or got[-1].address != base + at:
                            continue
                        pushes = []
                        for ins in got[:-1]:
                            if ins.mnemonic == "call":
                                pushes = []
                            elif ins.mnemonic == "push" and re.fullmatch(r"0x[0-9a-f]+|\d+", ins.op_str):
                                pushes.append(int(ins.op_str, 0))
                        if pushes:
                            number = pushes[-1] if game > 2 else pushes[0]
                            break
                    self.assertIsNotNone(number, f"0x{base + at:X}: a question whose word is not in the code")
                    asked[number] = base + at
                self.assertGreater(len(asked), 10)
                hit = {words[n]: hex(va) for n, va in asked.items() if n < len(words) and words[n] in CARRIERS}
                self.assertEqual(hit, {})
                # No address of the routines is kept anywhere: they are only ever called.
                for routine in ASKS[game]:
                    self.assertNotIn(struct.pack("<I", routine), code)


if __name__ == "__main__":
    unittest.main()
