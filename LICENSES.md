# Third-party components

FIASuite is assembled for personal and research use. Some bundled models do not allow commercial use.

| Component | Licence | Notes |
|---|---|---|
| ExifTool (Phil Harvey) | Perl Artistic / GPL | `vendor/exiftool`, unmodified |
| Qt for Python (PySide6) | LGPL-3.0 | dynamically linked, replaceable in `_internal` |
| OpenCV, NumPy, SciPy, Pillow, pillow-heif, ONNX Runtime, requests | Apache-2.0 / BSD / MIT / HPND / LGPL (libheif) | |
| c2pa-python (Content Authenticity Initiative) | MIT / Apache-2.0 | |
| Community Forensics detector (Park & Owens) | MIT | `models/commfor_vits16_384.onnx`, converted from huggingface.co/OwensLab/commfor-model-384 |
| SwinV2 AI-image detector (haywoodsloan, ONNX by LPX55) | Apache-2.0 | `models/swinv2_detector_fp16.onnx`; training data undocumented |
| **TruFor** (Guillaro, Cozzolino, Sud, Dufour, Verdoliva - GRIP-UNINA, CVPR 2023) | **Research licence, non-commercial only** | `models/trufor_1024.onnx`; delete this file and its entry in `models.json` for any commercial use |
| **B-Free** (Guillaro, Zingarini, Usman, Sud, Cozzolino, Verdoliva - GRIP-UNINA, CVPR 2025) | **GRIP-UNINA licence: informational and nonprofit use only** | optional `models/bfree_dinov2_504.onnx`, converted from the authors' weights (github.com/grip-unina/B-Free); delete the file and its `models.json` entry for any commercial use |
| GPTTrace AI-image detector v7 (nakas) | CC BY-SA 4.0 (weights) | optional `models/gpttrace_v7_fp16w.onnx`, the author's fp16-weight ONNX file, unmodified, from huggingface.co/nakas/gpttrace-img-v7; backbone PE-Core-L (Meta, Apache-2.0); training-data credits in the model's ATTRIBUTION.md. The share-alike terms cover that file only, not FIASuite's code |
| Adobe TrustMark decoders Q and P | MIT | `models/trustmark_decoder_Q.onnx`, `models/trustmark_decoder_P.onnx`, Adobe's ONNX exports, unmodified |
| Adobe TrustMark BCH error correction | MIT | `fiasuite/analyses/_trustmark_bch.py`, copied unchanged from github.com/adobe/trustmark |
| C2PA soft-binding algorithm list (Coalition for Content Provenance and Authenticity) | CC BY 4.0 | identifiers and algorithm names from github.com/c2pa-org/softbinding-algorithm-list, snapshot of 18 October 2026 in `fiasuite/analyses/trustmark.py` |
| C2PA Trust List and TSA Trust List (Coalition for Content Provenance and Authenticity) | CC BY 4.0 | `fiasuite/trust/C2PA-*.pem`, from github.com/c2pa-org/conformance-public, list of 26 November 2026; see `fiasuite/trust/SOURCES.md` |
| Interim Trust List (Content Authenticity Initiative, frozen 1 January 2026) | Apache-2.0 | `fiasuite/trust/interim-*`, from github.com/contentauth/verify-site `static/trust/` |
| Video Seal 1.0 extractor (Meta FAIR) | MIT | `models/videoseal_1_0_detector.onnx`, ONNX export of the extractor in `y_256b_img.jit` from github.com/facebookresearch/videoseal; three test images marked with its embedder in `tests/data/videoseal` |
| PixelSeal extractor (Meta FAIR) | MIT | `models/pixelseal_detector.onnx`, ONNX export of the extractor in the PixelSeal checkpoint from the same repository; one test image marked with its embedder |
| PDQ perceptual hash (Meta ThreatExchange) | BSD | ported to NumPy in `fiasuite/analyses/pdq.py`; two test images from its `pdq/data` folder in `tests/data/pdq` |
| invisible-watermark (ShieldMnt) | MIT | the dwtDct decoding rule is re-implemented in `fiasuite/analyses/watermark.py`; no code or files of the library are bundled |
| Guide example pictures | CC0 / public domain | made from Wikimedia Commons photographs, credits in `fiasuite/guide_examples/SOURCES.md` |
| imtriage 0.2.0 | MIT | source of the spectral-residual refinements (Wiener residual, radial flattening, peak classes, angular profile), the laundering chains and the calibration method |

Methods implemented from the literature: Krawetz (ELA); Farid (JPEG ghosts); Popescu & Farid (resampling, CFA,
double quantization); Lukas & Fridrich; Li et al. (block-artifact grid); Gallagher, Mahdian & Saic, Kirchner
(resampling); Ferrara et al. (CFA localisation); Fridrich et al., Amerini et al. (copy-move); Immerkaer (noise
estimation); Bammey (Synthbuster); Wagner (Forensically tool set); Lin et al. (double-quantization map); Lukas,
Fridrich, Goljan, Chen, Filler (PRNU); Kee, O'Brien, Farid (shadow, reflection and perspective geometry); Stamm & Liu
(histogram fingerprints). Benchmarks used for the measured accuracy (not redistributed): Korus & Huang, Realistic
Tampering Dataset; ComplexDataLab OpenFake.
