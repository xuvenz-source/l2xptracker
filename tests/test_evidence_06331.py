"""0.63.31 replay and conservative Sweeper accounting."""
import base64
import zlib
import unittest
from unittest.mock import patch
from decimal import Decimal
import numpy as np
from tracker import parse, configured_ocr_rows
from chat_style import CUSTOM_COLOURS
from history import count_kills, totals_for
from loot_values import loot_report, loot_summary
from live_statistics import LiveStatistics
from sweeper import claim, consensus, native_tail
from verified_rewards_06330 import recognise

XP_PAIR=(
'eJyNzz8KwjAYBfD3JQEjSomriIaSwcHBgoNuFYI0Y2/QI/QIqSJ2cvAKehAXd4/g4EFMxT/g5Js++PHxeB7QeEaCEe0RhdNPo9J+AGBc9ETWgNcpEjVZyPM8ubvVkNBjdXXZeWg7bqtYQAtmHDHqSF57k1aFtmob4KDF2jgVk4xIwmQVumkDht9MgFGAnO8pgKSyActgXx85q9kTUhU6bAEbOhATlMgCeI+lml7jGW6z5Ohafb7pQtJp5YvB8r3hu+Y3f8MDCK0nwg==',
'eJyNzz8KwjAYBfD3pUEDSklXEQwlg4ODhQ66tRCkGXuDHsEjpIrQqYNX0IO4uHuEDh7EVPwDTr7pgx+Pj+cAhWcEGFGL0J9uGW7NBwAW8IgXPTiVIZGLNS6r5G43ISFiTX3dOygzJxlzKA5tidEIJJzO6koZefBwBN9pK2MSAxLQRY1x1oMOOu1h5qEMWvIgsO3BMJhXo2QN64Ey6X+YCoZpi5ggeeHBAblc3uIUXZqc7HAS7McQdN64apq/N3zX/OZveAAfmiZh',
)
TAIL_PAIR=(
'eJxrYGBgYeBgAIEtCh1PNvxg4Jjg0djl0MnSKbGAo89jYgdDh0inhARHo8fEBwwZTzouCACVMjIywAAPAGrZEL4=',
'eJxrYGBgYeBgAIENDB1PNlQwcEzwaOxy6GTplGjg6PGY2MHQIdIpIcHR6DHxAUPGkY4LIKWMjAwwwAMAQdUPyA==',
)
SUFFIX_PAIR=(
'eJwrcEg42qbJ0KDgweTEocIh6NA81X++0k+GBQIKrkyMSgwMDSwxLjKWB080MDAwMYAAC5jkYGAAAM8eDCE=',
'eJwrcEg42qbJ0KDgweTEocIh6NAs6j9f6SdDg4CCKxOjEgNDA0uEi4ShY0cDAwMTAwiwgEkOBgYAph4KsQ==',
)

def mask_row(pair,h,w,y,x,xp=False):
    row=np.zeros((17,345,3),np.uint8)
    for encoded,t in zip(pair,(235,255) if xp else (230,255)):
        bits=np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(encoded)),np.uint8),count=h*w).reshape(h,w).astype(bool)
        row[y:y+h,x:x+w][bits]=(t,0,t) if xp else (0,t,0)
    return row

