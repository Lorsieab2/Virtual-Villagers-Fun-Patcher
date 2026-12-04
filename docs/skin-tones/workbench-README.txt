VVFP Skin Tones Workbench
=========================

One GIMP file per head and body sheet of each game, for marking by hand where each skin tone goes.
These files hold the game's own art. Keep them here; they must never be shared or shipped.

EVERY FILE OPENS READY TO PAINT EBONY: Tone 10 (Ebony) is the one tone shown, its folder is
open, its "Ebony colour (paint here)" layer is the highlighted one, and "Hair and non-skin
(vanilla)" is hidden.

THE LAYERS (top to bottom)
  Hair and non-skin (vanilla)  The original's hair, eyes, mouths and clothes. Locked. Hidden
                               (click its eye to see the hair and clothes again).
  Tone 10 - S10 Ebony ...      One folder (layer group) per skin tone, dark to light, down to
  Tone 01 - S1 Porcelain       Tone 01 - S1 Porcelain. Ebony is shown; click a folder's eye to
                               see another. Inside each folder:
      <tone> shading (locked)      The game art's own light and dark, in the tone's colours. It
                                   shows only where the colour layer under it has paint.
                                   Never paint it. (Older files: "Shading (locked) #1" etc.)
      <tone> colour (paint here)   Flat paint in the tone's colour on every pixel that is skin
                                   in that tone. THE LAYER YOU EDIT: paint = skin, erased = not.
  Skin mask                    From the first version of these files. Hidden. White = skin for
                               every tone whose colour layer you have not changed yourself.
  Game's own art               The original sheet. Locked. Shows wherever a tone has no paint.

HOW TO EDIT
  Step by step, with GIMP's tools and keys: see "How to mark skin in GIMP.txt" in this folder.
  - Open a tone's folder and click its "colour (paint here)" layer.
  - Pencil to add skin, Eraser to remove it. Any paint colour works: the Shading layer gives it
    the tone's shaded colour as you paint.
  - Each tone is separate. A change in one tone is in that tone only. To copy one tone's skin
    to the other nine in a file (save and close it in GIMP first):
        python scripts\skin_tone_sheets.py spread --game vv1 --sheet vv1_carrying
    or leave the file alone and run "import" with  --same-for-all-tones  added.
  - "Hair and non-skin (vanilla)" is hidden while you work: it lies on top and would cover skin
    you add over hair or clothes.
  - If your painting does nothing, check you didn't add a layer mask: right-click the layer >
    Delete Layer Mask.
  - Do not paint the shading layer. Do not rename, merge or delete layers or folders, and do not
    resize the picture.
  - Save as .xcf under the same name (Ctrl+S).

HOW TO GET YOUR EDITS INTO THE MOD
  Run, from the patcher's folder:
      python scripts\skin_tone_sheets.py import --game vv1      (vv1 ... vv5)
  It asks GIMP to read your .xcf files and keeps, for every tone whose colour layer you changed,
  where you painted, in
      <this folder>\<game>\edits\<sheet>\skin_NN.png        (NN = the tone's number)
  (and mask.png if you changed the Skin mask). Whatever is in "edits" wins from then on.
  Only WHERE the skin is gets kept. The colours and the shading are always made again from the
  game's own art.
  A tone you did not change is not kept, so it still follows later changes to the automatic mask.
  To drop an edit, delete its file in "edits".

TO PUT YOUR EDITS IN THE PATCHER ITSELF (so every player gets them)
      python scripts\skin_tone_sheets.py publish --game vv1 --images "<the game's Images folder>"
  It copies where you marked skin into the patcher's
      assets\skin_tones\owner_edits\<game>\<sheet>\
  as plain white marks: no colour and nothing of the game's own art goes with them. The patcher
  makes each tone from every player's own game files, on the pixels you marked.
  This is a standing step: whenever you finish a round of edits, "import" is run for the game
  and then "publish", and assets\skin_tones\owner_edits is committed. Until that is done, a
  patch (and a release) still draws the earlier marking: the patcher never reads this folder.

TO MAKE THE FILES AGAIN (safe: nothing of yours is ever replaced)
      python scripts\skin_tone_sheets.py workbench --game vv1 --images "<the game's Images folder>"
  A file you have changed is never overwritten. It is read first, exactly as "import" reads it, so its
  edits are kept in "edits", and then it is left as it is. Only files you have not touched are made
  again (with your "edits" applied). To have one of your own files made again, delete it yourself first.
  "import" is still how to bring "edits" up to date after you paint.

THE OLDER FILES
  The files as they were before 2026-11-27 (one flat layer a tone) are in each game's
  "_before overlay 2026-11-27" folder.
