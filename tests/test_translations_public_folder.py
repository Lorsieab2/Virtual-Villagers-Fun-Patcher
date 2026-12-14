"""The public translations/ folder on GitHub (the owner, 2026-11-02): its layout and file names, its README, the
VirusTotal scan every submission goes through, the pull request checks and the manifest they write, the release
leaving (TEST) files out, and the patcher's Download from GitHub....

VirusTotal and GitHub are mocked: nothing here reaches the network, and no file reaches a real Recycle Bin.
"""
from __future__ import annotations

import base64
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import translation_submissions as subs  # noqa: E402
import virustotal_scan as vts  # noqa: E402
import vv_translation_format as fmt  # noqa: E402
import vv_recycle as vr  # noqa: E402
import vv_translations as tr  # noqa: E402
import vv_translations_github as gh  # noqa: E402
import vv_translations_window as w  # noqa: E402

GAME = 3
TITLE = tr.TITLES[GAME]


def make_file(path: Path, *, language="Français", code="fr", translator="Ana", game=TITLE) -> Path:
    english = ["New Game", "%s has learned %d new skills!", "Welcome to {village}", "Quit"]
    rows = [fmt.Row(fmt.make_key("menu", f"item{i}", e), e) for i, e in enumerate(english)]
    tf = fmt.template_file(rows, game, language, code, translator)
    for row, value in zip(tf.rows, ["Nouvelle partie", "%s a appris %d nouvelles compétences !",
                                    "Bienvenue à {village}", ""]):
        row.translation = value
    path.parent.mkdir(parents=True, exist_ok=True)
    fmt.write_file(path, tf)
    return path


