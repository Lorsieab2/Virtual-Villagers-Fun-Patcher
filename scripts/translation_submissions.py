"""The public translations/ folder's checks: what a submission may be, the VirusTotal scan, the validator, and the
manifest of scanned files the patcher's Download from GitHub... trusts.

The owner (2026-11-02): "THERE SHOULD ALSO BE A PUBLIC FOLDER ON THE GITHUB WHERE ALL TRANSLATION FILES CAN BE
PUT ON THERE!!!!" and "PLEASE RUN EVERY SINGLE USER-SUBMITTED FILE THROUGH VIRUSTOTAL AND REJECT ANYTHING THAT IS
FLAGGED."

Commands (each run by .github/workflows/translation-pr.yml, translation-record.yml or accept-translation.yml):

  fetch-pr   the pull request's changed files under translations/, read as DATA through the GitHub API (blob by
             blob; nothing of the pull request is checked out or run) into $WORK/files/, listed in
             $WORK/files.json.  Needs GH_TOKEN, REPO, PR_NUMBER, WORK.
  scan       every fetched file: the accepted shape first (check_shape), then VirusTotal
             (scripts/virustotal_scan.py; key only from VT_API_KEY).  Writes $WORK/scan.md and scan.json;
             exit 1 unless every file is clean.
  validate   every fetched file with scripts/validate_translation.py (the patcher's own validator).  Writes
             $WORK/validate.md; exit 1 on a refusal.
  stage      (translation-pr.yml's accept job, after both checks passed) every fetched file written into the
             default branch's checkout at its own path (checked against NAME_RE again; a removed file is deleted),
             as data, so `record` can regenerate the manifest as it will be after the merge.  Nothing is committed.
  record     on the default branch's checkout: every translations/vv<N>/*.tsv scanned (again when its hash is not
             recorded clean) and validated; translations/manifest.json rewritten with sha256, scan date, verdict,
             language, code, credit and last change.  A file that is not clean and valid is left out of it.
             A file already recorded clean with the same SHA-256 keeps its recorded last change, and a file not
             yet committed is dated by the scan, so a manifest regenerated before a merge (the accept workflows
             upload it; nothing is pushed) is still current after the merge.

Accepted shape (check_shape): translations/vv1/ .. vv5/<name>.tsv, <name> a language code optionally followed by
"-<credit slug>" ("-2" ...), at most MAX_BYTES, UTF-8.  Anything else under translations/ is refused (README.md
and manifest.json are the maintainers' and the workflow's own, never a contributor's).
"""
from __future__ import annotations

import base64
import datetime as _dt
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(SCRIPTS))
import validate_translation as validator  # noqa: E402
import virustotal_scan as vt_scan  # noqa: E402
import vv_translation_format as fmt  # noqa: E402
import vv_translations as vtr  # noqa: E402

MAX_BYTES = 2 * 1024 * 1024
FOLDER = "translations"
MANIFEST = f"{FOLDER}/manifest.json"
# Every path is checked against this before its contents are fetched or used (translation-pr.yml rule 3):
# lowercase ASCII letters, digits and hyphens only ("pt-br.tsv", "fr-zoe-b.tsv").
NAME_RE = re.compile(r"^translations/vv([1-5])/([a-z0-9-]+)\.tsv$")
MAINTAINER_FILES = {f"{FOLDER}/README.md", MANIFEST}


def game_of(relative: str) -> int | None:
    match = NAME_RE.match(relative)
    return int(match.group(1)) if match else None


def check_shape(relative: str, data: bytes | None) -> list[str]:
    """Why a submitted file is refused before anything reads it ([] = its shape is accepted)."""
    relative = relative.replace("\\", "/")
    if relative in MAINTAINER_FILES:
        return [f"{relative} is kept by the maintainer and the workflow; a submission cannot change it"]
    if not relative.startswith(FOLDER + "/"):
        return []                                        # outside the folder: not a submission
    if not NAME_RE.match(relative):
        return [f"{relative}: only translations/vv1/ .. translations/vv5/<language code>.tsv files are accepted "
                "(for example translations/vv3/fr.tsv)"]
    if data is None:
        return []                                        # a removed file: nothing to scan
    if len(data) > MAX_BYTES:
        return [f"{relative} is larger than {MAX_BYTES // (1024 * 1024)} MB"]
    body = data[3:] if data.startswith(b"\xef\xbb\xbf") else data
    try:
        body.decode("utf-8")
    except UnicodeDecodeError:
        return [f"{relative} is not UTF-8 text"]
    return []


# ---- the pull request's files, as data -------------------------------------------------------------------------

