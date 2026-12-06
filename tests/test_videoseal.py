"""Video Seal: marks made with Meta's reference embedder are found and known payloads named; unmarked images are not
reported."""
from pathlib import Path

import numpy as np
import pytest

from fiasuite import verdict
from fiasuite.analyses import ai, videoseal
from fiasuite.core import Evidence
from tests import synth

DATA = Path(__file__).parent / "data" / "videoseal"
needs_extractor = pytest.mark.skipif(not videoseal.extractors(), reason="Video Seal extractor not installed")


@pytest.fixture(autouse=True)
def cpu_only(monkeypatch):
    monkeypatch.setattr(ai, "use_gpu", lambda: False)


def test_repetition_layouts():
    rng = np.random.default_rng(1)
    ident = rng.integers(0, 2, 61).astype(bool)
    bits = np.concatenate([np.tile(ident, 4), rng.integers(0, 2, 12).astype(bool)])
    bits[[3, 70, 200]] ^= True                                          # a few read errors are tolerated
    found = videoseal.repetition(bits)
    assert found and found[0] == f"{int(''.join('1' if b else '0' for b in ident), 2):016x}" and "61-bit" in found[1]
    five = np.concatenate([np.tile(rng.integers(0, 2, 51).astype(bool), 5), [False]])
    assert "51-bit" in videoseal.repetition(five)[1]
    assert all(videoseal.repetition(rng.integers(0, 2, 256).astype(bool)) is None for _ in range(200))


def test_jeevo_constant_is_the_published_hash():
    assert np.packbits(videoseal.KNOWN[0][0]).tobytes().hex().startswith("9df9e848")


@needs_extractor
def test_jeevo_mark_is_named_and_counts_as_ai():
    res = videoseal.detect(Evidence(str(DATA / "jeevo.jpg")))
    assert res.findings[0].title == "Video Seal watermark of an AI image generator (Jeevo)"
    assert res.metrics["videoseal"] >= videoseal.MIN_STRENGTH
    assert verdict.summarize({"videoseal": res})["ai"].score > 0.9


@needs_extractor
def test_unknown_payload_is_shown():
    res = videoseal.detect(Evidence(str(DATA / "other.jpg")))
    assert res.findings[0].title == "Video Seal watermark found"
    assert dict(res.table)["Video Seal 1.0 extractor: payload"].startswith("fe1948a7")
    assert verdict.summarize({"videoseal": res})["ai"].tools_run == 0


@needs_extractor
def test_repeated_identifier_is_recognised():
    res = videoseal.detect(Evidence(str(DATA / "repeat61.jpg")))
    assert "61-bit identifier" in dict(res.table)["Video Seal 1.0 extractor: layout"]


@needs_extractor
def test_unmarked_images_are_not_reported(tmp_path):
    images = [DATA / "clean.jpg"] + sorted((Path(videoseal.__file__).parents[1] / "guide_examples").glob("*.jpg"))
    for seed in range(6):
        images.append(synth.save(tmp_path / f"s{seed}.jpg", synth.camera(synth.scene(384, 512, seed=seed), seed=seed), 90))
    for path in images:
        res = videoseal.detect(Evidence(str(path)))
        assert res.findings[0].title == "No Video Seal watermark", path.name


@pytest.mark.skipif(not any(e["id"] == "pixelseal" for e in videoseal.extractors()), reason="PixelSeal not installed")
def test_pixelseal_mark_is_read_by_its_own_extractor():
    res = videoseal.detect(Evidence(str(DATA / "pixelseal.jpg")))
    assert [f.title for f in res.findings] == ["PixelSeal watermark found"]
    assert dict(res.table)["PixelSeal extractor: payload"].startswith("2e1af969")
    assert res.metrics["videoseal"] < videoseal.MIN_STRENGTH                # Video Seal 1.0 does not read it
