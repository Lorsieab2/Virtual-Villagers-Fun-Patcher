"""Security fixes for the translation submission pipeline (the review of the Virtual Families port, checked here):

1. path and code regexes are whole matches (a trailing newline never passes), and Windows device names ("aux.tsv",
   "con-ana.tsv") are refused by one rule, vv_translations.windows_reserved;
2. translation-record scans every file again, so a "clean" entry merged into the manifest never vouches for itself;
3. the pull request comment is only for a pull request into the repository's default branch;
4. a submitted file's name never reaches a workflow log or a markdown report as it is (vv_translations.report_text);
5. every action in every workflow is pinned to a full commit SHA, with its release in a comment;
6. CI installs PyYAML, and the parsed-YAML tests FAIL, not skip, without it in CI or a release run.

VirusTotal and GitHub are mocked: nothing here reaches the network.
"""
from __future__ import annotations

import base64
import contextlib
import datetime as dt
import hashlib
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import accept_translation as at  # noqa: E402
import test_translation_pr_comment as comment_tests  # noqa: E402
import test_translations_public_folder as public_tests  # noqa: E402
import translation_pr_comment as tpc  # noqa: E402
import translation_submissions as subs  # noqa: E402
import virustotal_scan as vts  # noqa: E402
import vv_translation_format as fmt  # noqa: E402
import vv_translations as tr  # noqa: E402
import vv_translations_github as gh  # noqa: E402

DATA = b"Key\tEnglish\tTranslation\r\n"
DEVICE_STEMS = ("con", "prn", "aux", "nul", "com0", "com1", "com9", "lpt0", "lpt1", "lpt9", "aux-x", "con-ana",
                "nul-2", "com1-zoe-b")
EVIL = "translations/vv3/x\n::error file=a::pwned `#` [l](u) <b> *_|.tsv"


def _temp(case: unittest.TestCase) -> Path:
    path = Path(tempfile.mkdtemp(prefix="vvfp-security-"))
    case.addCleanup(shutil.rmtree, path, True)
    return path


def _pr_api(files: list[dict]):
    """GitHub mocked for fetch_pr: the pull request's head, its files and each blob (DATA)."""
    def api(path, token):
        if path == "/repos/o/r/pulls/7":
            return json.dumps({"head": {"sha": "d" * 40}}).encode()
        if "/pulls/7/files" in path:
            return json.dumps(files).encode()
        if "/git/blobs/" in path:
            return json.dumps({"size": len(DATA), "content": base64.b64encode(DATA).decode()}).encode()
        raise AssertionError(path)
    return api


def _assert_one_line(case: unittest.TestCase, text: str) -> None:
    """One line that cannot start (or hold) a workflow command."""
    case.assertNotIn("\n", text)
    case.assertNotIn("\r", text)
    case.assertNotIn("::", text)


def _assert_safe_line(case: unittest.TestCase, text: str) -> None:
    """One line that cannot start a workflow command or change markdown's formatting."""
    _assert_one_line(case, text)
    case.assertNotRegex(text, r"(?<!\\)[`\[\]<>*_|#]")


# ---- 1. whole matches; Windows device names ---------------------------------------------------------------------------

class WholeMatchTests(unittest.TestCase):
    def test_a_trailing_newline_never_passes_a_path_check(self) -> None:
        name = "translations/vv1/fr.tsv\n"
        self.assertIsNone(subs.NAME_RE.match(name))
        self.assertIsNone(subs.name_match(name))
        self.assertIsNone(subs.game_of(name))
        self.assertTrue(subs.check_shape(name, DATA))
        self.assertEqual(subs.game_of("translations/vv1/fr.tsv"), 1)

    def test_fetch_refuses_a_trailing_newline_in_a_name_or_an_old_name(self) -> None:
        listed = subs.fetch_pr("o/r", 7, "token", _temp(self), api=_pr_api([
            {"filename": "translations/vv3/fr.tsv\n", "status": "added", "sha": "a" * 40},
            {"filename": "translations/vv3/de.tsv", "status": "renamed", "sha": "b" * 40,
             "previous_filename": "translations/vv3/de.tsv\n"},
            {"filename": "translations/vv3/it.tsv", "status": "added", "sha": "c" * 40}]))
        self.assertIn("error", listed[0])
        self.assertEqual(listed[0]["local"], "")
        self.assertEqual(listed[1]["status"], "refused")
        self.assertNotIn("error", listed[2])
        self.assertFalse(subs.shape(listed)[0])

    def test_a_language_code_is_a_whole_match(self) -> None:
        self.assertIsNone(tr.CODE_RE.match("fr\n"))
        self.assertIsNone(tr.CODE_RE.fullmatch("pt-BR\n"))
        self.assertTrue(tr.CODE_RE.fullmatch("pt-BR"))

    def test_an_attachment_link_with_a_trailing_newline_is_never_downloaded(self) -> None:
        def run(argv, **kwargs):
            raise AssertionError("curl must not run")
        with self.assertRaises(at.Refused):
            at.download("https://github.com/user-attachments/files/1/a.txt\n", _temp(self) / "a.txt", run=run)
        self.assertIsNone(at.ATTACHMENT_RE.match("https://github.com/user-attachments/files/1/a.txt\n"))


