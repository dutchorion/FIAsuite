"""What the metadata page shows, worked out from ExifTool's tag list: summary lines, tag groups, the camera's
settings arranged like its menus, the image's timeline and the flagged findings. No Qt in here.

It follows Medatata to the letter, on purpose: the same file has to read the same in both."""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

from .ailabel import ai_tags
from .camera_menus import MENUS
from .core import ALERT, INFO, WARN, Finding, Result


@dataclass
class Tag:
    g0: str                     # family 0: EXIF, MakerNotes, XMP, File, Composite ...
    g1: str                     # family 1: IFD0, ExifIFD, Canon, XMP-dc ...
    name: str
    desc: str
    val: str                    # printed value
    num: str | None = None      # raw value, where it differs from the printed one
    binary: int | None = None   # size of binary data, when the tag holds some


@dataclass
class Line:
    label: str
    value: str
    extra: str = ""


# ------------------------------------------------------------------ tags

# the examiner's file system rather than the image, and what is only asked for on behalf of the rules
SKIP_TAGS = {"Directory", "FileAccessDate", "FileInodeChangeDate", "FilePermissions", "BaseName", "FilePath", "FileAttributes",
             "FileDeviceNumber", "FileInodeNumber", "FileHardLinks", "FileUserID", "FileGroupID", "FileDeviceID", "FileBlockSize",
             "FileBlockCount", "JPEGDigest", "JPEGQualityEstimate"}
GROUP_ORDER = ["File", "EXIF", "MakerNotes", "XMP", "IPTC", "Photoshop", "ICC_Profile", "QuickTime", "JFIF", "Composite"]
GROUP_HINTS = {"File": "from the file itself", "EXIF": "camera settings", "MakerNotes": "the camera maker's own data",
               "XMP": "editing and description", "IPTC": "press and agency fields", "ICC_Profile": "colour profile",
               "Composite": "calculated by ExifTool", "QuickTime": "container data", "Photoshop": "Photoshop resources"}
PREVIEW_TAGS = {"JpgFromRaw", "PreviewImage", "OtherImage", "PreviewTIFF", "ThumbnailImage", "PhotoshopThumbnail", "ThumbnailTIFF"}


def text(value) -> str:
    if isinstance(value, list):
        return ", ".join(text(v) for v in value)
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def page_tag(g0: str, g1: str, name: str, repeat: bool, item: dict) -> Tag | None:
    """One entry of ExifTool's -l output, or None for what the page leaves out. Of repeated tags it shows the instance
    ExifTool prefers, except in signed records: a file can hold several of those."""
    if (repeat and g0 not in ("JUMBF", "C2PA")) or (g0, g1) == ("ExifTool", "ExifTool") or name in SKIP_TAGS:
        return None
    val, num = text(item.get("val", "")), item.get("num")
    size = re.match(r"\(Binary data (\d+) bytes", val)
    return Tag(g0, g1, name, str(item.get("desc", name)), f"(binary data, {int(size[1]):,} bytes)" if size else val,
               None if num is None else text(num), int(size[1]) if size else None)


def groups(tags: list[Tag]) -> list[tuple[str, list[str], list[Tag]]]:
    """(family-0 group, its family-1 groups, tags) in reading order."""
    out: dict[str, tuple[list[str], list[Tag]]] = {}
    for t in tags:
        subs, rows = out.setdefault(t.g0, ([], []))
        if t.g1 not in subs:
            subs.append(t.g1)
        rows.append(t)
    rank = {g: i for i, g in enumerate(GROUP_ORDER)}
    return [(g, *out[g]) for g in sorted(out, key=lambda g: (rank.get(g, 50), g))]


# ------------------------------------------------------------------ summary

class Lookup:
    """Tags by name; calculated values first, then EXIF, maker notes, XMP."""
    ORDER = ["Composite", "EXIF", "MakerNotes", "XMP", "IPTC", "QuickTime", "Photoshop", "ICC_Profile", "File", "JFIF", "PNG",
             "RIFF", "APP14", "PrintIM"]
    EMPTY = ("", "n/a", "Unknown", "None", "0000:00:00 00:00:00")

    def __init__(self, tags: list[Tag]):
        rank = {g: i for i, g in enumerate(self.ORDER)}
        self.by_name: dict[str, list[Tag]] = {}
        for t in sorted(tags, key=lambda t: rank.get(t.g0, 99)):
            self.by_name.setdefault(t.name, []).append(t)

    def tag(self, *names: str, g0: str | None = None) -> Tag | None:
        return next((t for n in names for t in self.by_name.get(n, [])
                     if (g0 is None or t.g0 == g0) and t.val.strip() not in self.EMPTY), None)

    def val(self, *names: str, g0: str | None = None) -> str | None:
        t = self.tag(*names, g0=g0)
        return t.val if t else None

    def num(self, *names: str, g0: str | None = None) -> float | None:
        t = self.tag(*names, g0=g0)
        for raw in (t.num, t.val) if t else ():
            try:
                return float(str(raw).split()[0])
            except (ValueError, IndexError):
                continue
        return None


MAKERS = {"NIKON CORPORATION": "Nikon", "OLYMPUS IMAGING CORP.": "Olympus", "OLYMPUS CORPORATION": "Olympus"}


def camera_name(lk: Lookup) -> str | None:
    make, model = (lk.val("Make") or "").strip(), (lk.val("Model") or "").strip()
    if not model:
        return make or None
    if make and model.lower().startswith(make.split()[0].lower()):
        return model
    return f"{MAKERS.get(make, make.title() if make.isupper() else make)} {model}".strip()


def lens_name(lk: Lookup) -> str | None:
    return lk.val("LensID", "LensModel", "Lens", "LensType")


def whole(x: float) -> int:
    """Nearest whole number, halves up."""
    return math.floor(x + 0.5)


def tenth(x: float) -> str:
    """At most one decimal, halves up: 4.25 -> '4.3', 50.0 -> '50'."""
    return str(Decimal(x).quantize(Decimal("0.1"), ROUND_HALF_UP)).removesuffix(".0")


