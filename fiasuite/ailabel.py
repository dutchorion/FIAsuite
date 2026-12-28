"""Was generative AI involved, and will a platform or a verifier label this image as made or edited with AI?

Read from the file's tags alone; nothing here goes online. The rules follow Medatata to the letter, on purpose: the same
file has to read the same in both. What platforms read changes often: the PLATFORMS table has one line per platform with
its source, and RULES_CHECKED says when they were last looked up.

Verdicts on the label, most serious first: likely, possible, credentials (a signed record without AI), none.
"""
from __future__ import annotations

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:                                # metaview imports this module
    from .metaview import Tag


RULES_CHECKED = "17-12-2026"

IPTC = "http://cv.iptc.org/newscodes/digitalsourcetype/"
# IPTC digital source types that mean generative AI, and what they say
AI_TYPES = {
    "trainedalgorithmicmedia": ("created", "Created with generative AI"),
    "compositewithtrainedalgorithmicmedia": ("edited", "Edited with generative AI"),
    "compositesynthetic": ("edited", "Includes generative AI elements"),
}
BORDERLINE_TYPES = {"algorithmicmedia": "Made by an algorithm (not trained AI)", "algorithmicallyenhanced": "Enhanced by an algorithm"}

# Generators that are unmistakable wherever they appear (after FIAsuite's list, plus newer ones)
GENERATORS = re.compile(
    r"\b(midjourney|dall[\-·. ]?e ?[23]|stable[\- ]?diffusion|sdxl|comfyui|automatic1111|invokeai|novelai|swarmui|"
    r"adobe firefly|made with google ai|edited with google ai|apple photos clean ?up|image playground|gpt-image|"
    r"black forest labs|flux\.?[12]|flux[\- ](dev|pro|schnell|kontext)|nano banana|leonardo\.?ai|playground ai|"
    r"bing image creator|copilot designer|dreamstudio|nightcafe|craiyon|fooocus|seedream|qwen-image|"
    r"ai[\- ]generated|generative fill|galaxy ai|magic editor)\b", re.I)
# Ordinary words elsewhere ('a firefly at dusk'), meaningful only in a tag naming the software or source
GENERATORS_SOFTWARE = re.compile(r"\b(dall[\-·. ]?e|firefly|google ai|imagen ?\d|gemini|openai|chatgpt|gpt-4o|sora|"
                                 r"grok|ideogram|runway|image creator|recraft|krea|hunyuan)\b", re.I)
SOFTWARE_TAGS = {"Software", "CreatorTool", "HistorySoftwareAgent", "ProcessingSoftware", "Producer", "Credit", "Source",
                 "Artist", "Creator", "Make"}
TEXT_TAGS = {"Description", "ImageDescription", "Caption-Abstract", "UserComment", "Comment", "Title", "Headline"}
# PNG text written by image generators
GENERATOR_TEXT = {"Parameters": "Stable Diffusion (A1111, Forge)", "Prompt": "ComfyUI", "Workflow": "ComfyUI",
                  "Invokeai_metadata": "InvokeAI", "InvokeaiMetadata": "InvokeAI", "Sui_image_params": "SwarmUI",
                  "SuiImageParams": "SwarmUI", "Dream": "InvokeAI", "Sd-metadata": "Stable Diffusion"}

# Photoshop's history log (XMP-photoshop:History): steps that use generative AI, and AI steps that
# Adobe does not count as generative or that are not settled yet.
PS_GENERATIVE = re.compile(r"generative|firefly|relight|restyle|prompt to edit|recompose|remove related|harmoni[sz]e|"
                           r"generate (image|background|similar)|reference image", re.I)
PS_AI_OTHER = re.compile(r"\b(remove tool|remove|sky replacement|neural filter|denoise|super resolution|"
                         r"preserve details 2|smart portrait|super zoom|select subject|object selection)\b", re.I)
STAMP = re.compile(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d)?)(?:[+\-]\d\d:\d\d|Z)?\s+(.*)$")
STEP_NAME = re.compile(r"[A-Z][A-Za-z0-9 &'/().\-]{2,60}")
NOT_A_STEP = re.compile(r"^(with|without|as|in|to|from|using|model|settings|space|depth|resolution|name|mode|quality|"
                        r"matte|open|save|true|false|amount|radius|threshold|layer|channel|color|colour)\b", re.I)
PS_VERSION = re.compile(r"Adobe Photoshop (\d+)\.(\d+)")

# --- the platforms ---------------------------------------------------------------------------
# For each: what you'd see, and for each signal found in the file, what that platform will do.
# Signals: c2pa_created, c2pa_edited (a signed AI record), xmp_ai (IPTC field), remote (record
# kept online), watermark (soft binding), named (a generator named in text), credentials (a
# signed record without AI). A platform with "pixels" never reads metadata.
# SHOWN lists the ones the page shows.
PLATFORMS = [
    {"id": "meta", "name": "Instagram, Facebook, Threads", "label": '"AI info" in the post\'s menu',
     "on": {"xmp_ai": "likely", "c2pa_created": "possible", "c2pa_edited": "possible", "named": "possible", "watermark": "possible"},
     "why": "Meta says it reads C2PA and IPTC; tests in March 2026 saw only the XMP field act, and in Nov-Dec 2026 Instagram labelled neither a Lightroom generative Remove nor a Photoshop Generative Fill.",
     "source": "https://about.fb.com/news/2024/04/metas-approach-to-labeling-ai-generated-content-and-manipulated-media/"},
    {"id": "tiktok", "name": "TikTok", "label": '"AI-generated" label',
     "on": {"c2pa_created": "likely", "c2pa_edited": "likely", "remote": "possible", "watermark": "possible"},
     "why": "Reads C2PA; also its own detection models, which FIAsuite cannot predict.",
     "source": "https://newsroom.tiktok.com/more-ways-to-spot-shape-and-understand-ai-content?lang=en"},
    {"id": "linkedin", "name": "LinkedIn", "label": '"CR" icon; its panel says whether AI was used',
     "on": {"remote_ai": "possible", "c2pa_created": "shows", "c2pa_edited": "shows", "credentials": "credentials"},
     "why": "Shows signed C2PA records; does not read IPTC.",
     "source": "https://www.linkedin.com/help/linkedin/answer/a6282984"},
    {"id": "behance", "name": "Behance", "label": "Content Credentials panel in the viewer",
     "on": {"remote_ai": "possible", "c2pa_created": "shows", "c2pa_edited": "shows", "credentials": "credentials"},
     "why": "Shows the C2PA record, including generative AI.",
     "source": "https://help.behance.net/hc/en-us/articles/4408307775643"},
    {"id": "pinterest", "name": "Pinterest", "label": '"AI modified" on the close-up',
     "on": {"xmp_ai": "likely", "c2pa_created": "possible", "c2pa_edited": "possible", "named": "possible"},
     "why": "Reads IPTC metadata and its own classifiers; picked up OpenAI's C2PA but not Google's in tests.",
     "source": "https://help.pinterest.com/en/article/gen-ai-labels"},
    {"id": "x", "name": "X", "label": '"AI-generated content detected"',
     "on": {"remote_ai": "possible", "c2pa_created": "possible", "c2pa_edited": "possible", "xmp_ai": "possible"},
     "why": "Not documented. In a test of 25-11-2026 X labelled a Lightroom generative Remove but not a Photoshop Generative Fill; earlier tests were just as mixed.",
     "source": "https://glyndewis.com/blog/is-lightroom-labelling-your-photos-as-ai"},
    {"id": "youtube", "name": "YouTube", "label": '"Made with AI"',
     "on": {"c2pa_created": "likely"},
     "why": "Only for C2PA saying the whole item is AI; a partial edit does not qualify.",
     "source": "https://support.google.com/youtube/answer/15447836"},
    {"id": "verify", "name": "Verifiers", "label": "Adobe Inspect, C2PA verify, OpenAI verify",
     "on": {"c2pa_created": "shows", "c2pa_edited": "shows", "remote": "shows", "watermark": "possible", "credentials": "credentials"},
     "why": "Show the record; Adobe Inspect also finds a stripped record again through Adobe's cloud.",
     "source": "https://helpx.adobe.com/creative-cloud/help/cai/adobe-content-authenticitiy-inspect.html"},
    {"id": "detect", "name": "Pixel detectors", "label": "Hive, Sightengine, AI or Not", "base": "pixels", "on": {},
     "why": "Judge the pixels only; FIAsuite cannot predict them from metadata.",
     "source": "https://www.sightengine.com/docs/ai-generated-image-detection"},
]
SHOWN = ["meta", "tiktok", "linkedin", "behance", "pinterest", "x", "youtube", "verify", "detect"]
VERDICT_RANK = {"shows": 5, "likely": 4, "possible": 3, "unknown": 2, "credentials": 1, "unlikely": 0, "pixels": -1}

