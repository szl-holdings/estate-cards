"""Card renderers: top-tech-company-grade, receipt-honest cards for HF repos.

Rules (estate doctrine):
- never delete existing README content; append a clearly-marked showcase section,
  or compose a fresh card only when no real README exists.
- every number carries MEASURED/REPORTED/UNKNOWN + source + UTC.
- charts are deterministic stdlib SVG committed alongside the card.
"""
import datetime
import hashlib
import html
import http.client
import json
import os
import re
import urllib.error
import urllib.request

from weaver import charts, policy
from weaver import source_guard

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARD_MARK = '<!-- szl:showcase-card v1'
CARD_SECTION_HEADING = '\n\n---\n\n## SZL estate showcase card\n\n'
CARD_TIMESTAMP = re.compile(
    re.escape(CARD_MARK) + r' generated ([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z) '
)
README_LIMIT = 1_000_000
README_MAX_BYTES = 512_000
REPO_METADATA_LIMIT = 131_072
PUBLIC_REPO = re.compile(r"SZLHOLDINGS/[A-Za-z0-9][A-Za-z0-9_.-]{0,115}")
MODEL_META_KEYS = frozenset({"architecture", "parameters", "pipeline_tag", "source_revision"})


class CardReadHold(RuntimeError):
    """No missing/ambiguous source observation can become a successful card write."""


def _auth_headers():
    token = (os.environ.get("SZL_HF_CARD_READ_TOKEN", "").strip()
             or os.environ.get("SZL_HF_CARD_PUBLISH_TOKEN", "").strip())
    if not token:
        raise CardReadHold("CARD_AUTH_UNAVAILABLE")
    return {'Authorization': 'Bearer ' + token}


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Never forward the Hugging Face bearer header to another host."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise CardReadHold("CARD_READ_REDIRECT_REFUSED")


_READ_OPENER = urllib.request.build_opener(
    urllib.request.ProxyHandler({}),
    _NoRedirect(),
)


def _bounded_get(url, headers, allowed_types, limit):
    req = urllib.request.Request(url, headers=headers)
    try:
        with _READ_OPENER.open(req, timeout=30) as response:
            if response.status != 200:
                raise CardReadHold("CARD_READ_HTTP_NON_200")
            content_type = response.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
            if content_type not in allowed_types:
                raise CardReadHold("CARD_READ_CONTENT_TYPE_INVALID")
            raw = response.read(limit + 1)
    except urllib.error.HTTPError as error:
        error.close()
        if error.code == 404:
            return None
        raise CardReadHold("CARD_READ_UNAVAILABLE") from None
    except (OSError, http.client.HTTPException):
        raise CardReadHold("CARD_READ_UNAVAILABLE") from None
    if len(raw) > limit:
        raise CardReadHold("CARD_READ_TOO_LARGE")
    if not raw:
        raise CardReadHold("CARD_READ_EMPTY")
    try:
        return raw.decode("utf-8", errors="strict")
    except UnicodeError:
        raise CardReadHold("CARD_READ_NOT_UTF8") from None


def _fetch_readme_pinned(repo_id, repo_type, parent_revision):
    """Read the immutable public README of a pinned Hub revision without auth."""
    # Model repositories live at /<org>/<model>, unlike datasets and Spaces.
    kinds = {'model': '', 'dataset': 'datasets/', 'space': 'spaces/'}
    if (
        repo_type not in kinds or not isinstance(repo_id, str)
        or not source_guard.REPO_ID.fullmatch(repo_id)
        or not isinstance(parent_revision, str)
        or not source_guard.SHA40.fullmatch(parent_revision)
    ):
        raise source_guard.Hold('README_SOURCE_IDENTITY_INVALID')
    url = 'https://huggingface.co/%s%s/raw/%s/README.md' % (
        kinds[repo_type], repo_id, parent_revision
    )
    req = urllib.request.Request(url, headers={'User-Agent': 'SZL-card-public-readback/1'})
    try:
        with urllib.request.urlopen(req, timeout=12) as response:
            if response.status != 200:
                raise source_guard.Hold('README_HTTP_NOT_OK')
            # A 200 HTML error page cannot become a new canonical README.
            content_type = response.headers.get('Content-Type', '')
            if not isinstance(content_type, str) or not content_type.lower().startswith('text/plain'):
                raise source_guard.Hold('README_NON_TEXT')
            raw = response.read(README_MAX_BYTES + 1)
    except source_guard.Hold:
        raise
    except urllib.error.HTTPError:
        raise source_guard.Hold('README_HTTP_UNAVAILABLE') from None
    except Exception:
        raise source_guard.Hold('README_TRANSPORT_UNAVAILABLE') from None
    if not raw or len(raw) > README_MAX_BYTES:
        raise source_guard.Hold('README_SIZE_INVALID')
    try:
        return raw.decode('utf-8', 'strict')
    except UnicodeError:
        raise source_guard.Hold('README_NOT_UTF8') from None


