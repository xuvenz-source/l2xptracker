"""Offline release checks on retained 0.63.45 and 0.63.46 evidence; no live authority.

A replay failure must fail the regression suite, not merely appear in a
benchmark report. Structural negative controls are not gameplay accuracy.
"""
from collections import Counter
from pathlib import Path
import sys


def require(condition,message):
    if not condition:raise AssertionError('Evidence replay gate: '+message)


def verify_reward_report(report):
    require(report['source_rows']==report['distinct_pairs']==19,'reward cohort denominator')
    summary={}
    for mode,minimum in (('strict',9),('expanded',17)):
        result=report[mode];details=result['details']
        require(len(details)==19 and result['cases']==19,mode+' reward detail count')
        positive=[r for r in details if r['expected'] is not None]
        negative=[r for r in details if r['expected'] is None]
        require(len(positive)==18 and len(negative)==1,mode+' reward labels')
        require(all(r['candidate'] is None or r['candidate']==r['expected'] for r in positive),mode+' wrong reward')
        require(all(r['candidate'] is None for r in negative),mode+' noncurrency false accept')
        correct=sum(r['candidate']==r['expected'] for r in positive)
        require(correct>=minimum,mode+' reward coverage regression')
        tokens=[t for row in positive for t in row['number_tokens']]
        require(len(tokens)==23,mode+' numeric denominator')
        require(all(t['candidate'] is None or t['candidate']==t['expected'] for t in tokens),mode+' wrong numeric token')
        exact=sum(t['candidate']==t['expected'] for t in tokens)
        if mode=='expanded':require(exact==23,'expanded numeric coverage regression')
        controls=result['synthetic_controls']
        require(controls['cases']==90 and controls['outcomes']=={'correct_reject':90},mode+' structural negative control')
        summary[mode]=dict(correct=correct,abstained=18-correct,numeric_exact=exact,numeric_cases=23,controls=90)
    return summary


def verify_loot_report(report,expected_count):
    require(report['source_rows']==report['distinct_pairs']==expected_count,'loot cohort denominator')
    summary={}
    for mode in ('baseline','expanded_strict','expanded'):
        result=report[mode];details=result['details']
        require(len(details)==result['cases']==expected_count,mode+' suffix detail count')
        require(all(r['candidate'] is None or r['candidate']==r['expected'] for r in details),mode+' wrong complete suffix')
        require(all(r['amount_token'] is None or r['amount_token']==r['expected'][0] for r in details),mode+' wrong suffix quantity')
        controls=result['synthetic_controls']
        require(controls['cases']==4*expected_count and not controls['false_accepts'],mode+' suffix false accept')
        require(controls['by_variant']=={name:{'correct_reject':expected_count} for name in ('blank_boundary','non_nested','quantity_only','excess_word_gap')},mode+' suffix negative denominator')
        summary[mode]=dict(complete=sum(r['candidate'] is not None for r in details),
                           numeric_exact=sum(r['amount_token'] is not None for r in details),
                           controls=4*expected_count)
    before=report['expanded_strict']['details'];after=report['expanded']['details']
    require([(r['row'],r['amount_token']) for r in before]==[(r['row'],r['amount_token']) for r in after],
            'contextual decoding changed strict numeric evidence')
    return summary


def verify_native_vitals(cohorts,gray_for,decode,recognise):
    summary={};seen=set()
    for name,cases in cohorts:
        counts=Counter()
        for kind,current,maximum,fraction,data in cases:
            gray=gray_for(data)
            identity=(gray.shape,gray.tobytes())
            require(identity not in seen,'duplicate native vital pair')
            seen.add(identity)
            expected=(current,maximum)
            for threshold in (140,175):
                require(decode(gray>=threshold,threshold)==expected,name+' exact vital threshold '+str(threshold))
            compatible=abs(current/maximum-fraction)<=.04
            require(recognise(gray,fraction)==(expected if compatible else None),name+' original fill guard')
            counts[kind+'_verified' if compatible else kind+'_fill_mismatch']+=1
        summary[name]=dict(counts)
    require(summary=={'1536':{'hp_verified':8,'mp_verified':2,'mp_fill_mismatch':6},
                      '1633':{'hp_verified':2,'mp_verified':2,'mp_fill_mismatch':1}},'native vital coverage denominator')
    return summary