class Temp(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = Path(tempfile.mkdtemp(prefix="vvfp-public-"))
        self.addCleanup(shutil.rmtree, self.temp, True)
        for name, value in (("TRANSLATIONS_DIR", self.temp / "Installed translations"),
                            ("LEGACY_DIR", self.temp / "translations")):
            patcher = mock.patch.object(tr, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)


# ---- names ---------------------------------------------------------------------------------------------------------

class NamingTests(unittest.TestCase):
    def test_the_credit_slug(self) -> None:
        self.assertEqual(tr.credit_slug("Zoë B."), "zoe-b")
        self.assertEqual(tr.credit_slug("  Ana_Maria 2 "), "ana-maria-2")
        self.assertEqual(tr.credit_slug("小明"), "translator")
        self.assertEqual(tr.credit_slug("(TEST) - French AI Translation"), "test-french-ai-translation")

    def test_a_new_language_is_its_code(self) -> None:
        self.assertEqual(tr.public_name("fr", "Ana", {}), "fr.tsv")
        self.assertEqual(tr.public_name("pt-BR", "Ana", {"fr.tsv": "Ana"}), "pt-br.tsv")
        for name in ("fr.tsv", "pt-br.tsv", "fr-zoe-b-2.tsv"):
            self.assertRegex("translations/vv3/" + name, r"^translations/vv[1-5]/[a-z0-9-]+\.tsv$")
            self.assertTrue(subs.NAME_RE.match("translations/vv3/" + name))

    def test_nobodys_file_is_overwritten(self) -> None:
        existing = {"fr.tsv": "Ana"}
        self.assertEqual(tr.public_name("fr", "Zoë B.", existing), "fr-zoe-b.tsv")
        existing["fr-zoe-b.tsv"] = "Zoe B"                 # another person with the same slug
        self.assertEqual(tr.public_name("fr", "Zoë B.", existing), "fr-zoe-b-2.tsv")
        existing["fr-zoe-b-2.tsv"] = "ZOE b?"
        self.assertEqual(tr.public_name("fr", "Zoë B.", existing), "fr-zoe-b-3.tsv")

    def test_the_same_translator_updates_their_own_file(self) -> None:
        existing = {"fr.tsv": "Ana", "fr-zoe-b.tsv": "Zoë B."}
        self.assertEqual(tr.public_name("fr", "ana", existing), "fr.tsv")
        self.assertEqual(tr.public_name("fr", "Zoë B.", existing), "fr-zoe-b.tsv")

    def test_a_bad_code_is_refused(self) -> None:
        for code in ("", "French", "../fr", "fr/x", "FR"):
            with self.subTest(code=code), self.assertRaises(fmt.FormatError):
                tr.public_name(code, "Ana", {})


class LocalLayoutTests(Temp):
    def test_installs_go_to_installed_translations_with_public_names(self) -> None:
        first = tr.install_file(GAME, make_file(self.temp / "a.txt", translator="Ana"))
        second = tr.install_file(GAME, make_file(self.temp / "b.txt", translator="Zoë B."))
        self.assertEqual(first, tr.game_dir(GAME) / "fr.tsv")
        self.assertEqual(second, tr.game_dir(GAME) / "fr-zoe-b.tsv")
        self.assertEqual(tr.game_dir(GAME), self.temp / "Installed translations" / "vv3")
        self.assertEqual(sorted(i.label for i in tr.installed(GAME)), ["Français, by Ana", "Français, by Zoë B."])

    def test_an_added_file_never_takes_a_shipped_files_name(self) -> None:
        """Codex, #682: the shipped translations/vv3/fr.tsv and a player's added fr are different files."""
        shipped = make_file(tr.shipped_dir(GAME) / "fr.tsv", translator="Ana")
        added = tr.install_file(GAME, make_file(self.temp / "b.txt", translator="Bob"))
        self.assertEqual(added.name, "fr-bob.tsv")
        self.assertEqual(tr.choice_id(GAME, shipped), "shipped/fr.tsv")
        self.assertEqual(tr.choice_id(GAME, added), "installed/fr-bob.tsv")
        self.assertEqual(tr.find_installed(GAME, "shipped/fr.tsv"), shipped)
        self.assertEqual(tr.find_installed(GAME, "installed/fr-bob.tsv"), added)
        self.assertIsNone(tr.find_installed(GAME, "installed/fr.tsv"))
        self.assertIsNone(tr.find_installed(GAME, "shipped/../x.tsv"))
        # Ana's own update of the shipped file goes into the player's folder under its name, as her copy.
        mine = tr.install_file(GAME, make_file(self.temp / "c.txt", translator="Ana"))
        self.assertEqual(mine, tr.game_dir(GAME) / "fr.tsv")
        self.assertEqual(tr.choice_id(GAME, mine), "installed/fr.tsv")
        self.assertNotEqual(tr.find_installed(GAME, "installed/fr.tsv"), tr.find_installed(GAME, "shipped/fr.tsv"))

    def test_remembered_bare_names_are_migrated(self) -> None:
        added = tr.install_file(GAME, make_file(self.temp / "b.txt", translator="Bob"))
        app = SimpleNamespace(translation_choices={"vv3": {"file": "fr.tsv"}}, _save_settings=lambda: None)
        self.assertEqual(w.chosen_path(app, GAME), added)                  # the old bare name still resolves
        self.assertEqual(app.translation_choices["vv3"]["file"], "installed/fr.tsv")
        self.assertEqual(tr.remembered_choice(GAME, {tr.SETTINGS_KEY: {"vv3": {"file": "installed/fr.tsv"}}}),
                         (True, added))

    def test_a_legacy_file_of_another_translator_is_kept(self) -> None:
        """Codex, #682: never a hard delete; another translator's older-layout file stays as a variant."""
        theirs = make_file(tr.legacy_dir(GAME) / f"{TITLE} - Français.txt", translator="Zoë")
        calls = []
        tr.install_file(GAME, make_file(self.temp / "a.txt", translator="Ana"),
                        shell=lambda paths: calls.append(list(paths)))
        self.assertTrue(theirs.is_file())
        self.assertEqual(calls, [])
        self.assertEqual(sorted(i.translator for i in tr.installed(GAME)), ["Ana", "Zoë"])

    def test_the_same_translators_legacy_file_goes_to_the_recycle_bin(self) -> None:
        old = make_file(tr.legacy_dir(GAME) / f"{TITLE} - Français.txt", translator="Ana")
        calls = []

        def bin_(paths):
            calls.append(list(paths))
            for p in paths:
                Path(p).unlink()

        new = tr.install_file(GAME, make_file(self.temp / "a.txt", translator="Ana"), shell=bin_)
        self.assertEqual(calls, [[old]])
        self.assertFalse(old.exists())
        self.assertTrue(new.is_file())
        # No Recycle Bin: the old file stays, nothing is deleted for good.
        old = make_file(tr.legacy_dir(GAME) / f"{TITLE} - Français.txt", translator="Ana")

        def no_bin(paths):
            raise vr.RecycleBinUnavailable("no Recycle Bin")

        tr.install_file(GAME, make_file(self.temp / "b.txt", translator="Ana"), shell=no_bin)
        self.assertTrue(old.is_file())
        source = (ROOT / "src" / "vv_translations.py").read_text(encoding="utf-8")
        install = source[source.index("def install_file("):source.index("def _atomic_copy(")]
        self.assertNotIn(".unlink(", install)

    def test_old_layout_and_shipped_files_are_read_and_test_files_are_not_shipped(self) -> None:
        make_file(tr.legacy_dir(GAME) / f"{TITLE} - Deutsch.txt", language="Deutsch", code="de")
        make_file(tr.shipped_dir(GAME) / "es.tsv", language="Español", code="es")
        make_file(tr.shipped_dir(GAME) / "fr.tsv", translator="(TEST) - French AI Translation")
        labels = [i.label for i in tr.installed(GAME)]
        self.assertEqual(labels, ["Deutsch, by Ana", "Español, by Ana"])
        self.assertTrue(tr.is_test_translation(tr.shipped_dir(GAME) / "fr.tsv"))


# ---- the release -----------------------------------------------------------------------------------------------------

class ReleaseTests(unittest.TestCase):
    def test_accepted_files_ship_and_test_files_never_do(self) -> None:
        import build_release
        temp = Path(tempfile.mkdtemp(prefix="vvfp-release-"))
        self.addCleanup(shutil.rmtree, temp, True)
        make_file(temp / "translations" / "vv3" / "fr.tsv")
        make_file(temp / "translations" / "vv3" / "de.tsv", language="(TEST) Deutsch", code="de")
        make_file(temp / "translations" / "vv1" / "fr.tsv", game=tr.TITLES[1],
                  translator="(TEST) - French AI Translation")
        (temp / "translations" / "README.md").write_text("x", encoding="utf-8")
        with mock.patch.object(build_release, "ROOT", temp):
            shipped, tests = build_release._public_translation_files()
        self.assertEqual(shipped, ["translations/vv3/fr.tsv"])
        self.assertEqual(sorted(tests), ["translations/vv1/fr.tsv", "translations/vv3/de.tsv"])
        with mock.patch.object(build_release, "TEST_TRANSLATION_FILES", tests):
            with self.assertRaises(RuntimeError):
                build_release._assert_no_test_translations(["src/x.py", "translations/vv1/fr.tsv"])
            build_release._assert_no_test_translations(["src/x.py", "translations/vv3/fr.tsv"])

    def test_the_real_release_lists_exclude_every_test_file(self) -> None:
        import build_release
        for relative in build_release.TEST_TRANSLATION_FILES:
            self.assertNotIn(relative, build_release.FILES)
        for relative in build_release.TRANSLATION_FILES:
            self.assertIn(relative, build_release.FILES)
            self.assertFalse(tr.is_test_translation(ROOT / relative))
        source = (ROOT / "scripts" / "build_release.py").read_text(encoding="utf-8")
        self.assertIn(':(exclude){relative}" for relative in TEST_TRANSLATION_FILES', source)
        self.assertIn("_assert_no_test_translations(members)", source)


class ReleaseManifestTests(unittest.TestCase):
    """A release ships only the public translations translations/manifest.json lists as clean, with the SHA-256
    of the bytes that ship (the same rules as Download from GitHub...)."""

    SHIPPED = ["translations/vv3/fr.tsv", "translations/vv3/de.tsv", "translations/vv1/fr.tsv"]

    def setUp(self) -> None:
        import build_release
        self.release = build_release
        self.root = Path(tempfile.mkdtemp(prefix="vvfp-release-manifest-"))
        self.addCleanup(shutil.rmtree, self.root, True)
        make_file(self.root / "translations" / "vv3" / "fr.tsv")
        make_file(self.root / "translations" / "vv3" / "de.tsv", language="Deutsch", code="de", translator="Kai")
        make_file(self.root / "translations" / "vv1" / "fr.tsv", game=tr.TITLES[1])
        # The manifest as translation-record writes it (VirusTotal mocked: every file clean).
        clean = lambda data, name: vts.Verdict(vts.CLEAN, hashlib.sha256(data).hexdigest(), [], "", 70)
        subs.record(self.root, scanner=clean, now=dt.datetime(2026, 12, 1, tzinfo=dt.timezone.utc),
                    last_change=lambda r, root: "")
        patcher = mock.patch.object(build_release, "ROOT", self.root)
        patcher.start()
        self.addCleanup(patcher.stop)

    def edit_manifest(self, change) -> None:
        path = self.root / "translations" / "manifest.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        change(data["files"])
        path.write_text(json.dumps(data), encoding="utf-8")

    def refusal(self) -> str:
        with self.assertRaises(RuntimeError) as caught:
            self.release._assert_translations_in_manifest(self.SHIPPED)
        return str(caught.exception)

    def test_every_file_listed_clean_with_its_hash_ships(self) -> None:
        self.release._assert_translations_in_manifest(self.SHIPPED)
        self.release._assert_translations_in_manifest([])

    def test_a_file_missing_from_the_manifest_is_refused_by_name(self) -> None:
        self.edit_manifest(lambda files: files.pop("vv3/de.tsv"))
        message = self.refusal()
        self.assertIn("translations/vv3/de.tsv (not listed)", message)
        self.assertNotIn("translations/vv3/fr.tsv", message)
        self.assertNotIn("translations/vv1/fr.tsv", message)
        self.assertIn("translations/manifest.json", message)

    def test_a_file_listed_with_a_verdict_other_than_clean_is_refused_by_name(self) -> None:
        def flag(files):
            files["vv3/fr.tsv"]["verdict"] = "flagged"
            files["vv1/fr.tsv"]["verdict"] = "not scanned"
        self.edit_manifest(flag)
        message = self.refusal()
        self.assertIn("translations/vv3/fr.tsv (listed as 'flagged', not clean)", message)
        self.assertIn("translations/vv1/fr.tsv (listed as 'not scanned', not clean)", message)
        self.assertNotIn("translations/vv3/de.tsv", message)
        self.edit_manifest(lambda files: files.update({"vv3/fr.tsv": dict(files["vv3/fr.tsv"], verdict="clean",
                                                                          sha256=""),
                                                       "vv1/fr.tsv": dict(files["vv1/fr.tsv"], verdict="clean")}))
        self.assertIn("translations/vv3/fr.tsv (listed clean with no SHA-256)", self.refusal())

    def test_a_file_whose_hash_is_not_the_listed_one_is_refused_by_name(self) -> None:
        make_file(self.root / "translations" / "vv3" / "de.tsv", language="Deutsch", code="de", translator="Ilse")
        message = self.refusal()
        self.assertIn("translations/vv3/de.tsv (its SHA-256 is not the one listed)", message)
        self.assertNotIn("translations/vv3/fr.tsv", message)
        # Upper-case hex in the manifest is the same hash (as Download from GitHub... compares it).
        make_file(self.root / "translations" / "vv3" / "de.tsv", language="Deutsch", code="de", translator="Kai")
        self.edit_manifest(lambda files: files["vv3/de.tsv"].update(sha256=files["vv3/de.tsv"]["sha256"].upper()))
        self.release._assert_translations_in_manifest(self.SHIPPED)

    def test_no_manifest_refuses_every_shipped_file(self) -> None:
        (self.root / "translations" / "manifest.json").unlink()
        message = self.refusal()
        for relative in self.SHIPPED:
            self.assertIn(relative, message)

    def test_the_release_build_stops_before_writing_anything(self) -> None:
        if shutil.which("git") is None:
            self.skipTest("git is not installed")
        git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false",
               "-c", "core.autocrlf=false"]
        self.edit_manifest(lambda files: files["vv3/de.tsv"].update(verdict="flagged"))
        subprocess.run(git + ["init", "-q"], cwd=self.root, check=True)
        subprocess.run(git + ["add", "-A"], cwd=self.root, check=True)
        subprocess.run(git + ["commit", "-q", "-m", "x"], cwd=self.root, check=True)
        outputs = self.root / "outputs"
        with mock.patch.multiple(self.release, OUTPUTS=outputs, FILES=list(self.SHIPPED),
                                 TRANSLATION_FILES=list(self.SHIPPED), TEST_TRANSLATION_FILES=[]):
            with self.assertRaisesRegex(RuntimeError, r"translations/vv3/de\.tsv \(listed as 'flagged'"):
                self.release.main()
            self.assertFalse(outputs.exists())
            # The recorded manifest committed: the same files build.
            clean = lambda data, name: vts.Verdict(vts.CLEAN, hashlib.sha256(data).hexdigest(), [], "", 70)
            subs.record(self.root, scanner=clean, now=dt.datetime(2026, 12, 1, tzinfo=dt.timezone.utc),
                        last_change=lambda r, root: "")
            subprocess.run(git + ["commit", "-q", "-am", "the recorded manifest"], cwd=self.root, check=True)
            self.assertEqual(self.release.main(), 0)
            with zipfile.ZipFile(outputs / self.release.NAME) as archive:
                self.assertEqual(sorted(archive.namelist()), sorted(self.SHIPPED))

    def test_the_release_uses_the_patchers_own_manifest_rules(self) -> None:
        source = (ROOT / "scripts" / "build_release.py").read_text(encoding="utf-8")
        body = source[source.index("def _assert_translations_in_manifest("):source.index("def _assert_no_test_")]
        for call in ("_gh.manifest_files(", "_gh.listed_clean(", "_gh.sha256_matches("):
            self.assertIn(call, body)
        self.assertIn("_assert_translations_in_manifest(TRANSLATION_FILES)",
                      source[source.index("def main("):source.index("OUTPUTS.mkdir(")])
        github = (ROOT / "src" / "vv_translations_github.py").read_text(encoding="utf-8")
        self.assertIn("if not listed_clean(entry):", github)
        self.assertIn("if not sha256_matches(body, remote.sha256):", github)


