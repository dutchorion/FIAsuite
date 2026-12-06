"""PDQ port against hashes published with Meta's reference implementation (pdq/python/pdqhashing/tests)."""
from pathlib import Path

import cv2
import numpy as np
import pytest

from fiasuite.analyses import metadata
from fiasuite.analyses.pdq import distance, pdq_hash
from fiasuite.core import Evidence

DATA = Path(__file__).parent / "data" / "pdq"


@pytest.mark.parametrize("name, expected", [
    ("wee.jpg", "6227401f601ff4ccafcc9fad4b0d95d371a2eb7265a3285234d228ca94deeb2d"),
    ("q0746.jpg", "1049d96239e24d4dca2c55512b8bdb77425f4dbcf575a0a95555aaab5554aaaa")])
def test_matches_the_reference(name, expected):
    value, quality = pdq_hash((DATA / name).read_bytes())
    assert value == expected and quality == 100


def test_survives_recompression_and_resizing_but_not_other_pictures():
    data = (DATA / "q0746.jpg").read_bytes()                    # wee.jpg is only 42 x 34 pixels
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    copy = cv2.imencode(".jpg", cv2.resize(img, None, fx=0.6, fy=0.6), [cv2.IMWRITE_JPEG_QUALITY, 60])[1].tobytes()
    assert distance(pdq_hash(data)[0], pdq_hash(copy)[0]) < 30
    assert distance(pdq_hash(data)[0], pdq_hash((DATA / "wee.jpg").read_bytes())[0]) > 80


def test_hashes_tool_lists_pdq():
    table = dict(metadata.run_hashes(Evidence(DATA / "wee.jpg")).table)
    assert table["PDQ hash (256 bits)"].startswith("6227401f")
