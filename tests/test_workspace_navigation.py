import unittest
from workspace_navigation import (SECTIONS,PAGE_GROUP,SECTION_PAGES,SETTINGS_GROUPS,
                                  group_for,primary_caption,child_caption)


class WorkspaceNavigationTests(unittest.TestCase):
    def test_five_groups_cover_every_existing_page_once(self):
        self.assertEqual(len(SECTIONS),5)
        pages=[key for _,_,_,items in SECTIONS for key,_ in items]
        self.assertEqual(len(pages),len(set(pages)))
        self.assertEqual(set(pages),{'dashboard','progression','loot','history','monsters',
                                    'review','kill_review','activity','settings','party','target_history','item_library','price_library'})
        self.assertEqual(set(PAGE_GROUP),set(pages))
        self.assertEqual(group_for('kill_review'),'review')
        self.assertEqual(group_for('party'),'settings')
        self.assertEqual(group_for('target_history'),'history')
        self.assertEqual(group_for('item_library'),'monsters')
        self.assertEqual(group_for('price_library'),'monsters')
        self.assertIsNone(group_for('unknown'))

    def test_primary_default_and_secondary_lookup(self):
        for group,_,_,pages in SECTIONS:
            self.assertEqual(SECTION_PAGES[group],pages)
            self.assertEqual(pages[0][0],group)
            for page,_ in pages:self.assertEqual(group_for(page),group)

    def test_pending_review_badge_is_not_lost_when_collapsed(self):
        self.assertIn('Activity',primary_caption('review',False,12))
        self.assertIn('12',primary_caption('review',True,12))
        self.assertIn('99+',primary_caption('review',True,105))
        self.assertNotIn('0',primary_caption('review',False,0))
        self.assertNotIn('12',primary_caption('history',False,12))
        self.assertEqual(child_caption('review','OCR reviews',7),'OCR reviews (7)')

    def test_settings_deep_link_keys_preserved(self):
        keys=[key for _,entries in SETTINGS_GROUPS for key,_ in entries]
        self.assertEqual(len(keys),len(set(keys)))
        self.assertEqual(set(keys),{'Tracking','Recognition','HUD','Player status','Appearance','Updates','Advanced'})


if __name__=='__main__':unittest.main()
