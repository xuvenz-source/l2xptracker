import unittest
from unittest.mock import patch,Mock
import numpy as np
from vitals import vital_signature,read_vital_pair
from vital_monitor import VitalMonitor,CACHE_LIMIT
from leveling import binding_for
from session_pause import PauseGate
from test_v06 import TARGET

def digits():
    a=np.zeros((12,246,3),np.uint8)
    a[2:10,100:104]=255;a[2:10,109:113]=255;a[2:10,118:122]=255
    return a

class VitalResponsivenessTests(unittest.TestCase):
    def test_signature(self):
        a=digits();b=a.copy();b[3,101]=0
        self.assertNotEqual(vital_signature(a),vital_signature(b))
        b=a.copy();b[:,:50]=35
        self.assertEqual(vital_signature(a),vital_signature(b))
        self.assertNotEqual(vital_signature(np.zeros_like(a)),vital_signature(a))
    def test_preserve_consensus(self):
        with patch('pytesseract.image_to_string',side_effect=['58/187']*3) as ocr:
            self.assertEqual(read_vital_pair(digits(),.31),(58,187))
            self.assertEqual(ocr.call_count,3)
        with patch('pytesseract.image_to_string',side_effect=['58/187','58/187','59/187','58/187','58/187']):
            self.assertIsNone(read_vital_pair(digits(),.31))
    def test_cache_current_pixels_and_fill(self):
        m=VitalMonitor();sig=vital_signature(digits())
        m.remember('hp',sig,(90,100))
        self.assertEqual(m.cached('hp',sig,.92),(90,100))
        self.assertIsNone(m.cached('hp',sig,.8))
        self.assertIsNone(m.cached('mp',sig,.92))
        self.assertIsNone(m.cached('hp',('changed',),.92))
        m.remember('hp',sig,(91,100))
        self.assertIsNone(m.cached('hp',sig,.92))
        m.remember('hp',sig,(90,100))
        self.assertIsNone(m.cached('hp',sig,.92))
        for i in range(CACHE_LIMIT+2):m.remember('hp',i,(90,100))
        self.assertEqual(len(m.cache['hp']),CACHE_LIMIT)
        m.clear_evidence();self.assertFalse(m.cache['hp'])
    def test_old_worker_does_not_display_different_pixels(self):
        m=VitalMonitor();a=Mock();a.target=TARGET;a.running=True;a.selecting=False;a.run_id=1
        a.pause_gate=PauseGate()
        config={'binding':binding_for(TARGET),'vitals':{'frame':{},'bars':{}}}
        key=(1,0,1,TARGET.hwnd,TARGET.pid);m.key=key;m.capture_busy=True
        m.sample=(10,{'hp':.92,'mp':None})
        sig=vital_signature(digits());m.latest={'hp':(10,digits(),.92,('new',))}
        m.numbers.put((key,9.8,'hp',sig,.92,(90,100)))
        with patch('vital_monitor.threading.Thread') as worker:
            values=m.tick(a,config,1,10)
        self.assertEqual(values['hp'],('HP','— - ~92%'))
        worker.assert_called_once()
        m.latest={'hp':(10,digits(),.92,sig)}
        self.assertEqual(m.tick(a,config,1,10.1)['hp'],('HP','90/100 - 90%'))
        a.pause_gate.toggle()
        self.assertEqual(m.tick(a,config,1,10.2)['hp'],('HP','90/100 - 90%'))
        self.assertTrue(m.cache['hp'])
        self.assertEqual(m.key,key)
        # Changing the actual capture policy still invalidates old results.
        a.pause_gate.set_focus_policy(True)
        self.assertEqual(m.tick(a,config,1,10.3)['hp'],('HP','— - —'))
        self.assertFalse(m.cache['hp'])

    def test_failed_unchanged_input_backoff_is_bounded_and_fill_stays_live(self):
        m=VitalMonitor();a=Mock();a.target=TARGET;a.running=True;a.selecting=False;a.run_id=1
        a.pause_gate=PauseGate()
        config={'binding':binding_for(TARGET),'vitals':{'frame':{},'bars':{}}}
        key=(1,0,1,TARGET.hwnd,TARGET.pid);m.key=key;m.capture_busy=True
        bar=digits();sig=vital_signature(bar)
        with patch('vital_monitor.threading.Thread') as worker:
            def tick(now,signature=sig,fraction=.31):
                m.latest={'hp':(now,bar,fraction,signature)}
                m.sample=(now,{'hp':fraction})
                return m.tick(a,config,1,now)['hp'][1]
            tick(10)
            worker.assert_called_once()
            now=10
            for failure,delay in enumerate((.75,1.5,3,6,6),1):
                now+=1
                m.numbers.put((key,now-1,'hp',sig,.31,None))
                tick(now)
                count=worker.call_count
                self.assertEqual(m.failed_reads['hp'][(sig,.31)][0],min(failure,4))
                self.assertAlmostEqual(m.failed_reads['hp'][(sig,.31)][1],now+delay)
                self.assertEqual(tick(now+delay-.01),'— - ~31%')
                self.assertEqual(worker.call_count,count)
                now+=delay
                tick(now)
                self.assertEqual(worker.call_count,count+1)
            # A new fill and/or signature bypasses the old failure delay.
            m.numbers.put((key,now,'hp',sig,.31,None))
            tick(now+.4,fraction=.32)
            self.assertIsNone(m.retry_state('hp',(sig,.32),now+.4))
            self.assertIn((sig,.31),m.failed_reads['hp'])
            self.assertIn('hp',m.ocr_busy)

    def test_old_failure_cannot_delay_new_digits_or_survive_invalidation(self):
        m=VitalMonitor();a=Mock();a.target=TARGET;a.running=True;a.selecting=False;a.run_id=1
        a.pause_gate=PauseGate()
        config={'binding':binding_for(TARGET),'vitals':{'frame':{},'bars':{}}}
        key=(1,0,1,TARGET.hwnd,TARGET.pid);m.key=key;m.capture_busy=True
        bar=digits();old=vital_signature(bar);new=('new',)
        m.attempts['hp']=((old,.31),10);m.record_failure('hp',(old,.31),10)
        m.latest={'hp':(10.5,bar,.31,new)};m.sample=(10.5,{'hp':.31})
        m.numbers.put((key,10,'hp',old,.31,None))
        with patch('vital_monitor.threading.Thread') as worker:
            m.tick(a,config,1,10.5)
            worker.assert_called_once()
            self.assertIsNone(m.retry_state('hp',(new,.31),10.5))
            self.assertIn((old,.31),m.failed_reads['hp'])
            a.pause_gate.set_focus_policy(True)
            m.tick(a,config,1,10.6)
            self.assertFalse(m.failed_reads)

    def test_successful_retry_clears_backoff_and_displays_verified_pair(self):
        m=VitalMonitor();a=Mock();a.target=TARGET;a.running=True;a.selecting=False;a.run_id=1
        a.pause_gate=PauseGate()
        config={'binding':binding_for(TARGET),'vitals':{'frame':{},'bars':{}}}
        key=(1,0,1,TARGET.hwnd,TARGET.pid);m.key=key;m.capture_busy=True
        bar=digits();sig=vital_signature(bar)
        m.record_failure('hp',(sig,.31),9.)
        m.latest={'hp':(10,bar,.31,sig)};m.sample=(10,{'hp':.31})
        m.numbers.put((key,10,'hp',sig,.31,(58,187)))
        with patch('vital_monitor.threading.Thread') as worker:
            self.assertEqual(m.tick(a,config,1,10.1)['hp'][1],'58/187 - 31%')
            worker.assert_not_called()
        self.assertNotIn('hp',m.failed_reads)

    def test_optimized_vital_masks_match_original_exactly(self):
        from vitals import vital_masks
        rng=np.random.default_rng(6337)
        for bar in (digits(),rng.integers(0,256,(12,246,3),dtype=np.uint8),
                    rng.integers(80,220,(17,79,3),dtype=np.uint8)):
            for image in (bar,bar[:,::-1],bar[::2,::2]):
                w=image.shape[1];a=image[:,max(0,w//2-50):min(w,w//2+50)].astype(np.int16)
                neutral=a.max(2)-a.min(2)
                gray=(a[:,:,0].astype(np.int32)*299+a[:,:,1].astype(np.int32)*587+a[:,:,2].astype(np.int32)*114)//1000
                expected=tuple((a.min(2)>=x)&(neutral<=45) for x in (115,140,100))+tuple((gray>=x)&(neutral<=80) for x in (140,175))
                for actual,reference in zip(vital_masks(image),expected):
                    np.testing.assert_array_equal(actual,reference)

    def test_static_centre_pixels_reuse_signature_without_reusing_fill(self):
        m=VitalMonitor();bar=digits()
        with patch('vital_monitor.vital_signature',wraps=vital_signature) as decode:
            initial=m.signature_for('hp',bar)
            for _ in range(100):self.assertEqual(m.signature_for('hp',bar),initial)
            decode.assert_called_once()
            outer=bar.copy();outer[:,:50]=255
            self.assertEqual(m.signature_for('hp',outer),initial)
            decode.assert_called_once()
            changed=bar.copy();changed[3,101]=0
            self.assertNotEqual(m.signature_for('hp',changed),initial)
            self.assertEqual(decode.call_count,2)
            m.signature_for('mp',bar)
            self.assertEqual(decode.call_count,3)
            self.assertEqual(len(m.signature_attempts),2)
            m.clear_evidence()
            self.assertFalse(m.signature_attempts)
            m.signature_for('hp',bar)
            self.assertEqual(decode.call_count,4)

    def test_worker_start_failures_do_not_permanently_stall_capture_or_ocr(self):
        m=VitalMonitor();a=Mock();a.target=TARGET;a.running=True;a.selecting=False;a.run_id=1
        a.pause_gate=PauseGate()
        config={'binding':binding_for(TARGET),'vitals':{'frame':{},'bars':{}}}
        key=(1,0,1,TARGET.hwnd,TARGET.pid);m.key=key
        bar=digits();sig=vital_signature(bar)
        m.latest={'hp':(10,bar,.31,sig)};m.sample=(10,{'hp':.31})
        with patch('vital_monitor.threading.Thread') as worker,patch('vital_monitor.diagnostic') as log:
            worker.return_value.start.side_effect=RuntimeError('thread unavailable')
            self.assertEqual(m.tick(a,config,1,10)['hp'][1],'— - ~31%')
            self.assertFalse(m.capture_busy);self.assertFalse(m.ocr_busy)
            self.assertEqual(log.call_count,2)
            worker.return_value.start.side_effect=None
            m.tick(a,config,1,11)
            self.assertTrue(m.capture_busy);self.assertIn('hp',m.ocr_busy)

    def test_gray_conversion_reused_only_for_exact_current_centre_pixels(self):
        from PIL import Image
        m=VitalMonitor();bar=digits()
        with patch('vital_monitor.Image.fromarray',wraps=Image.fromarray) as convert:
            m.signature_for('hp',bar)
            first=m.gray_identity_for('hp',bar)
            for _ in range(50):
                m.signature_for('hp',bar)
                self.assertIs(m.gray_identity_for('hp',bar),first)
            convert.assert_called_once()
            changed=bar.copy();changed[3,101]=0
            m.signature_for('hp',changed)
            self.assertNotEqual(m.gray_identity_for('hp',changed),first)
            self.assertEqual(convert.call_count,2)
            # Same raw crop but different bar fill is still checked by the
            # native result identity in tick; the grayscale itself is exact.
            m.signature_for('mp',bar);m.gray_identity_for('mp',bar)
            self.assertEqual(convert.call_count,3)
            m.clear_evidence();m.signature_for('hp',bar)
            self.assertEqual(m.gray_identity_for('hp',bar),first)
            self.assertEqual(convert.call_count,4)

    def test_full_fill_cache_tracks_outer_pixels_and_blank_results(self):
        from vitals import bar_fraction
        m=VitalMonitor()
        bar=np.zeros((10,246,3),np.uint8)
        bar[:,:100]=(180,20,20)
        with patch('vital_monitor.bar_fraction',wraps=bar_fraction) as decode:
            first=m.fraction_for('hp',bar)
            self.assertAlmostEqual(first,100/246)
            for _ in range(100):self.assertEqual(m.fraction_for('hp',bar.copy()),first)
            decode.assert_called_once()
            # Fill changes outside the digit crop must not reuse the old fraction.
            bar[:,:50]=0
            self.assertIsNone(m.fraction_for('hp',bar))
            self.assertIsNone(m.fraction_for('hp',bar.copy()))
            self.assertEqual(decode.call_count,2)
            self.assertIsNone(m.fraction_for('mp',bar))
            self.assertEqual(decode.call_count,3)
            m.clear_evidence()
            self.assertFalse(m.fill_attempts)
            self.assertIsNone(m.fraction_for('hp',bar))
            self.assertEqual(decode.call_count,4)

    def test_fill_cache_bypasses_large_crops_and_preserves_exact_shape_dtype(self):
        from vital_monitor import FILL_CACHE_MAX_BYTES
        from vitals import bar_fraction
        m=VitalMonitor()
        small=np.zeros((10,100,3),np.uint8);small[:,:50]=(180,20,20)
        large=np.zeros((10,FILL_CACHE_MAX_BYTES//30+1,3),np.uint8)
        with patch('vital_monitor.bar_fraction',wraps=bar_fraction) as decode:
            self.assertEqual(m.fraction_for('hp',small),.5)
            self.assertEqual(m.fraction_for('hp',small.astype(np.int16)),.5)
            self.assertEqual(decode.call_count,2)
            for _ in range(2):self.assertIsNone(m.fraction_for('hp',large))
            self.assertNotIn('hp',m.fill_attempts)
            self.assertEqual(decode.call_count,4)
            self.assertEqual(m.fraction_for('hp',small),.5)
            self.assertEqual(decode.call_count,5)

    def test_identical_fill_frames_refresh_age_and_changed_pixels_update_immediately(self):
        from vitals import bar_fraction
        m=VitalMonitor();a=Mock();a.target=TARGET;a.running=True;a.selecting=False;a.run_id=1
        a.pause_gate=PauseGate()
        layout={'frame':{},'bars':{'hp':dict(left=0,top=1,width=246,height=10)}}
        config={'binding':binding_for(TARGET),'vitals':layout}
        key=(1,0,1,TARGET.hwnd,TARGET.pid);m.key=key
        rgb=np.zeros((12,246,3),np.uint8);rgb[1:11,:100]=(180,20,20)
        with patch('vital_monitor.threading.Thread'),patch('vital_monitor.bar_fraction',wraps=bar_fraction) as decode,patch('vital_monitor.recognise_vital_pair',return_value=None),patch('vital_monitor.tahoma_active',return_value=False):
            for stamp in (10,11,12):
                m.frames.put((key,stamp,rgb.copy()))
                self.assertEqual(m.tick(a,config,1,stamp)['hp'][1],'— - ~41%')
                self.assertEqual(m.sample[0],stamp)
            decode.assert_called_once()
            changed=rgb.copy();changed[1:11,100:150]=(180,20,20)
            m.frames.put((key,12.25,changed))
            self.assertEqual(m.tick(a,config,1,12.25)['hp'][1],'— - ~61%')
            self.assertEqual(decode.call_count,2)
            m.frames.put((key,12.5,None))
            self.assertEqual(m.tick(a,config,1,12.5)['hp'][1],'— - —')
            self.assertFalse(m.fill_attempts)
            m.frames.put((key,12.75,changed))
            self.assertEqual(m.tick(a,config,1,12.75)['hp'][1],'— - ~61%')
            self.assertEqual(decode.call_count,3)

    def test_numeric_crops_and_fallback_worker_do_not_retain_full_frame(self):
        import weakref
        m=VitalMonitor();a=Mock();a.target=TARGET;a.running=True;a.selecting=False;a.run_id=1
        a.pause_gate=PauseGate()
        config={'binding':binding_for(TARGET),'vitals':{'frame':{},'bars':{
            'hp':dict(left=100,top=40,width=246,height=10),
            'mp':dict(left=100,top=60,width=246,height=10)}}}
        key=(1,0,1,TARGET.hwnd,TARGET.pid);m.key=key;m.capture_busy=True
        rgb=np.zeros((512,1024,3),np.uint8)
        rgb[40:50,100:223]=(180,20,20)
        expected=rgb[39:51,173:273].copy()
        original=weakref.ref(rgb)
        with patch('vital_monitor.threading.Thread') as worker,patch('vital_monitor.recognise_vital_pair',return_value=None),patch('vital_monitor.tahoma_active',return_value=False):
            m.frames.put((key,10,rgb))
            self.assertEqual(m.tick(a,config,1,10)['hp'][1],'— - ~50%')
            self.assertNotIn('mp',m.latest)
            crop=m.latest['hp'][1]
            np.testing.assert_array_equal(crop,expected)
            self.assertTrue(crop.flags.owndata)
            self.assertFalse(np.shares_memory(crop,rgb))
            read=worker.call_args_list[0].kwargs['target']
            self.assertIs(read.__defaults__[3],crop)
            del rgb
            self.assertIsNone(original())
            # The old OCR job still owns its exact small crop, even after
            # an invalid capture clears the monitor's current references.
            m.frames.put((key,10.2,None))
            m.tick(a,config,1,10.2)
            self.assertFalse(m.latest)
            np.testing.assert_array_equal(read.__defaults__[3],expected)

    def test_numeric_crop_matches_original_decoder_inputs_for_odd_and_even_widths(self):
        from vital_monitor import numeric_crop
        from vitals import vital_masks,bar_fraction
        from vital_digits import recognise_vital_pair
        from test_vital_digits import sample
        rng=np.random.default_rng(6340)
        for width in (65,99,100,101,245,246,247,2048):
            for top in (0,1,15):
                with self.subTest(width=width,top=top):
                    frame=rng.integers(0,256,(26,width+7,3),dtype=np.uint8)
                    r=dict(left=3,top=top,width=width,height=10)
                    original=frame[max(0,top-1):top+11,3:3+width]
                    crop=numeric_crop(frame,r)
                    self.assertEqual(crop.shape,(original.shape[0],min(width,100),3))
                    self.assertTrue(crop.flags.owndata)
                    self.assertFalse(np.shares_memory(crop,frame))
                    self.assertEqual(vital_signature(crop),vital_signature(original))
                    for x,y in zip(vital_masks(crop),vital_masks(original)):
                        np.testing.assert_array_equal(x,y)
                    fraction=bar_fraction(frame[top:top+10,3:3+width],'hp')
                    self.assertEqual(recognise_vital_pair(crop,fraction),recognise_vital_pair(original,fraction))
        # Verified digits embedded in odd/even bars must remain readable.
        expected,fraction,digits=sample(2)
        for width in (100,101,245,246,247,2048):
            frame=np.zeros((12,width,3),np.uint8)
            frame[:,width//2-50:width//2+50]=digits
            r=dict(left=0,top=1,width=width,height=10)
            crop=numeric_crop(frame,r)
            self.assertEqual(recognise_vital_pair(crop,fraction),expected)
            self.assertEqual(vital_signature(crop),vital_signature(frame))
            with patch('pytesseract.image_to_string',return_value='449/505') as ocr:
                self.assertEqual(read_vital_pair(crop,fraction),expected)
                self.assertEqual(ocr.call_count,3)


    def test_identical_vital_masks_reuse_preparation_not_ocr_votes(self):
        from PIL import ImageOps
        # All standard masks are identical for these white digits.
        # A single compatible vote still needs the alternate masks;
        # a new conflicting vote on the final alternate forces abstention.
        with patch('vitals.ImageOps.expand',wraps=ImageOps.expand) as expand,patch('pytesseract.image_to_string',side_effect=['58/187','','','58/187','59/187']) as ocr:
            self.assertIsNone(read_vital_pair(digits(),.31))
            self.assertEqual(ocr.call_count,5)
            self.assertEqual(expand.call_count,2)
            images=[call.args[0] for call in ocr.call_args_list]
            self.assertIs(images[0],images[1])
            self.assertIs(images[1],images[2])
            self.assertIs(images[3],images[4])
            self.assertIsNot(images[2],images[3])
            self.assertEqual(images[0].size,(624,96))
            self.assertEqual(images[3].size,(824,120))

    def test_prepared_ocr_images_remain_exact_for_changed_masks_and_alternates(self):
        from PIL import Image,ImageOps
        from vitals import vital_masks
        rng=np.random.default_rng(6341)
        for bar in (digits(),rng.integers(0,256,(12,246,3),dtype=np.uint8)):
            expected=[]
            for i,mask in enumerate(vital_masks(bar)):
                scale=6 if i<3 else 8
                im=Image.fromarray(np.where(mask,0,255).astype(np.uint8))
                im=ImageOps.expand(im.resize((im.width*scale,im.height*scale),Image.Resampling.LANCZOS),border=12,fill=255)
                expected.append((im.mode,im.size,im.tobytes(),7 if i<3 else 8))
            with patch('pytesseract.image_to_string',return_value='') as ocr:
                self.assertIsNone(read_vital_pair(bar,.31))
                self.assertEqual(ocr.call_count,5)
                for call,(mode,size,pixels,psm) in zip(ocr.call_args_list,expected):
                    im=call.args[0]
                    self.assertEqual((im.mode,im.size,im.tobytes()),(mode,size,pixels))
                    self.assertEqual(call.kwargs,dict(config=f'--psm {psm} -c tessedit_char_whitelist=0123456789/',timeout=2))


    def test_fallback_stage_diagnostics_distinguish_reuse_and_failed_reads(self):
        from performance_stats import PerformanceStats
        stats=PerformanceStats()
        with patch('vitals.performance',stats),patch('pytesseract.image_to_string',side_effect=['58/187',RuntimeError('timeout'),'58/187']):
            self.assertEqual(read_vital_pair(digits(),.31),(58,187))
        prep=stats.operation('vital_ocr_prepare')
        calls=stats.operation('vital_ocr_call')
        self.assertEqual(prep['calls'],1)
        self.assertEqual(prep['errors'],0)
        self.assertEqual(calls['calls'],3)
        self.assertEqual(calls['errors'],1)
        self.assertEqual(calls['thread_cpu_samples'],3)

    def test_irreversible_vital_conflict_skips_only_unnecessary_alternate_reads(self):
        cases=[
            (['58/187','58/187','59/187','58/187','58/187'],3,None),
            (['58/187','','','59/187','58/187'],4,None),
            (['58/187','','','58/187','59/187'],5,None),
            (['58/187','','','58/187',''],5,(58,187)),
            (['100/187','58/187','','58/187',''],5,(58,187)),
            (['58/187','58/187','100/187','59/187',''],3,(58,187))]
        from performance_stats import PerformanceStats
        for reads,calls,expected in cases:
            with self.subTest(reads=reads):
                stats=PerformanceStats()
                with patch('vitals.performance',stats),patch('pytesseract.image_to_string',side_effect=reads) as ocr:
                    self.assertEqual(read_vital_pair(digits(),.31),expected)
                    self.assertEqual(ocr.call_count,calls)
                self.assertEqual(stats.operation('vital_ocr_call')['calls'],calls)
                report=stats.report()['vital_fallback']
                self.assertEqual(report['conflicting_attempts'],int(expected is None))
                self.assertEqual(report['alternate_calls_skipped'],5-calls if expected is None else 0)

    def test_conflict_short_circuit_matches_original_consensus_for_all_vote_sequences(self):
        from itertools import product
        from vitals import verified_pair
        # Model the previous three-standard-plus-two-alternate policy.
        # Include incompatible fill, unreadable text and a different
        # compatible reading; neither branch may accept an extra pair.
        options=('58/187','59/187','100/187','')
        mask=np.ones((8,12),dtype=bool)
        with patch('vitals._standard_masks',return_value=(mask,)*3),patch('vitals._alternate_masks',return_value=(mask,)*2),patch('vitals.ImageOps.expand',return_value=object()):
            for reads in product(options,repeat=5):
                expected=verified_pair(reads[:3],.31) or verified_pair(reads,.31)
                with patch('pytesseract.image_to_string',side_effect=reads):
                    self.assertEqual(read_vital_pair(digits(),.31),expected,reads)

    def test_conflict_diagnostics_are_bounded_detached_and_lifetime(self):
        from performance_stats import PerformanceStats
        stats=PerformanceStats()
        for n in (2,1,0,True,-1,3,None):stats.record_vital_conflict(n)
        report=stats.report()['vital_fallback']
        self.assertEqual(report['conflicting_attempts'],3)
        self.assertEqual(report['alternate_calls_skipped'],3)
        report['alternate_calls_skipped']=999
        self.assertEqual(stats.report()['vital_fallback']['alternate_calls_skipped'],3)
        self.assertEqual(stats.operation('vital_ocr_call')['calls'],0)
        self.assertEqual(stats.cpu_snapshot(sparse=True),{})

    def test_fallback_outcome_diagnostics_distinguish_rescue_from_abstention(self):
        from performance_stats import PerformanceStats,VITAL_OUTCOMES
        stats=PerformanceStats()
        cases=[
            (['58/187']*3,(58,187),'standard_consensus'),
            (['58/187','','','58/187',''],(58,187),'alternate_consensus'),
            (['58/187','59/187','58/187'],None,'conflict'),
            (['58/187','','','',''],None,'single_compatible_vote'),
            (['100/187']*5,None,'fill_mismatch'),
            (['invalid','','','',''],None,'no_parseable_pair')]
        for votes,expected,outcome in cases:
            before=stats.report()['vital_fallback']['outcomes']
            with patch('vitals.performance',stats),patch('pytesseract.image_to_string',side_effect=votes):
                self.assertEqual(read_vital_pair(digits(),.31),expected)
            after=stats.report()['vital_fallback']['outcomes']
            self.assertEqual(after,{k:n+int(k==outcome) for k,n in before.items()})
        report=stats.report()['vital_fallback']
        self.assertEqual(report['completed_attempts'],6)
        self.assertEqual(report['outcomes'],dict(dict.fromkeys(VITAL_OUTCOMES,1),insufficient_remaining_votes=0))
        self.assertEqual(report['conflicting_attempts'],1)
        self.assertEqual(report['alternate_calls_skipped'],2)
        with patch('vitals.performance',stats):
            self.assertIsNone(read_vital_pair(digits(),None))
        self.assertEqual(stats.report()['vital_fallback'],report)
        report['outcomes']['conflict']=99
        self.assertEqual(stats.report()['vital_fallback']['outcomes']['conflict'],1)

    def test_nonadjacent_identical_masks_reuse_exact_preparation_not_votes(self):
        from PIL import ImageOps
        from performance_stats import PerformanceStats
        a=np.ones((12,100),bool);b=a.copy();b[4,4]=False
        stats=PerformanceStats()
        # A B A then B A, with a different scale for alternate reads.
        # The last standard vote must still run, and a final conflicting
        # alternate vote must still invalidate otherwise matching votes.
        with patch('vitals.performance',stats),patch('vitals._standard_masks',return_value=(a,b,a)),patch('vitals._alternate_masks',return_value=(b,a)),patch('vitals.ImageOps.expand',wraps=ImageOps.expand) as expand,patch('pytesseract.image_to_string',side_effect=['58/187','','','58/187','59/187']) as ocr:
            self.assertIsNone(read_vital_pair(digits(),.31))
            self.assertEqual(ocr.call_count,5)
            self.assertEqual(expand.call_count,4)
            images=[call.args[0] for call in ocr.call_args_list]
            self.assertIs(images[0],images[2])
            self.assertIsNot(images[0],images[1])
            self.assertIsNot(images[0],images[4])
            self.assertIsNot(images[1],images[3])
        self.assertEqual(stats.operation('vital_ocr_prepare')['calls'],4)
        self.assertEqual(stats.operation('vital_ocr_call')['calls'],5)
        audit=stats.report()['vital_fallback']['input_audit']
        self.assertEqual((audit['distinct_inputs'],audit['repeated_inputs']),(4,1))

    def test_nonadjacent_preparation_cache_does_not_persist_between_attempts(self):
        from PIL import ImageOps
        a=np.ones((12,100),bool);b=a.copy();b[4,4]=False
        with patch('vitals._standard_masks',return_value=(a,b,a)),patch('vitals._alternate_masks',return_value=(a,b)),patch('vitals.ImageOps.expand',wraps=ImageOps.expand) as expand,patch('pytesseract.image_to_string',return_value='58/187') as ocr:
            for _ in range(2):self.assertEqual(read_vital_pair(digits(),.31),(58,187))
            self.assertEqual(expand.call_count,4)
            self.assertEqual(ocr.call_count,6)
            self.assertIs(ocr.call_args_list[0].args[0],ocr.call_args_list[2].args[0])
            self.assertIsNot(ocr.call_args_list[0].args[0],ocr.call_args_list[3].args[0])

    def test_native_success_never_builds_ocr_signature_even_when_pixels_change(self):
        from test_vital_digits import sample
        m=VitalMonitor();a=Mock();a.target=TARGET;a.running=True;a.selecting=False;a.run_id=1
        a.pause_gate=PauseGate();a.ocr_evidence=None
        config={'binding':binding_for(TARGET),'vitals':{'frame':{},'bars':{'hp':dict(left=0,top=1,width=246,height=10)}}}
        key=(1,0,1,TARGET.hwnd,TARGET.pid);m.key=key;m.capture_busy=True;m.next_capture=100
        with patch('vital_monitor.threading.Thread') as worker,patch('vital_monitor.vital_signature',wraps=vital_signature) as signature:
            for i in (0,1,2,3):
                expected,fraction,bar=sample(i)
                rgb=np.zeros((12,246,3),np.uint8);rgb[:,73:173]=bar
                now=10+i*.25
                m.frames.put((key,now,rgb))
                with patch('vital_monitor.bar_fraction',return_value=fraction):
                    self.assertEqual(m.tick(a,config,1,now)['hp'][1],
                        f'{expected[0]}/{expected[1]} - {round(100*expected[0]/expected[1])}%')
                self.assertIsNone(m.latest['hp'][3])
            signature.assert_not_called()
            worker.assert_not_called()
            self.assertFalse(m.cache['hp'])

    def test_native_to_fallback_transition_builds_current_signature_and_reuses_gray(self):
        from test_vital_digits import sample
        from PIL import Image
        m=VitalMonitor();a=Mock();a.target=TARGET;a.running=True;a.selecting=False;a.run_id=1
        a.pause_gate=PauseGate();a.ocr_evidence=None
        config={'binding':binding_for(TARGET),'vitals':{'frame':{},'bars':{'hp':dict(left=0,top=1,width=246,height=10)}}}
        key=(1,0,1,TARGET.hwnd,TARGET.pid);m.key=key;m.capture_busy=True;m.next_capture=100
        rgb=np.zeros((12,246,3),np.uint8);rgb[:,73:173]=sample(0)[2]
        with patch('vital_monitor.threading.Thread') as worker,patch('vital_monitor.vital_signature',wraps=vital_signature) as signature,patch('vital_monitor.Image.fromarray',wraps=Image.fromarray) as convert,patch('vital_monitor.tahoma_active',return_value=False):
            with patch('vital_monitor.bar_fraction',return_value=1.):
                m.frames.put((key,10.,rgb));self.assertEqual(m.tick(a,config,1,10.)['hp'][1],'505/505 - 100%')
            # Same visible digits with incompatible fill: native must
            # abstain and fallback must receive the exact current pixels.
            with patch('vital_monitor.bar_fraction',return_value=.5):
                m.fill_attempts.clear()
                m.frames.put((key,10.5,rgb.copy()));self.assertEqual(m.tick(a,config,1,10.5)['hp'][1],'— - ~50%')
            signature.assert_called_once()
            convert.assert_called_once()
            worker.assert_called_once()
            self.assertEqual(m.latest['hp'][3],vital_signature(rgb))
            self.assertIsNotNone(m.signature_attempts['hp'][2])
            # An older fallback cannot override a newly verified native pair.
            m.numbers.put((key,10.5,'hp',m.latest['hp'][3],.5,(50,100)))
            with patch('vital_monitor.bar_fraction',return_value=1.):
                m.fill_attempts.clear()
                m.frames.put((key,11.,rgb.copy()));self.assertEqual(m.tick(a,config,1,11.)['hp'][1],'505/505 - 100%')
            signature.assert_called_once()
            self.assertIsNone(m.latest['hp'][3])

    def test_alternating_failed_inputs_keep_independent_retry_windows(self):
        m=VitalMonitor();a=Mock();a.target=TARGET;a.running=True;a.selecting=False;a.run_id=1
        a.pause_gate=PauseGate();a.ocr_evidence=None
        config={'binding':binding_for(TARGET),'vitals':{'frame':{},'bars':{}}}
        key=(1,0,1,TARGET.hwnd,TARGET.pid);m.key=key;m.capture_busy=True;m.next_capture=100
        bar=digits();first=vital_signature(bar)
        changed=bar.copy();changed[3,101]=0
        second=vital_signature(changed)
        self.assertNotEqual(first,second)
        def tick(now,signature):
            m.latest={'hp':(now,bar,.31,signature)};m.sample=(now,{'hp':.31})
            return m.tick(a,config,1,now)['hp'][1]
        with patch('vital_monitor.threading.Thread') as worker:
            tick(10.,first);worker.assert_called_once()
            m.numbers.put((key,10.,'hp',first,.31,None))
            tick(11.,second);self.assertEqual(worker.call_count,2)
            m.numbers.put((key,11.,'hp',second,.31,None))
            self.assertEqual(tick(11.4,first),'— - ~31%')
            self.assertEqual(worker.call_count,2)
            self.assertEqual(m.retry_state('hp',(first,.31),11.4),(1,11.75))
            self.assertEqual(m.retry_state('hp',(second,.31),11.4),(1,12.15))
            tick(11.75,first);self.assertEqual(worker.call_count,3)
            m.numbers.put((key,11.75,'hp',first,.31,None))
            tick(12.0,second);self.assertEqual(worker.call_count,3)
            self.assertEqual(m.retry_state('hp',(first,.31),12.),(2,13.5))
            tick(12.16,second);self.assertEqual(worker.call_count,4)
            m.numbers.put((key,12.16,'hp',second,.31,(58,187)))
            self.assertEqual(tick(12.3,second),'58/187 - 31%')
            self.assertIsNone(m.retry_state('hp',(second,.31),12.3))
            self.assertEqual(m.retry_state('hp',(first,.31),12.3),(2,13.5))
            self.assertEqual(worker.call_count,4)

    def test_failure_history_capacity_expiration_and_bar_isolation(self):
        from vital_monitor import FAILURE_HISTORY_LIMIT,FAILURE_HISTORY_TTL
        m=VitalMonitor()
        for i in range(FAILURE_HISTORY_LIMIT+2):
            m.record_failure('hp',(('synthetic',i),.31),10.)
        self.assertEqual(len(m.failed_reads['hp']),FAILURE_HISTORY_LIMIT)
        self.assertIsNone(m.retry_state('hp',(('synthetic',0),.31),10.))
        identity=(('synthetic',FAILURE_HISTORY_LIMIT+1),.31)
        self.assertIsNone(m.retry_state('mp',identity,10.))
        self.assertIsNone(m.retry_state('hp',(identity[0],.32),10.))
        self.assertEqual(m.retry_state('hp',identity,10.),(1,10.75))
        expired=10.75+FAILURE_HISTORY_TTL
        self.assertIsNone(m.retry_state('hp',identity,expired))
        self.assertFalse(m.failed_reads)
        m.record_failure('hp',identity,expired)
        self.assertEqual(m.retry_state('hp',identity,expired),(1,expired+.75))
        m.clear_evidence()
        self.assertFalse(m.failed_reads)
