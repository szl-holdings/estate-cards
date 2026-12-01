"""Read GitHub counts and the exact default-branch heads they describe."""
import datetime
import json
import subprocess

GH_ORG = 'szl-holdings'


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def gh(args, timeout=120):
    result = subprocess.run(['gh', *args], capture_output=True, text=True, timeout=timeout, encoding='utf-8')
    if result.returncode:
        raise RuntimeError('gh failed: ' + result.stderr.strip()[:200])
    return result.stdout


def gh_open_prs():
    result = json.loads(gh(['api', '--method', 'GET', 'search/issues',
                            '-f', f'q=org:{GH_ORG} is:pr is:open', '-f', 'per_page=1']))
    count = result['total_count']
    if result.get('incomplete_results') is not False or type(count) is not int or count < 0:
        raise ValueError('incomplete or invalid GitHub PR count')
    return {'label': 'MEASURED', 'source': 'GitHub issue search: open pull requests',
            'fetched_at': now(), 'open_prs': count}


HISTORY = """
query($owner: String!, $name: String!) {
  repository(owner: $owner, name: $name) {
    isEmpty
    defaultBranchRef { target { ... on Commit { oid history(first: 1) { totalCount } } } }
  }
}
"""


def gh_commit_estimate(repos_top):
    """Count reachable default-branch commits on each selected repository."""
    detail, heads, unavailable = {}, {}, []
    for name in repos_top:
        try:
            payload = json.loads(gh(['api', 'graphql', '-f', 'query=' + HISTORY,
                                     '-f', 'owner=' + GH_ORG, '-f', 'name=' + name]))
            repo = payload['data']['repository']
            if payload.get('errors') or not isinstance(repo, dict):
                raise ValueError('repository unavailable')
            if repo.get('isEmpty') is True and repo.get('defaultBranchRef') is None:
                detail[name] = 0
                continue
            target = repo['defaultBranchRef']['target']
            count = target['history']['totalCount']
            oid = target['oid']
            if type(count) is not int or count < 1 or not isinstance(oid, str) or not oid:
                raise ValueError('invalid commit history')
            heads[name] = oid
            detail[name] = count
        except (OSError, subprocess.SubprocessError, RuntimeError, ValueError, KeyError, TypeError):
            unavailable.append(name)
    label = 'MEASURED_SUBSET_TOP20_UPDATED'
    if not detail:
        label = 'UNKNOWN'
    elif unavailable:
        label = 'PARTIAL'
    return {'label': label, 'source': 'GitHub GraphQL defaultBranchRef.target.history.totalCount',
            'fetched_at': now(), 'repos_measured': sorted(detail), 'repos_unavailable': sorted(unavailable),
            'default_branch_heads': heads, 'commits_total_subset': sum(detail.values()) if detail else None,
            'detail': detail}
