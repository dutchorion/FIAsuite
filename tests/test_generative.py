"""Generative AI: what the tags say, where a label will show (fiasuite/ailabel.py), the record Adobe keeps online
(fiasuite/analyses/generative.py) and the tool's page."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication, QLabel, QPushButton

from fiasuite import ailabel, metaview, verdict
from fiasuite.analyses import generative, metadata
from fiasuite.core import ALERT, INFO, WARN, Evidence, Result
from fiasuite.metaview import Tag
from fiasuite.ui.ailabel_page import AiLabelPage
from fiasuite.ui.main import MainWindow

from .test_c2pa import GENERATIVE_EDIT, photo, pki, sign, signer  # noqa: F401  (fixtures)

IPTC = "http://cv.iptc.org/newscodes/digitalsourcetype/"
ADOBE = "https://cai-manifests.adobe.com/manifests/urn-c2pa-00000000-test"
needs_exiftool = pytest.mark.skipif(not metadata.exiftool_path().exists(), reason="ExifTool is not installed")


def t(g0, g1, name, val):
    return Tag(g0, g1, name, name, val)


def record(name, val):
    return t("JUMBF", "CBOR", name, val)


def sig(r, sid):
    return next(s for s in r["signals"] if s["id"] == sid)


def platforms(r):
    return {p["id"]: p["verdict"] for p in r["platforms"]}


PS28 = [t("EXIF", "IFD0", "Software", "Adobe Photoshop 28.0 (Windows)")]
LOG = ("2026-12-02T18:14:22+01:00\tFile IMG_1.CR2 opened\nOpen\tfalse\ntrue\nE:\\Pictures\\IMG_1.CR2\nAs: Camera Raw\n\n"
       "2026-12-02T18:14:50+01:00\tFile D:\\photos\\one.jpg saved\nSave\tAs: JPEG\nQuality: 12\n\n"
       "Select spot healing brush\t\nSpot Healing Brush\nSpot Healing Brush\nSpot Healing Brush\n")


# ------------------------------------------------------------------ the rules

def test_no_sign_of_ai():
    r = ailabel.assess(PS28)
    assert r["verdict"] == "none" and r["evidence"]["level"] == ""
    assert "has no setting to turn the generative tools off" in sig(r, "photoshop")["value"]
    assert [g["title"] for g in r["tags"]["groups"]] == ["Software and history"]
    assert r["tags"]["absent"] == ["C2PA record", "XMP-iptcExt:DigitalSourceType", "XMP-dcterms:Provenance", "c2pa.soft-binding"]


def test_xmp_field():
    r = ailabel.assess([t("XMP", "XMP-iptcExt", "DigitalSourceType", IPTC + "trainedAlgorithmicMedia")])
    assert r["title"] == "Likely labelled as created with AI"
    assert platforms(r)["pinterest"] == platforms(r)["meta"] == "likely" and platforms(r)["linkedin"] == "unlikely"
    r = ailabel.assess([t("XMP", "XMP-iptcExt", "DigitalSourceType", IPTC + "algorithmicallyEnhanced")])
    assert r["verdict"] == "none" and sig(r, "xmp")["level"] == WARN


def test_a_generator_named_in_text():
    for tag, name in ((t("XMP", "XMP-photoshop", "Credit", "Made with Google AI"), "Made with Google AI"),
                      (t("PNG", "PNG", "Parameters", "a cat\nSteps: 30"), "Stable Diffusion")):
        r = ailabel.assess([tag])
        assert r["verdict"] == "possible" and name in sig(r, "named")["value"]
    assert ailabel.assess([t("XMP", "XMP-dc", "Description", "A firefly at dusk")])["verdict"] == "none"


def test_photoshop_log():
    r = ailabel.assess([t("XMP", "XMP-photoshop", "History", LOG)])
    assert [s["text"] for s in r["steps"]] == ["Opened IMG_1.CR2", "Saved one.jpg", "Spot Healing Brush ×3"]
    r = ailabel.assess([t("XMP", "XMP-photoshop", "History", LOG.replace("Spot Healing Brush\n", "Generative Fill\n", 1))])
    assert r["verdict"] == "possible" and sig(r, "steps")["value"] == "Generative Fill"


def test_two_records_the_files_own_comes_last():
    r = ailabel.assess([
        record("ActionsAction", "c2pa.opened, c2pa.edited"), record("ActionsSoftwareAgentName", "Generate Fill 1"),
        record("ActionsDigitalSourceType", IPTC + "compositeWithTrainedAlgorithmicMedia"),
        t("JUMBF", "JUMBF", "JUMDLabel", "com.adobe.app-enforced"), record("Claim_Generator_InfoName", "Generate_Fill_1"),
        record("ActionsAction", "c2pa.created, c2pa.cropped"), record("ActionsParametersComAdobeTool", "crop, out_painting, new"),
        record("Claim_Generator_InfoName", "Adobe Photoshop")])
    assert r["verdict"] == "likely" and sig(r, "enforced")["level"] == ALERT and sig(r, "made")["value"] == "Adobe Photoshop"
    assert [s["text"] for s in r["steps"]] == [
        "Signed record of this file: Created, Cropped; by Adobe Photoshop",
        "1 earlier record (earlier versions or placed parts): Opened, Edited by Generate_Fill_1",
        "Photoshop tools named in the record: Crop, Generative Expand", "Generative AI in the record: Generate Fill 1"]


def test_camera_raw_is_evidence_but_no_platform_reads_it():
    tags = PS28 + [t("XMP", "XMP-crs", "RetouchAreaFill_method", "firefly")]
    r = ailabel.assess(tags)
    assert r["verdict"] == "none" and r["evidence"]["title"] == "Generative AI: conclusive"
    row = r["tags"]["groups"][0]["rows"][0]
    assert row["read_by"] == [] and row["refs"] == [("XMP-crs", "RetouchAreaFill_method", "firefly")]
    other = ailabel.assess([t("XMP", "XMP-crs", "LensBlurActive", "True"), t("XMP", "XMP-crs", "RetouchAreaSpotType", "heal")])
    assert other["steps"] == [{"time": "", "level": "", "text": "Camera Raw AI tools: Lens Blur"}]


def test_untitled_png_is_a_hint_only():
    tags = [record("ActionsAction", "c2pa.created, c2pa.placed"), record("Title", "Untitled Image"), record("Format", "image/png"),
            record("Relationship", "componentOf")]
    r = ailabel.assess(tags)
    assert r["verdict"] == "credentials" and r["evidence"]["level"] == WARN and "untitled PNG" in r["steps"][-1]["text"]
    assert platforms(r)["linkedin"] == "credentials" and platforms(r)["tiktok"] == "unlikely"
    assert ailabel.assess([*tags[:1], record("Title", "logo.png"), *tags[2:]])["evidence"]["level"] == ""


def test_broken_signature():
    check = {"table": [("Signed by", "Adobe Inc."), ("Validation state", "Valid")],
             "findings": [{"title": "Content Credentials fail validation"}]}
    made = sig(ailabel.assess([record("ActionsAction", "c2pa.edited")], check), "made")
    assert made["level"] == WARN and "signed by Adobe Inc." in made["value"] and "broken" in made["value"]


# ------------------------------------------------------------------ the tool, on signed files

def write(tmp_path, data):
    path = tmp_path / "image.jpg"
    path.write_bytes(data)
    return Evidence(path)


@needs_exiftool
def test_signed_edit(tmp_path, signer, photo):  # noqa: F811
    ev = write(tmp_path, sign(signer, photo, [GENERATIVE_EDIT]))
    res = generative.run(ev)
    r = ev.cache["ailabel"]
    assert r["title"] == "Likely labelled as edited with AI" and "signed by FIASuite test" in sig(r, "made")["value"]
    assert res.findings[0].title == "Generative AI: conclusive" and res.findings[0].severity == ALERT
    assert verdict.summarize({"ailabel": res})["ai"].score > 0.9
    flags = metaview.flags(ev.cache["meta_tags"], {"ailabel": res})
    title, items = next(s for s in flags.sections if s[0] == "Generative AI")
    assert [f.title for f in items] == ["Signed AI record (C2PA)", "Tool", "Generative AI in the record: Adobe Firefly"]
    assert ALERT in [mark for (_, name, _), mark in flags.marks.items() if name == "ActionsDigitalSourceType"]


@needs_exiftool
def test_nothing_found_does_not_count_in_the_verdict(tmp_path, photo):  # noqa: F811
    res = generative.run(write(tmp_path, photo))
    assert res.score is None and all(f.severity == INFO for f in res.findings)
    assert verdict.summarize({"ailabel": res})["ai"].level == "Not analysed"


def test_without_exiftool(tmp_path, photo, monkeypatch):  # noqa: F811
    monkeypatch.setattr(metadata, "exiftool_path", lambda: tmp_path / "missing.exe")
    assert [f.title for f in generative.run(write(tmp_path, photo)).findings] == ["Not examined"]


# ------------------------------------------------------------------ the record kept online

def test_only_adobes_address_is_opened(monkeypatch):
    monkeypatch.setattr(generative.requests, "get", lambda *a, **k: pytest.fail("went online"))
    provenance = lambda url: [t("XMP", "XMP-dcterms", "Provenance", url)]
    assert generative.address(provenance(ADOBE)) == ADOBE
    for other in ("http://cai-manifests.adobe.com/manifests/urn-c2pa-1234", "https://169.254.169.254/latest/meta-data",
                  "https://cai-manifests.adobe.com.example.org/manifests/urn-c2pa-1234",
                  "https://cai-manifests.adobe.com/manifests/../../x"):
        assert generative.address(provenance(other)) is None
        with pytest.raises(ValueError):
            generative.fetch(other)


class Reply:
    def __init__(self, status=200, kind="application/c2pa", body=b"record"):
        self.status_code, self.headers, self.body = status, {"Content-Type": kind}, body

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def iter_content(self, size):
        return (self.body[i:i + size] for i in range(0, len(self.body), size))


def test_fetch_refuses_anything_but_a_record(monkeypatch):
    def answers(reply):
        monkeypatch.setattr(generative.requests, "get", lambda url, **k: k["allow_redirects"] is False and reply)
        return generative.fetch(ADOBE)
    assert answers(Reply()) == b"record"
    for reply in (Reply(status=302), Reply(kind="text/html"), Reply(body=b"x" * (generative.MAX_BYTES + 1))):
        with pytest.raises(ValueError):
            answers(reply)


@pytest.fixture()
def remote(tmp_path, signer, photo, monkeypatch):  # noqa: F811
    """A file that holds only Adobe's address, the record there, and the addresses that were asked for."""
    import io

    import c2pa
    b = c2pa.Builder({"claim_generator_info": [{"name": "Adobe Photoshop", "version": "28.0.1"}],
                      "assertions": [{"label": "c2pa.actions.v2", "data": {"actions": [
                          {"action": "c2pa.created", "digitalSourceType": IPTC + "trainedAlgorithmicMedia",
                           "description": "Created by Google Generative AI."}]}}]})
    b.set_no_embed()
    b.set_remote_url(ADOBE)
    out = io.BytesIO()
    manifest = b.sign(signer, "image/jpeg", io.BytesIO(photo), out)
    asked = []
    monkeypatch.setattr(generative, "fetch", lambda url: asked.append(url) or manifest)
    return write(tmp_path, out.getvalue()), asked


