"""What the metadata page shows, worked out from ExifTool's tag list: summary lines, tag groups, the camera's
settings arranged like its menus, and the image's timeline. The layout follows Medatata. No Qt in here."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from .camera_menus import MENUS


@dataclass
class Tag:
    g0: str                 # family 0: EXIF, MakerNotes, XMP, File, Composite ...
    g1: str                 # family 1: IFD0, ExifIFD, Canon, XMP-dc ...
    name: str
    desc: str
    val: str                # printed value
    num: str | None = None  # raw value, where it differs from the printed one
    copy: int = 0           # 0 = the instance ExifTool prefers, 1.. = further tags with the same name

    @property
    def binary(self) -> bool:
        return self.val.startswith("(Binary data")


# ExifTool's own bookkeeping and the examiner's file system: not data of the image
SKIP_TAGS = {"BaseName", "Directory", "FilePath", "FileAccessDate", "FilePermissions", "FileAttributes", "FileDeviceNumber",
             "FileInodeNumber", "FileHardLinks", "FileUserID", "FileGroupID", "FileDeviceID", "FileBlockSize",
             "FileBlockCount", "FileInodeChangeDate"}
GROUP_ORDER = ["File", "EXIF", "MakerNotes", "XMP", "IPTC", "Photoshop", "ICC_Profile", "QuickTime", "JFIF", "Composite"]
GROUP_HINTS = {"File": "from the file itself", "EXIF": "camera settings", "MakerNotes": "the camera maker's own data",
               "XMP": "editing and description", "IPTC": "press and agency fields", "ICC_Profile": "colour profile",
               "Composite": "calculated by ExifTool", "QuickTime": "container data", "Photoshop": "Photoshop resources",
               "JUMBF": "Content Credentials (C2PA)", "PNG": "PNG text chunks and header"}
PREVIEW_TAGS = {"JpgFromRaw", "PreviewImage", "OtherImage", "PreviewTIFF", "ThumbnailImage", "PhotoshopThumbnail", "ThumbnailTIFF"}


def text(value) -> str:
    if isinstance(value, list):
        return ", ".join(text(v) for v in value)
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def groups(tags: list[Tag]) -> list[tuple[str, list[str], list[Tag]]]:
    """(family-0 group, its family-1 groups, tags) in reading order."""
    out: dict[str, tuple[list[str], list[Tag]]] = {}
    for t in tags:
        if t.name in SKIP_TAGS or (t.g0 == "ExifTool" and t.name not in ("Warning", "Error")):
            continue
        subs, rows = out.setdefault(t.g0, ([], []))
        if t.g1 not in subs:
            subs.append(t.g1)
        rows.append(t)
    rank = {g: i for i, g in enumerate(GROUP_ORDER)}
    return [(g, *out[g]) for g in sorted(out, key=lambda g: (rank.get(g, 50), g))]


# ------------------------------------------------------------------ summary

class Lookup:
    """Tags by name; calculated values first, then EXIF, maker notes, XMP."""
    ORDER = ["Composite", "EXIF", "MakerNotes", "XMP", "IPTC", "QuickTime", "Photoshop", "ICC_Profile", "File"]
    EMPTY = ("", "n/a", "Unknown", "None", "0000:00:00 00:00:00")

    def __init__(self, tags: list[Tag]):
        rank = {g: i for i, g in enumerate(self.ORDER)}
        self.by_name: dict[str, list[Tag]] = {}
        for t in sorted(tags, key=lambda t: (rank.get(t.g0, 99), t.copy)):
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


@dataclass
class Line:
    label: str
    value: str
    extra: str = ""


MAKERS = {"NIKON": "Nikon", "OLYMPUS": "Olympus", "FUJIFILM": "Fujifilm", "SONY": "Sony", "SAMSUNG": "Samsung"}


def camera_name(lk: Lookup) -> str | None:
    make, model = (lk.val("Make") or "").strip(), (lk.val("Model") or "").strip()
    short = make.split()[0] if make else ""
    if not model or not short or model.lower().startswith(short.lower()):
        return model or make or None
    return f"{MAKERS.get(short.upper(), short)} {model}"


def shutter(seconds: float) -> str:
    return f"{seconds:.3g} s" if seconds >= 0.3 else f"1/{round(1 / seconds)} s"


def pills(tags: list[Tag]) -> list[str]:
    """The four exposure values at a glance."""
    lk = Lookup(tags)
    time, f, iso, focal = lk.num("ExposureTime", "ShutterSpeed"), lk.num("FNumber", "Aperture"), lk.num("ISO"), lk.num("FocalLength")
    return [p for p in (shutter(time) if time else "", f"f/{round(f, 1):g}" if f else "",
                        f"ISO {iso:.0f}" if iso else "", f"{round(focal, 1):g} mm" if focal else "") if p]


def file_size(n: float) -> str:
    for unit in ("bytes", "KB", "MB"):
        if n < 1024:
            return f"{n:.0f} {unit}" if unit == "bytes" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} GB"


def summary(tags: list[Tag], now: datetime | None = None) -> dict[str, list[Line]]:
    """Card name -> its lines. A card without data has no lines."""
    lk = Lookup(tags)
    cards: dict[str, list[Line]] = {"Capture": [], "Time": [], "File and history": [], "Place": [], "Description": []}

    def add(card: str, label: str, value: str | None, *extra: str | None):
        if value:
            cards[card].append(Line(label, value, " · ".join(x for x in extra if x)))

    serial, firmware = lk.val("SerialNumber", "InternalSerialNumber", "BodySerialNumber"), lk.val("FirmwareVersion", "FirmwareRevision")
    add("Capture", "Camera", camera_name(lk), serial and f"serial {serial}", firmware and f"firmware {firmware}")
    focal = lk.val("FocalLength")
    eq = re.search(r"equivalent: ([\d.]+ mm)", lk.val("FocalLength35efl", g0="Composite") or "")
    add("Capture", "Lens", lk.val("LensID", "LensModel", "Lens", "LensType"), focal and f"shot at {focal}",
        eq and f"{eq[1]} full-frame equivalent")
    comp = lk.val("ExposureCompensation")
    add("Capture", "Exposure", ", ".join(pills(tags)[:3] if lk.tag("ExposureTime", "FNumber", "ISO") else []),
        lk.val("ExposureProgram", "ExposureMode"), lk.val("MeteringMode"),
        f"compensation {comp}" if comp and comp not in ("0", "+0") else None)
    add("Capture", "Flash", lk.val("Flash", g0="EXIF") or lk.val("Flash"))
    distance = lk.val("FocusDistance", "SubjectDistance", "ApproximateFocusDistance")
    add("Capture", "Focus", lk.val("FocusMode", "AFMode"), lk.val("AFAreaMode", "AFAreaModeSetting"), distance and f"distance {distance}")

    taken = lk.val("SubSecDateTimeOriginal", "DateTimeOriginal", "CreateDate", "DateCreated")
    offset = lk.val("OffsetTimeOriginal", "OffsetTime")
    when = parse_time(taken, offset)
    if when:
        add("Time", "Date", show_time(taken), offset or "time zone not recorded", ago(when, now))

    size, mp, bytes_ = lk.val("ImageSize", g0="Composite"), lk.val("Megapixels"), lk.num("FileSize", g0="File")
    previews = sum(t.name in PREVIEW_TAGS and t.binary for t in tags)
    add("File and history", "File", ", ".join(x for x in (size and size.replace("x", " × "), bytes_ and file_size(bytes_)) if x),
        mp and f"{float(mp):.3g} MP", lk.val("FileType", g0="File"),
        f"{previews} embedded image{'s' if previews != 1 else ''}" if previews else None)
    profile, space = lk.val("ProfileDescription", g0="ICC_Profile"), lk.val("ColorSpace", g0="EXIF") or lk.val("ColorSpace")
    add("File and history", "Colour", profile or space, "embedded ICC profile" if profile else "no embedded profile")
    add("File and history", "Software", lk.val("Software", "CreatorTool"))

    altitude, facing = lk.val("GPSAltitude"), lk.num("GPSImgDirection")
    place = ", ".join(x for x in (lk.val("Sub-location", "Location"), lk.val("City"), lk.val("Country", "Country-PrimaryLocationName")) if x)
    add("Place", "Location", lk.val("GPSPosition", g0="Composite") or place, place if lk.tag("GPSPosition", g0="Composite") else None,
        altitude and f"altitude {altitude}", f"facing {facing:.0f}°" if facing is not None else None)

    creator, rights = lk.val("Creator", "Artist", "By-line"), lk.val("Rights", "Copyright", "CopyrightNotice")
    add("Description", "Author", creator or rights, rights if creator else None)
    title, caption = lk.val("Title", "ObjectName", "Headline"), lk.val("Description", "ImageDescription", "Caption-Abstract")
    add("Description", "Caption", caption or title, title if caption and title != caption else None)
    add("Description", "Keywords", lk.val("Subject", "Keywords"))
    rating = lk.num("Rating")
    add("Description", "Rating", "★" * int(rating) if rating and 0 < rating <= 5 else None, lk.val("Label"))
    return cards


# ------------------------------------------------------------------ times

DATE_RE = re.compile(r"(\d{4})[:-](\d\d)[:-](\d\d)[ T](\d\d):(\d\d)(?::(\d\d)(?:\.\d+)?)?\s*(Z|[+-]\d\d:?\d\d)?")


def parse_time(value: str | None, zone: str | None = None) -> datetime | None:
    """ExifTool and ISO dates; a time without a zone gets `zone` (UTC as a last resort)."""
    m = DATE_RE.match((value or "").strip())
    if not m:
        return None
    z = re.fullmatch(r"([+-])(\d\d):?(\d\d)", m[7] or (zone or "").strip())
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


def span(seconds: float) -> str:
    """'14 min', '3 days', '12 years'."""
    minutes = round(seconds / 60)
    hours, days = round(minutes / 60), round(seconds / 86400)
    for n, unit in ((round(days / 365.25), "year") if days >= 730 else (0, ""), (round(days / 30.4), "month") if days >= 60 else (0, ""),
                    (days, "day") if hours >= 36 else (0, ""), (hours, "hour") if minutes >= 60 else (0, ""), (minutes, "min")):
        if n:
            return f"{n} {unit}{'s' if n != 1 and unit != 'min' else ''}"
    return "moments"


def ago(when: datetime, now: datetime | None = None) -> str:
    seconds = ((now or datetime.now(timezone.utc)) - when).total_seconds()
    return f"{span(seconds)} ago" if seconds >= 0 else f"{span(-seconds)} in the future"


# ------------------------------------------------------------------ camera settings

# maker-note tags that are data, not settings: positions, levels, sizes, versions, offsets
TECHNICAL = re.compile(
    r"Offset|Version|Levels?$|RGGB|RGBG|GRGB|Positions?$|Widths?$|Heights?$|Margin|Border|Digest|Data\d*$|Unknown|ValidArea|"
    r"BlackMask|Sensor|Linearity|WhiteLevel|BlackLevel|ImageStart|Length$|Thumbnail|Preview|Table|Info$|IFD$|Subdir|Address|"
    r"Checksum|Coefficient|Matrix|Curve|Count\d*$|Number$|ID$|Temperature\d$|Acceleromet|Pitch|Roll|Yaw", re.I)
BRANDS = ("leica", "sony", "fuji", "canon", "nikon", "panasonic")


@dataclass
class Camera:
    brand: str
    name: str
    model: str
    main: list[str]                                         # mode letter, shutter, aperture, EV, ISO
    chips: list[tuple[str, str]]
    sections: list[tuple[str, str, list[tuple[str, str, str]]]]    # id, title, rows of (label, value, tag)
    maker_notes: bool


def camera(tags: list[Tag]) -> Camera:
    maker: dict[str, Tag] = {}
    known: dict[str, Tag] = {}
    for t in sorted(tags, key=lambda t: t.copy):
        if t.binary or t.val.strip().lower() in ("", "n/a", "unknown", "none"):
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

    make = value("Make").lower()
    brand = next((b for b in BRANDS if b in make), "other").replace("fuji", "fujifilm")
    menu = MENUS[brand]
    used, sections = set(), []
    for sid, title, specs in menu["sections"]:
        rows = []
        for label, spec in specs:
            if t := find(spec):
                used.add(id(t))
                rows.append((label, t.val, f"{t.g1}:{t.name}"))
        if rows:
            sections.append((sid, title, rows))
    rest = [(t.desc, t.val, f"{t.g1}:{t.name}") for t in maker.values()
            if id(t) not in used and not TECHNICAL.search(t.name) and len(t.val) <= 80]
    if rest:
        sections.append(("other", "Other camera data", rest))

    program, ev = value("EXIF:ExposureProgram|ExposureProgram"), value("EXIF:ExposureCompensation|ExposureCompensation")
    time, f, iso = value("EXIF:ExposureTime|ExposureTime"), value("EXIF:FNumber|FNumber"), value("EXIF:ISO|ISO")
    main = [menu["modes"].get(program, ""), time, f and f"F{f}", f"EV {ev if ev not in ('', '0') else '±0'}" if time or f else "",
            iso and f"ISO {iso}"]
    chips = [("WB", "WhiteBalance|EXIF:WhiteBalance"), menu["look"], ("Metering", "EXIF:MeteringMode|MeteringMode"),
             ("Focus", "FocusMode|AFMode|AFAreaMode"), ("Drive", "ReleaseMode|DriveMode|ContinuousDrive|ShootingMode|BurstMode"),
             ("Quality", "Quality|ImageQuality|FileFormat"),
             *{"fujifilm": [("DR", "DevelopmentDynamicRange|DynamicRangeSetting")], "canon": [("ALO", "AutoLightingOptimizer")],
               "nikon": [("ADL", "ActiveD-Lighting")], "sony": [("DRO", "DynamicRangeOptimizer")]}.get(brand, []),
             ("Flash", "EXIF:Flash")]
    return Camera(brand, menu["name"], value("EXIF:Model|Model"), [m for m in main if m],
                  [(k, v) for k, spec in chips if (v := value(spec))], sections, bool(maker))


# ------------------------------------------------------------------ develop settings (Camera Raw / Lightroom)

_CRS_BOOKKEEPING = re.compile(
    r"(Process|Compatible)?Version|HasSettings|AlreadyApplied|RawFileName|.*Digest|LensProfile(Filename|Name|IsEmbedded|Setup)|"
    r"Look(UUID|Group|Supports.*|Parameters.*)|Upright.+|HDREditMode|CropConstrainToWarp|PointColors|OverrideLookVignette|"
    r"AutoWhiteVersion|JPEGHandling|CameraModelRestriction")
_LINEAR = "0, 0, 255, 255"
# settings whose untouched value is not 0 or False; several where it depends on the process version or on RAW versus JPEG
_CRS_DEFAULTS = {
    "WhiteBalance": ["As Shot"], "CameraProfile": ["Adobe Standard", "Adobe Color", "Embedded"],
    "LookName": ["Adobe Color", "Adobe Standard", ""], "LookAmount": ["1"], "Brightness": ["0", "50"], "Contrast": ["0", "25"],
    "Shadows": ["0", "5"], "Sharpness": ["0", "25", "40"], "SharpenRadius": ["1"], "SharpenDetail": ["25"],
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


def develop_changes(tags: list[Tag]) -> list[tuple[str, str]]:
    """The Camera Raw / Lightroom settings that differ from their defaults."""
    crs = [t for t in tags if t.g1 == "XMP-crs" and not t.copy]
    raw = {t.name: (t.num if t.num is not None else t.val).strip() for t in crs}
    as_shot = _same(raw.get("WhiteBalance", "As Shot"), "As Shot")
    out = []
    for t in crs:
        v = raw[t.name]
        if _CRS_BOOKKEEPING.fullmatch(t.name) or _same(v, "0") or v in ("", "False"):
            continue
        if t.name in ("ColorTemperature", "Temperature", "Tint", "IncrementalTemperature", "IncrementalTint") and as_shot:
            continue
        defaults = _CRS_DEFAULTS.get(t.name, [_LINEAR] if re.fullmatch(r"ToneCurve(PV2012)?(Red|Green|Blue)?", t.name) else [])
        if not any(_same(v, d) for d in defaults):
            out.append((t.desc, t.val if len(t.val) <= 120 else t.val[:120] + " ..."))
    return out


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


_MIME = {"jpeg": "JPEG", "tiff": "TIFF", "png": "PNG", "heic": "HEIC", "x-adobe-dng": "DNG", "dng": "DNG",
         "vnd.adobe.photoshop": "PSD", "x-photoshop": "PSD"}
_RAW = {"fuji": "Fujifilm", "arw": "Sony", "cr2": "Canon", "cr3": "Canon", "nef": "Nikon", "raf": "Fujifilm"}


def nice_formats(value: str) -> str:
    """'from image/x-fuji-raw to image/tiff' -> 'from Fujifilm RAW to TIFF'."""
    def name(m):
        raw = re.fullmatch(r"x-([a-z]+\d?)(?:-[a-z0-9]+)?", m[1])
        return _MIME.get(m[1]) or (f"{_RAW.get(raw[1], raw[1].capitalize())} RAW" if raw else m[0])
    return re.sub(r"\b(?:image|application)/([\w.+-]+)", name, value)


# Photoshop's own log (XMP-photoshop:History, when switched on in its preferences)
_STAMP = re.compile(r"(\d{4}-\d\d-\d\dT[\d:.]+(?:Z|[+-]\d\d:\d\d)?)\t(.*)")
_DESCRIPTORS = {"Set", "Make", "Move", "Invert", "Open", "Delete", "Duplicate", "Transform", "Fill", "Merge", "Flatten", "Rotate",
                "Apply", "Convert", "Place", "Rasterize"}      # start the event line under a step, not a step of their own
_MINOR = re.compile(r"(Select|Hide|Show|Exchange Swatches|Reset Swatches)\b")                              # not edits
_NOISE = {"As", "To", "Using", "At", "Type", "Make", "New", "Adjustment", "Preset Kind", "Channel", "Curve", "Model", "Settings",
          "Process Version", "Camera Profile Digest", "Lens Profile Digest", "Lens Profile File", "Resolution Unit",
          "Lens Profile Setup"}


def photoshop_log(log: str) -> list[tuple[str, str, list[tuple[str, int, list[str]]]]]:
    """(time, 'File X opened' or 'File Y saved', the edits made since the entry before)."""
    sessions, pending = [], []
    fresh = False                   # the line before was a step title still without its descriptor
    opening = False                 # inside the settings that follow 'File X opened'
    for raw in log.splitlines():
        line = raw.strip(" \r")
        if m := _STAMP.match(line):
            sessions.append((m[1], m[2], pending))
            pending, fresh, opening = [], False, True
            continue
        if not line:
            fresh = False
            continue
        head, tab, rest = line.partition("\t")
        pair = re.match(r"([A-Z][\w /&-]*?):\s+(.+)", (rest if tab else line).strip())
        detail = f"{pair[1]} {pair[2].strip('“”')}" if pair and pair[1] not in _NOISE else ""
        if tab:
            if fresh and head.split(" ")[0] in _DESCRIPTORS:
                if detail:
                    pending[-1][1].append(detail)
            elif not (opening and not pending and head == "Open"):
                pending.append((head.strip(), []))
            fresh = False
        elif re.match(r"With(out)? ", line):
            continue                # a flag of the step, not a step
        elif line.startswith("point: "):
            if pending:
                pending[-1][1].append("•" + line[7:])
        elif pair:
            if pending and detail:
                pending[-1][1].append(detail)
        elif re.fullmatch(r"[A-Z][\w/&-]*(?: [A-Z0-9“][^\t:]*)*", line):
            pending.append((line, []))
            fresh = True
    if pending and sessions:
        sessions[-1][2].extend(pending)
    return [(stamp, what, _tidy(steps)) for stamp, what, steps in sessions]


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


def timeline(tags: list[Tag], history: list[dict]) -> list[Event]:
    """The image's life in order: taken, every recorded save and conversion, Photoshop's log, the develop settings,
    the modification dates. history = the XMP edit history as ExifTool's structures."""
    first: dict[str, str] = {}
    for t in sorted(tags, key=lambda t: t.copy):
        first.setdefault(f"{t.g1}:{t.name}", t.val)

    def get(*names: str) -> str:
        return next((first[n] for n in names if first.get(n)), "")

    lk = Lookup(tags)
    xmp_zone = re.search(r"[+-]\d\d:\d\d$", get("XMP-xmp:ModifyDate"))
    zone = get("ExifIFD:OffsetTimeOriginal", "ExifIFD:OffsetTime") or (xmp_zone[0] if xmp_zone else None)
    events: list[Event] = []

    def near(t: datetime, *kinds: str) -> Event | None:     # Photoshop's log and the history note one save a moment apart
        return next((e for e in events if e.when and e.t and abs((e.t - t).total_seconds()) <= 5
                     and (not kinds or e.kind in kinds)), None)

    taken = get("Composite:SubSecDateTimeOriginal", "ExifIFD:DateTimeOriginal", "XMP-photoshop:DateCreated", "XMP-exif:DateTimeOriginal")
    t_taken = parse_time(taken, zone)
    if t_taken:
        events.append(Event(taken, "capture", "Taken", camera_name(lk) or "", lk.val("LensID", "LensModel", "Lens", "LensType") or "", t=t_taken))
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
        else:
            kind = "opened" if action == "created" else "metadata" if only_meta else "saved"
        title = {"derived": "New file made", "saved": "Metadata saved" if only_meta else "Saved"}.get(action, action.capitalize())
        events.append(Event(when, kind, title, text(step.get("SoftwareAgent", "")), formats, t=previous))

    for stamp, what, steps in photoshop_log(get("XMP-photoshop:History")):
        t, opened = parse_time(stamp, zone), what.endswith(" opened")
        name = re.split(r"[\\/]", re.sub(r"^File | (opened|saved)$", "", what))[-1]
        same = None if opened or t is None else near(t, "saved")
        if same:
            same.note, same.steps = name, steps
        else:
            events.append(Event(stamp, "opened" if opened else "saved", "Opened in Photoshop" if opened else "Saved by Photoshop",
                                note=name, steps=steps, t=t))

    if develop := develop_changes(tags):
        target = next((e for e in reversed(events) if re.search("lightroom|camera raw", e.software, re.I)), None)
        if target is None:
            target = Event("", "modified", "Developed", get("XMP-xmp:CreatorTool"))
            events.append(target)
        target.adjust = develop
        target.adjust_title = "Develop settings in the file, changed from their defaults"

    for when, offset, kind, title, software, note in (
            (get("IFD0:ModifyDate", "XMP-xmp:ModifyDate"), get("ExifIFD:OffsetTime"), "modified", "Modified",
             get("IFD0:Software", "XMP-xmp:CreatorTool"), ""),
            (get("XMP-xmp:MetadataDate"), "", "metadata", "Metadata changed", "", ""),
            (get("System:FileModifyDate"), "", "file", "File last saved", "", "on this computer; copying or downloading can reset it")):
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