# what one platform will do with this file, and the colour of its chip
PLATFORM_VERDICT = {"shows": ("Will show", "alert"), "likely": ("Likely", "alert"), "possible": ("Possible", "warn"),
                    "unknown": ("Unknown", ""), "credentials": ("CR icon, no AI", "ok"), "unlikely": ("Unlikely", ""),
                    "pixels": ("Not from metadata", "")}

TITLES = {
    "likely": "Likely labelled as {what}",
    "possible": "Possibly labelled as AI",
    "credentials": "Signed record, no AI",
    "none": "No AI label expected from the metadata",
}


def _ai_type(value: str) -> tuple[str, str] | None:
    key = value.strip().rsplit("/", 1)[-1].lower()
    return AI_TYPES.get(key)


def _short(s: str, n: int = 140) -> str:
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[: n - 1] + "…"


def _split(val: str) -> list[str]:
    return [v.strip() for v in str(val).split(",") if v.strip()]


def steps_from_history(log: str) -> list[dict]:
    """Photoshop's history log as steps: {time, text, level}. Generative steps are 'alert', other
    AI-assisted steps 'warn'. Repeats of one step are counted ("Spot Healing Brush ×4")."""
    out: list[dict] = []
    for raw in str(log).replace("\r", "\n").split("\n"):
        line = raw.strip()
        if not line:
            continue
        m = STAMP.match(line)
        if m:
            when, text = m.group(1), m.group(2).strip()
            text = re.sub(r"^File (?:.*[\\/])?([^\\/]+) (opened|saved)$", lambda x: f"{x.group(2).capitalize()} {x.group(1)}", text)
            out.append({"time": when.replace("T", " ")[:16], "text": text, "level": "", "n": 1})
            continue
        name = line.split("\t", 1)[0].strip()
        if not STEP_NAME.fullmatch(name) or NOT_A_STEP.match(name) or ":" in name:
            continue
        level = "alert" if PS_GENERATIVE.search(name) else "warn" if PS_AI_OTHER.search(name) else ""
        if out and out[-1]["text"] == name and not out[-1]["time"]:
            out[-1]["n"] += 1
            continue
        out.append({"time": "", "text": name, "level": level, "n": 1})
    for s in out:
        if s["n"] > 1:
            s["text"] = f"{s['text']} ×{s['n']}"
        del s["n"]
    # "Select spot healing brush" before "Spot Healing Brush" says nothing new
    return [s for i, s in enumerate(out) if not (s["text"].lower().startswith("select ") and i + 1 < len(out)
                                                  and out[i + 1]["text"].lower().startswith(s["text"][7:].lower()))]