# ---- the README --------------------------------------------------------------------------------------------------------

class ReadmeTests(unittest.TestCase):
    def test_the_readme(self) -> None:
        text = (ROOT / "translations" / "README.md").read_text(encoding="utf-8")
        quoted = "\n".join(line[2:] if line.startswith("> ") else line[1:] for line in text.splitlines()
                           if line.startswith(">"))
        self.assertEqual(quoted, w.SHARE_PROMPT)                      # word for word
        for words in ("Add file", "Upload files", "pull request", "Download from GitHub...", "Make a translation",
                      "VirusTotal", "Email addresses are rejected", "credit", "vv1/", "vv5/", "(TEST)",
                      "<code>-<credit>.tsv"):
            self.assertIn(words, text)


# ---- VirusTotal (mocked) -----------------------------------------------------------------------------------------------

class FakeVT:
    """VirusTotal's API v3, in memory; a fake clock that sleep() advances."""

    def __init__(self, known=None, analysis_after=1, limited=0, never_completes=False, down=False):
        self.known = dict(known or {})
        self.analysis_after = analysis_after
        self.limited = limited
        self.never = never_completes
        self.down = down
        self.now = 0.0
        self.calls: list[tuple[str, str, float]] = []
        self.polls = 0
        self.keys: set[str] = set()

    def sleep(self, seconds):
        self.now += seconds

    def clock(self):
        return self.now

    def request(self, method, url, headers, body):
        self.keys.add(headers.get("x-apikey"))
        self.calls.append((method, url, self.now))
        if self.down:
            raise OSError("unreachable")
        if self.limited:
            self.limited -= 1
            return vts._Answer(429, b"{}")
        path = url[len(vts.API):]
        if method == "GET" and path.startswith("/files/"):
            sha = path.split("/")[2]
            if sha in self.known:
                return vts._Answer(200, json.dumps({"data": {"attributes": self.known[sha]}}).encode())
            return vts._Answer(404, b"{}")
        if method == "POST" and path == "/files":
            return vts._Answer(200, json.dumps({"data": {"id": "abc123"}}).encode())
        if method == "GET" and path == "/analyses/abc123":
            self.polls += 1
            done = not self.never and self.polls >= self.analysis_after
            attributes = {"status": "completed" if done else "queued",
                          "stats": {"malicious": 0, "suspicious": 0, "undetected": 60, "harmless": 5},
                          "results": {"EngineA": {"category": "undetected", "result": None}}}
            return vts._Answer(200, json.dumps({"data": {"attributes": attributes}}).encode())
        return vts._Answer(500, b"")

    def client(self, key="secret-key"):
        return vts.Client(key, request=self.request, sleep=self.sleep, clock=self.clock)


