# HD art models (tools branch)

This branch only holds the model files the HD art pipeline needs, so other computers can download them. It is not part of the patcher and is never merged into main.

The pipeline code is on the `feat/hd-art-pipeline-vv1` branch (`src/hd_art_pipeline/`); read `docs/wip/hd-art-pipeline.md` there for how to run it.

## Files

| File | Use | Bytes | SHA-256 |
|---|---|---|---|
| models/scale2x.onnx | 2x art | 19072763 | F5DE9EDFBC4EF273C962502CCD949E6D4E3B2A93DB2C2F9CBA5C795D19554342 |
| models/scale4x.onnx | 4x art | 21253884 | 897E13E46C2637353ABFDBDDC52D77A29F26E3FE6D280EDB380FC058A0F78F4F |
| models/noise0.onnx | 1x noise model (not used by the pipeline) | 19061417 | DEFC1C74ACDED61CF6BF4BF435611374BA6CAAAF9D012AC9EB68FAF3E4F35B1D |

Check the SHA-256 after downloading; the cache key depends on the exact model.

## Source and license

These are waifu2x "swin_unet/art" ONNX models from nunif by nagadomi (https://github.com/nagadomi/nunif), released under the MIT License. Copyright (c) nagadomi. The MIT License allows redistribution with this notice.

## Download

    git clone --single-branch -b tools/hd-art-models --depth 1 https://github.com/Lorsieab2/Virtual-Villagers-Fun-Patcher.git hd-art-models

or download each file from GitHub's web page for this branch.
