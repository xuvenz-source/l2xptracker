"""0.63.57 03:05 UTC: original foreground only, no screenshot backgrounds."""
import base64,zlib,unittest
import numpy as np
from glyph_core import unpack_mask
from verified_rewards_06330 import recognise
from small_reward import recognise as small,adena_word_layouts
from xp_exact17 import recognise_fallback
from observed_numeric_pairs import decode_field,coverage_summary

FIXTURES={
    1:(14, 3, 14, 23, 229, 'eNplj0tKA0EURW+9KrCSgXndCAZppFLWAhLIQGcvoQadmVmCO9C5g2o/0IEI6eAO3IBbELMAl5AluARbUQLmDC9cDicBDj9YkH4oUAAKA1y8MZDwi82GtRfAqCUZ6IzeV0t9fxqfr7Zx6uZ8/vrZZZt1KdoKVqGTi6TKqI3kTkpxkR/ZmzXMXZixbzXEKBsaYITpkdSrXlrbJtzWGdfFdcfH3gbHys4piDOljw25bw3igtvjpWk1TR8ZFrnYSlkKKg9iBRMefvgxtuPRy+zgRB/2wbp8wlm6MX8lu6b/0N7yBSLvK4g=', 'eNplj0tKA0EURW990JcQkldNBkEyqJS1gAQy0NlLqEFnZnbgEuLcQUVb6IBCOrgDN+ASFF2AS3ApRlEEPcMLl8PJgMcXBG2qIYaAwginzwxkfENuXAcBrLrVFsbpl23HXHfT/fl7mvslnzyu2kyujURrkEKrEMkKqKTwUopPfMPB7mCv4oKDqjqaUTZ6hAnmfam3vbyjJl7Wjuv+qhVS7xWHipY6irdlSI32nxqkDe+PZ3avaQZw2BRCa0U6qiIKCWY8fgtTPE0nD4uDI9MdgE15h+N8YX9Kfpv+ov8tH4DQKWM='),
    4:(16, 4, 16, 23, 234, 'eNprY2BQYIAAFn4BBoYGRgYGdgYg0cDRwMAClWFoFGJgEGAoYGBwAPEYFz5x2PBEneHh0YiCD0rufHItXGkFHBueVCZZiKR0CDJ5TjBi6ZhpxOI5Wc2T0WUmo6DCTCWHRo5AJoWTSiyOE4VUHD4qOnUquCQpKKkIqXgYKHIpuJxUP/BzklJNh8ASjUAV/p4aFpcil04jFkUXjokSDQJKLh6CTCKtXMqMgh0MHY0eE1Uc2jwbhZQlmFk8OpsU3GYauSQ4ejYICmgKqXQKVFxQMkl8YJMpKGfDP/Hw8R4Oy3nsSpVyLr0wn8IAI5R2YMAAUKUSmDI8EIoPiAE8MjzL', 'eNprYmBQYIAAFn4BBoYGRgYGdgYg0cDRwMAClWFoFGJgEGAwYGBwAPEYFY84bHiizvDwaETBByV3PrkWLpUCjg1PKpMsRFI6BJk8BZRYOiYqsXBOVvFkdJnIKKgwUcmhkSOQScFTicVhopCKw0dFp04FliQFJRUhFQ8BRS4Fl5PqB35OUqrpEFiiEajC31PD4lLk0mnEoujCMVGiQUDJxUOQSaSVS5lRsIOho9FjoopDm0ejkLIAE4tHJ5OC20wjlwRGTwZBAU0hlU6BggtKJokPbDIF5Wz4BQ+393BoyrErVcq59MJ8CgOMUNqBAQMoMBAAfEAMAGsHNwQ='),
    7:(16, 4, 16, 23, 234, 'eNprY2BQYIAAFn4BBoYGRgYGdgYg0cDRwMAClWFoFGJgEGAoYGBwAPEYFx5x2PBEneHh0YiCD0rufHItXCkFHBueVCZZiKR0CDJ5TjBi6ZipxOI5WcWT0WUmo6DCTCWHRo5AJoWTSiyOE4VUHD4qOnUquCQpKKkIqXgYKHIpuJxUP/BzklJNh8ASjUAV/p4aFpcil04jFkUXjokSDQJKLh6CTCKtXMqMgh0MHY0eE1Uc2jwahZQlmFk8OpsU3GYauSQwejYICmgKqXQKFFxQMkl8YJMpKGfDP/Fxew+H5Tx2pUo5l16YT2GAEUo7MGAAqFIJTBlooPABMQDdRjwm', 'eNprYmBQYIAAFn4BBoYGRgYGdgYg0cDRwMAClWFoFGJgEGAwYGBwAPEYFY84bHiizvDwaETBByV3PrkWLpUCjg1PKpMsRFI6BJk8BZRYOiYqsXBOVvFkZJnIKKgwUcmhkSOQScFTicVhopCKw0dFp04FliQFJRUhFQ8BRS4Fl5PqB35OUqrpEFiiEajC31PD4lLk0mnEoujCMVGiQUDJxUOQSaSVS5lRsIOho9FjoopDm0ejkLIAE4tHJ5OC20wjlwRGTwZBAU0hlU6BggtKJokPbDIF5Uz4BQ+39XAoyrErVcq59MJ8CgOMUNqBAQMoMBAAfEAMAC30NrM='),
    9:(16, 4, 13, 23, 192, 'eNprY2BQYACCJgYHBiZGdjtGhgYGBiUGBgGQoCMQMzK3BDAecGBgkJJz4eZzKuC3fS50uL3BSYNh4eN+PlZJJRaHSSk8kx08hdUcFJc3BE5WcWjkCGRSOKnEorEgpVNIQaAgwQVIHWjRaBRWmc8kEjjJ5acAh4uAnctP4QVOIg6dgh2MXBqdSg4dLEocgkoOnQKKkxJcOo4xnFRxmWjgwiTMIxBo4DJToOKCkkniA5uPszz65djbbTjU+5VsGgDYZTFh', 'eNprYmBQYACCJgYHBiZGdjtGhgYGBiUGBgGQoCMQMzK3BDAecGBgEJJx4eZzKuDTfS50uL3BSYNh4eNuPlZJJRaHSS48kx08hVQcFJc3BE5WcWjkCGRS8FRi0Vig0imkIFCQwAKkDrRoNAqrzGcSCZzk8lOAw0XAzuWnsIKTiEOnYAcjl0ankkMHixKHoJJDp4DiJAWXjiMMJ1VcJiq4MAlyMAQauHQKFFxQMkl8YPFxlke/HHu7BYd6v5JNAwAgAC8T'),
    12:(17, 4, 16, 23, 234, 'eNprY2BQYIAAFn4BBoYGRgYGdgYg0cDRwMAClWFoFGJgEGAoYGBwAPEYFz5x+PBEneHh0YiCD0ru/XItXGkFHBueVCZZiKR0CDJ5TjBi6ZhpxOI5W82T0WUmo6DCTCWHZo5AJoWTSiyOE4VUHD4qOnUquCQpKKkIqXgYKHIpuJxUP/BzklJNh+ASjUAV/p4aFpcil04jFkUXjokSDQJKLh6CTCKtXMqMgh0MHY0eE1Uc2jIbhZQlmFk8OpsU3GZucklw9GwQFNAUUpkpUPFBySbxgU2loJwN/8THx3s4LOexK1XKufTDfAoDjFDagQEDQJVKYMrwQCg+IAYAeVI+oQ==', 'eNprYmBQYIAAFn4BBoYGRgYGdgYg0cDRwMAClWFoFGJgEGAwYGBwAPEYFY84bHiizvDwaETBByV3PrkWrpQCjg1PKpMsRFI6BJk8JxixdMxUYvGcrOLJ6DKTUVBhopJDI0cgk4KnEovjRCEVh4+KTp0KLkkKSipCKh4GilwKLifVD/ycpFTTIbBEI1CFv6eGxaXIpdOIRdGFY6JEg4CSi4cgk0grlzKjYAdDR6PHRBWHNo9GIWUJZhaPziYFt5lGLgmMng2CAppCKp0CFReUTBIf2GQKytnwT3zc3sOhKceuVCnn0gvzKQwwQmkHBgwAVSqBKQMNFD4gBgC4UzqS'),
    14:(17, 4, 16, 23, 241, 'eNptj7FKA0EURe+8fZIJyPJ2GyWFTIb5AAMpUr7AgEnpJ9j5ERazirgLFq5YWgj+yIIIln7C6i/YWLpGUplTXc57xb0JcNhgQQaHHx36IeeL7LH4dVtSJ2yL4ZV4SYysoJe72+zqKD6c9QJDVFevN5VoJU9Ba0EStIEtU6fp043FOXFRrsXzPfgyrMUbJKeSKNa5zYSn0Tb4HrumPHlLOgXyBbeeFQfGnlJQxysfW3JiFVRTWFWCPWjQpkhGbBtQ89DTlGhKp8BSjt/9HP189rweTbI0++qRJvF8/2Ikul212UfYxZ9NO2//7Q+RqTHP', 'eNptj7FKA1EQRe+bHZMXCGF2K0khL8t+gIEUKSfywKT0Dyz9CItZg7DbuWJpIfgjCyJY+gnrN9hYuiakMqe6nJniXgMCdniQw+lXi67Pk2XynP65A9YK+7R/JV4RI0np7WGcbM/i03UncERV+b4tRUt5Ya0EJmgK9kyt2kUYSYCEKPeS8yP4rthI7mBBxShWA58Iz6Kv8TMKdXb5YToDJktuclYMnb+iQgOv89hQEK+giop1KTiBstapOfFNgYr7ni5DnQUFVnL+mS/QLuavm8E0sfl3B5vGm/HtUPSwarePcIy9taO3//YXEH8wEQ=='),
    26:(16, 3, 12, 23, 193, 'eNprY2BQYACCJgYHBiYGf0aGBgcGBkEGBg6QoEIDkGgwUDhQIMDAwNYuyHR4whzm7sojGx4+EOEIELEpTDywWMWhQ8incVIGp1JKByePCqugkQuHQKuAEs8kBacuNo+JSiyOE5lUPCaysSi6cMxU+SGwqGeS+onGH+oPfgo/8WnkCGRScVNg0Vik0smkwMIhoOTSKKTgrHKgU7CHcZJHp1JCByMbi0CggUunQMEFJZPEBxYfZ3n0ywFdyiJ8fKKUAwDDPTSL', 'eNprYmBQYACCJgYHBiYGd0aGBgcGBkEGBg6QoEIDkGgwUDhQIMDAwNIuyHR4whzm7sojGx4+EOEIELEpTDywWMWhQ8ijcZIGp1JKByePCqugkguHQKuAEsskBacuJo+JSiwOExlUPCYysSi6cMxU+SGwqGeS+onGH+oPfgo/8WnkCGRScVNg0Vik0smkwMIhoOTSKKTgrOLQKdjBOMmjUymhg5GFhSFQwaVToOCCkkniA4uPszz6pRj8GVmE3SdKOQAAcMwy7A=='),
}

