"""Historical four-profile glyph observations and offline replay safeguards."""
import unittest
from collections import Counter,defaultdict
from unittest.mock import patch
import numpy as np
from historical_glyph_batch2_data import observations,decode,REWARD_VALIDATION,WORD_VALIDATION
from historical_glyph_batch2 import unpack,build_indexes,reward_cases,word_cases,run_batch2
from paired_glyphs import profile_index,paired_word_details,_paired_packed


class HistoricalBatch2Tests(unittest.TestCase):
    def test_checksums_observation_counts_and_intact_geometry(self):
        entries=list(observations())
        self.assertEqual(Counter(x[1] for x in entries),
                         {'xp':38,'adena':92,'item':40,'consumable':41})
        self.assertEqual(len({tuple(x[1:]) for x in entries}),211)
        labels=defaultdict(set)
        for source,profile,label,h,w,lo,hi in entries:
            a,b=unpack(h,w,lo),unpack(h,w,hi)
            self.assertTrue(a[:,0].any() and a[:,-1].any())
            self.assertTrue(b[:,0].any() and b[:,-1].any())
            self.assertFalse(np.any(b & ~a))
            for threshold,bits in enumerate((lo,hi)):
                labels[profile,threshold,h,w,bits].add(label)
        self.assertTrue(all(len(v)==1 for v in labels.values()))
        with self.assertRaises(ValueError):decode(('0'*64,REWARD_VALIDATION[1]))

    def test_validation_provenance_and_distinct_words(self):
        entries=list(observations())
        training={x[0] for x in entries}
        rewards=list(reward_cases());words=list(word_cases())
        self.assertEqual(len(rewards),7)
        self.assertEqual(Counter(x[1] for x in rewards),{'xp':2,'adena':5})
        self.assertEqual(len(words),26)
        self.assertFalse(training & {x[0] for x in rewards+words})
        self.assertEqual(len({(p,a.shape,a.tobytes(),b.tobytes()) for _,p,_,a,b in words}),26)
        self.assertEqual(len({(p,row.shape,row.tobytes()) for _,p,row,_ in rewards}),7)

    def test_copied_indexes_preserve_conflicting_labels(self):
        # Deliberate conflicting label on one exact packed mask: the
        # new observation cannot silently replace the old label.
        _,p,label,h,w,lo,hi=next(observations())
        entries=[('synthetic',p,'A',h,w,lo,hi),('synthetic',p,'B',h,w,lo,hi)]
        base={}
        with patch('historical_glyph_batch2.profile_index',return_value=base):
            indexes,stats=build_indexes(entries,base=lambda *_:base)
        self.assertEqual(base,{})
        self.assertTrue(any(s['new_ambiguous_shapes'] for s in stats.values()))
        self.assertTrue(any({'A','B'}==labels for index in indexes.values()
                             for bucket in index.values() for labels in bucket.values()))

    def test_replay_denominators_and_cache_restoration(self):
        _,p,label,h,w,lo,hi=next(observations())
        args=(unpack(h,w,lo),unpack(h,w,hi),p)
        before=paired_word_details(*args)
        report=run_batch2()
        self.assertEqual(report['observations'],{'xp':38,'adena':92,'item':40,'consumable':41})
        for mode in ('baseline','batch','combined'):
            self.assertEqual(report[mode]['observed_glyphs']['cases'],211)
            self.assertEqual(report[mode]['reserved_words']['cases'],26)
            self.assertEqual(report[mode]['reserved_rewards']['cases'],7)
        for mode in ('batch_transitions','combined_transitions'):
            self.assertEqual(sum(report[mode]['reserved_words'].values()),26)
            self.assertEqual(sum(report[mode]['reserved_rewards'].values()),7)
        self.assertEqual(_paired_packed.cache_info().currsize,0)
        self.assertEqual(paired_word_details(*args),before)
        self.assertEqual(run_batch2(),report)

    def test_structural_negatives_stay_rejected_under_expansion(self):
        indexes,_=build_indexes(tuple(observations()))
        _,p,label,h,w,lo,hi=next(observations())
        a,b=unpack(h,w,lo),unpack(h,w,hi)
        padded=lambda m:np.pad(m,((0,0),(1,0)))
        def select(profile,t,height):
            key=(profile,t,height)
            return indexes[key] if key in indexes else profile_index(*key)
        _paired_packed.cache_clear()
        try:
            with patch('paired_glyphs.profile_index',side_effect=select):
                self.assertEqual(paired_word_details(padded(a),padded(b),p),(None,'boundary'))
                self.assertEqual(paired_word_details(a,b[:,:-1],p),(None,'geometry'))
                self.assertEqual(paired_word_details(a,np.ones_like(b),p),(None,'non_nested'))
        finally:
            _paired_packed.cache_clear()