def run_06347_gate():
    """Freeze the verified 0.63.47 production subset, without research overlays."""
    from bundle_06346_1106_data import xp_cases
    from snapshot_06346_1005_data import xp_cases as snapshot_xp
    from bundle_06346_0833_replay import mana_cases
    from small_reward import recognise
    from xp_exact17 import recognise_padded
    from vital_digits import exact_native_pair,recognise_vital_gray
    from yellow_stack_06346_replay import run_replay
    from yellow_stack_06346_1106_data import cases
    from shared_item import (item_candidate_details,paired_personal_stack_details,
                             recover_strict_yellow_stack,strict_yellow_review_hint)
    from item_quantity import claim

    xp={}
    for source,row,_ in xp_cases():
        small=recognise(row,'xp');padded=recognise_padded(row)
        require(small in (None,(236,9)) and padded in (None,(236,9)),'1106 wrong XP')
        if source in (1,6,15,16):
            require(small==(236,9),'1106 direct XP coverage regression')
        xp[source]=small
    require(set(xp)=={1,6,7,9,15,16},'1106 XP denominator')
    snapshot=dict(snapshot_xp())
    recovered=(recognise(snapshot[16],'xp'),recognise_padded(snapshot[16]))
    require(all(value in (None,(237,9)) for value in recovered),'1005 wrong XP')
    require((237,9) in recovered,'1005 native XP coverage regression')

    report=run_replay()
    require(report['cases']==15,'earlier yellow denominator')
    for row in report['details']:
        for key in ('candidate','paired'):
            require(row[key] in (None,row['expected']),'earlier wrong yellow '+key)
        if row['recovered'] is not None:
            require(row['source']=='0913/2' and claim(row['recovered'])==('explicit',row['expected']),
                    'earlier yellow unexpected recovery')
        if row['review_hint'] is not None:
            require(claim(row['review_hint'])==('explicit',row['expected']),'earlier wrong review hint')
    require(report['production_recoveries']==1 and report['manual_hints']>=3,'earlier yellow coverage regression')
    new_sources=set();new_paired=0
    for source,expected,row,reads,_ in cases():
        new_sources.add(source)
        pooled,_=item_candidate_details(row,'adena')
        paired,_=paired_personal_stack_details(row,'adena')
        hint=strict_yellow_review_hint(row,reads)
        for candidate in (pooled,paired):
            if candidate is not None:
                require(candidate[1]==('explicit',expected) and expected[1]!='Adena','1106 wrong yellow candidate')
        new_paired+=paired is not None
        require(recover_strict_yellow_stack(row,reads,pooled) is None,'1106 conflicting yellow accepted')
        if hint is not None:
            require(claim(hint)==('explicit',expected) and expected[1]!='Adena','1106 wrong review hint')
    require(new_sources=={2,3,4,5,8,10,11,12},'1106 yellow denominator')
    require(new_paired>=1,'1106 native review coverage regression')

    vital_pairs=0;vital_observations=0
    for expected,fraction,count,gray in mana_cases():
        require(exact_native_pair(gray)==expected,'0833 exact native vital pair')
        require(recognise_vital_gray(gray,fraction) is None,'0833 incompatible fill accepted')
        require(recognise_vital_gray(gray,expected[0]/expected[1])==expected,'0833 compatible vital regression')
        vital_pairs+=1;vital_observations+=count
    require(vital_pairs==3 and vital_observations==12,'0833 vital denominator')
    return dict(xp_rows=len(xp),xp_direct=sum(value is not None for value in xp.values()),
                earlier_yellow_rows=report['cases'],earlier_yellow_recoveries=report['production_recoveries'],
                new_yellow_rows=len(new_sources),new_yellow_paired=new_paired,
                new_yellow_recoveries=0,vital_pairs=vital_pairs,vital_observations=vital_observations)