def shutter(seconds: float) -> str:
    part = whole(1 / seconds)
    if seconds <= 0.25 or seconds < 1 and abs(1 / part - seconds) < 0.05 * seconds:         # 0.8 s is not 1/1 s
        return f"1/{part} s"
    return f"{tenth(seconds)} s"


def pills(tags: list[Tag]) -> list[str]:
    """The four exposure values at a glance."""
    lk = Lookup(tags)
    time, f = lk.num("ExposureTime", "ShutterSpeed"), lk.num("FNumber", "Aperture")
    iso, focal = lk.num("ISO", "ISOSpeed", "RecommendedExposureIndex"), lk.num("FocalLength")
    return [p for p in (shutter(time) if time else "", f"f/{tenth(f)}" if f is not None else "",
                        f"ISO {whole(iso)}" if iso is not None else "", f"{tenth(focal)} mm" if focal is not None else "") if p]


def file_size(n: float) -> str:
    for unit in ("bytes", "KB", "MB"):
        if n < 1024:
            return f"{n:.0f} {unit}" if unit == "bytes" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} GB"


def iso_date(value: str | None) -> str | None:
    """ExifTool's '2026:10:18 15:42:07' (fraction, zone and even the time may follow or not) as ISO local time."""
    m = re.match(r"(\d{4})[:-](\d{2})[:-](\d{2})(?:[ T](\d{2}):(\d{2})(?::(\d{2}))?)?", value or "")
    try:
        return datetime(*(int(x or 0) for x in m.groups())).isoformat() if m else None
    except ValueError:                                      # 0000:00:00
        return None


def summary(tags: list[Tag], now: datetime | None = None) -> dict[str, list[Line]]:
    """Card name -> its lines. A card without data has no lines."""
    lk = Lookup(tags)
    cards: dict[str, list[Line]] = {"Capture": [], "Time": [], "File and history": [], "Place": [], "Description": []}

    def add(card: str, label: str, value: str | None, *extra: str | None):
        if value:
            cards[card].append(Line(label, value, " · ".join(x for x in extra if x)))

    serial, firmware = lk.val("SerialNumber", "InternalSerialNumber", "BodySerialNumber"), lk.val("FirmwareVersion", "FirmwareRevision")
    add("Capture", "Camera", camera_name(lk), serial and f"serial {serial}", firmware and f"firmware {firmware}")
    focal, full = lk.val("FocalLength"), lk.val("FocalLength35efl", g0="Composite") or ""
    add("Capture", "Lens", lens_name(lk), focal and f"shot at {focal}", "equivalent" in full
        and full.split("(")[-1].rstrip(")").replace("35 mm equivalent: ", "") + " full-frame equivalent")
    time, f, iso = lk.val("ShutterSpeed", "ExposureTime"), lk.val("Aperture", "FNumber"), lk.val("ISO")
    comp = lk.val("ExposureCompensation")
    add("Capture", "Exposure", ", ".join(x for x in (time and f"{time} s", f and f"f/{f}", iso and f"ISO {iso}") if x),
        lk.val("ExposureProgram", "ExposureMode"), lk.val("MeteringMode"),
        f"compensation {comp}" if comp and comp not in ("0", "+0") else None)
    add("Capture", "Flash", lk.val("Flash", g0="EXIF") or lk.val("Flash"))
    distance = lk.val("FocusDistance", "SubjectDistance", "ApproximateFocusDistance")
    add("Capture", "Focus", lk.val("FocusMode", "AFMode"), lk.val("AFAreaMode", "AFAreaModeSetting"), distance and f"distance {distance}")

    taken = iso_date(lk.val("SubSecDateTimeOriginal", "DateTimeOriginal", "CreateDate", "DateCreated"))
    offset = lk.val("OffsetTimeOriginal", "OffsetTime")
    if taken:
        zone = offset if offset and re.match(r"[+-]\d\d:\d\d$", offset) else ""
        add("Time", "Date", show_time(taken), offset or "time zone not recorded", ago(taken + zone, now))

    size, mp, bytes_ = lk.val("ImageSize", g0="Composite"), lk.val("Megapixels"), lk.num("FileSize", g0="File")
    kind, previews = lk.val("FileType", g0="File"), sum(t.name in PREVIEW_TAGS and bool(t.binary) for t in tags)
    add("File and history", "File", ", ".join(x for x in (size and size.replace("x", " × "), bytes_ and file_size(bytes_)) if x) or kind,
        mp and f"{mp} MP", kind, f"{previews} embedded image{'s' if previews != 1 else ''}" if previews else None)
    profile, space = lk.val("ProfileDescription", g0="ICC_Profile"), lk.val("ColorSpace", g0="EXIF") or lk.val("ColorSpace")
    add("File and history", "Colour", profile or space, "embedded ICC profile" if profile else "no embedded profile")
    add("File and history", "Software", lk.val("Software", "CreatorTool"))

    altitude, facing = lk.val("GPSAltitude"), lk.num("GPSImgDirection")
    place = ", ".join(x for x in (lk.val("Sub-location", "Location"), lk.val("City"), lk.val("Country", "Country-PrimaryLocationName")) if x)
    add("Place", "Location", lk.val("GPSPosition", g0="Composite"), place, altitude and f"altitude {altitude}",
        f"facing {facing:.0f}°" if facing is not None else None)

    creator, rights = lk.val("Creator", "Artist", "By-line"), lk.val("Rights", "Copyright", "CopyrightNotice")
    add("Description", "Author", creator or rights, rights if creator else None)
    title, caption = lk.val("Title", "ObjectName", "Headline"), lk.val("Description", "ImageDescription", "Caption-Abstract")
    add("Description", "Caption", caption or title, title if caption and title != caption else None)
    add("Description", "Keywords", lk.val("Subject", "Keywords"))
    rating = lk.val("Rating") or ""
    add("Description", "Rating", "★" * min(int(float(rating)), 5) if rating.replace(".", "", 1).isdigit() else None, lk.val("Label"))
    return cards