def fixture(i):
    h,y,e,x,b,*encoded=FIXTURES[i]
    masks=[]
    for value in encoded:
        m=np.zeros((h,345),bool)
        m[y:e,x:b]=unpack_mask(zlib.decompress(base64.b64decode(value)),e-y,b-x)
        masks.append(m)
    return np.zeros((h,345,3),np.uint8),masks

def reader(kind,masks):
    return dict(zip((235,245) if kind=='xp' else (180,195),masks)).__getitem__

class LatestEvidenceTests(unittest.TestCase):
    def test_exact_new_witnesses_and_mutations(self):
        for i,kind,expected in ((1,'xp','You have acquired 818 XP and 41 SP.'),
                *((i,'adena','You have earned Bloody Axe Insignia.') for i in (4,7,12))):
            with self.subTest(i=i):
                row,ms=fixture(i)
                self.assertEqual(recognise(row,kind,_mask_for=reader(kind,ms)),expected)
                ms[1][8,100]=not ms[1][8,100]
                self.assertIsNone(recognise(row,kind,_mask_for=reader(kind,ms)))

    def test_cropped_xp_does_not_generalize(self):
        row,ms=fixture(1)
        ms=[np.pad(m,((0,1),(0,0))) for m in ms]
        # An 11-row exact witness is valid only at its reviewed 14px edge.
        self.assertIsNone(recognise(np.zeros((15,345,3),np.uint8),'xp',_mask_for=reader('xp',ms)))

    def test_wrong_sp_now_correct_without_full_message_witness(self):
        row,ms=fixture(14)
        self.assertEqual(recognise_fallback(row,_mask_for=reader('xp',ms))[0],(1622,82))

    def test_exact_185_context_words(self):
        row,ms=fixture(9)
        self.assertEqual(small(row,'adena',_mask_for=reader('adena',ms)),(185,))
        ms[1][8,100]=not ms[1][8,100]
        # The mutation may pass an existing paired-word tolerance; the
        # strict independent word path itself must abstain.
        from small_reward import recognise_small_adena_mask
        self.assertIsNone(recognise_small_adena_mask(ms[1],195))

    def test_new_coverage_and_reserved_numeric_capture(self):
        info=next(x for x in coverage_summary()['profiles'] if x['field']=='adena' and x['mode']=='expanded_06357')
        self.assertEqual(info['unambiguous_isolated_labels'],list('0123456789'))
        self.assertEqual(info['missing_labels'],[])
        row,ms=fixture(26)
        a,b=adena_word_layouts(ms[0])[0][3]
        y,e=FIXTURES[26][1:3]
        lo,hi=(m[y:e,a:b] for m in ms)
        self.assertIsNone(decode_field(lo,hi,'adena',temporal=True)[0])
        self.assertEqual(decode_field(lo,hi,'adena',latest=True),(434,'verified'))

if __name__=='__main__':unittest.main()