def assess(tags: list[Tag], c2pa_check: dict | None = None, online: dict | None = None) -> dict:
    """The AI label verdict, the signals found (one cell each), the steps and every platform."""
    by: dict[str, list[Tag]] = {}
    for t in tags:
        by.setdefault(t.name, []).append(t)

    def vals(name: str, g0: str | None = None, g1: str | None = None) -> list[str]:
        return [t.val for t in by.get(name, []) if (g0 is None or t.g0 == g0) and (g1 is None or t.g1 == g1) and t.val.strip()]

    signals: list[dict] = []
    found: set[str] = set()
    has_c2pa = any(t.g0 in ("JUMBF", "C2PA") for t in tags)

    # 1. Signed AI record (C2PA), in any manifest, also those of placed files
    c2pa_types = [v for name in ("ActionsDigitalSourceType", "DigitalSourceType") for v in vals(name, g0="JUMBF")]
    c2pa_ai = [(_ai_type(v), v) for x in c2pa_types for v in _split(x)]
    c2pa_ai = [(a, v) for a, v in c2pa_ai if a]
    disclosure = any("c2pa.ai-disclosure" in v for v in vals("JUMDLabel"))
    what = "edited with AI"
    if c2pa_ai or disclosure:
        kinds = {a[0] for a, _ in c2pa_ai}
        if "created" in kinds:
            found.add("c2pa_created")
            what = "created with AI"
        else:
            found.add("c2pa_edited")
        says = "; ".join(dict.fromkeys(a[1] for a, _ in c2pa_ai)) or "AI disclosure assertion"
        raw = c2pa_ai[0][1].replace(IPTC, "…/") if c2pa_ai else "c2pa.ai-disclosure"
        signals.append({"id": "c2pa", "level": "alert", "label": "Signed AI record (C2PA)", "value": says,
                        "tags": f"ActionsDigitalSourceType = {raw}"})

    # 2. Adobe's required disclosure
    enforced = (any(v.lower() == "true" for v in vals("TemplatesTemplateParametersComAdobeAppEnforced"))
                or "com.adobe.app-enforced" in vals("JUMDLabel"))
    # Photoshop writes com.adobe.genaiid, Camera Raw com.adobe.genAiId
    genai_id = vals("ActionsParametersComAdobeGenaiId") + vals("ActionsParametersComAdobeGenAiId")
    firefly = list(dict.fromkeys(v for x in vals("ActionsParametersComAdobeFireflyVersion") for v in _split(x)))
    if enforced or genai_id:
        signals.append({"id": "enforced", "level": "alert", "label": "Required by Adobe",
                        "value": "Yes: the Content Credentials setting does not remove it" if enforced else "A generative AI step has an Adobe id",
                        "tags": "com.adobe.app-enforced" if enforced else "ActionsParametersComAdobeGenaiId"})

    # 3. Which tool and model; who made and signed the record
    agents = list(dict.fromkeys(v for name in ("ActionsSoftwareAgentName", "ActionsSoftwareAgent") for x in vals(name) for v in _split(x)))
    if agents or firefly:
        tool = ", ".join(agents) or "Adobe Firefly"
        if firefly:
            tool += f" (Firefly {', '.join(firefly)})"
        signals.append({"id": "tool", "level": "alert" if (c2pa_ai or genai_id) else "", "label": "Tool",
                        "value": tool, "tags": "ActionsSoftwareAgentName" + (", ActionsParametersComAdobeFireflyVersion" if firefly else "")})
    gen_name = vals("Claim_Generator_InfoName")
    records = _records(tags)
    generator = records[0]["generator"] if records else ""
    signer, state, broken = _signature(c2pa_check)
    if has_c2pa:
        made = generator or "unknown software"
        if signer:
            made += f", signed by {signer}"
        if state:
            made += f" ({state})"
        signals.append({"id": "made", "level": "warn" if broken else "", "label": "Record made by", "value": made,
                        "tags": "Claim_Generator_InfoName, …Version" + ("; C2PA check: signature" if signer or state else "")})

    # 4. AI in XMP (IPTC)
    xmp_types = [v for v in vals("DigitalSourceType", g0="XMP")] + [v for v in vals("DigitalSourceType", g0="IPTC")]
    xmp_ai = [v for v in xmp_types if _ai_type(v)]
    xmp_border = [v for v in xmp_types if v.rsplit("/", 1)[-1].lower() in BORDERLINE_TYPES]
    if xmp_ai:
        found.add("xmp_ai")
        if _ai_type(xmp_ai[0])[0] == "created":
            what = "created with AI"
        signals.append({"id": "xmp", "level": "alert", "label": "AI in XMP (IPTC)", "value": _ai_type(xmp_ai[0])[1],
                        "tags": f"XMP-iptcExt:DigitalSourceType = {xmp_ai[0].replace(IPTC, '…/')}"})
    elif xmp_border:
        signals.append({"id": "xmp", "level": "warn", "label": "AI in XMP (IPTC)", "value": "Borderline: " + BORDERLINE_TYPES[xmp_border[0].rsplit('/', 1)[-1].lower()],
                        "tags": f"XMP-iptcExt:DigitalSourceType = {xmp_border[0].replace(IPTC, '…/')}"})
    else:
        signals.append({"id": "xmp", "level": "none", "label": "AI in XMP (IPTC)", "value": "Not present", "tags": "XMP-iptcExt:DigitalSourceType"})

    # 5. Record kept elsewhere: fetched from Adobe's address only, when asked to (analyses/generative.py)
    remote = vals("Provenance", g1="XMP-dcterms")
    online_ai: list[str] = []
    online_google = False
    if remote:
        found.add("remote")
        host = re.sub(r"^https?://([^/]+).*$", r"\1", remote[0])
        where = f"XMP-dcterms:Provenance = {_short(remote[0], 90)}"
        if online and online.get("records"):
            acts = [a for r in online["records"] for a in r["actions"]]
            online_ai = list(dict.fromkeys(_ai_type(a["type"])[1] for a in acts if _ai_type(a["type"])))
            said = list(dict.fromkeys(a["description"] for a in acts if a["description"] and _ai_type(a["type"])))
            gens = [r["generator"] for r in online["records"]]
            online_google = any(re.search(r"synthid|google|gemini", x, re.I) for x in said + gens)
            when = _date(online.get("fetched", ""))
            if online_ai:
                found.add("remote_ai")
                if any(_ai_type(a["type"])[0] == "created" for a in acts if _ai_type(a["type"])):
                    what = "created with AI"
                says = "; ".join(online_ai) + "." + "".join(" " + x.rstrip(".") + "." for x in said)
                signals.append({"id": "remote", "level": "alert", "label": "AI record kept online",
                                "value": f"Adobe keeps it at {host}, read {when}. It says: {says} Platforms see it only if they follow the address; verifiers do.",
                                "tags": where})
            else:
                found.discard("remote")
                found.add("credentials")
                signals.append({"id": "remote", "level": "", "label": "Record kept online",
                                "value": f"Adobe keeps it at {host}, read {when}: no AI step in it.", "tags": where})
        elif online and online.get("error"):
            signals.append({"id": "remote", "level": "warn", "label": "Record kept elsewhere",
                            "value": f"Online at {host}. {online['error']}.", "tags": where})
        else:
            unopened = "FIAsuite opens only Adobe's address." if host != "cai-manifests.adobe.com" else "Not read yet: FIAsuite asks Adobe for it only when you say so."
            signals.append({"id": "remote", "level": "warn", "label": "Record kept elsewhere",
                            "value": f"Online at {host}: a platform or verifier can fetch it, even without a record in the file. {unopened}",
                            "tags": where})
    else:
        signals.append({"id": "remote", "level": "none", "label": "Record kept elsewhere", "value": "No", "tags": "XMP-dcterms:Provenance"})

    # 6. Survives stripping: a watermark bound to the record, or a Google model's SynthID
    soft = any("soft-binding" in v or "watermark" in v.lower() for v in vals("JUMDLabel") + vals("ActionsAction"))
    google = [a for a in agents + gen_name if re.search(r"gemini|nano banana|imagen|google", a, re.I)]
    if soft:
        found.add("watermark")
        signals.append({"id": "watermark", "level": "alert", "label": "Survives stripping",
                        "value": "A watermark ties the pixels to the record: removing the metadata does not remove the label.",
                        "tags": "c2pa.soft-binding / c2pa.watermarked"})
    elif google:
        found.add("watermark")
        signals.append({"id": "watermark", "level": "warn", "label": "Survives stripping",
                        "value": f"{google[0]} made pixels: they most likely carry Google's SynthID, which FIAsuite cannot read.",
                        "tags": "ActionsSoftwareAgentName"})
    elif online_google:
        found.add("watermark")
        signals.append({"id": "watermark", "level": "warn", "label": "Survives stripping",
                        "value": "The online record says Google made pixels: they most likely carry Google's SynthID, which FIAsuite cannot read.",
                        "tags": "Online record"})
    else:
        signals.append({"id": "watermark", "level": "none", "label": "Survives stripping", "value": "No watermark named", "tags": "c2pa.soft-binding"})

    # 7. A generator named elsewhere
    named = []
    for t in tags:
        if t.g0 in ("File", "ExifTool", "Composite", "ICC_Profile", "JUMBF", "C2PA") or t.binary:
            continue
        if t.g0 == "PNG" and t.name in GENERATOR_TEXT:
            named.append((f"PNG {t.name}", GENERATOR_TEXT[t.name]))
        elif t.name in SOFTWARE_TAGS | TEXT_TAGS and (GENERATORS.search(t.val) or (t.name in SOFTWARE_TAGS and GENERATORS_SOFTWARE.search(t.val))):
            m = GENERATORS.search(t.val) or GENERATORS_SOFTWARE.search(t.val)
            named.append((f"{t.g1}:{t.name}", m.group(0)))
    if named:
        found.add("named")
        signals.append({"id": "named", "level": "alert", "label": "Generator named elsewhere",
                        "value": ", ".join(dict.fromkeys(n[1] for n in named)), "tags": ", ".join(dict.fromkeys(n[0] for n in named))[:200]})
    else:
        signals.append({"id": "named", "level": "none", "label": "Generator named elsewhere", "value": "No", "tags": "Credit, Software, Description, PNG text"})

    # 8. Photoshop version and the steps in its history log
    steps = []
    for log in vals("History", g1="XMP-photoshop"):
        steps += steps_from_history(log)
    ps = None
    for v in vals("Software") + vals("CreatorTool") + vals("HistorySoftwareAgent"):
        for m in PS_VERSION.finditer(v):
            ver = (int(m.group(1)), int(m.group(2)))
            ps = max(ps, ver) if ps else ver
    gen_steps = [s for s in steps if s["level"] == "alert"]
    if gen_steps:
        found.add("named")
        signals.append({"id": "steps", "level": "alert", "label": "Generative step in Photoshop's log",
                        "value": ", ".join(dict.fromkeys(s["text"] for s in gen_steps)), "tags": "XMP-photoshop:History"})
    if ps and ps[0] >= 28:
        signals.append({"id": "photoshop", "level": "", "label": "Saved by",
                        "value": f"Photoshop {ps[0]}.{ps[1]} (Photoshop 2027): any generative step gets a record you cannot switch off. "
                                 + ("This version has no setting to turn the generative tools off."
                                    if ps < (28, 1) else
                                    "Its generative tools can be turned off (Preferences, Generative AI, since 28.1), but the file does not say whether they were."),
                        "tags": "Software, CreatorTool, HistorySoftwareAgent"})

    # 9. Camera Raw's AI tools, from its settings: a step only, they do not change the verdict
    crs_steps = _camera_raw_steps(tags)
    crs_generative = any(s["level"] == "alert" for s in crs_steps)

    # 10. Photoshop placed the image as an untitled PNG: all a generative Remove leaves
    untitled = _untitled_png(tags, records)

    # 11. Content Credentials without AI
    if has_c2pa and not (c2pa_ai or disclosure):
        found.add("credentials")

    # verdict
    if found & {"c2pa_created", "c2pa_edited", "xmp_ai"}:
        verdict = "likely"
    elif found & {"remote", "watermark", "named"}:
        verdict = "possible"
    elif "credentials" in found:
        verdict = "credentials"
    else:
        verdict = "none"
    title = TITLES[verdict].format(what=what)
    if verdict == "likely" and gen_steps and not (c2pa_ai or xmp_ai):
        title = "Likely labelled as edited with AI"
    if verdict == "possible" and "remote_ai" in found:
        title = f"Possibly labelled as {what}: the record is online"

    platforms = []
    for p in PLATFORMS:
        v = p.get("base", "unlikely")
        for s in found:
            w = p["on"].get(s)
            if w and VERDICT_RANK[w] > VERDICT_RANK[v]:
                v = w
        platforms.append({"id": p["id"], "name": p["name"], "label": p["label"], "verdict": v, "why": p["why"],
                          "source": p["source"], "shown": p["id"] in SHOWN})

    all_steps = (_c2pa_steps(records, tags, agents, c2pa_ai, signer) + ([UNTITLED_STEP] if untitled else [])
                 + _online_steps(online) + crs_steps + steps)
    return {
        "verdict": verdict,
        "title": title,
        "text": _explain(verdict, signals, enforced, ps, crs_generative, untitled),
        "evidence": evidence(signals, all_steps),
        "signals": signals,
        "steps": all_steps,
        "platforms": platforms,
        "tags": ai_tags(tags, online),
        "rules_checked": RULES_CHECKED,
        "blind": "Pixel detectors (Hive, Sightengine, AI or Not) and invisible watermarks (SynthID, TikTok's, Meta's) are not predicted from metadata.",
    }


