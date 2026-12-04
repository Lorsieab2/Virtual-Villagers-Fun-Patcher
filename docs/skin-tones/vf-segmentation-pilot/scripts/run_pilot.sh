#!/bin/sh
# Reproduce the VF skin segmentation pilot for one game (read only; no .xcf, no GIMP, no game files).
#   sh run_pilot.sh VF2 "<workbench folder>"        (or VF1)
G="$1"
# Usage: sh run_pilot.sh <VF1|VF2> <workbench folder> [pilot output folder]
#   <workbench folder> holds <game>/layers/<sheet>/ (the game art and current mask PNGs; see ../../workbench-README.txt).
#   Set HEAVY_LOCK to a lock-file path to wait for / hold a shared lock (optional).
W="${2:?give the workbench folder}"
P="${3:-$W/$G/Segmentation pilot 2026-12-03}"
S="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$P"
if [ -n "$HEAVY_LOCK" ]; then while [ -e "$HEAVY_LOCK" ]; do sleep 30; done; fi
[ -n "$HEAVY_LOCK" ] && echo "segmentation pilot $G: diagnostics (python, read only)" > "$HEAVY_LOCK"
python "$S/measure_invariance.py" "$W/$G" "$P/00 measure_invariance.txt"
python "$S/measure_scalp.py" "$W/$G" "$P/00 measure_scalp.txt" > /dev/null
python "$S/segment.py" "$W/$G" "$P"
python "$S/age_pairs.py" "$W/$G" "$P"
# rows: the two most-disagreeing rows each way (pick_rows.py) plus the known hard rows
rows_for() { python "$S/pick_rows.py" "$P" "$1" 2 | sed -n 's/^ROWS //p'; }
for s in female_bodies00 male_bodies00 female_actions00 female_sit00 highrez_bodies_final2; do
  R=$(rows_for $s)
  case $s in female_*) R="$R,14,21,37,44";; esac
  F=""; case $s in *bodies00) F="--frames 0,4,8,12,16,20,24,28 --cross 0,20";; *) F="--cross 0";; esac
  python "$S/diagnostics.py" "$W/$G" "$P" $s --rows "$R" $F --k 3 > "$P/$s/diff check.txt"
done
for s in male_heads00 male_heads10 female_heads00 female_heads10 bigheads00 bigheads10; do
  R=$(rows_for $s)
  X="4,9"; case $s in bigheads*) X="2,5";; esac   # bigheads has 6 columns
  python "$S/diagnostics.py" "$W/$G" "$P" $s --rows "$R,13,44,46,47" --cross $X --k 3 > "$P/$s/diff check.txt"
done
if [ "$G" = "VF2" ]; then
  python "$S/diagnostics.py" "$W/$G" "$P" Holiday_female_body50 --rows 0 --frames 0,4,8,12,16,20,24,28,32,36,40,44,48,52 --k 3 > "$P/Holiday_female_body50/diff check.txt"
  python "$S/diagnostics.py" "$W/$G" "$P" Holiday_female_body50_portrait --rows 0 --k 4 > "$P/Holiday_female_body50_portrait/diff check.txt"
fi
python "$S/review_set.py" "$W/$G" "$P" > /dev/null
[ -n "$HEAVY_LOCK" ] && rm -f "$HEAVY_LOCK"
echo "done $G"
