# estate-cards: GitHub home for the SZL org card and the two Holo datasets

This tree is the GitHub source of truth for the Hugging Face org card Space and the two Holo datasets,
which had no GitHub repo before. It lives in szl-holdings/estate-cards so no new repos were needed.

    hf/
      PARENTS.json                         HF head each target was snapshotted at (sync refuses to run if HF moved)
      README-space/                        full SZLHOLDINGS/README Space (org card + Estate Holo-Live)
        index.html, README.md, HONEST_DISCLOSURE.md, holo/{app.js,index.html,data.json,preview.png,style.css,...}
        holo/collect.py, collect_github.py, render_counts.py, refresh.sh, pypi_org_seed.json
      datasets/
        szl-second-brain-holo-card/        live files at d3bbf7a9 (signed manifest re-issue still open: needs the signing-key holder)
        szl-frontier-receipts-holo/        reconciled with live 6515001e; README.md and graphs/gauntlet_holo.svg corrected here, not yet published
    scripts/hf_sync.py                     GitHub -> HF sync; dry run by default; parent_commit on every write

## Not installed yet

Two workflows were drafted to publish from this tree automatically: an hf/** push sync and a 15-minute
Holo-Live data refresh. They are deliberately **not** in this repo yet. Adding them would start a run on
every merge to main and would auto-create an unprotected "hf-publish" environment, and the secrets they
need do not exist. Installing them needs Stephen's named approval for:

1. Repo secrets: SZL_HF_CARD_PUBLISH_TOKEN (HF write, scoped to SZLHOLDINGS/README and the two datasets),
   SZL_HF_READ_TOKEN (HF read), and optionally SZL_CF_ANALYTICS_READ_TOKEN (Cloudflare Zone Analytics Read).
2. A protected environment "hf-publish" with Stephen as required reviewer.
3. A PR adding .github/workflows/hf-cards-sync.yml and .github/workflows/holo-live-refresh.yml.

Until then, Hugging Face is updated by a manual create_commit pinned with parent_commit, from these files.
The Hugging Face .gitattributes files (HF LFS storage config) are not copied here: they would turn the
PNG/WebP files into Git LFS pointers on GitHub. They stay on Hugging Face; hf_sync.py never deletes HF files.

holo/data.json is a generated snapshot; refresh it with `bash hf/README-space/holo/refresh.sh`.

estate-cards already carries weaver/rollout_hf.py with SZL_HF_CARD_PUBLISH_TOKEN and SZL_HF_CARD_APPROVED_TARGET
gating. hf_sync.py uses the same secret name.
