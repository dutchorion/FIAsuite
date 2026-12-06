# Detection roadmap 2026

Survey of detection methods published or changed in 2026 that FIAsuite does not have yet, and a ranked plan for adding them. Research date: 6 December 2026. Jots ticket f5bd553e. The Photoshop 2027 / Content Credentials part of that ticket is covered separately in PR #1 and `photoshop-2027-test-plan.md`.

Facts checked first-hand on 6 December are marked **(checked)**: Hugging Face and GitHub APIs, file headers on the download servers, and the C2PA soft-binding list JSON. Everything else comes from paper abstracts, READMEs or secondary reports. Accuracy figures are the authors' own unless a benchmark is named.

## What FIAsuite has today

| Area | In FIAsuite | Source |
|---|---|---|
| AI-image classifiers | Community Forensics ViT-S/384 (MIT), SwinV2 detector (Apache-2.0), B-Free DINOv2 (GRIP-UNINA, non-commercial, weight 0) | `models/models.json`, `analyses/ai.py` |
| Learned localiser | TruFor 1024 (GRIP-UNINA, non-commercial) | `analyses/ai.py` (`localize`) |
| Hand-crafted AI traces | Spectral fingerprint | `analyses/spectral.py` |
| Watermarks | TrustMark Q and P (MIT), Stable Diffusion DWT-DCT | `analyses/trustmark.py`, `analyses/watermark.py` |
| Provenance | C2PA via c2pa-python **0.37.10** (latest is **0.39.1**, 3 Dec 2026, **checked**), ExifTool rules, computational-photography records | `analyses/metadata.py`, `analyses/computational.py` |
| Online (opt-in) | Sightengine, OpenAI content-provenance check | `analyses/online.py` |
| Classic forensics | ELA, ghosts, DCT, grid, noise, CFA, resampling, PRNU, copy-move, geometry | `fiasuite/tools.py` |

## Ranked plan

Ranked by value to an examiner for the effort, under FIAsuite's constraints: offline, CPU, ONNX Runtime, licences that allow redistribution with the portable build. The CPU column is an estimate from model class and input size, not a measurement.

| # | Item | Value | Effort | Licence | Size | CPU |
|---|---|---|---|---|---|---|
| 1 | TrustMark decoders C and B | High: same C2PA soft binding, two more variants that do not decode with Q or P | **S**: model rows plus a variant table in `trustmark.py` | MIT | C 22 MB, B 47 MB ONNX (**checked**) | Fast (ResNet-18 / same as Q) |
| 2 | c2pa-python 0.39 and C2PA 2.4 reporting | High: newer manifests, the official trust list, AI-disclosure assertions | **S–M** | MIT/Apache-2.0 | none | n/a |
| 3 | Video Seal / PixelSeal extractor | Medium–high: open model behind at least 6 new C2PA soft bindings | **M**: TorchScript→ONNX export, bit-accuracy test | MIT (code and checkpoints) | Full checkpoints 228 MB (Video Seal 1.0) and 1.24 GB (PixelSeal, **checked**); extractor alone is smaller | Plausible at 256 px |
| 4 | Evaluation set for 2026 generators, then one new classifier | High: the shipped classifiers predate FLUX.2, GPT-image-2, Nano Banana Pro and Seedream 5 | **M** (set) + **S** (model row if ONNX exists) | see below | 0.6–1.3 GB per candidate | 1–4 s per view (ViT-L) |
| 5 | Guide and result text for SynthID and soft-binding resolvers | Medium: tells the examiner where offline checks stop | **S** | n/a | none | n/a |
| 6 | Mesorch as a second localiser beside TruFor | Medium, unproven on AI inpainting | **M–L**: ONNX export, test against TruFor | MIT (**checked**) | not stated | Plausible |
| 7 | PDQ perceptual hash in the Hashes tool | Low–medium: C2PA soft binding, near-duplicate search | **S** | BSD | none | Fast |
| — | Watch list (no weights, no licence, or not public) | | | | | |

