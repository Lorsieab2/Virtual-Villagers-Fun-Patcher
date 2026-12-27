# Shared translations: the maintainer's side

Players make translations in the patcher's Translations window and send them with **Share on GitHub...**.
That opens this repository's **Share a translation** issue form (`.github/ISSUE_TEMPLATE/translation.yml`)
with the title, game, language and language code already filled in. The player drags the exported `.txt`
file into the form, types the name they want to be credited as, checks the licence box and presses Submit.
A GitHub account is needed; nothing else personal is asked for. The file format is in
[translation-file-format.md](translation-file-format.md).

Translations also arrive as **pull requests** into the public folder `translations/` (one folder per game,
`translations/vv1/` .. `translations/vv5/`, one `<language code>.tsv` per language; `translations/README.md`
tells players how): anyone can use GitHub's **Add file -> Upload files** there, which opens a pull request
for people without write access. Players download from the same folder with the patcher's **Download from
GitHub...**.

Nothing is added to the repository until you say so. **Every submitted file is sent to VirusTotal** (the
owner, 2026-11-02: "PLEASE RUN EVERY SINGLE USER-SUBMITTED FILE THROUGH VIRUSTOTAL AND REJECT ANYTHING THAT IS
FLAGGED"): a file shared with the issue form before it is kept, and a pull request's files right after the
merge, before **Download from GitHub...** offers them. Anything flagged, or not scanned for any reason, is
refused or left out of the download list.

**The workflows push nothing.** The repository's branch ruleset covers every branch (creating, updating,
deleting, pull requests) and github-actions is not in its bypass list, so no workflow pushes, commits, opens
or merges a pull request. They check, comment, and keep what you need as a download on the run's page
(under **Artifacts**); you open and merge the pull requests.

## One-time setup

1. **Labels.** Create two labels in the repository (Issues -> Labels): `translation` (the form puts it on
   every submission; GitHub only applies a label that already exists) and `accept-translation` (you add it
   to an issue to accept).
2. **The VirusTotal key.** The scan needs a VirusTotal API key in the repository secret **`VT_API_KEY`**.
   Only `accept-translation.yml` and `translation-record.yml` read it; a pull request's checks never get it.
   Without it every issue submission fails with "not scanned" (never a pass), and `translation-record` leaves
   every new file out of the manifest. To add it:
   1. sign in at https://www.virustotal.com (a free account is enough; the free API allows 4 requests a
      minute, which the scan respects), open your profile menu -> **API key**, and copy the key;
   2. in this repository: Settings -> Secrets and variables -> Actions -> **New repository secret**, name
      `VT_API_KEY`, paste the key, **Add secret**.
   The key is only ever read by the scan step from its environment: it is never printed, logged, written to a
   file or put on a command line.
3. **Pull requests from forks.** GitHub may hold a first-time contributor's checks until a maintainer presses
   **Approve and run** on the pull request. That is safe to press for a translation pull request: the check
   reads only, has no secrets, and its comment is written by a separate workflow (below).

## Accepting a translation, step by step

1. Open the issue. Read the credit name (it will be public) and glance at the coverage.
2. Add the label **accept-translation**. The workflow `accept-translation`
   (`.github/workflows/accept-translation.yml`) starts; watch it under Actions if you like (about a minute).