def fetch_readme(repo_id, repo_type, *, parent_revision=None):
    """Return README text or an empty string after verifying repository identity."""
    if parent_revision is not None:
        return _fetch_readme_pinned(repo_id, repo_type, parent_revision)
    prefixes = {'model': '', 'dataset': 'datasets/'}
    if repo_type not in ('model', 'dataset') or type(repo_id) is not str or not PUBLIC_REPO.fullmatch(repo_id):
        raise CardReadHold("CARD_SOURCE_ID_INVALID")

    origin = 'https://huggingface.co/'
    headers = _auth_headers()
    url = origin + prefixes[repo_type] + repo_id + '/raw/main/README.md'
    current = _bounded_get(url, headers, (
        "text/plain", "text/markdown", "application/octet-stream",
    ), README_LIMIT)
    if current is not None:
        return current

    api_type = {'model': 'models', 'dataset': 'datasets'}[repo_type]
    metadata = _bounded_get(
        origin + 'api/' + api_type + '/' + repo_id,
        headers, ("application/json",), REPO_METADATA_LIMIT,
    )
    if metadata is None:
        raise CardReadHold("CARD_SOURCE_UNVERIFIED")
    try:
        identity = json.loads(metadata)
    except (ValueError, RecursionError):
        raise CardReadHold("CARD_SOURCE_UNVERIFIED") from None
    if not isinstance(identity, dict) or identity.get('id') != repo_id:
        raise CardReadHold("CARD_SOURCE_UNVERIFIED")
    return ''


def _badge(label, value, color):
    return '![%s](https://img.shields.io/badge/%s-%s-%s?style=flat-square)' % (
        label, label.replace('-', '--'), str(value).replace('-', '--').replace('_', '_'), color)


def _footer(kind, repo_id, ts, extra=''):
    body = CARD_MARK + ' generated %s by szl-holdings/estate-cards weaver v0.1.0 -->' % ts
    sha = hashlib.sha256((repo_id + '|' + ts + '|' + extra).encode()).hexdigest()[:16]
    body += '\n\n<sub>Generated by the [estate-cards weaver](https://github.com/szl-holdings/estate-cards) '
    body += '(stdlib Python, deterministic SVG, KANCHAY palette). '
    body += 'Numbers labeled MEASURED/REPORTED/UNKNOWN with capture time %s UTC; verify at source. Card id %s.</sub>' % (ts, sha)
    return body


def _measured_mesh_names_dataset(repo_id, mesh):
    """The mesh chart describes one dataset listing, and only a MEASURED one.

    A file list without mesh.label == MEASURED is not a measured observation.
    The audit source must name this dataset as a whole token. A GitHub mapping
    is not that observation, and neither is the organization fallback.
    """
    if type(repo_id) is not str or not PUBLIC_REPO.fullmatch(repo_id):
        return False
    if not isinstance(mesh, dict) or mesh.get('label') != 'MEASURED':
        return False
    files = mesh.get('files')
    if not isinstance(files, list) or not files:
        return False
    source = mesh.get('source')
    if not isinstance(source, str) or not source or len(source) > 240:
        return False
    slug = repo_id.split('/', 1)[1]
    return re.search(
        r'(?<![A-Za-z0-9_.-])' + re.escape(slug) + r'(?![A-Za-z0-9_.-])', source) is not None


def evidence_charts(audit, repo_id, kind=None):
    """Return dict {asset_name: svg} of honest charts for this repo, from audit data only."""
    out = {}
    # org context donut for every card (small, honest)
    m = audit['hf_models']['total']
    d = audit['hf_datasets']['total']
    s = audit['hf_spaces']['total']
    generated_at = audit.get('generated_at')
    out['org-context.svg'] = charts.donut(
        [('models', m), ('datasets', d), ('spaces', s)],
        title='Estate artifacts (MEASURED %s)' % generated_at,
        captured_at=generated_at if isinstance(generated_at, str) else None)
    # The mesh listing is one dataset's files. It is not estate-wide evidence.
    mesh = audit.get('mesh') or {}
    if kind == 'dataset' and _measured_mesh_names_dataset(repo_id, mesh):
        fam = {}
        for f in mesh['files']:
            key = os.path.basename(f).split('-20')[0].split('-v1')[0][:34]
            fam[key] = fam.get(key, 0) + 1
        top = sorted(fam.items(), key=lambda kv: -kv[1])[:12]
        slug = repo_id.split('/', 1)[1]
        fetched_at = mesh.get('fetched_at')
        out['mesh-receipts.svg'] = charts.hbar(
            [(k, v) for k, v in top],
            title='Receipt families on %s mesh/ (MEASURED)' % slug,
            source=mesh.get('source'),
            captured_at=fetched_at if isinstance(fetched_at, str) else None)
    return out


