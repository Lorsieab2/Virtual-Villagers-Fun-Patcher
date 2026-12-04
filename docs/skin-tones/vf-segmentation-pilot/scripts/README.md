# VF segmentation pilot scripts (2026-12-03)

The scripts that produced the VF1 and VF2 pilots described in `../VF1-METHOD.md`, `../VF2-METHOD.md` and the
two `PILOT-REPORT.txt` files. The same scripts serve both games.

Inputs: a skin workbench folder holding `<game>/layers/<sheet>/` with the game's art and the current mask
(`Game art (locked).png`, `Skin mask.png`; layout in `../../workbench-README.txt`). The workbench holds the games'
own art, so it is never in this repository: build it from your own copy of the games with
`scripts/skin_tone_sheets.py`.

Run (read only: no .xcf, no GIMP, no game files):

    sh run_pilot.sh VF1 "<workbench folder>" ["<output folder>"]
    sh eyes_pass.sh VF1 "<workbench folder>" ["<output folder>"]   # the owner's eye-white rule pass

The output folder defaults to `<workbench>/<game>/Segmentation pilot 2026-12-03`. Set `HEAVY_LOCK` to a file path to
wait for and hold a shared lock while running (optional).

Audits: `python audit.py make <workbench>/<game> <output> <sheet> --seed 7`, judge the picture into
`audit <sheet> - labels.json`, then `python audit.py score ...` (see the METHOD documents).

The only changes from the scripts as run on 2026-12-03: the two `.sh` runners take the workbench and output folders as
arguments and the lock as an option, instead of fixed paths of the owner's PC.
