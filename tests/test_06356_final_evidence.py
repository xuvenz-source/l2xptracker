"""Foreground-only replay fixtures extracted from final 0.63.56 bundle.
No background RGB, character identity or original screenshots retained.
"""
import base64,zlib,unittest
import numpy as np
from verified_rewards_06330 import recognise
from reviewed_target_glyphs8 import candidate
from xp_exact17 import grouped_number
from chat_native import signature

FIXTURES={
'xp':('eJzVkLFKBDEQhv9kw5K1yi4WIgvmQgrLKyyukvEIsvoMNpZ2gq1FVlRyhRzrE/goJxb6GMf6Aj6C4USRLMK2/sXwz8w3AzPAv5ICxJdjAOmsnqGOnr3iyieoIPCfRE8F46KJrlXUDtay0J6/5ex5aU6nHzJCzFH/sgqaQoo+CQoKXqGzQgq+It/rQmmttEvRyZZ2hUUhmkftOAP5CcRC1SrXg7vulLHZ2t7Ykz3DcAvM1pULJXCWonIeyoiYo8rGvp8D21QaJz32U1RwJ7sdlFhUJD3FSqllZ+IHhUpQnu+KY1/n9wcX+p0u88NrqKx5YEvfy8G7vmc20f/V/i22iTQGHbdwnD4BE2kv0A==','eJzVkL9KA0EQxr+9G449sdg7LIIE3CxbpExhYSXjsYTTt7C0C9ha7Il/NoXI+QQ+SoKFPkbIk7hGFL1DSOtXDN/M/GZgBvhXUgB9OgGwTodHGEYvXnHpOygxku9ET0gkVEfXKG56a0Vozt8ysbw3Z5OZjJBwvF4ugubQRZ+Jg4JXaC1JShbsK50rDaVdFx3taJdb5FQ/aZcIsB+B5mpXZbp3160yNl3Za3t6YARugPGqdKHAx3m/JatQRMSclDb2fQXscWGc9Bh3UYKT7QAF5iVLz7FSaNma+EFSHTTJ9mnqB9nd4YV+4Vl2fAWV1g/i0a9l711fM5vo/2r/lNhE3gbdbuF2egdO1i4A'),
'adena':('eJxjYBiugCOBgQlMK7AwMChUFH/gYMGllEmBgRFEswgACQEmFw4+JlxKGRWPOGx4os7w6F6hjkUFoxIHK79MRAF2tYGTFFw41RxOmrBMNHJhlmBh6piphMMNAq0CSjyTFJy62DwmKjEcZ2FS8ZjIhsNfTh2CRp4fFF0lVfwnMqg4MX5SPzETu1IWRReOiRINAos6JqlwNAgpMXQKsXg0YA8CSSUWj54EnkkunsIsDpLCDEydTSoe2IOAnZdJ2U2OuV9yScfHBxWFDI42lYJLsLtggAEAGOwscQ==','eJxjYBiugIOBgQlMK7AwMChYFH/gYMGllEmBgRFEswgACQEmFw42JlxKGRWPOGx4os7w6F6hjkUFoxIHK79MRAF2tYGTFFw4VRw6RVgmKrkwS7AwcUxUwuEGgVYBJZZJCk5dTB4TlRjYWRhUPCbicAOHU4egkecHRVdJFf+JDCpOjJ/UT8zErpRF0YVjokSDwKKOSSocDUJKDJ1CLB4N2INAUonFo8eBZ5KLpxCLg6AgA1Mnk4oH9iBg52VSdpNj7pdc0vFxQUUhg6NJpeAS7C4YYAAAoMwpCg=='),
'insignia':('eJxjYBiugCOBgQnGdvgI5DMIMDAUAAkODKVMCgyMMLaCSwMDC4MMA0g1FsC48IjDhifqDA+PRhR8UHLnk2vhSing2PCkMskCQ23gJAUXTjWHE0JKKR2Caj4TVViFUlhcmlw6mTCUCrQKKPEAlUsKKrnwC4loTGJxU2JSclRyacb0l1OHoJHnB7uUjvlKLJpcIp7Mj+UZBWUmKvk0oCtlUXThmCjRIKDk4iHIJNLKpcwo2MHQ0egxUcUBIwgklVg8ehJ4BJXUOBqlUk4KNrCqMbg4LPGYpIIRBOy8TMpucszHJgo+PvBTxqLiQPPEB0XqE594XMIaZMgAai/2sEUFChBKggilUOMwYwAABik6/Q==','eJxjYBiugEOBgQnGdvgI5DMIMDAUAAkODKVMCgyMMLaCSwMDCwMPA0g1FsCoeMRhwxN1hodHIwo+KLnzybVwqRRwbHhSmWSBoTZQSMGFU8WhQ0jJpUNAzWeiCouQC4tLk0snE4ZSgVYBJZZJQOWCSi78QiIakxjclJiUHJVcGjH95dQhaOT5wS6lY74SiyaXiCfzY3lGQZmJSj4N6EpZFF04Jko0CCi5eAgyibRyKTMKdjB0NHpMVHHACAJJJRaPHgcOQSUVjkaplJOCDawqDC4OSzwmqWAEATsvk7KbHPOxiYKPHT7KWGQcaBJ8UKQ+8YnHJaxBhgyg9mIPW1SgAPUuEUqhADMGALHeN2o='),
'shot':('eJxjYBh4INDAwN7A4KDA0MDPIMfA4IBHKYcDAwsDg4IAgwMLkGBQwKOURbmNibFj4mm2SiYGAa6CDwdwK2USYmhkUPFk8ZjQyMLBwtIhgFspIyeLgyGXSpOKBkMTSxGTSwceF7QUP2BqFbIUEmFwLOLkVKrBo9SJlYHRqZOpk4tBgZGlYyI+fykAvcPk0ujCySHQ4OTi0YBHLR+fDDublLuSRAowYBUXO0/AY+ywBAAOwxyc','eJzdzzEOgjAYBeDX+ouFGGiIA3GqyODq6FaxiXoPD0BwMnEoRA2MnMGLuHsJjyIXoKuJb3jTN7wH/D7SYmShFWyEENAOKjQIUBKa+oJyUFo+OGu6t3fhkEFRvIYpj1GBjqRlRYJIyGHKfMI6yOpshZpKbqxjwe38wT3exDNsS99Prw6aj8HylrcBFKOmc/1SvC9TGV9Im5uDdVgvTCbefJ8mpwjTxXPn+PWf+QKqaBnm'),
'target275':('eJxjYKApKGQzYAFSBQyMKiAui4dhgwKQYmBgVADxHR1FCh+pJzh0PPeUAXKZuLgWeExUaWLxWOQhAOQLBHjKuXSqCC+qFXJvAPKbmjyFVDwVWoU4JrmAlKsIeExU8mTSmOAyCWQcn0KTTccnDz6bKpV+yp0OAI3DGPU=','eJxjYKApKGQxYAFSBQyMKiAui4dhgwKQYmBgVADxHR1ZCpNUFRw6nnrKALlMXFwLPCaqNLF4LPIQAPIFAjz5XDpVBBfVCjk3APlNTZ5CKp4KrUIck1xAylUEPCYqeTJpTHCZBDKOT6HJpOOSB59JkUov5U4HAPQiF88='),
'target281':('eJxjYKApKGQzYAFSBQyMKiAui4dhgwKQYmBgVADxHR1DCh+pJzh0PPeUAXKZuLgWeExUaWLxWOQhAOQLBHjKuXSqCC+qFXJvAPKbmjyFVDwVWoU4JrmAlKsIeExU8mTSmOAyCWQcn0KTTccnDz6bKpV+yp0OALRDGTU=','eJxjYKApKGQxYAFSBQyMKiAui4dhgwKQYmBgVADxHR1ZCpNUFRw6nnrKALlMXFwLPCaqNLF4LPIQAPIFAjz5XDpVBBfVCjk3APkNTZ5CKp4KrUIck1xAylUEPCYqeTJpTHCZBDKOT6HJpOOSB59JkUov5U4HAPNIF80='),
}

