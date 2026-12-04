"""Second 0.63.30 archive: paired foreground bits only, visually annotated."""
import base64,zlib,unittest
from unittest.mock import patch
import numpy as np
from chat_style import CUSTOM_COLOURS
from tracker import configured_ocr_rows,parse
from verified_rewards_06330 import recognise

DATA='eNrtWE1PG0cYfmd2wJPWMbMLqRKEYDxZJVHVg4k4EMmtBjqiawkp2iqReiQRh/Tm5tRUOexCgLUapdi5BKlSBcmpJ37Cony0uVUoP4CoqOqRohzKrbNrG69tbEFTFFrVJ2tHLM/HPON53kUADtUPST0ATwKYALT2CBlcFhlA71LZeLr8vbF05sbT8B4byH91I3xsy8Ca9pdt9XI5S3rMy4rmFphIV7g6ZwpFJ7HtlHtJVtEV+8+Ry+pqGf3h7fVvT/vUxfYUJ7RsEQmhUL7FP7XD0uh9NDerNhieYW5OldjXOyJ/Yyt/xxzOp0ZI/0/lQbmYRJtpQ4u5zMVoTdwBLbP1iyO0GiCroT0VowWNFjejhW5ozfsI28rXaMHl+qXFX8SYRvtlDe1nGq23j5YCRkYvpPRXeTY1LgAY1EEjT/qW/sI5ZTit3s9M5jLpO5a75E0OcJeNr+8AoQtIEOkR8EiJc5l9j40HWNEPMJnQ8HhBgCNUGXO2QKlEmg7chHuXfNMeQbYpnD1GB8cy46QsCO8JJwdkyaTIomWtCQHoYURTZ9jjFldBCAFxKqAwwsTRFmoSEyynycHW2OjjQu+gsZgGApvnZS7DvTqLfTqtH9ppgbQ+OLpaUFfriuXO19UqHqQWa1KLd1CLt6uFYrXYyVMrmQQjRJoqxE9YoEWrv41KQDAE8ZNs9plc374Ir59/Udzh17Zvh5d+vC3WXz/dmHJ0LFYM7pQqXD4+RaRrVgr93Il2Pn8pyETZsqWvLOpb4szn9oRmv0amK3f7VsTFn30cnC8b2+rDJ1dXRBSf8lmPCeWYuIfJNeIE151lrfBsYIpRL6eCRwJbOV+Be840c82xMZ5dyQd8bUiI/K1d79D80gfxG6jy4xE/FfHTdjslq8pvwrQKVo1fQe+UOj8v5icPyQ9V+bkNfqA3xHKCX/OxMJbkt3l0/1a3E/xevYn4fXOc/p1u8u+ReSHpH6v7Vzukq/593PBv8cj+rXbyr8HPavCzGvz+Of9yx+pfkt+r48/f6XeZv+T50pa/pH/vKH+7b3l+/i3/vH+Pfyfw/Gzitzl34v37//evm39veX5e+4+fn22/fyf5/pLKo+j2nrin65s2CjWpwaHohl7MDF1f6sPcW/3120zPOY24Mpv2xQXHX/Xchxp70qjijNI8Q30f77d/MH5zSrtcsU/UXj+Pe0tQbV2CmkLfy7OVGRW8gA1LzARmGuLaWNyJEce1MU8vfifGvORhkRo6ACxEYK1OYBX1he34vudaNbB11YucRKYcFqzW9xnoXSgDk7a2xjEN9kIEtqkHGfNpyETlaCZTVA0WgEH3GydaYFzSUfbRFRqOj24XpobBcXHgP1/yKVeXTjFBPE7ALiCsF4zAiwhojLr6kgonc3aBCQhcRHX99WlaRgv2wy1bL4wIMFzjAdKl5hYqRgvqJqjqX4CJg7jtIMn0/1AzugHZhUhUr1qDWK0GybgGpQZTL9JA0ZMpLxya2O8wvFPbOfTC0bWCSCsIx3Naq0xNq/l9raChFaKH0mq+oRWuagVVrfCRtapXxmPSqimxqfZJj4Bi6+xkAVonPSx7N570sMSkJ+3OtU163vC22QmiydnJnB1NemZrkU3MTvqiSc+w9LqjxQKiSQ85AO1ahNapTXru7k96SH3S43ptk55uaBsxxnZ7ZjMHTHoa+3C4ZR86LfuwY2aXOcEHZxaifWh2yWyqltnf0dvtw5OW2RatqplFXTMLHTJrtGW2m1aoq1bhsWr1F0jFnmQ='
# kind, top, height, width, exact expected parser event
ARROW=('item','You','Orcish Arrowhead',1,0)
SAMPLES=(
('adena',5,9,154,('adena','You','Adena',92,0)),
('xp',5,12,201,('xp','You','XP / SP',199,6)),
('adena',5,9,199,ARROW),
('adena',4,9,199,ARROW),
('adena',5,9,199,ARROW),
('adena',5,9,199,ARROW),
('adena',5,9,199,ARROW),
('adena',5,9,199,ARROW),
('adena',5,9,153,('adena','You','Adena',83,0)),
('xp',5,12,200,('xp','You','XP / SP',290,9)),
('adena',4,9,154,('adena','You','Adena',96,0)),
('xp',5,12,200,('xp','You','XP / SP',290,9)),
)