# ------------------------------------------------------------------ times

DATE_RE = re.compile(r"(\d{4})[:-](\d\d)[:-](\d\d)[ T](\d\d):(\d\d)(?::(\d\d)(?:\.\d+)?)?\s*(Z|[+-]\d\d:?\d\d)?")


def parse_time(value: str | None, zone: str | None = None) -> datetime | None:
    """ExifTool and ISO dates; a time without a zone gets `zone` (UTC as a last resort)."""
    m = DATE_RE.match((value or "").strip())
    if not m:
        return None
    z = re.fullmatch(r"([+-])(\d\d):?(\d\d)", m[7] or zone or "")
    shift = (1 if z[1] == "+" else -1) * timedelta(hours=int(z[2]), minutes=int(z[3])) if z else timedelta()
    try:
        return datetime(*(int(x or 0) for x in m.groups()[:6]), tzinfo=timezone(shift))
    except ValueError:                                      # month 0, offset beyond a day
        return None


def show_time(value: str) -> str:
    """'22 Oct 2026, 14:35:21': the time as written in the file, not converted."""
    m = DATE_RE.match(value.strip())
    if not m:
        return value
    months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    return f"{int(m[3])} {months[int(m[2]) - 1]} {m[1]}, {m[4]}:{m[5]}" + (f":{m[6]}" if m[6] else "")


def gap(seconds: float) -> str:
    """'14 min later', '3 days later', '12 years later'."""
    minutes = whole(seconds / 60)
    hours = whole(minutes / 60)
    days = whole(hours / 24)
    months = whole(days / 30.4)
    if minutes < 1:
        return "moments later"
    if minutes < 60:
        return f"{minutes} min later"
    if hours < 36:
        return f"{hours} hour{'' if hours == 1 else 's'} later"
    if days < 60:
        return f"{days} days later"
    return f"{months} months later" if months < 24 else f"{whole(days / 365.25)} years later"


def ago(iso: str, now: datetime | None = None) -> str:
    """'5 days ago', '2 years 3 months ago'. A time without a zone is taken as this computer's."""
    seconds = whole(((now or datetime.now(timezone.utc)) - datetime.fromisoformat(iso).astimezone()).total_seconds())
    v, unit = abs(seconds), ""
    for size, unit in ((60, "second"), (60, "minute"), (24, "hour"), (30.44, "day"), (12, "month"), (math.inf, "year")):
        if v < size:
            break
        v /= size
    n = max(1, math.floor(v))
    out = f"{n} {unit}{'' if n == 1 else 's'}"
    if unit == "year" and n >= 2 and (months := whole((v - n) * 12)):
        out += f" {months} month{'' if months == 1 else 's'}"
    return f"in {out}" if seconds < 0 else f"{out} ago"


# ------------------------------------------------------------------ camera settings

# maker-note tags that are data, not settings: positions, levels, sizes, versions, offsets
TECHNICAL = re.compile(
    r"Offset|Version|Levels?$|RGGB|RGBG|GRGB|Positions?$|Widths?$|Heights?$|Margin|Border|Digest|Data\d*$|Unknown|ValidArea|"
    r"BlackMask|Sensor|Linearity|WhiteLevel|BlackLevel|ImageStart|Length$|Thumbnail|Preview|Table|Info$|IFD$|Subdir|Address|"
    r"Checksum|Coefficient|Matrix|Curve|Count\d*$|Number$|ID$|Temperature\d$|Acceleromet|Pitch|Roll|Yaw", re.I)

@dataclass
class Section:
    id: str
    icon: str
    title: str
    rows: list[tuple[str, str, str]]                        # label as the camera says it, value, tag


@dataclass
class Camera:
    brand: str
    name: str
    model: str
    mode: str                                               # the letter on the mode dial
    shutter: str
    aperture: str
    ev: str
    iso: str
    chips: list[tuple[str, str]]
    sections: list[Section]
    maker_notes: bool


def camera(tags: list[Tag]) -> Camera:
    rows = groups(tags)
    maker_notes = next((g for g in rows if g[0] == "MakerNotes"), None)
    maker: dict[str, Tag] = {}
    known: dict[str, Tag] = {}
    for t in (t for g in rows for t in g[2]):
        if t.binary or not t.val or t.val.strip().lower() in ("n/a", "unknown", "none"):
            continue
        if t.g0 == "MakerNotes":
            maker.setdefault(t.name, t)
        for key in (t.name, f"{t.g0}:{t.name}", f"{t.g1}:{t.name}"):
            known.setdefault(key, t)

    def find(spec: str) -> Tag | None:
        return next((t for name in spec.split("|") if (t := maker.get(name) or known.get(name))), None)

    def value(spec: str) -> str:
        t = find(spec)
        return t.val if t else ""

    make = next((t.val for g in rows for t in g[2] if t.name == "Make"), "").lower()
    brand = next((b for b, pattern in (("leica", "leica"), ("sony", "sony"), ("fujifilm", "fuji"), ("canon", "canon"), ("nikon", "nikon"),
                                       ("panasonic", "panasonic|lumix")) if re.search(pattern, make)), "")
    if not brand:
        brand = "leica" if maker_notes and "leica" in " ".join(maker_notes[1]).lower() else "other"
    menu = MENUS[brand]
    used, sections = set(), []
    for sid, icon, title, specs in menu["sections"]:
        found = [(label, t) for label, spec in specs if (t := find(spec))]
        used |= {id(t) for _, t in found}
        sections.append(Section(sid, icon, title, [(label, t.val, f"{t.g1}:{t.name}") for label, t in found]))
    # everything else in the maker notes that is a setting rather than data
    rest: dict[str, tuple[str, str, str]] = {}
    for t in maker_notes[2] if maker_notes else ():
        if id(t) not in used and not t.binary and t.val and len(t.val) <= 80 and not TECHNICAL.search(t.name):
            rest.setdefault(t.name, (t.desc, t.val, f"{t.g1}:{t.name}"))
    sections.append(Section("other", "…", "Other camera data", list(rest.values())))

    program, ev = value("EXIF:ExposureProgram|ExposureProgram"), value("EXIF:ExposureCompensation|ExposureCompensation")
    chips = [("WB", "WhiteBalance|EXIF:WhiteBalance"), menu["look"], ("Metering", "EXIF:MeteringMode|MeteringMode"),
             ("Focus", "FocusMode|AFMode|AFAreaMode"), ("Drive", "ReleaseMode|DriveMode|ContinuousDrive|ShootingMode|BurstMode"),
             ("Quality", "Quality|ImageQuality|FileFormat"),
             *{"fujifilm": [("DR", "DevelopmentDynamicRange|DynamicRangeSetting")], "canon": [("ALO", "AutoLightingOptimizer")],
               "nikon": [("ADL", "ActiveD-Lighting")], "sony": [("DRO", "DynamicRangeOptimizer")]}.get(brand, []),
             ("Flash", "EXIF:Flash")]
    return Camera(brand, menu["name"], value("EXIF:Model|Model"), menu["modes"].get(program, program.removesuffix(" AE")[:3]),
                  value("EXIF:ExposureTime|ExposureTime"), value("EXIF:FNumber|FNumber"), ev if ev not in ("", "0") else "±0",
                  value("EXIF:ISO|ISO"), [(k, v) for k, spec in chips if (v := value(spec))], [x for x in sections if x.rows],
                  maker_notes is not None)


