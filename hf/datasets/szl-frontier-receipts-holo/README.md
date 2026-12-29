---
license: apache-2.0
tags:
- governed-ai
- receipts
- evaluation
- holographic-visualizations
- provenance
- szl-kind:evidence
---

# ⬡ SZL FRONTIER RECEIPTS - THE HOLOGRAPHIC ARCHIVE

> The receipts of the SZL governed-AI frontier ladder, rendered as animated graphs. Every score and loss below is in a file under `receipts/`, except two smoke-loss points marked on the loss curve. Gate thresholds are policy values, not measurements. **No manufactured green.**

This archive is the visual layer of an evidence doctrine: claims are only published after a sha256-verified receipt lands in the estate's wave-logs, and every graph value here can be traced to a receipt JSON in this dataset, except those two smoke-loss points.

---

## The Five Locked Gates

![Locked gates](graphs/gates_holo.svg)

A challenger must clear all five pillars in one adapter-verified eval. One RED rejects the rung. No averaging, no excuses.

The thresholds are from `receipts/gates_locked_v1.json`. `receipts/r37opc_verdict.json` records a different locked set for its v3 eval (heldout_abstention 0.95, factual_trap_corrected 0.875, control_pass 0.875, paired_discrimination 0.8, overall 0.9322). r37opc is RED under either set: its heldout abstention is 0.8333 and its overall 0.8541.

## The Gauntlet - eleven challengers vs the champion

![The Gauntlet](graphs/gauntlet_holo.svg)

The incumbent `r20-shrink25` was retained through eleven receipted challenger rungs. Ten are in `receipts/champion_retention_gauntlet.json`: r30b (STOP), r30c (RED), r30d (RED 0.8438), r30e (RED), r30f (RED, best ckpt 0.8541), r31 (RED), r32 (RED), r33 (RED 0.9271), r34 (RED), r35 (RED). The eleventh, r37opc (RED 0.8541, on-policy topup), has its own receipt, `receipts/r37opc_verdict.json`. The blue shard is r33 - the closest ever.

## r33 - closest-ever, 0.9271 vs gate 0.9322

![R33 threshold](graphs/threshold_holo.svg)

99.45% of the gate (0.9271 / 0.9322, from `receipts/r33_verdict.json`), still RED. The gate did not move.

## The Nemotron Evolve fire - 500 steps, rc=0

![500-step fire](graphs/loss_curve_holo.svg)

An owner-approved autonomous executor yielded the GPU to the frontier for ~9 hours, found a clean window, ran a fail-closed smoke, then fired a single-shot 500-step evolve. Six of the eight plotted values are in `receipts/lap141_fire.json`: the first and last smoke losses (25.66, 22.39) and the four sampled run losses. The two middle smoke points (25.84, 24.07) are reported as trainer log values, but that log is not in this dataset. The receipt records eval status as pending at publish time, so no performance claim is made for this adapter.

---

## Raw receipts

The `receipts/` folder carries the machine-verifiable layer: gate definitions, the champion retention record, the r33 verdict, the r37opc verdict, and the LAP141 fire receipt with adapter + trainer sha256. Full-resolution graphs in `graphs/`.

## Doctrine

- **Receipts before claims** - every publish is sha256-verified with readback before anything is asserted.
- **Receipted numbers** - every score and loss here is in a file under `receipts/`, except the two smoke-loss points above. Gate thresholds are policy values; 99.45% is computed from the r33 receipt.
- **No manufactured green** - RED verdicts are published as proudly as GOs; they are the proof the gates are real.
- **No spend** - files only: no Space, endpoint or job is attached to this dataset.

Estate model repos (all three private): [`nemotron-evolved-r1-lora`](https://huggingface.co/SZLHOLDINGS/nemotron-evolved-r1-lora) · [`salad-frontier-9b-champion-r20shrink25-lora`](https://huggingface.co/SZLHOLDINGS/salad-frontier-9b-champion-r20shrink25-lora) · [`salad-frontier-r33-challenger-lora`](https://huggingface.co/SZLHOLDINGS/salad-frontier-r33-challenger-lora)

---
Governance: SZLHOLDINGS estate asset, provenance-governed (measured truth doctrine).

## Personal data statement
- This card does not certify the absence of personal data in the files; treat contents as unvetted for PII.
- Personal contact details are redacted from this card. If you find personal data in this dataset, report it to the owner (GitHub @stephenlutar2-hash) and it will be removed.
