import unittest
from copy import deepcopy
from unittest.mock import Mock
from inventory_tiles import quantity_badge, loot_tooltip_text, LootTooltip
from target_history import aggregate_targets, monster_rollup, filter_targets, visible_totals, target_row_key
from test_target_history import sample


class MonsterInventoryTests(unittest.TestCase):
    def test_inventory_count_boundary_and_full_amount(self):
        for qty,expected in ((1,'1'),(12,'12'),(98,'98'),(99,'99'),(100,'99+'),(3438,'99+'),(10**30,'99+')):
            self.assertEqual(quantity_badge(qty),expected)
            self.assertIn(f'({qty:,})',loot_tooltip_text('Soulshot: D-Grade',qty))
        for qty in (0,-1,True,1.5):
            with self.assertRaises(ValueError):quantity_badge(qty)
        self.assertEqual(loot_tooltip_text('Thread',3438,2),'Thread (3,438)\n1719.00 / est. kill'.replace('1719','1,719'))
        self.assertEqual(loot_tooltip_text('Thread',3438),'Thread (3,438)')

    def test_one_tooltip_owner_and_idempotent_cleanup(self):
        tooltip=LootTooltip(Mock())
        first,second=Mock(),Mock()
        tooltip.owner=first;tooltip.popup=Mock()
        popup=tooltip.popup
        tooltip.hide(second)
        popup.destroy.assert_not_called()
        tooltip.hide(first);tooltip.hide()
        popup.destroy.assert_called_once_with()
        self.assertIsNone(tooltip.owner)
        self.assertIsNone(tooltip.popup)

    def test_monster_rollup_conserves_totals_and_original_data(self):
        rows=aggregate_targets([('a',sample()),('b',sample('hero')),
                                ('c',sample('Other')),('a',sample())])['rows']
        original=deepcopy(rows)
        combined=monster_rollup(rows)
        self.assertEqual(visible_totals(rows),visible_totals(combined))
        bee=next(r for r in combined if r['target']=='Bloody Bee')
        self.assertEqual(bee['kills'],9)
        self.assertEqual(bee['loot'],{'Thread':12})
        self.assertEqual(bee['sessions'],{'a','b','c'})
        self.assertEqual(len(bee['character_groups']),2)
        self.assertEqual(rows,original)
        bee['loot']['New']=1
        self.assertEqual(rows,original)
        self.assertEqual(len(set(map(target_row_key,combined))),len(combined))

    def test_character_filter_precedes_item_filter_and_rollup(self):
        rows=aggregate_targets([('a',sample()),('b',sample('Other'))])['rows']
        other=next(r for r in rows if r['character']=='Other' and r['target']=='Bloody Bee')
        other['loot'].clear();other['loot']['Bone']=20
        combined=filter_targets(monster_rollup(rows),target='bee',item='thread')
        self.assertEqual(combined[0]['loot'],{'Thread':4,'Bone':20})
        self.assertEqual(combined[0]['kills'],6)
        single=monster_rollup(filter_targets(rows,character='hero'))
        self.assertEqual(filter_targets(single,target='bee')[0]['loot'],{'Thread':4})

    def test_unattributed_stays_separate_and_exact_item_names_stay_distinct(self):
        rows=aggregate_targets([('a',sample()),('b',sample('Other'))])['rows']
        other=next(r for r in rows if r['character']=='Other' and r['target']=='Bloody Bee')
        other['loot']['thread']=2
        combined=monster_rollup(rows)
        bee=filter_targets(combined,target='bee')[0]
        self.assertEqual(bee['loot'],{'Thread':8,'thread':2})
        self.assertNotIn('Gem',bee['loot'])
        unknown=next(r for r in combined if r['target'] is None)
        self.assertEqual(unknown['loot']['Gem'],2)
        self.assertFalse(any(r['target'] is None for r in filter_targets(combined,include_unattributed=False)))


if __name__=='__main__':unittest.main()
