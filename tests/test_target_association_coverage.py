"""Scope coverage uses original reward event counts, never visible-row totals."""
import copy,unittest
from unittest.mock import Mock,patch
from target_history import aggregate_targets,association_coverage,association_text,filter_targets
from target_history_ui import TargetHistoryWindow
from test_target_history import sample


class AssociationCoverageTests(unittest.TestCase):
    def test_counts_include_partial_rewards_and_unattributed_rows(self):
        rows=aggregate_targets([('a',sample())])['rows'];before=copy.deepcopy(rows)
        r=association_coverage(rows)
        expected=dict(xp_associated=4,xp_total=6,loot_associated=2,loot_total=6)
        self.assertEqual(r['total'],expected)
        self.assertEqual(r['characters'],{('named','hero'):expected})
        self.assertEqual(rows,before)
        self.assertEqual(association_text(r['total']),'Associated XP/SP events: 4/6 · Adena/item events: 2/6')
        filtered=filter_targets(rows,target='bee',include_unattributed=False)
        self.assertEqual(len(filtered),1)
        self.assertEqual(r['total'],expected)
        self.assertEqual(association_coverage(rows),r)

    def test_original_dedup_and_character_group_isolation(self):
        legacy=sample('hero');legacy.pop('target_tracking')
        report=aggregate_targets([('a',sample()),('a',sample()),('b',legacy),
                                  ('c',sample('Other')),('d',sample('Hero',True)),('e',sample(None))])
        r=association_coverage(report['rows']);groups=r['characters']
        self.assertEqual(set(groups),{('named','hero'),('named','other'),('session','d'),('session','e')})
        self.assertEqual(groups[('named','hero')],dict(xp_associated=4,xp_total=12,loot_associated=2,loot_total=12))
        self.assertEqual(r['total'],dict(xp_associated=16,xp_total=30,loot_associated=8,loot_total=30))
        self.assertEqual(r['total'],{k:sum(g[k] for g in groups.values()) for k in r['total']})

    def test_empty_and_legacy_do_not_invent_coverage(self):
        self.assertEqual(association_text(association_coverage([])['total']),
                         'Associated XP/SP events: 0/0 · Adena/item events: 0/0')
        legacy=sample();legacy.pop('target_tracking')
        r=association_coverage(aggregate_targets([('a',legacy)])['rows'])
        self.assertEqual(r['total'],dict(xp_associated=0,xp_total=6,loot_associated=0,loot_total=6))

    def test_refresh_builds_scope_projection_once_and_selection_uses_group(self):
        w=TargetHistoryWindow.__new__(TargetHistoryWindow)
        w.win=Mock();w.history=Mock();w.history.app.session_id=None;w.archive=Mock();w.scope_ids=None
        report=aggregate_targets([('a',sample()),('b',sample('Other'))])
        w.archive.target_history.return_value=report;w.coverage_label=Mock();w.grid=Mock();w.render=Mock()
        w.refresh(ids=('a','b'),change_scope=True)
        w.archive.target_history.assert_called_once_with(('a','b'))
        w.coverage_label.set.assert_called_once_with('Session scope (before filters) · Associated XP/SP events: 8/12 · Adena/item events: 4/12')
        w.visible=filter_targets(report['rows'],character='hero',target='bee',include_unattributed=False)
        w.tree=Mock();w.tree.selection.return_value=('0',)
        w.detail=Mock();w.character_coverage=Mock();w.yield_summary=Mock();w.loot_summary=Mock()
        w.update_sessions=Mock();w.loot_key=None;w.render_loot=Mock()
        w.show_detail()
        w.character_coverage.set.assert_called_once_with('Character group in session scope · Associated XP/SP events: 4/6 · Adena/item events: 2/6')
        w.tree.selection.return_value=();w.show_detail()
        self.assertEqual(w.character_coverage.set.call_args.args,('',))
        self.assertEqual(w.archive.target_history.call_count,1)
        before=w.coverage
        w.archive.target_history.side_effect=OSError('read')
        with patch('target_history_ui.messagebox.showerror'):
            w.refresh(ids=('c',),change_scope=True)
        self.assertIs(w.coverage,before);self.assertEqual(w.scope_ids,('a','b'))

if __name__=='__main__':unittest.main()
