"""Session-local derived reports; the original event list remains authoritative.

Append-only fast path. Call invalidate after in-place historical corrections.
Changing a source list or truncating it automatically forces a rebuild.
Prices and party boundaries independently invalidate the affected accumulator.
"""
from decimal import getcontext
from history import count_kills
from party import PartyRewards, RosterMemo, periods_for, summarize_rewards
from consumable_costs import BatchPrices,clean_prices, accumulate_cost, summarize_cost
from loot_values import accumulate_loot, summarize_loot


def decimal_policy():
    ctx=getcontext()
    return (ctx.prec,ctx.rounding,ctx.Emin,ctx.Emax,ctx.clamp,tuple(ctx.traps.items()))


class PriceSnapshot:
    """Remember one ordered, immutable preference snapshot.

    Session prices are canonical strings. Preserve input order (aliases may
    collide), detect in-place edits, and bypass caching for unusual inputs.
    Decimal context participates because price normalization uses Decimal.
    """
    def __init__(self):
        self.key=None
        self.cleaned=None

    def get(self,raw):
        if type(raw) is not dict or not all(type(k) is str and type(v) is str for k,v in raw.items()):
            self.key=None;self.cleaned=None
            return clean_prices(raw)
        key=(tuple(raw.items()),decimal_policy())
        if key!=self.key:
            cleaned=clean_prices(raw)
            self.key=key;self.cleaned=cleaned
        return self.cleaned


class LiveStatistics:
    def __init__(self):
        self.invalidate()

    def invalidate(self):
        self.source=None
        self.offset=0
        self.kills=0
        self.cost_rows={}
        self.loot_rows={}
        self.cost_prices=None
        self.loot_prices=None
        self.cost_lookup=None;self.loot_lookup=None
        self.money_policy=None
        self.cost_snapshot=PriceSnapshot()
        self.loot_snapshot=PriceSnapshot()
        self.party=None
        self.roster_memo=RosterMemo()
        self.cost=None
        self.loot=None

    def update(self,events,cost_prices,loot_prices,periods):
        try:self._update(events,cost_prices,loot_prices,periods)
        except Exception:
            # Never reuse a partially updated accumulator after an error.
            self.invalidate()
            raise

    def _update(self,events,cost_prices,loot_prices,periods):
        if self.source is not events or len(events)<self.offset:
            self.invalidate()
            self.source=events
        # Canonical prices are normally tiny relative to the event history.
        cost_prices=self.cost_snapshot.get(cost_prices)
        loot_prices=self.loot_snapshot.get(loot_prices)
        policy=decimal_policy()
        monetary_context_changed=self.money_policy!=policy
        boundaries=[p['at'] for p in periods]
        delta=events[self.offset:]
        if delta:self.kills+=count_kills(delta)
        if monetary_context_changed or self.cost_prices!=cost_prices:
            self.cost_rows={}
            self.cost_prices=cost_prices
            self.cost_lookup=BatchPrices(cost_prices)
            accumulate_cost(self.cost_rows,cost_prices,events,lookup=self.cost_lookup)
            self.cost=summarize_cost(self.cost_rows)
        elif any(e[1]=='consumable' for e in delta):
            accumulate_cost(self.cost_rows,self.cost_prices,delta,lookup=self.cost_lookup)
            self.cost=summarize_cost(self.cost_rows)
        if monetary_context_changed or self.loot_prices!=loot_prices:
            self.loot_rows={}
            self.loot_prices=loot_prices
            self.loot_lookup=BatchPrices(loot_prices)
            accumulate_loot(self.loot_rows,loot_prices,events,lookup=self.loot_lookup)
            self.loot=summarize_loot(self.loot_rows)
        elif any(e[1]=='item' for e in delta):
            accumulate_loot(self.loot_rows,self.loot_prices,delta,lookup=self.loot_lookup)
            self.loot=summarize_loot(self.loot_rows)
        if self.party is None or self.party.boundaries!=boundaries:
            self.party=PartyRewards(periods)
            self.party.add(events)
        elif delta:self.party.add(delta)
        self.money_policy=policy
        self.offset=len(events)

    def party_report(self,periods,seconds):
        return summarize_rewards([(periods,seconds,self.party)],roster_memo=self.roster_memo)


def live_periods(app):
    return periods_for(dict(party_periods=getattr(app,'party_periods',[]),
                            party_members=getattr(app,'party_members',[])))
