import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

from weaver import charts, github_measurements as github, org_graphs


def history(count, head):
    return json.dumps({'data': {'repository': {'isEmpty': False, 'defaultBranchRef': {
        'target': {'oid': head, 'history': {'totalCount': count}}}}}})


class GitHubMeasurementsTest(unittest.TestCase):
    @patch.object(github, 'gh')
    def test_search_uses_get_and_a_single_complete_org_filter(self, api):
        api.return_value = json.dumps({'total_count': 0, 'incomplete_results': False})
        self.assertEqual(github.gh_open_prs()['open_prs'], 0)
        args = api.call_args.args[0]
        self.assertEqual(args[args.index('--method') + 1], 'GET')
        self.assertIn('q=org:szl-holdings is:pr is:open', args)
        api.return_value = json.dumps({'total_count': 5, 'incomplete_results': True})
        with self.assertRaises(ValueError):
            github.gh_open_prs()

    @patch.object(github, 'gh')
    def test_empty_measured_and_inaccessible_repositories_remain_distinct(self, api):
        api.side_effect = [history(17, 'a' * 40), json.dumps({'data': {'repository': {
            'isEmpty': True, 'defaultBranchRef': None}}}), RuntimeError('unavailable')]
        result = github.gh_commit_estimate(['full', 'empty', 'absent'])
        self.assertEqual(result['label'], 'PARTIAL')
        self.assertEqual(result['detail'], {'full': 17, 'empty': 0})
        self.assertEqual(result['default_branch_heads'], {'full': 'a' * 40})
        self.assertEqual(result['repos_unavailable'], ['absent'])
        self.assertEqual(result['commits_total_subset'], 17)

    @patch.object(github, 'gh')
    def test_unavailable_history_cannot_become_zero(self, api):
        api.return_value = '{"data":{"repository":null},"errors":[{"message":"missing"}]}'
        result = github.gh_commit_estimate(['missing'])
        self.assertIsNone(result['commits_total_subset'])
        self.assertEqual(result['label'], 'UNKNOWN')


class CardChartsTest(unittest.TestCase):
    def test_zero_and_small_bars_preserve_the_measured_scale_and_accessible_values(self):
        data = [('zero', 0), ('one & two', 1), ('two', 2), ('large', 2000)]
        chart = ET.fromstring(charts.hbar(data, title='R&D counts'))
        widths = [float(r.get('width')) for r in chart.findall('{*}rect[@fill-opacity]')]
        self.assertEqual(widths[0], 0)
        self.assertGreater(widths[1], 0)
        self.assertAlmostEqual(widths[1] * 2, widths[2])
        self.assertAlmostEqual(widths[1] * 2000, widths[3])
        self.assertEqual(chart.find('{*}title').text, 'R&D counts')
        self.assertIn('one & two: 1', chart.find('{*}desc').text)

    def test_no_observations_and_invalid_counts(self):
        self.assertIn('UNKNOWN', charts.hbar([]))
        for value in (-1, float('nan'), float('inf'), True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                charts.hbar([('sample', value)])

    def test_only_observed_graphs_survive_a_second_generation(self):
        audit = {'gh_commits': {'label': 'PARTIAL', 'fetched_at': '2026-11-23T04:45:45Z',
                                 'detail': {'repo': 9}, 'repos_unavailable': ['missing']}}
        with tempfile.TemporaryDirectory() as name:
            dest = Path(name)
            (dest / 'unrelated.svg').write_text('keep', encoding='utf-8')
            first = org_graphs.render(audit)
            self.assertIn('1/2 repos', first['org-commits.svg'])
            org_graphs.write_graphs(first, dest)
            org_graphs.write_graphs(org_graphs.render({}), dest)
            self.assertFalse((dest / 'org-commits.svg').exists())
            self.assertEqual((dest / 'unrelated.svg').read_text(encoding='utf-8'), 'keep')


if __name__ == '__main__':
    unittest.main()
