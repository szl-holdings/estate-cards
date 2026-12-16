"""Build the profile graphs from one dated audit. Only these four assets are managed."""
from collections import Counter
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if not __package__:
    sys.path.insert(0, str(ROOT))
from weaver import charts
ASSETS = ('org-fleet.svg', 'org-commits.svg', 'org-spaces.svg', 'org-mesh.svg')


def render(audit):
    graphs = {}
    keys = ('gh', 'hf_models', 'hf_datasets', 'hf_spaces')
    sources = [audit.get(key, {}) for key in keys]
    if all(s.get('label') == 'MEASURED' and type(s.get('total')) is int and s['total'] >= 0 for s in sources):
        fleet = [(name, s['total'], color) for name, s, color in zip(
            ('GitHub repos', 'HF models', 'HF datasets', 'HF Spaces'), sources,
            (charts.SILVER_LO, charts.CORAL, charts.YUYAY, charts.HATUN))]
        stamp = audit['generated_at']
        graphs['org-fleet.svg'] = charts.donut(
            fleet, title=f"Estate artifacts (audit {stamp})",
            captured_at=stamp if isinstance(stamp, str) else None)

    commits = audit.get('gh_commits') or {}
    counts = commits.get('detail')
    if counts and commits.get('label') in ('PARTIAL', 'MEASURED_SUBSET_TOP20_UPDATED'):
        observed = len(counts)
        requested = observed + len(commits.get('repos_unavailable', []))
        # Older audits recorded only successes. Their original requested count is unknown.
        coverage = f"{observed}/{requested} repos" if 'repos_unavailable' in commits else f"{observed} measured repos"
        top = sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:10]
        stamp = commits['fetched_at']
        graphs['org-commits.svg'] = charts.hbar(
            top, title=f"Default-branch commit history, {coverage} ({stamp})",
            captured_at=stamp if isinstance(stamp, str) else None)

    runtime = audit.get('space_runtime') or {}
    stages = runtime.get('stages')
    if runtime.get('label') == 'MEASURED' and stages:
        counts = Counter(str(stage).split(':', 1)[0] for stage in stages.values())
        palette = {'RUNNING': charts.YUYAY, 'BUILDING': charts.HATUN, 'NO_APP_FILE': charts.SILVER_LO,
                   'PAUSED': charts.SILVER_MID, 'ERR': charts.YAWAR}
        parts = [(stage, count, palette.get(stage, charts.SILVER_MID)) for stage, count in sorted(counts.items())]
        stamp = runtime['fetched_at']
        graphs['org-spaces.svg'] = charts.donut(
            parts, title=f"Reported Space stages ({stamp})",
            captured_at=stamp if isinstance(stamp, str) else None)

    mesh = audit.get('mesh') or {}
    if mesh.get('label') == 'MEASURED' and mesh.get('files'):
        families = Counter(Path(name).name.split('-20')[0] for name in mesh['files'])
        top = sorted(families.items(), key=lambda item: (-item[1], item[0]))[:12]
        stamp = mesh['fetched_at']
        source = mesh.get('source') if isinstance(mesh.get('source'), str) else None
        graphs['org-mesh.svg'] = charts.hbar(
            top, title=f"Mesh receipt files by family ({stamp})",
            source=source, captured_at=stamp if isinstance(stamp, str) else None)
    return graphs


def write_graphs(graphs, directory):
    directory.mkdir(parents=True, exist_ok=True)
    for name in ASSETS:
        target = directory / name
        if name in graphs:
            target.write_bytes(graphs[name].encode('utf-8'))
        else:
            target.unlink(missing_ok=True)


if __name__ == '__main__':
    audit = json.loads((ROOT / 'data' / 'audit-latest.json').read_bytes())
    graphs = render(audit)
    write_graphs(graphs, ROOT / 'assets')
    print('ORG_GRAPHS_DONE', sorted(graphs))