CLEAN_STATS = {"last_analysis_stats": {"malicious": 0, "suspicious": 0, "undetected": 70},
               "last_analysis_results": {"EngineA": {"category": "undetected", "result": None}}}
FLAGGED_STATS = {"last_analysis_stats": {"malicious": 1, "suspicious": 1, "undetected": 68},
                 "last_analysis_results": {"EngineA": {"category": "malicious", "result": "Trojan.X"},
                                           "EngineB": {"category": "suspicious", "result": "Heur"},
                                           "EngineC": {"category": "undetected", "result": None}}}
DATA = b"Key\tEnglish\tTranslation\r\n"
SHA = hashlib.sha256(DATA).hexdigest()


class VirusTotalTests(unittest.TestCase):
    def test_clean(self) -> None:
        fake = FakeVT({SHA: CLEAN_STATS})
        verdict = vts.scan_bytes(DATA, "fr.tsv", client=fake.client())
        self.assertEqual(verdict.status, vts.CLEAN)
        self.assertEqual(verdict.engine_count, 70)
        self.assertEqual([c[0] for c in fake.calls], ["GET"])

    def test_flagged_names_the_engines(self) -> None:
        verdict = vts.scan_bytes(DATA, "fr.tsv", client=FakeVT({SHA: FLAGGED_STATS}).client())
        self.assertEqual(verdict.status, vts.FLAGGED)
        self.assertEqual(verdict.engines, ["EngineA: malicious (Trojan.X)", "EngineB: suspicious (Heur)"])
        comment = vts.markdown([("fr.tsv", verdict)])
        self.assertIn("FLAGGED", comment)
        self.assertIn("EngineA", comment)

    def test_unknown_is_uploaded_and_polled(self) -> None:
        fake = FakeVT(analysis_after=3)
        verdict = vts.scan_bytes(DATA, "fr.tsv", client=fake.client())
        self.assertEqual(verdict.status, vts.CLEAN)
        self.assertEqual([(m, u[len(vts.API):]) for m, u, _t in fake.calls],
                         [("GET", f"/files/{SHA}"), ("POST", "/files")] + [("GET", "/analyses/abc123")] * 3)
        times = [t for _m, _u, t in fake.calls]
        self.assertTrue(all(b - a >= vts.MIN_INTERVAL for a, b in zip(times, times[1:])))   # 4 a minute

    def test_a_timeout_is_not_scanned(self) -> None:
        verdict = vts.scan_bytes(DATA, "fr.tsv", client=FakeVT(never_completes=True).client(), poll_timeout=120)
        self.assertEqual(verdict.status, vts.NOT_SCANNED)
        self.assertFalse(verdict.clean)
        self.assertIn("did not finish in time", verdict.detail)

    def test_a_missing_key_is_not_scanned(self) -> None:
        with mock.patch.dict(os.environ, {vts.KEY_ENV: ""}):
            verdict = vts.scan_bytes(DATA, "fr.tsv")
        self.assertEqual(verdict.status, vts.NOT_SCANNED)
        self.assertIn("VT_API_KEY", verdict.detail)
        self.assertFalse(verdict.clean)

    def test_unreachable_is_not_scanned(self) -> None:
        verdict = vts.scan_bytes(DATA, "fr.tsv", client=FakeVT(down=True).client())
        self.assertEqual(verdict.status, vts.NOT_SCANNED)

    def test_the_rate_limit_backs_off_and_retries(self) -> None:
        fake = FakeVT({SHA: CLEAN_STATS}, limited=2)
        verdict = vts.scan_bytes(DATA, "fr.tsv", client=fake.client())
        self.assertEqual(verdict.status, vts.CLEAN)
        times = [t for _m, _u, t in fake.calls]
        self.assertEqual(len(times), 3)
        self.assertGreater(times[2] - times[1], times[1] - times[0] - 0.01)    # waits longer each time
        self.assertGreaterEqual(times[1] - times[0], vts.MIN_INTERVAL)

    def test_a_limit_that_never_clears_is_not_scanned(self) -> None:
        verdict = vts.scan_bytes(DATA, "fr.tsv", client=FakeVT(limited=10 ** 6).client(), poll_timeout=300)
        self.assertEqual(verdict.status, vts.NOT_SCANNED)

    def test_the_key_is_never_in_a_message(self) -> None:
        fake = FakeVT(never_completes=True)
        client = fake.client("TOP-SECRET-KEY")
        verdict = vts.scan_bytes(DATA, "fr.tsv", client=client, poll_timeout=60)
        self.assertEqual(fake.keys, {"TOP-SECRET-KEY"})                          # only in the header
        self.assertNotIn("TOP-SECRET-KEY", repr(client) + json.dumps(verdict.as_dict())
                         + vts.markdown([("x", verdict)]))
        source = (ROOT / "scripts" / "virustotal_scan.py").read_text(encoding="utf-8")
        self.assertNotRegex(source, r"print\([^)]*_key")


