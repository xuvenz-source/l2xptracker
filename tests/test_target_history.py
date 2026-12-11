import tempfile,unittest
from pathlib import Path
from collections import Counter
from types import SimpleNamespace
from history import Archive,snapshot
from review import ReviewQueue
from target_tracking import TargetTimeline
from target_history import session_targets,aggregate_targets,filter_targets,sort_targets,visible_totals,target_row_key,comparison_metrics,comparison_text,loot_yield_rows

def t(s):return f'2026-12-08T07:00:{s:06.3f}'
def xp(s,q=700,sp=35,who='You'):return (t(s),'xp',who,'XP / SP',q,sp,'')
def loot(s,name,q=1,who='You',kind='item'):return (t(s),kind,who,name,q,None,'')
def sample(name='Hero',mixed=False):
    return dict(start=t(0),end=t(30),seconds=30,character=name,character_changed=mixed,
                events=[xp(2),loot(2.5,'Adena',123,kind='adena'),loot(3,'Thread',4),
                        loot(3.5,'Party item',8,who='Friend'),loot(4,'Soulshot',1,kind='consumable'),
                        xp(9,500,None),loot(9.5,'Charcoal',3),xp(10,600,30),
                        loot(10.2,'Gem',1),xp(15),loot(15.5,'Thread',2),
                        xp(20,700,35),loot(21,'Bone',1),xp(26,None,12)],
                raw=[],gaps=0,reviews=[],next_review=1,complete=True,
                target_tracking=dict(schema=1,saturated=False,spans=[
                    dict(start=t(1),end=t(7),name='Bloody Bee'),
                    dict(start=t(8),end=t(14),name='Bloody Bee'),
                    dict(start=t(16),end=t(20),name='Ant'),
                    dict(start=t(25),end=t(29),name='Ant')]))

