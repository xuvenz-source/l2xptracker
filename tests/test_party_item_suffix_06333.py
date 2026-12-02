"""Only the acquisition suffix masks are retained; recipient is synthetic."""
import base64,zlib,unittest
from unittest.mock import patch
import numpy as np
from party_item_suffix import recognise
from tracker import configured_ocr_rows
from chat_style import CUSTOM_COLOURS
from review import ReviewQueue,review_fields
from tracker import parse,xp_numeric_candidate

PAIRS=(
 ('Silver Nugget',12,151,(
 'eJxrYGBgZGFoYGBhnsTAwCzAwMCgCMRMHECCQ4CFgYFNAchyOtzOcHTPowiDDwpegl0cHv1ykk8cJjB4KKh0CCgAGRNEJjKxcHI0KnAEOngKsTgYqkxQUFRy6WQSFLIQWNQySf1EA5eHnYOXS6fwEyUXDkVXQRUPQQaRBoeGlk4hFQ6XDgGWJiWPBiUGTglGRkkhFQfBjosHDA+bTOQzYRdiKGISXOzWLsWABhrRBbABCQMGBgAt5ydM',
 'eJxtiDEKwjAARX9j0AgiSexQndIScG2hswSpEt3cnD2BR4gi2jrVHkGv4VYEV68gHsTO4oP3eXwHeBQOtFUBhAMIGwlrhnEKtFVT0/qEx/29jrfKemdmT/3hx5RgSudcNVH6F0K7bKfYyiwkNYkuVRhlBREy5tdDNX46YiZmmRWDT5SxcCa0FfCdcYdCapblHPvIugjdwPOGUhuRv1xSp5de2pHYEHGbH0f4Yfd7/COIgS9nhyXy')),
 ('Varnish',9,118,(
 'eJxrYGBgZGFoYGARcGBgYWJiYACygAQIM3Bw88kwi33uTDh8oOPRGncdJZYGJkdGFYdGJgWPToWODiGGVhGWiQouDIxKKk1KSu5MIgGTXH4KiKh0TDzRMZGJI9DFU4jFIVBIyWGRkgsHk6OgioMgQ4tHJ1Nnx8UDhodNJvKZMPEqqRSpAADwUh7g',
 'eJxrYGBgZGFoYGARcGBgYWJiYACygAQIM3Bw88kwi33uTDh4oOHRGncdJZYGBkdGFYdGJgWPToWODiGGVhGWiQouDIxKKk1KSm5MIgGTXH4KCKh0TOzomMjEEejiKcTiECik5LBIyYWDwVFQxUGQocWjk6mz42KD4WGTiTwmTLxKKkkqANvOHjs=')),
)
def rows():
    for name,h,w,pair in PAIRS:
        row=np.zeros((18,345,3),np.uint8)
        for encoded,t in zip(pair,(230,255)):
            mask=np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode(encoded)),np.uint8),count=h*w).reshape(h,w).astype(bool)
            row[5:5+h,74:74+w][mask]=(0,t,0)
        # Placeholder ink simulates one unknown recipient word; no real name.
        row[5:14,24:69,1]=255
        yield name,row

class PartySuffixTests(unittest.TestCase):
    def test_paired_suffix_only(self):
        for name,row in rows():
            self.assertEqual(recognise(row),name)
            moved=row.copy();moved[5:14,24:69,1]=0;moved[6:13,30:69,1]=255
            self.assertEqual(recognise(moved),name)
            self.assertIsNone(recognise(row[:,74:]))
            damaged=row.copy()
            y,x=np.argwhere(damaged[:,74:,1]==255)[0];damaged[y,x+74]=(0,230,0)
            self.assertIsNone(recognise(damaged))

    def test_conflicting_recipient_or_item_stays_in_review(self):
        name,row=next(rows())
        for reads in (['Guest has obtained Siler Nugget.']*3,
                      ['Guest has obtained Silver Nugget.','Other has obtained Silver Nugget.','Third has obtained Silver Nugget.']):
            with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=reads):
                result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
            self.assertEqual(len(result),1)
            self.assertEqual(result[0][0],'uncertain:item')
            self.assertIn('native partial words: Silver Nugget',result[0][1])
            q=ReviewQueue();r=q.add('t',result[0][1],category='item')
            self.assertEqual(review_fields(r,parse,xp_numeric_candidate)['full'],'')

    def test_valid_name_is_not_replaced(self):
        name,row=next(rows())
        line='Visitor has obtained Silver Nugget.'
        with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',return_value=line):
            self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True)),[('line',line)])

    def test_recipient_pixels_checked_only_after_exact_suffix(self):
        from party_item_suffix import recognise_details
        name,row=next(rows())
        with patch('paired_glyphs.paired_word',return_value='Guest') as decode:
            self.assertEqual(recognise_details(row),(name,'Guest'))
            lo,hi,profile=decode.call_args.args
            self.assertEqual(profile,'item')
            self.assertEqual(lo.shape,(12,45))
            np.testing.assert_array_equal(lo,hi)
            damaged=row.copy();damaged[0,100]=(0,255,0)
            self.assertIsNone(recognise_details(damaged))
            decode.assert_called_once()
        for value in (None,'You','?Guest','Guest.'):
            with patch('paired_glyphs.paired_word',return_value=value):
                self.assertEqual(recognise_details(row),(name,None))

    def test_recipient_conflict_veto_never_rewrites_ocr(self):
        name,row=next(rows())
        line='Visitor has obtained Silver Nugget.'
        with patch('party_item_suffix.recognise_details',return_value=(name,'Guest')),patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',return_value=line) as ocr:
            result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
        self.assertEqual(ocr.call_count,3)
        self.assertEqual(result[0][0],'uncertain:item')
        self.assertIn('native partial recipient: Guest',result[0][1])
        self.assertIn(line,result[0][1])
        q=ReviewQueue();r=q.add('t',result[0][1],category='item')
        self.assertEqual(review_fields(r,parse,xp_numeric_candidate)['full'],'')
        with patch('party_item_suffix.recognise_details',return_value=(name,'VISITOR')),patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',return_value=line):
            self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True)),[('line',line)])
