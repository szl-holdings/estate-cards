# Croissant 1.1 metadata for flagship datasets

**Status: LANDED (compatibility mapping; NO certification claim).**

Vocabulary version recorded in every generated file via
`dct:conformsTo: http://mlcommons.org/croissant/1.1`.
Spec: [croissant-spec-1.1.md](https://github.com/mlcommons/croissant/blob/main/docs/croissant-spec-1.1.md)
(published 2026-01-29). Lineage: `szl-brand docs/croissant-11-mapping-v1.md`
(PROPOSE_ONLY draft, cited as mapping doctrine, not as authorization).

## What landed

| Path | What it is |
|---|---|
| `tools/croissant11.py` | Stdlib-only Croissant 1.1 JSON-LD builder. Fail-closed: refuses unparseable input, mixed-type fields, and missing descriptions. Facts (sha256, byte size, record counts, field names/types) are MEASURED from the file bytes. RAI statements are copied ONLY from supplied metadata (`--rai-json`); missing keys are reported under `missing_rai` and NEVER filled or invented. Deterministic: same facts in, same bytes out. |
| `data/croissant-11/evalten-a11oy-mini-20261129.jsonld` | Croissant 1.1 metadata for the flagship evalten dataset (`SZLHOLDINGS/evalten-results-20261129`), measured from `data/evalten-a11oy-mini-20261129.json` (sha256 `2cef2dd5...`, 3604 bytes, 7 measured records + 3 verdict records). The dataset `url` is the HF dataset linked from the data file's own `cells_dataset` field, not invented. |
| `tests/test_croissant11.py` | 10 stdlib tests incl. the load-bearing DRIFT GATE: rebuilding from `data/evalten-a11oy-mini-20261129.json` must equal the committed JSON-LD byte-for-byte. If the data file is edited without regenerating the metadata, CI fails. |

## Honesty lines

- NO certification claim is made. The files are compatibility mappings to the
  MLCommons Croissant 1.1 vocabulary; the vocabulary version is recorded, and
  validation is the in-repo drift gate, not an external certification.
- `isLiveDataset` is `false` (static dated receipt file, measured).
- `dateModified` is measured from the data file's own latest `ts` value.
- The description is copied verbatim from the data file's `note` key.
- `missing_rai` lists every Responsible-AI statement NOT supplied; nothing is
  silently filled.
- Publishing this metadata to the HF dataset repos remains owner-gated via the
  `weaver/rollout_hf.py` doctrine (`SZL_HF_CARD_PUBLISH_TOKEN` +
  `SZL_HF_CARD_APPROVED_TARGET`); this lane stages the metadata in the canonical
  source only.

## Rollback

File removal only (delete `tools/croissant11.py`, `tests/test_croissant11.py`,
and `data/croissant-11/`); no other surface depends on them.