class Evidence06331Tests(unittest.TestCase):
    def test_verified_xp_pair_and_pipeline(self):
        row=mask_row(XP_PAIR,12,200,5,23,True)
        line='You have acquired 168 XP and 6 SP.'
        self.assertEqual(recognise(row,'xp'),line)
        with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=AssertionError('exact witness')):
            self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True)),[('template_line',line)])
        self.assertIsNone(recognise(row[:-1],'xp'))
        changed=row.copy()
        y,x=np.argwhere(changed[:,:,0]==255)[0];changed[y,x]=(235,0,235)
        self.assertIsNone(recognise(changed,'xp'))

    def test_native_suffix_hints_and_damage(self):
        prefix=mask_row(TAIL_PAIR,12,44,5,266)
        suffix=mask_row(SUFFIX_PAIR,10,47,7,24)
        self.assertEqual(native_tail(prefix),'by using')
        self.assertEqual(native_tail(suffix),'continuation')
        full=suffix.copy();full[6:12,5:8]=(0,255,0)
        # Keep a word gap and no clipped edge.
        self.assertEqual(native_tail(full),'sweeper')
        damaged=prefix.copy();y,x=np.argwhere(damaged[:,:,1]==255)[0];damaged[y,x]=0
        self.assertIsNone(native_tail(damaged))

    def test_complete_and_incomplete_parser(self):
        self.assertEqual(parse('Dwarf has obtained Stem by using sweeper,'),('item','Dwarf','Stem',1,0))
        self.assertEqual(parse('Dwarf has obtained 3 Antidote(s) by using sweeper.'),('item','Dwarf','Antidote',3,0))
        self.assertEqual(parse('Dwarf has obtained Stem.'),('item','Dwarf','Stem',1,0))
        for s in ('sweeper.','Dwarf has obtained 3 Antidote(s) by using','Dwarf has obtained 0 Antidote(s) by using sweeper.',
                  'Dwarf has obtained Antidote(s) by using sweeper.','Dwarf has obtained 5 Adena by using sweeper.'):
            self.assertIsNone(parse(s),s)

    def test_consensus_requires_source_recipient_and_quantity(self):
        a='Dwarf has obtained 3 Antidote(s) by using sweeper.'
        self.assertEqual(consensus([a]*3),parse(a))
        for bad in ('Dwarf has obtained 3 Antidote.','Dwarf has obtained 2 Antidote(s) by using sweeper.',
                    'Other has obtained 3 Antidote(s) by using sweeper.','Dwarf has obtained 3 Antidote(s) by using'):
            self.assertIsNone(consensus([a,a,bad]))
        self.assertIsNone(consensus([a,a]))

    def test_configured_source_conflict_never_counts(self):
        row=mask_row(SUFFIX_PAIR,10,47,6,100)
        row[6:12,24:27]=(0,255,0)
        a='Dwarf has obtained Stem by using sweeper.'
        with patch('tracker.row_group',return_value=('item',)),patch('tracker.pixel_masks',return_value={('item',):np.ones(row.shape[:2],bool)}),patch('tracker.single_ocr',side_effect=[a,a,'Dwarf has obtained Stem.']):
            result=list(configured_ocr_rows([row],CUSTOM_COLOURS))
        self.assertEqual(result[0][0],'uncertain:item')
        with patch('tracker.row_group',return_value=('item',)),patch('tracker.pixel_masks',return_value={('item',):np.ones(row.shape[:2],bool)}),patch('tracker.single_ocr',side_effect=[a]*3):
            self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS)),[('line',a)])

    def test_source_subtotal_preserves_combined_totals(self):
        lines=['You have obtained Stem.','You have obtained Stem by using sweeper.',
               'Dwarf has obtained 3 Antidote(s) by using sweeper.']
        events=[('t',*parse(s),s) for s in lines]
        prices={'stem':'10','antidote':'5'}
        report=loot_report([dict(events=events,loot_prices=prices)])
        self.assertEqual(totals_for(events)[('You','Stem')],2)
        self.assertEqual(count_kills(events),0)
        self.assertEqual(report['value'],Decimal(20))
        self.assertEqual(report['party_value'],Decimal(15))
        self.assertEqual({r['item']:r['swept_qty'] for r in report['rows']},{'Stem':1,'Antidote':3})
        self.assertIn('Swept: 1 personal / 3 other',loot_summary(report,60))
        stats=LiveStatistics()
        growing=[]
        for e in events:
            growing.append(e);stats.update(growing,{},prices,[])
        self.assertEqual(stats.loot,report)