def _api(path: str, token: str) -> bytes:
    if not path.startswith("/repos/"):
        raise ValueError("GitHub API path expected")
    request = urllib.request.Request("https://api.github.com" + path, headers={
        "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "vvfp-translation-check"})
    with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310 (https, fixed host)
        return response.read()


class HeadMoved(Exception):
    """The pull request got a new commit while its files were being read."""


def head_sha(repo: str, number: int, token: str, api=_api) -> str:
    sha = str(json.loads(api(f"/repos/{repo}/pulls/{number}", token)).get("head", {}).get("sha", ""))
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise HeadMoved("the pull request's head commit could not be read")
    return sha


def fetch_pr(repo: str, number: int, token: str, work: Path, api=_api) -> list[dict]:
    """Every file the pull request adds or changes under translations/, written to work/files/<n>.bin (never
    under its own name: the name is data too), listed in work/files.json.  The head commit is read before and
    after; when it moved in between, HeadMoved (nothing is checked: the new commit's own run checks it).  The
    head the files belong to is written to work/head.txt: the accept step merges only that commit (Codex,
    #682)."""
    before = head_sha(repo, number, token, api)
    files = []
    page = 1
    while True:
        batch = json.loads(api(f"/repos/{repo}/pulls/{number}/files?per_page=100&page={page}", token))
        if not batch:
            break
        files += batch
        if len(batch) < 100 or page >= 30:
            break
        page += 1
    out = Path(work) / "files"
    out.mkdir(parents=True, exist_ok=True)
    listed = []
    for n, item in enumerate(files):
        name = str(item.get("filename", ""))
        if not name.startswith(FOLDER + "/"):
            # A translation pull request changes translations/ only: accepting it (the label merges it) must never
            # bring code or workflow changes along.
            listed.append({"path": "(outside translations/)", "status": "refused", "local": "",
                           "error": "this pull request also changes files outside translations/; a translation "
                                    "pull request may change only translation files"})
            continue
        entry = {"path": name, "status": str(item.get("status", "")), "local": ""}
        if entry["status"] == "renamed":
            # Codex, #1029: a rename also takes the old path away, so the staged folder (and the manifest made
            # from it) must lose it too.  The old path is data as well: it must be a translation file path.
            previous = str(item.get("previous_filename", ""))
            if not NAME_RE.match(previous):
                listed.append({"path": name, "status": "refused", "local": "",
                               # The old path is not echoed: it is pull-request text that failed the check.
                               "error": f"{name}: renamed from a file that is not a translations/vv1/ .. "
                                        "translations/vv5/<language code>.tsv file"})
                continue
            entry["previous"] = previous
        if entry["status"] != "removed" and not NAME_RE.match(name):
            entry["error"] = (f"{name}: only translations/vv1/ .. translations/vv5/<language code>.tsv files are "
                              "accepted (lowercase letters, digits and hyphens; for example translations/vv3/fr.tsv)")
        elif entry["status"] != "removed":
            sha = str(item.get("sha", ""))
            if not re.fullmatch(r"[0-9a-f]{40}", sha):
                entry["error"] = "the file's contents could not be identified"
            else:
                blob = json.loads(api(f"/repos/{repo}/git/blobs/{sha}", token))
                size = int(blob.get("size", 0) or 0)
                if size > MAX_BYTES:
                    entry["error"] = f"larger than {MAX_BYTES // (1024 * 1024)} MB"
                else:
                    data = base64.b64decode(blob.get("content", "") or "")
                    local = out / f"{n}.bin"
                    local.write_bytes(data)
                    entry["local"] = str(local)
        listed.append(entry)
    if head_sha(repo, number, token, api) != before:
        raise HeadMoved("the pull request got a new commit while its files were being read; that commit's own "
                        "run checks it")
    (Path(work) / "files.json").write_text(json.dumps(listed, indent=1), encoding="utf-8")
    (Path(work) / "head.txt").write_text(before, encoding="utf-8")
    return listed


def _listed(work: Path) -> list[dict]:
    return json.loads((Path(work) / "files.json").read_text(encoding="utf-8"))


def _data(entry: dict) -> bytes | None:
    return Path(entry["local"]).read_bytes() if entry.get("local") else None


def stage(entries: list[dict], root: Path = ROOT) -> list[str]:
    """The fetched files written into the checkout at `root`, each at its own translations/vv<N>/<name>.tsv path
    (a removed one deleted), so `record` sees the folder as it will be after the merge.  Only paths matching
    NAME_RE are ever written; anything else (or an entry with an error) refuses the whole stage (ValueError)
    before a file is touched.  The files stay data: they are copied as bytes, never run."""
    plan = []
    for entry in entries:
        relative = str(entry.get("path", ""))
        if entry.get("error") or not NAME_RE.match(relative):
            raise ValueError(f"{relative or '(no path)'}: not a checked translation file; nothing was staged")
        data = None if entry.get("status") == "removed" else _data(entry)
        if data is None and entry.get("status") != "removed":
            raise ValueError(f"{relative}: its contents were not fetched; nothing was staged")
        previous = entry.get("previous")
        if previous is not None:
            # A renamed file: its old path is deleted, as the merge will (Codex, #1029).
            if not NAME_RE.match(str(previous)):
                raise ValueError(f"{relative}: renamed from {previous}, not a translation file; nothing was staged")
            plan.append((str(previous), None))
        plan.append((relative, data))
    for relative, data in plan:
        target = Path(root) / relative
        if data is None:
            if target.is_file():
                target.unlink()
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    return [relative for relative, _data_ in plan]


# ---- scan ---------------------------------------------------------------------------------------------------------

def scan(entries: list[dict], scanner=vt_scan.scan_bytes) -> tuple[bool, str, dict]:
    """(every file clean, the comment, {path: verdict dict})."""
    results, problems, verdicts = [], [], {}
    for entry in entries:
        if entry.get("status") == "removed":
            continue
        data = _data(entry)
        shape = [entry["error"]] if entry.get("error") else check_shape(entry["path"], data)
        if shape:
            problems += shape
            verdicts[entry["path"]] = {"status": "refused", "detail": "; ".join(shape)}
            continue
        if data is None:
            continue
        verdict = scanner(data, Path(entry["path"]).name)
        results.append((entry["path"], verdict))
        verdicts[entry["path"]] = verdict.as_dict()
    text = []
    if problems:
        text += ["### Refused before scanning", ""] + [f"- {validator.mask_emails(p)}" for p in problems] + [""]
    if results:
        text.append(vt_scan.markdown(results))
    if not results and not problems:
        text.append("No translation file to scan.\n")
    ok = not problems and all(v.clean for _p, v in results)
    return ok, "\n".join(text), verdicts


# ---- validate -------------------------------------------------------------------------------------------------------

def validate(entries: list[dict], work: Path) -> tuple[bool, str]:
    ok = True
    parts = ["### Translation check", ""]
    for entry in entries:
        if entry.get("status") == "removed":
            continue
        number = game_of(entry["path"])
        if number is None or not entry.get("local"):
            ok = False
            parts.append(f"- `{entry['path']}`: not a translation file")
            continue
        result = validator.check_file(Path(entry["local"]), game=vtr.TITLES[number])
        if result.tf is not None and not vtr.CODE_RE.match(result.tf.code or ""):
            result.refuse("the @code row must be a language code such as fr or pt-BR")
        if result.tf is not None and result.tf.code and \
                not Path(entry["path"]).stem.startswith(result.tf.code.lower()):
            result.refuse(f"the file name must start with its @code ({result.tf.code})")
        result.accepted = not result.reasons
        ok = ok and result.accepted
        parts.append(validator.markdown(result, entry["path"]))
    return ok, validator.mask_emails("\n".join(parts)) + "\n"


# ---- record: the manifest on the default branch --------------------------------------------------------------------

def _last_change(relative: str, root: Path) -> str:
    """The date of the last commit that changed `relative`; "" when the file in the checkout is not committed
    as it is (an accept run's checked file, written but never committed: record dates it by the scan)."""
    try:
        pending = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all", "--", relative],
                                 cwd=root, capture_output=True, text=True, check=True, timeout=60).stdout.strip()
        if pending:
            return ""
        out = subprocess.run(["git", "log", "-1", "--format=%cI", "--", relative], cwd=root, capture_output=True,
                             text=True, check=True, timeout=60).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        out = ""
    return out


def record(root: Path = ROOT, scanner=vt_scan.scan_bytes, now=None, last_change=_last_change) -> tuple[dict, list[str]]:
    """translations/manifest.json brought up to date: (the manifest, problems).  A file already recorded clean
    with the same SHA-256 keeps its entry; every other file is scanned and validated, and recorded only when
    both pass."""
    root = Path(root)
    path = root / MANIFEST
    try:
        old = json.loads(path.read_text(encoding="utf-8")).get("files", {})
    except (OSError, ValueError, AttributeError):
        old = {}
    stamp = (now or _dt.datetime.now(_dt.timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")
    files, problems = {}, []
    for file in sorted((root / FOLDER).glob("vv[1-5]/*.tsv")):
        relative = file.relative_to(root).as_posix()
        data = file.read_bytes()
        sha = hashlib.sha256(data).hexdigest()
        shape = check_shape(relative, data)
        if shape:
            problems += shape
            continue
        number = game_of(relative)
        result = validator.check_file(file, game=vtr.TITLES[number])
        if not result.accepted or result.tf is None:
            problems.append(f"{relative}: refused by the validator: " + "; ".join(result.reasons))
            continue
        key = relative[len(FOLDER) + 1:]
        previous = old.get(key, {}) if isinstance(old, dict) else {}
        kept = previous.get("sha256") == sha and previous.get("verdict") == vt_scan.CLEAN
        if kept:
            entry = dict(previous)
        else:
            verdict = scanner(data, file.name)
            if not verdict.clean:
                problems.append(f"{relative}: {verdict.status}: {verdict.detail} {'; '.join(verdict.engines)}".strip())
                continue
            entry = {"sha256": sha, "scanned": stamp, "verdict": vt_scan.CLEAN, "engines": verdict.engine_count}
        tf = result.tf
        entry.update({"game": f"vv{number}", "language": tf.language, "code": tf.code, "translator": tf.translator,
                      "test": vtr.is_test(tf)})
        # The same bytes keep the date they were first recorded with: a manifest regenerated by an accept run
        # (the file not yet committed, dated by the scan) then still matches once the file is merged.
        entry["changed"] = (entry.get("changed") if kept else "") or last_change(relative, root) or stamp
        files[key] = entry
    manifest = {
        "about": "Written by .github/workflows/translation-record.yml (scripts/translation_submissions.py record): "
                 "every translation file here that passed the VirusTotal scan and the validator. The patcher's "
                 "Download from GitHub... refuses any file whose SHA-256 is not listed clean.",
        "files": files,
    }
    text = json.dumps(manifest, indent=1, ensure_ascii=False, sort_keys=True) + "\n"
    if not path.is_file() or path.read_text(encoding="utf-8") != text:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
    return manifest, problems


# ---- the command line ----------------------------------------------------------------------------------------------

def _output(name: str, value: str) -> None:
    target = os.environ.get("GITHUB_OUTPUT")
    if target:
        with open(target, "a", encoding="utf-8") as handle:
            handle.write(f"{name}={value}\n")


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    command = argv[0] if argv else ""
    work = Path(os.environ.get("WORK", "") or ".")
    if command == "fetch-pr":
        number = os.environ.get("PR_NUMBER", "")
        repo = os.environ.get("REPO", "")
        token = os.environ.get("GH_TOKEN", "")
        if not number.isdigit() or not re.fullmatch(r"[\w.-]+/[\w.-]+", repo) or not token:
            print("PR_NUMBER, REPO and GH_TOKEN must be set", file=sys.stderr)
            return 2
        work.mkdir(parents=True, exist_ok=True)
        try:
            listed = fetch_pr(repo, int(number), token, work)
        except HeadMoved as moved:
            print(f"refused: {moved}")
            return 1
        head = (work / "head.txt").read_text(encoding="utf-8")
        expected = os.environ.get("EXPECTED_HEAD", "")
        if expected and expected != head:
            print("refused: the pull request's head is not the commit the scan checked")
            return 1
        _output("head", head)
        print(f"{len(listed)} file(s) under translations/ at {head}")
        return 0
    if command == "scan":
        ok, text, verdicts = scan(_listed(work))
        (work / "scan.md").write_text(text, encoding="utf-8")
        (work / "scan.json").write_text(json.dumps(verdicts, indent=1), encoding="utf-8")
        _output("scan", "clean" if ok else "refused")
        print("scan:", "clean" if ok else "refused")
        return 0 if ok else 1
    if command == "validate":
        ok, text = validate(_listed(work), work)
        (work / "validate.md").write_text(text, encoding="utf-8")
        _output("validate", "accepted" if ok else "refused")
        print("validate:", "accepted" if ok else "refused")
        return 0 if ok else 1
    if command == "stage":
        try:
            staged = stage(_listed(work), ROOT)
        except ValueError as refused:
            print(f"refused: {refused}")
            return 1
        print(f"{len(staged)} checked file(s) put in place for the manifest:")
        for relative in staged:
            print(f"  {relative}")
        return 0
    if command == "record":
        manifest, problems = record(ROOT)
        work.mkdir(parents=True, exist_ok=True)
        report = [f"{len(manifest['files'])} file(s) recorded clean."] + [f"- {validator.mask_emails(p)}" for p in problems]
        (work / "record.md").write_text("\n".join(report) + "\n", encoding="utf-8")
        print(report[0])
        for problem in problems:
            print(validator.mask_emails(problem))
        return 0
    print("usage: translation_submissions.py fetch-pr|scan|validate|stage|record", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