def model_card(repo_id, audit, meta_extra=None):
    charts_assets = evidence_charts(audit, repo_id, 'model')
    kind = 'model'
    src = policy.MAP.get(repo_id)
    name = repo_id.split('/')[-1]
    body = []
    body.append('# %s' % name.replace('-', ' '))
    body.append('')
    body.append('Part of the [SZL Holdings](https://huggingface.co/SZLHOLDINGS) governed-AI estate: source-linked models, datasets and Spaces with receipted, checkable results.')
    body.append('')
    body.append('🜂 %s %s' % (_badge('estate', 'SZLHOLDINGS', '%23030F29'),
                            _badge('kind', kind, '168f89')))
    body.append('')
    body.append('## Identity')
    body.append('')
    body.append('- **Repo:** [%s](https://huggingface.co/%s)' % (repo_id, repo_id))
    if src is None:
        body.append('- **GitHub organization:** %s (repository mapping unavailable)' % policy.GH)
    else:
        body.append('- **Canonical source:** [%s](%s)' % (src.rsplit('/', 1)[-1], src))
    body.append('- **Kind:** model repository; weight and evaluation qualification NOT VERIFIED by this card')
    body.append('- **Repository kind:** model namespace (not independent training evidence)')
    body.append('- **Training / held-out evaluation:** UNKNOWN for this artifact; a namespace is not a checkpoint receipt.')
    body.append('- **Artifact rights and weights:** NOT_REVIEWED by this showcase. Verify original licenses, lineage and pinned model cards separately.')
    if meta_extra is not None:
        if type(meta_extra) is not dict or not set(meta_extra).issubset(MODEL_META_KEYS):
            raise CardReadHold("MODEL_METADATA_UNREVIEWED_FIELDS")
        for key in sorted(meta_extra):
            value = meta_extra[key]
            if (type(value) is not str or not 1 <= len(value) <= 120
                    or any(ord(ch) < 32 or ord(ch) == 127 or ch in "<>" for ch in value)):
                raise CardReadHold("MODEL_METADATA_INVALID_VALUE")
            body.append('- **Declared %s (unverified):** %s' % (key, html.escape(value, quote=True)))
    body.append('')
    body.append('## Evidence')
    body.append('')
    if 'org-context.svg' in charts_assets:
        body.append('<p><img src="assets/szl-card/org-context.svg" alt="Estate context" width="420" /></p>')
    if 'mesh-receipts.svg' in charts_assets:
        body.append('<p><img src="assets/szl-card/mesh-receipts.svg" alt="Receipt families" width="720" /></p>')
    if charts_assets:
        body.append('')
        body.append('Charts are deterministic stdlib SVG generated from the audit snapshot '
                    '(%s, MEASURED). Where this repo lacks a measured curve, we say UNKNOWN rather than invent one.' % audit['generated_at'])
    body.append('')
    body.append('## Honesty')
    body.append('')
    body.append('- Training/eval claims for this artifact live in its receipt files (see the estate mesh); anything not receipted here is UNKNOWN.')
    body.append('- No benchmark number is asserted on this card beyond what a dated audit measured.')
    body.append('')
    return '\n'.join(body), charts_assets


def _data_or_space_card(kind, repo_id, audit, purpose):
    charts_assets = evidence_charts(audit, repo_id, kind)
    name = repo_id.split('/')[-1]
    if kind == 'space':
        namespace = 'spaces'
        description = ('A Space in the [SZL Holdings](https://huggingface.co/SZLHOLDINGS) estate. '
                       'Organization charts describe the estate at the time of the audit.')
    else:
        namespace = 'datasets'
        description = ('A dataset repository indexed in the [SZL Holdings](https://huggingface.co/SZLHOLDINGS) estate. '
                       'Organization charts are dated context, not independent dataset-lineage receipts.')
    body = ['# %s' % name.replace('-', ' '), '', description, '']
    if purpose is not None:
        if type(purpose) is not str or len(purpose) > 512 or any(
            ord(ch) < 32 or ord(ch) == 127 for ch in purpose
        ):
            raise CardReadHold(kind.upper() + "_PURPOSE_INVALID")
        body.append('**Declared purpose (unverified):** ' + html.escape(purpose, quote=True))
        body.append('')
    body.append('- **Repo:** [%s](https://huggingface.co/%s/%s)' % (repo_id, namespace, repo_id))
    if repo_id in policy.MAP:
        body.append('- **Canonical source:** %s' % policy.source_for(repo_id))
    else:
        body.append('- **GitHub organization:** %s (repository mapping unavailable)' % policy.GH)
    body.append('')
    if 'mesh-receipts.svg' in charts_assets:
        slug = repo_id.split('/', 1)[-1]
        body.append('<p><img src="assets/szl-card/mesh-receipts.svg" alt="Receipt families on %s mesh/" width="720" /></p>' % slug)
        body.append('')
    return '\n'.join(body), charts_assets


