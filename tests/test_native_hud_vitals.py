import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from native_hud_vitals import supplement_vitals,native_vitals_covers_desktop
from native_region_candidates import RegionCandidate
from native_region_scheduler import RegionDelivery
from native_region_session import NativeRegionPlan
from session_pause import PauseGate
from window_focus import Target
from leveling import binding_for

CTX='background_obstructed'
FRAME=dict(left=0,top=0,width=160,height=80)
CHAT=dict(left=0,top=100,width=160,height=60)
LAYOUT=dict(frame=FRAME,bars={'hp':dict(left=4,top=20,width=100,height=10),
                             'mp':dict(left=4,top=35,width=100,height=10)})


class NativeHudVitalsTests(unittest.TestCase):
    def setUp(self):
        self.target=Target(7,42,'Game',800,600,'Class')
        self.plan=NativeRegionPlan({'chat':CHAT,'player':FRAME},{'vitals':Mock()},
                                   target=self.target,vitals_layout=LAYOUT)
        self.app=SimpleNamespace(session_native_chat=True,native_region_plan=self.plan,
            running=True,selecting=False,target=self.target,halt=threading.Event(),
            pause_gate=PauseGate(),api=Mock())
        self.config=dict(binding=binding_for(self.target),vitals=LAYOUT)
        self.context=Mock(return_value=CTX)
        self.values={'hp':('HP','— - —'),'mp':('MP','— - —')}
        self.readings={'hp':(None,None),'mp':(None,None)}
        self.publish()

    def publish(self,values=(.8,.4),pairs=(None,None)):
        d=RegionDelivery('vitals',1,1,0,2,0,1.,(CTX,),None,False)
        self.plan.mailbox.publish({'vitals':RegionCandidate(d,values,pairs)})

    def merge(self,now=1.1):
        return supplement_vitals(self.app,self.config,now,self.values,self.readings,
                                 context=self.context)

    def covered(self,now=1.1):
        return native_vitals_covers_desktop(self.app,self.config,now,context=self.context)

    def test_only_both_exact_obstructed_bars_suppress_desktop(self):
        self.assertFalse(self.covered())
        self.context.assert_not_called()
        self.publish(pairs=((80,100),(40,100)))
        self.assertTrue(self.covered())
        self.context.return_value='background_visible'
        self.assertFalse(self.covered())
        self.context.return_value=CTX
        self.publish(pairs=((80,100),(10,100)))
        self.assertFalse(self.covered())

    def test_covered_guard_rejects_pause_stale_and_rebind(self):
        self.publish(pairs=((80,100),(40,100)))
        self.assertFalse(self.covered(1.6))
        self.publish(pairs=((80,100),(40,100)))
        self.app.pause_gate.toggle()
        self.assertFalse(self.covered())
        self.app.pause_gate=PauseGate()
        self.app.target=Target(9,44,'Game',800,600,'Class')
        self.assertFalse(self.covered())

    def test_fill_only_fallback_is_approximate_and_nonmutating(self):
        values,readings,used=self.merge()
        self.assertEqual(used,{'hp','mp'})
        self.assertEqual(values['hp'],('HP','— - ~80%'))
        self.assertEqual(readings['mp'],(.4,None))
        self.assertEqual(self.readings['hp'],(None,None))

    def test_exact_native_pair_and_fill_only_can_coexist(self):
        self.publish(pairs=((80,100),None))
        values,readings,used=self.merge()
        self.assertEqual(values['hp'],('HP','80/100 - 80%'))
        self.assertEqual(readings['hp'],(.8,(80,100)))
        self.assertEqual(values['mp'],('MP','— - ~40%'))
        self.assertEqual(used,{'hp','mp'})

    def test_mismatched_pair_is_not_rendered_as_exact(self):
        self.publish(pairs=((1,100),(0,0)))
        values,readings,used=self.merge()
        self.assertEqual(values['hp'],('HP','— - ~80%'))
        self.assertEqual(readings['mp'],(.4,None))

    def test_existing_desktop_value_and_provisional_text_win(self):
        self.readings['hp']=(.9,(90,100))
        self.values['hp']=('HP','90/100 - 90%')
        self.readings['mp']=(.5,None)
        self.values['mp']=('MP','~50/100 - ~50%')
        values,readings,used=self.merge()
        self.assertEqual((values,readings,used),(self.values,self.readings,set()))
        self.context.assert_not_called()

    def test_only_unavailable_bar_is_supplemented(self):
        self.readings['hp']=(.9,(90,100))
        self.values['hp']=('HP','90/100 - 90%')
        values,readings,used=self.merge()
        self.assertEqual(used,{'mp'})
        self.assertEqual(values['hp'],self.values['hp'])
        self.assertEqual(readings['mp'],(.4,None))

    def test_stale_pause_stop_and_selection_reject(self):
        self.assertEqual(self.merge(1.6)[2],set())
        self.publish();self.app.pause_gate.toggle()
        self.assertEqual(self.merge()[2],set())
        self.app.pause_gate.toggle();self.publish()
        self.assertEqual(self.merge()[2],set())
        self.app.pause_gate=PauseGate();self.app.selecting=True;self.publish()
        self.assertEqual(self.merge()[2],set())
        self.app.selecting=False;self.app.halt.set()
        self.assertEqual(self.merge()[2],set())

    def test_changed_calibration_or_target_rejects(self):
        self.config['vitals']=dict(LAYOUT,bars=dict(LAYOUT['bars'],
                                    hp=dict(LAYOUT['bars']['hp'],top=21)))
        self.assertEqual(self.merge()[2],set())
        self.config['vitals']=LAYOUT
        self.app.target=Target(8,43,'Game',800,600,'Class')
        self.assertEqual(self.merge()[2],set())

    def test_context_transition_and_revision_race_reject(self):
        self.context.return_value='focused'
        self.assertEqual(self.merge()[2],set())
        def race(*args):
            self.app.pause_gate.toggle();self.app.pause_gate.toggle()
            return CTX
        self.context.side_effect=race
        self.assertEqual(self.merge()[2],set())


if __name__=='__main__':unittest.main()