@needs_exiftool
def test_online_record_is_read_on_request_only(remote):
    ev, asked = remote
    assert generative.run(ev).findings[0].severity == WARN and asked == []
    ev.cache["ai_online_asked"] = True
    res = generative.run(ev)
    r = ev.cache["ailabel"]
    assert asked == [ADOBE] and res.findings[0].severity == ALERT
    assert r["title"] == "Possibly labelled as created with AI: the record is online"
    assert "Created by Google Generative AI." in sig(r, "remote")["value"] and "SynthID" in sig(r, "watermark")["value"]
    assert platforms(r)["verify"] == "shows" and platforms(r)["linkedin"] == "possible"
    generative.run(ev)                                     # a second scan keeps the record without asking again
    assert asked == [ADOBE] and ev.cache["ailabel"]["title"] == r["title"]


@needs_exiftool
def test_online_record_that_cannot_be_fetched(remote, monkeypatch):
    def down(url):
        raise OSError("timed out")
    monkeypatch.setattr(generative, "fetch", down)
    ev, _ = remote
    ev.cache["ai_online_asked"] = True
    generative.run(ev)
    assert "Could not fetch it: timed out" in sig(ev.cache["ailabel"], "remote")["value"]


# ------------------------------------------------------------------ the page

@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


def words(page):
    return " ".join(w.text() for w in page.widget().findChildren(QLabel) if not w.isHidden())