class ShapeTests(unittest.TestCase):
    def test_too_big_and_wrong_types_are_refused(self) -> None:
        good = "translations/vv3/fr.tsv"
        self.assertEqual(subs.check_shape(good, DATA), [])
        self.assertEqual(subs.check_shape("translations/vv3/fr-zoe-b.tsv", DATA), [])
        self.assertIn("larger than 2 MB", subs.check_shape(good, b"x" * (2 * 1024 * 1024 + 1))[0])
        self.assertIn("not UTF-8", subs.check_shape(good, b"\xff\xfe\x00bad\xc0")[0])
        for path in ("translations/vv3/fr.txt", "translations/vv3/fr.exe", "translations/vv6/fr.tsv",
                     "translations/vv3/pt-BR.tsv", "translations/vv3/a b.tsv", "translations/vv3/../x.tsv",
                     "translations/fr.tsv", "translations/vv3/sub/fr.tsv", "translations/vv3/French.tsv",
                     "translations/manifest.json", "translations/README.md"):
            with self.subTest(path=path):
                self.assertTrue(subs.check_shape(path, DATA))

    def test_fetch_reads_blobs_as_data_and_checks_every_path_first(self) -> None:
        temp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, temp, True)
        sha = "a" * 40
        calls = []

        def api(path, token):
            calls.append(path)
            if path == "/repos/o/r/pulls/7":
                return json.dumps({"head": {"sha": "d" * 40}}).encode()
            if "/pulls/7/files" in path:
                return json.dumps([
                    {"filename": "translations/vv3/fr.tsv", "status": "added", "sha": sha},
                    {"filename": "translations/vv3/Evil Name.tsv", "status": "added", "sha": "b" * 40},
                    {"filename": ".github/workflows/x.yml", "status": "modified", "sha": "c" * 40},
                ]).encode()
            if path.endswith(f"/git/blobs/{sha}"):
                return json.dumps({"size": len(DATA), "content": base64.b64encode(DATA).decode()}).encode()
            raise AssertionError(path)

        listed = subs.fetch_pr("o/r", 7, "token", temp, api=api)
        self.assertEqual([c for c in calls if "/git/blobs/" in c], [f"/repos/o/r/git/blobs/{sha}"])  # only the good one
        good = [e for e in listed if e["path"] == "translations/vv3/fr.tsv"][0]
        self.assertEqual(Path(good["local"]).read_bytes(), DATA)
        self.assertNotIn("fr.tsv", Path(good["local"]).name)                     # stored under a number
        self.assertTrue(any("lowercase" in e.get("error", "") for e in listed))
        self.assertTrue(any("outside translations/" in e.get("error", "") for e in listed))
        self.assertFalse(any(".github" in json.dumps(e) for e in listed))     # PR text is never echoed
        ok, text, _verdicts = subs.scan(listed, scanner=lambda d, n: vts.Verdict(vts.CLEAN, "x", [], "", 70))
        self.assertFalse(ok)

    def test_a_head_that_moves_while_reading_is_refused_and_the_head_is_recorded(self) -> None:
        """Codex, #682: the accept step reads only the commit the checks read, and calls only that one ready."""
        temp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, temp, True)
        heads = iter(["1" * 40, "2" * 40])

        def api(path, token):
            if path == "/repos/o/r/pulls/7":
                return json.dumps({"head": {"sha": next(heads)}}).encode()
            if "/pulls/7/files" in path:
                return b"[]"
            raise AssertionError(path)

        with self.assertRaises(subs.HeadMoved):
            subs.fetch_pr("o/r", 7, "token", temp, api=api)
        self.assertFalse((temp / "head.txt").exists())

        def steady(path, token):
            if path == "/repos/o/r/pulls/7":
                return json.dumps({"head": {"sha": "3" * 40}}).encode()
            return b"[]"

        subs.fetch_pr("o/r", 7, "token", temp, api=steady)
        self.assertEqual((temp / "head.txt").read_text(encoding="utf-8"), "3" * 40)
        workflow = (ROOT / ".github" / "workflows" / "translation-pr.yml").read_text(encoding="utf-8")
        # validate and accept both re-read the files at the commit the scan read.
        self.assertEqual(workflow.count("EXPECTED_HEAD: ${{ needs.scan.outputs.head }}"), 2)
        self.assertIn('[ "$SCANNED" != "$VALIDATED" ]', workflow)
        self.assertIn("CHECKED: ${{ needs.scan.outputs.head }}", workflow)
        self.assertNotIn("gh pr merge", workflow)

    def test_scan_refuses_the_shape_before_virustotal(self) -> None:
        temp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, temp, True)
        (temp / "a.bin").write_bytes(DATA)
        seen = []
        ok, text, verdicts = subs.scan([{"path": "translations/vv3/fr.exe", "status": "added",
                                         "local": str(temp / "a.bin")}],
                                       scanner=lambda data, name: seen.append(name))
        self.assertFalse(ok)
        self.assertEqual(seen, [])
        self.assertIn("Refused before scanning", text)


# ---- the Action's scripts, run as the workflow runs them ----------------------------------------------------------------

class ActionScriptTests(unittest.TestCase):
    def setUp(self) -> None:
        self.work = Path(tempfile.mkdtemp(prefix="vvfp-action-"))
        self.addCleanup(shutil.rmtree, self.work, True)
        good = make_file(self.work / "files" / "0.bin")
        (self.work / "files.json").write_text(json.dumps([
            {"path": "translations/vv3/fr.tsv", "status": "added", "local": str(good)}]), encoding="utf-8")

    def run_script(self, command: str, **env):
        environment = {k: v for k, v in os.environ.items() if k != "VT_API_KEY"}
        environment.update(WORK=str(self.work), **env)
        return subprocess.run([sys.executable, "-I", str(ROOT / "scripts" / "translation_submissions.py"), command],
                              env=environment, capture_output=True, text=True, timeout=120)

    def test_the_validator_step_accepts_a_good_file(self) -> None:
        done = self.run_script("validate")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("passed the checks", (self.work / "validate.md").read_text(encoding="utf-8"))

    def test_the_validator_step_refuses_an_email(self) -> None:
        path = Path(json.loads((self.work / "files.json").read_text())[0]["local"])
        path.write_bytes(path.read_bytes().replace("Nouvelle partie".encode(), b"ecris-moi a.b@example.com"))
        done = self.run_script("validate")
        self.assertEqual(done.returncode, 1)
        self.assertNotIn("a.b@example.com", (self.work / "validate.md").read_text(encoding="utf-8"))

    def test_the_scan_step_without_a_key_fails_as_not_scanned(self) -> None:
        done = self.run_script("scan")
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        report = (self.work / "scan.md").read_text(encoding="utf-8")
        self.assertIn("NOT SCANNED", report)
        self.assertIn("VT_API_KEY", report)

    def test_a_file_named_for_another_code_is_refused(self) -> None:
        entries = json.loads((self.work / "files.json").read_text())
        entries[0]["path"] = "translations/vv3/de.tsv"
        ok, _text = subs.validate(entries, self.work)
        self.assertFalse(ok)