def masks(key,shape=(17,345)):
    return tuple(np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(x)),np.uint8),
                  count=shape[0]*shape[1]).reshape(shape).astype(bool) for x in FIXTURES[key])

class FinalEvidenceTests(unittest.TestCase):
    def test_exact_reward_witnesses_and_mutations(self):
        for key,kind,expected,thresholds in (
            ('xp','xp','You have acquired 1622 XP and 82 SP.',(235,245)),
            ('adena','adena','You have obtained 387 Adena.',(180,195)),
            ('insignia','adena','You have earned Bloody Axe Insignia.',(180,195)),
            ('shot','shot','Use Soulshot: D Grade.',(230,250))):
            with self.subTest(key=key):
                low,high=masks(key)
                dummy=np.zeros((17,345,3),np.uint8)
                self.assertEqual(recognise(dummy,kind,_mask_for=dict(zip(thresholds,(low,high))).__getitem__),expected)
                high[8,100]=not high[8,100]
                self.assertIsNone(recognise(dummy,kind,_mask_for=dict(zip(thresholds,(low,high))).__getitem__))

    def test_grouped_xp_exact_punctuation_and_digits(self):
        for mask in masks('xp'):
            word=mask[4:16,133:162].copy()
            table={signature(word[:9,a:b]):{label} for label,a,b in
                   [('1',0,3),('6',10,16),('2',17,22),('2',24,29)]}
            self.assertEqual(grouped_number(word,table),1622)
            bad=word.copy();bad[11,6]=True
            self.assertIsNone(grouped_number(bad,table))
            bad=word.copy();bad[9:,6]=False
            self.assertIsNone(grouped_number(bad,table))

    def test_target_temporal_controls_and_empty(self):
        for key in ('target275','target281'):
            lo,hi=masks(key,(18,125))
            gray=np.zeros((18,125),np.uint8)
            gray[lo]=160;gray[hi]=190
            rgb=np.repeat(gray[:,:,None],3,axis=2)
            self.assertEqual(candidate(rgb)[0],'Ol Mahum Guerilla')
        self.assertIsNone(candidate(np.zeros((18,125,3),np.uint8))[0])

if __name__=='__main__':unittest.main()
