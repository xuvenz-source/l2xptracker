"""Session-local derived reports; the original event list remains authoritative.

Append-only fast path. Call invalidate after in-place historical corrections.
Changing a source list or truncating it automatically forces a rebuild.
Prices and party boundaries independently invalidate the affected accumulator.
"""
from history import count_kills
from party import PartyRewards, periods_for, summarize_rewards
from consumable_costs import clean_prices, accumulate_cost, summarize_cost
from loot_values import accumulate_loot, summarize_loot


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
        self.party=None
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
        cost_prices=clean_prices(cost_prices)
        loot_prices=clean_prices(loot_prices)
        boundaries=[p['at'] for p in periods]
        delta=events[self.offset:]
        self.kills+=count_kills(delta)
        if self.cost_prices!=cost_prices:
            self.cost_rows={}
            self.cost_prices=cost_prices
            accumulate_cost(self.cost_rows,cost_prices,events)
            self.cost=summarize_cost(self.cost_rows)
        elif any(e[1]=='consumable' for e in delta):
            accumulate_cost(self.cost_rows,cost_prices,delta)
            self.cost=summarize_cost(self.cost_rows)
        if self.loot_prices!=loot_prices:
            self.loot_rows={}
            self.loot_prices=loot_prices
            accumulate_loot(self.loot_rows,loot_prices,events)
            self.loot=summarize_loot(self.loot_rows)
        elif any(e[1]=='item' for e in delta):
            accumulate_loot(self.loot_rows,loot_prices,delta)
            self.loot=summarize_loot(self.loot_rows)
        if self.party is None or self.party.boundaries!=boundaries:
            self.party=PartyRewards(periods)
            self.party.add(events)
        elif delta:self.party.add(delta)
        self.offset=len(events)

    def party_report(self,periods,seconds):
        return summarize_rewards([(periods,seconds,self.party)])


def live_periods(app):
    return periods_for(dict(party_periods=getattr(app,'party_periods',[]),
                            party_members=getattr(app,'party_members',[])))
