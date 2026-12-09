import json,unittest
from pathlib import Path
import numpy as np
from chat_alignment_audit import boundary_report,compare_lattices
from chat_style import fit_lattice

class ChatAlignmentAuditTests(unittest.TestCase):
    def test_pinned_latest_context_lattice_comparison(self):
        data=json.loads((Path(__file__).parent/'fixtures'/'chat_alignment_06355_0415_context.json').read_text())
        def report(pitch,phase):
            return boundary_report(*data['shape'],data['profiles'],pitch,phase)
        adopted=report(17,14);configured=report(16,14);short=report(14,3)
        self.assertEqual((adopted['start'],adopted['end']),(-3,99))
        self.assertTrue(all(not r['contacts'] for r in adopted['profiles']))
        self.assertEqual([r['connected_pixels'] for r in configured['profiles'][:2]],[1,1])
        self.assertEqual([r['connected_pixels'] for r in short['profiles'][:4]],[26,26,33,33])
        # Even a cut-free adopted lattice may exclude an incomplete tail.
        self.assertEqual([r['excluded_bottom_ink'] for r in adopted['profiles'][4:6]],[438,415])

    def test_actual_mask_crossing_counts_and_excluded_tail(self):
        rgb=np.zeros((32,40,3),np.uint8)
        rgb[9:12,5:10]=(255,0,255);rgb[30:,7:9]=(255,255,0)
        rgb[15:17,11:15]=(244,0,244)
        report=compare_lattices(rgb,[(10,0)])[0]
        lo,hi,cash=report['profiles'][:3]
        self.assertEqual(lo['contacts'],[dict(row=10,above=5,below=5,connected=5)])
        self.assertEqual(hi['connected_pixels'],5)
        self.assertEqual(cash['excluded_bottom_ink'],4)
        self.assertEqual(report['end'],30)
        with self.assertRaises(ValueError):compare_lattices(rgb,[(10,10)])

    def test_offset_reuse_preserves_reference_fit_on_sparse_and_noisy_centres(self):
        # Independent copy of the old arithmetic and candidate tie-breaking.
        def reference(centres,pitch):
            if len(centres)<3:return None
            candidates=[]
            for p in range(max(10,pitch-4),min(40,pitch+4)+1):
                distances=np.abs(((centres[:,None]-centres[None,:]+p/2)%p)-p/2)
                scores=(distances<=1.5).sum(axis=0)
                j=int(np.argmax(scores));inliers=distances[:,j]<=1.5
                fit=centres[inliers]
                if len(fit)<3 or len(fit)/len(centres)<.8 or np.ptp(fit)<(2*p-2 if len(fit)==3 else 3*p-2):continue
                if not np.any(np.abs(np.diff(fit)-p)<=2):continue
                if len(fit)==3 and max(distances[inliers,j])>1:continue
                err=float(distances[inliers,j].mean())
                candidates.append((len(fit),-err,-abs(p-pitch),p,fit))
            if not candidates:return None
            _,_,_,actual,fit=max(candidates,key=lambda x:x[:3])
            phase=int(round((np.median(fit-np.round((fit-fit[0])/actual)*actual)-actual/2)%actual))%actual
            return actual,phase,True
        rng=np.random.default_rng(6356)
        for pitch in (10,14,16,17,24,40):
            for n in range(2,15):
                for actual in (max(10,pitch-3),pitch,min(40,pitch+3)):
                    centres=np.arange(n)*actual+rng.choice([-1.,-.5,0,.5,1.],n)+7
                    self.assertEqual(fit_lattice(centres,pitch),reference(centres,pitch))
                    noisy=np.sort(np.append(centres,rng.uniform(0,n*actual,2)))
                    self.assertEqual(fit_lattice(noisy,pitch),reference(noisy,pitch))

    def test_context_archive_binds_latest_frame_and_rejects_nonstandard_palette(self):
        import tempfile,zipfile,io,hashlib
        from PIL import Image
        from chat_alignment_audit import audit_context_archive
        rgb=np.zeros((32,40,3),np.uint8);rgb[9:12,5:10]=(255,0,255)
        out=io.BytesIO();Image.fromarray(rgb).save(out,format='PNG')
        manifest=dict(samples=[],context=dict(configured_pitch=10,alignment=[10,0,True]),
            colours={'xp':'#FF00FF','adena':'#FFFF00','item':'#00FF00','consumable':'#00AAFF'})
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'evidence.zip'
            def write():
                with zipfile.ZipFile(path,'w') as z:
                    z.writestr('manifest.json',json.dumps(manifest))
                    z.writestr('latest-queued-chat.png',out.getvalue())
            write()
            result=audit_context_archive(path,[(10,0),(10,3)])
            self.assertEqual(result['sha256'],hashlib.sha256(path.read_bytes()).hexdigest())
            self.assertEqual(result['adopted'],[10,0,True])
            self.assertEqual(len(result['reports']),2)
            self.assertEqual(result['reports'][0]['profiles'][0]['connected_pixels'],5)
            manifest['colours']['xp']='#FFFFFF';write()
            with self.assertRaisesRegex(ValueError,'Nonstandard'):audit_context_archive(path)
            manifest['context']=None;write()
            with self.assertRaisesRegex(ValueError,'No retained'):audit_context_archive(path)