### 1. TrustMark variants C and B

The C2PA soft-binding list names four Adobe TrustMark variants: Q (entry 4), C (5), P (13) and F (55, added 14 Oct 2026) **(checked)**. FIAsuite decodes Q and P. Adobe's own decoder accepts C, Q, B and P, and a mark made with one variant does not decode with another, so an image marked with C or B currently reads as "no watermark". Adobe publishes ONNX decoders for both on the same host FIAsuite already uses: `decoder_C.onnx` (22 MB) and `decoder_B.onnx` (47 MB) **(checked)**.

Work: two rows in `models.json`; per-variant input size and normalisation in `trustmark.py`; run the existing false-positive check (the 202 unmarked images in the module docstring) on each new variant before shipping, because more decoders mean more chances for a false BCH match.

Variant F ("FiLMCAM conditional access") is listed but its decoder is not public: `decoder_F.onnx` returns 403 **(checked)**, and the Python package does not know it. Watch list.

### 2. c2pa-python upgrade and C2PA 2.4 reporting

- Upgrade c2pa-python from 0.37.10 to 0.39.x and run the C2PA tests and the Photoshop 28.x matrix again. Read the release notes first, because earlier minor versions had breaking changes.
- C2PA 2.3 (5 Jan 2026) and 2.4 (April 2026) are the current specifications. According to the spec summary (not yet checked against the full text), 2.4 adds:
  - a `c2pa.ai-disclosure` assertion;
  - `digitalSourceType` on ingredients that have no manifest of their own;
  - crJSON, a JSON-LD validation-report format;
  - HTML embedding;
  - repository-receipt and environmental assertions.

  For FIAsuite, the AI-disclosure assertion and ingredient source types belong in the C2PA result next to the existing generative-action rows. crJSON is a candidate export format for the report.
- Trust lists: the Interim Trust List was frozen on 1 Jan 2026. The C2PA Conformance Programme now publishes the official Trust List and a Conforming Products list. The C2PA result should name the list a signer was validated against. A signer that appears only on the frozen interim list should be described as such, not as untrusted. OpenAI says it is a conforming generator product.
- Spec 2.4 relaxed the rule that a soft-binding `alg` must appear on the list from "shall" to "should". When a manifest names an algorithm that is not on the list, report it rather than fail validation.
- Spec 2.5: one secondary source links an sbal.c2pa.org list location from it, but I did not find a published 2.5 specification. Watch list.

### 3. Video Seal / PixelSeal

Meta FAIR's open watermarks (github.com/facebookresearch/videoseal; code and models MIT) are now the most common base for new C2PA soft bindings. Entries built on them:

- `me.reconize.videoseal.1` (50)
- `be.immostory.videoseal.1` (54)
- `com.originalpictures.pixelseal.1` (68)
- `com.originalpictures.videoseal-image.1` (72)
- `no.incremental.jeevo.videoseal-1.0` (82)

Jeevo embeds one public 256-bit constant in every AI-generated image it makes, so a match identifies the source exactly **(checked in the list entry)**.

Plan: export the extractor (the repo ships a TorchScript guide) to ONNX, decode the raw 256 bits, and report "Video Seal watermark present" only when bit agreement with a known payload, or the extractor's own detection bit, is far above chance. Unmarked images give about 50 % bit agreement; for 256 bits, reaching ≥ 62 % by chance has a probability below 1e-4 (binomial). Calibrate on the unmarked set used for TrustMark. Known payloads (the Jeevo constant first) go in a table, as the Stable Diffusion messages do in `watermark.py`.

Limits for the guide: Meta's own Meta AI images use a proprietary version, not these open models, so a negative result says nothing about Meta AI. Most vendors' payloads are opaque record IDs that only their resolver can look up. ChunkySeal (1024 bits) is research only. Skip it.

### 4. A 2026 evaluation set, then one new AI-image classifier

