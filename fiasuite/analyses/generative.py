"""The Generative AI tool: what the file's metadata says about generative AI (the rules are in fiasuite/ailabel.py), and
the record of it that Adobe can keep online instead of in the file. That record is read only on the user's click, and only
from Adobe's address: any other address a file names stays unopened."""
from __future__ import annotations

import io
import json
import re
from datetime import datetime

import requests

from .. import ailabel
from ..core import ALERT, INFO, NOTE, WARN, Evidence, Finding, Result
from ..metaview import Tag
from .metadata import image_mime, read_metadata, run_c2pa

ADDRESS = re.compile(r"^https://cai-manifests\.adobe\.com/manifests/[A-Za-z0-9:_\-]{8,200}$")
MAX_BYTES = 5 * 1024 * 1024
TIMEOUT = 10


def address(tags: list[Tag]) -> str | None:
    """Adobe's address for this file's record, if the file names one; any other address is None."""
    for t in tags:
        if t.name == "Provenance" and t.g1 == "XMP-dcterms" and ADDRESS.match(t.val.strip()):
            return t.val.strip()
    return None


def fetch(url: str) -> bytes:
    """The record's bytes from Adobe; refuses any other address, redirects and large answers."""
    if not ADDRESS.match(url):
        raise ValueError("not Adobe's record address")
    with requests.get(url, headers={"Accept": "application/c2pa"}, timeout=TIMEOUT, allow_redirects=False, stream=True) as r:
        if r.status_code != 200:
            raise ValueError(f"Adobe answered {r.status_code}")
        if "c2pa" not in r.headers.get("Content-Type", ""):
            raise ValueError("Adobe's answer is not a record")
        data = b""
        for chunk in r.iter_content(65536):
            data += chunk
            if len(data) > MAX_BYTES:
                raise ValueError("the record is larger than 5 MB")
    return data


def read_online(ev: Evidence, url: str) -> dict:
    """Fetches the record and reads it against the file: {url, fetched, state, records, error}. records lists each manifest,
    the file's own first, with its generator and actions."""
    out = {"url": url, "fetched": datetime.now().isoformat(timespec="seconds"), "state": "", "records": [], "error": ""}
    try:
        data = fetch(url)
    except (OSError, ValueError) as exc:               # a requests exception is an OSError
        out["error"] = f"Could not fetch it: {exc}"[:200]
        return out
    try:
        import c2pa
        context = c2pa.Context(c2pa.Settings.from_dict({"verify": {"remote_manifest_fetch": False}}))
        with c2pa.Reader(image_mime(ev), io.BytesIO(ev.data), manifest_data=data, context=context) as reader:
            store = json.loads(reader.json())
    except Exception as exc:                           # unsupported format, broken record: say so, keep the address
        out["error"] = f"Could not read it: {exc}"[:200]
        return out
    out["state"] = store.get("validation_state") or ""
    active, manifests = store.get("active_manifest"), store.get("manifests") or {}
    for key in [active] + [k for k in manifests if k != active]:
        m = manifests.get(key)
        if not m:
            continue
        gen = (m.get("claim_generator_info") or [{}])[0]
        actions = []
        for a in m.get("assertions", []):
            if not a.get("label", "").startswith("c2pa.actions"):
                continue
            for x in (a.get("data") or {}).get("actions", []):
                agent, params = x.get("softwareAgent"), x.get("parameters") or {}
                actions.append({"action": x.get("action") or "", "type": x.get("digitalSourceType") or "",
                                "agent": (agent.get("name") if isinstance(agent, dict) else agent) or "",
                                "description": x.get("description") or params.get("description") or "",
                                "tool": params.get("com.adobe.tool") or ""})
        version = gen.get("version") or ""
        version = version if re.fullmatch(r"[\d.]+", version) else ""        # Google's is two build numbers
        out["records"].append({"own": key == active, "generator": " ".join(filter(None, [gen.get("name"), version])),
                               "actions": actions})
    return out


def run(ev: Evidence) -> Result:
    """Leaves the whole assessment in ev.cache["ailabel"] for the tool's page. The online record is fetched when the page's
    button asked for it (ev.cache["ai_online_asked"]) and then kept in ev.cache["ai_online"]."""
    res = Result()
    if not read_metadata(ev):
        res.findings.append(Finding(NOTE, "Not examined", "ExifTool is not installed or could not read the file: see the "
                                                          "Metadata tool."))
        return res
    tags = ev.cache["meta_tags"]
    url = address(tags)
    if url and ev.cache.pop("ai_online_asked", False):
        ev.cache["ai_online"] = read_online(ev, url)
    signed = run_c2pa(ev)
    check = {"table": signed.table, "findings": [{"title": f.title} for f in signed.findings]}
    r = ev.cache["ailabel"] = ailabel.assess(tags, check, ev.cache.get("ai_online"))

    said = r["evidence"]
    res.findings = [Finding(said["level"] or INFO, said["title"], said["text"]),
                    Finding(INFO, f"Platforms: {r['title']}", r["text"])]
    res.findings += [Finding(s["level"], s["label"], s["value"]) for s in r["signals"] if s["level"] in (ALERT, WARN)]
    res.findings += [Finding(s["level"], s["text"]) for s in r["steps"] if s["level"] in (ALERT, WARN)]
    # a file that says nothing about AI answers no question: metadata is easily removed
    res.score = {ALERT: 0.95, WARN: 0.35}.get(said["level"])

    res.table = [("--- What the file carries ---", "")] + [(s["label"], s["value"]) for s in r["signals"]]
    res.table += [("--- Where it will show ---", "")]
    res.table += [(p["name"], f"{ailabel.PLATFORM_VERDICT[p['verdict']][0]}. {p['label']}. {p['why']}") for p in r["platforms"]]
    res.table += [("Rules checked", r["rules_checked"])]
    for g in r["tags"]["groups"]:
        res.table += [(f"--- {g['title']} ---", "")] + [(row["tag"], f"{row['value']}\n{row['means']}") for row in g["rows"]]
    if r["steps"]:
        res.table += [("--- Steps in the file ---", "")] + [(s["time"] or "Step", s["text"]) for s in r["steps"]]
    return res