def run_06348_gate():
    """Check new production XP coverage and preserve vital fill guard."""
    import numpy as np
    from bundle_06347_1328_data import xp_cases,PARTIALS,NATIVE
    from bundle_06347_1328_vitals import cases
    from small_reward import recognise
    from xp_exact17 import recognise_padded
    from vital_digits import exact_native_pair,recognise_vital_gray
    from vitals import _fill_from_mask,compatible_pair
    recovered=0;direct=0;controls=0;seen=set();sources=set()
    for source,row,digest in xp_cases():
        seen.add(digest);sources.add(source)
        small=recognise(row,'xp');padded=recognise_padded(row)
        require(all(v in (None,(299,13)) for v in (small,padded)),'1328 wrong XP')
        if source!=4:require(small==(299,13),'1328 direct XP coverage regression')
        recovered+=source in PARTIALS and small==(299,13)
        direct+=small==(299,13)
        wrong=row.copy();wrong[:,:,1]=wrong[:,:,0];wrong[:,:,2]=0
        for invalid in (np.zeros_like(row),row[:,24:],wrong,row[:,::-1]):
            require(recognise(invalid,'xp') is None and recognise_padded(invalid) is None,'1328 XP invalid control')
            controls+=1
    require(sources==set(PARTIALS+NATIVE) and len(seen)==9,'1328 XP denominator')
    counts=[0,0,0];vital_cases=0
    expected_pairs=[(260,387),(260,387),(259,387)]+[(255,380)]*2+[(195,380)]*6+[(57,380)]*4
    for i,kind,gray,masks in cases():
        pair=exact_native_pair(gray)
        require(pair==expected_pairs[i],'1328 native digit regression')
        fractions=[_fill_from_mask(mask) for mask in masks]
        require(recognise_vital_gray(gray,fractions[0]) is None,'1328 incompatible fill accepted')
        for j,fraction in enumerate(fractions):counts[j]+=int(compatible_pair(pair,fraction))
        vital_cases+=1
    require(vital_cases==15 and counts==[0,9,9],'1328 profile comparison denominator')
    return dict(xp_rows=len(sources),xp_distinct=len(seen),xp_direct=direct,
                xp_recovered_partials=recovered,xp_controls=controls,
                vital_cases=vital_cases,vital_profile_agreement=counts)


def run_06349_gate():
    """Production-only protection for the latest XP and live success cohorts."""
    import numpy as np
    from unittest.mock import patch
    from bundle_06347_1441_data import xp_cases,PARTIALS,NATIVE
    from bundle_06348_1457_chat import cases as chat_cases
    from bundle_06348_1457_vitals import cases as vital_cases
    from small_reward import recognise
    from xp_exact17 import recognise_fallback
    from tracker import configured_ocr_rows,parse
    from chat_style import CUSTOM_COLOURS
    from vital_digits import exact_native_pair,recognise_vital_gray
    from vitals import _fill_from_mask
    recovered=0;direct=0;controls=0;seen=set();sources=set()
    for source,row,digest in xp_cases():
        sources.add(source);seen.add(digest)
        small=recognise(row,'xp');fallback,_=recognise_fallback(row)
        require(all(v in (None,(559,25)) for v in (small,fallback)),'1441 wrong XP')
        if source in NATIVE or source in (1,3,7,9,10):
            require((559,25) in (small,fallback),'1441 XP coverage regression')
        recovered+=source in PARTIALS and (559,25) in (small,fallback)
        direct+=small==(559,25)
        wrong=row.copy();wrong[:,:,1]=wrong[:,:,0];wrong[:,:,2]=0
        for invalid in (np.zeros_like(row),row[:,24:],wrong,row[:,::-1]):
            require(recognise(invalid,'xp') is None and recognise_fallback(invalid)[0] is None,'1441 invalid XP control')
            controls+=1
    require(sources==set(PARTIALS+NATIVE) and len(seen)==10,'1441 XP denominator')
    chat_count=0
    with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=AssertionError('1457 native control invoked OCR')) as ocr:
        for source,kind,line,row in chat_cases():
            expected=('consumable','You','Spiritshot: No Grade',1,0) if kind=='shot' else parse(line)
            outcomes=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
            require(expected is not None and len(outcomes)==1 and outcomes[0][0]=='template_line'
                    and parse(outcomes[0][1])==expected,'1457 native chat regression')
            chat_count+=1
        require(not ocr.called,'1457 native control invoked OCR')
    require(chat_count==10,'1457 chat denominator')
    successes=misses=0
    for cohort,kind,pair,ends,gray,masks in vital_cases():
        require(exact_native_pair(gray)==pair,'1457 exact vital regression')
        fraction=_fill_from_mask(masks[0])
        expected=pair if cohort=='success' else None
        require(recognise_vital_gray(gray,fraction)==expected,'1457 production fill guard regression')
        successes+=cohort=='success';misses+=cohort!='success'
    require(successes==8 and misses==11,'1457 vital denominator')
    return dict(xp_rows=len(sources),xp_distinct=len(seen),xp_direct=direct,
                xp_recovered_partials=recovered,xp_controls=controls,
                native_chat_controls=chat_count,vital_successes=successes,vital_misses=misses)