def dataset_card(repo_id, audit, purpose=None):
    return _data_or_space_card('dataset', repo_id, audit, purpose)


def space_card(repo_id, audit, purpose=None):
    return _data_or_space_card('space', repo_id, audit, purpose)


def _check_front_matter(current_readme):
    # Preserve the original bytes. Only inspect delimiters here; this renderer
    # has no authority to choose metadata from competing historical headers.
    # A separately reviewed repair must reconcile ambiguous front matter.
    view = current_readme.removeprefix("\ufeff")
    delimiter = re.compile(r"^---[ \t]*(?:\r?\n|\Z)", re.MULTILINE)
    opening = delimiter.match(view)
    if opening is None:
        return
    closing = delimiter.search(view, opening.end())
    if closing is None:
        raise CardReadHold("CARD_FRONT_MATTER_AMBIGUOUS")
    remainder = view[closing.end():].lstrip()
    # The normal managed separator may follow a header-only authored card.
    # A second apparent header is otherwise ambiguous, so hold without editing.
    if delimiter.match(remainder) and not (
        remainder.startswith(CARD_SECTION_HEADING.lstrip())
        and CARD_MARK in remainder
    ):
        raise CardReadHold("CARD_FRONT_MATTER_AMBIGUOUS")


def build_card(kind, repo_id, audit, current_readme, purpose=None, meta_extra=None):
    """Return (readme_content, assets_dict, mode). mode: compose|append|skip-fresh."""
    if type(kind) is not str or kind not in ('model', 'dataset', 'space'):
        raise CardReadHold("CARD_REPOSITORY_KIND_INVALID")
    if type(current_readme) is not str:
        raise CardReadHold("CARD_SOURCE_TEXT_INVALID")
    _check_front_matter(current_readme)
    if CARD_SECTION_HEADING in current_readme and CARD_MARK not in current_readme:
        raise ValueError("SOURCE_CARD_SECTION_UNBOUND")
    ts = now()
    if kind == 'model':
        fresh, assets = model_card(repo_id, audit, meta_extra)
    elif kind == 'dataset':
        fresh, assets = dataset_card(repo_id, audit, purpose)
    else:
        fresh, assets = space_card(repo_id, audit, purpose)
    footer = _footer(kind, repo_id, ts)
    if current_readme and CARD_MARK in current_readme:
        # Replace exactly one managed section. Never accumulate duplicates or
        # erase unmarked authored material under an unexpected marker shape.
        heading = CARD_SECTION_HEADING
        if current_readme.count(heading) != 1 or current_readme.count(CARD_MARK) != 1:
            raise ValueError('SOURCE_CARD_SECTION_UNBOUND')
        body_start = current_readme.index(heading) + len(heading)
        marker_start = current_readme.index(CARD_MARK)
        timestamp = CARD_TIMESTAMP.match(current_readme, marker_start)
        if marker_start < body_start or timestamp is None:
            raise ValueError('SOURCE_CARD_SECTION_UNBOUND')
        # Reconstruct the complete v1 footer, including its repository-bound ID.
        # A closing tag in a later author's section cannot end a truncated footer.
        previous_footer = _footer(kind, repo_id, timestamp.group(1))
        if not current_readme.startswith(previous_footer, marker_start):
            raise ValueError('SOURCE_CARD_SECTION_UNBOUND')
        suffix_start = marker_start + len(previous_footer)
        content = current_readme[:body_start] + fresh + '\n' + footer + current_readme[suffix_start:]
        return content, assets, 'replace-marked'
    # All non-empty source text is authored evidence, regardless of length.
    # Empty cards still get a managed section so the next refresh is deterministic.
    if current_readme.strip():
        return current_readme + CARD_SECTION_HEADING + fresh + '\n' + footer, assets, 'append'
    prefix = current_readme + '<!-- SZL estate showcase root -->'
    return prefix + CARD_SECTION_HEADING + fresh + '\n' + footer, assets, 'compose'