# ------------------------------------------------------------------ develop settings (Camera Raw / Lightroom)

CRS = "XMP-crs"
_CRS_BOOKKEEPING = re.compile(
    r"(Process|Compatible)?Version|HasSettings|AlreadyApplied|RawFileName|.*Digest|LensProfile(Filename|Name|IsEmbedded|Setup)|"
    r"Look(UUID|Group|Supports.*|Parameters.*)|Upright.+|HDREditMode|CropConstrainToWarp|PointColors|OverrideLookVignette|"
    r"AutoWhiteVersion|JPEGHandling|CameraModelRestriction")
_LINEAR = "0, 0, 255, 255"
# settings whose untouched value is not 0 or False; several where it depends on the process version or on RAW versus JPEG
_CRS_DEFAULTS = {
    "WhiteBalance": ["As Shot"], "CameraProfile": ["Adobe Standard", "Adobe Color", "Embedded"],
    "LookName": ["Adobe Color", "Adobe Standard", ""], "LookAmount": ["1"], "Brightness": ["50"], "Contrast": ["25"],
    "Shadows": ["5"], "Sharpness": ["0", "25", "40"], "SharpenRadius": ["1"], "SharpenDetail": ["25"],
    "ColorNoiseReduction": ["0", "25"], "ColorNoiseReductionDetail": ["50"], "ColorNoiseReductionSmoothness": ["50"],
    "LuminanceNoiseReductionDetail": ["50"], "ParametricShadowSplit": ["25"], "ParametricMidtoneSplit": ["50"],
    "ParametricHighlightSplit": ["75"], "ColorGradeBlending": ["50"], "DefringePurpleHueLo": ["30"],
    "DefringePurpleHueHi": ["70"], "DefringeGreenHueLo": ["40"], "DefringeGreenHueHi": ["60"],
    "LensProfileDistortionScale": ["100"], "LensProfileVignettingScale": ["100"], "LensProfileChromaticAberrationScale": ["100"],
    "PerspectiveScale": ["100"], "CropBottom": ["1"], "CropRight": ["1"], "CropConstrainToUnitSquare": ["1"],
    "ColorVariance": ["-50"], "GrainSize": ["25"], "GrainFrequency": ["50"], "VignetteMidpoint": ["50"],
    "PostCropVignetteMidpoint": ["50"], "PostCropVignetteFeather": ["50"], "PostCropVignetteStyle": ["1"],
    "ToneCurveName": ["Linear", "Medium Contrast"], "ToneCurveName2012": ["Linear"],
    "ToneCurve": [_LINEAR, "0, 0, 32, 22, 64, 56, 128, 128, 192, 196, 255, 255"],
}


def _same(a: str, b: str) -> bool:
    a, b = a.strip().removeprefix("+"), b.strip().removeprefix("+")
    try:
        return a == b or float(a) == float(b)
    except ValueError:
        return False


def develop_changes(tags: list[Tag]) -> list[Tag]:
    """The Camera Raw / Lightroom settings that differ from their defaults."""
    crs = [t for t in tags if t.g1 == CRS]
    raw = lambda t: (t.val if t.num is None else t.num).strip()
    as_shot = all(_same(raw(t), "As Shot") for t in crs if t.name == "WhiteBalance")

    def changed(t: Tag) -> bool:
        v = raw(t)
        if _CRS_BOOKKEEPING.fullmatch(t.name):
            return False
        if t.name in ("ColorTemperature", "Temperature", "Tint", "IncrementalTemperature", "IncrementalTint"):
            return not as_shot and not (t.name.startswith("Incremental") and _same(v, "0"))    # they only count when set by hand
        linear = re.fullmatch(r"ToneCurve(PV2012)?(Red|Green|Blue)?", t.name)
        if defaults := _CRS_DEFAULTS.get(t.name) or ([_LINEAR] if linear else None):
            return not any(_same(v, d) for d in defaults)
        return not (v in ("", "False") or _same(v, "0"))
    return [t for t in crs if changed(t)]


# ------------------------------------------------------------------ timeline

@dataclass
class Event:
    when: str                       # as written in the file, "" for a step without a time of its own
    kind: str                       # capture | opened | saved | conversion | modified | metadata | file
    title: str
    software: str = ""
    note: str = ""
    steps: list[tuple[str, int, list[str]]] = field(default_factory=list)      # name, repeats, details
    adjust: list[tuple[str, str]] = field(default_factory=list)
    adjust_title: str = ""
    t: datetime | None = None       # for ordering

    def words(self) -> str:
        """Everything it says, for the filter."""
        return " ".join([self.title, self.software, self.note, *(x for name, _, details in self.steps for x in (name, *details)),
                         *(x for pair in self.adjust for x in pair)]).lower()


