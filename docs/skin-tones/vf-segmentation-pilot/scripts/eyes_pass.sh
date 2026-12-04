#!/bin/sh
# Owner rule 2026-12-03 (eye whites beside a pupil are protected): re-segment and re-draw the head and portrait sheets.
#   sh eyes_pass.sh VF2     (or VF1)
G="$1"
# Usage: sh eyes_pass.sh <VF1|VF2> <workbench folder> [pilot output folder]
#   <workbench folder> holds <game>/layers/<sheet>/ (the game art and current mask PNGs; see ../../workbench-README.txt).
#   Set HEAVY_LOCK to a lock-file path to wait for / hold a shared lock (optional).
W="${2:?give the workbench folder}"
P="${3:-$W/$G/Segmentation pilot 2026-12-03}"
S="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$P"
if [ -n "$HEAVY_LOCK" ]; then while [ -e "$HEAVY_LOCK" ]; do sleep 20; done; fi
[ -n "$HEAVY_LOCK" ] && echo "segmentation pilot $G: eye-white pass (python, read only)" > "$HEAVY_LOCK"
H="male_heads00 male_heads10 female_heads00 female_heads10 bigheads00 bigheads10 highrez_bodies_final2"
[ "$G" = "VF2" ] && H="$H Holiday_female_body50_portrait"
python "$S/segment.py" "$W/$G" "$P" $H
for s in male_heads00 male_heads10 female_heads00 female_heads10 bigheads00 bigheads10; do
  R=$(python "$S/pick_rows.py" "$P" $s 2 | sed -n 's/^ROWS //p')
  X="4,9"; case $s in bigheads*) X="2,5";; esac
  python "$S/diagnostics.py" "$W/$G" "$P" $s --rows "$R,13,44,46,47" --cross $X --k 3 > "$P/$s/diff check.txt"
done
R=$(python "$S/pick_rows.py" "$P" highrez_bodies_final2 2 | sed -n 's/^ROWS //p')
python "$S/diagnostics.py" "$W/$G" "$P" highrez_bodies_final2 --rows "$R,14,21,37,44" --cross 0 --k 3 > "$P/highrez_bodies_final2/diff check.txt"
[ "$G" = "VF2" ] && python "$S/diagnostics.py" "$W/$G" "$P" Holiday_female_body50_portrait --rows 0 --k 4 > "$P/Holiday_female_body50_portrait/diff check.txt"
python "$S/review_set.py" "$W/$G" "$P" > /dev/null
[ -n "$HEAVY_LOCK" ] && rm -f "$HEAVY_LOCK"
echo "eyes done $G"
