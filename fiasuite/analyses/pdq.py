"""PDQ, Meta's 256-bit perceptual hash (ThreatExchange, BSD licence), ported to NumPy from the reference Python
implementation (github.com/facebook/ThreatExchange, pdq/python/pdqhashing/hasher/pdq_hasher.py).

It is listed as a C2PA soft binding (com.originalpictures.pdq.1) and is the usual hash for near-duplicate matching:
two pictures of the same content differ by a few bits, unrelated pictures by about 128 of 256."""
from __future__ import annotations

import io

import numpy as np
from PIL import Image

_DCT = np.sqrt(2 / 64) * np.cos(np.pi / 2 / 64 * np.outer(np.arange(1, 17), 2 * np.arange(64) + 1))   # 16 x 64


def _box(a: np.ndarray, window: int, axis: int) -> np.ndarray:
    """The reference box filter: a centred window that shrinks at the edges, averaged over what it covers."""
    half = (window + 2) // 2
    n = a.shape[axis]
    idx = np.arange(n)
    lo, hi = np.maximum(0, idx - (window - half)), np.minimum(n - 1, idx + half - 1)
    c = np.concatenate([np.zeros_like(np.take(a, [0], axis=axis)), np.cumsum(a, axis=axis)], axis=axis)
    total = np.take(c, hi + 1, axis=axis) - np.take(c, lo, axis=axis)
    shape = [1, 1]
    shape[axis] = n
    return total / (hi - lo + 1).reshape(shape)


def pdq_hash(data: bytes) -> tuple[str, int]:
    """Hash of an encoded image: (64 hex digits as the reference prints them, quality 0-100).
    Quality below 50 means a flat or featureless picture whose hash should not be relied on."""
    img = Image.open(io.BytesIO(data))
    img.thumbnail((512, 512))                                  # as the reference does before hashing
    rgb = np.asarray(img.convert("RGB"), dtype=np.float64)
    luma = rgb @ np.array([0.299, 0.587, 0.114])
    rows, cols = luma.shape
    for _ in range(2):                                         # two passes of the Jarosz tent approximation
        luma = _box(luma, (cols + 127) // 128, axis=1)
        luma = _box(luma, (rows + 127) // 128, axis=0)
    ri = ((np.arange(64) + 0.5) * rows / 64).astype(int)
    ci = ((np.arange(64) + 0.5) * cols / 64).astype(int)
    small = luma[np.ix_(ri, ci)]
    grad = np.abs(np.trunc((small[:-1] - small[1:]) * 100 / 255)).sum() + \
        np.abs(np.trunc((small[:, :-1] - small[:, 1:]) * 100 / 255)).sum()
    quality = min(100, int(grad / 90))
    dct = _DCT @ small @ _DCT.T                                # 16 x 16 lowest frequencies, DC excluded
    bits = (dct > np.sort(dct, axis=None)[127]).ravel()        # above the (lower) median
    words = [int(sum(1 << j for j in range(16) if bits[16 * w + j])) for w in range(16)]
    return "".join(f"{words[w]:04x}" for w in range(15, -1, -1)), quality


def distance(a: str, b: str) -> int:
    """Hamming distance in bits between two hex hashes."""
    return bin(int(a, 16) ^ int(b, 16)).count("1")