def buttons(page):
    return [b.text() for b in page.widget().findChildren(QPushButton) if not b.isHidden()]


def test_page(qapp):
    page = AiLabelPage()
    for width in (600, 1200, 1700):
        page.resize(width, 900)
        page.show()
        page.show_result(ailabel.assess(PS28 + [t("XMP", "XMP-crs", "RetouchAreaFill_method", "firefly")]), None, None)
        qapp.processEvents()
        assert page.widget().height() < 2600               # no empty screens under the columns
    said = words(page)
    for text in ("Generative AI: conclusive", "Instagram, Facebook, Threads", "Read by no platform", "Camera Raw used generative AI"):
        assert text in said
    assert buttons(page) == ["SynthID ↗", "Sightengine ↗"]
    remote_file = ailabel.assess([t("XMP", "XMP-dcterms", "Provenance", ADOBE)])
    page.show_result(remote_file, ADOBE, None)
    qapp.processEvents()                                   # new widgets show on the next round
    assert "Read the record from Adobe" in buttons(page)
    page.show_result(remote_file, ADOBE, {"records": []})
    qapp.processEvents()                                   # new widgets show on the next round
    assert "Try again" in buttons(page)
    page.close()


@needs_exiftool
def test_window_reads_the_online_record_on_the_button(qapp, remote):
    ev, asked = remote
    window = MainWindow()
    window.ev = ev
    window.results = {"ailabel": generative.run(ev)}
    window.select_tool("ailabel")
    assert window.stack.currentWidget() is window.ailabel_page and window.table_host.isHidden() and asked == []
    next(b for b in window.ailabel_page.findChildren(QPushButton) if b.text() == "Read the record from Adobe").click()
    window.pool.waitForDone()
    for _ in range(5):
        qapp.processEvents()
    assert asked == [ADOBE] and "the record is online" in words(window.ailabel_page)
    window.close()
