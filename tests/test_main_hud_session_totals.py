"""Optional main HUD totals: persistence, compact geometry and live values."""
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import Mock, patch

from hud import HudFrame
from hud_layout import MAIN_TOTALS, WIDGETS, SIZES, clean, main_config, panel_config, geometry, save, load
from tracker import App


class MainHudSessionTotalTests(unittest.TestCase):
    def test_existing_preferences_and_default_strip_unchanged(self):
        c=clean({'enabled':['xp','ad','kills']})
        self.assertFalse(set(c['enabled']) & set(MAIN_TOTALS))
        self.assertEqual(main_config(c)['enabled'],[])
        g=geometry(main_config(c), 'MAIN HUD', main_controls=True)
        self.assertEqual((g['width'],g['height']), (186,28))
        self.assertEqual(g['cells'],[])
        self.assertTrue(set(MAIN_TOTALS)<=set(c['order']))

    def test_independent_selection_persists_and_is_main_only(self):
        c=clean(dict(enabled=['session_xp','session_kills','xp','ad','hp'],
                     order=['session_xp','session_kills','session_adena']))
        self.assertEqual(main_config(c)['enabled'],['session_xp','session_kills'])
        for panel in ('progression','loot','vitals'):
            self.assertFalse(set(panel_config(c,panel)['enabled']) & set(MAIN_TOTALS))
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/'preferences.json'
            save(c,p)
            self.assertEqual(load(p),c)

    def test_layout_all_toggle_combinations_and_font_sizes(self):
        for size in SIZES:
            for bits in range(8):
                ids=[k for i,k in enumerate(MAIN_TOTALS) if bits&(1<<i)]
                for pause in (False,True):
                    for reset in (False,True):
                        g=geometry(main_config(dict(enabled=ids,size=size,pause=pause,reset=reset)),
                                   'MAIN HUD',main_controls=True)
                        self.assertEqual([c[0] for c in g['cells']],ids)
                        self.assertEqual(g['height']==28,not ids)
                        buttons=[g[k] for k in ('pause','reset','lock','settings') if g[k]]
                        for i,(l,t,r,b) in enumerate(buttons):
                            self.assertTrue(0<=l<r<=g['width'] and 0<=t<b<=28)
                            for l2,t2,r2,b2 in buttons[i+1:]:
                                self.assertTrue(r<=l2 or r2<=l or b<=t2 or b2<=t)
                        bottom=28
                        for _,x,y,cw,rh in g['cells']:
                            self.assertGreaterEqual(y,bottom)
                            self.assertLessEqual(y+rh,g['height'])
                            self.assertLessEqual(x+cw,g['width'])
                            self.assertLess(g['session_label_width'],cw)
                            bottom=y+rh

    def test_totals_are_exact_gross_and_not_hourly_or_time_dependent(self):
        for seconds in (0,60,3600):
            _,_,values=HudFrame().metrics(seconds,18450,36820,127,3200,0,{})
            self.assertEqual([values[k] for k in MAIN_TOTALS],
                             [('Session Kills:','127'),('Session Adena:','18,450'),('Session XP:','36,820')])
        _,_,values=HudFrame().metrics(0,0,0,0,None,0,{})
        self.assertEqual([values[k][1] for k in MAIN_TOTALS],['0','0','0'])
        _,_,values=HudFrame().metrics(60,2**60+1,10**15+1,1,None,0,{})
        self.assertEqual(values['session_adena'][1],f'{2**60+1:,}')
        self.assertEqual(values['session_xp'][1],f'{10**15+1:,}')

    def test_preview_uses_compact_labels_and_values(self):
        a=App.__new__(App)
        a.hud_preview=Mock()
        a.hud_preview.winfo_width.return_value=900
        a.hud_preview.cget.return_value='110'
        a.hud_opacity=92
        a.hud_net_adena=True
        a.hud_config=clean(dict(enabled=list(MAIN_TOTALS),show_xp=False,show_loot=False))
        a.preview_hud()
        texts=[c.kwargs.get('text') for c in a.hud_preview.create_text.call_args_list]
        for k,v in zip(MAIN_TOTALS,('127','18,450','36,820')):
            self.assertIn(WIDGETS[k][1],texts)
            self.assertIn(v,texts)

    def test_presets_keep_independent_main_total_choices(self):
        a=App.__new__(App)
        a.hud_vars={k:Mock() for k in WIDGETS}
        a.draw_hud_list=Mock()
        a.apply_hud_config=Mock()
        a.hud_preset('Farming')
        for k in MAIN_TOTALS:
            a.hud_vars[k].set.assert_not_called()
        a.apply_hud_config.assert_called_once()