def evidence(signals: list[dict], steps: list[dict]) -> dict:
    """The headline: was generative AI involved? The section inspects that first; the platform labels
    come second. Red is conclusive, orange a possible sign."""
    found = [(s["level"], f"{s['label']}: {s['value'].rstrip('.')}") for s in signals if s["level"] in ("alert", "warn")]
    found += [(s["level"], s["text"].split(". ")[0].rstrip(".")) for s in steps if s["level"] in ("alert", "warn")]
    if not found:
        return {"level": "", "title": "No sign of generative AI in the metadata",
                "text": "Nothing in the metadata points to generative AI. Pixels made by AI can still carry an invisible watermark or be found by a pixel detector."}
    level = "alert" if any(lv == "alert" for lv, _ in found) else "warn"
    said = list(dict.fromkeys(t for lv, t in found if lv == level))
    return {"level": level, "title": "Generative AI: conclusive" if level == "alert" else "Generative AI: possible",
            "text": "; ".join(said[:3]) + ("; and more below" if len(said) > 3 else "") + "."}


# The AI tags under the platforms: every tag
# that points to AI or says who made the record, its exact value, what it means and who reads it.
SHORT_NAMES = {"meta": "Instagram/FB", "verify": "Verifiers"}
C2PA_MEANS = {
    "ActionsSoftwareAgent": ("The tool of each step.", True),
    "ActionsSoftwareAgentName": ("The tool of each step.", True),
    "ActionsParametersComAdobeFireflyVersion": ("The Firefly model that made the pixels.", True),
    "ActionsParametersComAdobeGenaiId": ("Adobe's id for a generative AI call; only set when Firefly made pixels.", True),
    "ActionsParametersComAdobeGenAiId": ("Adobe's id for a generative AI call; only set when Firefly made pixels.", True),
    "ActionsParametersComAdobeAcr": ("Camera Raw's name for the step.", False),
    "ActionsParametersComAdobeAcrValue": ("Camera Raw's own words for the step.", False),
    "ActionsAction": ("The steps the record lists, in order.", False),
    "ActionsParametersComAdobeTool": ("Photoshop tools named in the record.", False),
    "ActionsParametersDescription": ("Adobe's own words for those steps.", False),
    "Claim_Generator_InfoName": ("The program that made the record.", False),
    "Claim_Generator_InfoVersion": ("Its version.", False),
    "TemplatesTemplateParametersComAdobeAppEnforced": ("Adobe requires this record: the Content Credentials setting does not remove it.", True),
}
LABEL_MEANS = {
    "c2pa.signature": ("The record is signed: changing the image afterwards breaks the signature.", "", "credentials"),
    "com.adobe.app-enforced": ("Adobe requires this record: the Content Credentials setting does not remove it.", "alert", None),
    "c2pa.ai-disclosure": ("An AI disclosure: the record says AI was used.", "alert", "c2pa_edited"),
}