_MIME = {"image/jpeg": "JPEG", "image/tiff": "TIFF", "image/png": "PNG", "image/heic": "HEIC", "image/x-adobe-dng": "DNG",
         "image/dng": "DNG", "application/vnd.adobe.photoshop": "PSD", "image/vnd.adobe.photoshop": "PSD",
         "application/x-photoshop": "PSD"}
_RAW = {**{m: m.capitalize() for m in ("sony", "canon", "nikon", "olympus", "panasonic", "pentax", "leica", "hasselblad")},
        "fuji": "Fujifilm", "arw": "Sony", "nef": "Nikon", "raf": "Fujifilm"}


def nice_formats(value: str) -> str:
    """'from image/x-fuji-raw to image/tiff' -> 'from Fujifilm RAW to TIFF'."""
    def name(m):
        raw = re.search(r"/x-([a-z]+)(?:-[a-z0-9]+)?$", m[0])
        return _MIME.get(m[0]) or (f"{_RAW.get(raw[1], raw[1].upper())} RAW" if raw else m[0])
    return re.sub(r"\b(?:image|application)/[\w.+-]+", name, value)


# Photoshop's own log (XMP-photoshop:History, when switched on in its preferences)
_STAMP = re.compile(r"(\d{4}-\d\d-\d\dT[\d:.]+(?:Z|[+-]\d\d:\d\d)?)\t(.*)")
_DESCRIPTORS = {"Set", "Make", "Move", "Invert", "Open", "Delete", "Duplicate", "Transform", "Fill", "Merge", "Flatten", "Rotate",
                "Apply", "Convert", "Place", "Rasterize"}      # start the event line under a step, not a step of their own
_MINOR = re.compile(r"(Select|Hide|Show|Exchange Swatches|Reset Swatches)\b")                              # not edits
_NOISE = {"As", "To", "Using", "At", "Type", "Make", "New", "Adjustment", "Preset Kind", "Channel", "Curve", "Model", "Settings",
          "Process Version", "Camera Profile Digest", "Lens Profile Digest", "Lens Profile File", "Resolution Unit",
          "Lens Profile Setup"}
# Camera Raw's values as Photoshop logs them, untouched
_ACR_DEFAULTS = {
    "Parametric Shadow Split": ["25"], "Parametric Midtone Split": ["50"], "Parametric Highlight Split": ["75"],
    "Sharpen Amount": ["40", "25"], "Sharpen Radius": ["1"], "Sharpen Detail": ["25"], "Color Noise Reduction": ["25"],
    "Color Noise Detail": ["50"], "Color Noise Smoothness": ["50"], "Color Grading Blending": ["50"],
    "Defringe Purple Hue Low": ["30"], "Defringe Purple Hue High": ["70"], "Defringe Green Hue Low": ["40"],
    "Defringe Green Hue High": ["60"], "Transform Scale": ["100"], "Lens Profile Distortion": ["100"],
    "Lens Profile Vignetting": ["100"], "Crop Angle": ["0"], "Red Curve": [_LINEAR], "Green Curve": [_LINEAR],
    "Blue Curve": [_LINEAR], "Tone Curve": [_LINEAR], "Resize to Fit": ["Off"], "Output Sharpen For": ["None"],
}


@dataclass
class Session:
    stamp: str
    what: str                                               # 'File X opened', 'File Y saved'
    steps: list                                             # the edits made since the entry before
    settings: list[tuple[str, str]] = field(default_factory=list)      # Camera Raw's, on opening


def photoshop_log(log: str) -> list[Session]:
    sessions: list[Session] = []
    pending: list[tuple[str, list[str]]] = []
    fresh = False                                           # the line before was a step title still without its descriptor

    def pair(line: str) -> tuple[str, str] | None:
        m = re.fullmatch(r"([A-Z][\w /&-]*?):\s+(.+)", line.strip(), re.A)
        return (m[1], re.sub("^“|”$", "", m[2]).strip()) if m else None

    def detail(kv: tuple[str, str] | None):
        if kv and kv[0] not in _NOISE:
            pending[-1][1].append(f"{kv[0]} {kv[1]}")

    for raw in re.split(r"\r?\n", log):
        line = raw.rstrip(" \r")
        if m := _STAMP.fullmatch(line):
            sessions.append(Session(m[1], m[2], pending))
            pending, fresh = [], False
            continue
        head, tab, rest = line.partition("\t")
        line = line.strip()
        if not line:
            fresh = False
        elif tab:
            if fresh and head.strip().split(" ")[0] in _DESCRIPTORS:
                detail(pair(rest))
            elif pending or not sessions or head.strip() != "Open":          # 'Open' only describes 'File X opened'
                pending.append((head.strip(), []))
            fresh = False
        elif re.match(r"With(out)? ", line):
            pass                                            # a flag of the step or the opening, not a step
        elif kv := pair(line):
            if pending:
                detail(kv)
            elif sessions:
                sessions[-1].settings.append(kv)
        elif line.startswith("point: ") and pending:
            pending[-1][1].append("•" + line[7:])
        elif re.fullmatch(r"[A-Z][\w/&-]*(?: [A-Z0-9“][^\t:]*)*", line, re.A):
            pending.append((line, []))
            fresh = True
    if pending and sessions:
        sessions[-1].steps = sessions[-1].steps + pending
    for s in sessions:
        s.steps = _tidy(s.steps)
    return sessions