class StageTests(unittest.TestCase):
    """translation-pr.yml's accept job: the checked files put in the default branch's checkout, as data, only so
    `record` can regenerate the manifest; nothing outside translations/vv<N>/<name>.tsv is ever written."""

    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="vvfp-stage-"))
        self.addCleanup(shutil.rmtree, self.root, True)
        self.local = self.root / "work" / "0.bin"
        self.local.parent.mkdir(parents=True)
        self.local.write_bytes(DATA)

    def test_checked_files_are_written_and_removed_ones_deleted(self) -> None:
        old = self.root / "translations" / "vv1" / "de.tsv"
        old.parent.mkdir(parents=True)
        old.write_bytes(b"old")
        staged = subs.stage([{"path": "translations/vv3/fr.tsv", "status": "added", "local": str(self.local)},
                             {"path": "translations/vv1/de.tsv", "status": "removed", "local": ""}], self.root)
        self.assertEqual(staged, ["translations/vv3/fr.tsv", "translations/vv1/de.tsv"])
        self.assertEqual((self.root / "translations" / "vv3" / "fr.tsv").read_bytes(), DATA)
        self.assertFalse(old.exists())

    def test_a_renamed_file_loses_its_old_path(self) -> None:
        """Codex, #1029: a rename deletes the old path in the staged folder, as the merge will, so the manifest made
        from it lists only the new path; an old path that is not a translation file refuses the whole stage."""
        old = self.root / "translations" / "vv3" / "fr.tsv"
        old.parent.mkdir(parents=True)
        old.write_bytes(b"old")
        staged = subs.stage([{"path": "translations/vv3/fr-ana.tsv", "status": "renamed", "local": str(self.local),
                              "previous": "translations/vv3/fr.tsv"}], self.root)
        self.assertEqual(staged, ["translations/vv3/fr.tsv", "translations/vv3/fr-ana.tsv"])
        self.assertFalse(old.exists())
        self.assertEqual((self.root / "translations" / "vv3" / "fr-ana.tsv").read_bytes(), DATA)
        with self.assertRaises(ValueError):
            subs.stage([{"path": "translations/vv3/de.tsv", "status": "renamed", "local": str(self.local),
                         "previous": "translations/manifest.json"}], self.root)
        self.assertFalse((self.root / "translations" / "vv3" / "de.tsv").exists())

    def test_fetch_keeps_a_renamed_files_old_path_and_refuses_a_bad_one(self) -> None:
        temp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, temp, True)
        sha = "a" * 40

        def api(path, token):
            if path == "/repos/o/r/pulls/7":
                return json.dumps({"head": {"sha": "d" * 40}}).encode()
            if "/pulls/7/files" in path:
                return json.dumps([
                    {"filename": "translations/vv3/fr-ana.tsv", "status": "renamed", "sha": sha,
                     "previous_filename": "translations/vv3/fr.tsv"},
                    {"filename": "translations/vv2/fr.tsv", "status": "renamed", "sha": sha,
                     "previous_filename": "src/vv_fun_patcher.py"},
                ]).encode()
            if path.endswith(f"/git/blobs/{sha}"):
                return json.dumps({"size": len(DATA), "content": base64.b64encode(DATA).decode()}).encode()
            raise AssertionError(path)

        listed = subs.fetch_pr("o/r", 7, "token", temp, api=api)
        self.assertEqual(listed[0]["previous"], "translations/vv3/fr.tsv")
        self.assertNotIn("error", listed[0])
        self.assertIn("not a", listed[1]["error"])
        self.assertNotIn("vv_fun_patcher", json.dumps(listed))               # the bad old path is never echoed
        with self.assertRaises(ValueError):
            subs.stage(listed, self.root)
        self.assertFalse((self.root / "translations").exists())

    def test_any_other_path_refuses_the_whole_stage_before_a_file_is_written(self) -> None:
        for bad in ("translations/manifest.json", "translations/README.md", "translations/vv3/../../x.tsv",
                    ".github/workflows/x.yml", "translations/vv6/fr.tsv", "translations/vv3/FR.tsv"):
            with self.subTest(path=bad):
                with self.assertRaises(ValueError):
                    subs.stage([{"path": "translations/vv3/fr.tsv", "status": "added", "local": str(self.local)},
                                {"path": bad, "status": "removed", "local": ""}], self.root)
                self.assertFalse((self.root / "translations").exists())
        with self.assertRaises(ValueError):
            subs.stage([{"path": "translations/vv3/fr.tsv", "status": "added", "local": "",
                         "error": "larger than 2 MB"}], self.root)
        with self.assertRaises(ValueError):
            subs.stage([{"path": "(outside translations/)", "status": "refused", "local": ""}], self.root)
        self.assertFalse((self.root / "translations").exists())


