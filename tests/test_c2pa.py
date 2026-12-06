"""Content Credentials as Photoshop 2027 (28.x) writes them: a generative record in this save or in an earlier one,
algorithmic enhancement, credentials kept only on a server, and the Photoshop version in the software trail.
The manifests are signed here with a throw-away test certificate, so validation reports them as untrusted."""
import datetime
import io
from pathlib import Path

import cv2
import numpy as np
import pytest

c2pa = pytest.importorskip("c2pa")
x509 = pytest.importorskip("cryptography.x509")
from cryptography.hazmat.primitives import hashes, serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import ec  # noqa: E402
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID  # noqa: E402

from fiasuite import verdict  # noqa: E402
from fiasuite.analyses import metadata  # noqa: E402
from fiasuite.core import Evidence  # noqa: E402

IPTC = "http://cv.iptc.org/newscodes/digitalsourcetype/"


@pytest.fixture(scope="module")
def pki():
    """A test CA and a signer under it; returns (signer, CA certificate as PEM)."""
    def name(cn):
        return x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, cn),
                          x509.NameAttribute(NameOID.ORGANIZATION_NAME, "FIASuite test")])
    now = datetime.datetime.now(datetime.timezone.utc)
    valid = dict(not_valid_before=now - datetime.timedelta(days=1), not_valid_after=now + datetime.timedelta(days=30))
    ca_key, key = ec.generate_private_key(ec.SECP256R1()), ec.generate_private_key(ec.SECP256R1())

    def cert(subject, public, ca, extensions):
        b = (x509.CertificateBuilder().subject_name(name(subject)).issuer_name(name("Test CA")).public_key(public)
             .serial_number(x509.random_serial_number()).not_valid_before(valid["not_valid_before"])
             .not_valid_after(valid["not_valid_after"])
             .add_extension(x509.BasicConstraints(ca=ca, path_length=None), critical=True))
        for ext, critical in extensions:
            b = b.add_extension(ext, critical=critical)
        return b.sign(ca_key, hashes.SHA256())
    root = cert("Test CA", ca_key.public_key(), True,
                [(x509.KeyUsage(False, False, False, False, False, True, True, False, False), True)])
    leaf = cert("Test signer", key.public_key(), False,
                [(x509.KeyUsage(True, False, False, False, False, False, False, False, False), True),
                 (x509.ExtendedKeyUsage([ExtendedKeyUsageOID.EMAIL_PROTECTION]), False),
                 (x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()), False),
                 (x509.SubjectKeyIdentifier.from_public_key(key.public_key()), False)])
    pem = serialization.Encoding.PEM
    chain = leaf.public_bytes(pem) + root.public_bytes(pem)
    private = key.private_bytes(pem, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    return (c2pa.Signer.from_info(c2pa.C2paSignerInfo(b"es256", chain, private, None)),
            root.public_bytes(pem).decode())


@pytest.fixture(scope="module")
def signer(pki):
    return pki[0]


@pytest.fixture(scope="module")
def photo():
    img = (np.random.default_rng(0).random((64, 64, 3)) * 255).astype(np.uint8)
    return cv2.imencode(".jpg", img)[1].tobytes()


def sign(signer, data, actions, parent=None, remote=None):
    actions = [{"action": "c2pa.created", "digitalSourceType": IPTC + "digitalCapture"}, *actions]   # c2pa-rs 0.92 rule
    b = c2pa.Builder({"claim_generator_info": [{"name": "Adobe Photoshop 28.0"}],
                      "assertions": [{"label": "c2pa.actions.v2", "data": {"actions": actions}}]})
    if parent is not None:
        b.add_ingredient({"title": "parent.jpg", "relationship": "parentOf"}, "image/jpeg", io.BytesIO(parent))
    if remote:
        b.set_no_embed()
        b.set_remote_url(remote)
    out = io.BytesIO()
    b.sign(signer, "image/jpeg", io.BytesIO(data), out)
    return out.getvalue()


def scan(tmp_path, data):
    path = Path(tmp_path) / "image.jpg"
    path.write_bytes(data)
    return metadata.run_c2pa(Evidence(path))


GENERATIVE_EDIT = {"action": "c2pa.edited", "digitalSourceType": IPTC + "compositeWithTrainedAlgorithmicMedia",
                   "softwareAgent": {"name": "Adobe Firefly"}, "description": "Generative Fill"}


def titles(res):
    return [f.title for f in res.findings]


def test_generative_edit_in_this_save(tmp_path, signer, photo):
    res = scan(tmp_path, sign(signer, photo, [GENERATIVE_EDIT]))
    assert "Signed record of generative-AI editing" in titles(res)
    assert "How to read a generative record" in titles(res)
    assert any("Generative Fill" in f.detail for f in res.findings)
    assert verdict.summarize({"c2pa": res})["ai"].score > 0.9


def test_generative_edit_in_an_earlier_save_is_still_reported(tmp_path, signer, photo):
    first = sign(signer, photo, [GENERATIVE_EDIT])
    second = sign(signer, first, [{"action": "c2pa.color_adjustments"}], parent=first)
    res = scan(tmp_path, second)
    assert "Signed record of generative-AI editing (earlier in the edit history)" in titles(res)
    assert verdict.summarize({"c2pa": res})["ai"].score > 0.9


def test_composite_synthetic_counts_as_generative(tmp_path, signer, photo):
    res = scan(tmp_path, sign(signer, photo, [{"action": "c2pa.edited", "digitalSourceType": IPTC + "compositeSynthetic"}]))
    assert "Signed record of generative-AI editing" in titles(res)


def test_algorithmic_enhancement_is_not_called_generation(tmp_path, signer, photo):
    res = scan(tmp_path, sign(signer, photo, [{"action": "c2pa.edited", "digitalSourceType": IPTC + "algorithmicallyEnhanced",
                                               "softwareAgent": {"name": "Topaz"}}]))
    assert "Signed record of algorithmic enhancement" in titles(res)
    assert "How to read a generative record" not in titles(res)
    assert verdict.summarize({"c2pa": res})["ai"].score < 0.3


def test_credentials_kept_online_are_named_but_not_fetched(tmp_path, signer, photo):
    url = "https://cai-manifests.adobe.com/manifests/test-123"
    res = scan(tmp_path, sign(signer, photo, [GENERATIVE_EDIT], remote=url))
    assert titles(res) == ["Content Credentials stored online only"]
    assert url in res.findings[0].detail


@pytest.mark.parametrize("software, expected", [("Adobe Photoshop 28.0 (Windows)", True), ("Adobe Photoshop 2027", True),
                                                ("Adobe Photoshop 27.11 (Macintosh)", False)])
def test_photoshop_2027_in_the_software_trail(tmp_path, monkeypatch, photo, software, expected):
    path = Path(tmp_path) / "image.jpg"
    path.write_bytes(photo)
    ev = Evidence(path)
    ev.cache["meta"] = {"XMP-xmp:CreatorTool": software}
    monkeypatch.setattr(metadata, "exiftool_path", lambda: path)          # any existing file: ExifTool "installed"
    assert ("Saved by Photoshop 2027 (28.x)" in titles(metadata.run_metadata(ev))) == expected


def test_generative_tool_names_in_metadata():
    assert metadata.AI_GENERATORS.search("Generative Expand")
    assert metadata.AI_GENERATORS.search("applied Firefly Upscaler 2")
    assert not metadata.AI_GENERATORS.search("generative grammar")


def test_changed_pixels_fail_validation(tmp_path, signer, photo):
    signed = bytearray(sign(signer, photo, [GENERATIVE_EDIT]))
    signed[-200] ^= 0xFF                                  # a byte of the compressed image data, after the manifest
    res = scan(tmp_path, bytes(signed))
    assert "Content Credentials fail validation" in titles(res), titles(res)


def test_signer_without_a_trust_list(tmp_path, signer, photo):
    res = scan(tmp_path, sign(signer, photo, []))
    assert "Signer not on a C2PA trust list" in titles(res)
    assert dict(res.table)["Trust list"] == "none"


@pytest.mark.parametrize("trust, title", [("official", "Signer on the official C2PA trust list"),
                                          ("interim", "Signer on the frozen interim trust list")])
def test_trust_list_is_named(tmp_path, monkeypatch, pki, photo, trust, title):
    signer, ca = pki
    real = metadata._trust_settings
    monkeypatch.setattr(metadata, "_trust_settings",                  # the test CA stands in for a listed root
                        lambda kind: {**real(kind), "trust_anchors": real(kind)["trust_anchors"] + "\n" + ca}
                        if kind == trust else real(kind))
    res = scan(tmp_path, sign(signer, photo, []))
    assert title in titles(res)
    assert "Signer not on a C2PA trust list" not in titles(res)


def test_bundled_trust_lists_are_certificates():
    for name in ("C2PA-TRUST-LIST.pem", "C2PA-TSA-TRUST-LIST.pem", "interim-anchors.pem", "interim-allowed.pem"):
        certs = x509.load_pem_x509_certificates((metadata.TRUST_DIR / name).read_bytes())
        assert len(certs) > 10, name


def test_generative_ingredient_without_credentials(tmp_path, monkeypatch, photo):
    # C2PA 2.4 field; c2pa-rs 0.92 can neither write nor surface it yet, so the store is given as the SDK would read it
    store = {"active_manifest": "m", "validation_status": [], "manifests": {"m": {
        "claim_generator_info": [{"name": "Editor"}], "signature_info": {"issuer": "Test"}, "assertions": [],
        "ingredients": [{"title": "sky.png", "relationship": "componentOf",
                         "digitalSourceType": IPTC + "trainedAlgorithmicMedia"}]}}}
    monkeypatch.setattr(metadata, "_read_c2pa", lambda *a: store)
    res = scan(tmp_path, photo)
    assert "Ingredient declared as generative AI" in titles(res), titles(res)
    assert "How to read a generative record" in titles(res)


def test_ai_disclosure_assertion_is_shown(tmp_path, signer, photo):
    b = c2pa.Builder({"claim_generator_info": [{"name": "Editor"}], "assertions": [
        {"label": "c2pa.actions.v2", "data": {"actions": [{"action": "c2pa.created",
                                                             "digitalSourceType": IPTC + "digitalCapture"}]}},
        {"label": "c2pa.ai-disclosure", "data": {"level": "minor"}}]})
    out = io.BytesIO()
    b.sign(signer, "image/jpeg", io.BytesIO(photo), out)
    res = scan(tmp_path, out.getvalue())
    assert "AI disclosure assertion" in titles(res), titles(res)


def test_google_or_openai_generator_points_to_synthid(tmp_path, monkeypatch, photo):
    store = {"active_manifest": "m", "validation_status": [], "manifests": {"m": {
        "claim_generator_info": [{"name": "Google Gemini"}], "signature_info": {"issuer": "Google LLC"}, "assertions": []}}}
    monkeypatch.setattr(metadata, "_read_c2pa", lambda *a: store)
    assert "Generator also watermarks with SynthID" in titles(scan(tmp_path, photo))
