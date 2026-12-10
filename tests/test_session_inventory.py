import unittest
from unittest.mock import Mock
from session_inventory import session_inventory,SessionInventory
from loot_values import loot_report


class SessionInventoryTests(unittest.TestCase):
    def test_uses_item_events_only_and_keeps_recipient_quantities_separate(self):
        def event(kind,who,item,qty):
            return ('2026-12-10T01:00:00',kind,who,item,qty,None,'')
        report=loot_report([{'events':[event('item','You','Iron Ore',99),
            event('item','You','Iron Ore',101),event('item','Friend','Iron Ore',400),
            event('item','Friend','Thread',2),event('adena','You','Adena',1000),
            event('xp','You','XP / SP',70),event('consumable','You','Soulshot',7)]}])
        self.assertEqual(session_inventory(report),{'You':{'Iron Ore':200},
            'Friend':{'Iron Ore':400,'Thread':2}})

    def test_exact_names_and_invalid_rows(self):
        rows=[dict(who=who,item=name,qty=q) for who,name,q in (
            ('you','Thread',4),('You','thread',5),('Other','Thread',8),
            ('other','Thread',3),('You','Invalid',True),('You','',3),
            ('You','Zero',0),('You','Negative',-1))]
        result=session_inventory({'rows':rows})
        self.assertEqual(list(result),['You','Other','other'])
        self.assertEqual(result['You'],{'Thread':4,'thread':5})
        self.assertEqual(result['Other'],{'Thread':8})
        self.assertEqual(result['other'],{'Thread':3})
        self.assertEqual(session_inventory({}),{'You':{}})

    def test_unchanged_report_does_not_rebuild_and_clear_resets_recipient(self):
        panel=SessionInventory.__new__(SessionInventory)
        report={'rows':[dict(who='Other',item='Ore',qty=100)]}
        panel.groups=session_inventory(report)
        panel.pages=Mock();panel.recipients=Mock();panel.recipient=Mock(get=Mock(return_value='Other'))
        panel.render=Mock();panel.page=3;panel.logical_page=('old',)
        panel.set_report(report)
        panel.render.assert_not_called()
        panel.set_report(None)
        self.assertEqual(panel.groups,{'You':{}})
        panel.recipient.set.assert_called_once_with('You')
        self.assertEqual(panel.page,0)
        self.assertIsNone(panel.logical_page)
        panel.render.assert_called_once()


if __name__=='__main__':unittest.main()