Independent 2026 benchmarks agree that open detectors fall well short on current generators:

- zero-shot study of 16 methods on 291 generators (arXiv 2602.07814): best mean accuracy 75 %, and only 18–30 % on FLUX Dev, Firefly v4 and Midjourney v7;
- WildAIGC-Bench (2610.28087): all 10 detectors scored below their own averages, and 37 % of AI images fooled at least three quarters of them;
- DailyBench (2607.24016): detectors that score 91–96 % on GenImage drop to 52–79 %;
- an October 2026 benchmark on 19 generators, including GPT-Image-2, Nano Banana Pro, FLUX.3 and Seedream 5 (github.com/wasitaigenerated/ai-image-detection-benchmark): the best open-weights detector caught 48 % at 1 % false positives.

A November 2026 small-sample blog test says Community Forensics missed many images from newer models. That claim is anecdotal.

So before adding any model, build a local test set first: about 300 images from current generators, real photos from current phones (including computational ones), and social-media copies of both. Then run every candidate through `calibrate.py` at FIAsuite's own operating point. Candidates with public weights **(checked on Hugging Face)**:

| Candidate | Weights | Licence | Backbone / size | Claim |
|---|---|---|---|---|
| GPTTrace v7 (`nakas/gpttrace-img-v7`, updated 4 Dec 2026) | **ONNX shipped**: fp16-weight 634 MB, fp32 1.24 GB | CC BY-SA 4.0 (weights) | PE-Core-L/14, about 0.3 B parameters, 448 px, two views | Self-reported: AIGIBench AP 0.963, 0.949 catch rate at 3 % FPR. Trained on 2025–26 generators. |
| CuRe (arXiv 2609.14316) | 26 MB adapter + `facebook/PE-Core-L14-336` | Apache-2.0 (adapter and backbone) | PE-Core-L, 336 px, LoRA r64 | 89.7 % mean balanced accuracy over 10 benchmarks |
| GAPL (CVPR 2026) | `checkpoint.pt` 1.22 GB | MIT (HF tag; no LICENSE file in the GitHub repo) | CLIP ViT-L-class + LoRA | 90.4 % acc / 94.9 % AP over 55 subsets |
| Fleet (ICML 2026) | 1.3–1.6 GB per checkpoint, one per target generator | not stated | DINOv3 + few-shot routing | Seedream 4.0 from 20 % to 73 % with 10 shots |

Recommendation: start with **GPTTrace v7**, because it is already ONNX and fits `models.json` with a new two-view policy. Run **CuRe** as the second candidate: it has the cleaner licence but needs the LoRA merged and an ONNX export. Ship whichever wins on the local set, at weight 0 first, as B-Free was. CC BY-SA covers the weight file only. Redistributing it unchanged with attribution does not affect FIAsuite's code, but say so in the model notes. Fleet is out: no licence, and a 1.3 GB model per generator. GAPL is a fallback.

All candidates are ViT-L class. Expect seconds per view on a laptop CPU against well under a second for the current ViT-S, and a 0.6–1.3 GB download, so offer them as an optional model, not part of the default bundle.

### 5. SynthID, OpenAI and resolvers: guide text, no detector

- Google opened the SynthID Detector portal (synthid.com) to everyone around 7 Oct 2026. It needs a Google sign-in and covers image, video and audio. One report gives a quota of about 10 checks a day. The Cloud "AI Content Detection API" is still a partner-only preview. There are no offline weights and no public API, so FIAsuite cannot check SynthID itself.
- Since 19 May 2026, OpenAI images from ChatGPT, Codex and the API carry both C2PA and SynthID. FIAsuite's opt-in OpenAI provenance check already covers the OpenAI side.
- Work: when the C2PA result shows Google, Gemini or OpenAI as the generator, or when the AI detectors are inconclusive, the guide should name the SynthID portal as a manual next step, with Google's own warning that "not detected" does not mean real. No upload from FIAsuite.
- Soft-binding resolvers: every new entry marked SBR on the list exposes a lookup API, but each is vendor-run. That would mean another opt-in online service per vendor, which is not worth it until one vendor is common in casework.

