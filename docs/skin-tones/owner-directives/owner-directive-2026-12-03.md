# The owner's skin-tone directives, 2026-12-03

## Directive 3 (sent later the same day): LDW original sprite assets and the old heads
- **The assets are related, not independent.** Heads, old heads, bodies00..12 and actions00..02 for both sexes. Find any others automatically. Check the real geometry, layout, pose and direction; names alone prove nothing.
- **Old heads** (female_heads_old, heads10 and the like) are NOT just grey-haired copies of the young ones.
  - Possible age changes: balding, receding or thinner hair, a different hairstyle or volume, newly exposed scalp, wrinkles, changed face contours, brows or facial hair, and age-related skin shading. All of these MUST be preserved.
  - For each young/old pair, first decide what kind of match it is: the same geometry with different hair colour; mostly the same with local age changes; altered hair; an altered face; or a mix.
  - Comparing the two is supporting evidence only. Never assume a changed pixel is hair, an unchanged pixel is skin, or that a young mask equals the old one.
  - Classify transitions as candidates to verify: hair→hair (colour change), hair→skin (balding or receding), skin→skin (shading or wrinkles), skin→hair, hair→transparent, accessory, facial detail.
  - **Segment each age on its own.** Bald scalp IS skin and gets the tone. Remaining hair, grey or white, stays untouched. Wrinkles stay visible. Never make an elder look younger or restore lost hair. Old heads must match their bodies in tone.
- **Cross-outfit body consensus.** For each pose, build an atlas from every outfit (per-pixel RGB and perceptual variance, recurring skin colours, shading patterns, connected regions). Easy, high-contrast outfits inform the hard ones. But the atlas is NOT the mask: decide per outfit what is actually exposed. Majority vote alone is never the final classifier.
- **Learn the renderer's skin material** from unambiguous samples (mid-forearm, shoulders, bare legs and feet, cheeks, foreheads, necks) across highlights, midtones, shadows and deep shadows, including its path through OKLab as the light changes. Never use it without anatomy: gold garments, blond hair and beige dresses overlap it.
- **Search the game files for original material information** first: masks, separate layers, palettes, colourisation maps, textures, metadata, alternate pigmentation, unused assets. Prefer authoritative information if it exists, but don't assume it exists, and beware dead code and unused assets.
- **An atlas per family:** face, ears, neck, shoulders, arms, hands, torso, thighs, lower legs, feet, hair, facial details, clothing, accessories, footwear, boundaries, transparency. Never force one universal mask onto geometry that doesn't match.
- **A hybrid pipeline,** deterministic first: cross-age, cross-outfit and cross-frame comparison, reference masks, registration, local colour, components, region growing, edge-aware methods, graph cut. If needed, a small model trained on correctly annotated LDW sprites. Benchmark real accuracy.
- **See the sprites:** 8x/16x/32x crops, contact sheets (original, alternate outfits and hairstyles, young/old, difference maps, the skin/hair/clothing masks, uncertain pixels, recolour), and coordinate grids. Combine looking with the real pixel arrays.
- **Hard cases first:**
  - Hair: blond next to light skin; grey or white next to highlights; brown next to skin shadows.
  - Small details: flowers, headbands, small eyes, brows, mouths.
  - Clothes: beige or olive-brown, yellow or gold, white with highlights, orange or red patterns, multicoloured, one bare shoulder, partly covered limbs.
  - Poses: hands over clothes, feet under dresses, rear and side heads, sitting and other non-walking poses.
- **Uncertainty:** keep four classes, confirmed skin / confirmed non-skin / mixed / uncertain. Resolve with more corresponding sprites first. Then a consolidated review sheet, where the owner corrects a FEW representative masks and those corrections spread only where correspondence is proven.
- **GIMP review files** with separate layers: the original, skin, hair, clothing, protected facial details, the uncertainty overlay, and the recolour preview.
- **Recolour:** consistent across heads, bodies and actions. Never dirty, orange, grey or uniformly black when dark; never bleached when light.
- **Validate everything.** A pixel-diff proves the changes stayed inside the mask; it does NOT prove the mask was right. Validate mask accuracy and recolour accuracy separately. Use animated cycles.
- **Never repeat a failed method;** acknowledge the limits and ask for targeted annotation.
- **Deliverables:** a pipeline, a correspondence database, an atlas, masks (skin, protected, uncertainty), GIMP review files, recoloured assets, comparisons, animations, diff reports, the method, the limitations.
- "DO NOT TREAT THESE AS UNRELATED IMAGES. DO NOT TREAT SKIN AS A GLOBAL RGB RANGE. EXPLOIT THE RELATIONSHIPS BETWEEN THE ORIGINAL GAME ASSETS."

