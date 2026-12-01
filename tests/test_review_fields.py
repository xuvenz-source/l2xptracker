import unittest
from collections import Counter
from review import ReviewQueue,review_fields,correction_message
from tracker import parse,xp_numeric_candidate
from history import count_kills

class NumericReviewTests(unittest.TestCase):
    def setUp(self):self.q=ReviewQueue();self.events=[];self.totals=Counter()
    def fields(self,r):return review_fields(r,parse,xp_numeric_candidate)
    def approve(self,r,kind,**kw):
        self.q.approve(r.id,correction_message(r,kind,**kw),parse,self.events,self.totals)
    def test_conflicting_values(self):
        r=self.q.add('t','You have acquired 221 XP and 8 SP, [XP retry: You have acquired 221 XP and 9 SP,]')
        f=self.fields(r);self.assertEqual((f['kind'],f['xp'],f['sp']),('xp','221',''))
        self.approve(r,'xp',xp=f['xp'],sp='9')
        self.assertEqual(self.totals['You','XP / SP'],221);self.assertEqual(count_kills(self.events),1)
    def test_partial_xp(self):
        self.events.append(('t','xp','You','XP / SP',221,None,'partial'));self.totals['You','XP / SP']=221
        r=self.q.add('t','You have acquired 221 XP; SP unknown.',0,221)
        self.assertEqual(self.fields(r)['xp'],'221')
        with self.assertRaises(ValueError):self.approve(r,'adena',adena='85',who='You')
        self.approve(r,'xp',xp='999',sp='9')
        self.assertEqual(self.totals['You','XP / SP'],221);self.assertEqual(self.totals['You','SP'],9);self.assertEqual(count_kills(self.events),1)
    def test_partial_sp(self):
        self.events.append(('t','xp','You','XP / SP',None,9,'partial'));self.totals['You','SP']=9
        r=self.q.add('t','SP counted; XP unknown.',0,None,9)
        self.approve(r,'xp',xp='221',sp='999')
        self.assertEqual(self.totals['You','SP'],9);self.assertEqual(self.totals['You','XP / SP'],221);self.assertEqual(count_kills(self.events),1)
    def test_adena(self):
        r=self.q.add('t','You have eamed 8&5 Adena. [numeric OCR: (blank) | 85]')
        f=self.fields(r);self.assertEqual((f['kind'],f['adena'],f['who']),('adena','85','You'))
        self.approve(r,'adena',adena='1,085',who=f['who'])
        self.assertEqual(self.totals['You','Adena'],1085)
        with self.assertRaises(ValueError):self.approve(r,'adena',adena='85',who='You')
    def test_party(self):
        r=self.q.add('t','Alpha has earned 8? Adena.')
        f=self.fields(r);self.assertEqual((f['kind'],f['who']),('adena','Alpha'))
        self.approve(r,'adena',adena='85',who=f['who'])
        self.assertEqual(self.totals['Alpha','Adena'],85);self.assertEqual(self.totals['You','Adena'],0)
    def test_invalid(self):
        r=self.q.add('t','unknown')
        for v in ('','-1','1.5','7/5','0','1,2'):
            with self.assertRaises(ValueError):self.approve(r,'adena',adena=v,who='You')
        with self.assertRaises(ValueError):self.approve(r,'adena',adena='85',who='')
        self.assertIn(r.id,self.q.pending)
        self.approve(r,'xp',xp='221',sp='0')
        self.assertEqual(self.totals['You','SP'],0)
    def test_item_fallback(self):
        r=self.q.add('t','Alpha has obtained Suede.')
        f=self.fields(r);self.assertEqual(f['kind'],'item')
        self.approve(r,'item',full='Alpha has obtained 2 Suede.')
        self.assertEqual(self.totals['Alpha','Suede'],2)


class NativeReviewTests(unittest.TestCase):
    def test_native_first_and_semantic_deduplication(self):
        from review import candidates,native_suggestion
        q=ReviewQueue()
        line="You have earned Orc's Necklace."
        r=q.add('t',"You have earned Crc's Necklace, [colour OCR: You have earned Orc's Necklace, | You haye earned Orc's Necklace, | native pixel candidate: "+line+"]",category='item')
        opts=candidates(r,parse,xp_numeric_candidate)
        self.assertEqual(opts[0],line)
        self.assertEqual(len(opts),2)
        self.assertEqual(native_suggestion(r,parse),line)
        self.assertEqual(review_fields(r,parse,xp_numeric_candidate)['full'],'')
        events=[];totals=Counter()
        q.approve(r.id,line,parse,events,totals)
        self.assertEqual(totals['You',"Orc's Necklace"],1)
        self.assertEqual(len(events),1)

    def test_native_item_currency_conflict_is_not_locked(self):
        from review import effective_category,native_suggestion
        q=ReviewQueue()
        line='You have obtained 36 Wooden Arrow.'
        r=q.add('t','You have earned 36 Adena. [colour OCR: (blank) | native pixel candidate: '+line+']',category='adena')
        self.assertIsNone(effective_category(r,parse))
        f=review_fields(r,parse,xp_numeric_candidate)
        self.assertEqual(f['kind'],'')
        self.assertEqual(f['full'],'')
        self.assertEqual(f['options'][0],line)
        self.assertEqual(native_suggestion(r,parse),line)
        totals=Counter();events=[]
        q.approve(r.id,line,parse,events,totals)
        self.assertEqual(totals['You','Wooden Arrow'],36)
        self.assertEqual(totals['You','Adena'],0)

    def test_distinct_recipient_quantity_and_name_are_not_collapsed(self):
        from review import candidates,native_suggestion
        q=ReviewQueue()
        line='You have obtained 36 Wooden Arrow.'
        r=q.add('t','You have obtained 26 Wooden Arrow. [colour OCR: Alpha has obtained 36 Wooden Arrow. | You have obtained 36 Bone Arrow. | native pixel candidate: '+line+']',category='item')
        self.assertEqual(len(candidates(r,parse,xp_numeric_candidate)),4)
        self.assertEqual(review_fields(r,parse,xp_numeric_candidate)['full'],'')
        self.assertEqual(native_suggestion(r,parse),line)
        self.assertIn(r.id,q.pending)

    def test_no_suggestion_for_untagged_invalid_or_conflicting_native(self):
        from review import native_suggestion
        q=ReviewQueue()
        for raw in (
            'You have obtained Suede.',
            'native pixel candidate: You have obtained Suede.',
            'unknown [colour OCR: native pixel candidate: You have earned 10 Adena.]',
            'unknown [colour OCR: native pixel candidate: You have obtained 0 Suede.]',
            'unknown [colour OCR: native pixel candidate: You have obtained Suede. | native pixel candidate: You have obtained Thread.]',
        ):
            self.assertEqual(native_suggestion(q.add('t',raw,category='item'),parse),'')