# Photoshop's generative Remove leaves no AI mark, only the image placed as an untitled PNG and
# edits it "couldn't recognize". Switching Content Credentials
# on after editing leaves the same, so it is a hint, never a verdict.
UNTITLED_TITLE = "Untitled Image"
UNTITLED_STEP = {"time": "", "level": "warn",
                 "text": "Photoshop could not follow some edits: it placed the image as an untitled PNG and lists them as edits it "
                         "could not recognise. Photoshop's generative Remove leaves only this trace; switching Content Credentials "
                         "on after editing leaves the same."}
UNTITLED_MEANS = ("Photoshop placed the image as an untitled PNG because it could not follow the edits. Photoshop's "
                  "generative Remove leaves only this trace; switching Content Credentials on after editing leaves the same.")


def _untitled_png(tags: list[Tag], records: list[dict]) -> Tag | None:
    """The ingredient title "Untitled Image" (a PNG, componentOf) when the file's own record has a
    c2pa.placed step, else None."""
    if not records or "c2pa.placed" not in records[0]["actions"]:
        return None
    jumbf = [t for t in tags if t.g0 in ("JUMBF", "C2PA")]
    title = next((t for t in jumbf if t.name == "Title" and t.val.strip() == UNTITLED_TITLE), None)
    png = any(t.name == "Format" and t.val.strip().lower() == "image/png" for t in jumbf)
    part = any(t.name == "Relationship" and "componentOf" in t.val for t in jumbf)
    return title if title and png and part else None


GENAI_INFO = {"clio_model_version": "The Firefly model that made the fill.", "GenAIInfoName": "The Firefly model that made the pixels.",
              "GenAIInfoTimestamp": "When Firefly made them.", "GenAIInfoUUID": "Adobe's id for that generative AI call.",
              "GenAIInfoSoftwareAgent": "The tool that called Firefly.", "GenAIInfoParameterPairs": "Adobe's parameters for that call, in pairs."}


def _readers(signal: str) -> list[dict]:
    """The platforms that act on one kind of signal, and how strongly (PLATFORMS' "on")."""
    return [{"name": SHORT_NAMES.get(p["id"], p["name"]), "verdict": p["on"][signal]}
            for p in PLATFORMS if p["id"] in SHOWN and signal in p["on"]]


