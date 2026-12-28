"""Per-tool guide shown by the "How to read this" button: what the output shows, how to interpret it, what the
options do, what causes false alarms, and where the technique comes from. Every link was checked to resolve to
the named source (DOIs against Crossref)."""
from __future__ import annotations

import html
from pathlib import Path

from .guide_cases import CASES, EXTRA_OPTIONS, EXTRA_PITFALLS, EXTRA_READ, EXTRA_SOURCES, NEW_TOOLS

EXAMPLES = Path(__file__).parent / "guide_examples"   # pictures for the cases, made by tools/make_guide_examples.py

# shared references
FARID_BOOK = ("H. Farid, Photo Forensics, MIT Press 2016 (book)", "https://mitpress.mit.edu/9780262537001/photo-forensics/")
FARID_REVIEW = ("H. Farid, Image Forensics, Annual Review of Vision Science 2019",
                "https://www.annualreviews.org/content/journals/10.1146/annurev-vision-091718-014827")
FORENSICALLY = ("J. Wagner, Forensically - the web tool these views follow", "https://29a.ch/photo-forensics/")
FORENSICALLY_BLOG = ("J. Wagner, Forensically, Photo Forensics for the Web (explanations)",
                     "https://29a.ch/2015/08/16/forensically-photo-forensics-for-the-web")
BENCHMARK = ("Benchmark of 23 open AI-image detectors on 291 generators (2026)", "https://arxiv.org/abs/2602.07814")