### 6. A second learned localiser

TruFor remains the only learned localiser, under a non-commercial licence. The 2026 paper behind DiffusionPrint (arXiv 2604.12443) shows that existing localisers degrade on fully regenerative latent-decoder inpainting: the Firefly, FLUX Fill and Nano Banana class of edits.

| Candidate | Status | Licence |
|---|---|---|
| Mesorch (AAAI 2025, repo active Nov 2026) | Weights on Google Drive | MIT **(checked)** |
| SparseViT (AAAI 2025) | Weights on Google Drive | CC-BY-4.0 **(checked)** |
| DiffusionPrint (CVPRW 2026) | Weights "coming soon" | No licence **(checked)** |
| IML-ViT | Weights on Google Drive | MIT |
| FakeShield, SIDA, LEGION (VLM) | about 22 B parameters, CUDA only | not feasible offline |

Plan: export Mesorch to ONNX, mirror the weights (Drive links break), and compare it with TruFor on an AI-edit set: Photoshop Generative Fill, FLUX Fill or Kontext, Nano Banana and Qwen-Image-Edit, with known masks. Add it only if it beats TruFor on these edits or catches cases TruFor misses. A permissive licence alone is not enough. DiffusionPrint is a feature stream meant to replace TruFor's Noiseprint++, so it fits best once weights and a licence exist.

### 7. PDQ hash

Meta's PDQ (BSD, ThreatExchange) is now a C2PA soft binding (`com.originalpictures.pdq.1`, entry 74). It is cheap to compute and useful beside the existing hashes for near-duplicate matching. Add it to the Hashes tool. Do not query any resolver.

## C2PA soft-binding list since 18 October 2026

The list (github.com/c2pa-org/softbinding-algorithm-list) holds 83 entries, numbered up to 84, with 59 unassigned; last commit 3 Dec 2026 **(checked)**.

- **Image entries added since 18 Oct:**
  - watermarks: `com.etchv.watermark.1` (61), `ai.label4.watermark.walrus` (63), `com.dreamartfields.signature.2` (66, open spec on GitHub), `com.originalpictures.pixelseal.1` (68), `com.originalpictures.videoseal-image.1` (72), `io.blockfact.image.watermark.32` (81), `no.incremental.jeevo.videoseal-1.0` (82);
  - fingerprints: `com.ottxp.koltheia.photonote.1` (62), `com.art-koffee.phash.1` (67), `com.originalpictures.dinov2.1` (73), `com.originalpictures.pdq.1` (74), `com.originalpictures.dinov2-lsh256.1` (75), `tech.lumid.fingerprint.v1` (84).