def ai_tags(tags: list[Tag], online: dict | None = None) -> dict:
    """{groups: [{title, note, rows: [{level, tag, value, means, read_by}]}], absent: [...]}. read_by is
    None where platforms do not act on the tag itself, [] where no platform reads it."""
    groups: list[dict] = []

    def merged(rows_in: list[Tag]) -> list[tuple[Tag, str]]:
        # one row per tag name, its values in file order (ExifTool's own list style), repeats kept
        out: dict[tuple[str, str], list] = {}
        for t in rows_in:
            key = (t.g1, t.name)
            out.setdefault(key, [t, []])[1].append(t.val)
        return [(t, ", ".join(v)) for t, v in out.values()]

    # 1. The Content Credentials record (C2PA) inside the file
    jumbf = [t for t in tags if t.g0 in ("JUMBF", "C2PA") and t.val.strip() and not t.binary]
    rows = []
    for t, val in merged([t for t in jumbf if t.name in ("ActionsDigitalSourceType", "DigitalSourceType")]):
        ai = [(_ai_type(v), v) for v in _split(val) if _ai_type(v)]
        if ai:
            created = any(a[0] == "created" for a, _ in ai)
            means = "; ".join(dict.fromkeys(f"{a[1]} ({v.rsplit('/', 1)[-1]})" for a, v in ai))
            rows.append({"level": "alert", "tag": f"{t.g1}:{t.name}", "value": val,
                         "means": means + ". This is the value platforms act on.",
                         "read_by": _readers("c2pa_created" if created else "c2pa_edited")})
        else:
            rows.append({"level": "", "tag": f"{t.g1}:{t.name}", "value": val, "means": "The kind of source for each step; none is AI.", "read_by": None})
    record_ai = any(r["level"] == "alert" for r in rows)
    for t, val in merged([t for t in jumbf if t.name in C2PA_MEANS]):
        means, ai = C2PA_MEANS[t.name]
        if t.name == "ActionsParametersComAdobeAcrValue" and "genai" in val.lower():
            means, ai = "Camera Raw's own words for the step: it uses generative AI.", True
        if t.name == "TemplatesTemplateParametersComAdobeAppEnforced" and "true" not in val.lower():
            continue
        # the tool is AI only when the record says so; Firefly, an AI id or Adobe's requirement always are
        always = t.name not in ("ActionsSoftwareAgent", "ActionsSoftwareAgentName")
        rows.append({"level": "alert" if ai and (always or record_ai) else "",
                     "tag": f"{t.g1}:{t.name}", "value": val, "means": means, "read_by": None})
    labels = [t for t in jumbf if t.name == "JUMDLabel"]
    for name, (means, level, signal) in LABEL_MEANS.items():
        t = next((t for t in labels if t.val == name), None)
        if t:
            rows.append({"level": level, "tag": f"{t.g1}:{t.name}", "value": name, "means": means,
                         "read_by": _readers(signal) if signal else None})
    for t in labels:
        if "soft-binding" in t.val or "watermark" in t.val.lower():
            rows.append({"level": "alert", "tag": f"{t.g1}:{t.name}", "value": t.val,
                         "means": "A watermark ties the pixels to the record: removing the metadata does not remove the label.",
                         "read_by": _readers("watermark")})
            break
    untitled = _untitled_png(tags, _records(tags))
    if untitled:
        rows.append({"level": "warn", "tag": f"{untitled.g1}:{untitled.name}", "value": f"{UNTITLED_TITLE} (image/png, componentOf)",
                     "means": UNTITLED_MEANS, "read_by": [], "refs": [(untitled.g1, untitled.name, untitled.val)]})
    if rows:
        groups.append({"title": "Content Credentials record (C2PA)", "note": "inside the file", "rows": rows})

    # 2. IPTC's field in XMP (or IPTC)
    rows = []
    for t in tags:
        if t.name == "DigitalSourceType" and t.g0 in ("XMP", "IPTC") and t.val.strip():
            ai, border = _ai_type(t.val), BORDERLINE_TYPES.get(t.val.rsplit("/", 1)[-1].lower())
            rows.append({"level": "alert" if ai else "warn" if border else "", "tag": f"{t.g1}:{t.name}", "value": t.val,
                         "means": (ai[1] + ". Meta and Pinterest read this field." if ai else
                                   (border + ": not generative AI." if border else "The kind of source; not AI.")),
                         "read_by": _readers("xmp_ai") if ai else None})
    if rows:
        groups.append({"title": "IPTC field", "note": "", "rows": rows})

    # 3. A record kept online, and what Adobe's copy says
    rows = []
    for t in tags:
        if t.g1 == "XMP-dcterms" and t.name == "Provenance" and t.val.strip():
            rows.append({"level": "warn", "tag": f"{t.g1}:{t.name}", "value": t.val,
                         "means": "The address of a record kept online: a platform or verifier can fetch it.",
                         "read_by": _readers("remote")})
    if online and online.get("records"):
        for r in online["records"]:
            if r["generator"]:
                rows.append({"level": "", "tag": "online: claim_generator", "value": r["generator"],
                             "means": "The program that made this online record." if r["own"] else "Made an earlier record, or one of a placed part.", "read_by": None})
            for a in r["actions"]:
                if a["type"] and _ai_type(a["type"]):
                    rows.append({"level": "alert", "tag": "online: digitalSourceType", "value": a["type"],
                                 "means": _ai_type(a["type"])[1] + ", in Adobe's online copy.", "read_by": _readers("remote_ai")})
                if a["agent"] and _ai_type(a["type"] or ""):
                    rows.append({"level": "alert", "tag": "online: softwareAgent", "value": a["agent"], "means": "The tool of that step.", "read_by": None})
    if rows:
        groups.append({"title": "Record kept online", "note": f"read from Adobe's copy {_date(online['fetched'])}" if online and online.get("records") else "",
                       "rows": rows})

    # 4. Camera Raw's settings: no platform reads them
    crs = [t for t in tags if t.g1 == "XMP-crs" and t.val.strip()]
    rows = []
    for t, val in merged([t for t in crs if "Fill_method" in t.name and "firefly" in t.val.lower()]):
        rows.append({"level": "alert", "tag": f"{t.g1}:{t.name}", "value": val, "means": "Camera Raw's Remove filled the area with Firefly: generative AI.", "read_by": []})
    for t, val in merged([t for t in crs if "clio_model_version" in t.name or "GenAIInfo" in t.name]):
        means = next((m for k, m in GENAI_INFO.items() if t.name.endswith(k)), "Camera Raw's note of a generative AI step.")
        rows.append({"level": "alert", "tag": f"{t.g1}:{t.name}", "value": val, "means": means, "read_by": None})
    for t, val in merged([t for t in crs if t.name in ("FilterListFiltersName", "FilterListFiltersTitle")]):
        names = [label.strip() for _, label in CRS_FILTER_TITLE.findall(val)] or _split(val)
        gen = any(n in ("Distracting People Removal", "People Removal") for n in names)
        if t.name == "FilterListFiltersTitle":
            means = "The same filters, as Camera Raw titles them."
        elif gen:
            means = "Camera Raw's AI filters: Distracting People Removal is generative AI."
        else:
            means = "Camera Raw's AI filters (Enhance is Denoise, Super Resolution or Raw Details): AI, not generative."
        rows.append({"level": "alert" if gen else "", "tag": f"{t.g1}:{t.name}", "value": val, "means": means,
                     "read_by": [] if gen and t.name == "FilterListFiltersName" else None})
    for t, val in merged([t for t in crs if t.name.startswith("MaskGroupBasedCorr") and (t.name.endswith("MaskWhat") and "Mask/Image" in t.val or t.name.endswith("ModelVersion"))]):
        rows.append({"level": "", "tag": f"{t.g1}:{t.name}", "value": val,
                     "means": "AI masks (subject, sky, people…), and the model that made them." if t.name.endswith("MaskWhat") else "The version of the AI masking model.", "read_by": None})
    for t, val in merged([t for t in crs if t.name in ("LensBlurActive", "AILookActive", "AILookModelVersion") or t.name == "LookName" and any(x.name == "AILookActive" for x in crs)]):
        means = {"LensBlurActive": "Lens Blur, which works from an AI depth map.", "AILookActive": "An Adaptive profile, made by AI for this image.",
                 "AILookModelVersion": "The version of the Adaptive profile's AI model.", "LookName": "The name of that profile."}[t.name]
        rows.append({"level": "", "tag": f"{t.g1}:{t.name}", "value": val, "means": means, "read_by": None})
    if rows:
        groups.append({"title": "Camera Raw settings (XMP-crs)", "note": "not read by any platform", "rows": rows})

    # 5. Photoshop's history log: only the lines that name a generative step
    rows = []
    for t in tags:
        if t.g1 == "XMP-photoshop" and t.name == "History":
            lines = [x.strip() for x in t.val.splitlines() if PS_GENERATIVE.search(x)]
            if lines:
                rows.append({"level": "alert", "tag": f"{t.g1}:{t.name}", "value": "\n".join(dict.fromkeys(lines)),
                             "means": "The lines of Photoshop's history log that name a generative step.", "read_by": _readers("named")})
    # 6. Generators named in text, and the programs that saved it
    for t in tags:
        if t.g0 in ("File", "ExifTool", "Composite", "ICC_Profile", "JUMBF", "C2PA") or t.binary:
            continue
        if t.g0 == "PNG" and t.name in GENERATOR_TEXT:
            rows.append({"level": "alert", "tag": f"{t.g1}:{t.name}", "value": t.val, "means": f"Settings text written by {GENERATOR_TEXT[t.name]}.", "read_by": _readers("named")})
        elif t.name in SOFTWARE_TAGS | TEXT_TAGS and (m := GENERATORS.search(t.val) or (t.name in SOFTWARE_TAGS and GENERATORS_SOFTWARE.search(t.val))):
            rows.append({"level": "alert", "tag": f"{t.g1}:{t.name}", "value": t.val, "means": f"Names an AI generator: {m.group(0)}.", "read_by": _readers("named")})
        elif t.name in ("Software", "CreatorTool", "HistorySoftwareAgent") and t.val.strip():
            means = {"Software": "The program that saved it last.", "CreatorTool": "The program or camera that made it.",
                     "HistorySoftwareAgent": "The programs that saved it, oldest first."}[t.name]
            rows.append({"level": "", "tag": f"{t.g1}:{t.name}", "value": t.val, "means": means, "read_by": None})
    if rows:
        groups.append({"title": "Software and history", "note": "", "rows": rows})

    rank = {"alert": 0, "warn": 1}
    for g in groups:
        g["rows"].sort(key=lambda r: rank.get(r["level"], 2))
        # the tags each coloured row stands for, as they sit in the file (flags.py colours them in the Metadata tabs)
        for r in g["rows"]:
            if r["level"] and "refs" not in r and not r["tag"].startswith("online:"):
                g1, name = r["tag"].split(":", 1)
                r["refs"] = [(t.g1, t.name, t.val) for t in tags if t.g1 == g1 and t.name == name
                             and (name != "JUMDLabel" or t.val == r["value"])]
    labels = {t.val for t in tags if t.name == "JUMDLabel"}
    absent = []
    if not jumbf:
        absent.append("C2PA record")
    if not any(t.name == "DigitalSourceType" and t.g0 in ("XMP", "IPTC") for t in tags):
        absent.append("XMP-iptcExt:DigitalSourceType")
    if not any(t.g1 == "XMP-dcterms" and t.name == "Provenance" for t in tags):
        absent.append("XMP-dcterms:Provenance")
    if not any("soft-binding" in v or "watermark" in v.lower() for v in labels):
        absent.append("c2pa.soft-binding")
    if jumbf and "com.adobe.app-enforced" not in labels:
        absent.append("com.adobe.app-enforced")
    return {"groups": groups, "absent": absent}


