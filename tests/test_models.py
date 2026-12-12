"""Neural detectors through the ONNX path. Skipped when the (unversioned) models are not installed."""
from pathlib import Path

import numpy as np
import pytest

from fiasuite.analyses import ai
from fiasuite.core import Evidence
from tests import synth

REGISTRY = {e["id"]: e for e in ai.load_registry()}
SAMPLES = sorted((ai.models_dir() / "_src" / "Community-Forensics" / "test_images").glob("*.png"))


@pytest.fixture(autouse=True)
def cpu_only(monkeypatch):
    """The tests must not depend on the settings of whoever runs them (config.json may enable the GPU)."""
    monkeypatch.setattr(ai, "use_gpu", lambda: False)


def test_gpu_is_opt_in(tmp_path, monkeypatch):
    """GPU (DirectML) inference froze a PC with integrated graphics: without a saved setting it must stay off."""
    monkeypatch.undo()                                        # look at the real function
    monkeypatch.setattr(ai, "app_dir", lambda: tmp_path)      # a fresh installation: no config.json
    assert ai.use_gpu() is False
    (tmp_path / "config.json").write_text('{"use_gpu": true}', encoding="utf-8")
    assert ai.use_gpu() is True


def test_threads_env_overrides_config(tmp_path, monkeypatch):
    """An unattended caller sets FIASUITE_THREADS; config.json is then not read at all."""
    monkeypatch.setattr(ai, "app_dir", lambda: tmp_path)
    (tmp_path / "config.json").write_text('{"threads": 3}', encoding="utf-8")
    monkeypatch.delenv("FIASUITE_THREADS", raising=False)
    assert ai.threads() == 3
    monkeypatch.setattr(ai, "app_dir", lambda: (_ for _ in ()).throw(AssertionError("config.json read")))
    monkeypatch.setenv("FIASUITE_THREADS", "5")
    assert ai.threads() == 5
    monkeypatch.setenv("FIASUITE_THREADS", "0")
    assert ai.threads() == 1
    monkeypatch.setenv("FIASUITE_THREADS", "many")
    assert ai.threads() == max(1, (ai.os.cpu_count() or 4) // 2)


def test_cpu_sessions_when_gpu_is_off():
    for entry in REGISTRY.values():
        assert ai._session(entry).get_providers() == ["CPUExecutionProvider"]


@pytest.mark.skipif("trufor" not in REGISTRY, reason="TruFor model not installed")
def test_trufor_localises_the_splice(tmp_path):
    ev = Evidence(synth.build(Path(tmp_path))["splice"])
    sess = ai._session(REGISTRY["trufor"])
    import cv2
    pad = cv2.copyMakeBorder(ev.bgr, 0, 1024 - ev.height, 0, 0, cv2.BORDER_REFLECT)
    tamper, conf, score = ai._run_trufor(sess, pad)
    ys, xs = synth.REGION
    assert score > 0.7
    assert tamper[ys, xs].mean() > 0.9 and conf[ys, xs].mean() > 0.7
    assert tamper[600:, :].mean() < 0.3               # untouched strip below the forgery


@pytest.mark.skipif("commfor" not in REGISTRY or len(SAMPLES) < 5, reason="detector or sample images not installed")
def test_community_forensics_flags_generated_samples():
    scores = [ai.classify(Evidence(p), REGISTRY["commfor"], max_tiles=1)[0] for p in SAMPLES[:5]]
    assert sum(s > 0.5 for s in scores) >= 4


# ------------------------------------------------------------------ GPU self-check (stand-in sessions, no GPU needed)

class _FakeSession:
    class _Input:
        name, type, shape = "x", "tensor(float)", ["batch", 3, 8, 8]

    def __init__(self, transform):
        self.transform = transform

    def get_inputs(self):
        return [self._Input()]

    def run(self, _names, feed):
        return [self.transform(feed["x"].mean(axis=(2, 3)))]


ENTRY = {"id": "fake", "name": "Fake", "size": 8}


def test_gpu_selfcheck_accepts_matching_results():
    cpu, gpu = _FakeSession(lambda v: v), _FakeSession(lambda v: v * 1.0001)
    assert ai.gpu_mismatch(gpu, cpu, ENTRY) is None


def test_gpu_selfcheck_rejects_wrong_results():
    import numpy as np
    cpu = _FakeSession(lambda v: v)
    assert "differ" in ai.gpu_mismatch(_FakeSession(lambda v: v * 0.2), cpu, ENTRY)
    assert "non-finite" in ai.gpu_mismatch(_FakeSession(lambda v: v * np.nan), cpu, ENTRY)


def test_gpu_selfcheck_rejects_a_crawling_gpu(monkeypatch):
    import time
    ticks = iter([0.0, 1.0, 1.0, 30.0])                      # cpu: 1 s, gpu: 29 s
    monkeypatch.setattr(time, "perf_counter", lambda: next(ticks))
    cpu, gpu = _FakeSession(lambda v: v), _FakeSession(lambda v: v)
    assert "needed 29 s" in ai.gpu_mismatch(gpu, cpu, ENTRY)


def test_gpu_selfcheck_feeds_the_batch_the_model_takes():
    """GPTTrace v7 takes exactly two images. A batch of one raised on DirectML, and the next model then crashed the
    process on the GPU."""
    class _Pairs(_FakeSession):
        class _Input:
            name, type, shape = "x", "tensor(float)", [2, 3, 8, 8]

        def run(self, names, feed):
            assert feed["x"].shape == (2, 3, 8, 8)
            return super().run(names, feed)

    assert ai.gpu_mismatch(_Pairs(lambda v: v), _Pairs(lambda v: v), ENTRY) is None


@pytest.mark.parametrize("outcome", ["differs", "raises"])
def test_a_rejected_gpu_session_is_never_released(monkeypatch, outcome):
    """Releasing a DirectML session crashed the process at the next GPU run of any other model."""
    import gc
    import weakref

    import onnxruntime as ort
    made = []

    def open_gpu(*_args, **_kwargs):
        sess = _FakeSession(lambda v: v * 0.2 if outcome == "differs" else 1 / 0)
        made.append(weakref.ref(sess))
        return sess

    cpu = _FakeSession(lambda v: v)
    monkeypatch.setattr(ai, "use_gpu", lambda: True)
    monkeypatch.setattr(ai, "_cpu_session", lambda entry: cpu)
    monkeypatch.setattr(ort, "InferenceSession", open_gpu)
    for name in ("_sessions", "gpu_problems"):
        monkeypatch.setattr(ai, name, {})
    assert ai._session(ENTRY | {"file": "fake.onnx"}) is cpu and "fake" in ai.gpu_problems
    gc.collect()
    assert made[0]() is not None


@pytest.mark.skipif("gpttrace" not in REGISTRY, reason="GPTTrace v7 not installed")
def test_gpu_selfcheck_runs_gpttrace():
    sess = ai._session(REGISTRY["gpttrace"])                  # the CPU session stands in for the GPU's
    assert ai.gpu_mismatch(sess, sess, REGISTRY["gpttrace"]) is None


@pytest.mark.skipif("gpttrace" not in REGISTRY, reason="GPTTrace v7 not installed")
def test_gpttrace_two_views_match_its_reference_preprocessing():
    """Logits from the model card's own two-view recipe (centre crop + squashed image, mean logit - offset)."""
    examples = Path(ai.__file__).parents[1] / "guide_examples"
    for name, logit in [("ai_generated.jpg", 0.882), ("ai_photo.jpg", -2.924)]:
        p, grid, _ = ai.classify(Evidence(str(examples / name)), REGISTRY["gpttrace"])
        assert abs(np.log(p / (1 - p)) - logit) < 0.01 and grid.shape == (1, 1)