def _tidy(steps: list[tuple[str, list[str]]]) -> list[tuple[str, int, list[str]]]:
    """Drop selections, fold repeats ('Brush Tool', 6 times), shorten curves."""
    out: list[tuple[str, int, list[str]]] = []
    for name, details in steps:
        if _MINOR.match(name):
            continue
        points = [d[1:] for d in details if d.startswith("•")]
        details = [d for d in details if not d.startswith("•")] + ([f"curve {' → '.join(points)}"] if points else [])
        if out and out[-1][0] == name and not details and not out[-1][2]:
            out[-1] = (name, out[-1][1] + 1, [])
        else:
            out.append((name, 1, details))
    return out


def _acr_changes(settings: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """Camera Raw's settings in the log's 'opened' entry, without those at their defaults."""
    return [(k, v) for k, v in settings if k not in _NOISE and "Digest" not in k and k != "Lens Profile Name"
            and not _same(v.replace(",", ".", 1), "0") and v not in _ACR_DEFAULTS.get(k, ())]


def timeline(tags: list[Tag], history: list[dict]) -> list[Event]:
    """The image's life in order: taken, every recorded save and conversion, Photoshop's log, the develop settings,
    the modification dates. history = the XMP edit history as ExifTool's structures."""
    first: dict[str, str] = {}
    for t in tags:
        first.setdefault(f"{t.g1}:{t.name}", t.val)

    def get(*names: str) -> str:
        return next((first[n] for n in names if n in first), "")

    lk = Lookup(tags)
    xmp_zone = re.search(r"[+-]\d\d:\d\d$", get("XMP-xmp:ModifyDate"))
    zone = get("ExifIFD:OffsetTimeOriginal") or lk.val("OffsetTimeOriginal", "OffsetTime") or (xmp_zone[0] if xmp_zone else None)
    events: list[Event] = []

    def near(t: datetime | None, *kinds: str) -> Event | None:     # Photoshop's log and the history note one save a moment apart
        return next((e for e in events if t and e.t and abs((e.t - t).total_seconds()) <= 5
                     and (not kinds or e.kind in kinds)), None)

    taken = get("Composite:SubSecDateTimeOriginal", "ExifIFD:DateTimeOriginal", "XMP-photoshop:DateCreated", "XMP-exif:DateTimeOriginal")
    t_taken = parse_time(taken, zone)
    if t_taken:
        events.append(Event(taken, "capture", "Taken", camera_name(lk) or "", lens_name(lk) or "", t=t_taken))
    digitized = get("ExifIFD:CreateDate")
    t_dig = parse_time(digitized, get("ExifIFD:OffsetTimeDigitized") or zone)
    if t_dig and (not t_taken or abs((t_dig - t_taken).total_seconds()) > 60):
        events.append(Event(digitized, "capture", "Digitised", t=t_dig))

    previous = t_taken
    for i, step in enumerate(history):
        action = text(step.get("Action", "changed")).lower()
        if action == "converted" and i + 1 < len(history) and history[i + 1].get("Action") == "derived":
            continue                                        # Adobe notes one conversion twice
        formats = nice_formats(text(step.get("Parameters", "")))
        if re.fullmatch(r"(?:converted )?from (\S+) to \1", formats):
            continue                                        # PSD to PSD: Photoshop's two names for one format
        when = text(step.get("When", ""))
        t = parse_time(when, zone)
        previous = t or previous
        only_meta = step.get("Changed") == "/metadata"
        if action in ("derived", "converted") or t is None:
            when, kind = "", "conversion"
            title = "New file made" if action == "derived" else action[:1].upper() + action[1:]
        else:
            kind = "opened" if action == "created" else "metadata" if only_meta else "saved"
            title = "Metadata saved" if action == "saved" and only_meta else action[:1].upper() + action[1:]
        events.append(Event(when, kind, title, text(step.get("SoftwareAgent", "")), formats, t=previous))

    for s in photoshop_log(get("XMP-photoshop:History")):
        t, opened = parse_time(s.stamp, zone), s.what.endswith(" opened")
        name = re.split(r"[\\/]", re.sub(r"^File | (opened|saved)$", "", s.what))[-1]
        same = None if opened else near(t, "saved")
        if same:
            same.note, same.steps = name, s.steps
        else:
            adjust = _acr_changes(s.settings) if opened else []
            events.append(Event(s.stamp, "opened" if opened else "saved", "Opened in Photoshop" if opened else "Saved by Photoshop",
                                note=name, steps=s.steps, adjust=adjust, t=t,
                                adjust_title="Camera Raw settings on opening (not at their defaults)" if adjust else ""))

    if develop := [(t.desc, t.val if len(t.val) <= 120 else t.val[:120] + "…") for t in develop_changes(tags)]:
        target = next((e for e in reversed(events) if re.search("lightroom|camera raw", e.software, re.I)), None)
        if target:
            target.adjust = target.adjust + develop
            target.adjust_title = "Develop settings in the file (Camera Raw / Lightroom), changed from their defaults"
        else:
            events.append(Event("", "modified", "Developed", get("XMP-xmp:CreatorTool"), adjust=develop,
                                adjust_title="Develop settings in the file, changed from their defaults"))

    for when, offset, kind, title, software, note in (
            (get("IFD0:ModifyDate", "XMP-xmp:ModifyDate"), get("ExifIFD:OffsetTime"), "modified", "Modified",
             get("IFD0:Software", "XMP-xmp:CreatorTool"), ""),
            (get("XMP-xmp:MetadataDate"), "", "metadata", "Metadata changed", "", ""),
            (get("System:FileModifyDate"), "", "file", "File last saved", "", "on this computer")):
        t = parse_time(when, offset or zone)
        if t and not near(t):
            events.append(Event(when, kind, title, software, note, t=t))

    # the sort is stable: a step without a time of its own stays behind the one before it
    events.sort(key=lambda e: e.t or datetime.max.replace(tzinfo=timezone.utc))
    out: list[Event] = []
    for e in events:                                        # Lightroom notes one save twice in the same second
        if not (out and (out[-1].t, out[-1].title, out[-1].software, out[-1].note) == (e.t, e.title, e.software, e.note)
                and not e.steps and not e.adjust):
            out.append(e)
    return out


# ------------------------------------------------------------------ findings in orange and red

RED, ORANGE = ALERT, WARN
_EDITORS = re.compile(
    r"photoshop|lightroom|capture one|gimp|affinity|luminar|darktable|rawtherapee|snapseed|pixelmator|dxo|on1|acdsee|paint\.net|"
    r"picasa|photos [0-9]|vsco|facetune|canva|topaz|skylum|exposure x", re.I)
_RAW_DEVELOPERS = re.compile(r"\b(lightroom|camera raw|capture one|darktable|rawtherapee|dxo|on1|digital photo professional|nx studio|"
                             r"imaging edge)\b", re.I)
_WIDE_GAMUT = re.compile(r"adobe rgb|prophoto|display p3|wide gamut|rec\.? ?2020|ecirgb", re.I)
_RAW_TYPES = {"CR2", "CR3", "CRW", "NEF", "NRW", "ARW", "SR2", "SRF", "RAF", "ORF", "RW2", "RWL", "PEF", "DNG", "IIQ", "3FR", "ERF",
              "MEF", "MOS", "X3F", "SRW", "GPR"}
_KINDS = {"JPEG": "jpeg", "WEBP": "jpeg", "HEIC": "heic", "HEIF": "heic", "AVIF": "heic", "TIFF": "tiff", "BTF": "tiff", "PSD": "psd",
          "PSB": "psd", "PNG": "png"}
FLAG_TOOLS = {"metadata": "Metadata", "ailabel": "Generative AI", "c2pa": "Content Credentials (C2PA)",
              "computational": "Computational photography", "jpeg": "JPEG structure", "thumbnail": "Embedded thumbnail",
              "hashes": "Hashes", "strings": "Strings"}
# the colour of a finding by the start of its title, or a part of it where that starts with a number; the rest go by severity
_COLOURS = {
    "metadata": {
        "ExifTool not found": "", "ExifTool could not read the file": "", "Metadata declares AI-edited content": RED,
        "Metadata declares the image as AI-generated": RED, "Generator parameters embedded": RED,
        "Image editor in software trail": ORANGE, "RAW developer in software trail": ORANGE, "XMP edit history present": ORANGE,
        "Modified after capture": ORANGE, "Modification date before capture": ORANGE,
        "Capture timestamps disagree": ORANGE, "No camera metadata": ORANGE,
        "Generator-typical dimensions": ORANGE, "MakerNotes missing": ORANGE, "Pixel dimensions differ from EXIF": ORANGE,
        "ExifTool structural warning": ORANGE},
    "ailabel": {"Generative AI: ": ""},                    # its headline: the findings under it say what it is about
    "c2pa": {
        "Signed record of generative-AI editing": RED, "Signed declaration: created by generative AI": RED, "Recorded edit:": RED,
        "Content Credentials fail validation": RED, "Validation remarks": ORANGE, "C2PA data could not be read": ORANGE,
        "C2PA library unavailable": ""},
    "computational": {
        "Smartphone with computational photography by default": ORANGE, "Computational capture recorded in the file": ORANGE},
    "jpeg": {
        "Progressive JPEG": ORANGE, "Adobe 'Save for Web' marker": ORANGE, "Adobe-style segments present": ORANGE,
        "No end-of-image marker": ORANGE, "Identical luminance and chrominance tables": ORANGE},
    "thumbnail": {"Thumbnail aspect ratio differs from the image": ORANGE},
}
_COLOURS_IN = {"metadata": {"document ancestor": ORANGE}, "jpeg": {"of trailing data after end-of-image": ORANGE}}
_NOTICE_COLOURS = {"Edited.", "MakerNotes missing.", "Little or no metadata.", "Changed after capture.", "Dates disagree."}
# a rule that says what a notice says counts once: the notice stays
_TWINS = {"Image editor in software trail": "Edited.", "RAW developer in software trail": "Edited.",
          "MakerNotes missing": "MakerNotes missing.", "Modified after capture": "Changed after capture.",
          "Modification date before capture": "Dates disagree.",
          "No camera metadata": "Little or no metadata."}


def notices(tags: list[Tag]) -> list[Finding]:
    """Short findings a photographer reads at a glance; severity "ok" for a reassuring one."""
    lk = Lookup(tags)
    file_type = (lk.val("FileType", g0="File") or "").upper()
    kind = "raw" if file_type in _RAW_TYPES else _KINDS.get(file_type, "other")
    out: list[Finding] = []
    profile, space = lk.val("ProfileDescription", g0="ICC_Profile"), lk.val("ColorSpace", g0="EXIF")
    if profile and _WIDE_GAMUT.search(profile):
        out.append(Finding(WARN, "Colour space.", f"Tagged {profile} with an embedded profile. Browsers and apps without colour "
                           "management show it flatter than intended; convert to sRGB for the web."))
    elif not profile and space == "Uncalibrated":
        out.append(Finding(WARN, "Colour space.", "Marked 'Uncalibrated' without an embedded profile (often Adobe RGB from a "
                           "camera). Most apps will treat it as sRGB."))
    elif not profile and kind in ("jpeg", "png", "tiff") and space != "sRGB":
        out.append(Finding(INFO, "Colour space.", "No colour profile embedded; apps will assume sRGB."))

    software = " ".join(x for x in (lk.val("Software"), lk.val("CreatorTool"), lk.val("HistorySoftwareAgent")) if x)
    edited = [x for x in (
        _EDITORS.search(software) and f"software {lk.val('Software') or lk.val('CreatorTool') or lk.val('HistorySoftwareAgent')}",
        any(t.name == "HistoryAction" for t in tags) and "XMP editing history",
        lk.tag("DocumentAncestors") and "Photoshop document ancestors (other files were placed in it)") if x]
    make, maker_notes = lk.val("Make"), any(t.g0 == "MakerNotes" for t in tags)
    if edited:
        out.append(Finding(WARN, "Edited.", f"This is not a camera original: {'; '.join(edited)}."))
    elif kind in ("raw", "jpeg", "heic") and make and maker_notes:
        out.append(Finding("ok", "Looks like a camera original.", "No editing software or XMP history found. MakerNotes are intact."))
    if kind in ("jpeg", "heic", "tiff") and make and not maker_notes:
        out.append(Finding(WARN, "MakerNotes missing.", f"The camera ({make}) normally writes them; the file was probably re-saved "
                           "by another program."))
    if sum(t.g0 not in ("File", "Composite", "JFIF", "ExifTool") for t in tags) < 5:
        out.append(Finding(WARN, "Little or no metadata.", "Probably stripped along the way: social media, messaging apps and many "
                           "web exports remove it."))
    if lk.tag("GPSPosition", g0="Composite"):
        out.append(Finding(INFO, "Location embedded.", "The GPS position travels with the file. Remove it before sharing if the "
                           "place is private."))
    taken = iso_date(lk.val("DateTimeOriginal"))
    modified = iso_date(lk.val("ModifyDate", g0="EXIF") or lk.val("ModifyDate"))
    if taken and modified:
        delta = (datetime.fromisoformat(modified) - datetime.fromisoformat(taken)).total_seconds()
        if delta > 3600:
            out.append(Finding(INFO, "Changed after capture.", "Modified " + (f"{delta / 86400:.0f} days" if delta >= 2 * 86400
                               else f"{delta / 3600:.0f} hours") + " after it was taken."))
        elif delta < -60:
            out.append(Finding(WARN, "Dates disagree.", "The modification date is earlier than the capture date; the camera clock or "
                               "the file was altered."))
    if any(t.g0 in ("JUMBF", "C2PA") for t in tags):
        out.append(Finding(INFO, "Content Credentials (C2PA).", "The file carries a provenance manifest. Its signature is checked by "
                           "the Content Credentials tool."))
    if not lk.tag("Rights", "Copyright", "CopyrightNotice") and kind != "other":
        out.append(Finding(INFO, "No copyright.", "No copyright notice in EXIF, IPTC or XMP."))
    return out


def _colour(tool: str, f: Finding) -> str:
    known = next((c for start, c in _COLOURS.get(tool, {}).items() if f.title.startswith(start)), None)
    if known is None:
        known = next((c for part, c in _COLOURS_IN.get(tool, {}).items() if part in f.title), None)
    return known if known is not None else f.severity if f.severity in (RED, ORANGE) else ""


def _about(title: str, tags: list[Tag]) -> list[Tag]:
    """The tags a finding is about."""
    software = ("Software", "CreatorTool", "HistorySoftwareAgent", "ProcessingSoftware")
    for start, test in (
            (("Image editor in software trail", "Edited."), lambda t: t.name in software and _EDITORS.search(t.val)),
            ("RAW developer in software trail", lambda t: t.name in software and _RAW_DEVELOPERS.search(t.val)),
            ("XMP edit history present", lambda t: t.g1 == "XMP-xmpMM" and t.name.startswith("History")),
            (("Modified after capture", "Changed after capture."), lambda t: t.name == "ModifyDate"),
            (("Dates disagree.", "Modification date before capture"), lambda t: t.name in ("ModifyDate", "DateTimeOriginal")),
            ("Capture timestamps disagree", lambda t: t.name in ("DateTimeOriginal", "CreateDate", "DateCreated")),
            ("Generator-typical dimensions", lambda t: t.g0 == "File" and t.name in ("ImageWidth", "ImageHeight")),
            ("Pixel dimensions differ from EXIF", lambda t: t.name in ("ExifImageWidth", "ExifImageHeight")),
            ("Thumbnail aspect ratio differs", lambda t: t.name in ("ThumbnailImage", "PreviewImage")),
            ("Recorded edit:", lambda t: t.g0 in ("JUMBF", "C2PA") and t.name == "ActionsAction"),
            ("Progressive JPEG", lambda t: t.g0 == "File" and t.name == "EncodingProcess"),
            ("Adobe-style segments present", lambda t: t.g1 == "Adobe")):
        if title.startswith(start):
            return [t for t in tags if test(t)]
    return [t for t in tags if t.name == "DocumentAncestors"] if "document ancestor" in title else []


@dataclass
class Flags:
    sections: list[tuple[str, list[Finding]]]               # tool title and its findings, each in orange or red
    other: list[Finding]                                    # notices and metadata rules without a colour
    marks: dict[tuple[str, str, str], str]                  # (group, name, value) of a tag -> the colour of its finding


def flags(tags: list[Tag], results: dict[str, Result]) -> Flags:
    """Every finding that points to generative AI, manipulation or alteration: orange where it might be a sign, red where it
    is conclusive. results = tool id -> its result, for the file and provenance tools that have run."""
    found: dict[str, list[Finding]] = {tool: [] for tool in FLAG_TOOLS}
    out = Flags([], [], {})

    def mark(key: tuple[str, str, str], colour: str):
        out.marks[key] = RED if RED in (colour, out.marks.get(key)) else ORANGE

    def add(tool: str, colour: str, f: Finding):
        found[tool].append(Finding(colour, f.title, f.detail))
        for t in _about(f.title, tags):
            mark((t.g1, t.name, t.val), colour)

    said = notices(tags)
    for n in said:
        if n.title in _NOTICE_COLOURS:
            add("metadata", ORANGE, n)
        else:
            out.other.append(n)
    for tool in FLAG_TOOLS:
        for f in results[tool].findings if tool in results else ():
            colour = _colour(tool, f)
            if tool == "metadata" and any(_TWINS.get(f.title) == n.title for n in said):
                continue
            if colour:
                add(tool, colour, f)
            elif tool == "metadata" and f.severity != INFO:
                out.other.append(f)
    for row in [r for g in ai_tags(tags)["groups"] for r in g["rows"]] if "ailabel" in results else ():
        for key in row.get("refs", ()):
            mark(key, row["level"])
    out.sections = [(FLAG_TOOLS[tool], items) for tool, items in found.items() if items]
    return out
