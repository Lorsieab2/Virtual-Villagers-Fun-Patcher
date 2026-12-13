# Skin re-tone of 2026-12-13: review crops

These crops are review notes only. They are not part of the patcher: `scripts/build_release.py` lists the patcher ZIP's files one by one, and `.gitattributes` export-ignores `notes/` from the source ZIP.

## audit-crops/

These crops cover every pixel that `scripts/skin_marks_audit.py` newly counted as "light left out" between the release audit of 2026-12-08 (3183be42b) and main of 2026-12-13 (081018534). They use the same game art for both dates.

- **Files:** `<game>_<sheet>_rRR_fFF.png`, 72 crops.
- **Panels:** stock | the mark of 12-08 | the mark of 12-13 | the newly counted pixel (red).
- **Montages:** `montage-977-a.png` and `montage-977-b.png` show the pixels that #977's eye pass took out, smaller.

## before-after/

There is one crop per re-toned frame (42 frames, 58 pixels), from `scripts/skin_gate_retone_2026_12_13.py`.

- **Files:** `<game>_<sheet>_rRR_fFF.png`.
- **Panels:** stock | a dark-tone preview before | after | the mark before | after. The re-toned pixels are outlined in red.
- **The dark-tone preview** is a rough brown multiply of the marked pixels. It is not the toner's own drawing, but it shows a pale speck the way the darkest tones would.
- **`montage-extra.png`:** one example tile for each kind of joined pixel added to the same spots. The tiles `vv5_BigHeads00 r23 f3 29:47` (with its neighbor `29:48`) are dark hair and were not toned.
- **`montage-white.png`:** the eye-white pixels that "white left out" now counts, because they border a re-toned pixel. They stay untoned.
