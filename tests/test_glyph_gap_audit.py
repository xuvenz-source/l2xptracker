"""Gap localisation is conservative, bounded and comparison-only."""
import unittest
import numpy as np
from glyph_gap_audit import audit_mask,audit_pair,run_gap_audit

def pixels(*columns):
    return np.array(columns,dtype=bool).T

def word(*parts):
    out=[]
    for part in parts:
        if out:out.append(np.zeros((9,1),bool))
        out.append(part)
    return np.concatenate(out,axis=1)

class GlyphGapAuditTests(unittest.TestCase):
    def setUp(self):
        self.a=pixels([1]*9,[1,0,1,0,1,0,1,0,1])
        self.b=pixels([0,1,1,1,1,1,1,1,0],[1]*9)
        self.x=pixels([1,0,0,1,1,0,0,1,1])
        self.index={2:{np.packbits(self.a).tobytes():{'a'},np.packbits(self.b).tobytes():{'b'}}}

    def test_single_unknown_span_between_exact_anchors(self):
        m=word(self.a,self.x,self.b)
        result=audit_mask(m,self.index,'axb')
        self.assertEqual(result,dict(status='review_gap',start=3,stop=4,
            expected_fragment='x',anchored_prefix_chars=1,anchored_suffix_chars=1))
        pair=audit_pair(m,m,'item','axb',lambda *_:self.index)
        self.assertEqual(pair['status'],'same_review_span')
        self.assertEqual(pair['low'],pair['high'])

    def test_never_override_known_or_ambiguous_spelling(self):
        m=word(self.a,self.b)
        self.assertEqual(audit_mask(m,self.index,'ab'),{'status':'verified'})
        self.assertEqual(audit_mask(m,self.index,'ax'),{'status':'conflicting_spelling'})
        index={2:{**self.index[2],np.packbits(self.a).tobytes():{'a','A'}}}
        self.assertEqual(audit_mask(m,index,'ab'),{'status':'competing_spellings'})

    def test_no_anchors_or_bad_geometry_remains_unlocated(self):
        self.assertEqual(audit_mask(self.x,{},'x'),{'status':'unlocated'})
        self.assertEqual(audit_mask(self.x[:8],{},'x'),{'status':'geometry'})
        self.assertEqual(audit_mask(np.pad(self.x,((0,0),(1,0))),{},'x'),{'status':'boundary'})
        self.assertEqual(audit_pair(self.x,np.ones_like(self.x),'item','x',lambda *_:{}),{'status':'geometry'})

    def test_tied_gap_explanations_are_not_selected(self):
        a=self.a;unknown=self.x
        m=word(a,unknown,a)
        # The exact a can be on either side of the gap, with the same
        # minimum number of unexplained transcript characters.
        result=audit_mask(m,self.index,'aa')
        self.assertEqual(result['status'],'ambiguous_gap')
        self.assertEqual(result['explanations'],2)
        self.assertEqual({(g['start'],g['stop']) for g in result['examples']},{(0,4),(3,7)})
        joined=np.concatenate((a,np.zeros((9,1),bool),unknown),axis=1)
        # The joined left region decodes as a; the separate right a does
        # too, so the entire mask is already recognised as aa. Do not
        # reinterpret it as a missing x even if the transcript says axa.
        index={**self.index,joined.shape[1]:{np.packbits(joined).tobytes():{'a'}}}
        self.assertEqual(audit_mask(m,index,'axa'),{'status':'conflicting_spelling'})

    def test_threshold_specific_gap_is_not_reported_as_common(self):
        m=word(self.a,self.x,self.b)
        low={**self.index,1:{np.packbits(self.x).tobytes():{'x'}}}
        result=audit_pair(m,m,'item','axb',lambda p,t,h:low if t==230 else self.index)
        self.assertEqual(result['status'],'threshold_reports')
        self.assertEqual(result['low'],{'status':'verified'})
        self.assertEqual(result['high']['status'],'review_gap')
    
    def test_reserved_audit_has_three_known_problem_words(self):
        result=run_gap_audit()
        self.assertEqual(result['cases'],3)
        self.assertEqual({x['expected'] for x in result['details']},{'You','obtained','Ore.'})
        self.assertEqual(run_gap_audit(),result)

    def test_personal_item_audit_rejects_invalid_reference_and_blank_geometry(self):
        from glyph_gap_audit import audit_personal_item
        row=np.zeros((19,345,3),np.uint8)
        for text in (None,'garbage','Other has earned Charcoal.','You have obtained 2 Thread.','You have earned 128 Adena.'):
            self.assertEqual(audit_personal_item(row,'item',text)['status'],'reference_grammar')
        self.assertEqual(audit_personal_item(row,'item','You have obtained Thread.'),
                         dict(status='layout',tokens=[]))