The owner pasted two directives twice and said "listen to me". This file keeps every section and rule in the owner's own terms. The rules in it override any earlier skin-mask method.

## Directive 1: Sprite skin-tone repainting

**Core principle.** Separate skin, hair, clothing, eyes, accessories, outlines, shadows and background semantically, the way a human does. Don't treat the sprite as collections of similar RGB colours.
- Never assume a pixel of some colour is skin.
- Never recolour a pixel because it resembles skin.
- Identify skin by position, shape, surrounding pixels and its relationship to the character: face, neck, ears, arms, hands, legs, feet, and exposed torso.
- Hair, clothing, eyes, accessories and held objects are NOT skin.

**Mask first, recolour second.**
- A continuous region inside the face beneath the hairline is probably skin.
- An arm emerging from a sleeve is probably skin, and so is a hand at the end of an arm.
- A similarly coloured pixel inside a shirt, hairstyle, shoe, object or accessory is NOT automatically skin.

**Hair and skin boundaries.** Hair can be brown, tan, blond, reddish, black, grey or skin-adjacent. Use the hairstyle's shape and its location around and on top of the head. Preserve eyebrows, eyelashes, eyes, mouth details, facial outlines, the hairline, and beards or moustaches.

**Preserve the original art.** No flat colour. Highlights, midtones, shadows and deep shadows keep their order (highlight > midtone > shadow > deep shadow), and anti-aliasing, contours and lighting survive.

**Do not alter non-skin pixels.** Outside the verified mask, every pixel stays identical except where skin-edge anti-aliasing absolutely needs it. That covers hair, clothes, shoes, jewellery, accessories, eyes, mouth, props, outlines, transparency, dimensions and position.

**Anti-aliased edges.** Decide whether each edge pixel belongs to the skin edge. Never recolour globally by similar colour.

**Frames.** Find the skin in every frame on its own. Never assume the same pixel coordinates mean the same body part unless they truly correspond. The skin tone stays consistent across the whole animation.

**Workflow, in this order:**
1. Inspect the sprite.
2. Identify the character and its anatomical regions.
3. Identify the obvious skin.
4. Identify everything to exclude.
5. Build a skin-only mask.
6. Inspect the mask for errors.
7. Pay special attention to hair/face boundaries and hands near objects.
8. Recolour only once the mask is right.
9. Preserve the shading relationships.
10. Compare with the original.
11. Verify the non-skin is unchanged.
12. Export without changing dimensions, alignment, transparency or layout.

**Validation.** A pixel-difference map should look like exposed skin (face, neck, ears, arms, hands, legs, feet). It should not look like the whole character, the hair, the clothing, or large arbitrary regions. Investigate every change in hair, clothing, background or accessories.

**If automatic colour selection fails,** never widen RGB thresholds. Use connected regions, location in the character, surrounding pixels, anatomy, sprite structure, hand-made masks and frame-to-frame correspondence. An explicit pixel mask beats an inaccurate global colour rule.

**Critical rule: do not guess from colour alone.** Colour together with location and role decides.

**When uncertain,** stop before any destructive change. Leave the pixel unchanged and flag it for review. Never claim success without inspecting the result.

**Goal.** It should look like the original artist drew the same character with a different natural skin tone. Only the pigmentation of genuine exposed skin changes.

## Directive 2: Autonomous semantic segmentation and skin-tone repainting

**1. The source art.** Pre-rendered, low-resolution 3D-style sprites with baked lighting. They include skin-coloured and hair-coloured clothing, patterns, accessories, anti-aliasing and partial alpha. Approximate a human's understanding of anatomy, clothing, geometry and materials.

**2. Inspection.** Before processing:
- Inspect the whole sheet and work out its organisation: cells, what rows and columns mean (outfits, characters, frames, directions).
- Extract frames.
- Make nearest-neighbour previews at 4x, 8x and 16x, and inspect at native size too.
- Use several contrasting backgrounds.
- Never use AI upscaling as the source of truth. Final masks must be exactly native pixels.

**3. Multiclass segmentation.** Exposed skin, hair, facial hair, eyes and eyebrows, other facial details, clothing fabric, clothing patterns, jewellery, footwear, accessories, held objects, material outlines, mixed boundary pixels, background, and uncertain. The same RGB value does not mean the same material.

**4. Repeated body geometry across outfits (extremely important).**
- Compare the same frame across outfit rows: identical limbs, shoulders, hands, feet, neck, proportions, direction, and skin shading.
- Regions that stay consistent across outfits are evidence of anatomy. Regions that change with the outfit are clothing.
- This is evidence, not proof: shared accessories are not skin, and outfits expose different amounts of skin.
- Build an anatomical reference per pose, then decide what is exposed in each outfit.

