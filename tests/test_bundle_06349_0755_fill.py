"""Fresh 0755 diagnostic comparison after endpoint rule was frozen.

Twenty-two distinct paired masks and numeric claims from 33 observations.
These are native numeric readings, not externally verified resource values.
"""
import base64,zlib,unittest
import numpy as np
from collections import Counter
from vitals import paired_endpoint_fraction,_fill_from_mask,compatible_pair
from fill_endpoint_replay import evaluate

META=[
('history','hp',(388,582),97),('history','hp',(300,582),73),('history','hp',(361,582),89),
('history','mp',(104,226),65),('history','mp',(108,226),65),('history','mp',(116,226),73),
('history','mp',(106,226),65),('history','mp',(24,226),9),('history','mp',(107,226),65),
('missing_fill_history','hp',(156,582),None),('missing_fill_history','hp',(160,582),None),
('missing_fill_history','mp',(41,226),None),('missing_fill_history','mp',(37,226),None),
('success_controls','hp',(232,582),58),('success_controls','hp',(277,582),74),
('success_controls','hp',(369,582),97),('success_controls','hp',(513,582),137),
('success_controls','mp',(44,226),30),('success_controls','mp',(56,226),38),
('success_controls','mp',(97,226),62),('success_controls','mp',(160,226),105),
('success_controls','mp',(226,226),154)]
DATA='eNrtmU1u4zYUgCXTiLwwLM2OBgRbwFwg3TGAYWsRwNfwNBdwd14MHLoJqk0BH6FXUSZBvcwRqsCLbhXMLLQQpFI/lCk+ObDZGJNpI8AbQqL0+eMjHx81DVwopMM0TSNCxhYu2xJNZ01Jq4W+tMqmia9NWJvvugvXLZqMqG1kT3Y6JuZPphplTemdrt/rZdMwsLIXfHMcMnPKd8Y/Z0/Gl22je1nedv37NHuSUrqltGgyQ+06e4Fl4bnFP+0nM7vNMwzT0466jOcKFJOiSeegZ4YA6uwBjTNQAkFRHTSGoAkDtR9eAH3OO4swxvPKwUUB6nlrjx4FujPqVG2V0d1tlVHhL+JGhd44aKV4Z/Qj2r2TGxWerEB3Tdyo0Fll9OY4SsHoaFSBcqMIiaDOHtC447oHgMYQNLmczQCo8AZu1LYF0NLo5uFYUG50TJaWZBR55hfZ6OwpciWj3cEEW/LQ3dzLRh0SzWSjaNh1ZaNXWwqMkrls1PPMWzWj49ESO5LRGmhhdP4sg8YZ6LkEijb3LTlGAWhyaQxtXwbd7kB5jNqLuWzUe1zfaqe4hoXRJx8M3YTAGN0IUVWCRlthFMWt7MnUFmOU5qDbhhgVX5B8KECPDlENlUYXYm+50bSngcnolUFnENQHoPFn8dP6Baivnej6rkYtaPRG3SiGRltvxKgFjW5ObfQpoDLoWPjHOegGgkYBAB3aEFRQWhkl0Kh3q2x0KScMqSnM4JMXQEcNoK3XA40/L6BR7/Z/EqO/qseo9UPF6J8njFGQakTwtrThyQD+uTG87RqujAwUXImlSsCMwt7gbZO3Aoq1017vMfpfi9H367WuCUVsc1SfBDKjkTx9MKPv/9YPYzSARuMGo/SE38FmXQKWl7YBlxcagOXFssHy0jIoWF6mIVxelmB5+WAq7tDYrDuA66juw3X0bYD2VUH/TWbUbkgYKEwYLJgwtNowYZhSCDqHRnvqmZGlmhl9D9C+MmhZBdRAKSXRYCnF12BdV4MJA9VAwhDWQIvimNZQ19VAwlAb0WUVUAGUVwGFJr0R1NkDGjeA+hA0UgAtqoB10AtVUG70HKSAzZV6F1bqOwB09USB0V1ttgI1exBUyAG5UXsBjKJHZaMCqN4I6uwBjRtA7yBodBjoSgQtjdZAL1RBd5V6cJqGfoOnaTMfnKZ1sfJpWqvhNO0TOE3DeAFO07y16mnaGJ6m1UHLSj0AjTNQ+TQNHXaaZjScpj3B0zR7AU/T/lp7SkZDvGBGySSPfQ7aY6AtlM8a3OinDNS9zuYbbnRAmNGOmc83Jai+ubvX9VU+a5SgAfnGQM8nWZ7HjU7taffyzMwntCpGs2NDmk9LPEYxwXMr6ySsnb14BpImtIOMjhbMaAGqi6BnHLQw+gsEHY+Y0W4NFDFQpN/VQWMGSmqgm8HUfmgCXRWgVYziOeagpdFHb+15R4EenhmNG1JAHyYMEUwYhg0pYAAThhgmDKDAwnLdUDkzGlKY64YwM3oboH1V0CNqRgkElbbK+dCNIGgKQaUtWV5KiSGovCXLakahslHQG4vREBh9G6B9VdDjqoAxTAFrn1JORiFMARMNFscCWAVMYK6b3mqgChhRNaPS55ZVwAAm9a8LGh4G+qCBKqAC6JF13cAnrjurlzux0eFpIC936vh+taqngMFHPD93pLou6vW6cl33ipYZQ1XXxWwdxfW6rndjIkQVjEZLMsBkXDNqZplR2dtkP+gIG7jTrYOiRtAFkUDbVwMA6l+tVjXQeGELoPw0bbM+EvQ4o747ixhomtNUu5chM5qP/5jvXlY6A83/rfSPcvdy7hBmNOsk/VqAJr1uZhTlQ7YEZTYzo/mQfSwzIys3mr8gKo0i5DGjnjzYDzFKxiwzGuffEfDdC/KY0aK3CQT9m4N2h8yoBIoYKBJBI+IQZlQCNZhRQwRlNrfsl+4F7XPQ9Uug/wA2wFby'