def _signature(c2pa_check: dict | None) -> tuple[str, str, bool]:
    """Signer, validation state and whether the record is broken, from FIAsuite's stored C2PA check."""
    if not c2pa_check:
        return "", "", False
    table = {k: v for k, v in c2pa_check.get("table", []) if k in ("Signed by", "Validation state")}
    broken = any(f.get("title") == "Content Credentials fail validation" for f in c2pa_check.get("findings", []))
    state = "broken: the file changed after signing" if broken else (table.get("Validation state") or "").lower()
    return table.get("Signed by", ""), state, broken


ACTION_NAMES = {"c2pa.opened": "Opened", "c2pa.created": "Created", "c2pa.edited": "Edited", "c2pa.drawing": "Drawing",
                "c2pa.placed": "Placed a file", "c2pa.cropped": "Cropped", "c2pa.resized": "Resized",
                "c2pa.color_adjustments": "Colour adjustments", "c2pa.filtered": "Filtered", "c2pa.converted": "Converted",
                "c2pa.published": "Published", "c2pa.watermarked": "Watermarked", "c2pa.removed": "Removed",
                "c2pa.unknown": "Other edits", "com.adobe.combined_assets": "Composited"}
# Photoshop's names for its tools in com.adobe.tool, as Photoshop 28.0.1 writes them.
ADOBE_TOOLS = {"remove_tool": "Remove tool", "out_painting": "Generative Expand", "neuralgalleryfilters": "Neural Filters",
               "delete_layer": "Deleted a layer", "crop": "Crop", "new": "New document", "open": "Open"}


def _records(tags: list[Tag]) -> list[dict]:
    """Each signed record (C2PA manifest) in the file, the file's own (active) one first.

    ExifTool's JSON does not keep the tags of one record together, but the copies of one tag come
    in the order of the store, and the active manifest is the last one there. Each record has one
    actions list and one claim generator, so their last copies are the file's own."""
    by: dict[str, list[str]] = {}
    for t in tags:
        if t.g0 in ("JUMBF", "C2PA"):
            by.setdefault(t.name, []).append(t.val)
    actions = by.get("ActionsAction", [])
    names, vers = by.get("Claim_Generator_InfoName", []), by.get("Claim_Generator_InfoVersion", [])
    old = by.get("Claim_generator", [])
    out = []
    for k in range(len(actions) - 1, -1, -1):
        back = len(actions) - 1 - k
        name = names[len(names) - 1 - back] if back < len(names) else ""
        ver = vers[len(vers) - 1 - back] if back < len(vers) else ""
        gen = " ".join(filter(None, [name, ver if name else ""])) or (old[len(old) - 1 - back] if back < len(old) else "")
        out.append({"actions": _split(actions[k]), "generator": gen})
    if not out and (names or old):
        out.append({"actions": [], "generator": " ".join(filter(None, [names[-1], vers[-1] if vers else ""])) if names else old[-1]})
    return out


def _c2pa_steps(records: list[dict], tags: list[Tag], agents: list[str], c2pa_ai: list, signer: str) -> list[dict]:
    if not records or not records[0]["actions"]:
        return []
    own = records[0]
    line = "Signed record of this file: " + ", ".join(dict.fromkeys(ACTION_NAMES.get(a, a) for a in own["actions"]))
    by = own["generator"] or "unknown software"
    if signer:
        by += f", signed by {signer}"
    line += f"; by {by}"
    lines = [{"time": "", "text": line, "level": ""}]
    if len(records) > 1:
        n = len(records) - 1
        lines.append({"time": "", "level": "",
                      "text": f"{n} earlier record{'s' if n > 1 else ''} (earlier versions or placed parts): "
                              + "; ".join(", ".join(dict.fromkeys(ACTION_NAMES.get(a, a) for a in r["actions"])) + (f" by {r['generator']}" if r["generator"] else "")
                                          for r in records[1:])})
    tools = [ADOBE_TOOLS.get(x, x.replace("_", " ")) for t in tags if t.g0 in ("JUMBF", "C2PA") and t.name == "ActionsParametersComAdobeTool"
             for x in _split(t.val) if x not in ("new", "open")]
    if tools:
        lines.append({"time": "", "text": "Photoshop tools named in the record: " + ", ".join(dict.fromkeys(tools)), "level": ""})
    # Camera Raw names its steps in com.adobe.acr ("Healing") and what changed in com.adobe.acr.value
    acr = [x for t in tags if t.g0 in ("JUMBF", "C2PA") and t.name == "ActionsParametersComAdobeAcr" for x in _split(t.val)]
    if acr:
        uses_ai = any("genai" in t.val.lower() for t in tags if t.g0 in ("JUMBF", "C2PA") and t.name == "ActionsParametersComAdobeAcrValue")
        lines.append({"time": "", "level": "",
                      "text": "Camera Raw steps named in the record: " + ", ".join(dict.fromkeys(acr)) + (" (uses generative AI)" if uses_ai else "")})
    if c2pa_ai:
        lines.append({"time": "", "level": "alert",
                      "text": "Generative AI in the record" + (": " + ", ".join(agents) if agents else "")})
    return lines


