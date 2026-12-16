---
title: SZL Holdings
emoji: 🧾
colorFrom: gray
colorTo: gray
sdk: static
pinned: false
license: apache-2.0
short_description: Governed AI with verifiable receipts.
---
# SZL Holdings

**Policy-governed execution. Verifiable evidence for every action.**

SZL Holdings builds software, small models and datasets for governed AI. Policy decides before an agent acts; content-addressed receipts record what happened afterward. We publish failed evaluations alongside passing ones. Every status label on our cards links to the underlying receipt.

[Website](https://a-11-oy.com) · [Proof registry](https://a11oy.net) · [Source on GitHub](https://github.com/szl-holdings) · [Packages on PyPI](https://pypi.org/org/SZL-HOLDINGS/)

## Products

| Product | What it does | Status | Links |
|---|---|---|---|
| **A11oy** | Governed agent runtime: policy check before an action, signed or hashed receipt after it | Web application; capability status published per endpoint | [App](https://a-11-oy.com) · [Space](https://huggingface.co/spaces/SZLHOLDINGS/a11oy) · [Source](https://github.com/szl-holdings/a11oy) · [Capability status](https://a-11-oy.com/api/a11oy/v1/honest) |
| **Killinchu** | Evidence workspace for aviation, maritime and public-web observations, with source identity and receipt inspection | Research demonstration; not certified for operational use | [Space](https://huggingface.co/spaces/SZLHOLDINGS/killinchu) · [Source](https://github.com/szl-holdings/killinchu) · [Archive](https://huggingface.co/datasets/SZLHOLDINGS/killinchu-osint-corpus) |
| **Khipu** | 1.5B model family that proposes retrieval plans; a controller keeps execution and signing | Research; promotion blocked (abstention 2/6) | [GGUF](https://huggingface.co/SZLHOLDINGS/SZL-Khipu-1.5B-GGUF) · [Inference Lab](https://huggingface.co/spaces/SZLHOLDINGS/szl-model-inference-lab) · [Source](https://github.com/szl-holdings/szl-forge) |
| **Living Anatomy** | 3D atlas of governed-AI components and their linked evidence | Visualization; grants no action authority | [Space](https://huggingface.co/spaces/SZLHOLDINGS/anatomy) · [Source](https://github.com/szl-holdings/anatomy) |
| **hatun-mcp** | Model Context Protocol server for SZL tooling | Release status in repository | [Source](https://github.com/szl-holdings/hatun-mcp) |

## Datasets

| Dataset | Contents |
|---|---|
| [model-eval-receipts](https://huggingface.co/datasets/SZLHOLDINGS/model-eval-receipts) | Index of 28 evaluation receipts, including failed runs and abstention evaluations, each with a SHA-256 |
| [a11oy-verifiable-corpus](https://huggingface.co/datasets/SZLHOLDINGS/a11oy-verifiable-corpus) | A11oy receipts and proof claims with the material needed to check them offline |
| [szl-lake](https://huggingface.co/datasets/SZLHOLDINGS/szl-lake) | Governance evidence archive: attestations, SBOMs, doctrine snapshots, build provenance |
| [killinchu-osint-corpus](https://huggingface.co/datasets/SZLHOLDINGS/killinchu-osint-corpus) | Append-only, content-addressed observation archive; mixed source terms; not admitted for training |

## Verified computing: the quartet

One receipt format across four planes. Lead repositories: [szl-verified-frontier](https://github.com/szl-holdings/szl-verified-frontier) and [frontier-unification](https://github.com/szl-holdings/frontier-unification).

| Plane | Role | Repositories |
|---|---|---|
| Python | Orchestrates experiments, writes the receipt chain, runs CI. Never the authority for numerical correctness. | [szl-verified-frontier](https://github.com/szl-holdings/szl-verified-frontier) · [szl-receipt](https://github.com/szl-holdings/szl-receipt) · [szl-crosscheck](https://github.com/szl-holdings/szl-crosscheck) |
| Rust | Deterministic numerical kernels with versioned contracts and differential tests against Python. | [szl-verified-frontier](https://github.com/szl-holdings/szl-verified-frontier) · [frontier-unification](https://github.com/szl-holdings/frontier-unification) · [lip-core](https://github.com/szl-holdings/lip-core) · [szl-receipt](https://github.com/szl-holdings/szl-receipt) · [acoustic-validation](https://github.com/szl-holdings/acoustic-validation) |
| COFFEE | The materials language: layered stacks, frequency bands and certification targets, lowered to a canonical hashable form. | [COFFEE spec](https://github.com/szl-holdings/szl-verified-frontier/blob/main/docs/COFFEE-SPEC.md) · [defect physics](https://github.com/szl-holdings/frontier-unification) |
| Lean 4 + mathlib | Mathematical contracts: error bounds, tolerance predicates and refinement proofs toward kernel-facing bounds. | [lutar-lean](https://github.com/szl-holdings/lutar-lean) · [szl-verified-frontier](https://github.com/szl-holdings/szl-verified-frontier) · [frontier-unification](https://github.com/szl-holdings/frontier-unification) · [lean-rlvr-proving-ground](https://github.com/szl-holdings/lean-rlvr-proving-ground) |

**Audit.** The 10-pass audit of szl-verified-frontier has 10 of 10 pass receipts with all_ok true ([receipts](https://github.com/szl-holdings/szl-verified-frontier/tree/main/audit), charter dated Dec 1, 2026). A receipt shows a pass ran with every check exiting 0; it is not a certification.

**Limits.** Every claim beyond the receipts is PROPOSE-ONLY. No physical validation has occurred. Numerical certificates are not measured physics. Lambda uniqueness in lutar-lean is Conjecture 1, not a closed theorem.

## The estate on GitHub

Counts from the GitHub API, Dec 16, 2026, 1:42 AM ET. Public repos only. Domains come from files in each repo; a repo can sit in several.

| Domain | Repos | Where to start |
|---|---:|---|
| All public, active | 210 | [github.com/szl-holdings](https://github.com/orgs/szl-holdings/repositories?type=public) (35 more archived) |
| Python | 197 | 197 of 210 active public repos contain Python files; the other 13 are README-only PyPI mirror stubs. Start: [szl-forge](https://github.com/szl-holdings/szl-forge) · [szl-khipu](https://github.com/szl-holdings/szl-khipu) · [hatun-mcp](https://github.com/szl-holdings/hatun-mcp) |
| Rust | 5 | [szl-verified-frontier](https://github.com/szl-holdings/szl-verified-frontier) · [frontier-unification](https://github.com/szl-holdings/frontier-unification) · [acoustic-validation](https://github.com/szl-holdings/acoustic-validation) · [lip-core](https://github.com/szl-holdings/lip-core) · [szl-receipt](https://github.com/szl-holdings/szl-receipt) |
| COFFEE | 1 | [szl-verified-frontier](https://github.com/szl-holdings/szl-verified-frontier) |
| Material and physical science | 6 | [szl-verified-frontier](https://github.com/szl-holdings/szl-verified-frontier) · [frontier-unification](https://github.com/szl-holdings/frontier-unification) · [acoustic-validation](https://github.com/szl-holdings/acoustic-validation) · [szl-muhu-frontier](https://github.com/szl-holdings/szl-muhu-frontier) · [yarqa](https://github.com/szl-holdings/yarqa) (CFD) · [yarqa-argo-receipts](https://github.com/szl-holdings/yarqa-argo-receipts) (ocean profiles) |
| Lean 4 (7), with mathlib (4) | 7 | [szl-verified-frontier](https://github.com/szl-holdings/szl-verified-frontier) · [frontier-unification](https://github.com/szl-holdings/frontier-unification) · [lutar-lean](https://github.com/szl-holdings/lutar-lean) · [a11oy](https://github.com/szl-holdings/a11oy) · [lean-rlvr-proving-ground](https://github.com/szl-holdings/lean-rlvr-proving-ground) · [szl-forge](https://github.com/szl-holdings/szl-forge) · [szl-khipu-scholar](https://github.com/szl-holdings/szl-khipu-scholar) |
| Audit and verification | 32 | [eternal-auditor](https://github.com/szl-holdings/eternal-auditor) · [szl-evidence-mandate](https://github.com/szl-holdings/szl-evidence-mandate) · [szl-crosscheck](https://github.com/szl-holdings/szl-crosscheck) · [governed-receipt-verifier](https://github.com/szl-holdings/governed-receipt-verifier) · full list in [Holo-Live](https://szlholdings-readme.static.hf.space/holo/index.html) |
| PyPI mirror stubs | 13 | README-only repos that point at a PyPI project; packages at [pypi.org/org/szl-holdings](https://pypi.org/org/szl-holdings/) |

## Holo views

- [Estate Holo-Live](https://szlholdings-readme.static.hf.space/holo/index.html): GitHub repos, Hub assets, PyPI packages, edge traffic and readiness flags, each with source and fetch time ([data.json](https://szlholdings-readme.static.hf.space/holo/data.json))
- [Holographic Unify](https://huggingface.co/spaces/SZLHOLDINGS/holographic-unify) · [source](https://github.com/szl-holdings/holographic-unify)
- [Khipu hologram](https://huggingface.co/spaces/SZLHOLDINGS/khipu-hologram) · [source](https://github.com/szl-holdings/khipu-hologram)
- [Estate hologram](https://huggingface.co/spaces/SZLHOLDINGS/estate-holo) · [source](https://github.com/szl-holdings/estate-holo)
- [Energy hologram](https://huggingface.co/spaces/SZLHOLDINGS/szl-energy-hologram) · [source](https://github.com/szl-holdings/szl-energy-hologram)
- [Cosmos holo](https://huggingface.co/spaces/SZLHOLDINGS/szl-cosmos-holo) · [source](https://github.com/szl-holdings/szl-cosmos-holo) (its inference gateway answers /health and /v1/models; its x402 edge route returns 404; checked Dec 15, 10:45 PM ET)

## Research

- **Khipu Proof Loom**: exact arithmetic over 619 records from the Open Khipu Repository, with a pre-registered permutation null. [Space](https://huggingface.co/spaces/SZLHOLDINGS/khipu-proof-loom) · [Source](https://github.com/szl-holdings/szl-khipu)
- **P8: Basin-Insensitive Reliability**: [doi:10.5281/zenodo.24043620](https://doi.org/10.5281/zenodo.24043620)
- **P9: Certified Benchmarks as Honest Evaluation Instruments**: [doi:10.5281/zenodo.24043622](https://doi.org/10.5281/zenodo.24043622)
- **Formal AI Underwriting harness**: [github.com/szl-holdings/formal-ai-underwriting](https://github.com/szl-holdings/formal-ai-underwriting)
- **Governed receipt specification**: [github.com/szl-holdings/governed-receipt-spec](https://github.com/szl-holdings/governed-receipt-spec)
- **Lean formalization**: [github.com/szl-holdings/lutar-lean](https://github.com/szl-holdings/lutar-lean)

## How we label results

| Label | Meaning |
|---|---|
| `MEASURED` | A run produced this number and its receipt is published |
| `RESEARCH_CANDIDATE` | Trained and measured; not cleared for release |
| `PROPOSAL_ONLY` | Output is a proposal; a controller decides and executes |
| `NOT_PROMOTED` | Failed or has not passed a promotion gate |
| `FAIL (published)` | Failed evaluation, kept public as evidence |

A signature or receipt proves integrity and origin. It does not prove accuracy, safety, performance, compliance or authorization. Λ uniqueness is an open conjecture (Conjecture 1), not a proven trust property.

## Verify receipts

~~~python
from huggingface_hub import hf_hub_download
import hashlib, json

repo = "SZLHOLDINGS/model-eval-receipts"
index = hf_hub_download(repo, "data/index.jsonl", repo_type="dataset")
for row in map(json.loads, open(index)):
    path = hf_hub_download(repo, row["path"], repo_type="dataset")
    assert hashlib.sha256(open(path, "rb").read()).hexdigest() == row["sha256"], row["path"]
print("every receipt matches its index hash")
~~~

## Names

Product names are Quechua. A *khipu* is an Andean knotted-cord record; *ayllu* is a community; *hatun* means great; *killinchu* is the kestrel.

<sub>Source of truth: [github.com/szl-holdings](https://github.com/szl-holdings). Links on this page were checked on 2026-12-14. Counts are dated observations, not live metrics.</sub>

<!-- RESTORE-DEPENDENT (add after visibility restore is confirmed public; verify each URL returns 200 anonymously first):
- Products: Command Lab https://huggingface.co/spaces/SZLHOLDINGS/szl-command-lab · Second Brain https://huggingface.co/spaces/SZLHOLDINGS/szl-second-brain
- Models: https://huggingface.co/SZLHOLDINGS/SZL-Khipu-1.5B · https://huggingface.co/SZLHOLDINGS/SZL-Forge-1.5B-ReceiptAgent · https://huggingface.co/SZLHOLDINGS/SZL-Nemotron-Mini-4B-Estate-v1 · https://huggingface.co/SZLHOLDINGS/szl-kernels · https://huggingface.co/SZLHOLDINGS/szl-formulas · https://huggingface.co/SZLHOLDINGS/szl-govsign · https://huggingface.co/SZLHOLDINGS/governed-inference-meter
- Evidence: https://huggingface.co/datasets/SZLHOLDINGS/frontier-54-runs (system of record) · https://huggingface.co/datasets/SZLHOLDINGS/wave-logs
-->
