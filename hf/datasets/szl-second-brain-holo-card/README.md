---
license: other
license_name: mixed-source-review-only
language:
  - en
pretty_name: SZL Second Brain — Frontier Review Handles
size_categories:
  - n<1K
task_categories:
  - other
tags:
  - retrieval
  - provenance
  - review-required
  - szl-holdings
configs:
  - config_name: default
    data_files: frontier-handles.public.jsonl
---

<p><a href="https://huggingface.co/spaces/SZLHOLDINGS/szl-command-lab"><img src="https://raw.githubusercontent.com/szl-holdings/szl-brand/27d12e77fc0f9f1a0e5fae8b34adf2380d51d070/kit/logos/orbit-v2/suite/szl-icon-32.svg" alt="SZL Holdings" width="40" height="40" /></a></p>

# Second Brain · Frontier Review Handles
<!-- HOLO3D:v1 -->
## SZL Holo-Stats 3D

![SZL Holo-Stats 3D](assets/holo_stats_3d.svg)

*Live hub metrics, isometric holo render, geometrically non-overlapping, 2026-11-26T23:15Z. Receipts: SZLHOLDINGS/wave-logs mesh/2026-11-26/ouroboros/holo3d-cards/*

<p align="center"><img src="https://huggingface.co/datasets/SZLHOLDINGS/szl-second-brain-holo-card/resolve/main/holo/banner.svg" alt="SZL Holo Banner"></p>


Inspect 144 attributed review candidates through public citation handles, source references and reproducible digests.

**Artifact:** Public research and repository citation handles · **Stage:** DISCOVERED\_REVIEW\_REQUIRED

[Explore in Command Lab](https://huggingface.co/spaces/SZLHOLDINGS/szl-command-lab) · [Build](https://github.com/szl-holdings/szl-second-brain) · [Evidence](https://github.com/szl-holdings/szl-second-brain/blob/bb51e48b525569f546838dde3d25345fafd2998c/hub/frontier-dataset/README.template.md)

## Before you use it

- The fixed snapshot covers 10 source contracts and six research metadata records. Raw excerpts, paper full text and private graph content are excluded.
- Training, promotion and execution authority remain NONE. This index does not establish model or retrieval quality; Λ remains Conjecture 1.
- Digests establish byte identity, not independent accuracy or authenticity. Rights vary by source; no blanket open-data or paper full-text licence is asserted.

<details>
<summary>Technical details and original evidence</summary>

The retained source below is exact and may contain historical observations. Its dates, use restrictions, licenses and evidence boundaries continue to apply.

<!-- SZL-PRESERVED-TECHNICAL-BODY:START -->

# SZL Second Brain · Frontier review handles

**144 attributed candidates · 10 source contracts · review required.** This is a public index of handles, titles, digests, and source references. It is a data publication, not model weights or an inference service. The separate [575-chunk Alloy in-repo corpus](https://huggingface.co/datasets/SZLHOLDINGS/szl-second-brain-inrepo) is a different dataset.

| What is present | What it means |
|---|---|
| 138 Git-sourced candidates requiring review | Fixed public source contracts, including two operator-authored science forum summaries. |
| 6 research metadata candidates | Bounded public Crossref and arXiv metadata captures; paper full text was not downloaded. |
| `frontier-handles.public.jsonl` | Public citation handles with exact source revisions and content digests. Raw candidate excerpts are omitted. |
| `frontier-state.v1.json` | The exact reviewed state bytes from GitHub, retaining source counts and review status. |
| `publication.json` | A source commit and SHA-256 binding for every source and published file. |

The [canonical Python source](https://github.com/szl-holdings/szl-second-brain/tree/3a7d935f159abc1b13915dddb6de72ac8eb395a2) generated this snapshot. The source candidate JSONL is SHA-256 `7b8766cbb5488be7c5720a7b01ba4b1871d24eb503f385aff8475db02cfe1a74`; the published handles are SHA-256 `faa1a4444e79dbd212378e1acec023450f6deacd04ea2ff437872e49a62979dc`. The exact state file is SHA-256 `18b6624cb9c15d0a83848fc3dc3252c5100d0cbf043fb88a247bd89cc5432518`, its candidate set digest is `7b8766cbb5488be7c5720a7b01ba4b1871d24eb503f385aff8475db02cfe1a74`, and the reviewed research metadata snapshot is SHA-256 `d63cb1e11373807362632cae45b51263eb97ecbc8168a2ea6af85958a3f74c86`. These hashes establish byte identity, not independent accuracy or source authenticity.

## Use and limits

Search or inspect these handles as **DISCOVERED_REVIEW_REQUIRED** candidates. Follow each handle's repository, path, revision, and digest to assess its source. The public Second Brain API returns handles; authorized content hydration remains a separate controller decision. This dataset contains no private graph rows, raw research paper text, credentials, training set, weights, or tool authority.

Training authority: **NONE**. Promotion authority: **NONE**. Execution authority: **NONE**. No measured retrieval quality, model improvement, AGI, or theorem follows from this index. Λ-uniqueness remains Conjecture 1.

## Rights and attribution

The rows aggregate references to several public repositories and public research metadata services. Rights vary by source. No blanket open-data licence or paper full-text licence is asserted by this dataset card; follow each handle to the original work and its terms. The source package's Apache-2.0 code licence does not automatically grant rights to third-party source material.

## Reproduce the publication

From the verified GitHub main revision shown above, run `python scripts/publish_frontier_dataset.py --receipt /path/to/new-plan.json` to validate the source and preview the fixed publication. The explicit `--apply` form writes only this dataset and compares every published byte at the immutable Hub revision. No API key is needed for reading this public dataset; publishing uses an existing authorized organization session.

<!-- SZL-PRESERVED-TECHNICAL-BODY:END -->

</details>


Artwork: SZL Orbit · © 2026 SZL Holdings / Stephen Lutar · [CC BY 4.0](https://github.com/szl-holdings/szl-brand/blob/27d12e77fc0f9f1a0e5fae8b34adf2380d51d070/kit/LICENSE).

## Card completeness (2026-11-12)

This section adds required card sections the card above did not have. It states only what files in this repository and the estate's own receipt datasets show; nothing here is a new result.

### Provenance

Not yet documented. As of 2026-11-12 the card has no provenance statement: who created this data, how it was collected or generated, from which sources, and what filtering was applied. The owner should add this before the dataset is relied on.


---

## SZL estate showcase card

# szl second brain holo card

A receipt-bearing dataset of the [SZL Holdings](https://huggingface.co/SZLHOLDINGS) estate: every artifact family carries its dated audit and source links.

- **Dataset:** [SZLHOLDINGS/szl-second-brain-holo-card](https://huggingface.co/datasets/SZLHOLDINGS/szl-second-brain-holo-card)
- **Frontier dataset this card describes:** [SZLHOLDINGS/szl-second-brain-frontier-candidates](https://huggingface.co/datasets/SZLHOLDINGS/szl-second-brain-frontier-candidates)
- **Source (GitHub):** [szl-holdings/szl-second-brain](https://github.com/szl-holdings/szl-second-brain)
- **Signed manifest:** holo/holo-manifest-v1-1.json still names the old frontier dataset and head 5020abd3 (see REHOME.md). Re-issue pending; until then the signature covers those old bytes only.
- **Canonical source:** https://github.com/szl-holdings (org)

<p><img src="assets/szl-card/mesh-receipts.svg" alt="Receipt families" width="720" /></p>

<!-- szl:showcase-card v1 generated 2026-11-20T05:40:05Z by szl-holdings/estate-cards weaver v0.1.0 -->

<sub>Generated by the [estate-cards weaver](https://github.com/szl-holdings/estate-cards) (stdlib Python, deterministic SVG, KANCHAY palette). Numbers labeled MEASURED/REPORTED/UNKNOWN with capture time 2026-11-20T05:40:05Z UTC; verify at source. Card id f861c6ba71811405.</sub>


## Receipts

Estate dataset showcase stamp 2026-11-25 (measured; no fabrication).
- Dataset revision at stamp: f90859e1a8e3
- Receipt artifacts in this dataset:
  - [assets/szl-card/mesh-receipts.svg](https://huggingface.co/datasets/SZLHOLDINGS/szl-second-brain-frontier-candidates/blob/f90859e1a8e35c9fde09cecd1f629aef12698c0a/assets/szl-card/mesh-receipts.svg)
- Estate receipts ledger: [wave-logs](https://huggingface.co/datasets/SZLHOLDINGS/wave-logs)
- Source: [szl-holdings](https://github.com/szl-holdings)
<!-- SZL-DATASET-RECEIPTS-SHOWCASE-20261125 -->

---
Governance: SZLHOLDINGS estate asset, provenance-governed (measured truth doctrine).