class RecordTests(unittest.TestCase):
    def test_the_manifest_lists_only_clean_valid_files(self) -> None:
        root = Path(tempfile.mkdtemp(prefix="vvfp-record-"))
        self.addCleanup(shutil.rmtree, root, True)
        make_file(root / "translations" / "vv3" / "fr.tsv")
        bad = make_file(root / "translations" / "vv3" / "de.tsv", language="Deutsch", code="de")
        bad_sha = hashlib.sha256(bad.read_bytes()).hexdigest()
        make_file(root / "translations" / "vv1" / "fr.tsv", game=tr.TITLES[1],
                  translator="(TEST) - French AI Translation")

        def scanner(data, name):
            sha = hashlib.sha256(data).hexdigest()
            status = vts.FLAGGED if sha == bad_sha else vts.CLEAN
            return vts.Verdict(status, sha, ["EngineA: malicious (X)"] if status == vts.FLAGGED else [], "", 70)

        now = dt.datetime(2026, 11, 2, 12, 0, tzinfo=dt.timezone.utc)
        manifest, problems = subs.record(root, scanner=scanner, now=now, last_change=lambda r, root: "")
        self.assertEqual(sorted(manifest["files"]), ["vv1/fr.tsv", "vv3/fr.tsv"])
        entry = manifest["files"]["vv3/fr.tsv"]
        self.assertEqual(entry["verdict"], "clean")
        self.assertEqual(entry["scanned"], "2026-11-02T12:00:00Z")
        self.assertEqual(entry["sha256"], hashlib.sha256((root / "translations/vv3/fr.tsv").read_bytes()).hexdigest())
        self.assertTrue(manifest["files"]["vv1/fr.tsv"]["test"])
        self.assertTrue(any("flagged" in p for p in problems))
        written = json.loads((root / "translations" / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(written["files"], manifest["files"])
        # Unchanged files are not scanned again.
        calls = []
        subs.record(root, scanner=lambda d, n: calls.append(n) or scanner(d, n), now=now,
                    last_change=lambda r, root: "")
        self.assertEqual(calls, ["de.tsv"])

    def test_a_manifest_regenerated_before_the_merge_is_current_after_it(self) -> None:
        """The accept workflows push nothing: they regenerate the manifest with the checked file not yet
        committed (dated by the scan), and the maintainer commits that manifest after merging.  translation-record
        then regenerates it on the default branch, where the file has a commit date; the same bytes keep the
        date they were recorded with, so the committed manifest is current and the check passes."""
        root = Path(tempfile.mkdtemp(prefix="vvfp-record-"))
        self.addCleanup(shutil.rmtree, root, True)
        make_file(root / "translations" / "vv3" / "fr.tsv")
        clean = lambda data, name: vts.Verdict(vts.CLEAN, hashlib.sha256(data).hexdigest(), [], "", 70)
        before = dt.datetime(2026, 12, 1, 9, 0, tzinfo=dt.timezone.utc)
        first, _problems = subs.record(root, scanner=clean, now=before, last_change=lambda r, root: "")
        text = (root / "translations" / "manifest.json").read_text(encoding="utf-8")
        self.assertEqual(first["files"]["vv3/fr.tsv"]["changed"], "2026-12-01T09:00:00Z")
        after = dt.datetime(2026, 12, 5, 9, 0, tzinfo=dt.timezone.utc)
        calls = []
        subs.record(root, scanner=lambda d, n: calls.append(n) or clean(d, n), now=after,
                    last_change=lambda r, root: "2026-12-04T10:00:00+00:00")
        self.assertEqual(calls, [])
        self.assertEqual((root / "translations" / "manifest.json").read_text(encoding="utf-8"), text)
        # Changed bytes are a new entry, dated by their commit.
        make_file(root / "translations" / "vv3" / "fr.tsv", translator="Zoé")
        changed, _problems = subs.record(root, scanner=clean, now=after,
                                         last_change=lambda r, root: "2026-12-04T10:00:00+00:00")
        self.assertEqual(changed["files"]["vv3/fr.tsv"]["changed"], "2026-12-04T10:00:00+00:00")

    def test_a_file_not_committed_as_it_is_has_no_commit_date(self) -> None:
        if shutil.which("git") is None:
            self.skipTest("git is not installed")
        root = Path(tempfile.mkdtemp(prefix="vvfp-record-git-"))
        self.addCleanup(shutil.rmtree, root, True)
        git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false",
               "-c", "core.autocrlf=false"]
        subprocess.run(git + ["init", "-q"], cwd=root, check=True)
        path = make_file(root / "translations" / "vv3" / "fr.tsv")
        self.assertEqual(subs._last_change("translations/vv3/fr.tsv", root), "")          # untracked
        subprocess.run(git + ["add", "-A"], cwd=root, check=True)
        subprocess.run(git + ["commit", "-q", "-m", "x"], cwd=root, check=True)
        self.assertRegex(subs._last_change("translations/vv3/fr.tsv", root), r"^\d{4}-\d\d-\d\dT")
        path.write_bytes(path.read_bytes() + b"\r\n")
        self.assertEqual(subs._last_change("translations/vv3/fr.tsv", root), "")          # changed, not committed


class WorkflowTests(unittest.TestCase):
    def test_the_pull_request_workflow_never_runs_the_pull_requests_code(self) -> None:
        text = (ROOT / ".github" / "workflows" / "translation-pr.yml").read_text(encoding="utf-8")
        body = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
        self.assertIn("pull_request_target", body)
        self.assertNotIn("pull_request.head", body)
        self.assertNotIn("github.head_ref", body)
        for ref in re.findall(r"ref: (.+)", body):
            self.assertEqual(ref.strip(), "${{ github.event.repository.default_branch }}")
        for run in re.findall(r"run: (.*)", body):
            self.assertNotIn("${{", run)
        permissions = set(re.findall(r"^\s+(\w[\w-]*): write$", body, re.M))
        self.assertTrue(permissions <= {"contents", "pull-requests", "issues"}, permissions)
        self.assertIn("needs: scan", body)
        self.assertIn("VT_API_KEY: ${{ secrets.VT_API_KEY }}", body)
        for name in ("translation-record.yml", "accept-translation.yml"):
            other = (ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")
            self.assertIn("VT_API_KEY: ${{ secrets.VT_API_KEY }}", other)
            self.assertTrue(set(re.findall(r"^\s+(\w[\w-]*): write$", other, re.M))
                            <= {"contents", "pull-requests", "issues"})

    @staticmethod
    def _without_comments(name: str) -> str:
        text = (ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")
        return "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))

    def test_the_accept_workflows_push_nothing_and_keep_a_download(self) -> None:
        """The branch ruleset covers every branch (creation, update, deletion, pull request) and github-actions is
        not in its bypass list, so the bots push nothing, merge nothing and open nothing: they comment and keep
        what the maintainer needs as a run download (actions/upload-artifact)."""
        for name in ("accept-translation.yml", "translation-pr.yml"):
            with self.subTest(workflow=name):
                body = self._without_comments(name)
                for forbidden in ("git push", "git commit", "gh pr merge", "gh pr create"):
                    self.assertNotIn(forbidden, body)
                self.assertNotRegex(body, r"contents:\s*write")
                self.assertRegex(body, r"uses: actions/upload-artifact@")
                # Every checkout keeps no credentials.
                self.assertEqual(len(re.findall(r"uses: actions/checkout@", body)),
                                 body.count("persist-credentials: false"))

    def test_the_label_on_a_pull_request_comments_and_keeps_the_manifest(self) -> None:
        body = self._without_comments("translation-pr.yml")
        accept = body[body.index("\n  accept:\n"):]
        self.assertIn("name: translation-manifest", accept)
        self.assertIn("path: translations/manifest.json", accept)
        self.assertIn("run: python -I scripts/translation_submissions.py stage", accept)
        self.assertLess(accept.index("translation_submissions.py stage"), accept.index("translation_submissions.py record"))
        self.assertLess(accept.index("translation_submissions.py fetch-pr"), accept.index("translation_submissions.py stage"))
        self.assertIn("a maintainer can merge this pull request", accept)
        self.assertIn("translation-record will flag the manifest as out of date", accept)
        self.assertIn("gh pr comment", accept)
        self.assertIn("--remove-label accept-translation", accept)
        permissions = re.search(r"    permissions:\n((?:      .*\n)+)", accept).group(1)
        self.assertEqual(dict(line.strip().split(": ") for line in permissions.splitlines()),
                         {"contents": "read", "pull-requests": "write", "issues": "write"})

    def test_the_record_workflow_pushes_nothing_and_fails_when_the_manifest_is_stale(self) -> None:
        # The branch ruleset refuses the workflow's own pushes (GH013), so translation-record.yml only checks:
        # it regenerates the manifest and fails when the committed one differs.
        text = (ROOT / ".github" / "workflows" / "translation-record.yml").read_text(encoding="utf-8")
        body = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
        self.assertEqual(re.findall(r"^\s+([\w-]+): (?:read|write)$", body, re.M), ["contents"])
        self.assertIn("contents: read", body)
        self.assertNotRegex(body, r": write\b")
        for forbidden in ("git push", "git commit", "gh pr", "gh api"):
            self.assertNotIn(forbidden, body)
        self.assertIn("run: python -I scripts/translation_submissions.py record", body)
        self.assertIn('git status --porcelain -- "$manifest"', body)
        self.assertIn("translation record out of date", body)
        self.assertIn("exit 1", body)


# ---- Download from GitHub... (GitHub mocked) -----------------------------------------------------------------------------

def remote_bytes(**kwargs) -> bytes:
    temp = Path(tempfile.mkdtemp())
    try:
        return make_file(temp / "f.tsv", **kwargs).read_bytes()
    finally:
        shutil.rmtree(temp, True)


class FakeGitHub:
    def __init__(self, files: dict[str, bytes], manifest: dict | None = None, changed=None, offline=False,
                 limited=False):
        self.files = files
        self.changed = changed or {}
        self.offline = offline
        self.limited = limited
        self.urls: list[str] = []
        self.manifest = manifest if manifest is not None else {
            f"vv3/{name}": {"sha256": hashlib.sha256(data).hexdigest(), "verdict": "clean",
                            "language": fmt.parse(fmt.decode_bytes(data)).language,
                            "code": fmt.parse(fmt.decode_bytes(data)).code,
                            "translator": fmt.parse(fmt.decode_bytes(data)).translator,
                            "changed": "2026-11-01T10:00:00Z"} for name, data in files.items()}

    def get(self, url):
        self.urls.append(url)
        assert url.startswith("https://"), url
        if self.offline:
            raise gh.RemoteError("GitHub could not be reached (no network connection?): offline")
        if self.limited:
            return 403, {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "1800000000"}, b"{}"
        headers = {"X-RateLimit-Remaining": "50"}
        base = f"{gh.API}/repos/{gh.REPO}"
        if url == f"{base}/contents/translations/manifest.json":
            content = base64.b64encode(json.dumps({"files": self.manifest}).encode()).decode()
            return 200, headers, json.dumps({"content": content}).encode()
        if url == f"{base}/contents/translations/vv3":
            return 200, headers, json.dumps([
                {"type": "file", "name": n, "size": len(d),
                 "download_url": f"https://raw.githubusercontent.com/{gh.REPO}/main/translations/vv3/{n}"}
                for n, d in self.files.items()]).encode()
        if url.startswith(f"{base}/commits?"):
            name = url.split("translations%2Fvv3%2F")[1].split("&")[0]
            date = self.changed.get(name, "2026-11-01T10:00:00Z")
            return 200, headers, json.dumps([{"commit": {"committer": {"date": date}}}]).encode()
        if url.startswith("https://raw.githubusercontent.com/"):
            return 200, {}, self.files[url.rsplit("/", 1)[1]]
        return 404, {}, b""


class DownloadTests(Temp):
    def setUp(self) -> None:
        super().setUp()
        self.fr = remote_bytes()
        self.fr2 = remote_bytes(translator="Zoë B.")
        self.de = remote_bytes(language="Deutsch", code="de", translator="Kai")

    def client(self, **kwargs) -> gh.Client:
        self.fake = FakeGitHub({"fr.tsv": self.fr, "fr-zoe-b.tsv": self.fr2, "de.tsv": self.de}, **kwargs)
        return gh.Client(get=self.fake.get)

    def test_the_list_shows_every_variant_with_its_credit_and_date(self) -> None:
        remotes = self.client(changed={"de.tsv": "2026-10-30T08:00:00Z"}).list_game(GAME)
        self.assertEqual([(r.language, r.translator, r.name) for r in remotes],
                         [("Deutsch", "Kai", "de.tsv"), ("Français", "Ana", "fr.tsv"),
                          ("Français", "Zoë B.", "fr-zoe-b.tsv")])
        self.assertEqual(remotes[0].changed_text, "2026-10-30")
        self.assertEqual({r.status for r in remotes}, {""})

    def test_files_not_scanned_clean_are_never_listed(self) -> None:
        client = self.client()
        self.fake.manifest["vv3/de.tsv"]["verdict"] = "flagged"
        del self.fake.manifest["vv3/fr-zoe-b.tsv"]
        self.assertEqual([r.name for r in client.list_game(GAME)], ["fr.tsv"])

    def test_the_update_marker(self) -> None:
        installed = tr.install_file(GAME, make_file(self.temp / "old.tsv"))        # Ana's fr, older text
        installed.write_bytes(installed.read_bytes().replace("Bienvenue".encode(), b"Salut"))
        old = dt.datetime(2026, 10, 1, tzinfo=dt.timezone.utc).timestamp()
        os.utime(installed, (old, old))
        tr.install_file(GAME, make_file(self.temp / "de.tsv", language="Deutsch", code="de", translator="Kai"))
        (tr.game_dir(GAME) / "de.tsv").write_bytes(self.de)                    # the same bytes as GitHub's
        remotes = {r.name: r for r in self.client().list_game(GAME)}
        self.assertNotEqual(installed.read_bytes(), self.fr)
        self.assertEqual(remotes["de.tsv"].status, gh.INSTALLED)
        self.assertEqual(remotes["fr-zoe-b.tsv"].status, "")
        # GitHub's fr changed after the installed one and differs: an update.
        self.assertEqual(remotes["fr.tsv"].status, gh.UPDATE)
        # The installed copy is newer than GitHub's: different, not an update.
        os.utime(installed, None)
        remotes = {r.name: r for r in self.client().list_game(GAME)}
        self.assertEqual(remotes["fr.tsv"].status, gh.DIFFERENT)

    def test_a_download_whose_hash_differs_is_refused(self) -> None:
        client = self.client()
        remotes = client.list_game(GAME)
        self.fake.files["fr.tsv"] = self.fr.replace("Nouvelle".encode(), b"Neuve")
        done, problems = w.download_selected(GAME, client, [r for r in remotes if r.name == "fr.tsv"])
        self.assertEqual(done, [])
        self.assertIn("not the file that was scanned", problems[0])
        self.assertEqual(tr.installed(GAME), [])

    def test_a_bad_file_is_refused_as_data(self) -> None:
        client = self.client()
        bad = remote_bytes().replace("Nouvelle partie".encode(), b"a.b@example.com")
        self.fake.files["fr.tsv"] = bad
        self.fake.manifest["vv3/fr.tsv"]["sha256"] = hashlib.sha256(bad).hexdigest()
        remotes = client.list_game(GAME)
        done, problems = w.download_selected(GAME, client, [r for r in remotes if r.name == "fr.tsv"])
        self.assertEqual(done, [])
        self.assertIn("refused", problems[0])

    def test_no_network_and_the_rate_limit_are_plain_sentences(self) -> None:
        with self.assertRaises(gh.RemoteError) as caught:
            self.client(offline=True).list_game(GAME)
        self.assertIn("no network", str(caught.exception))
        with self.assertRaises(gh.RemoteError) as caught:
            self.client(limited=True).list_game(GAME)
        self.assertIn("limit", str(caught.exception))

    def test_only_https_is_used(self) -> None:
        with self.assertRaises(gh.RemoteError):
            gh._https_get("http://api.github.com/x")
        self.client().list_game(GAME)
        self.assertTrue(all(u.startswith("https://") for u in self.fake.urls))


class DownloadDialogTests(DownloadTests):
    def setUp(self) -> None:
        super().setUp()
        from test_translations_window import _tk_root, fake_app
        self.root = _tk_root()
        if self.root is None:
            self.skipTest("no Tk display")
        self.addCleanup(self.root.destroy)
        patched = self.temp / "games" / f"{TITLE} - Modded"
        (patched / tr.PATCHER_FILES).mkdir(parents=True)
        self.app = fake_app(self.root, patched)
        for patch in (mock.patch.object(w, "_win_api", side_effect=OSError("no drag and drop in tests")),
                      mock.patch.object(w.messagebox, "showinfo"), mock.patch.object(w.messagebox, "showerror")):
            patch.start()
            self.addCleanup(patch.stop)

    def test_multi_select_download_installs_each_chosen_file(self) -> None:
        window = w.open_translations(self.app, self.app.builds[GAME - 1]).translations
        dialog = window.download_dialog(self.client())
        self.assertEqual(str(dialog.tree.cget("selectmode")), "extended")
        self.assertEqual([row[:2] for row in dialog.rows()],
                         [("Deutsch", "Kai"), ("Français", "Ana"), ("Français", "Zoë B.")])
        dialog.tree.selection_set(["1", "2"])                            # both French variants
        done, problems = dialog.download()
        self.assertEqual(problems, [])
        self.assertEqual(sorted(p.name for p in done), ["fr-zoe-b.tsv", "fr.tsv"])
        self.assertEqual((tr.game_dir(GAME) / "fr.tsv").read_bytes(), self.fr)
        self.assertEqual((tr.game_dir(GAME) / "fr-zoe-b.tsv").read_bytes(), self.fr2)
        self.assertEqual([row[3] for row in dialog.rows()], ["", gh.INSTALLED, gh.INSTALLED])
        self.assertIn("Français, by Zoë B.", window.language_labels())
        dialog.select_all()
        self.assertEqual(len(dialog.selected()), 3)
        dialog.close()
        window.close()

    def test_the_dialog_says_when_github_cannot_be_read(self) -> None:
        window = w.open_translations(self.app, self.app.builds[GAME - 1]).translations
        dialog = window.download_dialog(self.client(offline=True))
        self.assertEqual(dialog.rows(), [])
        self.assertIn("no network", dialog.status_var.get())
        dialog.close()
        window.close()


if __name__ == "__main__":
    unittest.main()