class WindowsDeviceNameTests(unittest.TestCase):
    def test_the_one_rule(self) -> None:
        for name in ("aux", "AUX", "aux.tsv", "Aux-x.tsv", "con", "prn.txt", "nul-2.tsv", "com0", "COM9.tsv",
                     "lpt1-zoe.tsv", "translations/vv3/aux.tsv", "conin$", "con .tsv"):
            with self.subTest(name=name):
                self.assertTrue(tr.windows_reserved(name))
        for name in ("fr.tsv", "auxx.tsv", "com10.tsv", "lpt.tsv", "console.tsv", "pt-br.tsv", "translations/aux/fr.tsv"):
            with self.subTest(name=name):
                self.assertFalse(tr.windows_reserved(name))

    def test_the_submission_checks_refuse_device_names(self) -> None:
        for stem in DEVICE_STEMS:
            path = f"translations/vv3/{stem}.tsv"
            with self.subTest(path=path):
                self.assertTrue(subs.NAME_RE.fullmatch(path))      # the old check alone let it through
                self.assertIsNone(subs.game_of(path))
                self.assertTrue(subs.check_shape(path, DATA))

    def test_fetch_refuses_device_names_new_or_old(self) -> None:
        listed = subs.fetch_pr("o/r", 7, "token", _temp(self), api=_pr_api([
            {"filename": "translations/vv3/aux.tsv", "status": "added", "sha": "a" * 40},
            {"filename": "translations/vv3/fr.tsv", "status": "renamed", "sha": "b" * 40,
             "previous_filename": "translations/vv3/con-ana.tsv"},
            {"filename": "translations/vv3/lpt1.tsv", "status": "removed", "sha": "c" * 40}]))
        self.assertIn("error", listed[0])
        self.assertEqual(listed[1]["status"], "refused")
        ok, text = subs.shape(listed)
        self.assertFalse(ok)
        self.assertIn("lpt1", text)                              # removing it is refused too (check_shape)

    def test_the_patcher_never_names_a_file_after_a_device(self) -> None:
        for code in ("aux", "con", "prn", "nul", "aux-x", "con-US", "AUX"):
            with self.subTest(code=code), self.assertRaises(fmt.FormatError):
                tr.public_name(code, "Ana", {})
        self.assertEqual(tr.public_name("fr", "Ana", {}), "fr.tsv")

    def test_a_device_code_is_refused_for_the_real_reason(self) -> None:
        # "con" is a real language code (Cofán), so "must be a language code" would be untrue: the player is told
        # it is a Windows device name, in the words of the GitHub submission check.
        for code in ("con", "aux", "nul", "prn", "con-US", "aux-419"):
            with self.subTest(code=code), self.assertRaises(fmt.FormatError) as caught:
                tr.installed_name(code)
            words = str(caught.exception)
            self.assertIn("Windows device name such as aux or con", words)
            self.assertIn(repr(code), words)
            self.assertNotIn("must be a language code", words)
        # Not language codes at all (com1 and lpt9 have digits, AUX capitals): that is what they are told.
        for code in ("", "f", "fr_FR", "x/y","com1", "lpt9", "AUX"):
            with self.subTest(code=code), self.assertRaises(fmt.FormatError) as caught:
                tr.installed_name(code)
            self.assertIn("must be a language code such as fr or pt-BR", str(caught.exception))
        self.assertEqual(tr.installed_name("pt-BR"), "pt-br.tsv")

    def test_download_from_github_never_offers_a_device_name(self) -> None:
        temp = _temp(self)
        for name, value in (("TRANSLATIONS_DIR", temp / "Installed translations"), ("LEGACY_DIR", temp / "t")):
            patcher = mock.patch.object(tr, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        fr = public_tests.remote_bytes()
        fake = public_tests.FakeGitHub({"fr.tsv": fr, "aux.tsv": fr, "com1-ana.tsv": fr})
        remotes = gh.Client(get=fake.get).list_game(public_tests.GAME)
        self.assertEqual([r.name for r in remotes], ["fr.tsv"])


# ---- 2. the manifest never vouches for itself ---------------------------------------------------------------------------

class RecordRescansEveryFileTests(unittest.TestCase):
    def setUp(self) -> None:
        self.root = _temp(self)
        self.file = public_tests.make_file(self.root / "translations" / "vv3" / "fr.tsv")
        self.sha = hashlib.sha256(self.file.read_bytes()).hexdigest()
        self.now = dt.datetime(2026, 12, 14, 9, 0, tzinfo=dt.timezone.utc)

    def forge(self) -> None:
        """A manifest that says the file is clean, merged without the file ever reaching VirusTotal."""
        manifest = {"about": "forged", "files": {"vv3/fr.tsv": {
            "sha256": self.sha, "verdict": "clean", "scanned": "2026-01-01T00:00:00Z", "engines": 70,
            "changed": "2026-01-01T00:00:00Z", "game": "vv3", "language": "Français", "code": "fr",
            "translator": "Ana", "test": False}}}
        (self.root / "translations" / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    def test_a_forged_clean_entry_is_scanned_and_dropped_when_flagged(self) -> None:
        self.forge()
        calls = []

        def flagged(data, name):
            calls.append(name)
            return vts.Verdict(vts.FLAGGED, hashlib.sha256(data).hexdigest(), ["EngineA: malicious (X)"],
                               "flagged by VirusTotal", 70)

        manifest, problems = subs.record(self.root, scanner=flagged, now=self.now, last_change=lambda r, root: "")
        self.assertEqual(calls, ["fr.tsv"])
        self.assertEqual(manifest["files"], {})
        self.assertTrue(any("flagged" in p and "vv3/fr.tsv" in p for p in problems))
        written = json.loads((self.root / "translations" / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(written["files"], {})

    def test_a_forged_entry_for_a_file_virustotal_cannot_scan_is_dropped(self) -> None:
        self.forge()
        manifest, problems = subs.record(
            self.root, scanner=lambda d, n: vts.Verdict(vts.NOT_SCANNED, "", [], vts.MISSING_KEY),
            now=self.now, last_change=lambda r, root: "")
        self.assertEqual(manifest["files"], {})
        self.assertTrue(problems)

    def test_clean_again_keeps_the_recorded_entry_so_the_check_stays_green(self) -> None:
        self.forge()
        clean = lambda d, n: vts.Verdict(vts.CLEAN, hashlib.sha256(d).hexdigest(), [], "", 73)  # noqa: E731
        manifest, problems = subs.record(self.root, scanner=clean, now=self.now, last_change=lambda r, root: "")
        self.assertEqual(problems, [])
        entry = manifest["files"]["vv3/fr.tsv"]
        self.assertEqual((entry["scanned"], entry["engines"], entry["changed"]),
                         ("2026-01-01T00:00:00Z", 70, "2026-01-01T00:00:00Z"))
        text = (self.root / "translations" / "manifest.json").read_text(encoding="utf-8")
        subs.record(self.root, scanner=clean, now=self.now + dt.timedelta(days=1), last_change=lambda r, root: "")
        self.assertEqual((self.root / "translations" / "manifest.json").read_text(encoding="utf-8"), text)


# ---- 3. the comment is only for a pull request into the default branch ---------------------------------------------------

class DefaultBranchTests(unittest.TestCase):
    def setUp(self) -> None:
        self.path = _temp(self) / "result.json"
        self.path.write_text(json.dumps({"version": 1, "pr": 7, "head": comment_tests.HEAD, "fetch": "passed",
                                         "shape": "passed", "validate": "passed", "report": "ok"}), encoding="utf-8")

    def env(self) -> dict:
        return {"REPO": comment_tests.REPO, "RUN_HEAD": comment_tests.HEAD, "RUN_ID": "123", "RUN_PRS": "[]",
                "SERVER_URL": "https://github.com", "RESULT": str(self.path), "RUN_CONCLUSION": "success"}

    def test_a_pull_request_into_another_branch_gets_no_comment(self) -> None:
        for fake in (comment_tests.FakeGitHub(base="release-old"),
                     comment_tests.FakeGitHub(base="main", default_branch="trunk"),
                     comment_tests.FakeGitHub(base="main", base_repo="someone/fork")):
            with self.subTest(base=fake.base, default=fake.default_branch, repo=fake.base_repo):
                done = tpc.run(self.env(), fake)
                self.assertTrue(done.startswith("skipped"), done)
                self.assertIn("default branch", done)
                self.assertEqual(fake.written(), [])

    def test_a_pull_request_into_the_default_branch_is_commented(self) -> None:
        fake = comment_tests.FakeGitHub()
        self.assertEqual(tpc.run(self.env(), fake), "created")
        self.assertIn(("GET", f"/repos/{comment_tests.REPO}", None), fake.calls)


# ---- 4. names are data: never a workflow command, never markdown ----------------------------------------------------------

class ReportTextTests(unittest.TestCase):
    def test_the_helper(self) -> None:
        text = tr.report_text("a\n::error::b\r\n::set-output name=x::y %0A%0d%25 `c` |d| [e](f) <g> *h* _i_ #j \\k"
                              " l​m\x1b")
        _assert_safe_line(self, text)
        self.assertNotRegex(text, r"%(?!25)[0-9A-Fa-f]{2}")
        self.assertIn("\\x0a", text)
        self.assertIn("\\`c\\`", text)
        self.assertIn("\\\\k", text)
        self.assertEqual(tr.report_text("translations/vv3/fr-zoe-b.tsv"), "translations/vv3/fr-zoe-b.tsv")

    def test_shape_and_fetch_never_echo_a_name_as_it_is(self) -> None:
        shown = tr.report_text(EVIL)
        _assert_safe_line(self, shown)
        problems = subs.check_shape(EVIL, DATA)
        self.assertTrue(problems)
        for problem in problems:
            _assert_one_line(self, problem)
            self.assertTrue(problem.startswith(shown), problem)
        listed = subs.fetch_pr("o/r", 7, "token", _temp(self), api=_pr_api([
            {"filename": EVIL, "status": "added", "sha": "a" * 40},
            {"filename": EVIL, "status": "renamed", "sha": "a" * 40, "previous_filename": "src/x.py"}]))
        for entry in listed:
            _assert_one_line(self, entry["error"])
            self.assertTrue(entry["error"].startswith(shown), entry["error"])
        ok, text = subs.shape(listed)
        self.assertFalse(ok)
        for line in text.splitlines():
            self.assertFalse(line.lstrip().startswith("::"), line)
            self.assertNotIn("::", line)

    def test_validate_never_echoes_a_name_as_it_is(self) -> None:
        ok, text = subs.validate([{"path": EVIL, "status": "added", "local": ""}], _temp(self))
        self.assertFalse(ok)
        line = [line for line in text.splitlines() if "not a translation file" in line][0]
        _assert_safe_line(self, line[2:])

    def test_records_problems_are_safe_to_print(self) -> None:
        root = _temp(self)
        public_tests.make_file(root / "translations" / "vv3" / "fr.tsv")

        def flagged(data, name):
            return vts.Verdict(vts.FLAGGED, "x", ["Engine\n::error::A: malicious (`x`)"], "flagged by VirusTotal", 70)

        _manifest, problems = subs.record(root, scanner=flagged, now=dt.datetime(2026, 12, 14),
                                          last_change=lambda r, root: "")
        self.assertTrue(problems)
        for problem in problems:
            _assert_safe_line(self, problem)

    def test_the_accept_step_never_prints_a_reason_as_it_is(self) -> None:
        outcome = at.Outcome(reasons=["the file says\n::error::pwned", "100%0A done"])
        out = io.BytesIO()
        stdout = mock.Mock(buffer=out)
        with mock.patch.object(at, "prepare", return_value=outcome), mock.patch.object(sys, "stdout", stdout), \
                mock.patch.dict(os.environ, {"ISSUE_NUMBER": "5", "WORK": str(_temp(self))}, clear=False):
            os.environ.pop("GITHUB_OUTPUT", None)
            self.assertEqual(at.main(), 0)
        lines = out.getvalue().decode("utf-8").splitlines()
        self.assertEqual(lines[0], "refused")
        self.assertEqual(len(lines), 3)
        for line in lines:
            self.assertFalse(line.lstrip().startswith("::"), line)
            self.assertNotIn("::", line)
            self.assertNotIn("%0A", line)


# ---- 5. actions pinned to commit SHAs ---------------------------------------------------------------------------------

class PinnedActionTests(unittest.TestCase):
    USES = re.compile(r"^\s*(?:-\s+)?uses:\s*(\S+)(.*)$", re.M)

    def test_every_action_is_pinned_to_a_commit_with_its_release_named(self) -> None:
        seen: dict[str, set[tuple[str, str]]] = {}
        files = sorted(WORKFLOWS.glob("*.y*ml"))
        self.assertTrue(files)
        for path in files:
            for ref, rest in self.USES.findall(path.read_text(encoding="utf-8")):
                with self.subTest(workflow=path.name, uses=ref):
                    if ref.startswith("./"):
                        continue                                  # a local action: the repository's own code
                    action, _at, sha = ref.partition("@")
                    self.assertRegex(sha, r"^[0-9a-f]{40}$", f"{action} is not pinned to a full commit SHA")
                    release = re.fullmatch(r"\s+#\s+(v\d+\.\d+\.\d+)\s*", rest)
                    self.assertIsNotNone(release, f"{action}@{sha} has no '# vX.Y.Z' comment")
                    seen.setdefault(action, set()).add((sha, release.group(1)))
        for action, pins in seen.items():
            with self.subTest(action=action):
                self.assertEqual(len(pins), 1, f"{action} is pinned to different commits: {sorted(pins)}")


# ---- 6. PyYAML in CI, and no silent skip without it ----------------------------------------------------------------------

class YamlInCiTests(unittest.TestCase):
    def test_ci_installs_pyyaml(self) -> None:
        requirements = (ROOT / "requirements-dev.txt").read_text(encoding="utf-8")
        names = {re.split(r"[\s<>=~!#\[;]", line.strip(), maxsplit=1)[0].lower()
                 for line in requirements.splitlines() if line.strip() and not line.lstrip().startswith("#")}
        self.assertIn("pyyaml", names)
        tests_yml = (WORKFLOWS / "tests.yml").read_text(encoding="utf-8")
        self.assertIn("pip install -r requirements-dev.txt", tests_yml)

    @staticmethod
    @contextlib.contextmanager
    def _without_yaml(**env):
        """PyYAML hidden (import yaml raises ImportError), CI and VVFP_RELEASE unset, then `env` set."""
        with mock.patch.dict(sys.modules, {"yaml": None}), mock.patch.dict(os.environ):
            for name in ("CI", "VVFP_RELEASE"):
                os.environ.pop(name, None)
            os.environ.update(env)
            yield

    def test_without_pyyaml_a_developer_run_skips_and_ci_or_a_release_run_fails(self) -> None:
        import workflow_yaml  # noqa: PLC0415
        with self._without_yaml(), self.assertRaises(unittest.SkipTest):
            workflow_yaml.need_yaml()
        for env in ({"CI": "true"}, {"VVFP_RELEASE": "1"}):
            with self.subTest(env=env), self._without_yaml(**env), self.assertRaises(AssertionError):
                workflow_yaml.need_yaml()

    def test_the_parsed_workflow_tests_fail_in_ci_without_pyyaml(self) -> None:
        cases = [comment_tests.CommentWorkflowTests("test_parsed"), comment_tests.PullRequestWorkflowTests("test_parsed"),
                 comment_tests.NoPullRequestTargetTests("test_no_workflow_triggers_on_pull_request_target_parsed")]
        with self._without_yaml(CI="true"):
            result = unittest.TestResult()
            unittest.TestSuite(cases).run(result)
        self.assertEqual(result.skipped, [])
        failed = {getattr(test, "test_case", test).id() for test, _trace in result.failures + result.errors}
        self.assertEqual(failed, {case.id() for case in cases})
        import test_translation_sharing as sharing  # noqa: PLC0415
        for test in (sharing.test_form_parses_as_yaml, sharing.test_workflow_parses_as_yaml):
            with self.subTest(test=test.__name__), self._without_yaml(VVFP_RELEASE="1"):
                try:
                    test()
                except AssertionError:
                    continue
                except (KeyboardInterrupt, SystemExit):
                    raise
                except BaseException as other:                # a skip, pytest's or unittest's, is what this forbids
                    self.fail(f"{test.__name__} did not fail without PyYAML: {type(other).__name__}")
                self.fail(f"{test.__name__} passed without PyYAML")


if __name__ == "__main__":
    unittest.main()
