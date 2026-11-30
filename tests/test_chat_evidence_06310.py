"""Visually labelled v0.63.10 reward masks; no background or player details."""
import base64,json,zlib,unittest
from unittest.mock import patch
import numpy as np
from small_reward import recognise
from chat_native import recognise_small_shot
from tracker import configured_ocr_rows
from chat_style import CUSTOM_COLOURS,row_group

DATA='eNrtVsty2zAM/BefdQBAWAS/xZODQsvTU9uZ9tDP74KUZDuJXdlR0iQjz0TRAwDBXWDB3Y6bza9vP35vmt1OG9EmNRy2zcaU8OOMixDjiudWxldkeGf1pnyTept1fAUXYc7Bb7Kq9VsLIRu8Wg+oPfdsKorv8FVLQmYseEp44QH9aqYmMDfbsijjOxaAF4x7dS9GwD4ipS11olHwCcsnNWV81sSh95ieUsdIw/+2nl0iE4I7PHxrZbceELY1jeAp4LMocowUqadggfYSElMOyE7YKGQN2lqUzUPzT/x0SfzoFD+q+FHFj87xoyv40YgfL4EfVfyo4kdH/ALwyyN+fIIfV/zad8WPCn7dUvjlCb/2PvxoBn7tBfxswu8BCEqz6fb9927o5uBoRgKavumy0WEdGZZ0bA/cO2g1BWaaYK0G460BecckUjUhlD2sJYdEyZN7jCnrI+qydwtAzRpy5BZ+XfBteGcpOEjSGiWRVs2XzdjHlrmaAM8tggplGGCP1lHrfe4qgN2iK2GGZwACANwjJdGDOf7mPjGXoJ7pweFXzVNQVZcwD4p7x1qGTEtQJ4O0pgFmLBMyRYqeKZWgTgJSDVRTiLSHJ/Bn14YDpw7WjmYsV2VsH4E6paG6j3zQFT5cam7gI4x86A18yMSHlX0XPvTIh5bKPOVDJz5k4qNmVMGQN+fDjnxo5UMdDHTmdT66Ix868eHdEm4cfWEdfevou330tR9u9PVfcPTpXaPvBqnV89GXLkstNjh39AHOmaPPUZs5+kI/W2rpidTmy6MPtJ6MPjuR2nw++uj66JOFRp/OHn2X+DDn43z0VT7mjD5vwpmj7xV8XBl9Onf00QujDzLz5+fUKiwNwH1+LJnwl9KAPf7HAfCiEdRHrP+Cz/BKh1k++ngnFz8LI11WepuBTSrJU9EPoKnUwyAPE1FdXFJlYwjt6KdxhrpPdrmQwb74nDNIWjqoRnF98yviVLpL4OyiWH0AN3iT0efgPhR9iQwM0tGHIx1JLdmcrVNL2f1O1mEtdTkUgmOj5TbR4FML4czHz2So+Moz+UzWwF2AT3Sec8uHqqb7YuCtBEj4RWJu/r2Nz6QNswuQFipAmgqQTguQnhYgnxUgXy9AW7gA6XkBOvNPC5DuLkBeqADbz1uALobtKIbhP9fiu4khvVUtrmL4KjEMH0IMaQExJHunAtQPIYb5y4hh/L8nw88qhnEVw/VkeOfJkL7YyfDriKGtYrieDFcxXPRkyOvJ8DOK4cNfy9wMFA=='
# Preserve the original native yellow palette routing at tolerance 40.
# The two lower recognition masks alone synthesize pixels too dim for
# row_group; this third mask comes from the same two actual evidence rows.
ADENA_PALETTE='eNqVkUFOxDAMRe/SdRf+tqd1uApikQntJRB357uhqMwUqWQR2cn3t5P3Mejw8uqj2lhGzDIOIblU9hUMvR9BZll40nMBumBX6k8YaMxcTLCfGNXarEg0Qdzn0vwuE5ZvBdyaYWJdFXWXCCh3QZoWpVlk2wbu6ZQSSNwY8m4TaGRpFKjubSljnqMoNtOivrKuamTN3DbTnHQtsMUp300Z58Npqmkq3TQ2M6qyifcxCkAbTurpn1OnaQ4vN2xqjmDyTgujni+OBaVSPaOKMWl8k7nRqLoMb+Pg/2MyXWbil5nwHw5M9MAEj0z4UReZ8PaJSTlnYvWMyXTGRI5M9MAET0z8bybrLybywOTzC7hjqtE='
SHOTS={1:['Use Soulshot: Wi Grade,','Use Soulshot: Woe Grade,','Use Soulshot: Ao Grade,'],3:['Use Soulshot: No Grade,','Use Soulshet: Noe Grade,','Lise Soulshot: Ao Grade,']}

def rows():
    for i,kind,masks in json.loads(zlib.decompress(base64.b64decode(DATA))):
        row=np.zeros((16,349,3),np.uint8)
        if kind=='adena':
            masks=masks+[json.loads(zlib.decompress(base64.b64decode(ADENA_PALETTE)))[str(i)]]
        levels={'xp':(235,245),'adena':(180,195,215),'shot':(230,250,255)}[kind]
        for (y,x,h,w,bits),level in zip(masks,levels):
            mask=np.unpackbits(np.frombuffer(bytes.fromhex(bits),dtype=np.uint8),count=h*w).reshape(h,w).astype(bool)
            row[y:y+h,x:x+w][mask]=(level,0,level) if kind=='xp' else (level,level,0) if kind=='adena' else (0,170,level)
        yield i,kind,row

class ChatEvidence06310Tests(unittest.TestCase):
    def test_exact_recognition_and_damage_rejection(self):
        for i,kind,row in rows():
            reader=recognise_small_shot if kind=='shot' else lambda a:recognise(a,kind)
            expected=True if kind=='shot' else (292,11) if kind=='xp' else (133 if i==2 else 139,)
            with self.subTest(row=i):
                self.assertEqual(reader(row),expected)
                self.assertFalse(reader(row[:,26:]))
                changed=row.copy();changed[:,70:75]=0
                self.assertFalse(reader(changed))
                self.assertFalse(reader(np.zeros_like(row)))

    def test_pipeline_replays_all_eight_reviewed_rows(self):
        for i,kind,row in rows():
            expected='Use Soulshot: No Grade.' if kind=='shot' else 'You have acquired 292 XP and 11 SP.' if kind=='xp' else f'You have earned {133 if i==2 else 139} Adena.'
            with self.subTest(row=i),patch('tracker.single_ocr',side_effect=SHOTS[i] if kind=='shot' else AssertionError('verified numeric row should bypass OCR')):
                if kind=='adena':self.assertEqual(row_group(row,CUSTOM_COLOURS),('adena',))
                result=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
                self.assertEqual(len(result),1)
                self.assertIn(result[0][0],('line','template_line'))
                self.assertEqual(result[0][1],expected)

    def test_soulshet_noe_requires_verified_pixels(self):
        row=next(row for i,kind,row in rows() if i==3)
        with patch('tracker.recognise_small_shot',return_value=False),patch('tracker.single_ocr',side_effect=SHOTS[3]):
            self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=False))[0][0],'uncertain:consumable')
        with patch('tracker.single_ocr',side_effect=[SHOTS[3][0],'Use Soulshot: D Grade.',SHOTS[3][2]]):
            self.assertEqual(list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=False))[0][0],'uncertain:consumable')
