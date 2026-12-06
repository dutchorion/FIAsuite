# Photoshop 2027 (28.x) test plan: generative records and forensic signals

Goal: find out, by measurement, which Photoshop 28 tools leave a generative-AI record in a delivered file, whether the
record survives deleting the layer and the various export paths, and what FIAsuite and the reference checkers report.
The results are what you advise clients from.

## What is known and what is not (research, 6 Dec 2026)

Confirmed:
- The New York Times told contributing photographers on assignment to avoid Photoshop 2027 (28.0.0 and later). Its reason:
  some functions use generative AI "in ways that may not be apparent to users", which can label photos as AI-generated
  (CineD, PetaPixel 24 Nov 2026; NYT spokesperson to The Verge).
- Adobe's labelling FAQ (Aug 2026, quoted second-hand): C2PA metadata is attached automatically when "qualifying
  generative AI tools" are used; this cannot be turned off; traditional AI features are excluded. This is separate from
  the optional per-document Content Credentials setting.
- New 28.0 features exist: Remove with "remove related elements" (shadows, reflections), Generative Upscale (Firefly
  Upscaler 2, Topaz Gigapixel and Bloom), Relight (up to three lights), Generative Restyle, Prompt to Edit, Generative
  Recompose (possibly beta only).

Not confirmed. **This is what you are testing:**
1. Which tools trigger the record. Adobe publishes no list. Remove (Auto) and Relight are disputed.
2. Whether the record stays after the generated layer is deleted. Only a forum report says so.
3. What exactly is written: action names, `digitalSourceType` value, `softwareAgent`, description.
4. Where it is stored: embedded in the file, kept on Adobe's server with a link in the file, or both. Also whether a
   TrustMark invisible watermark is added.
5. Which file formats carry it (JPEG, PNG, TIFF, PSD) and whether Export As with metadata "None" strips it.
6. Whether 27.x writes the same record. One release note suggests 27.2 to 27.7 already applied credentials.
7. Whether the "Enhance Edge", Harmonize and 3D Rotate tools and the Gemini, GPT and FLUX partner models in Prompt to
   Edit exist in your build. The source document lists them, but no source confirmed them.

## Setup

- Two installs: Photoshop 27.11.1 (2026, the version NYT points to) and 28.0.x (2027). Write down the exact builds from
  Help > System Info.
- One RAW file as ground truth. Use a scene with sky, skin, fabric, a reflective surface and one clear shadow. Add a
  second RAW from another camera for case 6.
- Record keeping: one folder per test case, e.g. `T03-remove-auto-10px/`, holding the exports, the screenshots of the
  History panel and the three reports below.
- For every export, run these three checks:
  1. FIAsuite: open the file and run all tools. Save the report (PDF/HTML) into the case folder.
  2. `c2patool <file> --detailed > c2pa.json` (CAI command-line tool). An error saying "no manifest" is a result too.
  3. `exiftool -a -u -G1 -JUMBF:all -XMP:all <file> > exif.txt`
  4. Optional: upload to https://contentcredentials.org/verify and take a screenshot. Only do this for test files: it
     sends the file to a third party.
- Network: run FIAsuite offline. It names a cloud manifest link but does not fetch it. Note the link and open it by
  hand.

## Standard export set (do this for every case unless it says otherwise)

| Code | How | Why |
| :--- | :--- | :--- |
| E1 | File > Save a Copy > JPEG q10 | Most common delivery path |
| E2 | File > Export > Export As > JPEG, metadata "Copyright and Contact Info" | Typical agency setting |
| E3 | Export As > JPEG, metadata "None" | Does the record survive "strip all"? |
| E4 | Save as PSD, reopen, Save a Copy JPEG | Does the record travel inside the PSD? |
| E5 | Save a Copy > TIFF and PNG | Formats other than JPEG |

Run each set twice: once with the document's Content Credentials setting off and once with it on (Window > Content
Credentials). The automatic record should appear even when the setting is off; that is one of the things to confirm.

## Test cases

For each case fill in the results table at the end.

