# Rollout verdicts — December 28, 2026 follow-through

This checkpoint records concrete source repairs, bounded execution evidence, and the remaining admission requirements. The accompanying [machine-readable checkpoint](../data/rollout-checkpoint-20261228.json) preserves exact revisions, original timestamps, and artifact hashes. It does not certify every repository in the organization or declare a model ready for production.

The December 26 execution evidence was recovered byte for byte during the December 28 continuation. The recorded CPU inference was not repeated, and the missing temporary checkpoint directories were not reconstructed by downloading weights again. Original UTC run times remain below; the follow-through date does not turn historical observations into fresh measurements. The current upstream source base for this work is [estate-cards `e8f2dbb`](https://github.com/szl-holdings/estate-cards/commit/e8f2dbbf45af3f2ca3f694e078dc72769bd8729a).

## Current dispositions

| Workstream | Disposition | Evidence and remaining boundary |
| --- | --- | --- |
| Clipstral retrieval backend | Merged source; historical full-checkpoint CPU execution passed | [PR 58](https://github.com/szl-holdings/szl-retrieval-bench/pull/58), exact merge and smoke receipt below. Functional inference is distinct from quality evaluation. |
| Clipstral on the historical A11oy cohort | Measured single-model local pilot | Five documents, fifteen original queries, twenty actual vectors, preregistered k=3. Ten positive queries have retrieval metrics; five abstention queries retain uncalibrated diagnostics. |
| Clipstral versus Ovis | Blocked; no two-model result | A real cohort exists, but a compatible two-model protocol, Ovis embeddings, and an admitted execution route remain unestablished. |
| Hatun HTTP smoke client | Merged source; remote integration unmeasured | [PR 249](https://github.com/szl-holdings/hatun-mcp/pull/249) repaired the smoke client. No remote Hatun call or native agent integration was observed. |
| Native Mistral agent / GLM-5.4 cases | `HOLD_ACCESS` | Offline requests, fixtures, admission checks and unavailable receipts exist. Native provider entitlement, admitted Hatun transport, and billing admission remain required. |
| Holo publication and renderer | `VERIFIED_PUBLICATION_AND_LIVE_BROWSER` | [PR 1195](https://github.com/szl-holdings/.github/pull/1195) and [corrective PR 1201](https://github.com/szl-holdings/.github/pull/1201) merged. Source `7914a3c` published as HF `65d4d82`: all 41 immutable files and 40 runtime files verified; the final actual-browser check passed 17/17. Earlier failures remain below. |

`model_promotion_authorized` is false for the evaluation records. That field applies to model promotion; it does not deny the authorized source repair and publication work.

## Holo: protected source, publication, and live browser verified

[Central PR 1195](https://github.com/szl-holdings/.github/pull/1195) merged to protected main at `2026-12-29T03:58:54Z` as [`4ce8cad14a5dc467c4157b3813f008efa47a87f4`](https://github.com/szl-holdings/.github/commit/4ce8cad14a5dc467c4157b3813f008efa47a87f4). GitHub readback confirms the merged PR, source head `ad5be7405100adeb6f6e437d61db857a1387bfbc`, and tree `4c5fd2e1b794a6b5f0184165000dd0956b10618a`. The merge-group readback recorded 21 successful workflows out of 21. The older e35 candidate's readiness claim remains historical and withdrawn.

The first publication created Hugging Face commit [`1da95a511239f3b7aac3e58a5a4330b68f40709f`](https://huggingface.co/spaces/SZLHOLDINGS/README/commit/1da95a511239f3b7aac3e58a5a4330b68f40709f), but [publisher run 52445133847](https://github.com/szl-holdings/.github/actions/runs/52445133847) ended in **`COMMIT_CREATED_UNVERIFIED`**. Job `162237464441` failed at `2026-12-29T04:09:34Z`: the immutable `.gitattributes` contract expected 141 bytes, while Hugging Face stored 194 bytes after adding the exact 53-byte line `holo/preview.png filter=lfs diff=lfs merge=lfs -text` followed by a newline. The served file's SHA-256 is `f27aac1203675e8c039a89e2d5117bf8a08157efefe2aa0383b29ed5b48c4d82`. Publisher runtime-file checks were not reached. The initial Hub commit remains an unverified attempt.

A separate real-browser check at `2026-12-29T04:02:21.598Z` recorded **15 passes out of 16 checks**. It found that the served Holo HTML included Hugging Face's exact social-metadata block, which the runtime manifest had not declared. This was a second contract mismatch; it was not the cause reported by the publisher's earlier immutable-file gate. Both observations remain part of the record.

[Corrective PR 1201](https://github.com/szl-holdings/.github/pull/1201), reviewed at [`e48db096c31d907462e66db2d9b7a92536582707`](https://github.com/szl-holdings/.github/commit/e48db096c31d907462e66db2d9b7a92536582707), has tree `b402a38516e50f664b46f59fef04475f8f372405` on base `4ce8cad`. It explicitly includes the 53-byte preview LFS mapping and declares the existing exact 101-byte bootstrap plus 482-byte social transform used by the served HTML. Immutable-file verification remains exact. The initial correction head [`5c577631abaec4a1f4b623299aaf00dc1295a5ce`](https://github.com/szl-holdings/.github/commit/5c577631abaec4a1f4b623299aaf00dc1295a5ce) retained a hosted test failure because its expected value still described the bootstrap-only policy. The final reviewed head updates that complete literal and the validators; all 370 local tests and the hosted publisher and repository tests passed. The correction merged at `2026-12-29T04:31:04Z` as signed, GitHub-verified commit [`7914a3c52c5dce57a48d1aa3c6ef9dca200c5ec3`](https://github.com/szl-holdings/.github/commit/7914a3c52c5dce57a48d1aa3c6ef9dca200c5ec3), retaining exact tree `b402a38516e50f664b46f59fef04475f8f372405`. The merge queue recorded 21 successful workflows out of 21.

The final reviewed effect receipt has SHA-256 `6881e3ece6b38708dd6dd1bf4ca54964a639ee181b3e176043ef83e80b1979df` and decision digest `sha256:0cff88bde4a0f8f36fe9d0bb3384742a16d0a66b156ad170e9f1c42cd20ccda5`. It records 70 ALLOW, zero DENY, zero unbound effects, and five conflicts unchanged from protected base. Its overall verdict remains `REVIEW_REQUIRED`; those effect counts alone are not a deployment-verification result. The older scheduled [run 52448711815](https://github.com/szl-holdings/.github/actions/runs/52448711815), started at `2026-12-29T04:26:35Z` from the original `4ce8cad` source, also ended in `COMMIT_CREATED_UNVERIFIED`. It created HF commit `320c0a925d1d66e989bc419ed14f813dd6229c51`. This time all 41 immutable files passed; only `holo/index.html` failed among the 40 runtime files. Manifest bookends and the remote file set matched. Its report hashes to `427474c1658c046c032a1053886bcd28706be59f978e8fedec8b195fa26e169c`. This observed runtime failure is separate from the first publisher's LFS-attributes failure.

**Corrected publication is verified.** [Run 52449294040](https://github.com/szl-holdings/.github/actions/runs/52449294040), job `162253830673`, completed successfully on its first workflow attempt at `2026-12-29T04:38:07Z`. It binds protected source `7914a3c52c5dce57a48d1aa3c6ef9dca200c5ec3` to HF commit [`65d4d827c8ab6323a026fce9ff0adb8d86430c35`](https://huggingface.co/spaces/SZLHOLDINGS/README/commit/65d4d827c8ab6323a026fce9ff0adb8d86430c35). All **41 immutable files and 40 runtime files**, the remote file set, and the manifest bookends passed. The canonical verification report hashes to `2b020ca4bb684e823b5561e5172b9d786fc276154d3769679dd00e4e49cd767c`.

The final read-only [production Holo browser check](https://szlholdings-readme.static.hf.space/holo/index.html) passed **17/17** at `2026-12-29T04:39:15.793Z`. It checked the actual declared HTML transform, exact app/CSS/snapshot bytes, the bound data and source revision, 2D/3D visibility and input, the pinned Three.js 0.170 modules, native tab hide/show, one active animation chain, and teardown on return to 2D. There were zero page errors, warnings, or blocked requests. No data or clock was replaced, and no site writes were made. The receipt hashes to `ed73b0399c8f0fcf7867554b57f58f1aabdec259a91e1b2962b9e3a5e84939ec`; its manifest binding is `15c06004a8f9090821104c5630eb7888f55b2558a9fd00e1d0c6cbe8ccbb5f41`. This is a bounded Chromium/WebGL2 check through SwiftShader. Hardware GPU behavior and long-duration reliability remain unmeasured; no model is promoted.

The upstream renderer backport is [estate-cards PR 53](https://github.com/szl-holdings/estate-cards/pull/53). Its source-only head `713f8a2b4467e612448819710c58099d757b0819`, tree `1e6fbe4ae814e22fe0894babd48e10713563b4a2`, passed all eight check runs. This rollout Markdown, its JSON checkpoint, and the README link extend that same PR while preserving the frozen app, stylesheet, and path-adapted JavaScript contract. At this checkpoint the PR remains a draft for normal review and hosted checks; it does not publish Hugging Face assets.

### Dated public inventory observations

The historical screening baseline and the first live publication have separate source timestamps. The [December 26 snapshot](https://github.com/szl-holdings/.github/blob/e35cbafcdae4dbb6af55382027a2d112f8abd58d/huggingface/org-card/holo/data.json) remains the basis for the earlier inspection of 161 dataset IDs.

| Hugging Face observation time (UTC) | Models | Datasets | Spaces | Kernels | Scope |
| --- | ---: | ---: | ---: | ---: | --- |
| `2026-12-26T23:42:08Z` | 123 | 161 | 91 | 14 | Historical screening baseline |
| `2026-12-29T03:59:25Z` | 123 | 155 | 90 | 14 | First unverified publication; retained failure record |
| `2026-12-29T04:37:51Z` | 123 | 155 | 90 | 14 | Corrected, verified publication; final browser 17/17 |

The first live snapshot's data hash is `fa7f9ad98229bac76a58cf5b6efa07662447c7ef9b77cd50629507a86b6858da`. The browser observed it at `2026-12-29T04:02:21.598Z`, rendered 617 nodes across the chart's layers, and correctly showed four of five sources as LIVE. All four Hugging Face inventories were explicitly complete. Cloudflare remained a dated snapshot observed on `2026-12-15T03:49:46Z`. The first live browser record, including the failed asset-byte check, is preserved with SHA-256 `7e30206f2a15203d74b2bde1c2f1b5af13343e29d1c62984d07b84b70a129260`.

The final [immutable published data](https://huggingface.co/spaces/SZLHOLDINGS/README/resolve/65d4d827c8ab6323a026fce9ff0adb8d86430c35/holo/data.json) is 337,076 bytes with SHA-256 `3e0ce287b8b91207cd3f91642b51c05ce6cae737b2e395fc39400ed275dc4f14`, generated at `2026-12-29T04:37:51Z`. The final browser received these exact bytes at `2026-12-29T04:39:13.137Z`. All four HF groups were complete. The same publication recorded 352 public GitHub repositories: 204 active and 148 archived. The browser rendered 617 visible 2D nodes and correctly showed four of five sources as LIVE. Cloudflare remained the December 15 historical snapshot, and platform feature flags remained unavailable.

These are separate dated observations. The final counts do not replace the earlier 161-dataset screening baseline or establish that every repository was deeply audited.

## Retrieval backend and full-checkpoint smoke

The retrieval implementation merged as [`995a36e6f5b64b74f1bb7ebd889716f274c63b14`](https://github.com/szl-holdings/szl-retrieval-bench/tree/995a36e6f5b64b74f1bb7ebd889716f274c63b14), after tested head `f7165e76828de6be9a9a07c709b111ae2c94dd9b`. It uses a reviewed local implementation, exact source and weight manifests, bounded text/image inputs, native embedding dimensions, and input-bound scoring receipts. The model path uses `trust_remote_code=False`. Historical validation recorded 64 new tests, a 431-test suite with 94 subtests, and an actual tiny-random-weight CPU forward pass.

The full model is [`mistralai/Mistral-Multimodal-Embed-1B` at `bfdaf7bd6fd65a1c3c5cbb3cecf884ce153751ff`](https://huggingface.co/mistralai/Mistral-Multimodal-Embed-1B/tree/bfdaf7bd6fd65a1c3c5cbb3cecf884ce153751ff). Its complete pinned checkpoint then ran two text inputs and one bounded synthetic image through the actual adapter on CPU. All outputs had 1,024 finite dimensions and unit norms. The smoke began `2026-12-26T23:55:00.841135+00:00` and finished `2026-12-26T23:55:55.054821+00:00`; its recorded elapsed time is 54.2137 seconds.

The recovered smoke receipt has SHA-256 `a49324cf5fe1949c4ced17b78208f1121d6994bcad41563768e32fb598c5489c`. It is an unsigned functional record. It contains no retrieval-quality comparison, external benchmark result, independent inference attestation, or model-promotion decision.

## Measured single-model A11oy pilot

The [historical A11oy source revision `840e33c8180c322381197fa35b98b0e86a28a27e`](https://github.com/szl-holdings/a11oy/tree/840e33c8180c322381197fa35b98b0e86a28a27e/research/brain-evidence-admission) supplies five document texts and fifteen manual relevance judgments from one adjudicator. The pilot verified twenty-one public source files and their declared Apache-2.0 license and source bindings. It preserved the original texts and all labels, including every `ABSTAIN` case. Training use remains prohibited by the cohort contract.

The [canonical document source](https://github.com/szl-holdings/a11oy/blob/840e33c8180c322381197fa35b98b0e86a28a27e/research/brain-evidence-admission/canonical-index.json) hashes to `1ecbdfe79f16963e3edbce990160e19938785ca40b3dfe0a82968d003781b1ff`; the [original qrels](https://github.com/szl-holdings/a11oy/blob/840e33c8180c322381197fa35b98b0e86a28a27e/research/brain-evidence-admission/qrels.json) hash to `e6fb9b6b7fba08b8107e92289eb11b647e88013bb56b2311e7fefdd09b4962eb`. Historical producer hashes for two source files differ from the later observed main branch. The pilot therefore binds the consistent historical producer revision explicitly; that observation does not establish a broken current pipeline, and no original receipt was repaired or rewritten.

The evaluation-only protocol fixed **k=3 before inference**, with no text prefixes, trimming, translation, or truncation. Labels were not model inputs. The existing full checkpoint generated all twenty 1,024-dimensional vectors, using four CPU threads, within a 120-second process limit. No new checkpoint download, GPU execution, or provider job was needed for this pilot.

| Original positive-query metric | Result across 10 queries |
| --- | ---: |
| Recall@3 | 1.0000 |
| nDCG@3 | 0.9631 |
| MRR | 0.9500 |
| MAP | 0.9500 |
| R-precision | 0.9000 |
| P@3 | 0.3333 |

Nine positive queries ranked their gold document first. Q03 ranked `formula:F10` second, behind `repo:szl-lake`; the error remains in the record. All five original abstention queries retain their rankings and scores. There was no calibrated refusal threshold or refusal classifier, so refusal accuracy remains null and no refusal-pass claim is made.

| Event | Original UTC time |
| --- | --- |
| Protocol created | `2026-12-27T00:23:39.701446+00:00` |
| Process started | `2026-12-27T00:23:57.448762+00:00` |
| Text inference started | `2026-12-27T00:24:10.435327+00:00` |
| Receipt completed | `2026-12-27T00:24:14.568543+00:00` |

These timestamps are December 26 in America/New_York. The receipt records 17.119929 seconds elapsed and 4.096059 seconds of text inference. Independent standard-library replay verified all twenty finite unit vectors, the original fifteen labels, source hashes, event ordering, rankings, and metrics without loading the model again.

The preregistration content hash is `b55f8b667662a8c3c2ad74b13bbb81cd3aee09d2f68f21f9a2ce3ffcc0809553`; its file hash is `bf848d2a22eab245528ae4133b6406250fe2c50f0c69078a416a27aec90decc6`. The receipt file hash is `1d0adcb63f1f86d1c2da3e44f8dce10a1b05a05253df8c95b0a545d59518abce`. The complete checkpoint JSON also records both vector-file hashes. These hashes bind preserved bytes; they do not provide a trusted signature or independent inference attestation.

This small, source-derived pilot has one adjudicator and no established external validity. Its measurements do not establish model superiority, benchmark leadership, calibrated abstention, or production readiness.

## Existing cohorts and the blocked Ovis comparison

The original December 26 follow-up inspected the 161 public dataset IDs collected by the Holo registry at `2026-12-26T23:42:08Z`, read sixteen plausible candidates' cards and file inventories, and inspected four bounded row previews. It also followed the exact retrieval references to A11oy and Second Brain. This records the inspected coverage; it is not a claim to have audited all dataset contents.

The five-document A11oy cohort is now bound to the completed Clipstral pilot. The [Second Brain corpus](https://huggingface.co/datasets/SZLHOLDINGS/szl-second-brain-inrepo/tree/16b21e4369a6b57555b82498a7cc4c03faf3d8a5) contains 575 chunks; its [frozen query source](https://github.com/szl-holdings/szl-second-brain/blob/51502e82f7d3f1aab86fb891c7b72682ec508253/tools/bm25_eval/frozen_queries.v1.json) supplies twenty-one positive and nine abstention queries. The supplied generic comparison runner caps the corpus at 512 rows and requires positive qrels for every query. Neither cohort may be silently trimmed, relabeled, or stripped of abstention cases to fit those gates.

The candidate Ovis model is [`ATH-MaaS/Ovis-Omni-Embedding-3B` at `08547b8479edc10edc9878597438ebd076f74dff`](https://huggingface.co/ATH-MaaS/Ovis-Omni-Embedding-3B/tree/08547b8479edc10edc9878597438ebd076f74dff), with 2,048-dimensional output. The [public evaluation policy](https://github.com/szl-holdings/platform/blob/ca298c3d6bd8c56b047d65c265f670ee0ba5475c/docs/aef/ovis-omni-evaluation.md) retains `EVALUATION_HOLD`. Controlled evaluation depends on its established gates; that state is not production-serving permission.

The original host and source inspection did not establish a current admitted worker route, the pinned runtime/processor inventory, or Ovis embeddings for a compatible comparison. It did not establish that no route exists globally. No Ovis weights were downloaded, no old GPU job was resumed, and no two-model scores were generated. The offline runner remains executable on supplied admitted vectors and qrels, with bounded reads, exact-byte verification, strict JSON parsing and separate native embedding spaces. Its ten regression tests passed. The real comparison is still blocked on compatible admitted inputs and an established execution route.

Before a comparison attempt, bind a protocol that preserves the chosen cohort's labels and denominators, establish the Ovis runtime and current execution admission, and generate matching input-bound embeddings. The Ovis follow-up remains **unscheduled**.

## Hatun and native Mistral evaluation

[Hatun PR 249](https://github.com/szl-holdings/hatun-mcp/pull/249) merged as [`8153a6aac9ea0dd758e54d1cbe04b5b9615055cd`](https://github.com/szl-holdings/hatun-mcp/tree/8153a6aac9ea0dd758e54d1cbe04b5b9615055cd), from tested head `61eecb09e54d526e54e2f1ea4d895318555668ea`. The client now uses the admitted `/mcp/` path, requires an operator-provided credential, sends one authorization header, calls the allowed local sigmoid calculator, and checks its refusal fixture. Historical validation recorded thirteen client tests in each of two environments and a hosted suite of 547 tests with 322 subtests. Source and container tests do not establish a running authenticated remote service.

The native `mistral-large-4` agent configuration and `zai-glm-5-4` evaluation remain unexecuted. Seventeen offline tests validate the prepared fixtures, exact request bindings, token and budget admission, transport bounds, and one-call tool permission. Two generation cases were prepared with a $1 ceiling. That ceiling was a prepared execution bound, not an observed account budget or user-stated spending authorization. Observed spending, provider answers, and evaluation metrics are absent. The authorized native credential, admitted Hatun transport, and existing billing/token-count admission remain required. An available Ollama model alias does not establish entitlement or billing controls for the separate native provider route.

## Actual model-assisted coding

The historical `nemotron-3.5-super:cloud` contribution supplied three accepted regression methods: `test_stale_text_binding_is_blocked`, `test_zero_vector_is_blocked`, and `test_qrels_query_mismatch_is_blocked`. They exposed three concrete preflight defects before correction, passed after correction, and are part of the ten-test standalone comparison handoff. They were not retroactively added to the earlier merged retrieval PR. The accepted methods hash to `3ed931ca7e13664076fbac1aed69e8128f832f103adff0b7d01d2505d9d5f596`.

During this December 28 continuation, the same verified Ollama alias produced the `completeMetric(sources, key)` helper adopted unchanged for Holo aggregate totals. Seven independent checks passed: complete totals including zero, rejected partial/unconfirmed inventories, mixed complete/partial inputs, malformed collections, invalid metric values, overflow, and frozen-input preservation. Two proposed RAF helpers failed executable stale-callback checks and were rejected. The accepted helper's generated final content is 684 bytes with SHA-256 `2134ce36d20154baf58904d18f6ae1b734233bdcfd57d603c44307a17036e06b`. The saved 685-byte helper file hashes to `4223f191d8e364f91771f7e546cc38b8ef67ec40c6e4df7f7e9d68a7c1d92762`: its only change is one appended terminal LF byte. Every preceding function byte is unchanged. Only final model content and sanitized execution metadata were retained.

Kimi Pro, through `kimi-k3.1-pro:cloud`, supplied the accepted regression bodies `duplicate visibility events keep a single frame chain` and `saved callback is inert after disposal`. Both bodies were retained unchanged and passed in the 28-test source-bound suite. A third proposed test was rejected because its manually invoked callback did not follow the harness's pending-frame semantics. Its generated final-content hash is `a016bd8deb8a2d8b821a9ce0cbfee75e26c4e54fdb064f3fc15b7d355ebcf95e`; only final content and sanitized metadata were retained.

The current renderer changes cancel stale animation callbacks, retain a single active frame chain, serialize asynchronous mode switches, remove listeners and observers, dispose application scene and postprocessing resources, release only the detached WebGL capability probe, explicitly switch SVG visibility, and show unavailable totals when contributing inventories are incomplete. The frozen renderer passed 28 source-bound Node tests and 34 fresh Chromium checks using a real WebGL2 context through SwiftShader. Tests exercised repeated mode switches, hidden-page scheduling, initialization failure, explicit SVG visibility, incomplete aggregates, and resource cleanup. The completed teardown left zero application buffers, shader programs, framebuffers, or renderbuffers. The final placeholder-texture diagnostic removed strong tracking references to textures and observers. After forced collection, live fallback texture wrappers remained **3 / 3 / 3** across three retired cycles, while collected wrapper counts were **1 / 5 / 9**. This measures JavaScript reachability only; native GPU-driver memory deallocation remains unmeasured. The diagnostic receipt hashes to `76c6bff5b44c0286612b37ec79a66fc26810ea893f817b8ccde466d0e2294938`.

The upstream backport on `e8f2dbbf45af3f2ca3f694e078dc72769bd8729a` also passed all 28 JavaScript tests and 41 Python Holo contract tests on Desktop Commander. The full offline-admission command then passed **173 tests on Python 3.12.10**; the 41 Holo tests are a subset, not an additional test total. The app and stylesheet are byte-identical to canonical; the test adapts only two literal asset paths. The browser receipt is dated `2026-12-29T03:26:28.259Z` and hashes to `8bcdb40031390aae12db77718fbc3b039417aca6792ccfb2d74c3a6af5cfee44`. The protected-source merges, verified publisher result, and separate 17/17 actual-site check are recorded above. The 34 source-bound browser checks remain a separate synthetic-fixture result; they are not relabeled as the production-site test.

## Follow-up scope

The January 5 follow-up covers official Crashtral weights, GLM-5.4 open weights, and Managed Agents general availability. It does not schedule an Ovis cohort/route check, create a provider job, or grant model-promotion admission. Any later publication or evaluation result must carry its own exact revision and observed receipt.