class TargetHistoryTests(unittest.TestCase):
    def test_conservation_and_conservative_attribution(self):
        data=sample()
        report=session_targets('a',data)
        by={r['target']:r for r in report['rows']}
        bee,ant,unknown=(by[k] for k in ('Bloody Bee','Ant',None))
        self.assertEqual((bee['kills'],bee['xp'],bee['sp'],bee['adena']),(3,1800,65,123))
        self.assertEqual(bee['loot'],{'Thread':4})
        self.assertEqual((ant['kills'],ant['xp'],ant['sp']),(1,0,12))
        self.assertEqual((unknown['kills'],unknown['xp'],unknown['sp']),(2,1400,70))
        self.assertEqual(unknown['loot'],{'Charcoal':3,'Gem':1,'Thread':2,'Bone':1})
        self.assertEqual(sum(r['kills'] for r in by.values()),6)
        self.assertEqual(sum(r['xp'] for r in by.values()),3200)
        self.assertEqual(sum(r['sp'] for r in by.values()),147)
        self.assertEqual(sum(r['adena'] for r in by.values()),123)
        data['events'].reverse()
        again={r['target']:r for r in session_targets('a',data)['rows']}
        self.assertEqual(by,again)

    def test_equal_timestamp_loot_and_competing_future_xp_are_unattributed(self):
        data=sample()
        data['events']=[xp(2),loot(2,'Same'),loot(3,'Near'),xp(4),loot(6,'Late'),xp(7)]
        rows={r['target']:r for r in session_targets('a',data)['rows']}
        self.assertEqual(rows['Bloody Bee']['kills'],2)
        self.assertFalse(rows['Bloody Bee']['loot'])
        self.assertEqual(rows[None]['loot'],{'Same':1,'Near':1,'Late':1})

    def test_character_isolation_and_legacy_sessions(self):
        legacy=sample();legacy.pop('target_tracking')
        result=aggregate_targets([('a',sample()),('a',sample()),('b',sample('hero')),
                                  ('c',sample('Other')),('d',sample('Hero',True)),('e',legacy)])
        self.assertEqual(result['sessions'],5)
        self.assertEqual(result['legacy_sessions'],1)
        bees=filter_targets(result['rows'],'hero','bloody','thread')
        self.assertEqual(len(bees),1);self.assertEqual(bees[0]['kills'],6)
        self.assertEqual(bees[0]['sessions'],{'a','b'})
        mixed=filter_targets(result['rows'],'mixed','bee')
        self.assertEqual(len(mixed),1);self.assertEqual(mixed[0]['sessions'],{'d'})
        self.assertFalse(filter_targets(result['rows'],target='unattributed',include_unattributed=False))
        self.assertTrue(filter_targets(result['rows'],target='unattributed'))

    def test_archive_streaming_scope_and_merge_dedup(self):
        with tempfile.TemporaryDirectory() as tmp:
            a=Archive(Path(tmp)/'history.sqlite3')
            a.save('one','First',sample());a.save('two','Second',sample('hero'))
            group=a.merge(['one','two'],'Both')
            report=a.target_history([group,'one'])
            self.assertEqual(report['sessions'],2)
            self.assertEqual(report['session_labels']['one']['name'],'First')
            self.assertEqual(filter_targets(report['rows'],target='bee')[0]['kills'],6)
            self.assertEqual(a.target_history()['rows'],report['rows'])
            self.assertEqual(a.record('one')['data']['target_tracking'],sample()['target_tracking'])
            self.assertTrue(a.inspect()['ok'])

    def test_snapshot_optional_and_detached(self):
        app=SimpleNamespace(session_date=t(0),session_end=t(30),active_seconds=30,
                            events=[],raw=[],gaps=0,reviews=ReviewQueue(),session_complete=True,
                            running=False,pending=0)
        self.assertNotIn('target_tracking',snapshot(app))
        app.target_timeline=TargetTimeline()
        app.target_timeline.observe(1,t(0),'Bee');app.target_timeline.observe(1,t(1),'Bee')
        saved=snapshot(app)['target_tracking']
        app.target_timeline.observe(1,t(2),'Bee')
        self.assertNotEqual(saved,app.target_timeline.archive_data())
        app.target_timeline=None;app.target_tracking=saved
        self.assertEqual(snapshot(app)['target_tracking'],saved)

    def test_unattributed_reasons_conserve_event_counts(self):
        data=sample()
        data['events']=[xp(2),loot(2,'Same'),loot(3,'Competing'),xp(4),
                        loot(6.5,'No anchor'),xp(7),loot(8,'Boundary'),
                        loot(8.5,'Wrong interval'),loot(13,'No XP'),
                        ('bad','item','You','Bad timestamp',2,None,'')]
        rows=session_targets('a',data)['rows']
        unknown=next(r for r in rows if r['target'] is None)
        self.assertEqual(sum(unknown['unattributed_reasons'].values()),unknown['reward_events'])
        self.assertEqual(unknown['unattributed_reasons'],dict(invalid_timestamp=1,
            outside_interval=2,different_interval=1,competing_xp=2,
            no_nearby_xp=1,nonpreceding_xp=1))
        legacy=sample();legacy.pop('target_tracking')
        report=aggregate_targets([('a',legacy),('b',legacy)])
        row=report['rows'][0]
        self.assertEqual(row['unattributed_reasons'],{'no_tracking':row['reward_events']})

    def test_numeric_sort_and_matching_totals_without_mutating_report(self):
        report=aggregate_targets([('a',sample()),('b',sample('hero')),('c',sample('Other'))])
        rows=report['rows'];before=list(rows)
        ordered=sort_targets(rows,'kills',True)
        self.assertEqual([r['kills'] for r in ordered],sorted((r['kills'] for r in rows),reverse=True))
        self.assertEqual(rows,before)
        matching=filter_targets(rows,'hero','bee','thread')
        self.assertEqual(visible_totals(matching),dict(kills=6,xp=3600,sp=130,adena=246))
        self.assertEqual(visible_totals([]),dict(kills=0,xp=0,sp=0,adena=0))
        self.assertEqual(len(set(map(target_row_key,rows))),len(rows))

    def test_untimed_xp_cannot_be_silently_excluded_from_loot_ambiguity(self):
        data=sample()
        data['events']=[xp(2),loot(3,'Thread'),
                        ('bad','xp','You','XP / SP',1,None,'')]
        decisions=[]
        rows={r['target']:r for r in session_targets('a',data,audit=decisions.append)['rows']}
        self.assertEqual(rows['Bloody Bee']['kills'],1)
        self.assertEqual(rows[None]['loot'],{'Thread':1})
        self.assertEqual(rows[None]['unattributed_reasons'],{'invalid_timestamp':1,'untimed_xp':1})
        self.assertEqual([d['index'] for d in decisions],[0,1,2])
        self.assertEqual(decisions[1]['reason'],'untimed_xp')
        self.assertIsNone(decisions[1]['target'])

    def test_audit_keeps_original_indices_and_does_not_change_totals(self):
        data=sample()
        decisions=[]
        baseline=session_targets('a',data)
        audited=session_targets('a',data,audit=decisions.append)
        self.assertEqual(baseline,audited)
        self.assertNotIn(3,[d['index'] for d in decisions]) # party item
        self.assertNotIn(4,[d['index'] for d in decisions]) # consumable
        self.assertEqual(len(decisions),sum(r['reward_events'] for r in baseline['rows']))

    def test_comparison_means_exclude_partial_reads_and_preserve_counts(self):
        from fractions import Fraction
        rows={r['target']:r for r in aggregate_targets([('a',sample()),('b',sample('hero'))])['rows']}
        bee=rows['Bloody Bee'];ant=rows['Ant']
        self.assertEqual((bee['kills'],bee['xp_samples'],bee['sp_samples']),(6,6,4))
        self.assertEqual(comparison_metrics(bee),dict(xp=Fraction(600),sp=Fraction(65,2),adena=Fraction(41)))
        self.assertEqual(comparison_metrics(ant),dict(xp=None,sp=Fraction(12),adena=Fraction(0)))
        self.assertEqual(comparison_metrics(rows[None]),dict(xp=None,sp=None,adena=None))
        self.assertEqual(loot_yield_rows(bee),[('Thread',8,Fraction(4,3))])
        self.assertEqual(comparison_text(Fraction(4,3)),'1.33')
        self.assertEqual(comparison_text(None),'—')
        self.assertTrue(all(rate is None for _,_,rate in loot_yield_rows(rows[None])))

    def test_observed_zero_is_not_missing_and_empty_enemy_has_no_mean(self):
        data=sample();data['events']=[xp(2,0,None)]
        rows={r['target']:r for r in session_targets('a',data)['rows']}
        self.assertEqual(comparison_text(comparison_metrics(rows['Bloody Bee'])['xp']),'0.00')
        self.assertEqual(comparison_metrics(rows['Ant']),dict(xp=None,sp=None,adena=None))

    def test_no_intervals_streams_without_temporal_index_and_keeps_audit(self):
        from unittest.mock import patch
        for legacy in (True,False):
            data=sample()
            if legacy:data.pop('target_tracking')
            else:data['target_tracking']['spans']=[]
            data['events'].extend([('bad','xp','You','XP / SP',3,None,''),
                                  ('bad','item','You','Bone',2,None,''),
                                  xp(5,None,None),loot(5,'Ignored',0)])
            decisions=[]
            with patch('target_history.bisect_right',side_effect=AssertionError('No interval lookup')),patch(
                    'target_history.bisect_left',side_effect=AssertionError('No XP index lookup')):
                report=session_targets('a',data,audit=decisions.append)
            self.assertEqual(len(report['rows']),1)
            row=report['rows'][0]
            self.assertIsNone(row['target'])
            self.assertEqual((row['kills'],row['xp'],row['sp'],row['adena']),(7,3203,147,123))
            self.assertEqual(row['loot'],{'Thread':6,'Charcoal':3,'Gem':1,'Bone':3})
            reason='no_tracking' if legacy else 'outside_interval'
            self.assertEqual(row['unattributed_reasons'],{reason:12,'invalid_timestamp':2})
            self.assertEqual([v['index'] for v in decisions],[0,1,2,5,6,7,8,9,10,11,12,13,14,15])
            self.assertEqual(report['tracking_available'],not legacy)

    def test_table_projection_distinguishes_identical_labels_but_not_hidden_details(self):
        from target_history import table_projection
        a=aggregate_targets([('a',sample()),('b',sample('hero'))])['rows']
        before=table_projection(a)
        a[0]['loot']['New item']=1
        self.assertEqual(table_projection(a),before)
        a[0]['xp']+=1
        self.assertNotEqual(table_projection(a),before)
        mixed=aggregate_targets([('a',sample(mixed=True)),('b',sample(mixed=True))])['rows']
        self.assertEqual(len(set(k for k,_ in table_projection(mixed))),len(mixed))

    def test_filter_callbacks_coalesce_and_destroy_cancels_own_jobs(self):
        from unittest.mock import Mock
        from target_history_ui import TargetHistoryWindow
        w=TargetHistoryWindow.__new__(TargetHistoryWindow)
        w.win=Mock();w.filter_job=w.loot_job=None
        w.render=Mock();w.reset_loot_page=Mock()
        w.win.after.side_effect=['a','b','c']
        w.schedule_filter();w.schedule_filter();w.schedule_loot()
        w.win.after_cancel.assert_called_once_with('a')
        w.win.after.assert_any_call(120,w.render)
        w.on_destroy(SimpleNamespace(widget=Mock()))
        self.assertEqual(w.filter_job,'b')
        w.on_destroy(SimpleNamespace(widget=w.win))
        self.assertIsNone(w.filter_job);self.assertIsNone(w.loot_job)
        self.assertEqual([c.args[0] for c in w.win.after_cancel.call_args_list],['a','b','c'])

    def test_loot_overview_matches_sorted_yield_for_ties_and_unknown_targets(self):
        from target_history import loot_overview
        for row in aggregate_targets([('a',sample())])['rows']:
            row['loot'].update({'a':12,'A':12,'B':12})
            expected=loot_yield_rows(row)
            self.assertEqual(loot_overview(row),(len(expected),expected[0]))
            row['loot'].clear()
            self.assertEqual(loot_overview(row),(0,None))

    def test_unchanged_session_detail_skips_native_rebuild_and_preserves_selection(self):
        from unittest.mock import Mock
        from target_history_ui import TargetHistoryWindow
        from target_history import session_projection
        row=aggregate_targets([('a',sample()),('b',sample())])['rows'][0]
        labels={key:dict(start=t(0),name='Same') for key in ('a','b')}
        w=TargetHistoryWindow.__new__(TargetHistoryWindow)
        w.report=dict(session_labels=labels);w.sessions=[]
        w.session_projection=();w.session_row_key=None;w.session_list=Mock();w.locate_button=Mock()
        w.session_list.curselection.return_value=()
        w.update_sessions(row)
        self.assertEqual(w.sessions,['b','a'])
        self.assertEqual(len(set(k for k,_ in session_projection(row,labels))),2)
        w.session_list.reset_mock();w.session_list.curselection.return_value=(1,)
        w.update_sessions(row)
        w.session_list.delete.assert_not_called()
        labels['a']['start']=t(1)
        w.update_sessions(row)
        self.assertEqual(w.sessions,['a','b'])
        w.session_list.selection_set.assert_called_once_with(0)
        w.update_sessions(None)
        self.assertEqual(w.sessions,[])

    def test_target_sort_headers_follow_direction_without_changing_commands(self):
        from unittest.mock import Mock
        from target_history_ui import TargetHistoryWindow
        w=TargetHistoryWindow.__new__(TargetHistoryWindow)
        w.tree=Mock();w.render=Mock();w.sort_column='target';w.sort_descending=False
        w.sort_by('kills')
        self.assertTrue(w.sort_descending)
        w.tree.heading.assert_any_call('kills',text='Est. kills ▼')
        w.tree.heading.assert_any_call('target',text='Monster')
        w.sort_by('kills')
        w.tree.heading.assert_any_call('kills',text='Est. kills ▲')
        self.assertEqual(w.render.call_count,2)

    def test_monster_history_mapped_pane_modes_preserve_selection_and_filters(self):
        import tkinter as tk
        from tkinter import ttk
        from unittest.mock import Mock,patch
        from appearance import Appearance
        from target_history_ui import TargetHistoryWindow
        from workspace_widgets import history_sash_position
        try:root=tk.Tk()
        except tk.TclError:self.skipTest('No desktop display')
        try:
            root.geometry('1100x660')
            appearance=Appearance(root);appearance.apply('dark','classic')
            parent=ttk.Frame(root);parent.pack(fill='both',expand=True)
            history=SimpleNamespace(win=root,archive=Mock(),
                app=SimpleNamespace(appearance=appearance))
            with patch.object(TargetHistoryWindow,'refresh'),patch.object(TargetHistoryWindow,'show_detail'):
                page=TargetHistoryWindow(history,parent=parent)
                for i in range(8):page.tree.insert('','end',iid=str(i),values=('You',f'Monster {i}',i))
                page.tree.selection_set('0')
                page.filters[1].set('Monster')
                root.update()
                for width,height,theme in ((1100,660,'classic'),(850,520,'classic'),
                                           (1100,660,'prestige')):
                    appearance.apply('dark',theme)
                    root.geometry(f'{width}x{height}');root.update()
                    expected=history_sash_position(page.split.winfo_height(),page.split_fraction,
                        int(ttk.Style(root).lookup('Treeview','rowheight')))
                    self.assertGreaterEqual(page.split.sashpos(0),expected-8)
                    x,y,w,h=page.tree.bbox('0')
                    self.assertGreater(h,0)
                    self.assertLessEqual(y+h,page.tree.winfo_height())
                before=page.tree.winfo_height()
                page.view_choice.set('Monster list');page.change_pane_view();root.update()
                self.assertEqual(tuple(map(str,page.split.panes())),(str(page.list_pane),))
                self.assertGreater(page.tree.winfo_height(),before)
                page.view_choice.set('Details');page.change_pane_view();root.update()
                self.assertEqual(tuple(map(str,page.split.panes())),(str(page.detail_pane),))
                page.view_choice.set('Split');page.change_pane_view();root.update()
                self.assertEqual(tuple(map(str,page.split.panes())),
                                 (str(page.list_pane),str(page.detail_pane)))
                self.assertEqual(page.tree.selection(),('0',))
                self.assertEqual(page.filters[1].get(),'Monster')
                self.assertAlmostEqual(page.split_fraction,.55)
        finally:root.destroy()

    def test_locate_session_rejects_stale_selection_and_busy_state(self):
        from unittest.mock import Mock
        from target_history_ui import TargetHistoryWindow
        w=TargetHistoryWindow.__new__(TargetHistoryWindow)
        w.sessions=['a','b'];w.session_list=Mock();w.locate_button=Mock()
        w.history=Mock();w.embedded=True
        w.history.app.update_busy=False;w.history.app.selecting=False
        w.session_list.curselection.return_value=(2,)
        w.sync_session_action();w.locate_session()
        w.locate_button.configure.assert_called_with(state='disabled')
        w.history.refresh.assert_not_called()
        w.session_list.curselection.return_value=(1,)
        w.sync_session_action()
        w.locate_button.configure.assert_called_with(state='normal')
        w.history.app.update_busy=True;w.locate_session()
        w.history.refresh.assert_not_called()
        w.history.app.update_busy=False
        self.assertEqual(w.locate_session_event(None),'break')
        w.history.refresh.assert_called_once_with(select=['b'])
        w.history.app.navigate.assert_called_once_with('history')

    def test_locate_double_click_ignores_blank_list_space(self):
        from unittest.mock import Mock
        from target_history_ui import TargetHistoryWindow
        w=TargetHistoryWindow.__new__(TargetHistoryWindow)
        w.sessions=['a','b'];w.session_list=Mock()
        w.locate_session=Mock();w.sync_session_action=Mock()
        w.session_list.nearest.return_value=1
        w.session_list.bbox.return_value=(0,20,100,16)
        self.assertEqual(w.locate_pointer_session(SimpleNamespace(y=90)),'break')
        w.locate_session.assert_not_called()
        w.locate_pointer_session(SimpleNamespace(y=25))
        w.session_list.selection_set.assert_called_once_with(1)
        w.locate_session.assert_called_once_with()

    def test_target_window_destroy_releases_owned_traces_and_large_references(self):
        from unittest.mock import Mock
        from target_history_ui import TargetHistoryWindow
        w=TargetHistoryWindow.__new__(TargetHistoryWindow)
        w.win=Mock();w.history=Mock();w.history.target_history_window=w
        w.filter_job=w.loot_job=None
        first,second=Mock(),Mock()
        w.filter_traces=[(first,'trace1'),(second,'trace2')]
        w.report={'rows':[1]};w.visible=[1];w.sessions=['a']
        w.loot_row={'loot':{'Thread':2}};w.table_projection=(1,)
        w.session_projection=(2,);w.grid=Mock();w.grid.icons.cache={'a':object()}
        from inventory_tiles import LootPageCache
        w.loot_pages=LootPageCache();w.loot_pages.get({'Thread':2})
        w.grid.photos=[object()];w.grid.tiles=(('Thread',2),);w.grid.drawn=True
        w.loot_view_key=('old',)
        w.on_destroy(SimpleNamespace(widget=Mock()))
        first.trace_remove.assert_not_called()
        w.on_destroy(SimpleNamespace(widget=w.win))
        first.trace_remove.assert_called_once_with('write','trace1')
        second.trace_remove.assert_called_once_with('write','trace2')
        self.assertIsNone(w.history.target_history_window)
        self.assertIsNone(w.report);self.assertIsNone(w.loot_row)
        self.assertEqual(w.visible,[]);self.assertEqual(w.sessions,[])
        self.assertEqual(w.grid.icons.cache,{})
        self.assertEqual(w.grid.photos,[]);self.assertEqual(w.grid.tiles,())
        self.assertFalse(w.grid.drawn);self.assertIsNone(w.loot_pages.key)
        self.assertIsNone(w.loot_view_key)
        replacement=object();w.history.target_history_window=replacement
        w.on_destroy(SimpleNamespace(widget=w.win))
        first.trace_remove.assert_called_once()
        self.assertIs(w.history.target_history_window,replacement)

    def test_timestamp_only_anchor_index_preserves_duplicate_and_out_of_order_events(self):
        data=sample()
        data['events']=[loot(3,'Thread'),xp(2),xp(2),loot(18,'Bone'),xp(17),loot(17,'Gem')]
        decisions=[]
        rows={r['target']:r for r in session_targets('a',data,audit=decisions.append)['rows']}
        self.assertEqual(rows[None]['loot']['Thread'],1)
        self.assertEqual(decisions[0]['reason'],'competing_xp')
        self.assertEqual([d['index'] for d in decisions],list(range(6)))
        # The timestamp equality guard still rejects simultaneous rewards.
        self.assertEqual(decisions[-1]['reason'],'nonpreceding_xp')
        self.assertEqual(decisions[3]['source'],'target_associated_loot')