def run_1538_gate():
    """Keep exact parser recoveries and reject incorrect disputed events."""
    from unittest.mock import patch
    from bundle_06348_1538_data import cases
    from tracker import configured_ocr_rows,parse
    from chat_style import CUSTOM_COLOURS
    from collections import Counter
    counts=Counter();seen=set()
    for source,kind,line,row,reads in cases():
        expected=parse(line)
        require(expected is not None,'1538 reference grammar')
        seen.add(source)
        with patch('tracker.tahoma_active',return_value=True),patch('tracker.single_ocr',side_effect=reads):
            outcomes=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
        require(len(outcomes)==1,'1538 duplicate or missing outcome')
        outcome,text=outcomes[0]
        accepted=outcome in ('line','template_line')
        if accepted:
            require(parse(text)==expected,'1538 wrong disputed event')
        else:
            require(outcome=='uncertain:'+('consumable' if kind=='shot' else kind),'1538 wrong review category')
            for vote in reads:require(vote in text,'1538 raw vote lost')
        if source in (1,4,6,11,15):
            require(accepted,'1538 known shot recovery regression')
        counts[kind+'_accepted' if accepted else kind+'_review']+=1
    require(seen=={1,2,3,4,5,6,7,8,11,14,15},'1538 denominator')
    return dict(rows=len(seen),outcomes=dict(counts))


def verify_final_chat_outcomes(records):
    """Check actual pipeline outcomes, not the number of successful OCR calls."""
    from tracker import parse
    counts=Counter();seen=set()
    for source,kind,line,reads,outcome,text,calls in records:
        require(source not in seen,'1609 duplicate source')
        seen.add(source)
        expected=parse(line)
        require(expected is not None,'1609 reference grammar')
        if outcome in ('line','template_line'):
            require(parse(text)==expected,'1609 wrong accepted event')
            counts[kind+'_accepted']+=1
        elif kind=='xp' and source in (4,12):
            require(outcome=='sp_partial' and text.startswith('You have acquired 25 SP; XP unknown.'),
                    '1609 wrong partial reward')
            counts['xp_partial']+=1
        elif kind=='shot' and source==1:
            require(outcome=='uncertain:consumable','1609 wrong review category')
            require(all(vote in text for vote in reads),'1609 raw vote lost')
            counts['shot_review']+=1
        else:require(False,'1609 known outcome lost')
        if not reads:
            require(outcome=='template_line' and calls==0,'1609 native control invoked OCR')
            counts['native_without_ocr']+=1
    require(seen==set(range(1,29)),'1609 evidence denominator')
    require(counts['adena_accepted']==12 and counts['xp_accepted']>=4 and
            counts['shot_accepted']>=9 and counts['native_without_ocr']==12,'1609 coverage regression')
    return dict(rows=len(seen),outcomes=dict(counts))


def run_1609_gate():
    from unittest.mock import patch
    from bundle_06348_1609_chat import cases
    from tracker import configured_ocr_rows
    from chat_style import CUSTOM_COLOURS
    records=[]
    for source,kind,line,row,reads in cases():
        with patch('tracker.tahoma_active',return_value=True),patch(
                'tracker.single_ocr',side_effect=reads or AssertionError('1609 native control invoked OCR')) as ocr:
            results=list(configured_ocr_rows([row],CUSTOM_COLOURS,use_templates=True))
            require(len(results)==1,'1609 duplicate or missing outcome')
            outcome,text=results[0]
            records.append((source,kind,line,reads,outcome,text,ocr.call_count))
    return verify_final_chat_outcomes(records)


def run_gate():
    tests=str(Path(__file__).resolve().parent/'tests')
    if tests not in sys.path:sys.path.insert(0,tests)
    from test_native_vital_1536 import CASES as earlier
    from test_native_vital_1633 import CASES as final
    from test_vital_miss_evidence import gray_for
    from vital_digits import decode,recognise_vital_gray
    from bundle_06345_1536_replay import run_bundle_1536
    from snapshot_06345_1621_loot_replay import run_snapshot_loot
    from bundle_06345_1633_replay import run_final_bundle
    final_report=run_final_bundle()
    for result in final_report['adena58'].values():
        require(result['candidate'] is None or result['candidate']==(58,),'final disputed Adena row')
    return dict(scope='Recorded foreground masks and synthetic invalid layouts; overlapping historical evidence possible, not live accuracy.',
                rewards=verify_reward_report(run_bundle_1536()),
                snapshot_loot=verify_loot_report(run_snapshot_loot(),5),
                final_loot=verify_loot_report(final_report['loot'],7),
                final_adena={k:v['outcome'] for k,v in final_report['adena58'].items()},
                vitals=verify_native_vitals((('1536',earlier),('1633',final)),gray_for,decode,recognise_vital_gray),
                release_06347=run_06347_gate(),release_06348=run_06348_gate(),release_06349=run_06349_gate(),snapshot_1538=run_1538_gate(),final_1609=run_1609_gate())


if __name__=='__main__':
    import json
    print(json.dumps(run_gate(),indent=2))
