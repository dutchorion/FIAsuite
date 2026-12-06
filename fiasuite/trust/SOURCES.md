# C2PA trust lists

Used by the C2PA tool to say whether a signer's certificate chains to a trusted root, and to which list.
Validation is local: these files are read from disk and nothing is downloaded.

| File | Source | Snapshot | Licence |
|---|---|---|---|
| `C2PA-TRUST-LIST.pem` | Official C2PA Trust List, github.com/c2pa-org/conformance-public `trust-list/` | issued 26 Nov 2026 (sequence 8), next update due 24 Feb 2027 | CC BY 4.0 |
| `C2PA-TSA-TRUST-LIST.pem` | Official C2PA time-stamping authority list, same folder | 26 Nov 2026 | CC BY 4.0 |
| `interim-anchors.pem`, `interim-allowed.pem`, `interim-store.cfg` | Interim Trust List of the Content Authenticity Initiative, frozen on 1 Jan 2026; copy in github.com/contentauth/verify-site `static/trust/` | last change 8 Jan 2026 | Apache-2.0 |

The C2PA asks validators to keep honouring credentials that chain to the frozen interim list, but to tell them apart
from those that chain to the official list. Refresh the official list when its next update is due.