# Camera Raw's filters (XMP-crs FilterList…Title), as Camera Raw 19.0.1 writes them.
# Distracting People Removal carries a generative AI id; the others do not.
CRS_FILTERS = {"PeopleRemoval": "Distracting People Removal", "ReflectionRemoval": "Reflection Removal",
               "Title/Denoise": "Denoise", "Title/SuperRes": "Super Resolution", "Title/RawDetails": "Raw Details"}
CRS_FILTER_TITLE = re.compile(r"\$\$\$/CRaw/Filter/([^=]+)=([^,]+)")
CRS_NOT_GENERATIVE = {"Reflection Removal", "Denoise", "Super Resolution", "Raw Details"}


def _camera_raw_steps(tags: list[Tag]) -> list[dict]:
    """Camera Raw's AI tools, from its settings (XMP-crs). Save As keeps these settings, Export As
    drops them, and Camera Raw's steps never reach Photoshop's signed record. No platform is known
    to read them, so they do not change the verdict."""
    crs = [t for t in tags if t.g1 == "XMP-crs" and t.val.strip()]
    if not crs:
        return []

    def has(name_test, value_test) -> bool:
        return any(name_test(t.name) and value_test(t.val) for t in crs)

    generative: list[str] = []
    other: list[str] = []
    if has(lambda n: n.startswith("RetouchArea") and "Fill_method" in n, lambda v: "firefly" in v.lower()):
        generative.append("Generative Remove (Firefly)")
    filters = []
    for t in crs:
        if t.name == "FilterListFiltersTitle":
            for key, label in CRS_FILTER_TITLE.findall(t.val):
                filters.append(next((v for k, v in CRS_FILTERS.items() if k in key), label.strip()))
    if not filters:
        filters = [n for t in crs if t.name == "FilterListFiltersName" for n in _split(t.val) if n != "Enhance"]
    genai = has(lambda n: "GenAIInfo" in n, lambda v: True)
    for f in dict.fromkeys(filters):
        if f == "Distracting People Removal" or (genai and f not in CRS_NOT_GENERATIVE):
            generative.append(f + (" (Firefly)" if genai else ""))
        else:
            other.append(f)
    if has(lambda n: n.startswith("MaskGroupBasedCorr") and n.endswith("MaskWhat"), lambda v: "Mask/Image" in v):
        other.append("AI masks")
    if has(lambda n: n == "LensBlurActive", lambda v: "True" in _split(v)):
        other.append("Lens Blur")
    if has(lambda n: n == "AILookActive", lambda v: "True" in _split(v)):
        look = [t.val for t in crs if t.name == "LookName"]
        other.append(look[0] if look else "Adaptive profile")
    lines = []
    if generative:
        lines.append({"time": "", "level": "alert",
                      "text": "Camera Raw used generative AI: " + ", ".join(generative)
                              + ". Platforms do not read Camera Raw's settings, but anyone reading the metadata can see it."})
    if other:
        lines.append({"time": "", "level": "", "text": "Camera Raw AI tools: " + ", ".join(other)})
    return lines


def _date(iso_time: str) -> str:
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", iso_time or "")
    return f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else "earlier"


def _online_steps(online: dict | None) -> list[dict]:
    if not online or not online.get("records"):
        return []
    lines = []
    for r in online["records"]:
        if not r["actions"]:
            continue
        head = "Online record of this file: " if r["own"] else "Online, earlier record or placed part: "
        text = head + ", ".join(dict.fromkeys(ACTION_NAMES.get(a["action"], a["action"]) for a in r["actions"]))
        tools = [ADOBE_TOOLS.get(a["tool"], a["tool"].replace("_", " ")) for a in r["actions"] if a["tool"] and a["tool"] not in ("new", "open")]
        if tools:
            text += "; tools: " + ", ".join(dict.fromkeys(tools))
        said = [a["description"] for a in r["actions"] if a["description"] and _ai_type(a["type"])]
        ai = any(_ai_type(a["type"]) for a in r["actions"])
        agents = [a["agent"] for a in r["actions"] if a["agent"] and _ai_type(a["type"])]
        if ai:
            text += "; generative AI" + (": " + ", ".join(x.rstrip(".") for x in dict.fromkeys(said + agents)) if said or agents else "")
        by = r["generator"] or "unknown software"
        if r["own"] and online.get("state"):
            by += f" ({online['state'].lower()})"
        lines.append({"time": "", "text": f"{text}; by {by}", "level": "alert" if ai else ""})
    return lines


def _explain(verdict: str, signals: list[dict], enforced: bool, ps, crs_generative: bool = False, untitled=None) -> str:
    by = {s["id"]: s for s in signals}
    if verdict == "likely":
        bits = []
        if "c2pa" in by:
            bits.append("a signed record says: " + by["c2pa"]["value"])
        if by.get("xmp", {}).get("level") == "alert":
            bits.append("the XMP field says: " + by["xmp"]["value"])
        if "tool" in by and by["tool"]["level"] == "alert":
            bits.append("tool: " + by["tool"]["value"])
        text = "; ".join(bits)
        text = text[:1].upper() + text[1:] + "."
        if enforced:
            text += " Adobe adds it by law, so the Content Credentials setting does not remove it."
        return text
    if verdict == "possible" and by.get("remote", {}).get("level") == "alert":
        text = "The file holds no AI record, only Adobe's address for one. " + by["remote"]["value"]
        if by.get("watermark", {}).get("level") == "warn":
            text += " " + by["watermark"]["value"]
        return text
    if verdict == "possible":
        return "No signed AI record, but " + "; ".join(s["label"].lower() + ": " + s["value"].rstrip(".") for s in signals
                                                     if s["id"] in ("remote", "watermark", "named", "steps") and s["level"] in ("alert", "warn")) + "."
    if verdict == "credentials":
        text = "The file carries a signed record without any AI step: LinkedIn and Behance show the CR icon, saying no AI was used."
        if untitled:
            text += (" Photoshop also placed the image as an untitled PNG, the only trace a generative Remove leaves"
                     " (switching Content Credentials on after editing looks the same).")
        return text
    text = "No AI record, AI field or generator name in the file."
    if crs_generative:
        text += " Camera Raw's generative AI never reaches Photoshop's record: only Camera Raw's settings show it."
    elif ps and ps[0] >= 28:
        text += f" Saved by Photoshop {ps[0]}.{ps[1]}: a generative step would have added a record."
    return text
