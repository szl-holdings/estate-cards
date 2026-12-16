# Holo-card re-home (SZLHOLDINGS/szl-second-brain-holo-card)

This dataset is the new home for the holo-card content (schema szl-holo-card/v1.1-ds-sp)
previously overlaid on SZLHOLDINGS/szl-second-brain-frontier-candidates on 2026-11-26.

The frontier dataset is governed by a strict fail-closed publisher whose contract allows
exactly four files; the overlay wedged guarded publishes, so on 2026-11-30 the overlay was
backed up byte-exact and the frontier dataset was restored to its published contract
(restore commit df36ceb4 on the frontier dataset).

Per the Kimi Pro design advisory (2026-11-30), the holo-card lane re-homes here with its own
schema and signature verification, and the frontier publisher stays strict.

Provenance backup: C:/SZL/merge_work/hf-frontier-overlay-backup/20261130 (sha256 manifest backup_manifest.txt).

NOTE FOR THE HOLO LANE: all files are byte-exact from the overlay; signatures preserved
unchanged. The signed manifest holo/holo-manifest-v1-1.json still references the old
dataset repo and its four frontier files and carries the old head 5020abd3; the lane
owner must re-issue the manifest for this home and update renderer references. The .sig
covers the manifest bytes only and remains valid for those bytes.

## Files restored byte-exact (sha256):

README.md 7893 0b802725fc58045440908334ed0b9e5a38806af5e46571e56489f199ae5374c6
assets/holo_stats_3d.svg 6108 7ab01198427eed82e1994fd1b6f6318913d9cdf7415f01ddb360e1b0c2678a5d
assets/szl-card/mesh-receipts.svg 6007 e2ec8f99d35ccdaa3a2a7d2efc1551f186e53012ff84b56dbc994b36fef659db
assets/szl-card/org-context.svg 1744 cd7090a350bed6168133489b1f97e4968c0320d8961fec08e7d9950bfd6ea23f
holo/banner.svg 2029 34d3c521ca1de2b455a86b11d99f24bcd8ed7fe5c9a94672ac9081f6e8ae7ac6
holo/chain.svg 2274 bbd99986607c1e7027635570a89bcd8d0d56d301876980f6ad52aa46dbea808a
holo/holo-manifest-v1-1.json 541 a286ce73796df4b5a8c747a23fd20df36c295ca6d1feef0645fd657d9280f5ce
holo/holo-manifest-v1-1.json.sig 294 5cb445f0be2900bccb8a43a61524aebc68cd321ed8b8f7f5a38aee2dc5c15be8
holo/metrics.svg 3971 cc935c6312d2acf42369da14525a75ee35e12d3fd294951e91531b8d86bf5048
holo/receipt-chain-3d-v1-1.svg 2084 41c430bc60b27b119d4a3bc92aa5aed4f4da245d25093781c7a2d139d9e0f65b
receipts/publication.json.at-overlay-2026-11-26 1549 6acfb6fb8ffb55e4a4eb4d1b77cc36efdf83bada17c4ef018818d536f23b55c3 (frontier publication.json as it stood at overlay time, provenance receipt)