**5. Temporal consistency across frames.** Use feature correspondence, template matching, registration, patch matching, optical flow where reliable, landmark tracking, per-pose reference masks, and consistent colour and shading across frames. Never blindly transfer masks between different poses; verify alignment and occlusion. No flicker in the final animation.

**6. Clothing vs anatomy.** Watch sleeveless garments, straps, necklines, backs, midriffs, sleeves, skirts and dresses, shorts, cuffs, sandals, bare feet, fabric over limbs, hands in front of clothes, folds that look like contours, and skin-adjacent fabrics. The distinction is exposed skin vs materials covering the body.

**7. Hair vs skin.** Check the hairstyle silhouette, hairline, forehead, temples, ears, cheeks, chin, brows, lashes, facial hair, hair over the face or neck, and strands. Compare the same face geometry across hairstyles to find the invariant face. Rear-facing heads are mostly hair.

**8. Methods.** Allowed: OpenCV, Pillow, NumPy, scikit-image, connected components, seeded region growing, constrained flood fill, graph cut, random walker, template matching, registration, texture and gradient analysis, supervised pixel classification, SAM, DINO features, U-Net, reference-mask propagation, and GIMP selections, paths, channels and masks. Benchmark them on representative sprites. Simple methods first; escalate only when they demonstrably fail. No large neural network if reference masks and correspondence do the job.

**9. Reusable reference masks.** A versioned library at native resolution, organised by game, asset type, body or head geometry, hairstyle, outfit, direction, animation and frame. Separate definite skin, definite non-skin, mixed boundary and uncertain. Reuse one mask for every tone. A manually corrected mask is authoritative.

**10. Supervised learning if needed.** Train on the game's own art using correct ground truth with hard negatives (skin-coloured clothing, hair, accessories, footwear). Evaluate on held-out outfits, hairstyles or sprite families, never on near-identical neighbouring frames. Never claim generalisation without evidence.

**11. GIMP non-destructive.** Layers: the original, a segmentation visualisation, the skin mask, an uncertainty mask, recolouring, and a final preview. Never overwrite the originals. External scripts are fine; GIMP stays for inspection and correction.

**12. Mandatory mask inspection** before recolouring:
1. The original.
2. The enlarged original.
3. The binary skin mask.
4. A multiclass map: bright green skin, purple hair, blue clothing, red facial details and protected features, orange uncertain.
5. The mask overlaid on the original.
6. The uncertainty mask.
7. A comparison across outfits and frames.

Inspect them visually. Reject any mask with unexplained clothing, hair, shoes or jewellery in it.

**13. Recolouring preserves the rendering.** OKLab or CIELAB, controlled luminance, monotonic curves, no flat colour, no constant multiply. Dark skin keeps highlights; light skin keeps shadows. No unnatural orange, red, grey or purple. Change pigmentation, not scene lighting.

**14. Mixed boundary pixels.** Estimate the skin's share and transform only that share, with fractional masks, keeping the alpha. If the share can't be estimated, flag the pixel.

**15. Pixel-difference validation for every sprite.** Dimensions, cells, positions, frame order, geometry, alpha and transparency all unchanged. Protected non-skin pixels identical: clothing, hair, accessories. Investigate every changed pixel outside the approved mask. Use lossless formats only.

**16. Animated previews,** original and recoloured. Check every direction for flicker, missed skin, hair or clothing changing colour, outlines, unrecoloured patches, halos, inconsistent hands and feet, inconsistent face vs body, and alignment.

**17. A representative pilot before bulk processing,** easy and hard together: contrasting, skin-coloured, patterned, dark and light clothing; bare shoulders; partly covered limbs; overlaps; front, side and rear; animation frames; hair and face combinations. Fix the method before going bulk. Never hide failures by showing only the easy cases.

**18. Failure accountability.** Find out why a method failed. No widening thresholds, no arbitrary tolerance tweaks, no rerunning the same flawed approach. None of these is success: the script ran, there is output, no errors, skin-coloured pixels in the mask, high confidence, one sprite looks fine, tests passed. "Successful execution is not successful artwork." If human input is needed, build a small organised review set; never ask the owner to repaint hundreds of sprites. Never silently guess, and never hide errors.

**19. Deliverables:**
- The original untouched assets.
- Native-resolution masks.
- Segmentation maps and uncertainty masks.
- GIMP working files.
- Recoloured sheets.
- Enlarged before/after comparisons.
- Difference maps.
- Animated comparisons.
- Scripts.
- A method document and a limitations document.
- A record of unresolved and manually corrected regions.

**Final.** Recognise what the art represents before modifying it. Skin is an anatomical material, not an RGB range. Hair is a material, not dark pixels. Clothing is a material, whatever its colour. The result should look like the original developer rendered it with a different natural pigmentation, not like an AI colour filter.
