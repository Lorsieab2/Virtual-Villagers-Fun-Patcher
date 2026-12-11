"""The offline HD art pipeline (src/hd_art_pipeline): layouts, gutters, the font atlas, the cache and the listing,
with a stand-in upscaler (no model needed), plus the VV1 config's sheet table."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("scipy")
from PIL import Image  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from hd_art_pipeline import hd_art_build as hb, vv1_config  # noqa: E402


class NearestUp:
    """Stands in for the onnx model: nearest-neighbor k x, same interface."""
    calls = 0

    def run_many(self, planes, k):
        NearestUp.calls += 1
        return [np.repeat(np.repeat(p, k, 1), k, 2) for p in planes]


def _sheet(tmp, cols=3, rows=2, cw=10, ch=12):
    rng = np.random.default_rng(1)
    img = np.zeros((rows * ch, cols * cw, 4), np.uint8)
    for r in range(rows):
        for c in range(cols):
            img[r * ch + 2:(r + 1) * ch - 2, c * cw + 2:(c + 1) * cw - 2, :3] = rng.integers(0, 255, 3)
            img[r * ch + 2:(r + 1) * ch - 2, c * cw + 2:(c + 1) * cw - 2, 3] = 255
    p = tmp / "sheet.png"
    Image.fromarray(img).save(p)
    return p, img


@pytest.mark.parametrize("k", [2, 4])
def test_grid_cells_keep_their_logical_size_with_extruded_gutters(tmp_path, k):
    path, img = _sheet(tmp_path)
    tex, meta = hb.build_picture(hb.Picture("Images/sheet.png", path, "grid", 3, 2), k, NearestUp())
    g = hb.GUTTER
    assert (meta["cell_w"], meta["cell_h"], meta["gutter"]) == (10, 12, g)
    assert tex.shape[:2] == (2 * (12 * k + 2 * g), 3 * (10 * k + 2 * g))
    for r in range(2):
        for c in range(3):
            x0, y0 = c * (10 * k + 2 * g) + g, r * (12 * k + 2 * g) + g
            inner = tex[y0:y0 + 12 * k, x0:x0 + 10 * k]
            # each cell's k x k blocks average back to its 1x pixels (outline corners are rounded on purpose),
            # and its clear 1x border stays clear: nothing bled in from the neighbor cells
            down = inner.astype(float).reshape(12, k, 10, k, 4).mean(axis=(1, 3))
            src = img[r * 12:(r + 1) * 12, c * 10:(c + 1) * 10].astype(float)
            assert np.abs(down[..., 3] - src[..., 3]).mean() <= 4
            assert max(down[0, :, 3].max(), down[-1, :, 3].max(), down[:, 0, 3].max(), down[:, -1, 3].max()) <= 2
            # the gutter repeats the cell's edge texels
            assert (tex[y0 - 1, x0:x0 + 10 * k] == inner[0]).all()
            assert (tex[y0:y0 + 12 * k, x0 - 1] == inner[:, 0]).all()


def test_whole_picture_is_exactly_k_times(tmp_path):
    p = tmp_path / "w.png"
    Image.fromarray(np.full((7, 9, 4), 200, np.uint8)).save(p)
    tex, meta = hb.build_picture(hb.Picture("Images/w.png", p), 4, NearestUp())
    assert tex.shape[:2] == (28, 36) and meta["gutter"] == 0


def test_uneven_sheet_is_cut_like_the_engine(tmp_path):
    p = tmp_path / "b.png"
    Image.fromarray(np.full((5, 11, 4), 255, np.uint8)).save(p)      # 11 / 3 -> cells of 3, one column unused
    _, meta = hb.build_picture(hb.Picture("Images/b.png", p, "grid", 3, 1), 2, NearestUp())
    assert meta["cell_w"] == 3 and meta["unused_remainder"] == [2, 0]


def test_font_glyphs_keep_logical_boxes_and_advances(tmp_path):
    p = tmp_path / "f.png"
    img = np.zeros((10, 20, 4), np.uint8)
    img[1:9, 1:5] = 255
    img[1:9, 6:12] = 255
    Image.fromarray(img).save(p)
    glyphs = [(65, 0, 0, 5, 10), (66, 5, 0, 12, 10), (32, 12, 9, 14, 10)]
    tex, meta = hb.build_picture(hb.Picture("Images/f.png", p, "glyphs", glyphs=glyphs, spacing=1), 4, NearestUp())
    by = {g["code"]: g for g in meta["glyphs"]}
    for code, x0, y0, x1, y1 in glyphs:
        tx0, ty0, tx1, ty1 = by[code]["texels"]
        assert (tx1 - tx0, ty1 - ty0) == ((x1 - x0) * 4, (y1 - y0) * 4)
        assert by[code]["advance"] == x1 - x0 + 1
    boxes = [g["texels"] for g in meta["glyphs"]]
    for i, a in enumerate(boxes):           # no two glyphs (with their gutters) overlap
        for b in boxes[i + 1:]:
            assert a[2] + 2 * hb.GUTTER <= b[0] or b[2] + 2 * hb.GUTTER <= a[0] or a[3] <= b[1] or b[3] <= a[1]


def test_black_matted_detection():
    a = np.zeros((40, 40, 4), np.uint8)
    a[4:36, 4:36] = (200, 150, 100, 255)
    a[3, 4:36] = a[36, 4:36] = (100, 75, 50, 128)          # edge: color = solid color * alpha
    a[4:36, 3] = a[4:36, 36] = (100, 75, 50, 128)
    assert hb.is_black_matted(a)
    b = a.copy()
    b[3, 4:36] = b[36, 4:36] = (200, 150, 100, 128)        # edge: straight color
    b[4:36, 3] = b[4:36, 36] = (200, 150, 100, 128)
    assert not hb.is_black_matted(b)


def test_cache_reuses_art_and_listing_has_the_fields(tmp_path):
    path, _ = _sheet(tmp_path)
    pics = [hb.Picture("Images/sheet.png", path, "grid", 3, 2)]
    out, cache = tmp_path / "out", tmp_path / "cache"
    first = hb.build_game("t", pics, [2, 4], NearestUp(), out, cache, log=lambda *_: None)
    assert first[2]["made"] == 1 and first[4]["made"] == 1
    before = NearestUp.calls
    again = hb.build_game("t", pics, [4, 2], NearestUp(), out, cache, log=lambda *_: None)
    assert again[2]["reused"] == 1 and again[4]["reused"] == 1 and NearestUp.calls == before
    e = json.loads((out / "t" / "4x" / "listing.json").read_text(encoding="utf-8"))["pictures"][0]
    for key in ("file", "source_sha256", "logical_w", "logical_h", "texture_w", "texture_h", "scale", "cell_w",
                "cell_h", "gutter", "png_sha256", "model", "pipeline_version"):
        assert key in e
    assert e["model"] == "waifu2x/swin_unet/art/scale4x"


def test_vv1_sheet_table_matches_the_engine_tables():
    t = vv1_config.layout_table()
    assert t["male_heads.png"][:3] == ("grid", 7, 20)                 # 40 x 65 cells
    assert t["female_bodies00.png"][:3] == ("grid", 16, 10)
    assert t["male_actions01.png"][:3] == ("grid", 9, 10)
    assert t["ldwarialbold.png"][0] == "glyphs"
    assert t["MapX3Y3.jpg"][0] == "whole"
    assert t["MS_Button_01.png"][:3] == ("grid", 3, 1)


def test_directml_safe_model_same_numbers_on_cpu(tmp_path):
    """The DirectML rewrite (Reshape allowzero -> 0, negative Pad -> Slice) must not change any number."""
    onnx = pytest.importorskip("onnx")
    ort = pytest.importorskip("onnxruntime")
    from onnx import TensorProto, helper, numpy_helper
    pads = numpy_helper.from_array(np.array([0, 0, -2, -3, 0, 0, -1, -2], np.int64), "pads")
    shape = numpy_helper.from_array(np.array([1, -1], np.int64), "shape")
    g = helper.make_graph(
        [helper.make_node("Pad", ["x", "pads"], ["c"], mode="constant"),
         helper.make_node("Reshape", ["c", "shape"], ["y"], allowzero=1)],
        "g", [helper.make_tensor_value_info("x", TensorProto.FLOAT, [1, 3, 9, 11])],
        [helper.make_tensor_value_info("y", TensorProto.FLOAT, None)], [pads, shape])
    m = helper.make_model(g, opset_imports=[helper.make_opsetid("", 20)])
    m.ir_version = 10
    path = tmp_path / "m.onnx"
    onnx.save(m, str(path))
    x = np.random.RandomState(0).rand(1, 3, 9, 11).astype(np.float32)
    want = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"]).run(None, {"x": x})[0]
    safe = hb.directml_safe_model(path)
    rewritten = onnx.load_from_string(safe)
    assert [n.op_type for n in rewritten.graph.node] == ["Slice", "Reshape"]
    got = ort.InferenceSession(safe, providers=["CPUExecutionProvider"]).run(None, {"x": x})[0]
    assert got.shape == want.shape == (1, 3 * 6 * 6)
    assert np.array_equal(got, want)
