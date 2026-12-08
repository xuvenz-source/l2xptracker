import unittest
from glyph_core import add_variants
from immutable_glyph_index import frozen_index
from paired_glyphs import profile_index,THRESHOLDS
import expanded_reward_shadow as expanded
import reviewed_yellow_shadow as reviewed

class ImmutableGlyphIndexTests(unittest.TestCase):
    def test_preserve_and_merge_conflict_policies_are_exact(self):
        base={2:{b'a':{'0'},b'b':{'8','6'}},1:{b'c':{'8'}}}
        additions={2:{b'a':{'9'},b'd':{'8'},b'b':{'8','9'}},3:{b'e':{'6'}}}
        preserve=frozen_index(base,additions,preserve_existing=True)
        merge=frozen_index(base,additions,preserve_existing=False)
        self.assertEqual(preserve,{2:{b'a':{'0'},b'b':{'8','6'},b'd':{'8'}},1:{b'c':{'8'}},3:{b'e':{'6'}}})
        self.assertEqual(merge,{2:{b'a':{'0','9'},b'b':{'6','8','9'},b'd':{'8'}},1:{b'c':{'8'}},3:{b'e':{'6'}}})
        self.assertEqual(list(merge),[2,1,3])
        self.assertEqual(list(merge[2]),[b'a',b'b',b'd'])
        self.assertEqual(base[2][b'a'],{'0'})
        self.assertEqual(additions[2][b'a'],{'9'})

    def test_returned_index_is_detached_and_deeply_read_only(self):
        base={1:{b'a':{'a'},b'b':{'a'}}};extra={1:{b'c':{'a'}}}
        index=frozen_index(base,extra,preserve_existing=True)
        self.assertIs(index[1][b'a'],index[1][b'b'])
        self.assertIs(index[1][b'a'],index[1][b'c'])
        with self.assertRaises(TypeError):index[1]={}
        with self.assertRaises(TypeError):index[1][b'a']={'x'}
        with self.assertRaises(AttributeError):index[1][b'a'].add('x')
        base[1][b'a'].add('z');base[1].clear();extra[1][b'c'].add('b')
        self.assertEqual(index,{1:{b'a':{'a'},b'b':{'a'},b'c':{'a'}}})

    def test_shared_storage_is_local_and_ambiguity_sets_are_interned(self):
        base={1:{b'a':{'8','6'},b'b':{'6','8'}},2:{b'c':{'8','6'}}}
        one=frozen_index(base,{},preserve_existing=False)
        two=frozen_index(base,{},preserve_existing=False)
        self.assertIs(one[1][b'a'],one[2][b'c'])
        self.assertIs(one[1][b'a'],one[1][b'b'])
        self.assertIsNot(one[1][b'a'],two[1][b'a'])
        self.assertEqual(one,two)

    def test_all_expanded_indexes_match_preconsolidation_reference(self):
        for profile in ('adena','xp'):
            for t in THRESHOLDS[profile]:
                for h in (9,12):
                    base=profile_index(profile,t,h)
                    original={w:{bits:set(labels) for bits,labels in bucket.items()} for w,bucket in base.items()}
                    reference={w:{bits:set(labels) for bits,labels in bucket.items()} for w,bucket in base.items()}
                    j=THRESHOLDS[profile].index(t)
                    for label,gh,w,lo,hi in expanded._training()[profile]:
                        add_variants(reference,{label:((gh,w,(lo,hi)[j]),)},h)
                    result=expanded.expanded_index(profile,t,h)
                    self.assertEqual(result,reference)
                    self.assertEqual(list(result),list(reference))
                    self.assertEqual(base,original)
                    for w in reference:self.assertEqual(list(result[w]),list(reference[w]))

    def test_reviewed_indexes_share_exact_label_objects_without_changing_labels(self):
        indexes=[reviewed.numeric_index(),reviewed.name_index(180),reviewed.name_index(195)]
        indexes.extend(expanded.expanded_index(p,t,h) for p in ('adena','xp') for t in THRESHOLDS[p] for h in (9,12))
        records=groups=0
        for index in indexes:
            values=[labels for bucket in index.values() for labels in bucket.values()]
            self.assertTrue(all(type(v) is frozenset for v in values))
            self.assertEqual(len({id(v) for v in values}),len(set(values)))
            records+=len(values);groups+=len(set(values))
        self.assertGreater(records,groups)
        print('Experimental label storage',dict(indexes=len(indexes),shape_records=records,distinct_label_objects=groups,
                                                duplicate_label_objects_avoided=records-groups))
