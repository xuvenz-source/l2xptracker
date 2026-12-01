"""Six original 0.63.21 yellow loot captures; exact native glyph replay."""
import base64
import zlib
import unittest
import numpy as np
from unittest.mock import patch
from shared_item import item_candidate,corroborated_apostrophe
from chat_style import CUSTOM_COLOURS
from tracker import configured_ocr_rows,parse

FIXTURES=[
  [
    1,
    "Werewolf's Fang",
    "eJxjYBiugCOBgQnGduQ4ACRZfjDUYFXKpMDACGMr+DiARFwYFLAqZVz4xGHDE3WGh8cjCj6oK/cVKVVWWQhYfPiARW3gJAUXTjWHE0JKKSeEJqukTEqZqMDB5HICi1KDVgElHqBySUElF05PIaVQRQ8B9sNKLtj85dQhaOT5wS6lY74Sm8ZPea0JS9iZeCYqYVHKoujCMVGiQUDJxUOQscehQ/ZEEIMji8dEbEEguYzFsyeBR1BJjaPhmIEbi5sng0JTiscELEHA3s+kfEyO+fhEwccHkvkVHyk+aXzg8EkZm79wAAXilRoQr7SAeKUUAQAtoDw5",
    "eJxjYBiugCOBgQnGduRoAJIsFQw1WJUyKTAwwtgKLg4gERcGBaxKGRcecdjwRJ3h4dGIgg/qyl1FSoVVFgIWGz5gURs4ScGFU83hhJBSSofQZJWUSSkTFTiYXE5gUSrQKqDEA1QuKajkwukopBSq6CHAfljJBZu/nDoEjTw/2KV0zFdi0vgprzVhCTsTz0QlLEpZFF04Jko0CCi5eAgytjh0iJ4IYnBk8ZiILQgk1Vg8ehJ4BJVUOBqOGbixuHkyKDSpeEzAEgTsvUzKbnLMxyYKPj6QzK/4SPFJ4wOHT8rY/IUDKBCv1IB4pQXEK6UIAABfyDlB"
  ],
  [
    2,
    "Orc Amulet",
    "eJxjYBiugCOBgQnGdrABYgaGBgXsSpkUGBhhbAVFBoYCoGoB7EoZFz5x2PBEneHh0YiCDwpXPmhsFlSeh8MFgZMUXDjVHE4IKaWcENA4IOLiMVkFh1KDVgElHqBySUElFw4RB0ElFU8hXP5y6hA08vxgl9IxX4mFS4F/opDKTxxKWRRdOCZKNAgouXgIMvEKsHh0Cjk0YFfKJKnG4tGTwCOopMbR0NLDIuIy08AFRxCw9zIpH5NjPj5R8PEBG+dDXEo2/VI4XDAsAQDliC1S",
    "eJxjYBiugCOBgQnGdrABYgaGBgXsSpkUGBhhbAVFBoYCoGoB7EoZFx5x2PBEneHh0YiCDwohDzQ2CyrPw+GCwEkKLpxqDieElFI6BDQOiLh4TFbBoVSgVUCJBahcUlDJhUPEQVBJxVMIl7+cOgSNPD/YpXTMV2LhUuCfKKTyE4dSFkUXjokSDQJKLh6CTKwCLB6dQg4N2JUySSqxePQkcABt5mho6WEQcek0cMERBOy8TMpucszHJgo+PmDj3MSlZNIvhcMFwxIAAGZOKss="
  ],
  [
    4,
    "Orc's Necklace",
    "eJxjYBiugCOBgQnGdrBhEGA4wsAigF0pkwIDI4ytoMjAwZDEwMSBXSnjwicOH5+oMzw8WlHwQeHKlwJNGVuVgs8N2NQWzlJw4VRzOCGklHJCQOOQg8hMg00shxWwKTVoFVDimaTgIimo5MIh4qDA6TGhkM0Rq3M5nDoE7Tw/2KV0zFdi4VLgY1l+wmKmwg9sSlkUXTgmSjQIKLl4CDLxCjA0GbGIeExwwBoEkstYPHsSeASV1DgaWnoYHCWbOVXOGGBTy8jez6R8TI75+ETBxwdsnA8f6Kn4Evj4PFZ/DUsAAMxgOG4=",
    "eJxjYBiugCOBgQnGdrBhEGA4wsAigF0pkwIDI4ytoMjAwZDEwMSBXSnjwicOG56oMzw8GlHwQeHKkwJNGUuVgscN2NQGTlJw4VRzOCGklNIhoHHIQWSmwSKWwwrYlAq0CijxAJVLCiq5cIg4KHB6TChkcsTqXA6nDkEjzw92KR3zlVi4FPhYlp+wmKnwA5tSFkUXjokSDQJKLh6CTLwCDE1GLCIeExywBoGkGotHTwKPoJIaR0NLD4OjZDOnio8BNrWM7L1MysfkmI9NFHx8wMa5+UBPxZPAxf1Y/TUsAQC3/TVt"
  ],
  [
    6,
    "Orc's Necklace",
    "eJxjYBiugCOBgQnGdrBhEGA4wsAigF0pkwIDI4ytoMjAwZDEwMSBXSnjwiMOG56oMzw8GlHwQeHKkwJNGVuVgscN2NQGTlJw4VRzOCGklHJCQOOQg8hMg00shxWwKRVoFVDiASqXFFRy4RBxUOD0mFDI5ojVuRxOHYJGnh/sUjrmK7FwKfCxLD9hMVPhBzalLIouHBMlGgSUXDwEmXgFGJqMWEQ8JjhgDQJJNRaPngQeYSU1joaWHgZHyWZOFR8DbGoZ2XuZlN3kmI9PFHx8wMb58IGeii+Bi/ux+mtYAgDmFjV4",
    "eJxjYBiugEOBgQnGdrBhEGA4wsAigF0pkwIDI4ytoMjAwZDEwMSBXSmj4hGHDU/UGR4ejSj4oCDypEBTxlKl4HEDNrWBkxRcOFUcTggpuXQIaBxyEJlosIjlkAI2pQKtAkosIOWCSi4cIg4KnB4TCpkcsTqXw6lD0Mjzg11Kx3wlFi4FPpblJyxmKvzAppRF0YVjokSDgJKLhyATowBDkxGLiMcEB6xBIKnE4tGTwCGopMLR0NLD4CjJzKnio4BNLSM7L5OymxzzsYmCjw/YODcfaKl4Eri4H6u/hiUAADPhMdw="
  ],
  [
    9,
    "Werewolf's Fang",
    "eJxjYBiugCOBgQnGduQ4ACRZfjDUYFXKpMDACGMruDiARFwYFLAqZVz4xOHDE3WGx8crCj6oK/cVqVVWWQhUfPiARW3gLAUXTjWHE0JKKSeEJqukTkqbqMDB5HICi1KDVgElnkkKLpKCSi6ckUJKsYoeAuyHlVyw+cupQ9DK84NdTcd8JSaNn/JaE5awM/FMVMKilEXRhWOiRIOAkouHIGOPQ4fsiSAGRxaPidiCQHIZi2dPAo+wkhpHwzEDNx63TAaFphTPCViCgL2fSfmYHPP5iYKPDyTzKz5SfNL4wOGTMjZ/4QAKxCs1IF5pAfFKKQIA/uc9SQ==",
    "eJxjYBiugCOBgQnGduQ4ACRZKhhqsCplUmBghLEVXBxAIi4MCliVMi584rDhiTrDw6MRBR/UlbuKlCqrLAQsNnzAojZwkoILp5rDCSGllBNCk1VSJqVMVOBgcjmBRalAq4ASD1C5pKCSC6enkFKooocA+2ElF2z+cuoQNPL8YJfSMV+JSeOnvNaEJexMPBOVsChlUXThmCjRIKDk4iHI2OLQIXsiiMGRxWMitiCQVGPx7EngEVZS42g4ZuDG4ubJoNCU4jEBSxCw9zMpH5NjPj5R8PGBZH7FR4pPGh84fFLG5i8cQIF4pQbEKy0gXilFAACZWTrB"
  ],
  [
    11,
    "Orc's Necklace",
    "eJxjYBiugCOBgQnGdrBhEGA4wsAigF0pkwIDI4ytoMjAwZDEwMSBXSnjxicOH5+oMzw8XlHwQeHOlwpNGVuVD58bsKkNnKXgwqnmcEJIKeWEgMYhB5GZBptYDitgU2rQKqDEM0nBRVJQyYVDxEGB02NCIZsjVudyOHUIWnl+sKvpmK/EwqXAx7L8hMVchR/YlLIounBMlGgQUHLxEGTiFWBsKmIR8ZjggDUIJJexePYk8AgrqXE2tPSwOEo2c6qcMcCmlpG9n0n5mBzz8YmCjw/YOB8+0FPx5eLj81j9NSwBAMDJOdA=",
    "eJxjYBiugCOBgQnGdrBhEGA4wsAigF0pkwIDI4ytoMjAwZDEwMSBXSnjwicOG56oMzw8GlHwQeHKlwJNGVuVgscN2NQGTlJw4VRzOCGklHJCQOOQg8hMg0UshxWwKRVoFVDiASqXFFRy4RBxUOD0mFDI5ojVuRxOHYJGnh/sUjrmK7FwKfCxLD9hMVPhBzalLIouHBMlGgSUXDwEmVgFGJqKWEQ8JjhgDQJJNRbPngQeQSU1joaWHgZHyWZOFR8DbGoZ2fuZlI/JMR+bKPj4gI1z84Geii+Bj89j9dewBAAnyTaQ"
  ]
]
READS={int(k):v for k,v in {
  "1": [
    "You have earned Werewolf's Fang.",
    "You have earned Werewolfs Fang,",
    "You have earned Werewolf's Fang."
  ],
  "2": [
    "You haye earned Cre Amulet,",
    "You have earned Ore Amulet.",
    "You have earned Cre Amulet,"
  ],
  "4": [
    "You have earned Crc's Necklace,",
    "You have earned Ore's Necklace,",
    "You haye earned Cre's Hecklace,"
  ],
  "6": [
    "You haye earned Cre's Necklace,",
    "You heave earned Cre's Necklace,",
    "You have eamed Crc's Hecklace,"
  ],
  "9": [
    "You have earned Werewolf's Fang.",
    "You have earned Werewolfs Fang,",
    "You have earned Werewolf's Fang,"
  ],
  "11": [
    "You haye earned Crc's Necklace.",
    "You have earned Ore's Necklace,",
    "You haye earned Crc's Necklace,"
  ]
}.items()}

