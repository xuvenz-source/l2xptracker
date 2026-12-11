"""Bounded native recognition preview, never an event or OCR fallback.

Only scalar outcomes leave this object. No text, amounts, row data, reward
dispatch, persistence, or Tesseract subprocesses. Single-owner worker.
"""
from collections import Counter
from dataclasses import dataclass
import time
import numpy as np
from chat_style import row_group
from chat_native import recognise as native_reward, recognise_small_shot, reward_mask_reader
from small_reward import recognise as small_reward

MAX_ROWS=64
MAX_BATCH_PIXELS=2_000_000


@dataclass(frozen=True)
class ObservedRows:
    sequence:int
    generation:int
    received_at:float
    context:str
    rows:np.ndarray
    predecessor:np.ndarray=None
    continuity:int=None


def detached_rows(batch,context,rows,shift,*,continuity=None):
    if (not isinstance(rows,np.ndarray) or rows.dtype!=np.uint8 or rows.ndim!=4
            or rows.shape[-1]!=3 or not 10<=rows.shape[1]<=40
            or type(shift) is not int or not 0<shift<len(rows)-1
            or rows[-shift:].size>MAX_BATCH_PIXELS*3):
        raise ValueError('Invalid observed rows')
    owned=np.array(rows[-shift:],copy=True,order='C')
    owned.setflags(write=False)
    predecessor=None
    if continuity is not None:
        if type(continuity) is not int or continuity<0:
            raise ValueError('Invalid continuity token')
        if rows[-shift-1].size+owned.size>MAX_BATCH_PIXELS*3:
            raise ValueError('Observed rows and predecessor exceed pixel budget')
        predecessor=np.array(rows[-shift-1],copy=True,order='C')
        predecessor.setflags(write=False)
    return ObservedRows(batch.sequence,batch.generation,batch.received_at,context,owned,
                        predecessor,continuity)


def native_outcome(row,colours):
    group=row_group(row,colours)
    if group==('xp',) and colours.get('xp','').upper()=='#FF00FF':
        kind='xp'
    elif 'adena' in group and set(group)<={'adena','item'} and colours.get('adena','').upper()=='#FFFF00':
        kind='adena'
    elif group==('consumable',) and colours.get('consumable','').upper()=='#00AAFF':
        return 'consumable','candidate' if recognise_small_shot(row) else 'abstained'
    else:
        return 'other','not_evaluated'
    masks=reward_mask_reader(row,kind)
    a=small_reward(row,kind,_mask_for=masks)
    b=native_reward(row,kind,_mask_for=masks)
    if a is not None and b is not None:
        return kind,'agree' if a==b else 'conflict'
    return kind,'candidate' if a is not None or b is not None else 'abstained'


class NativeRowPreview:
    def __init__(self,colours,*,reader=native_outcome,limit=MAX_ROWS,clock=time.perf_counter):
        if type(limit) is not int or not 0<=limit<=MAX_ROWS:
            raise ValueError('Invalid preview budget')
        self.colours=dict(colours);self.reader=reader;self.limit=limit
        self.clock=clock;self.counts=Counter();self.elapsed=0.
        self.last_sequence=None

    def observe(self,delivery):
        if self.last_sequence is not None and delivery.sequence<=self.last_sequence:
            self.counts['duplicate_batches']+=1
            return
        self.last_sequence=delivery.sequence
        for row in delivery.rows:
            if self.counts['attempted_rows']>=self.limit:
                self.counts['budget_skipped_rows']+=1
                continue
            self.counts['attempted_rows']+=1
            start=self.clock()
            try:
                kind,outcome=self.reader(row,self.colours)
                if kind not in ('xp','adena','consumable','other') or outcome not in (
                        'agree','conflict','candidate','abstained','not_evaluated'):
                    raise ValueError('Invalid preview outcome')
                self.counts[kind+'_'+outcome]+=1
            except Exception:
                self.counts['reader_errors']+=1
            finally:
                self.elapsed+=max(0.,self.clock()-start)

    def report(self):
        return dict(counts=dict(self.counts),elapsed_ms=round(self.elapsed*1000,3),
                    row_budget=self.limit,scope='Native candidates only; no accepted rewards or OCR accuracy claim.')