3. **If the file passes**, the workflow:
   - sends the attached file to VirusTotal (flagged or not scanned: refused, with the engines named);
   - writes `translations/vv<N>/<code>.tsv` (from the file's `@code` row; when another translator's file of
     that language is already there, `<code>-<credit slug>.tsv`, so nobody's file is overwritten; the same
     translator's own file is updated) with `@translator` set to the credit typed in the form;
   - regenerates `translations/manifest.json` with it (`scripts/translation_submissions.py record`);
   - keeps both as the run's download **`translation-issue-<N>`** (30 days), with `pr_title.txt`,
     `pr_body.md` (crediting the translator by the typed name only, with the validation report and
     `Closes #<N>`), `commit_message.txt` and the scan report;
   - comments on the issue with the run's link, saying the file passed the checks and a maintainer will open
     the pull request from the run's download.
4. Download `translation-issue-<N>` from the run, look at the `.tsv` (one text file), and open a pull request
   adding it at the same path, with `pr_title.txt` as the title and `pr_body.md` as the description. Upload
   it unchanged (GitHub's **Add file -> Upload files** keeps its bytes; a clone with `core.autocrlf` would
   change its line endings, and so its SHA-256 in the manifest). Its own
   checks (`translation-pr.yml`, below) run on it; merge it. Merging closes the issue (`Closes #<N>`). Then
   commit the download's `translations/manifest.json` through its own pull request (below).
5. **If the file is refused**, the workflow comments on the issue with every reason (each problem names its
   line in the file), removes the `accept-translation` label, and the run shows red. Nothing is kept.
   The player can fix the file in the Translations window and send it again, or edit the issue to drag the
   fixed file into the **Translation file** box; then add the label again.

## Pull requests into translations/ (translation-pr.yml)

Every pull request that touches `translations/` runs one check, `translation-pr`
(`.github/workflows/translation-pr.yml`), in two steps:

1. **shape**: each file must be a UTF-8 `.tsv` at `translations/vv1/` .. `translations/vv5/<code>.tsv` (or
   `<code>-<credit slug>.tsv`), at most 2 MB; `README.md` and `manifest.json` cannot be changed or removed by a
   submission, and a pull request that changes anything outside `translations/` is refused.
2. **validate** (only after the shape passed): `scripts/validate_translation.py`, as below.

**There is no VirusTotal scan before the merge.** The check runs on GitHub's plain `pull_request` event, where
a pull request (from a fork too) gets a read-only token and no secrets, so it cannot read `VT_API_KEY` and
cannot comment. It keeps its result as the run's **`translation-check-result`** download, and
`translation-pr-comment` (`.github/workflows/translation-pr-comment.yml`, started when the check finishes)
posts it as one comment on the pull request, updated on every new commit. The scan happens right after the
merge (`translation-record`, below), and nothing reaches **Download from GitHub...** before it passes. To scan
a pull request's files before merging, run `fetch-pr` and then `scan` of `scripts/translation_submissions.py`
in a clone with your own key (`GH_TOKEN`, `REPO`, `PR_NUMBER`, `WORK` and `VT_API_KEY` set).

To accept: look at **Files changed**, then **merge** the pull request. The label does nothing on a pull
request: `accept-translation` acts on issues only. A pull request that changes files outside
`translations/` is not a translation pull request; its comment says so and shows no result, because its check
may have run its own changed code (see the safety rules below). Review it like any other change.

**`translations/manifest.json`** holds each clean, valid file's SHA-256, scan date, verdict, language, code and
credit. **Download from GitHub... offers only files listed clean there, and refuses a download whose SHA-256 is
not the one listed.** After merging, commit the manifest through a pull request of its own: the download
`translation-record.yml` keeps (or, for an issue, the accept run's download). `translation-pr.yml` refuses
`manifest.json` in a submission, so its check fails on that pull request by design. A file whose bytes were
recorded keeps its recorded date, so a manifest regenerated before the merge is still current after it
(unless other translations changed in between).

`translation-record.yml` runs after every merge into the default branch and pushes nothing either: it scans every
file in the folder again (VirusTotal looks each one up by its SHA-256, so a known file costs one lookup), even
one the committed manifest already lists clean, so a merged manifest can never vouch for a file by itself; it
regenerates the manifest, and **flags it as out of date** (fails) until the regenerated one is committed, keeping
it as that run's `translation-manifest` download. A file you merge that is flagged, or could not be scanned, is
left out of the manifest (the run names it), so Download from GitHub... never offers it. Delete a flagged file
before the next release: the release build collects every `.tsv` here and does not read the manifest. You can
also run `VT_API_KEY=<key> python -I scripts/translation_submissions.py record` in a full clone and commit the
result, or start the workflow by hand (Actions, translation-record, Run workflow).

Why not `pull_request_target`: it ran the check with the secret and write access on anyone's pull request, and
GitHub now refuses it on public repositories by default (every run from December 2026 on failed at startup), so
`translation-pr.yml` no longer uses `pull_request_target`. Its safety rules now:

- `translation-pr.yml` checks out only the default branch (no credentials kept), reads the submitted files as
  data through the GitHub API, blob by blob, and only decodes and parses them. Its token reads only
  (`contents`, `pull-requests`); it names no secret and has no write access. Pull request text never reaches a
  `run:` script except through environment variables. GitHub runs it as the pull request has it, so a pull
  request that also changes the workflow or the scripts could make its run say anything: nothing it does can
  write, and its result is shown only for a pull request that changes `translations/` alone.
- `translation-pr-comment.yml` runs as it is on the default branch, with `pull-requests: write` as its only write
  permission (plus reading `actions` for the download and `contents` for its own checkout). It never checks out
  or runs anything of the pull request. It downloads the result into the runner's temporary folder (not the
  checkout), and `scripts/translation_pr_comment.py` reads it as data: one small JSON file, every field checked;
  the pull request number must be one GitHub lists for the run (when it lists any; it does not for a fork), and
  that pull request's head commit, read from the API, must be the run's head commit, and its base the
  repository's default branch (otherwise nothing is commented); the comment is one of a fixed set of messages,
  and the report is shown only in a code block (cleaned, at most 20,000 characters), so it cannot mention anyone
  or add links. It reads the pull request's changed files from the API itself and shows no result for one that
  changes anything outside `translations/`.

Files whose `@language` or `@translator` starts with `(TEST)` are test files: they stay here (and can be
downloaded), and `scripts/build_release.py` keeps them out of every release. Every other accepted file ships
in the release's `translations/vv<N>/`, but only once the committed `translations/manifest.json` lists it as
clean with its SHA-256 (below).

## What the workflow checks

From the issue form:

- the issue has every section of the form exactly once (text typed into one box cannot pose as another);
- the game is one of the five Virtual Villagers titles;
- the credit is not empty, at most 80 characters, one line, and not an email address;
- the language and code are filled in and match the file's `@language` and `@code` rows;
- the licence box is checked;
- the **Translation file** box holds exactly one link, a GitHub file attachment
  (`https://github.com/user-attachments/files/...`) ending in `.txt`.

The file, with `scripts/validate_translation.py`, which runs the patcher's own validator
(`src/vv_translation_format.py`, the same code as the Translations window's **Validate**):

- at most 4 MB; UTF-8 (or UTF-16 with a byte-order mark); the header row; format version 1;
- the `@game` row is the form's game; `@language` and `@code` are present and well formed;
- **no email address anywhere** in the file: credit, `@translator`, any row, any comment. An email refuses
  the whole file ("Email addresses are never saved and are rejected from translation files.");
- every translated line: printf placeholders the same and in the same order, `{variables}` kept, gender and
  plural selects well formed, no stray `%`, no edited Key or English column. A line with an error is listed
  and simply stays English in the game, as it would in the patcher;
- **at least one translated line** must be usable;
- **refusal threshold:** when more than half of the translated lines have errors, the file is refused as
  damaged (usually a spreadsheet that broke the columns or placeholders) rather than shipped half English.

You can run the same check on your computer:

```
python scripts/validate_translation.py "Virtual Villagers - The Secret City - Français.txt" --game "Virtual Villagers - The Secret City" --credit "Ana" --markdown report.md
```

Exit code 0 means accepted, 1 refused; emails are masked in everything it prints.

## How an accepted translation ships

- `scripts/build_release.py` collects every `translations/vv<N>/*.tsv` into `TRANSLATION_FILES` and adds them
  to the release zip automatically, except `(TEST)` files (owner, 2026-11-02: "Only exclude TEST files"),
  which are left out of the release zip and the source zip; nothing to list by hand.
- The release build checks each one again (`_assert_translations_valid`: it must read, be for the game its
  folder names, and contain no email address) and stops if one fails.
- **A release ships only the files the committed `translations/manifest.json` lists as clean.** The build
  (`_assert_translations_in_manifest`) refuses any shipped `.tsv` that the manifest does not list, lists with
  a verdict other than `clean`, or lists with a SHA-256 other than the file's own, by the same rules as
  Download from GitHub... (`listed_clean` and `sha256_matches` in `src/vv_translations_github.py`), and names
  every such file. So a merged file that VirusTotal later flags, or one never recorded, cannot ship.
- **Commit the manifest before releasing.** After merging translations (or editing one by hand), commit the
  `translations/manifest.json` from `translation-record.yml`'s `translation-manifest` download (or from
  `scripts/translation_submissions.py record`) through its own pull request, wait for `translation-record.yml`
  to pass on the default branch, then build. If the build names a file the record left out (flagged, or not
  scanned), delete that file rather than editing the manifest by hand.
- After the next release every player sees it in the game's **Translations** dropdown as
  `<Language>, by <credit>`.

## Rejecting a translation

Do not add the label. Comment on the issue saying why (politely; it is public) and close it as "not
planned". Nothing reaches the repository. If you added the label by mistake, do nothing: the workflow
opened no pull request, and the run's download expires after 30 days.

## Updating a translation

A translator sends the updated file with the form like a new one. Accepting it writes the same path
(`translations/vv<N>/<code>.tsv` for the same credit), so the pull request you open from the download
**replaces** that translator's file (`pr_body.md` says so); the diff shows exactly which lines changed. If a different person sends a translation for
a language that already exists, it is added beside it as `<code>-<credit slug>.tsv`: both stay, and players
see both in Download from GitHub..., each with its credit. You can also edit the file yourself in a normal commit; the release build checks
it the same way, and its new bytes need a new manifest entry: commit the regenerated manifest before releasing.

To accept a fixed file on the same issue, add the `accept-translation` label again: a new run checks it and
keeps a new `translation-issue-<N>` download. Use the newest run's download.

## Security notes

- The workflow runs only when the `accept-translation` label is added to an issue that also has the
  `translation` label. Only people with triage access or more can add labels, so a stranger cannot start
  it. The label does nothing on a pull request.
- Its token has exactly `contents: read` and `issues: write` (comment, remove the label); the checkout keeps
  no credentials. It pushes, commits and opens nothing. Its only secrets are the workflow's own
  `GITHUB_TOKEN` and `VT_API_KEY`, which reaches only the steps that scan (preparing the file, regenerating
  the manifest), as an environment variable, and is never printed.
- The issue's text is passed to `scripts/accept_translation.py` only through an environment variable. No
  `${{ github.event.issue.* }}` appears inside a `run:` script, so nothing a player types can become shell
  code (script injection). The PR title and body are written to files by the script and kept in the
  download.
- The file is downloaded with curl over https only, from a `github.com/user-attachments/files/...` link
  only; redirects are not followed automatically: each one is checked against the allow-list
  (`objects.githubusercontent.com`) first. At most 4 MB (`--max-filesize`, then the size on disk), with a
  60-second limit. If GitHub ever moves attachments to another host, the run is refused with the host's
  name; add it to `REDIRECT_HOSTS` in `scripts/accept_translation.py` after checking it is GitHub's.
- The file is only data: it is decoded as text and parsed. Nothing in it, or in the issue, is executed,
  sourced or evaluated. The file in the download is re-written by the validator (UTF-8 with a byte-order
  mark, CRLF) and checked again after writing.
- The translator is credited only by the name they typed, never by their GitHub login (unless that is what
  they typed) and never by an email address. Text from the issue in `pr_body.md` and comments is escaped so it
  cannot @mention anyone or add links, and email-like text is masked.
- Always look at **Files changed** before merging: the issue's body is read at the moment the label is
  added, and the pull request shows exactly what will ship.
