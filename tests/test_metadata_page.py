"""The metadata tool's page: what its cards, camera menus and timeline say (fiasuite/metaview.py), and its tabs, filter and
folding (fiasuite/ui/metadata_page.py)."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from datetime import datetime, timezone
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image
from PySide6.QtWidgets import QApplication, QFrame

from fiasuite import metaview
from fiasuite.analyses.metadata import run_metadata
from fiasuite.core import ALERT, INFO, WARN, Evidence, Finding, Result
from fiasuite.metaview import Tag
from fiasuite.ui.main import MainWindow
from fiasuite.ui.metadata_page import GroupCard, MetadataPage, SettingRow, TagTable, map_link

LOG = "\n".join([
    "2026-10-22T14:35:21+02:00\tFile _PNL4161.RAF opened", "Open\tfalse", "true", "E:\\Pictures\\_PNL4161.RAF", "As: Camera Raw",
    "Without Convert to Grayscale", "Exposure 2012: -0,42", "Shadows 2012: 0", "Sharpen Amount: 40", "",
    "Select layer “Curves 1”\tWithout Make Visible", "3", "", "Modify Curves Layer", "Set current adjustment layer\tTo: curves",
    "Preset Kind: Custom", "Adjustment: curves adjustment list", "curves adjustment", "Channel: composite channel",
    "Curve: point list", "point: 0, 0", "point: 255, 249", "", "Invert", "Invert\t", "Brush Tool", "Brush Tool", "Brush Tool",
    "Exchange Swatches\t", "Hide layer “Color Fill 1”\t", "Modify Hue/Saturation Layer",
    "Set current adjustment layer\tTo: hue/saturation", "Saturation: -49", "", "Spot Healing Brush", "Spot Healing Brush",
    "2026-10-22T14:49:13+02:00\tFile E:\\Pictures\\_PNL4161-Grainlab.tif saved"])


def t(g0, g1, name, val, num=None):
    return Tag(g0, g1, name, name, val, num)


SHOT = [
    t("File", "File", "FileName", "a.jpg"),
    t("EXIF", "IFD0", "Make", "Canon"), t("EXIF", "IFD0", "Model", "Canon EOS R5"),
    t("EXIF", "ExifIFD", "ExposureTime", "1/250", "0.004"), t("EXIF", "ExifIFD", "FNumber", "5.6"),
    t("EXIF", "ExifIFD", "ISO", "400"), t("EXIF", "ExifIFD", "FocalLength", "50.0 mm", "50"),
    t("EXIF", "ExifIFD", "ExposureProgram", "Aperture-priority AE"), t("EXIF", "ExifIFD", "ExposureCompensation", "-1/3"),
    t("EXIF", "ExifIFD", "DateTimeOriginal", "2026:10:22 14:35:16"), t("EXIF", "ExifIFD", "OffsetTimeOriginal", "+02:00"),
    t("MakerNotes", "Canon", "PictureStyle", "Fine Detail"), t("MakerNotes", "Canon", "FocusMode", "AI Servo AF"),
    t("MakerNotes", "Canon", "MysterySetting", "On"), t("MakerNotes", "Canon", "SensorWidth", "8352"),
]


def test_photoshop_log_keeps_the_edits_between_open_and_save():
    opened, saved = metaview.photoshop_log(LOG)
    assert opened.what == "File _PNL4161.RAF opened" and ("Exposure 2012", "-0,42") in opened.settings
    assert saved.steps == [("Modify Curves Layer", 1, ["curve 0, 0 → 255, 249"]), ("Invert", 1, []), ("Brush Tool", 3, []),
                        ("Modify Hue/Saturation Layer", 1, ["Saturation -49"]), ("Spot Healing Brush", 2, [])]


def test_times():
    utc = lambda *a: datetime(*a, tzinfo=timezone.utc)
    assert metaview.parse_time("2026:10:22 14:35:16+02:00") == utc(2026, 10, 22, 12, 35, 16)
    assert metaview.parse_time("2012:01:13 17:19:46", "+01:00") == utc(2012, 1, 13, 16, 19, 46)
    assert metaview.parse_time("nonsense") is None and metaview.parse_time("0000:00:00 00:00:00") is None
    assert metaview.gap(20) == "moments later" and metaview.gap(14 * 60) == "14 min later" and metaview.gap(3600) == "1 hour later"
    assert metaview.gap(35 * 3600) == "35 hours later" and metaview.gap(12 * 365.25 * 86400) == "12 years later"
    ago = lambda iso: metaview.ago(iso, utc(2026, 12, 28, 12))
    assert ago("2024-09-20T12:00:00+00:00") == "2 years 3 months ago" and ago("2026-12-28T13:30:00+00:00") == "in 1 hour"


def test_shutter():
    assert [metaview.shutter(x) for x in (1 / 250, 0.5, 0.8, 1.3, 30)] == ["1/250 s", "1/2 s", "0.8 s", "1.3 s", "30 s"]


def test_page_tag_leaves_out_repeats_and_the_examiners_own_disk():
    item = {"desc": "Note", "val": "a"}
    assert metaview.page_tag("XMP", "XMP-a", "Note", False, item) == Tag("XMP", "XMP-a", "Note", "Note", "a")
    assert metaview.page_tag("XMP", "XMP-a", "Note", True, item) is None
    assert metaview.page_tag("JUMBF", "JUMBF", "Note", True, item)          # a file can hold several signed records
    assert metaview.page_tag("File", "System", "FileUserID", False, item) is None
    assert metaview.page_tag("ExifTool", "ExifTool", "Now", False, item) is None
    preview = metaview.page_tag("EXIF", "IFD1", "ThumbnailImage", False, {"val": "(Binary data 12345 bytes, use -b option to extract)"})
    assert preview.val == "(binary data, 12,345 bytes)" and preview.binary == 12345


def test_format_names():
    assert metaview.nice_formats("converted from image/x-fuji-raw to image/tiff") == "converted from Fujifilm RAW to TIFF"
    assert metaview.nice_formats("from image/tiff to application/vnd.adobe.photoshop") == "from TIFF to PSD"


def test_camera_follows_the_brand_menus():
    cam = metaview.camera(SHOT)
    assert cam.brand == "canon" and cam.maker_notes
    assert (cam.mode, cam.shutter, cam.aperture, cam.ev, cam.iso) == ("Av", "1/250", "5.6", "-1/3", "400")
    assert ("Picture Style", "Fine Detail") in cam.chips
    sections = {x.id: x.rows for x in cam.sections}
    assert sections["af"][0][:2] == ("AF operation", "AI Servo AF")
    assert [tag for _, _, tag in sections["other"]] == ["Canon:MysterySetting"]          # sensor geometry is no setting
    other = [t("EXIF", "IFD0", "Make", "Hasselblad") if x.name == "Make" else x for x in SHOT]
    assert metaview.camera(other).brand == "other"


def test_develop_changes_leaves_out_defaults():
    crs = lambda name, val: t("XMP", "XMP-crs", name, val)
    tags = [crs("Version", "16.5"), crs("WhiteBalance", "As Shot"), crs("Tint", "+4"), crs("Exposure2012", "+0.95"),
            crs("Contrast2012", "0"), crs("Sharpness", "40"), crs("ToneCurvePV2012", "0, 0, 255, 255"), crs("HasCrop", "True")]
    assert [x.name for x in metaview.develop_changes(tags)] == ["Exposure2012", "HasCrop"]


def test_summary_and_pills():
    assert metaview.pills(SHOT) == ["1/250 s", "f/5.6", "ISO 400", "50 mm"]
    cards = metaview.summary(SHOT, now=datetime(2026, 12, 28, tzinfo=timezone.utc))
    assert cards["Capture"][0].value == "Canon EOS R5"
    assert cards["Time"][0].value == "22 Oct 2026, 14:35:16" and "+02:00" in cards["Time"][0].extra
    assert not cards["Place"] and not cards["Description"]


def test_timeline_puts_capture_before_the_saves():
    history = [{"Action": "saved", "When": "2026:10:22 14:49:13+02:00", "SoftwareAgent": "Adobe Photoshop 27.8 (Windows)"}]
    events = metaview.timeline(SHOT, history)
    kinds = [e.kind for e in events]
    assert kinds.index("capture") < kinds.index("saved")
    assert "Photoshop" in next(e for e in events if e.kind == "saved").software


def test_timeline_shows_what_camera_raw_did_on_opening():
    events = metaview.timeline([*SHOT, t("XMP", "XMP-photoshop", "History", LOG)], [])
    opened = next(e for e in events if e.kind == "opened")
    assert opened.adjust == [("Exposure 2012", "-0,42")]         # 40 is Camera Raw's own sharpening


def test_flags_collect_the_findings_of_every_tool_once():
    tags = [*SHOT, t("EXIF", "IFD0", "Software", "Adobe Photoshop 27.8 (Windows)")]
    results = {"metadata": Result(findings=[Finding(WARN, "Image editor in software trail"), Finding(INFO, "Fine")]),
               "jpeg": Result(findings=[Finding(INFO, "Standard tables"), Finding(INFO, "Progressive JPEG", "detail")]),
               "thumbnail": Result(findings=[Finding(ALERT, "Thumbnail shows different content")])}
    flags = metaview.flags(tags, results)
    assert [(title, [f.title for f in items]) for title, items in flags.sections] == [
        ("Metadata", ["Edited."]), ("JPEG structure", ["Progressive JPEG"]),
        ("Embedded thumbnail", ["Thumbnail shows different content"])]
    assert flags.marks == {("IFD0", "Software", "Adobe Photoshop 27.8 (Windows)"): WARN}
    assert "Fine" not in [f.title for f in flags.other]


@pytest.mark.parametrize("modified, title, notice", [
    ("2026:10:23 14:35:16", "Modified after capture", "Changed after capture."),
    ("2025:10:22 14:35:16", "Modification date before capture", "Dates disagree."),
    ("2026:10:22 14:35:16", None, None)])
def test_date_rule_says_which_way_round(tmp_path, modified, title, notice):
    exif = Image.Exif()
    exif[306] = modified                                                    # ModifyDate
    exif.get_ifd(34665)[36867] = "2026:10:22 14:35:16"                      # DateTimeOriginal
    Image.new("RGB", (40, 30)).save(tmp_path / "a.jpg", exif=exif)
    ev = Evidence(tmp_path / "a.jpg")
    res = run_metadata(ev)
    assert [f.title for f in res.findings if "capture" in f.title] == ([title] if title else [])
    said = [f.title for _, items in metaview.flags(ev.cache["meta_tags"], {"metadata": res}).sections for f in items]
    assert title not in said and (notice is None or notice in said)         # the page says it once


def test_map_link_needs_coordinates():
    assert map_link(SHOT) == ""
    gps = [t("Composite", "Composite", "GPSLatitude", "52 N", "52.1"), t("Composite", "Composite", "GPSLongitude", "4 W", "-4.2")]
    assert "mlat=52.1&mlon=-4.2" in map_link(gps)


# ------------------------------------------------------------------ the page itself
@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


def evidence(tags):
    return SimpleNamespace(bgr=np.full((40, 60, 3), 90, np.uint8), cache={"meta_tags": tags})


def result():
    return Result(findings=[Finding(INFO, "Fine"), Finding(ALERT, "Editor <b>", "detail")])


@pytest.fixture()
def page(qapp):
    p = MetadataPage()
    p.resize(1200, 900)
    p.show()
    p.show_result(evidence(SHOT), {"metadata": result()})
    yield p
    p.close()


def panel(page, kind):
    return [w for i in range(page.panel.count()) if isinstance(w := page.panel.itemAt(i).widget(), kind)]


def rows(page):
    return {card.button.text(): [card.findChild(TagTable).item(r, 0).text() for r in range(card.findChild(TagTable).rowCount())]
            if card.findChild(TagTable) else None for card in panel(page, GroupCard)}


def test_all_data_shows_every_group_and_filters(page):
    assert set(rows(page)) == {"File", "EXIF", "MakerNotes"} and "15 tags in 3 groups" in page.count.text()
    page.search.setText("canon:")                          # the group name counts too
    assert set(rows(page)) == {"MakerNotes"} and "4 of 15" in page.count.text()
    page.search.setText("no such tag")
    assert rows(page) == {}


def test_folding_and_filter(page):
    assert page.closed == {"ICC_Profile"}
    page._fold({"EXIF"})
    assert rows(page)["EXIF"] is None and rows(page)["File"]
    page.search.setText("FNumber")                         # a match in a folded group is still shown
    assert rows(page) == {"EXIF": ["FNumber"]}


def test_every_tab_opens_and_stays_for_the_next_image(page):
    for tab in ("camera", "timeline", "checks", "MakerNotes"):
        page._open(tab)
        assert page.panel.count()
    assert set(rows(page)) == {"MakerNotes"}
    page.show_result(evidence(SHOT[:3]), {"metadata": result()})   # an image without that group falls back to all data
    assert set(rows(page)) == {"File", "EXIF"}
    page.show_result(evidence(SHOT), {"metadata": result()})
    assert set(rows(page)) == {"MakerNotes"}


def test_long_values_open_on_a_click(page):
    long = "x" * 5000
    page.show_result(evidence([t("XMP", "XMP-a", "Note", "one"), t("XMP", "XMP-a", "More", long)]), {"metadata": result()})
    table = page.findChildren(TagTable)[-1]
    assert [table.item(r, 0).text() for r in range(2)] == ["Note", "More"]
    assert len(table.item(1, 1).text()) < 500
    table.cellClicked.emit(1, 1)
    assert table.item(1, 1).text() == long


def test_xmp_tab_can_show_only_the_changed_develop_settings(page):
    crs = lambda name, val: t("XMP", "XMP-crs", name, val)
    page.show_result(evidence([crs("Contrast2012", "0"), crs("Exposure2012", "+0.95"), t("XMP", "XMP-dc", "Title", "a")]), {})
    page._open("XMP")
    assert rows(page)["XMP"] == ["Contrast2012", "Exposure2012", "Title"]
    page._only_changed(True)
    assert rows(page)["XMP"] == ["Exposure2012"]


def test_camera_tab_filters_its_settings(page):
    page._open("camera")
    assert len(panel(page, QFrame)[0].findChildren(SettingRow)) > 10
    page.search.setText("picture style")
    assert len(panel(page, QFrame)[0].findChildren(SettingRow)) == 1


def test_checks_follow_the_other_tools(page):
    tab = lambda: page.view_tabs.itemAt(3).widget().text()
    before = tab()
    page.show_checks({"metadata": result(), "jpeg": Result(findings=[Finding(INFO, "Progressive JPEG")])})
    assert before == "Checks  1" and tab() == "Checks  2"


def test_no_metadata_at_all(page):
    page.show_result(evidence([]), {"metadata": Result()})
    for tab in ("all", "camera", "timeline", "checks"):
        page._open(tab)


def test_only_the_metadata_tool_uses_the_page(qapp):
    window = MainWindow()
    window.ev = evidence(SHOT)
    window.results = {"metadata": result(), "ela": Result(views={"ELA": np.zeros((40, 60, 3), np.uint8)})}
    window.select_tool("metadata")
    assert window.stack.currentWidget() is window.metadata_page and window.table_host.isHidden()
    window.select_tool("ela")
    assert window.stack.currentIndex() == 1 and not window.table_host.isHidden()
    window.close()
