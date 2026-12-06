"""Final 0.63.48 night evidence, kept separate from training libraries."""
import unittest
from unittest.mock import patch
from collections import Counter
import numpy as np
from bundle_06348_1609_chat import cases
from tracker import configured_ocr_rows,parse
from chat_style import CUSTOM_COLOURS
from chat_native import colour_mask
from cross_bundle_glyph_replay import read
from paired_glyphs import profile_index


class Final06348ChatTests(unittest.TestCase):
    def test_final_recorded_pipeline_outcomes(self):
        counts=Counter()
        for source,kind,line,row,reads in cases():
            with self.subTest(source=source),patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=reads or AssertionError('native control invoked OCR')) as ocr:
                results=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(len(results),1)
                outcome,text=results[0]
                if outcome in ('line','template_line'):
                    self.assertIsNotNone(parse(line))
                    self.assertEqual(parse(text),parse(line))
                elif kind=='xp' and source in (4,12):
                    self.assertEqual(outcome,'sp_partial')
                    self.assertIn('25 SP',text)
                elif kind=='shot' and source==1:
                    self.assertEqual(outcome,'uncertain:consumable')
                else:self.fail((source,outcome,text))
                if not reads:
                    self.assertEqual(outcome,'template_line')
                    ocr.assert_not_called()
                counts[kind,outcome]+=1
        self.assertEqual(sum(counts.values()),28)
        self.assertGreaterEqual(counts['shot','line']+counts['shot','template_line'],9)
        print('1609 CHAT REPLAY:',dict(counts))

    def test_final_blue_masks_are_held_out_from_native_research(self):
        from cross_bundle_glyph_replay import cases as training,overlay,held_out_training
        final=list(cases())
        withheld=[('1609',source,'consumable',line,row)
                  for source,kind,line,row,_ in final if kind=='shot']
        earlier=list(training())
        independent=held_out_training(earlier,withheld)
        lookup,variants=overlay(independent)
        print('1609 BLUE THRESHOLD OVERLAP EXCLUDED:',len(earlier)-len(independent))
        counts=Counter()
        for source,kind,line,row,reads in final:
            if kind!='shot':continue
            for mode,index in (('baseline',profile_index),('held_out',lookup)):
                actual=read(row,'consumable',index)
                self.assertIn(actual,(None,line))
                counts[mode]+=int(actual==line)
            edge=row.copy();edge[0,0]=(0,170,255)
            for bad in (np.zeros_like(row),row[:,::-1],edge,row[:,:,[1,0,2]]):
                self.assertIsNone(read(bad,'consumable',lookup))
                counts['controls']+=1
        self.assertEqual(counts['controls'],40)
        print('1609 BLUE RESEARCH:',dict(counts))