def rows():
    raw=zlib.decompress(base64.b64decode(DATA));offset=0
    for kind,y,h,w,event in SAMPLES:
        row=np.zeros((17,345,3),np.uint8)
        for t in ((235,255) if kind=='xp' else (180,255)):
            size=(h*w+7)//8
            mask=np.unpackbits(np.frombuffer(raw[offset:offset+size],np.uint8),count=h*w).reshape(h,w).astype(bool)
            offset+=size
            row[y:y+h,23:23+w][mask]=(t,0,t) if kind=='xp' else (t,t,0)
        yield kind,event,row
    assert offset==len(raw)

class VerifiedRewards06330Tests(unittest.TestCase):
    def test_witnesses_and_live_pipeline(self):
        for i,(kind,event,row) in enumerate(rows(),1):
            with self.subTest(row=i):
                self.assertEqual(parse(recognise(row,kind)),event)
                with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=AssertionError('verified row')):
                    result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(len(result),1)
                self.assertEqual(result[0][0],'template_line')
                self.assertEqual(parse(result[0][1]),event)

    def test_damaged_or_wrong_colour_rows_abstain(self):
        for i,(kind,event,row) in enumerate(rows(),1):
            with self.subTest(row=i):
                self.assertIsNone(recognise(row[:,25:],kind))
                changed=row.copy()
                y,x=np.argwhere(changed[:,120:160,0]>0)[0];changed[y,x+120]=0
                self.assertIsNone(recognise(changed,kind))
                edge=row.copy();edge[0,100]=(255,0,255) if kind=='xp' else (255,255,0)
                self.assertIsNone(recognise(edge,kind))
                self.assertIsNone(recognise(row,'adena' if kind=='xp' else 'xp'))
                # The complete paired witness must not accept a changed
                # high threshold even if the low threshold is unchanged.
                changed=row.copy();y,x=np.argwhere(changed[:,:,0]==255)[0]
                changed[y,x]=(235,0,235) if kind=='xp' else (180,180,0)
                self.assertIsNone(recognise(changed,kind))

    def test_experimental_opt_in_still_required(self):
        kind,event,row=next(x for x in rows() if x[1]==ARROW)
        with patch('tracker.tahoma_active',return_value=False),patch('tracker.single_ocr',return_value='') as ocr:
            list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
        self.assertGreater(ocr.call_count,0)

    def test_06331_wooden_arrow_stack(self):
        # The exact paired foreground from row 01, no background or player data.
        pair=(
            'eJxrY2BQYIAAFv4+Dhcw1wHIa3DogDBAgENAhQPMZTzAwMDE4LjwicOGJ+oMD49GFHxQcBGa+Ph4nw5T1/JFKhaNbh6NAiozmRU8OicrVHSoqvnMNHJhFZRUmdDYyBHIpHBSicVxopCKg6SAl0fAIpcOQSXFUEVGJoFFLD6TavhnKqmfaBBScBVY6PJTwM7FaZXjIRZFF46JEg0CSi4eggwqDscUnTqZFFw6WkMaXDhSZggqGTYYuHTMUGLoZOxJOSnM4sgqOFGQoVOg4oKSSeIDm0xBORs+PmaJio+PTzRxKT5SkjNiwAGY4L7FACwMDTilmBgAybZCVw==',
            'eJxrYmBQYIAAFv4+DgcwF0gyNDh0QBggwCGgwgHhHmBgYGJwVDzisOGJOsPDoxEFHxRchAQPt/fpMHUtV1KxaHTzaBRQmcmk4NEppFDRoarmM9HIhVVQUmVCQyNHIJOCpxKLw0QhFQdJAS+OgEUuHYxKiqGKjEwCi1h8JtXwz1RSP9EgpOAqsNDlp4Cdi9Mqx0Msii4cEyUaBJRcPAQZVBwOKTp1Mim4dLSKNLhwpHQIKhkyAHkTlBg6GXtSTgqxOLAKThRk6BQouKBkkvjAJlNQzoaPj1mi4OHjE01cioeU5IQYcAAmuG8xAAtDA04pJgYA/IE9pA==',
        )
        row=np.zeros((17,345,3),np.uint8)
        for packed,t in zip(pair,(180,255)):
            bits=np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(packed)),np.uint8),count=12*215).reshape(12,215).astype(bool)
            row[5:17,23:238][bits]=(t,t,0)
        line='You have earned 50 Wooden Arrow.'
        self.assertEqual(recognise(row,'adena'),line)
        with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=AssertionError('verified stack')):
            self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True)),[('template_line',line)])
        self.assertEqual(parse(line),('item','You','Wooden Arrow',50,0))
        self.assertIsNone(recognise(row[:-1],'adena'))
        self.assertIsNone(recognise(row[:,25:],'adena'))
        changed=row.copy();changed[:,120:127]=0
        self.assertIsNone(recognise(changed,'adena'))
        changed=row.copy();y,x=np.argwhere(row[:,:,0]==255)[0];changed[y,x]=(180,180,0)
        self.assertIsNone(recognise(changed,'adena'))

    def test_06337_118_adena_two_mask_witness(self):
        # Actual two foreground masks from the 118/116 conflict; no background.
        pair=(
            'eJxrY2BQYACCJgYHBiZGJj5GhgYGBiUGBgGQoCMQMzK3czQecGBgkJJz4eZzKuC3fS50uL3BocVh4eNuPlZJJRaHSSk8kx08hVUcFJwdAierODRzBDIpnFRi0ViQ0imkIKDwwAVIHWjRaBRWmc8kEjjJ5acAh0CHnctPYQUnEYdOwQ5GLo1OJYcOFg4XQSWHTgHFSQkuM44xnFRxmWjgwsSiJhBo4DJToOKDkk3iA5uPszz65djP83Go9yvZNAAA7YUxyw==',
            'eJxrY2BQYACCJgYHBiZGJj5GhgYGBiUGBgGQoCMQMzK3czQccGBgkJJx4eZzKuDTfS50uL3BocVh4eNuPlZJJRaHSSk8kx08hVQcFJwZAoFUI0cgk8JJJRaNBSqdQgoCCg9YgJRDi0ajsMp8JpHASS4/BTgEOuxcfgorOIk4dAp2MHJpdCo5dLBwuAgqOXQKKE5ScOk4xnBSxWWiggsTixJDoIJLp0DBBSWTxAcWH2d59Mux9/NxqPcrmTQAABoYLuM=',
        )
        row=np.zeros((19,345,3),np.uint8)
        for packed,t in zip(pair,(180,255)):
            bits=np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(packed)),np.uint8),count=9*169).reshape(9,169).astype(bool)
            row[5:14,23:192][bits]=(t,t,0)
        line='You have obtained 118 Adena.'
        self.assertEqual(recognise(row,'adena'),line)
        with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=AssertionError('verified reward')):
            result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
        self.assertEqual(len(result),1)
        self.assertEqual(result[0][0],'template_line')
        self.assertEqual(parse(result[0][1]),('adena','You','Adena',118,0))
        self.assertIsNone(recognise(row[:,24:],'adena'))
        self.assertIsNone(recognise(row,'xp'))
        changed=row.copy();y,x=np.argwhere(row[:,:,0]==255)[0];changed[y,x]=(180,180,0)
        self.assertIsNone(recognise(changed,'adena'))
        changed=row.copy();changed[0,100]=(255,255,0)
        self.assertIsNone(recognise(changed,'adena'))

    def test_low_witness_gate_skips_second_threshold_only_for_impossible_matches(self):
        from verified_rewards_06330 import LOW_WITNESSES,PAIRS
        from chat_native import colour_mask
        self.assertEqual(LOW_WITNESSES,frozenset(key[:4] for key in PAIRS))
        for kind,event,row in rows():
            with self.subTest(kind=kind,event=event):
                # Flip an interior foreground pixel at both thresholds.
                altered=row.copy()
                y,x=np.argwhere(altered[:,:,0]==255)[len(np.argwhere(altered[:,:,0]==255))//2]
                altered[y,x]=0
                with patch('verified_rewards_06330.colour_mask',wraps=colour_mask) as masks:
                    self.assertIsNone(recognise(altered,kind))
                    self.assertEqual(masks.call_count,1)
                # Changing only high-threshold membership still requires
                # the second exact witness, and must remain rejected.
                altered=row.copy()
                altered[y,x]=(235,0,235) if kind=='xp' else (180,180,0)
                with patch('verified_rewards_06330.colour_mask',wraps=colour_mask) as masks:
                    self.assertIsNone(recognise(altered,kind))
                    self.assertEqual(masks.call_count,2)
                with patch('verified_rewards_06330.colour_mask',wraps=colour_mask) as masks:
                    self.assertEqual(parse(recognise(row,kind)),event)
                    self.assertEqual(masks.call_count,2)
