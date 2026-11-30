import base64,json,zlib,unittest
import numpy as np
from small_reward import recognise,library,THRESHOLDS
from tracker import check_xp_pixel_conflict
from unittest.mock import patch

# Only binary threshold masks of personal reward text, no original screenshots.
FIXTURES='eNrtmmFv2zYQhv+LP3vYHclQx/2VoB8UmkKLFU3QtFiBYf997x0p2XIUz7HXbIntD4lMkUeK4vvc8czbP1eP99+/5rL6bcW/fr3/4xfi1Xr1+6cvG5T0m/Klx9fy46HkbwVFtyl+WK/6nMuDff/29XtZrx4/9g+wcMuy5k5Q4fM9WtMFfILXv7xf7MiLFwq42PmIWJP9ysIJBlBddgp98CLCkbOEQpy99HdUuFBwqNZz8YLvrfINJ+coBEouBsrCzuECzemukBNJdnvsDhaEmWJAtyjPuM9630lmXAQ09ONzMPVqOCfXZRrUDi7wHEPPhIs0aEdzw8551hlQO0k70DtmmCTxZBhDtSo5Elm/+A7D7B2JkyQ2kGbY5wjD3HsaCE+OVjJgKrx04igVjxFt3BtcPZDWx0+XohT+N5SCdUs8V4p7mVJ4VAr+iCkl7CqFF5TimlLCjlKIx4avoJRaJQebAWf3oRRGA2cNd5QiC0rpVSnoJ/VvVyl/rZ96Kr/1VD8e5m7Ki1tzOuyqMPuX5KrO/7SFI08LBYLLHZkXq4VM8CFd+1rX9lPxWxFWr6qraSNQROFWg1jSqsDsE0F0YAWXEFKIXAwTTkUrnG/gCqBLptDYAalTk7oYSfSvJGemPSlxOoVJlTAEqdIaUeW4wSGozpyqseICA87aSB/HUMBoSnFSVBM2ajP056qYZUj1MbU1JimpYDGOCNvdNA9yY7NgIISe9bJSR4eoQpcqdKlT42Safx75UMEZ7DHJurMxJTOoY7C2TNNUZ68PtbHXtiE42Q2GjH9wyHkQe7cxsfEDXrq4vVc/e43nralTHMrVMV8yF2jiAhkXqHKB9rngX8AFZwpxx3CB9rhAx3GBnuFCmHOB/i9coC0XxLggl82FpTAkPB+GgO/rbhaFDP3nx70wxMULC0N46UVxLXI82IItY8SP9XYMLrApwE2LidvyUUFv12VEWwQJ0DbsUUQgnBDF+6w6UZBsowgmbh2pLg0EbLbNqgmXpIoGWipaNVmFsAOZcTug+wxlQlWflTgDDOvYqm5VTceQAt1qhwo0Y4xZKHv7j8oBmXcY6hPugqKfOqxPiL1IneDaITE3oNuU1n1PrT/NcAQAQtAoJoNZ0YcIvmDPgfkFKcw091ZBfg4kwnnr75oJuEgC0GEC+CcEoMMECK9JAG3ebwlA23k6hwB0NgFkS4B8JcD5oYWroUW8ZjguaSfzn2Q46LQMB731DIdcMxxXLrzTDAc9n+Ggd5ThoGuG4zXCEPYHjwRgCv4hxcHiLy8OcSxPmWELBootxPNbz3DCQSe6gejmt6J0IxuSsqHjm8i2l2EV8JHHA3TrAtEG/dWSp/U4MsC70M4JjBoKEKpd66mBue5ROQ3ki5rVnzpV1tiNQP8e1Mqyr/VouyWY4rpB0WEffUYgoDMlSqjnFdqw9edO1TRroDToviN0gjFlnW1xuMYOJ8gbXU2X568Xfe6p+vHzW+FU/cwODTT9NB/jln49tNMDu/qhsHjG4GfpZ/HkwKQfmeknL+hnM+knvnH9LPm1A9trTM7auev2+oXJO11mWXeBY1IOq4d8at6ixZkLawiV1NHsZu+C5ti2QRJPh3yiblF1NQY75gK1hurFEKephmu70MaHcLGd3mlWVZDJIu0qYj09ZDGqtPD7iAyeCk9hQVXPNljyE2JGBEBlCCZTC6P1OBAPd8M8iW+fO5njwACgQq9htAXodv5I7dZDetv05Dj/qaGBLAS2MLpyEU9ggfAYRh+dyNe3KWZbTxKBBaXL1PHzAaicuaZeNYy+uut3xQWacaHb4wIvcIEPcMGc7SlcoHO4sJfaH5MK53GBz+fCXnr/yoXTw5APfwP5OpTU'
def fixtures():
    for f in json.loads(zlib.decompress(base64.b64decode(FIXTURES))):
        shape=f['shape'];n=shape[0]*shape[1]
        lo,hi=(np.unpackbits(np.frombuffer(bytes.fromhex(f[k]),dtype=np.uint8),count=n).reshape(shape).astype(bool) for k in ('lo','hi'))
        row=np.zeros((*shape,3),np.uint8)
        channels=(0,2) if f['kind']=='xp' else (0,1)
        for c in channels:
            row[:,:,c][lo]=THRESHOLDS[f['kind']][0]
            row[:,:,c][hi]=THRESHOLDS[f['kind']][1]
        yield f,row

class SmallReplayTests(unittest.TestCase):
    def test_replay_and_reserved_abstentions(self):
        for f,row in fixtures():
            with self.subTest(source=f['source']):
                # The reserved 100 Adena fixture is visually labelled 100.
                # Its four-column final word gap now has a verified layout.
                # Other reserved abstentions remain required.
                accepted=f['accepted'] or f['source']=='2/row-13'
                self.assertEqual(recognise(row,f['kind']),tuple(f['expected']) if accepted else None)
    def test_translation_and_clipping(self):
        for f,row in fixtures():
            if f['accepted']:
                self.assertEqual(recognise(np.pad(row,((0,0),(11,7),(0,0))),f['kind']),tuple(f['expected']))
                self.assertIsNone(recognise(row[:,:-2],f['kind']))
    def test_library_digit_shapes_are_unambiguous(self):
        for words in library().values():
            owners={}
            for key,masks in words.items():
                if key.startswith('d:'):
                    for mask in masks:
                        self.assertNotIn(mask,owners)
                        owners[mask]=key
    def test_small_pixel_conflict_flags_wrong_agreement(self):
        for f,row in fixtures():
            if f['expected']==[382,19] and f['accepted']:
                with patch('tracker.strict_reward',return_value=None):
                    result=check_xp_pixel_conflict(row,('line','You have acquired 362 XP and 19 SP.'),['You have acquired 362 XP and 19 SP.']*3)
                self.assertEqual(result[0],'sp_partial')
                self.assertIn('382 XP',result[1])