GUIDE: dict[str, dict] = {
    "metadata": {
        "what": "Everything ExifTool can read from the file (camera, software, dates, GPS, XMP edit history, PNG text "
                "chunks), followed by consistency rules applied to it.",
        "read": ["Red findings are declarations of AI generation: an IPTC DigitalSourceType of 'trainedAlgorithmicMedia', "
                 "a Stable Diffusion parameter block in a PNG, or a generator named in a software or credit tag.",
                 "Orange: an image editor in the software trail, or Photoshop 'DocumentAncestors' - the list of files "
                 "whose content was pasted in, a direct trace of compositing.",
                 "Yellow: modified after capture or dated before it, MakerNotes missing, pixel size differing from the EXIF "
                 "size, or no camera metadata at all.",
                 "The cards on top summarise the shot. Under them, All data holds every tag per group (hover a name for the "
                 "ExifTool tag and raw value), Camera the settings arranged like the camera's own menus, Timeline the dates "
                 "and edit steps in order, and Checks the findings. The filter works on the open tab.",
                 "Compare DateTimeOriginal, CreateDate and ModifyDate; look at Software, CreatorTool and the XMP History "
                 "entries."],
        "pitfalls": ["Metadata is trivially edited or removed. Its absence is normal for anything that passed through "
                     "social media or a messenger and proves nothing.",
                     "An editor in the trail shows opportunity, not manipulation: exporting a RAW file also leaves one."],
        "sources": [("ExifTool by Phil Harvey", "https://exiftool.org/"),
                    ("ExifTool tag names (what each tag means)", "https://exiftool.org/TagNames/"),
                    ("IPTC Digital Source Type vocabulary (AI declarations)", "https://cv.iptc.org/newscodes/digitalsourcetype/"),
                    FARID_BOOK],
    },
    "ailabel": {
        "what": "Shows whether generative AI was involved, from the metadata: red when the file says so for certain, orange when "
                "something might point to it. Under it, whether platforms and verifiers will label the image as AI. Since August "
                "2026 Adobe adds a signed C2PA record to every file with a generative AI step (Photoshop 27.x and 28.0, "
                "Lightroom); it cannot be switched off.",
        "read": ["Red is conclusive evidence of generative AI (a signed AI record, the IPTC field, a generator named in the file, "
                 "Camera Raw's Firefly fill), orange a possible sign (the untitled PNG Photoshop's generative Remove leaves, a "
                 "record kept online).",
                 "SynthID and Sightengine open in your browser: upload the image there to check its pixels, which the metadata "
                 "cannot show.",
                 "'Required by Adobe' means the record carries com.adobe.app.enforced: the Content Credentials setting in "
                 "Photoshop does not remove it.",
                 "'AI metadata in the file' lists the exact tags behind the verdict: the tag's name, its full value, what it means, "
                 "and which platforms act on it (red: shows or likely, orange: possible).",
                 "'Steps in the file' come from the signed record, Camera Raw's settings and Photoshop's history log; red and "
                 "orange ones point to generative AI, whether platforms read them or not.",
                 "A signed record without AI is good news: LinkedIn and Behance show the CR icon and say no AI was used."],
        "pitfalls": ["Finding nothing proves nothing: metadata is easily removed. The tool then does not count in the verdict.",
                     "Platforms read the file you upload and change their rules often; each line has a source, and the page says "
                     "when the rules were last checked.",
                     "Meta says it reads C2PA, but tests in March 2026 saw Instagram act only on the XMP field, and in Nov-Dec "
                     "2026 it labelled neither a Lightroom generative Remove nor a Photoshop Generative Fill.",
                     "Pixel detectors (Hive, Sightengine, AI or Not) and invisible watermarks (Google's SynthID, TikTok's, "
                     "Meta's) are not predicted from metadata.",
                     "Photoshop can leave only the address of a record that Adobe keeps online. FIAsuite reads it when you press "
                     "the button, and only from Adobe (cai-manifests.adobe.com); the image is not sent. Platforms see such a "
                     "record only if they follow the address."],
        "sources": [("Adobe: AI content labelling FAQ",
                     "https://helpx.adobe.com/creative-cloud/apps/generative-ai/ai-content-labeling-faq.html"),
                    ("IPTC: AI disclosure on social media (2026)",
                     "https://iptc.org/news/ai-disclosure-on-social-media-a-work-in-progress/"),
                    ("IPTC digital source types", "https://cv.iptc.org/newscodes/digitalsourcetype/"),
                    ("C2PA specification 2.2",
                     "https://spec.c2pa.org/specifications/specifications/2.2/specs/C2PA_Specification.html")],
    },
    "c2pa": {
        "what": "Reads the C2PA manifest (Content Credentials) embedded in the file and validates its cryptographic "
                "signature locally.",
        "read": ["'Claim generator' and 'Signed by' say which tool produced the file and whose certificate vouches for it.",
                 "Each 'Action' is a recorded step. 'c2pa.created' with a digital source type of trainedAlgorithmicMedia "
                 "is a signed statement that the image was generated by AI; 'compositeWithTrainedAlgorithmicMedia' "
                 "means parts of it were (generative fill).",
                 "'Content Credentials fail validation' means the pixels or metadata changed after signing.",
                 "'Trust list' names who vouches for the signer: the official C2PA Trust List, the interim list "
                 "frozen on 1 January 2026 (still valid, older signers), or none (a certificate anyone could make). "
                 "Both lists are bundled; nothing is downloaded."],
        "pitfalls": ["Most images carry no manifest, and re-saving or uploading usually strips it: absence means nothing.",
                     "A valid signature proves who signed and that nothing changed since - not that the scene is real.",
                     "Photoshop 2027 (28.x) records any use of a generative tool automatically, also small retouches "
                     "with Remove, and keeps the record when the generated layer is deleted. A generative record shows "
                     "the tool was used, not that the picture is synthetic: check which area changed.",
                     "Credentials kept only on a server (a link instead of a manifest) are named but not downloaded."],
        "sources": [("C2PA - Coalition for Content Provenance and Authenticity", "https://c2pa.org/"),
                    ("Content Credentials Verify (the reference web checker)", "https://contentcredentials.org/verify"),
                    ("c2pa-python, the library used here", "https://opensource.contentauthenticity.org/docs/c2pa-python/")],
    },
    "computational": {
        "what": "A smartphone photo is rarely one exposure. By default phones merge a burst of frames (Smart HDR, "
                "HDR+, multi-frame processing), stack frames in low light (Night mode, Night Sight), crop and enlarge "
                "when zooming (digital zoom, multi-frame super-resolution, and on some models generative AI zoom), "
                "blur the background from a depth map (portrait mode, bokeh) and apply AI scene enhancement. This "
                "check names the default processing of the phone that took the picture and lists every trace of it "
                "recorded in the file.",
        "read": ["The table goes section by section - device, camera module, exposure, camera mode, multi-frame and "
                 "HDR, depth and portrait, zoom, scene and style processing, embedded media, and the model's default "
                 "processing. Each row names the ExifTool tag, its value and what it means; rows marked [evidence] "
                 "prove computational capture.",
                 "Examples of what it can tell: which camera module took the picture (ultra-wide, main, telephoto, "
                 "front) from the lens name and the 35 mm-equivalent focal length; how many frames were merged (Pixel "
                 "FrameCount, EXIF CompositeImageCount); the Photographic Style preset on an iPhone; a long handheld "
                 "exposure or low light that points to night stacking; a Live Photo or motion-photo video recorded "
                 "around the shot.",
                 "'Smartphone with computational photography by default': the camera model is a phone that merges "
                 "frames for every photo.",
                 "'Computational capture recorded in the file': concrete traces, each with the tag it comes from - "
                 "EXIF CompositeImage (with the number of source frames), iOS HDR and Portrait renderings, Apple's and "
                 "Google's HDR records, embedded depth maps, gain maps, digital zoom, the IPTC 'computational "
                 "capture' declaration and Samsung's capture records.",
                 "Both are orange: a reason to review, not a finding of manipulation. The pixels were computed by the "
                 "camera, so treat fine detail, texture and noise with care, and prefer the original file.",
                 "Merged, sharpened, depth-blurred or enlarged pixels can make the noise, CFA, resampling and ELA "
                 "tools and the AI detectors respond. Read their results with this in mind."],
        "pitfalls": ["Almost every smartphone sold since 2018 merges frames by default, so almost every phone photo "
                     "is flagged. The flag says how the picture was made, not that it is false.",
                     "Without camera metadata (stripped by most platforms) nothing can be said either way.",
                     "Generative zoom (Pixel 10 Pro Pro Res Zoom beyond 30x) and Samsung's AI moon enhancement add "
                     "detail the sensor did not record. The C2PA tool shows Google's signed 'edited with AI' label "
                     "where it survives.",
                     "Brand-level defaults for makers other than Apple, Google and Samsung are general industry "
                     "practice, not checked model by model."],
        "sources": [("IPTC Digital Source Type: multi-frame computational capture",
                     "https://cv.iptc.org/newscodes/digitalsourcetype/computationalCapture"),
                    ("Google Research: every HDR+ photo is a composite of a burst",
                     "https://research.google/blog/introducing-the-hdr-burst-photography-dataset/"),
                    ("Samsung: how Galaxy cameras combine super-resolution and AI for the moon",
                     "https://www.samsungmobilepress.com/feature-stories/how-samsung-galaxy-cameras-combine-super-"
                     "resolution-technologies-with-ai-technology-to-produce-high-quality-images-of-the-moon"),
                    ("PhoneArena: Pixel 10 Pro Res Zoom - when is a photo not a photo anymore?",
                     "https://www.phonearena.com/news/pixel-10-pro-res-zoom-when-is-a-photo-not-a-photo-anymore_id173458"),
                    ("Gigazine: Google Pixel 10 attaches C2PA Content Credentials",
                     "https://gigazine.net/gsc_news/en/20250830-google-pixel-10-c2pa"),
                    ("Macworld: Deep Fusion and Smart HDR on the iPhone 11",
                     "https://www.macworld.com/article/233656/how-to-enable-or-disable-deep-fusion-and-smart-hdr-on-the-iphone-11.html"),
                    ("ExifTool tag names (EXIF CompositeImage, CustomRendered; Apple, Google, Samsung)",
                     "https://exiftool.org/TagNames/"),
                    ("ExifTool sample images, used to check the tags on real phone files",
                     "https://exiftool.org/sample_images.html")],
    },
    "trustmark": {
        "what": "Decodes Adobe TrustMark, an open invisible watermark (MIT licence) that the C2PA lists as a 'soft "
                "binding': an identifier hidden in the pixels. Unlike a C2PA manifest it survives metadata stripping, "
                "re-saving and moderate JPEG compression, so a file's Content Credentials can be looked up again by it "
                "('durable Content Credentials').",
        "read": ["All four published decoders run: variant Q (the default), P (low visibility), C (compact) and B "
                 "(close to Q). Variants are not interchangeable; a mark is reported by the decoder that matches it. "
                 "The C2PA list also names a variant F, whose decoder Adobe has not published.",
                 "A mark counts only when its error correction is valid AND the decoder's signal is strong. Signal "
                 "strength is the network's average confidence per bit: marked images read about 5-9, unmarked ones "
                 "below about 2.",
                 "The payload is an identifier chosen by whoever embedded it, shown in hex (and as text when it looks "
                 "like words). Only that party's repository can turn it back into Content Credentials.",
                 "A watermark together with a missing or invalid C2PA manifest means the metadata was removed or the "
                 "file was changed after watermarking."],
        "pitfalls": ["Absence means nothing: few services embed TrustMark, and strong cropping or resizing removes it. "
                     "Variant P trades robustness for invisibility: in a small JPEG even Adobe's own decoder misses it.",
                     "Adobe's own reference decoder accepts any bit pattern its error correction can repair; on 202 "
                     "unmarked images that gave 14 false hits. FIASuite therefore also requires a strong signal, which "
                     "rejected all of them.",
                     "The BCH_SUPER schema is also TrustMark's 'signpost' to a second watermark from another vendor. Its "
                     "payload layout is not documented; a registry name shown for it is a lead, not a decoded fact.",
                     "A watermark says the file passed through software that embeds it. It says nothing about whether "
                     "the scene is real or AI-generated."],
        "sources": [("Adobe TrustMark (code, models, MIT licence)", "https://github.com/adobe/trustmark"),
                    ("T. Bui, S. Agarwal, J. Collomosse, TrustMark: Universal Watermarking for Arbitrary Resolution "
                     "Images (2023)", "https://arxiv.org/abs/2311.18297"),
                    ("Content Authenticity Initiative: durable Content Credentials",
                     "https://contentauthenticity.org/blog/digital-watermarking-interoperable-durable-content-credentials"),
                    ("C2PA soft-binding algorithm list", "https://github.com/c2pa-org/softbinding-algorithm-list")],
    },
    "videoseal": {
        "what": "Detects Video Seal, Meta's open invisible watermark (MIT licence). Several C2PA soft bindings build on "
                "it (Reconize, Immostory, Original Pictures, Jeevo), so it is the second open route to durable Content "
                "Credentials besides TrustMark. The mark carries 256 bits and survives re-saving, JPEG compression, "
                "resizing and moderate cropping.",
        "read": ["Signal strength is the extractor's average confidence per bit: marked images read about 8-11, "
                 "unmarked ones at most 1.5 (1,343 images measured). A mark counts from 3.",
                 "Known payloads are named. Jeevo embeds one public constant in every image its generator makes; a "
                 "match is reported as an AI generator's watermark and counts towards the AI verdict.",
                 "Other payloads are shown in hex. They are usually record identifiers that only the embedding service "
                 "can resolve. A payload that repeats an identifier (61 bits four times, or 51 bits five times) is "
                 "flagged as such.",
                 "A watermark together with a missing or invalid C2PA manifest means the metadata was removed or the "
                 "file was changed after watermarking."],
        "pitfalls": ["Absence means nothing: few services embed the open models, and Meta's own Meta AI images carry a "
                     "proprietary version this extractor does not read.",
                     "The extractor's own 'detection' output does not separate marked from unmarked images in the 1.0 "
                     "release; FIASuite ignores it and uses the signal strength.",
                     "Video Seal 1.0 and PixelSeal (Meta's newer model) each need their own extractor; both run, and "
                     "the table shows which one read the mark. PixelSeal's threshold is 4, because unmarked images "
                     "reached 2.8 with it.",
                     "A watermark says the file passed through software that embeds it. Except for a known generator's "
                     "constant, it says nothing about whether the scene is real."],
        "sources": [("Meta FAIR Video Seal (code, models, MIT licence)", "https://github.com/facebookresearch/videoseal"),
                    ("P. Fernandez et al., Video Seal: Open and Efficient Video Watermarking (2024)",
                     "https://arxiv.org/abs/2412.09492"),
                    ("C2PA soft-binding algorithm list", "https://github.com/c2pa-org/softbinding-algorithm-list")],
    },
    "jpeg": {
        "what": "The internal structure of the JPEG container: marker sequence, quantization tables, chroma "
                "subsampling, application segments, and any bytes after the end of the image.",
        "read": ["Quantization tables set the compression strength. 'standard IJG table, quality N' means libjpeg-style "
                 "software wrote the file; custom tables come from camera firmware or Adobe products.",
                 "'Progressive JPEG' and Adobe segments (APP13/APP14, 'Ducky' = Save for Web) show that software "
                 "re-encoded the file after capture.",
                 "Trailing data after the end-of-image marker is normal for phones (HDR gain map, depth map) and "
                 "suspicious otherwise: check it with String extraction."],
        "pitfalls": ["A software-written JPEG is the normal state of any shared image. This tool speaks about the "
                     "file's history, not about its content."],
        "sources": [("C. Hass, JPEGsnoop - the classic JPEG structure analyser", "https://www.impulseadventure.com/photo/jpeg-snoop.html"),
                    ("C. Hass, JPEG quantization tables explained", "https://www.impulseadventure.com/photo/jpeg-quantization.html"),
                    ("J. Kornblum, Using JPEG quantization tables to identify imagery processed by software (2008)",
                     "https://doi.org/10.1016/j.diin.2008.05.004")],
    },
    "thumbnail": {
        "what": "Extracts the preview images stored inside the file and compares the largest one with the main image.",
        "read": ["Cameras write a small thumbnail at capture. Many editors change the main image and leave that thumbnail "
                 "untouched, so it can show the picture as it was before editing.",
                 "Switch between the Thumbnail, Main image and Difference views. Bright areas in Difference are content "
                 "that differs; a different aspect ratio means the image was cropped."],
        "pitfalls": ["Thumbnails are tiny and heavily compressed: faint overall differences are normal, look for "
                     "localised ones.", "Most web images have no thumbnail at all."],
        "sources": [("ExifTool (extracts ThumbnailImage, PreviewImage, JpgFromRaw)", "https://exiftool.org/"), FORENSICALLY],
    },
    "hashes": {
        "what": "Cryptographic fingerprints of the file, and a perceptual hash of its content.",
        "read": ["MD5, SHA-1 and SHA-256 identify this exact file. Record them when you receive evidence; any later "
                 "change to the file, however small, changes them.",
                 "The perceptual hash stays similar when the picture is resized or recompressed; Compare reports the "
                 "distance between two images in bits out of 64.",
                 "PDQ is Meta's 256-bit perceptual hash, used by platforms and hash-sharing programmes for "
                 "near-duplicate matching and listed as a C2PA soft binding. Copies of the same picture usually "
                 "differ by fewer than 30 bits; unrelated pictures by about 128. A quality below 50 means the "
                 "picture is too flat for the hash to be relied on."],
        "pitfalls": ["A matching cryptographic hash proves the file is unchanged, not that its content is authentic."],
        "sources": [FARID_BOOK, ("Meta ThreatExchange: PDQ hashing (algorithm and reference code)",
                                 "https://github.com/facebook/ThreatExchange/tree/main/pdq")],
    },
    "strings": {
        "what": "Readable text found inside the binary file, filtered for forensically interesting words.",
        "read": ["Look for software names, file paths from the machine that made the file, generation prompts and "
                 "seeds, and leftovers of earlier saves. The number is the byte offset in the file."],
        "options": {"Minimum length": "Shortest run of printable characters that counts as a string. Lower it to find "
                                      "short tags, raise it to cut noise."},
        "pitfalls": ["Compressed image data produces random-looking strings; only meaningful words count."],
        "sources": [FORENSICALLY],
    },
    "ela": {
        "what": "Error level analysis: the image is re-saved as JPEG at a known quality and the difference to the "
                "original is amplified.",
        "read": ["A JPEG that was saved once responds evenly: every surface of similar texture shows a similar error "
                 "level. Content added after the last save has been compressed fewer times and stands out brighter "
                 "(or, pasted from a low-quality source, darker) than comparable surfaces.",
                 "Always compare like with like: edges and fine texture are bright everywhere, flat areas dark "
                 "everywhere. Judge a region against a similar surface elsewhere in the same image.",
                 "The 'Block average' view removes pixel noise and shows the level per 8x8 block."],
        "options": {"JPEG quality": "Quality of the test re-save. Best contrast is usually a little below the file's own "
                                    "quality (see JPEG structure); 90-95 for camera files, 75-85 for web images.",
                    "Error scale": "Brightness amplification only. It does not change the measurement."},
        "pitfalls": ["ELA is a visual aid with a high false-alarm rate: sharpening, text overlays, high-contrast edges "
                     "and re-scaled images all light up.",
                     "After several re-saves or a resize everything converges and ELA shows nothing, also for forgeries."],
        "sources": [("N. Krawetz, A Picture's Worth... (Black Hat 2007, the original ELA paper)",
                     "https://www.hackerfactor.com/papers/bh-usa-07-krawetz-wp.pdf"),
                    ("FotoForensics ELA tutorial", "https://fotoforensics.com/tutorial-ela.php"), FORENSICALLY_BLOG],
    },
    "ghosts": {
        "what": "Farid's JPEG-ghost test. The image is recompressed at a range of qualities. Content that was once "
                "saved at quality Q has its smallest recompression error exactly at Q.",
        "read": ["'Ghost strength' is bright where a region's error curve has a minimum that the rest of the image "
                 "does not share: that region was previously saved at a lower JPEG quality, i.e. it comes from another file.",
                 "'All qualities' shows the classic picture: a spliced region appears as a dark rectangle in the tile of "
                 "its original quality and fades in the others.",
                 "'Image-wide error minima' lists qualities where the whole image dips: its own quality, and an earlier "
                 "one if the whole picture was re-saved."],
        "options": {"Lowest quality": "Start of the range of test qualities. Lower it if the insert may come from a "
                                      "heavily compressed source.",
                    "Highest quality": "End of the range. Qualities near the file's own quality carry no information.",
                    "Quality step": "Spacing of the test qualities. A ghost is narrow: keep the step at 1-2 for a real search.",
                    "Averaging block": "Size of the area each measurement is averaged over. Larger = less noise, coarser map.",
                    "Test all 64 grid alignments": "A ghost only shows when the test grid matches the 8x8 grid of the earlier "
                        "compression. Normally the file's own grid and any misaligned grid found by the block-grid tool are "
                        "tried; this tries all 64 (about 60 times slower)."},
        "pitfalls": ["Only finds inserts whose earlier quality was LOWER than the final save.",
                     "Smooth areas carry no information and are excluded."],
        "sources": [("H. Farid, Exposing Digital Forgeries From JPEG Ghosts, IEEE TIFS 2009", "https://doi.org/10.1109/TIFS.2008.2012215"),
                    FARID_BOOK],
    },
    "dct": {
        "what": "Histograms of the first DCT coefficients of the image's 8x8 blocks, in units of the quantization step.",
        "read": ["A single JPEG compression gives a smooth, steadily falling histogram. Compressing twice at different "
                 "qualities leaves periodic gaps or peaks (double quantization); the 'periodicity' number measures that.",
                 "In a PNG or other lossless file, coefficients sitting on a comb mean the image was a JPEG before it was "
                 "saved in its current format.",
                 "Double compression means the file was decoded and saved again: expected for anything edited or shared."],
        "pitfalls": ["Unreliable at very high quality (steps below 3), reported as such.",
                     "Says nothing about which part of the picture changed; use ghosts and the block grid for that."],
        "sources": [("A. Popescu & H. Farid, Statistical Tools for Digital Forensics (2004)", "https://doi.org/10.1007/978-3-540-30114-1_10"),
                    ("Z. Lin et al., Fast, automatic and fine-grained tampered JPEG image detection via DCT coefficient "
                     "analysis (2009)", "https://doi.org/10.1016/j.patcog.2009.03.019")],
    },
    "grid": {
        "what": "Locates the 8x8 block grid that JPEG compression leaves in the pixels, for the whole image and per window.",
        "read": ["'Phase energy' plots the grid strength for each of the 8 possible alignments. A peak at phase 0 means "
                 "the grid starts at the image origin, as in an unmodified JPEG. A peak elsewhere means the picture was "
                 "cropped after an earlier compression.",
                 "'Foreign grid' lights up windows whose strongest grid does not line up with the rest: content pasted "
                 "from another JPEG. Its alignment is handed to the ghost test.",
                 "'No JPEG block grid detected' on a supposed camera JPEG points to resizing or synthesis."],
        "options": {"Window size": "Side of the analysis windows. Smaller localises better but is noisier."},
        "pitfalls": ["High-quality JPEGs have a very weak grid.", "Strong regular texture can mimic a grid; the tool "
                     "requires one consistent alignment across a connected region."],
        "sources": [("W. Li, Y. Yuan, N. Yu, Passive detection of doctored JPEG image via block artifact grid extraction (2009)",
                     "https://doi.org/10.1016/j.sigpro.2009.03.025")],
    },
    "noise": {
        "what": "The image minus a median-filtered copy of itself: what is left is mostly sensor noise and fine texture.",
        "read": ["Sensor noise covers a real photograph like a uniform film. Look for regions where the grain is missing "
                 "(airbrushing, inpainting, AI fill), coarser, or differently coloured than on comparable surfaces."],
        "options": {"Noise amplitude": "Brightness amplification.", "Equalize histogram": "Stretches the result to make "
                    "weak differences visible; also exaggerates harmless ones."},
        "pitfalls": ["Noise grows with brightness and phones denoise selectively: compare surfaces of similar tone.",
                     "Heavy JPEG compression replaces sensor noise by block artefacts."],
        "sources": [FORENSICALLY_BLOG, ("B. Mahdian & S. Saic, Using noise inconsistencies for blind image forensics (2009)",
                                        "https://doi.org/10.1016/j.imavis.2009.02.001")],
    },
    "noisemap": {
        "what": "Estimates the noise level in every block and compares blocks of equal brightness with each other.",
        "read": ["'Noise level' is the raw estimate. 'Deviation from trend' colours blocks whose noise departs from what "
                 "the rest of the image shows at that brightness. A connected coloured region is a candidate splice, local "
                 "blur or inpainting; isolated blocks are ignored."],
        "options": {"Block size": "Area of one estimate. Larger = steadier estimate, coarser map."},
        "pitfalls": ["Textured blocks cannot be measured and are skipped.", "Portrait mode, HDR merging and local "
                     "denoising in phones produce genuine noise differences."],
        "sources": [("J. Immerkaer, Fast Noise Variance Estimation (1996) - the estimator", "https://doi.org/10.1006/cviu.1996.0060"),
                    ("B. Mahdian & S. Saic, Using noise inconsistencies for blind image forensics (2009)",
                     "https://doi.org/10.1016/j.imavis.2009.02.001")],
    },
    "cfa": {
        "what": "A camera sensor records one colour per pixel (Bayer pattern) and interpolates the other two. That "
                "interpolation leaves a periodic trace which this tool measures per block in the green channel.",
        "read": ["A uniform map with a clear trace supports a camera original. Blocks without the trace, inside an image "
                 "that otherwise has it, did not come through that camera pipeline: pasted, inpainted or generated content.",
                 "'No demosaicing traces' overall is the normal result for resized, strongly compressed, computational "
                 "phone or AI-generated images."],
        "options": {"Block size": "Area of one measurement."},
        "pitfalls": ["Only meaningful at native resolution and light compression.", "Its absence is not evidence of forgery."],
        "sources": [("A. Popescu & H. Farid, Exposing digital forgeries in color filter array interpolated images (2005)",
                     "https://doi.org/10.1109/TSP.2005.855406"),
                    ("P. Ferrara et al., Image Forgery Localization via Fine-Grained Analysis of CFA Artifacts (2012)",
                     "https://doi.org/10.1109/TIFS.2012.2202227")],
    },
    "resampling": {
        "what": "Scaling, rotating or warping image content interpolates pixels and leaves periodic correlations. Each "
                "window's spectrum is searched for the resulting peaks.",
        "read": ["'Peak strength' is bright where a window shows interpolation peaks. A bright region in an otherwise dark "
                 "map is an object that was resized or rotated before insertion.",
                 "If the whole map is bright, the entire image was resampled (normal for web copies).",
                 "'Mean p-map spectrum' shows the averaged spectrum: isolated symmetric dots are the signature."],
        "options": {"Window size": "Larger windows detect weaker traces, smaller ones localise better."},
        "pitfalls": ["Traces do not survive strong JPEG compression applied afterwards.",
                     "Strictly periodic textures (fabric, fences, screens) produce peaks too."],
        "sources": [("A. Popescu & H. Farid, Exposing digital forgeries by detecting traces of resampling (2005)",
                     "https://doi.org/10.1109/TSP.2004.839932"),
                    ("M. Kirchner, Fast and reliable resampling detection by spectral analysis of fixed linear predictor "
                     "residue (2008)", "https://doi.org/10.1145/1411328.1411333"),
                    ("A. Gallagher, Detection of Linear and Cubic Interpolation in JPEG Compressed Images (2005)",
                     "https://doi.org/10.1109/CRV.2005.33")],
    },
    "clone_kp": {
        "what": "Finds distinctive points (SIFT), matches each against the rest of the same image, and groups matches "
                "that share one geometric transform.",
        "read": ["Coloured lines join matching points; each colour is one group with a consistent shift, rotation and "
                 "scale; the outlines mark source and copy. Many parallel lines of one colour between two compact areas "
                 "are a duplicated object."],
        "options": {"Minimal distance": "Matches closer than this many pixels are ignored (neighbouring texture).",
                    "Match strictness": "Lower = only very distinctive matches.",
                    "Minimal matches": "Points a group needs before it is reported."},
        "pitfalls": ["Genuinely repeating content - windows, tiles, printed patterns, text, product rows - matches too.",
                     "Smooth areas have no keypoints: use the block detector for sky or skin."],
        "sources": [("I. Amerini et al., A SIFT-Based Forensic Method for Copy-Move Attack Detection and Transformation "
                     "Recovery (2011)", "https://doi.org/10.1109/TIFS.2011.2129512"),
                    ("V. Christlein et al., An Evaluation of Popular Copy-Move Forgery Detection Approaches (2012)",
                     "https://doi.org/10.1109/TIFS.2012.2218597")],
    },
    "clone_blocks": {
        "what": "Compares every small block with every other (after Fridrich, Soukal & Lukas, 2003) and reports offsets "
                "that link many near-identical blocks.",
        "read": ["Coloured squares mark blocks that reappear at one constant offset: a region copied and moved without "
                 "scaling. This finds cloned smooth areas that have no keypoints."],
        "options": {"Block size": "Side of the compared blocks.", "Minimal similarity": "How alike two blocks must be "
                    "(lower = stricter).", "Minimal detail": "Blocks flatter than this are skipped; raise it if gradients "
                    "cause false matches.", "Minimal cluster size": "Matches an offset needs before it is reported.",
                    "Maximal image size": "Larger images are scaled down to this size first (speed and memory)."},
        "pitfalls": ["Uniform gradients and repeating patterns can produce matches.", "Misses copies that were scaled "
                     "or rotated: use the keypoint detector."],
        "sources": [("V. Christlein et al., An Evaluation of Popular Copy-Move Forgery Detection Approaches (2012)",
                     "https://doi.org/10.1109/TIFS.2012.2218597"), FORENSICALLY],
    },
    "ai": {
        "what": "Neural networks trained to tell camera images from generator output, run locally. Each returns a "
                "probability for the whole image and a map of per-region probabilities.",
        "read": ["The table lists each detector's probability that the image is generated and the ensemble value. "
                 "Agreement matters more than any single number.",
                 "The maps show which regions look generated: one hot region in a cold image suggests a local AI edit "
                 "(inpainting, generative fill, face swap).",
                 "The ensemble is the mean of the detectors' log-odds, so one network that is confidently wrong cannot "
                 "simply cancel one that is confidently right. Community Forensics and SwinV2 count once each; GPTTrace v7, "
                 "if installed, counts twice.",
                 "B-Free, if installed, is listed for information and not counted: it excels on unprocessed "
                 "generator output in its authors' tests, but on this project's benchmark it rated 10 of 90 photographs as "
                 "generated and did not improve the ensemble.",
                 "GPTTrace v7, an optional download (604 MB, about 3 s per image), counts double in "
                 "the ensemble. On this project's December 2026 set (275 images from 20 generators of 2025-26, 200 "
                 "photographs) it reached AUC 0.997 and caught 94 % of the generated images with 1 % of photographs "
                 "flagged, against 44 % for Community Forensics and 82 % for SwinV2. Its 50 % point is its authors' "
                 "3 % false-positive point. On 525 iPhone 15 Pro photographs (ProRAW with HDR, portrait and night "
                 "shots) it rated 2 above 50 % and none above 65 %, against 16 for Community Forensics and 15 for "
                 "SwinV2; resized to 2048 px and saved as JPEG 80, 9 rose above 50 %, still none above 65 %. "
                 "Counted twice, it raised the ensemble from 201 to 219 of the 275 generated images and cut the "
                 "phone photographs above 50 % from 10 to 2. Its authors report false positives on some other "
                 "real-photo sets (27 % on MIRAGE), so a GPTTrace score just above 50 % alone is weak evidence."],
        "options": {"Regions analysed": "Number of windows for the maps. More = finer map, proportionally slower."},
        "pitfalls": ["Measured by this program on 245 images from 16 current generators and 180 photographs: the "
                     "ensemble rated 68% of the generated images above 50% and none of the photographs. By generator: "
                     "Midjourney 7 28/30, GPT-image-1.5 23/30, Veo 3 frames 17/28, Z-Image Turbo 14/30, Flux.2 2/30. "
                     "A generator the networks never saw can pass almost unnoticed.",
                     "Independent 2026 benchmarks put the best open detectors near 78 % accuracy overall and at 18-30 % "
                     "on the newest commercial generators. A low score does NOT establish authenticity.",
                     "Recompression, resizing and screenshots lower accuracy further. Use Calibrate on your own material.",
                     "Local AI edits (inpainting, generative fill) are judged unreliably. Detectors react mainly to the "
                     "traces the generator's encoder leaves across the WHOLE picture, not to the edited area: an "
                     "inpainted photo can be rated fully generated, and an edit pasted back into the original pixels can "
                     "pass unnoticed (Nebioglu et al., 2026). Use TruFor and the signal tools to localise an edit.",
                     "Documents (invoices, receipts, certificates, screenshots of text) are harder than photographs: "
                     "detectors trained on natural images lose more than 7 points of AUC on AI-generated documents "
                     "(Fu et al., 2026). Treat a low score on a document with extra caution.",
                     "SynthID, the invisible watermark in Google's and (since May 2026) OpenAI's images, cannot be "
                     "checked offline. When the result is inconclusive FIAsuite points to Google's SynthID Detector ('Watermark check') "
                     "portal as a manual step; it uploads nothing itself. A negative there covers only SynthID-marked "
                     "generators."],
        "sources": [("J. Park & A. Owens, Community Forensics (paper)", "https://arxiv.org/abs/2411.04125"),
                    ("Community Forensics model", "https://huggingface.co/OwensLab/commfor-model-384"),
                    ("SwinV2 AI-image detector model", "https://huggingface.co/haywoodsloan/ai-image-detector-deploy"),
                    ("F. Guillaro et al., B-Free: A Bias-Free Training Paradigm for More General AI-generated Image "
                     "Detection, CVPR 2025 (code, weights and licence)", "https://github.com/grip-unina/B-Free"),
                    ("OpenFake - the benchmark of current generators used for the figures above",
                     "https://huggingface.co/datasets/ComplexDataLab/OpenFake"), BENCHMARK,
                    ("Nebioglu, Bilgiç & Popescu, AI-Generated Image Detectors Overrely on Global Artifacts: "
                     "Evidence from Inpainting Exchange (2026)", "https://arxiv.org/abs/2602.00192"),
                    ("Z. Fu et al., Beyond Natural Images: Rethinking AI-Generated Image Detection in Documents (2026)",
                     "https://arxiv.org/abs/2609.14352"),
                    ("Google SynthID Detector portal (manual check, Google sign-in)", "https://synthid.com/")],
    },
    "trufor": {
        "what": "TruFor combines the image with a learned camera-noise fingerprint (Noiseprint++) in a transformer and "
                "predicts which pixels were manipulated, how reliable that prediction is, and an overall integrity score.",
        "read": ["'Tampering probability': red = likely manipulated. 'Reliability of the map': bright = the network is "
                 "confident there. Trust red areas only where the reliability map is bright.",
                 "The integrity score (0 pristine, 1 manipulated) summarises the image. Splices, copy-move, inpainting "
                 "and local AI edits are all in scope."],
        "options": {"Maximal image size": "Larger images are scaled down before analysis. Scaling weakens the noise "
                    "traces, so raise it for important cases (slower)."},
        "pitfalls": ["A fully synthetic image is uniformly synthetic and often scores LOW here: use the AI detectors "
                     "for that question.", "Composited graphics (text, overlays, screenshots) are flagged by design.",
                     "Research licence: non-commercial use only."],
        "sources": [("TruFor project page (Guillaro, Cozzolino, Sud, Dufour, Verdoliva - CVPR 2023)", "https://grip-unina.github.io/TruFor/"),
                    ("TruFor paper", "https://openaccess.thecvf.com/content/CVPR2023/papers/Guillaro_TruFor_Leveraging_"
                     "All-Round_Clues_for_Trustworthy_Image_Forgery_Detection_and_CVPR_2023_paper.pdf")],
    },
    "spectrum": {
        "what": "The Fourier spectrum of the image's noise residual, averaged over many tiles so that scene content "
                "cancels and periodic traces add up, then flattened and searched for narrow peaks.",
        "read": ["A camera image gives a smooth cloud. Generators' up-sampling layers leave a regular lattice of "
                 "isolated peaks. Peaks are classified: amber = unexplained (the only interesting ones), blue = JPEG "
                 "8x8 lattice, grey = on the axes, green = Nyquist corner, the Bayer trace of a camera original.",
                 "The peak list gives period and orientation. 'Angular anisotropy' and the angular profile show "
                 "directional energy (motion blur, one-directional resampling)."],
        "options": {"Tile size": "Larger tiles resolve frequencies better; at least 8 tiles are averaged, so it is "
                                 "reduced automatically on small images.",
                    "Noise residual": "Wiener (adaptive) is isotropic and keeps on-axis information; Cross-difference is "
                                      "the Synthbuster filter; Gaussian and Median are simpler alternatives.",
                    "Channel": "Luminance or a single colour channel.", "Overlapping tiles": "More tiles from the same image."},
        "pitfalls": ["A clean spectrum proves nothing: current diffusion models and any recompressed or resized copy "
                     "usually show no peaks.", "In non-JPEG files a period-8 trace cannot be told from earlier JPEG compression.",
                     "Halftone prints and screens photographed at an angle create peaks."],
        "sources": [("Q. Bammey, Synthbuster: Towards Detection of Diffusion Model Generated Images (2023)",
                     "https://doi.org/10.1109/OJSP.2023.3337714"),
                    ("Synthbuster code", "https://github.com/qbammey/synthbuster"),
                    ("J. Frank et al., Leveraging Frequency Analysis for Deep Fake Image Recognition (2020)", "https://arxiv.org/abs/2003.08685"),
                    ("R. Corvi et al., On the detection of synthetic images generated by diffusion models (2022)", "https://arxiv.org/abs/2211.00680"),
                    ("Beyond Spectral Peaks: Interpreting the Cues Behind Synthetic Image Detection (2025)", "https://arxiv.org/abs/2510.05633"),
                    ("J.-S. Lee, Digital Image Enhancement and Noise Filtering by Use of Local Statistics (1980) - the "
                     "adaptive Wiener residual", "https://doi.org/10.1109/TPAMI.1980.4766994")],
    },
    "enhance": {
        "what": "Contrast enhancement for close inspection.",
        "read": ["Zoom into edges of suspected objects and look for halos, abrupt changes in sharpness, or texture that "
                 "stops at an outline."],
        "options": {"Enhancement": "CLAHE equalises contrast locally and is the most revealing; histogram equalisation "
                                   "is global; auto contrast only stretches the range."},
        "sources": [FORENSICALLY],
    },
    "gradient": {
        "what": "Colour-codes the direction and strength of brightness change at every pixel.",
        "read": ["Surfaces lit from the same side share a colour. An object lit from a different direction than its "
                 "surroundings, and the soft anti-aliased edges of pasted or generated regions, stand out."],
        "pitfalls": ["Qualitative only. For measured lighting analysis see Farid's work on lighting environments."],
        "sources": [FORENSICALLY_BLOG, ("H. Farid, Photo forensics from lighting environments",
                                        "https://contentauthenticity.org/blog/photo-forensics-from-lighting-environments")],
    },
    "pca": {
        "what": "Projects every pixel's colour onto the principal axes of the image's colour distribution.",
        "read": ["Component 1 is essentially the grey-scale image. Components 2 and 3 discard most of the scene and keep "
                 "subtle colour variation, where compression differences, cloning seams and retouching often appear."],
        "options": {"Component": "Which principal axis to show (1-3).", "Invert": "Flips light and dark.",
                    "Enhancement": "Contrast treatment of the result."},
        "sources": [FORENSICALLY_BLOG],
    },
    "sweep": {
        "what": "Stretches a narrow band of brightness values to full contrast.",
        "read": ["Sweep through the range and watch for sharp outlines around pasted objects, especially in near-white "
                 "and near-black areas where edits are otherwise invisible."],
        "options": {"Sweep": "Centre of the brightness band (0-255).", "Width": "Width of the band."},
        "sources": [FORENSICALLY],
    },
    "bitplane": {
        "what": "Shows one bit of every pixel value.",
        "read": ["The lowest planes of a photograph look like uniform random noise. Flat, patterned or blank areas mark "
                 "synthetic fills, heavy denoising or embedded data (steganography)."],
        "options": {"Bit plane": "0 = least significant bit, 7 = most significant.", "Channel": "All, or one colour channel."},
        "pitfalls": ["JPEG compression itself structures the low bits in smooth areas."],
        "sources": [FARID_BOOK],
    },
    "channel": {
        "what": "A single channel of the RGB, HSV, Lab or YCbCr representation.",
        "read": ["The chroma channels (Cb, Cr, a, b) are compressed harder and edited less carefully than luminance: "
                 "splice borders and colour retouching often show there first. Saturation (HSV: S) exposes recoloured areas."],
        "options": {"Channel": "Colour space and channel.", "Enhancement": "Contrast treatment."},
        "sources": [FORENSICALLY],
    },
    "online:Sightengine": {
        "what": "A commercial AI-image detector. The image is uploaded to Sightengine when you press the button.",
        "read": ["Returns an overall AI probability and scores per generator family (Midjourney, DALL-E, Flux, Stable "
                 "Diffusion, Firefly). It is trained on current commercial generators, which the local models mostly miss."],
        "pitfalls": ["The image leaves this PC. Do not use it for evidence you may not disclose to a third party.",
                     "A commercial black box: it gives a number without an explanation."],
        "sources": [("Sightengine AI-generated image detection API", "https://sightengine.com/docs/ai-generated-image-detection")],
    },
    "online:OpenAI provenance check": {
        "what": "OpenAI's official check for content made with its tools. The file is uploaded to OpenAI when you "
                "press the button.",
        "read": ["Two signals are reported. Content Credentials (C2PA): signed metadata naming the OpenAI model and time. "
                 "SynthID: an invisible watermark in the pixels that survives screenshots, resizing and recompression.",
                 "'detected' is strong evidence that OpenAI tools generated the image."],
        "pitfalls": ["'not detected' does NOT show authenticity: the check recognises OpenAI content only, older OpenAI "
                     "images carry no watermark, and metadata is lost on re-saving.",
                     "Strict rate limits; uploads are not covered by OpenAI's zero-data-retention option.",
                     "SynthID marks from Google, NVIDIA and Kakao tools are not covered here: use 'Watermark check' "
                     "in the toolbar (Google's SynthID Detector)."],
        "sources": [("OpenAI API: Content provenance guide", "https://developers.openai.com/api/docs/guides/content-provenance"),
                    ("OpenAI Help: provenance signals in OpenAI-generated content",
                     "https://help.openai.com/en/articles/8912793-c2pa-and-synthid-in-openai-generated-images"),
                    ("Google DeepMind: SynthID", "https://deepmind.google/models/synthid/"),
                    ("Google: SynthID Detector", "https://synthid.com/")],
    },
}


