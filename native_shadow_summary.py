"""Read-only native shadow summaries from one detached counter snapshot."""
MODES=('baseline','composition')
OUTCOMES=('agree','disagree','unconfirmed','abstain')
TRANSITIONS=('both_agree','both_disagree','both_abstain','baseline_only','composition_only')


def summarize(counts):
    """Distinguish accepted controls from withheld comparisons.

    Old or inconsistent snapshots never yield inferred cohort abstentions.
    Counts describe comparisons, not unique events or measured accuracy.
    """
    profiles={}
    for profile,prefix,fields in (
            ('green_singular','native_composition_item_',('full',)),
            ('yellow_singular','native_composition_adena_',('full',)),
            ('green_stack','native_stack_composition_',('full','quantity'))):
        invalid=[]
        def value(key):
            n=counts.get(prefix+key,0)
            if type(n) is not int or n<0:
                invalid.append('invalid_counter')
                return 0
            return n
        accepted,withheld=(value('cohort_'+c) for c in ('accepted','withheld'))
        completed=accepted+withheld
        errors=value('error')
        metrics={};consistent=True
        for field in fields:
            suffix='' if len(fields)==1 else field+'_'
            transitions={k:value(suffix+'transition_'+k) for k in TRANSITIONS}
            modes={}
            for mode in MODES:
                outcomes={k:value(mode+'_'+suffix+k) for k in OUTCOMES}
                observed=sum(outcomes.values())
                candidates=observed-outcomes['abstain']
                a=accepted-outcomes['agree']-outcomes['disagree']
                w=withheld-outcomes['unconfirmed']
                valid=observed==completed and a>=0 and w>=0 and a+w==outcomes['abstain']
                consistent=consistent and valid
                modes[mode]=dict(outcomes=outcomes,observations=observed,candidates=candidates,
                    accepted_abstentions=a if valid else None,
                    withheld_abstentions=w if valid else None)
            total=sum(transitions.values())
            b=modes['baseline'];c=modes['composition']
            both=transitions['both_agree']+transitions['both_disagree']
            consistent=consistent and total==completed and (
                both+transitions['baseline_only']==b['candidates'] and
                both+transitions['composition_only']==c['candidates'])
            metrics[field]=dict(modes=modes,transitions=transitions)
        consistent=consistent and not invalid
        if not consistent:
            for metric in metrics.values():
                for mode in metric['modes'].values():
                    mode['accepted_abstentions']=None
                    mode['withheld_abstentions']=None
        profiles[profile]=dict(completed=completed,accepted_controls=accepted,
            withheld_rows=withheld,errors=errors,consistent=consistent,fields=metrics)
    return dict(schema=1,profiles=profiles,
        scope='Current-process diagnostic comparisons only. Accepted controls are existing decisions, not ground truth. Withheld candidates remain unconfirmed. Cohorts may overlap, repeat or omit early native returns. No cross-profile total or accuracy claim.')