def rows():
    for index,name,lo,hi in FIXTURES:
        row=np.zeros((19,345,3),np.uint8)
        for threshold,bits in ((180,lo),(255,hi)):
            mask=np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(bits)),np.uint8),count=19*345).reshape(19,345).astype(bool)
            row[mask]=(threshold,threshold,0)
        yield index,name,row

class PossessiveLootTests(unittest.TestCase):
    def test_all_six_original_native_rows(self):
        for index,name,row in rows():
            with self.subTest(index=index):
                line='You have earned '+name+'.'
                self.assertEqual(item_candidate(row,'adena'),(line,('implicit',('You',name,1))))
                self.assertIsNone(item_candidate(row[:,30:],'adena'))
                damaged=row.copy();damaged[-1,100]=(255,255,0)
                self.assertIsNone(item_candidate(damaged,'adena'))
                with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=READS[index]) as ocr:
                    out=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(ocr.call_count,3)
                if index in (1,9):
                    self.assertEqual(out,[('template_line',line)])
                    self.assertEqual(parse(line),('item','You',name,1,0))
                else:
                    self.assertEqual(out[0][0],'uncertain:item')
                    self.assertIn('native pixel candidate: '+line,out[0][1])

    def test_apostrophe_recovery_rejects_other_changes(self):
        _,name,row=next(rows())
        candidate=item_candidate(row,'adena')
        line=candidate[0];missing=line.replace("'","")
        self.assertEqual(corroborated_apostrophe(candidate,[line,missing,line]),line)
        for bad in ('Other has earned Werewolfs Fang.','You have earned 2 Werewolfs Fang.',
                    'You have earned Werewolfs Claw.','You have obtained Werewolfs Fang.',
                    'You have earned Werewolfs Fang x2.','You have earned Werewolfs Fang 2.',''):
            self.assertIsNone(corroborated_apostrophe(candidate,[line,missing,bad]))
        self.assertIsNone(corroborated_apostrophe(candidate,[missing]*3))
        self.assertIsNone(corroborated_apostrophe(candidate,[line]*3))
        explicit=("You have earned 2 Werewolf's Fang.",('explicit',('You',name,2)))
        self.assertIsNone(corroborated_apostrophe(explicit,[line,missing,line]))
        other=("Other has earned Werewolf's Fang.",('implicit',('Other',name,1)))
        self.assertIsNone(corroborated_apostrophe(other,[line,missing,line]))