def cases():
    raw=zlib.decompress(base64.b64decode(DATA,validate=True))
    if len(raw)!=466*len(META):raise ValueError('0755 paired fill mask length')
    for i,(category,kind,pair,end) in enumerate(META):
        masks=tuple(np.unpackbits(np.frombuffer(raw[i*466+j:i*466+j+233],np.uint8),count=1860).reshape(12,155).astype(bool) for j in (0,233))
        if np.any(masks[0]&~masks[1]):raise ValueError('0755 threshold nesting')
        yield category,kind,pair,end,masks

class Bundle0755FillTests(unittest.TestCase):
    def test_frozen_endpoint_on_fresh_distinct_observations(self):
        counts=Counter()
        for category,kind,pair,end,masks in cases():
            with self.subTest(kind=kind,pair=pair):
                production=_fill_from_mask(masks[0])
                self.assertEqual(production,None if end is None else end/155)
                candidate,reason=paired_endpoint_fraction(*masks)
                if category=='missing_fill_history' and kind=='hp':
                    self.assertIsNone(candidate)
                    self.assertEqual(reason,'weak_anchor')
                    counts['abstained']+=1
                else:
                    self.assertTrue(compatible_pair(pair,candidate))
                    counts['control' if category=='success_controls' else 'recovered']+=1
        self.assertEqual(dict(counts),dict(recovered=11,abstained=2,control=9))

    def test_distinct_denominator_and_no_candidate_regressions(self):
        report=evaluate(('0755',i,category,kind,pair,masks)
                        for i,(category,kind,pair,end,masks) in enumerate(cases()))
        self.assertEqual(report['observations'],22)
        self.assertEqual(report['distinct_mask_claims'],22)
        self.assertFalse(any(row['endpoint_status']=='incompatible' for row in report['rows']))
        self.assertEqual(sum(row['production_compatible'] for row in report['rows']),9)