| # | Case | Steps in Photoshop | Question it answers | What to look for |
| :- | :--- | :--- | :--- | :--- |
| 1 | Control, 27.11.1 | Open RAW in 27.11.1. Curves, crop, Spot Healing (Content-Aware), Clone Stamp. Export set. | Baseline: do traditional edits stay unflagged? | No generative action. FIAsuite AI axis "No indication". Software trail says 27.11. |
| 2 | Control, 28.0 | The same edits in 28.0 | Does 28.0 flag anything without generative tools? | Same as case 1, plus FIAsuite note "Saved by Photoshop 2027 (28.x)". Any C2PA here would be a significant finding. |
| 3a | Remove, Auto, small | Remove tool, mode Auto, one 10 px dust spot | Can a dust spot label a photo? | Generative record yes or no. Note what Auto chose, if Photoshop shows it. |
| 3b | Remove, Auto, large | Remove tool Auto on an object of about 300 px | The same at a size where generative fill is likely | As 3a |
| 3c | Remove, "No generative AI" mode | The same spot and object with generative mode explicitly off | Is there a safe setting? | Should have no record. |
| 3d | Remove related elements | Remove an object together with its shadow or reflection | The new 28.0 function | Record yes or no |
| 4 | Deleted layer | Generative Fill on a new layer, delete the layer, export (pixels identical to case 2) | Does the record persist? | A generative record with zero changed pixels. Compare file hashes of the pixels with case 2 (FIAsuite Compare tool with case 2 as reference). |
| 4b | Undo instead of delete | Generative Fill, then Ctrl+Z or History step back, export | Does undo clear it? | As case 4 |
| 4c | Revert / new document | Generative Fill, File > Revert; or copy the pixels into a new document | What actually clears the record | Record yes or no |
| 5 | Generative Fill and Expand, explicit | Generative Fill on a sign; Expand the canvas by 20% | Reference positive | `compositeWithTrainedAlgorithmicMedia` expected. FIAsuite red C2PA finding plus "How to read a generative record". |
| 6 | Generative Upscale | Firefly Upscaler 2, Topaz Gigapixel, Topaz Bloom, each 2x | Do upscalers count as generative? Which source type? | `compositeWithTrainedAlgorithmicMedia` or `algorithmicallyEnhanced`. FIAsuite shows the second as "algorithmic enhancement", not AI generation. |
| 7 | Neural Filters / denoise | Camera Raw AI Denoise; Neural Filters (Skin Smoothing, Super Zoom) | "Traditional AI": should not count | Expect no record. A record here matters a lot for clients. |
| 8 | Relight | Add 1 and then 2 light sources | Disputed tool | Record yes or no. Strip the metadata (E3) and see whether FIAsuite noise, PRNU, ELA and AI detectors react. |
| 9 | Restyle / Prompt to Edit | Same prompt with each available model (Firefly Image 5, partner models if present) | Record per model; does the classifier generalise? | `softwareAgent` per model. E3 exports: FIAsuite AI detector scores per model. |
| 10 | Recompose | Change the aspect ratio with Generative Recompose (if present) | Beta tool or released? | Record yes or no |
| 11 | Masking | Select Subject, Select and Mask with Refine Hair, and "Enhance Edge" if present | Selection tools (no pixels added) | Expect no record |
| 12 | Laundering | Case 5 file: E3 strip, then screenshot, then re-save in another app | Fallback when C2PA is gone | FIAsuite should say "No Content Credentials, absence proves nothing" and not "authentic". Check whether TrustMark finds a watermark (that would show Adobe adds one). |
| 13 | Cloud credentials | Any file from cases 5 and 8 | Is the manifest embedded or only linked? | FIAsuite "Content Credentials stored online only", or `c2patool` reporting a remote manifest; XMP `dcterms:provenance`. |
| 14 | 27.x comparison | Repeat cases 4 and 5 in 27.11.1 | Is this new in 28.0 at all? | If 27.11.1 writes the same record, "stay on 27.11.1" is no protection. |
| 15 | Lightroom / ACR round trip | Case 5 file opened in Lightroom Classic and exported | Do other Adobe apps keep or strip it? | Record yes or no |

## Pixel forensics (metadata stripped, E3 exports)

For cases 3a, 3b, 5, 6, 8 and 9, run FIAsuite with the case 2 export as reference and record:
- the Compare tool: is the edited region found?
- ELA, Noise map, PRNU (with the camera fingerprint from 20 other frames of the same camera), Clone and Resampling:
  which tools flag the region?
- the AI detectors (local and online if used): score per case.
- the smallest Remove patch that any tool still finds (repeat 3a at 10, 30, 100 and 300 px).

## Results table (one row per case and export)

| Case | Export | PS build | CC setting | Generative record? | Source type | softwareAgent / description | Embedded / remote | TrustMark | FIAsuite AI axis | FIAsuite edit axis | Verify site | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | E1 | 27.11.1 | off | | | | | | | | | |

## Turning results into client advice

Fill in from the results; do not advise before the matrix is done.
- **Safe tools in 28.x** (cases with no record in any export): ...
- **Tools that label the photo** (record present): ...
- **Does deleting or undoing clear it** (cases 4 to 4c): ...
- **Does stripping on export remove it** (E3, case 12): if yes, say so plainly, but tell clients that stripping
  credentials is itself a red flag for some publishers, and that a later TrustMark lookup may bring it back.
- **Is 27.11.1 a real fallback** (case 14): ...
- **What a client receiving a flagged photo should do**: open it in FIAsuite; a generative record plus no
  local-manipulation finding and a matching ingredient thumbnail most likely means a minor retouch, not a synthetic image.
  Ask the photographer for the RAW and the PSD with its History.

## Sources

- CineD: NYT tells freelancers to avoid Photoshop 2027:
  https://www.cined.com/new-york-times-photoshop-2027-freelance-photographers-generative-ai-c2pa-metadata/
- PetaPixel, 24 Nov 2026: https://petapixel.com/2026/11/24/new-york-times-prohibits-photographers-from-using-photoshop-2027/
- PhotoWorkout: https://www.photoworkout.com/nyt-photoshop-2027-ai-label/
- Photoshop 28 features: https://www.lookslikefilm.com/2026/11/23/photoshop-28-new-features-guide/
- Photoshop release notes: https://helpx.adobe.com/photoshop/desktop/whats-new/photoshop-on-desktop-release-notes.html
- IPTC digital source types: https://cv.iptc.org/newscodes/digitalsourcetype/
- c2patool: https://github.com/contentauth/c2pa-rs/tree/main/cli