GUIDE.update(NEW_TOOLS)
for _tool, _extra in EXTRA_OPTIONS.items():
    GUIDE[_tool].setdefault("options", {}).update(_extra)
for _tool, _extra in EXTRA_READ.items():
    GUIDE[_tool]["read"] = GUIDE[_tool]["read"] + _extra
for _tool, _extra in EXTRA_PITFALLS.items():
    GUIDE[_tool]["pitfalls"] = GUIDE[_tool].get("pitfalls", []) + _extra
for _tool, _extra in EXTRA_SOURCES.items():
    GUIDE[_tool]["sources"] = GUIDE[_tool]["sources"] + _extra


def render(tool_id: str, title: str, option_labels: list[str]) -> str:
    """HTML for the guide window. option_labels: the tool's parameters, so undocumented ones are still listed."""
    g = GUIDE.get(tool_id, {})
    e = html.escape
    out = [f"<h2>{e(title)}</h2>", f"<p>{e(g.get('what', ''))}</p>"]
    if g.get("read"):
        out.append("<h3>How to read it</h3><ul>" + "".join(f"<li>{e(t)}</li>" for t in g["read"]) + "</ul>")
    if CASES.get(tool_id):
        out.append("<h3>Typical cases</h3>")
        for name, text, picture in CASES[tool_id]:
            out.append(f"<p><b>{e(name)}.</b> {e(text)}</p>")
            if picture and (EXAMPLES / f"{picture}.jpg").exists():
                out.append(f'<p><img src="{picture}.jpg" width="700"></p>')
    options = g.get("options", {})
    labels = list(options) + [o for o in option_labels if not any(o in key or key in o for key in options)]
    if labels:
        out.append("<h3>Options</h3><ul>" + "".join(
            f"<li><b>{e(name)}</b> - {e(options.get(name, 'see the description above'))}</li>" for name in labels) + "</ul>")
    if g.get("pitfalls"):
        out.append("<h3>Limits and false alarms</h3><ul>" + "".join(f"<li>{e(t)}</li>" for t in g["pitfalls"]) + "</ul>")
    if g.get("sources"):
        out.append("<h3>Where it comes from</h3><ul>" + "".join(
            f'<li><a href="{e(url)}">{e(label)}</a></li>' for label, url in g["sources"]) + "</ul>")
    return "".join(out)