- **Deprecated:** `io.blockfact.audio.watermark.32` (45).
- **Other additions:** audio, video and text entries from Encypher, AIDR, label4, Original Pictures, castLabs and Jeevo.
- **Process changes:**
  - identifiers are now assigned by maintainers (PR #101);
  - entries carry a `dateUpdated` field (PR #80);
  - a soft-binding-resolution rule was added (PR #108).
- **Just before the window:** `com.adobe.trustmark.F` (55, 14 Oct) and `com.quatvision.quatmark.1` (56, 16 Oct).
- **Relevance to FIAsuite:** only the Video Seal-based entries (item 3), TrustMark (item 1) and PDQ (item 7) can be decoded offline with open models. The rest are proprietary or need the vendor's resolver.

## Watch list

| Item | Why waiting | Check |
|---|---|---|
| MAFDNet / AIGI-26 (arXiv 2611.30236) | 1 M parameters, would be trivial on CPU; no code yet | arXiv page |
| PatchHead, RED | "code upon acceptance"; RED is reconstruction-based and too heavy for CPU anyway | arXiv |
| DiffusionPrint | no weights, no licence | GitHub repo |
| TrustMark F | decoder not public | cai-watermark host |
| C2PA 2.5 | not published | spec.c2pa.org |
| SynthID offline or public API | partner preview only | Google Cloud docs |
| Microsoft InvisMark | MIT, weights on OneDrive (100 bits, no ECC); listed (entry 19) but no deployments seen | — |

## Not recommended

- Reconstruction-based detectors (RED, DIRE, AEROBLADE): they need a diffusion or VQ model per image, which takes minutes on CPU.
- VLM localisers (FakeShield and similar): GPU-only, about 22 B parameters.
- Per-vendor resolver lookups: each would be another upload to a third party.

## Suggested order

1. TrustMark C/B decoders, together with the c2pa-python 0.39 upgrade and the C2PA 2.4 / trust-list reporting. One PR each. Both are small.
2. SynthID and resolver guide text, plus the PDQ hash. Small.
3. The 2026 evaluation set, then GPTTrace v7 and CuRe through `calibrate.py`. Ship the winner as an optional download.
4. Video Seal extractor with a calibrated threshold.
5. Mesorch against TruFor on AI edits. Ship only if it wins.

## Sources

- C2PA soft-binding algorithm list: https://github.com/c2pa-org/softbinding-algorithm-list
- C2PA specification 2.3 (PDF): https://spec.c2pa.org/specifications/specifications/2.3/specs/_attachments/C2PA_Specification.pdf
- C2PA specification 2.4: https://spec.c2pa.org/specifications/specifications/2.4/specs/C2PA_Specification.html
- c2pa-python on PyPI: https://pypi.org/project/c2pa-python/
- Adobe TrustMark: https://github.com/adobe/trustmark (decoder hosting: `trustmark.py`, `MODEL_REMOTE_HOST`) and https://opensource.contentauthenticity.org/docs/trustmark/FAQ
- Meta Video Seal, PixelSeal and ChunkySeal: https://github.com/facebookresearch/videoseal and https://facebookresearch.github.io/meta-seal
- SynthID Detector:
  - https://blog.google/technology/ai/google-synthid-ai-content-detector/
  - https://petapixel.com/2026/10/08/googles-synthid-ai-detector-is-now-freely-available-to-everyone/
  - https://infoq.com/news/2026/05/google-synthid-content-detection
- OpenAI content provenance: https://help.openai.com/en/articles/8912793 and https://openai.com/index/advancing-content-provenance
- Soft-binding benchmark: https://arxiv.org/abs/2610.04151
- AI-image detectors:
  - GPTTrace v7: https://huggingface.co/nakas/gpttrace-img-v7
  - CuRe: https://huggingface.co/mannicui0/CuRe and https://arxiv.org/abs/2609.14316
  - GAPL: https://huggingface.co/AbyssLumine/GAPL
  - Fleet: https://huggingface.co/wangjiaan/Fleet
  - PE-Core backbone: https://huggingface.co/facebook/PE-Core-L14-336
- AIGI-26: https://arxiv.org/abs/2611.30236
- WildAIGC-Bench: https://arxiv.org/abs/2610.28087
- Zero-shot detector study: https://arxiv.org/abs/2602.07814
- DailyBench: https://arxiv.org/abs/2607.24016
- AI-image detection benchmark on 19 generators: https://github.com/wasitaigenerated/ai-image-detection-benchmark
- Localisers:
  - DiffusionPrint: https://github.com/mever-team/diffusionprint and https://arxiv.org/abs/2604.12443
  - Mesorch: https://github.com/scu-zjz/Mesorch
  - SparseViT: https://github.com/scu-zjz/SparseViT
  - IML-ViT: https://github.com/SunnyHaze/IML-ViT
  - FakeShield: https://github.com/zhipeixu/FakeShield
- Microsoft InvisMark: https://github.com/microsoft/InvisMark
