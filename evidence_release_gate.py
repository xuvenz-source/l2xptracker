"""Offline release checks on retained 0.63.45 evidence; no live authority.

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
                vitals=verify_native_vitals((('1536',earlier),('1633',final)),gray_for,decode,recognise_vital_gray))


if __name__=='__main__':
    import json
    print(json.dumps(run_gate(),indent=2))
