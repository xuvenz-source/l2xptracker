"""Passive screen-only Lineage II farming tracker. Windows desktop prototype."""
import csv, os, queue, re, shutil, threading, time, sys
from collections import Counter
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog, colorchooser
import numpy as np
from PIL import Image, ImageTk
import mss
import pytesseract
from window_focus import Windows, capture_region, BACKGROUND_WAIT
import settings
from hud import Hud, WIDTH, HEIGHT, safe_position, hud_position
from globe_hud import GlobeHud
from session_pause import PauseGate
from review import ReviewQueue, ReviewGroups, candidates, review_fields, correction_message, effective_category, currency_message
from history import Archive, new_id, now, snapshot, totals_for, review_queue, rate
from live_statistics import LiveStatistics, live_periods
from table_updates import sync_rows, row_id
from consumable_costs import key as cost_key, price as validate_price, load_prices, save_prices, clean_prices, cost_report, cost_summary, money, write_cost_csv
from loot_values import load_loot_prices, save_loot_prices, loot_report, loot_summary, unit_label, write_loot_csv
from history_ui import HistoryWindow
from runtime_ocr import configure_ocr
from version import VERSION,BUILD_CHANNEL
from diagnostics import setup_diagnostics, diagnostic
from performance_stats import performance
from inbox_processing import drain_inbox
from presentation_guard import PresentationGuard
from worker_lifecycle import signal_end
from diagnostic_ui import DiagnosticActions
from appearance import Appearance, Dashboard, ProgressRing, PrestigeMark, save_appearance
from prestige_dashboard import PrestigeCards,PrestigeTrend,SessionPanel,RecentLoot,SidebarOrnament,personal_loot
from status_strip import StatusStrip
from preferences import load_focus_pause, save_focus_pause, load_auto_update, save_auto_update, load_hud_opacity, save_hud_opacity, HUD_OPACITY_MIN, HUD_OPACITY_MAX, HUD_OPACITY_DEFAULT, load_hud_net_adena, save_hud_net_adena
from party_setup_ui import PartySetup
from update_ui import UpdateUI
from preferences import load_backup_retention,save_backup_retention,load_numeric_templates,save_numeric_templates,load_update_channel,save_update_channel
from numeric_templates import recognise as recognise_numeric, strict_adena, strict_reward
from chat_native import recognise as recognise_native_chat, recognise_small_shot
from experimental_tahoma import compare_chat,ENABLED as TAHOMA_EXPERIMENT,initialise as initialise_tahoma,active as tahoma_active,set_active as set_tahoma_active
from ocr_evidence import OcrEvidence, png as evidence_png
from scroll_ui import ScrollPage,table_scroll
from player_ui import PlayerStatus
from region_editor import RegionEditor,OverlayRegionEditor,draft_regions,calibration_data
from leveling import save_status,binding_for
from sp_forecast import clean_anchor
from hud_pair import HudPair,load_loot_position,load_main_position,load_vitals_position,load_position
from drop_targets import load as load_drop_targets
from drop_ui import DropEditor,CropWindow,OverlayCropWindow
import monster_library as monsters
from monster_ui import MonsterLibraryWindow,KillReviewWindow
from preferences import write_preference
from vitals import DISPLAY_MODES,display_value
from vital_globes import globe_rectangles
from ornate_globe import render_globe
from hud_layout import WIDGETS, PRESETS, ROW_OPTIONS, PROGRESSION, LOOT, VITALS, panel_config, main_config, row_choice, row_settings, clean as clean_hud, load as load_hud, save as save_hud, geometry as hud_geometry
from hud import rate_text
from chat_style import TEXT_SIZES, DEFAULT_COLOURS, CUSTOM_COLOURS, LABELS, load_style, save_style, validate_style, pixel_masks, row_group, row_alignment, aligned_rows, bottom_clipped
from party import roster, display_rows as party_rows, summary_text as party_summary, load_current_party, remember_party


def parse(line):
    s = re.sub(r'\s+', ' ', line).strip(' .,;:|')
    # Only correct known word-level errors, never guess XP or SP digits.
    s = re.sub(r'^You haye (?=acquired |obtained |earned |used )', 'You have ', s, flags=re.I)
    # Observed personal Adena prefix typo. Limit correction to the complete
    # currency sentence, preserving every digit and rejecting damaged amounts.
    s = re.sub(r'^You heave (?=(?:obtained|earned|eamed) [0-9]+(?:,[0-9]{3})* Adena$)', 'You have ', s, flags=re.I)
    n = r'(\d[\d,]*)'
    def num(t): return int(t.replace(',', ''))
    m = re.fullmatch(r'You have acquired '+n+r' XP and '+n+r' SP', s, re.I)
    if m: return ('xp', 'You', 'XP / SP', num(m[1]), num(m[2]))
    m = re.fullmatch(r'(You have|[\w\-]+ has) (?:obtained|earned|eamed) ([0-9]+(?:,[0-9]{3})*) Adena', s, re.I)
    if m:
        who='You' if m[1].lower()=='you have' else m[1].rsplit(' ',1)[0]
        return ('adena',who,'Adena',num(m[2]),0)
    m = re.fullmatch(r'(You have|[\w\-]+ has) (obtained|earned|eamed) (.+)', s, re.I)
    if m:
        who = 'You' if m[1].lower() == 'you have' else m[1].rsplit(' ',1)[0]
        earned=m[2].lower()!='obtained'
        item = m[3].strip(); qty = 1
        # A malformed cash amount must never become an item drop, regardless
        # of whether the client says obtained or earned.
        if currency_message(s) or re.fullmatch(r'Adena',item,re.I):return None
        # These explicit quantity formats are provisional, not confirmed in C1.
        for pat, reverse in [(r'(\d[\d,]*) (.+)',False),(r'(.+?)\s*\(\s*(?:x\s*)?(\d[\d,]*)\s*\)',True),(r'(.+?)\s+x\s*(\d[\d,]*)',True)]:
            q = re.fullmatch(pat,item,re.I)
            if q:
                item, qty = (q[1],num(q[2])) if reverse else (q[2],num(q[1])); break
        if item.lower() == 'adena': return None
        # Quest rewards use the earned prefix and may share Adena's colour.
        # Require a plausible item name, not a bare amount or damaged currency.
        if earned and (not re.match(r'[A-Za-z]',item) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9 '’().:\-]*",item) or re.search(r'\b(?:Aden[aoe]?|Ad[ec]na|Aden4)\b',item,re.I)):return None
        return ('item',who,item,qty,0)
    # The blue message reports an activation, not necessarily the number of shots consumed.
    m = re.fullmatch(r'(?:Use|You have used) (.+)', s, re.I)
    if m:
        item=m[1].strip()
        # Reject damaged grade words rather than creating fictitious consumables.
        if re.match(r'(?:Blessed\s+)?(?:Soulshot|Spiritshot)\s*:',item,re.I):
            if not re.fullmatch(r'(?:Blessed\s+)?(?:Soulshot|Spiritshot)\s*:\s*(?:No|[DCSBA]) Grade',item,re.I):return None
        if item: return ('consumable','You',item,1,0)
    return None


def colour_masks(rgb, threshold=140, contrast=75):
    r,g,b=np.moveaxis(rgb.astype(np.int16),-1,0)
    return {
        'xp': (np.minimum(r,b)>threshold)&(np.minimum(r,b)-g>contrast),
        'adena': (np.minimum(r,g)>threshold)&(np.minimum(r,g)-b>contrast),
        'item': (g>threshold)&(g-np.maximum(r,b)>contrast),
        'consumable': (b>threshold)&(g>threshold-50)&(np.minimum(g,b)-r>contrast)&(b-g>15),
    }


def colour_category(rgb):
    masks=colour_masks(rgb)
    counts=sorted(((int(m.sum()),k) for k,m in masks.items()),reverse=True)
    if counts[0][0]<24 or counts[0][0]<2*counts[1][0]:return None
    return counts[0][1]


def mask(rgb):
    r,g,b = np.moveaxis(rgb.astype(np.int16),-1,0)
    return (r>145)&(g>125)&(r-b>15)&(g-b>10)


def rows_of(rgb,pitch):
    m = mask(rgb)
    for coloured in colour_masks(rgb).values():m |= coloured
    n = len(m)//pitch
    return m[:n*pitch].reshape(n,pitch,m.shape[1])


def overlap(old,new):
    # Compare the physical rows, not global text hashes. Repeated lines count
    # independently when their movement can be observed.
    n=len(old); scores=[]
    if n != len(new) or n<3: return None
    for shift in range(n-1):
        a,b=old[shift:],new[:n-shift]
        ca=a.sum(axis=(1,2)); cb=b.sum(axis=(1,2)); shared=(a&b).sum(axis=(1,2))
        active=(ca+cb)>24
        if active.sum()<2: continue
        dice=2*shared[active]/(ca[active]+cb[active])
        score=float(np.mean(dice))
        if score>=.68 and (dice>=.55).mean()>=.75: scores.append((shift,score))
    if not scores: return None
    best=max(s for _,s in scores)
    return min(k for k,s in scores if s>=best-.07)


def yellow_strength(rgb):
    r,g,b=np.moveaxis(rgb.astype(np.int16),-1,0)
    return np.minimum(r,g)-b


def row_images(rgb):
    # Isolate yellow loot text by colour contrast before thresholding.
    y=yellow_strength(rgb)
    yellow=(y>105)&(rgb[:,:,0]>155)&(rgb[:,:,1]>155)
    is_yellow=yellow.sum()>35
    if is_yellow:
        img=np.where(y>105,0,255).astype(np.uint8)
    else:
        img=np.where(mask(rgb),0,255).astype(np.uint8)
    return img,is_yellow


def padded(im,scale=4,nearest=False):
    im=np.pad(im,((8,8),(12,12)),constant_values=255)
    return Image.fromarray(im).resize((im.shape[1]*scale,im.shape[0]*scale),Image.Resampling.NEAREST if nearest else Image.Resampling.LANCZOS)


def single_ocr(im,config='--psm 7',nearest=False):
    with performance.timed('chat_ocr_call'):
        return pytesseract.image_to_string(padded(im,nearest=nearest),config=config,timeout=5).strip()


def adena_like(line):
    return bool(re.search(r'\b(?:earned|eamed|ear[nm]ed)\b|\badena\b',line,re.I))


def xp_like(line):
    return bool(re.search(r'\bacquired\b|(?<=[0-9\s])XP\s*and(?=\s|[0-9])',line,re.I))


# Known OCR punctuation after introductory words; never accept a digit
# suffix of a malformed token such as S67, 8.67 or 86/7.
XP_TOKEN_START=r'(?:^|(?<=\s)|(?<=®)|(?<=[A-Za-z]\.))'

def xp_numeric_candidate(line):
    # Only use this in the XP retry path, which is gated by xp_like(first).
    # Ignore damaged introductory words, but require both numeric fields and
    # the XP/and/SP labels. SF is a known OCR substitution for SP. Never
    # substitute or invent digits; malformed numbers yield no vote.
    n = r'([0-9]+(?:,[0-9]{3})*)'
    # OCR can merge adjacent words (XPand9SP), and capture a small stray
    # glyph after the sentence punctuation. Only allow a single isolated
    # digit or x after explicit punctuation, not arbitrary trailing text.
    # Do not remove any characters from either numeric field.
    tail = r'(?:\s*[.,;:]+(?:\s+[0-9x])?\s*[.,;:]*)?\s*$'
    m = re.search(XP_TOKEN_START+n+r'\s*XP\s*and\s*'+n+r'\s*S[PF]'+tail,line.strip(),re.I)
    if not m: return None
    prefix=line.strip()[:m.start(1)].strip()
    if prefix and re.search(r'(?:^|\s)[0-9,./?&+-]+$',prefix):return None
    return tuple(int(x.replace(',', '')) for x in m.groups())


def verified_xp(reads):
    valid=[v for t in reads if (v:=xp_numeric_candidate(t)) is not None]
    if len(valid)<2 or len(set(valid))!=1: return None
    return valid[0]


def xp_retry(row, first):
    # Compare numeric pairs rather than requiring a perfect sentence in each
    # retry. Failed reads are abstentions; contradictory pairs require review.
    r,g,b=np.moveaxis(row.astype(np.int16),-1,0)
    reads=[]
    for threshold in (90,110,130):
        m=(r>threshold)&(g>threshold-15)&(r-b>15)&(g-b>10)
        reads.append(single_ocr(np.where(m,0,255).astype(np.uint8)))
        votes={v for t in [first,*reads] if (v:=xp_numeric_candidate(t)) is not None}
        if len(votes)>1: return None,reads
        if len(reads)>=2:
            pair=verified_xp([first,*reads])
            if pair is not None:
                return f'You have acquired {pair[0]} XP and {pair[1]} SP.',reads
    return None,reads



def sp_numeric_candidate(line):
    # In a row already identified as an XP/SP message, SP may be readable
    # even when the XP amount or its label is damaged. Never guess digits.
    m=re.search(r'and\s*([0-9]+(?:,[0-9]{3})*)\s*S[PF](?:\s*[.,;:]+(?:\s+[0-9x])?\s*[.,;:]*)?\s*$',line.strip(),re.I)
    return int(m[1].replace(',', '')) if m else None


def recover_sp_only(reads):
    votes=[v for t in reads if (v:=sp_numeric_candidate(t)) is not None]
    if len(votes)<2 or len(set(votes))!=1:
        return None
    evidence=' | '.join(t or '(blank)' for t in reads)
    return ('sp_partial',f'You have acquired {votes[0]} SP; XP unknown. [XP conflict or unreadable: {evidence}]')


def recover_sp_conflict(row, first, reads):
    """Resolve SP-only disagreement from this row, never from adjacent events.

    XP is retained only if every valid pair agrees on it. SP needs at least
    two matching votes against exactly one dissent after additional passes.
    For a 2:1 result require at least four attempts (one unreadable).
    Preserve all readings for the review/export log.
    """
    votes=[v for t in [first,*reads] if (v:=xp_numeric_candidate(t)) is not None]
    if len(votes)<2 or len({v[0] for v in votes})!=1 or len({v[1] for v in votes})<2:
        return None
    r,g,b=np.moveaxis(row.astype(np.int16),-1,0)
    extra=[]
    for threshold,nearest in ((115,True),(145,False)):
        m=(r>threshold)&(g>threshold-15)&(r-b>15)&(g-b>10)
        extra.append(single_ocr(np.where(m,0,255).astype(np.uint8),nearest=nearest))
    all_reads=[first,*reads,*extra]
    votes=[v for t in all_reads if (v:=xp_numeric_candidate(t)) is not None]
    if len({v[0] for v in votes})!=1:
        return recover_sp_only(all_reads) or ('uncertain',f'{first} [XP retry: {" | ".join(t or "(blank)" for t in [*reads,*extra])}]')
    xp=votes[0][0]
    counts=Counter(v[1] for v in votes)
    sp,n=counts.most_common(1)[0]
    evidence=' | '.join(t or '(blank)' for t in all_reads)
    if n>=2 and sum(counts.values())-n==1 and (n>=3 or len(all_reads)>=4):
        return ('xp_recovered',f'You have acquired {xp} XP and {sp} SP. [SP majority: {evidence}]')
    return ('xp_partial',f'You have acquired {xp} XP; SP unknown. [SP conflict: {evidence}]')


def parse_xp_resolution(kind,line):
    if kind=='xp_recovered':
        return parse(line.split(' [SP majority: ',1)[0])
    if kind=='xp_partial':
        m=re.match(r'^You have acquired ([0-9]+) XP; SP unknown\. \[SP conflict: ',line)
        if m: return ('xp','You','XP / SP',int(m[1]),None)
    if kind=='sp_partial':
        m=re.match(r'^You have acquired ([0-9]+) SP; XP unknown\. \[XP conflict or unreadable: ',line)
        if m: return ('xp','You','XP / SP',None,int(m[1]))
    return None


def verified_amount(reads, event=None):
    # Blank/non-numeric reads are failures, not votes. Never majority-vote
    # over a conflicting valid numeric reading.
    valid=[int(t) for t in reads if re.fullmatch(r'[0-9]+',t)]
    if len(valid)<2 or len(set(valid))!=1:
        return None
    if event is not None and (event[0]!='adena' or event[3]!=valid[0]):
        return None
    return valid[0]


def adena_numeric_retry(raw, event):
    y=yellow_strength(raw)
    config='--psm 7 -c tessedit_char_whitelist=0123456789'
    reads=[]
    for threshold in (90,120,65,105):
        crop=np.where(y>threshold,0,255).astype(np.uint8)
        reads.append(single_ocr(crop,config=config))
        valid={int(t) for t in reads if re.fullmatch(r'[0-9]+',t)}
        if len(valid)>1 or (event is not None and valid and (event[0]!='adena' or event[3] not in valid)):
            return None,reads
        if len(reads)>=2:
            amount=verified_amount(reads,event)
            if amount is not None:
                return amount,reads
    return None,reads


def repeated_row_indices(processed):
    # Compare adjacent line images, not recognised text. Similar-looking rows
    # are a signal to isolate OCR, never a reason to merge drop events.
    repeated=set()
    for i in range(1,len(processed)):
        a,ay=processed[i-1]; b,by=processed[i]
        if ay!=by: continue
        a=a<128; b=b<128
        total=int(a.sum()+b.sum())
        if total>=48 and 2*int((a&b).sum())/total>=.72:
            repeated.update((i-1,i))
    return repeated


def legacy_ocr_rows(rows):
    # Map OCR words back to fixed row positions, even when a row is omitted.
    processed=[row_images(row) for row in rows]
    h,w=rows.shape[1:3]; step=h+28
    sheet=np.full((len(rows)*step+10,w+24),255,np.uint8)
    for i,(im,is_yellow) in enumerate(processed):
        if not is_yellow: sheet[14+i*step:14+i*step+h,12:12+w]=im
    scale=4
    big=Image.fromarray(sheet).resize((sheet.shape[1]*scale,sheet.shape[0]*scale),Image.Resampling.LANCZOS)
    data=pytesseract.image_to_data(big,config='--psm 6',output_type=pytesseract.Output.DICT,timeout=10)
    lines=[[] for _ in rows]
    for word,top,height in zip(data['text'],data['top'],data['height']):
        if word.strip():
            idx=int((top+height/2)/scale//step)
            if 0<=idx<len(lines): lines[idx].append(word)
    repeats=repeated_row_indices(processed)
    for i,(row,(im,is_yellow),words) in enumerate(zip(rows,processed,lines)):
        batch=' '.join(words)
        # Yellow lines already use isolated OCR. For beige repeated lines,
        # bypass the shared OCR sheet, which can join neighbouring glyphs.
        # Recover missing/malformed XP rows with the same isolated pass.
        isolated=is_yellow or i in repeats or len(rows)==1 or (not batch and (im<128).sum()>24) or (xp_like(batch) and not parse(batch))
        first=single_ocr(im) if isolated else batch
        event=parse(first)
        if is_yellow and adena_like(first) and not (event and event[0]=='item'):
            # The amount is normally the penultimate word. Read just that word
            # with a numeric alphabet, independent of full-line language OCR.
            cols=np.flatnonzero((im<128).any(axis=0))
            groups=np.split(cols,np.where(np.diff(cols)>3)[0]+1)
            phrase=re.fullmatch(r'You have (?:earned|eamed) (.+) Adena[.,]?',first,re.I)
            if phrase and len(groups)==5 and all(len(g) for g in groups):
                g=groups[-2]; x0,x1=int(g[0]),int(g[-1])+1
                raw=row[:,x0:x1]
                amount,reads=adena_numeric_retry(raw,event)
                if amount is not None:
                    yield ('line',f'You have earned {amount} Adena.'); continue
                yield ('uncertain',f"{first} [numeric OCR: {' | '.join(t or '(blank)' for t in reads)}]"); continue
            # When the word boundaries cannot be located, require two readings.
            alt=single_ocr(np.where(mask(row),0,255).astype(np.uint8)); alt_event=parse(alt)
            if event and event==alt_event:
                yield ('line',first); continue
            yield ('uncertain',f'{first} [alternative: {alt}]'); continue
        if is_yellow and event and event[0]=='item' and re.search(r'\b(?:earned|eamed)\b',first,re.I):
            alt=single_ocr(np.where(mask(row),0,255).astype(np.uint8))
            if parse(alt)==event:yield ('line',first)
            else:yield ('uncertain',f'{first} [alternative: {alt}]')
            continue
        if is_yellow and not event:
            alt=single_ocr(np.where(mask(row),0,255).astype(np.uint8)); alt_event=parse(alt)
            # Do not assume an unrecognised yellow message is a valid drop.
            yield ('uncertain',f'{first} [alternative: {alt}]'); continue

        # A repeated XP row receives independent verification even when its
        # initial isolated reading parses. A malformed batch is only a hint
        # that this row is XP, never a numeric vote from a neighbouring line.
        xp_hint=xp_like(first) or xp_like(batch)
        if not is_yellow and xp_hint and (not event or (i in repeats and event[0]=='xp') or (isolated and not parse(batch) and event[0]=='xp')):
            corrected,reads=xp_retry(row,first)
            if corrected:
                yield ('line',corrected); continue
            resolution=recover_sp_conflict(row,first,reads) or recover_sp_only([first,*reads])
            if resolution:
                yield resolution; continue
            yield ('uncertain',f"{first} [XP retry: {' | '.join(t or '(blank)' for t in reads)}]"); continue
        if not first and isolated and (batch or i in repeats):
            yield ('uncertain',f'Isolated row unreadable [batch hint: {batch or "(blank)"}]'); continue
        if first:
            yield ('uncertain' if not event and (adena_like(first) or xp_like(first)) else 'line',first)

def colour_ocr_row(row,category):
    # Each read is isolated from the background and other message colours.
    reads=[]
    for threshold,contrast,nearest in ((140,75,False),(115,60,True),(165,95,False)):
        m=colour_masks(row,threshold,contrast)[category]
        reads.append(single_ocr(np.where(m,0,255).astype(np.uint8),nearest=nearest))
    votes=[parse(s) for s in reads]
    # Yellow was the old loot colour. Preserve verified legacy yellow item drops.
    allowed={category} if category!='adena' else {'adena','item'}
    valid=[e for e in votes if e and e[0] in allowed]
    if category=='xp':
        pairs=[v for s in reads if (v:=xp_numeric_candidate(s)) is not None]
        if len(pairs)>=2 and len(set(pairs))==1:
            x,sp=pairs[0]
            if x>0:return ('line',f'You have acquired {x} XP and {sp} SP.')
        partial=recover_sp_only(reads)
        if partial:return partial
    elif len(valid)>=2 and len(set(valid))==1 and valid[0][3]>0:
        return ('line',reads[votes.index(valid[0])])
    # Keep the category even if the text was completely unreadable.
    return ('uncertain:'+category, f'{reads[0] or "(blank)"} [colour OCR: {" | ".join(s or "(blank)" for s in reads[1:])}]')


def ocr_rows(rows):
    # Keep physical order and the original OCR path for uncustomised clients.
    # Legacy beige skill/activation messages do not parse as consumable use.
    start=0
    for i,row in enumerate(rows):
        category=colour_category(row)
        if category is None:continue
        if i>start:yield from legacy_ocr_rows(rows[start:i])
        yield colour_ocr_row(row,category)
        start=i+1
    if start<len(rows):yield from legacy_ocr_rows(rows[start:])


def xp_field_candidate(text):
    # Reject numeric suffixes of damaged tokens and split numeric fields.
    m=re.search(XP_TOKEN_START+r'([0-9]+(?:,[0-9]{3})*)\s*XP\s*and(?=\s|[0-9&©?])',text.strip(),re.I)
    if not m:return None
    prefix=text.strip()[:m.start(1)].strip()
    if prefix and re.search(r'(?:^|\s)[0-9,./?&+-]+$',prefix):return None
    value=int(m[1].replace(',',''))
    return value if value>0 else None

def configured_xp_resolution(row,reads,read= None):
    if read is None:read=single_ocr
    # A second independent preprocessing family is particularly useful for
    # magenta text, where exact RGB thresholds can fragment thin digits.
    # Keep any conflicting *valid* values in the evidence: never outvote XP.
    def fields():
        x=[v for text in reads if (v:=xp_field_candidate(text)) is not None]
        sp=[v for text in reads if (v:=sp_numeric_candidate(text)) is not None]
        return x,sp
    def agreed(v):return v[0] if len(v)>=2 and len(set(v))==1 else None
    x,sp=fields()
    if agreed(x) is None or agreed(sp) is None:
        if colour_category(row)=='xp':
            for threshold,contrast in ((110,72),(170,110)):
                m=colour_masks(row,threshold=threshold,contrast=contrast)['xp']
                reads.append(read(np.where(m,0,255).astype(np.uint8)))
            x,sp=fields()
    xv,sv=agreed(x),agreed(sp)
    evidence=' | '.join(text or '(blank)' for text in reads)
    if xv is not None and sv is not None:
        return 'line',f'You have acquired {xv} XP and {sv} SP.'
    if xv is not None:
        return 'xp_partial',f'You have acquired {xv} XP; SP unknown. [SP conflict: {evidence}]'
    if sv is not None:
        return 'sp_partial',f'You have acquired {sv} SP; XP unknown. [XP conflict or unreadable: {evidence}]'
    return None

def recover_adena_digits(row,reads,read_number):
    """Conservative second opinion for known 6/8 and 7/slash ambiguities.

    Never accept a number from a guessed string. Require the complete
    personal earned-Adena word shapes and a strict match at both thresholds.
    Conflicts beyond 6/8 substitutions stay in review.
    """
    try:result=strict_adena(row)
    except Exception:
        diagnostic('Adena digit verification failed',exc_info=True);return None
    if result is None:return None
    value,crop=result
    events=[e for text in reads if (e:=parse(text)) is not None]
    if any(e[0]!='adena' or e[1]!='You' for e in events):return None
    valid={e[3] for e in events}
    # Observed live OCR damage: G/6 and $/5. These strings only trigger
    # verification; the amount must come from strict pixel templates AND
    # both isolated numeric OCR passes, never from character replacement.
    damaged=[]
    for text in reads:
        m=re.fullmatch(r'You have (?:earned|obtained|eamed) ([0-9G$]+) Adena[.,]?',text.strip(),re.I)
        if m and re.search(r'[G$]',m[1],re.I):damaged.append(m[1])
    if damaged:
        if valid-{value}:return None
        if not all(t.upper().replace('G','6').replace('
    if valid and value not in valid:return None
    def close(other):
        a,b=str(value),str(other)
        return len(a)==len(b) and all(x==y or {x,y}=={'6','8'} for x,y in zip(a,b))
    if any(not close(v) for v in valid):return None
    if not valid and not any(re.search(r'\d[/]|[/]\d|\b(?:earned|obtained|eamed)\s+/\s*Adena\b',text,re.I) for text in reads):return None
    # Numeric-only OCR provides an independent check before settling a
    # valid 6/8 conflict or accepting a field containing a damaged slash.
    try:
        results=[read_number(crop,nearest) for nearest in (True,False)]
    except Exception:return None
    return value if all(x==str(value) for x in results) else None

def slash_reward_tokens(text):
    """Damaged numeric fields, not slash characters elsewhere in the line."""
    xp=re.search(r'(?<!\S)([0-9/]+)\s*XP\s*and\b',text.strip(),re.I)
    sp=re.search(r'\band\s*([0-9/]+)\s*S[PF]\b',text.strip(),re.I)
    return tuple(m[1] if m and '/' in m[1] else None for m in (xp,sp))

def recover_xp_slash(row,reads,read_number):
    # A slash is a trigger, not a digit vote. Only the complete verified Large
    # word/glyph shapes at both thresholds can propose an amount.
    damaged=[slash_reward_tokens(text) for text in reads]
    if not any(any(fields) for fields in damaged):return None
    try:result=strict_reward(row,'xp')
    except Exception:
        diagnostic('XP slash digit verification failed',exc_info=True);return None
    if result is None:return None
    values,crops=result
    # Do not override any valid conflicting number, even if it occurs once.
    for text in reads:
        event=parse(text)
        if event and event[0]!='xp':return None
    for index,candidate in enumerate((xp_field_candidate,sp_numeric_candidate)):
        value=values[index];votes=[v for text in reads if (v:=candidate(text)) is not None]
        if any(v!=value for v in votes):return None
        hints=[fields[index] for fields in damaged if fields[index] is not None]
        if len(votes)>=2:continue
        # Only accept the specific 7/slash ambiguity, with the remaining digits
        # unchanged. This comparison never supplies the output amount.
        if not hints or not any(t.replace('/','7')==str(value) for t in hints):return None
        try:
            if not all(read_number(crops[index],nearest)==str(value) for nearest in (True,False)):return None
        except Exception:return None
    return values

def recover_no_grade_soulshot(reads):
    """Recover observed OCR aliases only, from a blue consumable row.

    Require two complete independently preprocessed messages supporting the
    same activation. Do not infer a damaged item, arbitrary grade or prefix.
    A conflicting valid message or an explicit different grade blocks recovery.
    """
    votes=0;non_ao=0
    for raw in reads:
        text=re.sub(r'\s+',' ',raw).strip(' .,;:|')
        event=parse(text)
        if event is not None:
            if event[0]!='consumable' or event[1]!='You' or event[2].casefold()!='soulshot: no grade' or event[3]!=1:return None
            votes+=1;non_ao+=1;continue
        if re.fullmatch(r'Use Soulshot:\s*(?:No Grads|Ne Grace|(?:Ni|Nio|Ho|Wo|Heo) Grade)',text,re.I):
            votes+=1;non_ao+=1
        elif re.fullmatch(r'Use Soulshot:\s*(?:Ao|Wis) Grade',text,re.I):
            # Ao and Wis are weaker observed aliases. Require another
            # independently preprocessed, stronger No-grade-like reading.
            # A damaged prefix (e.g. Lise) never supplies a vote.
            votes+=1
        elif re.search(r'\b(?:Blessed\s+)?(?:Soulshot|Spiritshot)\s*:\s*[DCSBA]\b',text,re.I):
            return None
        elif re.search(r'\b(?:Blessed\s+Soulshot|Spiritshot)\b',text,re.I):
            return None
    return 'Use Soulshot: No Grade.' if votes>=2 and non_ao>=1 else None

def recover_blue_diamond_recipe(reads):
    """Resolve the observed C/D disagreement without general item-name guessing."""
    canonical='You have obtained Recipe: Blue Diamond Necklace.'
    alias='You have obtained Recipe: Blue Ciamond Necklace.'
    if len(reads)!=3:return None
    normalized=[re.sub(r'\s+',' ',r).strip(' .,;:|').casefold() for r in reads]
    good=canonical.rstrip('.').casefold();bad=alias.rstrip('.').casefold()
    # Require two complete correct names and only the observed single-letter
    # alternative. Never infer a quantity, recipient, or different recipe.
    if normalized.count(good)==2 and normalized.count(bad)==1:return canonical
    return None

def configured_ocr_rows(rows,colours,use_templates=False,evidence=None):
    """Respect shared colours: classify by text where a hue is not unique."""
    for row in rows:
        group=row_group(row,colours)
        if not group or group==('other',):continue
        passes=[]
        def read(im,nearest=False):
            result=single_ocr(im,nearest=nearest)
            if evidence is not None:
                try:passes.append((evidence_png(padded(im,nearest=nearest)),result,nearest))
                except Exception:pass
            return result
        def report(kind,text):
            if tahoma_active():
                native_kind='xp' if group==('xp',) and colours['xp'].upper()=='#FF00FF' else 'adena' if 'adena' in group and set(group)<={'adena','item'} and colours['adena'].upper()=='#FFFF00' else None
                if native_kind:
                    expected=None
                    if kind in ('line','template_line'):
                        pattern=r'You have acquired (\d+) XP and (\d+) SP\.' if native_kind=='xp' else r'You have (?:earned|obtained) (\d+) Adena\.'
                        m=re.fullmatch(pattern,text.strip(),re.I)
                        if m:expected=tuple(map(int,m.groups()))
                    compare_chat(row,native_kind,expected)
            if evidence is not None:evidence.record(row,group,passes,kind,text)
            return kind,text
        # Fast path is restricted to the exact calibrated reward colours and
        # verified word shapes. Any uncertainty uses the established OCR path.
        if use_templates:
            kind='xp' if group==('xp',) and colours['xp'].upper()=='#FF00FF' else 'adena' if 'adena' in group and set(group)<= {'adena','item'} and colours['adena'].upper()=='#FFFF00' else None
            if kind:
                try:result=recognise_numeric(row,kind)
                except Exception:
                    diagnostic('Numeric template recognition failed; using standard OCR',exc_info=True);result=None
                if result is not None:
                    if kind=='xp':yield report('template_line',f'You have acquired {result[0]} XP and {result[1]} SP.')
                    else:yield report('template_line',f'You have earned {result[0]} Adena.')
                    continue
        # Separate native-size libraries for obtained-Adena, XP and No Grade
        # Soulshots. Retain the older Large recogniser and all OCR fallbacks.
        if use_templates:
            native_kind=('xp' if group==('xp',) and colours['xp'].upper()=='#FF00FF' else
                         'adena' if 'adena' in group and set(group)<={'adena','item'} and colours['adena'].upper()=='#FFFF00' else
                         'shot' if group==('consumable',) and colours['consumable'].upper()=='#00AAFF' else None)
            if native_kind:
                try:native=recognise_native_chat(row,native_kind)
                except Exception:
                    diagnostic('Native chat recognition failed; using OCR',exc_info=True);native=None
                if native is not None:
                    line=(f'You have acquired {native[0]} XP and {native[1]} SP.' if native_kind=='xp' else
                          f'You have obtained {native[0]} Adena.' if native_kind=='adena' else 'Use Soulshot: No Grade.')
                    yield report('template_line',line);continue
        # Quest rewards share the cash hue in some clients. The words, not
        # the hue alone, distinguish an earned item from an Adena amount.
        allowed=set(group)
        if 'adena' in allowed:allowed.add('item')
        reads=[]
        for tolerance,nearest in ((40,False),(55,True),(30,False)):
            m=pixel_masks(row,colours,tolerance).get(group)
            if m is None:break
            text=read(np.where(m,0,255).astype(np.uint8),nearest=nearest)
            reads.append(text)
            e=parse(text)
            # Default beige also includes ordinary skill and status messages.
            # Ignore clean, non-target lines instead of flooding the review queue.
            if len(reads)==1 and 'other' in group and not e and not (
                xp_like(text) or adena_like(text) or re.search(r'\b(?:obtained|use|used)\b',text,re.I)
                and not re.match(r'You use\b',text,re.I)):
                break
            valid=[x for text in reads if (x:=parse(text)) and x[0] in allowed and x[3]>0]
            if len(valid)>=2 and len(set(valid))==1 and valid[0][0]!='xp' and not (valid[0][0]=='item' and any(currency_message(x) for x in reads)):
                yield report('line',next(text for text in reads if parse(text)==valid[0]))
                break
        else:
            # This rule is limited to an unshared, configured consumable hue.
            # Shared beige chat and ordinary messages must never trigger it.
            if group==('consumable',) and colours['consumable'].upper()=='#00AAFF':
                # Even when experimental templates are disabled, a failed
                # OCR row may use the exact Small full-line verifier. Never
                # override an independently parsed different consumable.
                conflicting=any(e!=('consumable','You','Soulshot: No Grade',1,0) for text in reads if (e:=parse(text)) is not None)
                if not conflicting:
                    try:small_match=recognise_small_shot(row)
                    except Exception:
                        diagnostic('Small Soulshot verification failed; using OCR',exc_info=True);small_match=False
                    if small_match:
                        yield report('template_line','Use Soulshot: No Grade.');continue
                recovered=recover_no_grade_soulshot(reads)
                if recovered is not None:
                    yield report('line',recovered)
                    continue
            # Item/loot hues only; a cash or other-message row cannot vote.
            if 'item' in group and set(group)<={'item','adena'} and not any(currency_message(x) for x in reads):
                recipe=recover_blue_diamond_recipe(reads)
                if recipe is not None:
                    yield report('line',recipe)
                    continue
            def read_number(crop,nearest):
                # Use the same isolated digits and sixfold scaling as
                # the screenshot benchmark; no replacement of / with 7.
                im=np.where(crop,0,255).astype(np.uint8)
                # Match the verified benchmark's compact white margin.
                im=np.pad(im,((6,6),(8,8)),constant_values=255)
                image=Image.fromarray(im).resize((im.shape[1]*6,im.shape[0]*6),Image.Resampling.NEAREST if nearest else Image.Resampling.LANCZOS)
                text=pytesseract.image_to_string(image,config='--psm 8 -c tessedit_char_whitelist=0123456789',timeout=5).strip()
                if evidence is not None:
                    try:passes.append((evidence_png(image),text,nearest))
                    except Exception:pass
                return text
            if 'adena' in group and set(group)<={'adena','item'} and colours['adena'].upper()=='#FFFF00':
                recovered=recover_adena_digits(row,reads,read_number)
                if recovered is not None:
                    yield report('template_line',f'You have earned {recovered} Adena.')
                    continue
            if 'xp' in group and (len(group)==1 or any(xp_like(x) for x in reads)):
                resolved=configured_xp_resolution(row,reads,read=read if evidence is not None else None)
                if (not resolved or resolved[0]!='line') and group==('xp',) and colours['xp'].upper()=='#FF00FF':
                    recovered=recover_xp_slash(row,reads,read_number)
                    if recovered is not None:
                        yield report('template_line',f'You have acquired {recovered[0]} XP and {recovered[1]} SP.')
                        continue
                if resolved:yield report(*resolved);continue
            targets=[k for k in group if k!='other']
            if 'adena' in targets and 'item' not in targets:
                if any((e:=parse(text)) and e[0]=='item' for text in reads):targets.append('item')
            parsed={e[0] for text in reads if (e:=parse(text)) and e[0] in targets}
            cash=any(currency_message(x) for x in reads)
            if cash and 'item' in parsed:category=None
            elif cash and set(targets)&{'adena','item'}:category='adena'
            elif len(targets)==1:category=targets[0]
            elif len(parsed)==1:category=next(iter(parsed))
            elif 'xp' in targets and any(xp_like(x) for x in reads):category='xp'
            elif 'adena' in targets and 'item' not in targets and any(adena_like(x) for x in reads):category='adena'
            elif 'consumable' in targets and any(re.match(r'(?:Use|You have used)\b',x,re.I) for x in reads):category='consumable'
            else:category=None
            review_text=f'{reads[0] or "(blank)"} [colour OCR: {" | ".join(x or "(blank)" for x in reads[1:])}]'
            yield report('uncertain:'+category if category else 'uncertain',review_text)


class App(DiagnosticActions):
    def __init__(self,root):
        self.root=root; root.title(f'L2 Legacy Farming Tracker — v{VERSION} {BUILD_CHANNEL.title()} Portable'); root.geometry('1320x840'); root.minsize(1040,660)
        self.appearance=Appearance(root)
        self.pause_on_blur=load_focus_pause();self.auto_update=load_auto_update();self.settings_win=None
        self.hud_opacity=load_hud_opacity();self.hud_opacity_save_job=None
        self.hud_net_adena=load_hud_net_adena();self.hud_config=load_hud();self.drop_config=load_drop_targets();self.monster_library=monsters.load();self.monster_kills={};self.monster_contexts=[];self.monster_counts_cache=None;self.monster_tracking=False
        self.default_prices=load_prices();self.session_prices=dict(self.default_prices);self.consumable_report=cost_report([])
        self.default_loot_prices=load_loot_prices();self.session_loot_prices=dict(self.default_loot_prices);self.loot_report=loot_report([]);self.loot_rows={}
        self.region=None; self.target=None; self.active_seconds=0.0; self.selecting=False; self.pitch=tk.StringVar(value='18'); self.status=tk.StringVar(value='Select the system-message panel and use Auto-fit chat.'); self.stats=tk.StringVar(value='No session'); self.events=[]; self.totals=Counter(); self.inbox=queue.Queue(); self.running=False; self.started=None; self.ended=None; self.gaps=0; self.pending=0; self.raw=[]; self.run_id=0
        self.party_members=[]; self.next_party_members=load_current_party(); self.party_periods=[];self.party_cache=None; self.kills=0; self.update_busy=False
        self.sp_anchor=None;self.sp_live=False
        self.archive=None; self.session_id=None; self.session_date=None; self.session_end=None; self.session_complete=None; self.history_window=None; self.last_archive_save=0; self.closing=False;self.reset_request=None
        self.pause_gate=PauseGate(self.pause_on_blur); self.position_win=None; self.reviews=ReviewQueue(); self.review_win=None; self.review_count=tk.StringVar(value="Review (0)"); self.saved=None; self.hud=None; self.api=None; self.hud_enabled=tk.BooleanVar(value=self.hud_config['visible'])
        try:
            self.api=Windows()
            self.saved=settings.load()
            if self.saved:
                self.region=dict(self.saved['region']); self.pitch.set(str(self.saved['pitch']))
                self.target=self.api.find_saved(self.saved)
                self.status.set('Saved chat calibration loaded. Start when the matching game is open.')
        except Exception as e: self.status.set(f'Could not restore calibration: {e}. Bind game again.')
        self.chat_style=load_style(fallback_pitch=int(self.pitch.get()));self.pitch.set(str(self.chat_style['pitch']))
        try: self.hud=Hud(preferred=tuple(self.saved["hud_position"]) if self.saved and self.saved.get("hud_position") is not None else None,on_move=self.queue_hud_move,opacity=self.hud_opacity,on_settings=lambda:self.queue_panel_settings('progression'))
        except Exception as e: self.hud_enabled.set(False); self.status.set(self.status.get()+f' HUD unavailable: {e}')
        if self.hud:
            try:
                loot=Hud(preferred=load_loot_position(),on_move=self.queue_loot_hud_move,opacity=self.hud_opacity,on_settings=lambda:self.queue_panel_settings('loot'),name_suffix='_loot',on_select_loot=self.queue_select_loot)
                self.hud=HudPair(self.hud,loot)
                self.hud.main=Hud(preferred=load_main_position(),on_move=lambda pos:self.inbox.put(('main_hud_move',pos)),on_pause=self.queue_hud_pause,opacity=self.hud_opacity,on_reset=self.queue_hud_reset,on_settings=self.queue_hud_settings,name_suffix='_main',on_panel_toggle=self.queue_panel_toggle)
                self.hud.vitals=Hud(preferred=load_vitals_position(),on_move=lambda pos:self.inbox.put(('vitals_hud_move',pos)),opacity=self.hud_opacity,on_settings=lambda:self.queue_panel_settings('vitals'),name_suffix='_vitals')
                for kind in VITALS:
                    self.hud.globes[kind]=GlobeHud(preferred=load_position(kind+'_globe_position'),on_move=lambda pos,k=kind:self.inbox.put((k+'_globe_move',pos)),opacity=self.hud_opacity,name_suffix='_'+kind+'_globe')
                self.hud.configure_layout(self.hud_config)
            except Exception as e:
                self.hud.close();self.hud=None;self.hud_enabled.set(False);self.status.set('HUD layout unavailable: '+str(e))
        self.player=PlayerStatus(self)
        self.archive_backup_lock=threading.Lock()
        try: self.archive=Archive()
        except Exception as e: messagebox.showerror("Session storage",f"Could not open session history: {e}")
        header=ttk.Frame(root,padding=(20,15,20,6));header.pack(fill='x')
        ttk.Label(header,text='SESSION INTELLIGENCE',style='Eyebrow.TLabel').pack(side='left')
        ttk.Label(header,text=f'PRESTIGE  /  v{VERSION}  /  {BUILD_CHANNEL.upper()}',style='Muted.TLabel').pack(side='right')
        self.dark_mode=tk.BooleanVar(value=self.appearance.mode=='dark')
        self.desktop_theme=tk.StringVar(value=self.appearance.theme.title())
        self.party_status=tk.StringVar(value=self.party_label('Next session',self.next_party_members))
        actions=ttk.Frame(root,padding=(20,3,20,8));actions.pack(fill='x')
        self.start_btn=ttk.Button(actions,text='Start session',command=self.start,style='Primary.TButton');self.start_btn.pack(side='left')
        self.pause_btn=ttk.Button(actions,text='Pause',command=self.toggle_pause,state='disabled');self.pause_btn.pack(side='left',padx=7)
        self.stop_btn=ttk.Button(actions,text='Stop',command=self.stop,state='disabled',style='Danger.TButton');self.stop_btn.pack(side='left')
        self.reset_btn=ttk.Button(actions,text='Reset',command=self.reset_session,state='disabled');self.reset_btn.pack(side='left',padx=7)
        ttk.Button(actions,text='Bound areas…',command=self.select,style='Compact.TButton').pack(side='left',padx=(4,0))
        ttk.Label(actions,textvariable=self.party_status,style='Muted.TLabel').pack(side='right')
        self.workspace=ttk.Frame(root)
        self.sidebar=ttk.Frame(self.workspace,style='Sidebar.TFrame',padding=(8,12));self.sidebar.pack(side='left',fill='y',padx=(0,12))
        brand=ttk.Frame(self.sidebar,style='Sidebar.TFrame');brand.pack(fill='x',pady=(3,18))
        PrestigeMark(brand,self.appearance).pack(side='left',padx=(3,7))
        identity=ttk.Frame(brand,style='Sidebar.TFrame');identity.pack(side='left')
        ttk.Label(identity,text='L2 Tool',style='SidebarBrand.TLabel').pack(anchor='w')
        ttk.Label(identity,text='LINEAGE II TRACKER',style='SidebarSub.TLabel').pack(anchor='w')
        ttk.Label(self.sidebar,text='WORKSPACE',style='SidebarCaption.TLabel',padding=(8,4)).pack(anchor='w',pady=(0,6))
        self.tabs=ttk.Notebook(self.workspace,style='Workspace.TNotebook')
        self.pages={};self.nav_buttons={};self.nav_labels={}
        for key,label in [('dashboard','Dashboard'),('progression','Progression'),('loot','Loot & Adena'),('monsters','Monster Library'),('party','Party'),('history','Session History'),('review','Reviews (0)'),('activity','Activity Log'),('settings','Settings'),('kill_review','Monster Reviews')]:
            page=ttk.Frame(self.tabs,padding=(8,5,12,8));self.pages[key]=page;self.tabs.add(page,text=label)
            if key!='kill_review':
                self.nav_labels[key]=label
                icons={'dashboard':'▦','progression':'↗','loot':'◇','monsters':'♧','party':'♙','history':'◷','review':'☷','activity':'≡','settings':'⚙'}
                button=ttk.Button(self.sidebar,text=icons[key]+'   '+label,width=21,style='Nav.TButton',command=lambda k=key:self.navigate(k))
                button.pack(fill='x',pady=1);self.nav_buttons[key]=button
        self.nav_buttons['dashboard'].state(['selected'])
        self.session_state=tk.StringVar(value='Idle');self.session_clock=tk.StringVar(value='00:00:00')
        ttk.Label(self.sidebar,text='LOCAL TRACKING',style='SidebarSub.TLabel',padding=(8,7)).pack(side='bottom',anchor='w')
        ttk.Label(self.sidebar,textvariable=self.session_state,style='SidebarCaption.TLabel',padding=(8,7),wraplength=180).pack(side='bottom',anchor='w')
        SidebarOrnament(self.sidebar,self.appearance).pack(side='bottom',fill='x',pady=(8,0))
        ttk.Button(self.sidebar,text='Search commands  Ctrl+K',style='Nav.TButton',command=self.open_command_search).pack(fill='x',pady=(12,0))
        root.bind('<Control-k>',lambda e:self.open_command_search())
        self.dashboard_scroll=ScrollPage(self.pages['dashboard']);self.dashboard_scroll.pack(fill='both',expand=True)
        overview=self.dashboard_scroll.content
        top=ttk.Frame(overview);top.pack(fill='x',pady=(0,14))
        intro=ttk.Frame(top);intro.pack(side='left')
        ttk.Label(intro,text='Dashboard',style='Title.TLabel').pack(anchor='w')
        ttk.Label(intro,text='Live tracking, session progress and performance overview.',style='Muted.TLabel').pack(anchor='w')
        ttk.Label(top,textvariable=self.session_state,style='Live.TLabel').pack(side='right')
        self.dashboard=PrestigeCards(overview);self.dashboard.pack(fill='x',pady=(0,10))
        middle=ttk.Frame(overview);middle.pack(fill='x',pady=(0,10))
        middle.columnconfigure(0,weight=3);middle.columnconfigure(1,weight=1,minsize=224)
        main=ttk.Frame(middle);main.grid(row=0,column=0,sticky='nsew',padx=(0,8))
        self.trend=PrestigeTrend(main,self.appearance);self.trend.pack(fill='x',pady=(0,8))
        pair=ttk.Frame(main);pair.pack(fill='both',expand=True);pair.columnconfigure(0,weight=1,uniform='pair');pair.columnconfigure(1,weight=1,uniform='pair')
        self.progress_ring=ProgressRing(pair,self.appearance);self.progress_ring.grid(row=0,column=0,sticky='nsew',padx=(0,4))
        self.recent_loot=RecentLoot(pair,lambda:self.navigate('loot'));self.recent_loot.grid(row=0,column=1,sticky='nsew',padx=(4,0))
        self.session_panel=SessionPanel(middle,self);self.session_panel.grid(row=0,column=1,sticky='nsew')
        def reflow_dashboard(event):
            narrow=event.width<790
            if getattr(middle,'narrow',None)==narrow:return
            middle.narrow=narrow
            middle.columnconfigure(1,weight=0 if narrow else 1,minsize=0 if narrow else 224)
            main.grid_configure(row=0,column=0,padx=(0,0 if narrow else 8))
            self.session_panel.grid_configure(row=1 if narrow else 0,column=0 if narrow else 1,pady=(8,0) if narrow else 0)
        middle.bind('<Configure>',reflow_dashboard)
        lower=ttk.Frame(overview);lower.pack(fill='x',pady=(0,10));lower.columnconfigure(0,weight=1,uniform='lower');lower.columnconfigure(1,weight=1,uniform='lower')
        farm=ttk.Frame(lower,style='Card.TFrame',padding=12);farm.grid(row=0,column=0,sticky='nsew',padx=(0,5))
        ttk.Label(farm,text='CURRENT FARM',style='CardLabel.TLabel').pack(anchor='w')
        self.current_farm=tk.StringVar(value='No default monster selected')
        self.farm_kills=tk.StringVar(value='—')
        farm_title=ttk.Label(farm,textvariable=self.current_farm,style='Gold.CardTitle.TLabel',wraplength=270);farm_title.pack(fill='x',pady=(7,1))
        farm_title.bind('<Configure>',lambda e:farm_title.configure(wraplength=max(100,e.width-4)))
        ttk.Label(farm,textvariable=self.farm_kills,style='CardBody.TLabel').pack(anchor='w',pady=(0,7))
        ttk.Button(farm,text='Monster library →',style='Compact.TButton',command=self.open_monster_library).pack(anchor='w')
        drops=ttk.Frame(lower,style='Card.TFrame',padding=12);drops.grid(row=0,column=1,sticky='nsew',padx=(5,0))
        ttk.Label(drops,text='DESIRED DROPS · AVERAGE WAIT',style='CardLabel.TLabel').pack(anchor='w')
        self.overview_drops=[]
        for i in range(3):
            line=ttk.Frame(drops,style='Card.TFrame',padding=(0,2));line.pack(fill='x')
            name=tk.StringVar(value='No targets selected' if i==0 else '');wait=tk.StringVar()
            ttk.Label(line,textvariable=wait,style='Gold.CardTitle.TLabel').pack(side='right')
            label=ttk.Label(line,textvariable=name,style='CardBody.TLabel',wraplength=220);label.pack(side='left',fill='x',expand=True)
            label.bind('<Configure>',lambda e,w=label:w.configure(wraplength=max(60,e.width-4)))
            self.overview_drops.append((name,wait))
        ttk.Button(drops,text='All loot & targets →',style='Compact.TButton',command=lambda:self.navigate('loot')).pack(anchor='w',pady=(5,0))
        summary=ttk.Label(overview,textvariable=self.stats,wraplength=720,padding=(0,3,0,12),style='Muted.TLabel');summary.pack(fill='x')
        summary.bind('<Configure>',lambda e:summary.configure(wraplength=max(100,e.width-8)))
        progression_scroll=ScrollPage(self.pages['progression']);progression_scroll.pack(fill='both',expand=True)
        progression=progression_scroll.content
        ttk.Label(progression,text='Progression',style='Title.TLabel').pack(anchor='w')
        ttk.Label(progression,text='Experience, levels and skill points',style='Muted.TLabel').pack(anchor='w',pady=(0,10))
        self.player.build_dashboard(progression)
        row=ttk.Frame(progression);row.pack(fill='x',pady=8)
        ttk.Button(row,text='Set level / XP %',command=self.open_quick_player_progress).pack(side='left')
        ttk.Button(row,text='Use automatic OCR',command=self.enable_player_ocr).pack(side='left',padx=5)
        ttk.Button(row,text='Player settings',command=lambda:self.open_settings_section('Player status')).pack(side='left',padx=5)
        loot_scroll=ScrollPage(self.pages['loot']);loot_scroll.pack(fill='both',expand=True)
        dash=loot_scroll.content
        ttk.Label(dash,text='Loot & Adena',style='Title.TLabel').pack(anchor='w')
        self.drop_summary=tk.StringVar(value='No desired drops selected.')
        targets=ttk.Frame(dash,style='Card.TFrame',padding=12);targets.pack(fill='x',pady=(8,12))
        ttk.Label(targets,text='Desired drops',style='CardTitle.TLabel').pack(anchor='w')
        drop_label=ttk.Label(targets,textvariable=self.drop_summary,wraplength=700,style='CardBody.TLabel');drop_label.pack(fill='x',pady=5)
        drop_label.bind('<Configure>',lambda e:drop_label.configure(wraplength=max(100,e.width-8)))
        ttk.Button(targets,text='Monster library',command=self.open_monster_library,style='Compact.TButton').pack(side='left')
        ttk.Button(targets,text='Review kills',command=self.open_monster_reviews,style='Compact.TButton').pack(side='left',padx=5)
        loot_header=ttk.Frame(dash);loot_header.pack(fill='x',pady=(2,8))
        ttk.Label(loot_header,text='Session loot',style='Section.TLabel').pack(side='left')
        ttk.Button(loot_header,text='Export CSV',command=self.export,style='Compact.TButton').pack(side='right')
        ttk.Button(loot_header,text='Default value…',command=self.edit_default_loot_value,style='Compact.TButton').pack(side='right',padx=5)
        ttk.Button(loot_header,text='Edit value…',command=self.edit_loot_value,style='Compact.TButton').pack(side='right',padx=5)
        loot=ttk.Frame(dash);loot.pack(fill='both',expand=True)
        self.tree=ttk.Treeview(loot,columns=('who','item','qty','unit','value'),show='headings',height=9,selectmode='browse')
        for c,t,w in [('who','Player',120),('item','Item',280),('qty','Quantity',90),('unit','Adena / item',110),('value','Est. sell value',130)]:
            self.tree.heading(c,text=t);self.tree.column(c,width=w,anchor='e' if c in ('qty','unit','value') else 'w',stretch=c=='item')
        self.tree.bind('<Double-1>',self.edit_loot_value)
        table_scroll(loot,self.tree)
        self.loot_status=tk.StringVar(value='No recorded loot values.')
        ttk.Label(dash,textvariable=self.loot_status,style='Muted.TLabel',wraplength=870).pack(fill='x',pady=(3,0))
        usage=ttk.LabelFrame(dash,text='Consumables used (observed activations)',padding=6);usage.pack(fill='x',pady=(8,0))
        cost_controls=ttk.Frame(usage);cost_controls.pack(fill='x')
        ttk.Button(cost_controls,text='Edit selected cost…',command=self.edit_consumable_cost).pack(side='left')
        ttk.Button(cost_controls,text='Set default cost…',command=self.edit_default_cost).pack(side='left',padx=6)
        ttk.Label(usage,text='Adena per activation; double-click a row to edit.',style='Muted.TLabel').pack(anchor='w',pady=3)
        cost_table=ttk.Frame(usage);cost_table.pack(fill='x')
        self.consumable_tree=ttk.Treeview(cost_table,columns=('item','uses','unit','cost'),show='headings',height=4,selectmode='browse')
        for c,label,w in [('item','Consumable',310),('uses','Uses',80),('unit','Adena / use',120),('cost','Known cost',130)]:
            self.consumable_tree.heading(c,text=label);self.consumable_tree.column(c,width=w,anchor='w' if c=='item' else 'e',stretch=c=='item')
        self.consumable_tree.bind('<Double-1>',self.edit_consumable_cost)
        table_scroll(cost_table,self.consumable_tree)
        self.cost_status=tk.StringVar(value='No recorded consumable costs.')
        ttk.Label(dash,textvariable=self.cost_status,style='Muted.TLabel',wraplength=870).pack(fill='x',pady=(3,0))
        activity=self.pages['activity']
        ttk.Label(activity,text='Activity log',style='Title.TLabel').pack(anchor='w')
        ttk.Label(activity,text='Accepted messages, review warnings and ignored OCR lines.',style='Muted.TLabel').pack(anchor='w',pady=(3,10))
        log_frame=ttk.Frame(activity);log_frame.pack(fill='both',expand=True)
        self.log=tk.Text(log_frame,height=12,wrap='word',state='disabled')
        log_scroll=ttk.Scrollbar(log_frame,orient='vertical',command=self.log.yview);self.log.configure(yscrollcommand=log_scroll.set)
        log_scroll.pack(side='right',fill='y');self.log.pack(fill='both',expand=True)
        self.telemetry=StatusStrip(root,self);self.telemetry.pack(side='bottom',fill='x')
        bottom=ttk.Frame(root,padding=(12,3,12,7));bottom.pack(side='bottom',fill='x')
        self.workspace.pack(fill='both',expand=True,padx=(12,8),pady=(0,4))
        self.tabs.pack(side='left',fill='both',expand=True)
        status_label=ttk.Label(bottom,textvariable=self.status,wraplength=600,style='Status.TLabel');status_label.pack(side='left',fill='x',expand=True)
        status_label.bind('<Configure>',lambda e:status_label.configure(wraplength=max(100,e.width-8)))
        self.updates=UpdateUI(self,bottom)
        self.pitch.trace_add('write',self.pitch_changed)
        self.build_settings(self.pages['settings'])
        self.tabs.bind('<<NotebookTabChanged>>',self.page_changed)
        self.appearance.restyle(root)
        root.after(100,self.tick);root.after(25,self.hud_tick);root.protocol('WM_DELETE_WINDOW',self.close)
        if self.archive:root.after(1500,self.schedule_archive_backup)
    def open_command_search(self):
        if self.update_busy or self.selecting:return
        old=getattr(self,'command_window',None)
        if old and old.winfo_exists():old.lift();return
        win=self.command_window=tk.Toplevel(self.root);win.title('Quick navigation');win.transient(self.root);win.geometry('430x360')
        frame=ttk.Frame(win,padding=14);frame.pack(fill='both',expand=True)
        query=tk.StringVar();entry=ttk.Entry(frame,textvariable=query);entry.pack(fill='x',pady=(0,8))
        items=tk.Listbox(frame,exportselection=False,activestyle='none');items.pack(fill='both',expand=True)
        matches=[]
        commands=[(label,lambda k=key:self.navigate(k)) for key,label in self.nav_labels.items()]+[('HUD settings',lambda:self.open_settings_section('HUD')),('Game capture settings',lambda:self.open_settings_section('Tracking')),('Player status settings',lambda:self.open_settings_section('Player status')),('Update settings',lambda:self.open_settings_section('Updates'))]
        def search(*_):
            matches[:]=[(label,cmd) for label,cmd in commands if query.get().casefold() in label.casefold()];items.delete(0,'end')
            for label,_ in matches:items.insert('end',label)
            if matches:items.selection_set(0)
        def choose(*_):
            sel=items.curselection()
            if sel:cmd=matches[sel[0]][1];win.destroy();cmd()
        def move(delta):
            if matches:
                sel=items.curselection();i=max(0,min(len(matches)-1,(sel[0] if sel else 0)+delta));items.selection_clear(0,'end');items.selection_set(i);items.see(i)
            return 'break'
        query.trace_add('write',search);entry.bind('<Down>',lambda e:move(1));entry.bind('<Up>',lambda e:move(-1));win.bind('<Return>',choose);win.bind('<Escape>',lambda e:win.destroy());items.bind('<Double-1>',choose)
        self.appearance.restyle(win);search();entry.focus_set()
    def navigate(self,key):
        if not self.update_busy:
            self.tabs.select(self.pages[key]);self.sync_navigation(key)
    def sync_navigation(self,key):
        active='review' if key=='kill_review' else key
        for name,button in self.nav_buttons.items():button.state(['selected'] if name==active else ['!selected'])
    def page_changed(self,*_):
        if self.update_busy:
            if self.tabs.select()!=str(self.pages['dashboard']):self.tabs.select(self.pages['dashboard'])
            return
        key=next((k for k,v in self.pages.items() if str(v)==self.tabs.select()),None)
        self.sync_navigation(key)
        if key=='history':
            if not self.archive:return
            if self.session_id and not self.save_session():return
            if self.history_window:self.history_window.refresh()
            else:self.history_window=HistoryWindow(self,self.pages['history'])
        elif key=='review':self.build_reviews()
        elif key=='monsters':
            if not getattr(self,'monster_window',None):self.monster_window=MonsterLibraryWindow(self,self.pages['monsters'])
        elif key=='kill_review':self.build_monster_reviews()
        elif key=='party':
            if not getattr(self,'party_setup_window',None):self.party_setup_window=PartySetup(self,self.pages['party'])
    def open_settings(self):
        self.navigate('settings')
    def open_settings_section(self,label):
        if self.update_busy:return
        self.navigate('settings');self.settings_tabs.select(self.settings_scroll[label])
    def build_settings(self,win):
        ttk.Label(win,text='Settings',style='Title.TLabel').pack(anchor='w',pady=(0,3))
        ttk.Label(win,text='Capture, overlays, appearance and application preferences',style='Muted.TLabel').pack(anchor='w',pady=(0,8))
        settings_tabs=self.settings_tabs=ttk.Notebook(win);settings_tabs.pack(fill='both',expand=True)
        self.settings_scroll={}
        for label in ('Tracking','HUD','Player status','Appearance','Updates','Advanced'):
            page=ScrollPage(settings_tabs,padding=8);settings_tabs.add(page,text=label);self.settings_scroll[label]=page
        content,hudpage,playerpage,appearancepage,updatepage,advancedpage=(self.settings_scroll[k].content for k in ('Tracking','HUD','Player status','Appearance','Updates','Advanced'))
        ttk.Label(content,text='Tracking settings',style='Title.TLabel').pack(anchor='w')
        ttk.Label(content,text='Game capture',style='Section.TLabel').pack(anchor='w',pady=(14,5))
        calibration=ttk.Frame(content);calibration.pack(fill='x',pady=(0,6))
        ttk.Button(calibration,text='View / edit bound areas',command=self.select).pack(side='left')
        ttk.Label(calibration,text='Text size:').pack(side='left',padx=(14,4))
        self.text_size=tk.StringVar(value=self.chat_style['size'])
        sizes=ttk.Combobox(calibration,textvariable=self.text_size,values=(*TEXT_SIZES,'Manual'),state='readonly',width=9);sizes.pack(side='left');sizes.bind('<<ComboboxSelected>>',self.select_text_size)
        ttk.Label(calibration,text='Line spacing (px):').pack(side='left',padx=(12,4))
        self.pitch_entry=ttk.Entry(calibration,textvariable=self.pitch,width=5,state='normal' if self.text_size.get()=='Manual' else 'readonly');self.pitch_entry.pack(side='left')
        hudtools=ttk.Frame(hudpage);hudtools.pack(fill='x',pady=(0,8))
        ttk.Button(hudtools,text='Position XP/SP…',command=self.open_position).pack(side='left')
        self.move_btn=ttk.Button(hudtools,text='Move XP/SP in game',command=self.arm_hud_move);self.move_btn.pack(side='left',padx=8)
        ttk.Label(hudtools,text='HUD: double-click lock to unlock; drag; click to lock.',style='Muted.TLabel').pack(side='left',padx=4)
        palette=ttk.LabelFrame(content,text='In-game system message colours',padding=6);palette.pack(fill='x',pady=(0,6))
        self.colour_vars={};self.colour_swatches={}
        for i,(key,label) in enumerate(LABELS.items()):
            cell=ttk.Frame(palette);cell.grid(row=i//3,column=i%3,sticky='w',padx=(0,12),pady=2)
            ttk.Label(cell,text=label).pack(side='left',padx=(0,4))
            var=tk.StringVar(value=self.chat_style['colours'][key]);self.colour_vars[key]=var
            ttk.Entry(cell,textvariable=var,width=9).pack(side='left')
            swatch=tk.Button(cell,text=' ',width=2,bg=var.get(),command=lambda k=key:self.choose_chat_colour(k));swatch.pack(side='left',padx=3);self.colour_swatches[key]=swatch
        controls=ttk.Frame(palette);controls.grid(row=2,column=0,columnspan=3,sticky='w',pady=(4,0))
        ttk.Button(controls,text='L2 defaults',command=lambda:self.set_chat_palette(DEFAULT_COLOURS)).pack(side='left')
        ttk.Button(controls,text='Distinct colours',command=lambda:self.set_chat_palette(CUSTOM_COLOURS)).pack(side='left',padx=5)
        ttk.Button(controls,text='Apply chat settings',command=self.apply_chat_style).pack(side='left',padx=5)
        self.numeric_templates_var=tk.BooleanVar(value=load_numeric_templates())
        ttk.Checkbutton(content,text='Native chat recognition — Large / Medium / Small (experimental)',variable=self.numeric_templates_var,command=self.change_numeric_templates).pack(anchor='w',pady=(3,0))
        ttk.Label(content,text='Experimental; off by default. Uses verified digit shapes for magenta XP/SP and yellow Adena. Uncertain rows fall back to OCR. Applies from the next session.',style='Muted.TLabel',wraplength=680).pack(anchor='w')
        if TAHOMA_EXPERIMENT:
            self.tahoma_var=tk.BooleanVar(value=tahoma_active())
            ttk.Checkbutton(content,text='Enable experimental Tahoma candidates',variable=self.tahoma_var,command=self.change_tahoma).pack(anchor='w',pady=(3,0))
            ttk.Label(content,text='Provisional HP/MP values use ~; chat candidates are compared locally without changing reward totals. Disable to use the existing verified recognition immediately.',style='Muted.TLabel',wraplength=680).pack(anchor='w')
        ttk.Label(content,text='Match your game colours and text size; apply before starting a session.',style='Muted.TLabel').pack(anchor='w')
        ttk.Label(content,text='Tracking',style='Section.TLabel').pack(anchor='w',pady=(4,5))
        self.focus_pause_var=tk.BooleanVar(master=win,value=self.pause_on_blur)
        ttk.Checkbutton(content,text='Pause when Lineage 2 loses focus',variable=self.focus_pause_var,command=self.change_focus_policy).pack(anchor='w')
        ttk.Label(content,text='Off by default. The session timer keeps running when chat is covered or the game is minimised. Rewards and player status are read only when their game regions are visible. Resized or closed windows still wait safely.',style='Muted.TLabel',wraplength=500).pack(anchor='w',pady=(3,10))
        hudappearance=ttk.Frame(hudpage);hudappearance.pack(fill='x',pady=(0,2))
        ttk.Checkbutton(hudappearance,text='Show floating game HUD',variable=self.hud_enabled,command=self.apply_hud_config).pack(side='left')
        ttk.Label(hudappearance,text='HUD opacity:').pack(side='left',padx=(16,5))
        self.hud_opacity_var=tk.DoubleVar(value=self.hud_opacity)
        self.hud_opacity_label=tk.StringVar(value=f'{self.hud_opacity}%')
        self.opacity_slider=ttk.Scale(hudappearance,from_=HUD_OPACITY_MIN,to=HUD_OPACITY_MAX,variable=self.hud_opacity_var,command=self.change_hud_opacity,length=160);self.opacity_slider.pack(side='left')
        ttk.Label(hudappearance,textvariable=self.hud_opacity_label,width=5).pack(side='left',padx=5)
        ttk.Button(hudappearance,text='Reset',command=self.reset_hud_opacity).pack(side='left')
        self.hud_net_adena_var=tk.BooleanVar(value=self.hud_net_adena)
        ttk.Checkbutton(hudpage,text='Subtract consumable costs from HUD Adena/hr (net)',variable=self.hud_net_adena_var,command=self.change_hud_net_adena).pack(anchor='w')
        ttk.Label(hudpage,text='Net Adena/h* indicates some recorded uses have no price. Only known costs are deducted.',style='Muted.TLabel',wraplength=760).pack(anchor='w',pady=(0,2))
        self.build_hud_widgets(hudpage)
        self.player.build(playerpage)
        ttk.Label(appearancepage,text='Appearance',style='Section.TLabel').pack(anchor='w')
        ttk.Label(appearancepage,text='Desktop theme',style='Muted.TLabel').pack(anchor='w',pady=(10,4))
        for name,description in (('Prestige','Ornate gold accents, fantasy typography and decorative details.'),('Classic','Clean, compact panels, neutral colours and modern typography.')):
            ttk.Radiobutton(appearancepage,text=name,value=name,variable=self.desktop_theme,command=self.toggle_appearance).pack(anchor='w',pady=(5,0))
            ttk.Label(appearancepage,text=description,style='Muted.TLabel',wraplength=560).pack(anchor='w',padx=(22,0))
        ttk.Separator(appearancepage).pack(fill='x',pady=12)
        ttk.Label(appearancepage,text='Colour mode',style='Section.TLabel').pack(anchor='w')
        ttk.Checkbutton(appearancepage,text='Light mode',variable=self.dark_mode,onvalue=False,offvalue=True,command=self.toggle_appearance).pack(anchor='w',pady=(6,5))
        ttk.Label(updatepage,text='Updates',style='Section.TLabel').pack(anchor='w')
        self.auto_update_var=tk.BooleanVar(master=win,value=self.auto_update)
        ttk.Checkbutton(updatepage,text='Automatically install updates',variable=self.auto_update_var,command=self.change_update_policy).pack(anchor='w',pady=(6,3))
        ttk.Label(updatepage,text='On by default. Checks GitHub on launch and every 30 minutes; installs published releases and restarts only when idle. Turn off to approve updates manually.',style='Muted.TLabel',wraplength=500).pack(anchor='w')
        channel_row=ttk.Frame(updatepage);channel_row.pack(fill='x',pady=(10,2))
        ttk.Label(channel_row,text='Update channel:').pack(side='left',padx=(0,8))
        self.update_channel_var=tk.StringVar(value=load_update_channel().title())
        channel_picker=ttk.Combobox(channel_row,textvariable=self.update_channel_var,values=('Stable','Experimental'),state='readonly',width=18);channel_picker.pack(side='left');channel_picker.bind('<<ComboboxSelected>>',self.change_update_channel)
        ttk.Label(updatepage,text=f'Installed: {BUILD_CHANNEL.title()} v{VERSION}. Experimental builds may contain bugs or inaccurate tracking. Switching channels requires confirmation; future updates follow your selected channel. Return to Dashboard to install.',style='Muted.TLabel',wraplength=620).pack(anchor='w')
        backup_row=ttk.Frame(updatepage);backup_row.pack(fill='x',pady=(8,2))
        ttk.Label(backup_row,text='Keep installation backups:').pack(side='left',padx=(0,8))
        self.backup_retention_var=tk.StringVar(value={1:'1 previous version',2:'2 previous versions',0:'Keep all'}[load_backup_retention()])
        backup_picker=ttk.Combobox(backup_row,textvariable=self.backup_retention_var,values=('1 previous version','2 previous versions','Keep all'),state='readonly',width=22);backup_picker.pack(side='left');backup_picker.bind('<<ComboboxSelected>>',self.change_backup_retention)
        ttk.Label(updatepage,text='Older recognised installation backups are removed on normal startup and after successful updates. Session history and preferences are stored separately.',style='Muted.TLabel',wraplength=620).pack(anchor='w')
        ttk.Label(updatepage,text='Preferences are saved automatically.',style='Muted.TLabel').pack(anchor='w',pady=(10,0))
        ttk.Label(advancedpage,text='OCR troubleshooting',style='Section.TLabel').pack(anchor='w')
        self.ocr_evidence_var=tk.BooleanVar(value=False)
        ttk.Checkbutton(advancedpage,text='Collect OCR evidence for next session',variable=self.ocr_evidence_var).pack(anchor='w')
        ttk.Label(advancedpage,text='Optional: retains up to 12 failed and 4 successful chat rows and the latest queued chat crop in memory. Export manually to share for diagnosis. Chat may contain player names. Nothing is uploaded automatically.',style='Muted.TLabel',wraplength=650).pack(anchor='w')
        ttk.Button(advancedpage,text='Export OCR evidence…',command=self.export_ocr_evidence).pack(anchor='w',pady=(6,0))
        if TAHOMA_EXPERIMENT:
            ttk.Button(advancedpage,text='Export Tahoma diagnostic report…',command=self.export_tahoma_report).pack(anchor='w',pady=(6,0))
            ttk.Label(advancedpage,text='Aggregate recognition counters and font profiles only. No screenshots, names, chat or session history.',style='Muted.TLabel',wraplength=650).pack(anchor='w')
        ttk.Label(advancedpage,text='Session archive',style='Section.TLabel').pack(anchor='w',pady=(12,4))
        ttk.Button(advancedpage,text='Check session archive integrity…',command=self.check_session_archive).pack(anchor='w')
        ttk.Button(advancedpage,text='Export session archive backup…',command=self.export_session_archive).pack(anchor='w',pady=(5,0))
        ttk.Button(advancedpage,text='Open automatic history backups',command=self.open_managed_backups).pack(anchor='w',pady=(5,0))
        ttk.Label(advancedpage,text='Automatic local snapshots: once per UTC day while idle, up to seven healthy copies. Restore is not available yet.',style='Muted.TLabel',wraplength=650).pack(anchor='w')
        ttk.Label(advancedpage,text='Checks local history without repairing it. Backup includes saved sessions, folders, reviews and reports; it may contain player names and chat.',style='Muted.TLabel',wraplength=650).pack(anchor='w')
        ttk.Button(advancedpage,text='Open diagnostic folder',command=self.open_diagnostic_folder).pack(anchor='w',pady=(7,0))
        self.appearance.restyle(win)
    def build_hud_widgets(self,parent):
        row=ttk.Frame(parent);row.pack(fill='x',pady=4)
        self.hud_size=tk.StringVar(value=self.hud_config['size']);self.hud_rows=tk.StringVar(value=row_choice(self.hud_config))
        self.hud_show={k:tk.BooleanVar(value=self.hud_config[k]) for k in ('show_xp','show_loot','show_vitals')}
        self.hud_panel_rows={k:tk.StringVar(value=self.hud_config['panel_rows'].get(k,'Shared default')) for k in ('progression','loot','vitals')}
        visibility=ttk.Frame(parent);visibility.pack(fill='x',pady=4)
        for k,label in [('show_xp','Show XP/SP'),('show_loot','Show Adena/Loot'),('show_vitals','Show HP/MP')]:ttk.Checkbutton(visibility,text=label,variable=self.hud_show[k],command=self.apply_hud_config).pack(side='left',padx=4)
        self.vital_modes={k:tk.StringVar(value=self.hud_config['vital_modes'][k]) for k in VITALS}
        self.vital_style=tk.StringVar(value=self.hud_config['vital_style'])
        self.globe_sizes=dict(self.hud_config['globe_sizes'])
        vital_row=ttk.Frame(parent);vital_row.pack(fill='x',pady=4)
        for label,var,options in [('HP/MP style',self.vital_style,('Numbers','Globes')),('HP text',self.vital_modes['hp'],DISPLAY_MODES),('MP text',self.vital_modes['mp'],DISPLAY_MODES)]:
            ttk.Label(vital_row,text=label).pack(side='left',padx=4)
            cb=ttk.Combobox(vital_row,textvariable=var,values=options,state='readonly',width=10)
            cb.pack(side='left');cb.bind('<<ComboboxSelected>>',self.apply_hud_config)
        globe_row=ttk.Frame(parent);globe_row.pack(fill='x',pady=4)
        for kind in VITALS:
            ttk.Button(globe_row,text='Move '+kind.upper()+' globe',command=lambda k=kind:self.place_globe(k)).pack(side='left',padx=3)
            ttk.Button(globe_row,text='Resize '+kind.upper(),command=lambda k=kind:self.resize_globe(k)).pack(side='left',padx=3)
        for label,var,options in [('Font',self.hud_size,('compact','standard','large')),('Default rows',self.hud_rows,ROW_OPTIONS)]:
            ttk.Label(row,text=label).pack(side='left',padx=4)
            cb=ttk.Combobox(row,textvariable=var,values=options,state='readonly',width=18 if var is self.hud_rows else 10);cb.pack(side='left');cb.bind('<<ComboboxSelected>>',self.apply_hud_config)
        presets=ttk.Frame(parent);presets.pack(fill='x',pady=3)
        for name in PRESETS:ttk.Button(presets,text=name,command=lambda n=name:self.hud_preset(n),style='Compact.TButton').pack(side='left',padx=3)
        self.hud_order=list(self.hud_config['order']);self.hud_vars={k:tk.BooleanVar(value=k in self.hud_config['enabled']) for k in WIDGETS}
        self.hud_list=ttk.Frame(parent);self.hud_list.pack(fill='x')
        self.draw_hud_list()
        row=ttk.Frame(parent);row.pack(fill='x',pady=4)
        self.hud_controls={k:tk.BooleanVar(value=self.hud_config[k]) for k in ('pause','reset')}
        for k,v in self.hud_controls.items():ttk.Checkbutton(row,text='Show '+k,variable=v,command=self.apply_hud_config).pack(side='left',padx=4)
        ttk.Button(row,text='Restore defaults',command=self.hud_defaults).pack(side='right')
        ttk.Label(parent,text='Widget order • drag the handles or use arrows to reorder',style='Muted.TLabel').pack(anchor='w')
        self.hud_preview= tk.Canvas(parent,height=110,bg='#454f35',highlightthickness=0);self.hud_preview.pack(fill='x',pady=4)
        self.hud_preview.bind('<Configure>',lambda e:self.preview_hud())
        self.preview_hud()
    def draw_hud_list(self):
        for child in self.hud_list.winfo_children():child.destroy()
        self.hud_order_rows=[]
        for i,k in enumerate(self.hud_order):
            r=ttk.Frame(self.hud_list);r.grid(row=i%4,column=i//4,sticky='ew',padx=5);self.hud_order_rows.append(r)
            grip=ttk.Label(r,text='☷',cursor='fleur');grip.pack(side='left',padx=3)
            grip.bind('<ButtonPress-1>',lambda e,j=i:setattr(self,'hud_drag_index',j))
            grip.bind('<ButtonRelease-1>',self.drop_widget)
            ttk.Checkbutton(r,text=WIDGETS[k][0],variable=self.hud_vars[k],command=self.apply_hud_config,width=24).pack(side='left')
            ttk.Button(r,text='↑',width=2,command=lambda j=i:self.move_widget(j,-1)).pack(side='left')
            ttk.Button(r,text='↓',width=2,command=lambda j=i:self.move_widget(j,1)).pack(side='left')
    def drop_widget(self,event):
        i=getattr(self,'hud_drag_index',None);self.hud_drag_index=None
        if i is None:return
        for j,row in enumerate(self.hud_order_rows):
            x,y=row.winfo_rootx(),row.winfo_rooty()
            if x<=event.x_root<x+row.winfo_width() and y<=event.y_root<y+row.winfo_height():
                if i!=j:self.hud_order.insert(j,self.hud_order.pop(i));self.draw_hud_list();self.apply_hud_config()
                break
    def move_widget(self,i,d):
        j=i+d
        if 0<=j<len(self.hud_order):
            self.hud_order[i],self.hud_order[j]=self.hud_order[j],self.hud_order[i];self.draw_hud_list();self.apply_hud_config()
    def hud_preset(self,name):
        self.hud_order=PRESETS[name]+[k for k in WIDGETS if k not in PRESETS[name]]
        self.draw_hud_list()
        for k,v in self.hud_vars.items():
            if k not in VITALS:v.set(k in PRESETS[name])
        self.apply_hud_config()
    def hud_defaults(self):
        self.hud_order=list(WIDGETS);self.hud_size.set('compact');self.hud_rows.set(ROW_OPTIONS[0])
        self.hud_enabled.set(True)
        for k,v in self.hud_show.items():v.set(k!='show_vitals')
        for k in VITALS:self.hud_vars[k].set(False)
        self.vital_style.set('Numbers');self.globe_sizes={k:120 for k in VITALS}
        for v in self.vital_modes.values():v.set('Both')
        for v in self.hud_panel_rows.values():v.set('Shared default')
        for v in self.hud_controls.values():v.set(True)
        self.draw_hud_list();self.hud_preset('Classic');self.reset_hud_opacity()
        self.hud_net_adena_var.set(False);self.change_hud_net_adena()
    def apply_hud_config(self,*_):
        show=getattr(self,'hud_show',{}).get('show_vitals')
        if show is not None:
            old=getattr(self,'hud_config',{})
            old_visible=old.get('show_vitals',False)
            old_enabled=set(old.get('enabled',[]))
            selected={k for k in VITALS if self.hud_vars[k].get()}
            if show.get() and not old_visible and not selected:
                for k in VITALS:self.hud_vars[k].set(True)
            elif not show.get() and not old_visible and selected-set(old_enabled):show.set(True)
        self.hud_config=clean_hud(dict(globe_sizes=getattr(self,'globe_sizes',{}),vital_style=self.vital_style.get() if hasattr(self,'vital_style') else 'Numbers',vital_modes={k:v.get() for k,v in getattr(self,'vital_modes',{}).items()},panel_rows={k:v.get() for k,v in getattr(self,'hud_panel_rows',{}).items()},**{k:v.get() for k,v in getattr(self,'hud_show',{}).items()},order=self.hud_order,enabled=[k for k,v in self.hud_vars.items() if v.get()],size=self.hud_size.get(),visible=self.hud_enabled.get(),**row_settings(self.hud_rows.get()),**{k:v.get() for k,v in self.hud_controls.items()}))
        try:save_hud(self.hud_config)
        except OSError as e:self.status.set('HUD preferences not saved: '+str(e))
        if self.hud:self.hud.configure_layout(self.hud_config)
        self.preview_hud()
    def preview_hud(self):
        if not hasattr(self,'hud_preview'):return
        cv=self.hud_preview;cv.delete('all');c=self.hud_config
        self.hud_preview_images=[]
        if not c['visible']:
            cv.configure(height=32);cv.create_text(10,16,text='HUD hidden',anchor='w',fill='white');return
        panels=[hud_geometry(main_config(c),'MAIN HUD',main_controls=True)]
        if c['show_xp']:panels.append(hud_geometry(panel_config(c,'progression'),'XP / SP'))
        if c['show_loot']:panels.append(hud_geometry(panel_config(c,'loot'),'ADENA / LOOT',select_loot=True))
        if c['show_vitals']:
            if c['vital_style']=='Globes':panels.extend(hud_geometry(c,k.upper()+' GLOBE') for k in VITALS if k in c['enabled'])
            else:panels.append(hud_geometry(panel_config(c,'vitals'),'HP / MP'))
        scale=min(1,max(1,cv.winfo_width()-8)/max(g['width'] for g in panels)) if cv.winfo_width()>10 else 1
        height=round(sum(g['height']+6 for g in panels)*scale)+6
        if int(cv.cget('height'))!=height:cv.configure(height=height)
        sample={'ad':'12,500','xp':'35,000','kills':'120','eta':'3h 48m','level':'19','progress':'16.91%','loot':'4,500','cost':'3,200','sp':'2,500','spnext':'8,400','killsnext':'~367','hp':'449/505','mp':'58/187'}
        sample.update({k:display_value(p[0]/p[1],p,c['vital_modes'][k]) for k,p in (('hp',(449,505)),('mp',(58,187)))})
        def blend(colour):
            foreground=tuple(int(colour[i:i+2],16) for i in (1,3,5));background=(69,79,53);a=self.hud_opacity/100
            return '#%02x%02x%02x'%tuple(round(a*f+(1-a)*b) for f,b in zip(foreground,background))
        y0=3
        for g in panels:
            def rect(l,t,r,b,fill):cv.create_rectangle((l+3)*scale,(t+y0)*scale,(r+3)*scale,(b+y0)*scale,fill=blend(fill),outline='')
            def text(x,y,value,colour='#FFFFFF',size=None,anchor='nw',bold=False):
                cv.create_text((x+3)*scale,(y+y0)*scale,text=value,anchor=anchor,font=('Segoe UI',-max(7,round((size or g['small'])*scale)), 'bold' if bold else 'normal'),fill=blend(colour))
            if g.get('standalone_globe'):
                k=g['cells'][0][0];d=g['orb_diameter']
                im=render_globe(k,d,449/505 if k=='hp' else 58/187,sample[k]).copy()
                if self.hud_opacity!=100:im.putalpha(im.getchannel('A').point(lambda a:round(a*self.hud_opacity/100)))
                if scale!=1:im=im.resize((max(1,round(d*scale)),)*2,Image.Resampling.LANCZOS)
                photo=ImageTk.PhotoImage(im)
                self.hud_preview_images.append(photo)
                cv.create_image(3*scale,y0*scale,image=photo,anchor='nw')
                y0+=g['height']+6;continue
            rect(0,0,g['width'],g['height'],'#111419')
            if g['title']:text(8,4,g['title'],'#A0A5B0')
            if g.get('toolbar'):rect(4,g['toolbar']-1,g['width']-4,g['toolbar'],'#30291F')
            text(g['width']-33,12,'▣',anchor='center');text(g['width']-11,12,'⚙',anchor='center')
            for k,x,y,w,rh in g['cells']:
                if k in VITALS and g.get('orb_diameter'):
                    d=g['orb_diameter'];left=x+(w-d)//2
                    for l,t,r,b,col in globe_rectangles(k,d,449/505 if k=='hp' else 58/187):
                        rect(left+l,y+t,left+r,y+b,'#%02x%02x%02x'%col)
                    text(x+w//2,y+d+11,WIDGETS[k][1],'#A0A5B0',anchor='center')
                    text(x+w//2,y+d+30,sample[k],'#%02x%02x%02x'%WIDGETS[k][2],anchor='center')
                    continue
                text(x,y+3,'NET ADENA/H' if k=='ad' and self.hud_net_adena else WIDGETS[k][1],'#A0A5B0')
                text(x,y+21,'9,300' if k=='ad' and self.hud_net_adena else sample.get(k,'—'),'#%02x%02x%02x'%WIDGETS[k][2],g['large'],bold=True)
            for k,(l,t,r,b) in g['toggles'].items():
                rect(l,t,r,b,'#30291F');enabled=c['show_xp' if k=='progression' else 'show_loot']
                text(l+5,(t+b)//2,('[x] ' if enabled else '[ ] ')+('Show XP/SP' if k=='progression' else 'Show Adena/Loot'),anchor='w')
            if g['select_loot']:
                l,t,r,b=g['select_loot'];rect(l,t,r,b,'#30291F');text(l+5,(t+b)//2,'Select loot table…',anchor='w')
            if g['footer']:
                if g['status']:text(8,g['height']-14,'SESSION ACTIVE','#86E0B7',anchor='w')
                for k in ('pause','reset'):
                    if g[k]:
                        l,t,r,b=g[k];rect(l,t,r,b,'#30291F');text((l+r)//2,(t+b)//2,k.title(),anchor='center')
            y0+=g['height']+6
    def select_text_size(self,*_):
        size=self.text_size.get()
        self.pitch_entry.configure(state='normal')
        if size in TEXT_SIZES:self.pitch.set(str(TEXT_SIZES[size]))
        self.pitch_entry.configure(state='normal' if size=='Manual' else 'readonly')

    def choose_chat_colour(self,key):
        current=self.colour_vars[key].get()
        try:_,colour=colorchooser.askcolor(color=current,parent=self.root)
        except tk.TclError:_,colour=colorchooser.askcolor(parent=self.root)
        if colour:
            self.colour_vars[key].set(colour.upper());self.colour_swatches[key].configure(bg=colour)

    def set_chat_palette(self,colours):
        for key,value in colours.items():
            self.colour_vars[key].set(value);self.colour_swatches[key].configure(bg=value)

    def change_tahoma(self):
        try:set_tahoma_active(bool(self.tahoma_var.get()))
        except OSError as e:
            self.tahoma_var.set(tahoma_active());messagebox.showwarning('Tahoma recognition',str(e),parent=self.root)
    def change_numeric_templates(self):
        try:save_numeric_templates(bool(self.numeric_templates_var.get()))
        except OSError as e:messagebox.showwarning('Numeric recognition',str(e),parent=self.root)
    def apply_chat_style(self):
        if self.running or self.pending or getattr(self,'selecting',False):
            messagebox.showwarning('Chat settings','Stop tracking before applying chat settings.',parent=self.root);return False
        try:
            style=validate_style(dict(colours={k:v.get() for k,v in self.colour_vars.items()},size=self.text_size.get(),pitch=int(self.pitch.get())))
            if self.region and self.region['height']//style['pitch']<3:raise ValueError('Select a chat area at least three lines high.')
            self.chat_style=save_style(style)
            self.pitch.set(str(style['pitch']))
            self.set_chat_palette(style['colours'])
            if self.target and self.region:self.persist()
            self.status.set('Chat settings saved. Rebind the chat region if changing font size shifted the text.')
            return True
        except (ValueError,OSError) as e:
            messagebox.showwarning('Chat settings',str(e),parent=self.root);return False

    def change_backup_retention(self,*_):
        try:save_backup_retention({'1 previous version':1,'2 previous versions':2,'Keep all':0}[self.backup_retention_var.get()])
        except OSError as e:messagebox.showwarning('Backups',f'Could not save retention setting: {e}',parent=self.root)
    def change_update_channel(self,*_):
        previous=load_update_channel();selected=self.update_channel_var.get().lower()
        if selected==previous:return
        if self.update_busy or selected not in ('stable','experimental'):
            self.update_channel_var.set(previous.title());return
        if selected=='experimental' and not messagebox.askyesno('Experimental updates','Opt into experimental builds? Recognition may be inaccurate or features unstable. You can return to Stable at any time. No data is uploaded automatically.',parent=self.root):
            self.update_channel_var.set(previous.title());return
        try:save_update_channel(selected)
        except OSError as e:
            self.update_channel_var.set(previous.title());messagebox.showwarning('Updates',str(e),parent=self.root);return
        self.status.set('Update channel: '+selected.title()+'. Return to Dashboard to install available builds.')
        self.updates.channel_changed()
    def change_update_policy(self):
        value=bool(self.auto_update_var.get())
        self.auto_update=value
        try:save_auto_update(value)
        except OSError as e:messagebox.showwarning('Settings',f'Changed for this run, but could not save: {e}',parent=self.root)
    def change_hud_opacity(self,value):
        percent=max(HUD_OPACITY_MIN,min(HUD_OPACITY_MAX,round(float(value))))
        if percent==self.hud_opacity:return
        try:
            if self.hud:self.hud.set_opacity(percent)
        except RuntimeError as e:
            self.hud_opacity_var.set(self.hud_opacity)
            self.status.set(str(e));return
        self.hud_opacity=percent;self.hud_opacity_label.set(f'{percent}%');self.preview_hud()
        # Avoid rewriting preferences for every mouse motion while dragging.
        if self.hud_opacity_save_job is not None:self.root.after_cancel(self.hud_opacity_save_job)
        self.hud_opacity_save_job=self.root.after(250,self.flush_hud_opacity)
    def reset_hud_opacity(self):
        self.hud_opacity_var.set(HUD_OPACITY_DEFAULT)
        self.change_hud_opacity(HUD_OPACITY_DEFAULT)
    def flush_hud_opacity(self):
        if self.hud_opacity_save_job is not None:
            self.root.after_cancel(self.hud_opacity_save_job);self.hud_opacity_save_job=None
        try:save_hud_opacity(self.hud_opacity)
        except OSError as e:self.status.set(f'HUD opacity changed, but could not save: {e}')
    def change_hud_net_adena(self):
        self.hud_net_adena=bool(self.hud_net_adena_var.get());self.preview_hud()
        try:save_hud_net_adena(self.hud_net_adena)
        except OSError as e:self.status.set(f'HUD Adena display changed, but could not save: {e}')
    def change_focus_policy(self):
        value=bool(self.focus_pause_var.get())
        self.pause_on_blur=value;self.pause_gate.set_focus_policy(value)
        try:save_focus_pause(value)
        except OSError as e:messagebox.showwarning('Settings',f'Changed for this run, but could not save: {e}',parent=self.root)
    def toggle_appearance(self):
        mode='dark' if self.dark_mode.get() else 'light'
        theme=self.desktop_theme.get().lower()
        self.appearance.apply(mode,theme)
        try:save_appearance(mode,theme)
        except OSError as e:messagebox.showwarning('Appearance',f'Theme changed, but preference could not be saved: {e}',parent=self.root)
    @staticmethod
    def party_label(prefix,members):
        return f'{prefix}: {len(members)+1}/12 members' if members else f'{prefix}: solo / no estimates'
    def setup_party(self):
        if getattr(self,'update_busy',False):return
        self.navigate('party')
    def apply_party_members(self,members):
        if self.update_busy or (self.pending and not self.running):
            raise RuntimeError('Wait for the update or finishing OCR to complete.')
        members=roster(','.join(members))
        remember_party(members)
        self.next_party_members=list(members)
        if self.running:
            # Serialize the boundary with capture's queue timestamp.
            with self.pause_gate.lock:
                if members!=self.party_members:
                    self.party_periods.append(dict(at=datetime.now().isoformat(timespec='microseconds'),seconds=self.active_seconds,members=list(members)))
                    self.party_members=list(members)
            self.party_cache=None
            self.record_monster_context()
            self.party_status.set(self.party_label('Session party',members))
            self.refresh_totals();self.save_session(quiet=True)
        else:self.party_status.set(self.party_label('Next session',members))
    def session_statistics(self,periods=None):
        if not hasattr(self,'live_statistics'):self.live_statistics=LiveStatistics()
        if periods is None:periods=live_periods(self)
        self.live_statistics.update(self.events,getattr(self,'session_prices',{}),
                                    getattr(self,'session_loot_prices',{}),periods)
        return self.live_statistics
    def current_party_report(self):
        periods=live_periods(self)
        key=(int(self.active_seconds),id(self.events),len(self.events),
             tuple((p['at'],p['seconds'],tuple(p['members'])) for p in periods))
        cached=getattr(self,'party_cache',None)
        if cached is None or cached[0]!=key:
            data=self.session_statistics(periods).party_report(periods,self.active_seconds)
            self.party_cache=(key,data)
        return self.party_cache[1]

    def persist(self):
        if not self.target or not self.region: return
        data=dict(schema=1,title=self.target.title,window_class=self.target.window_class,width=self.target.width,height=self.target.height,pitch=int(self.pitch.get()),region=dict(self.region))
        if self.hud and self.hud.preferred is not None:data['hud_position']=list(self.hud.preferred)
        settings.save(data); self.saved=data
    def queue_hud_pause(self):
        # Native WndProc can be dispatched from inside Tcl/Tk. Never call Tk,
        # take the capture lock or change session state in that callback.
        self.inbox.put(('hud_pause',self.run_id))
    def queue_hud_reset(self):
        # Native callback only enqueues a run-tagged request.
        self.inbox.put(('hud_reset',self.run_id))
    def queue_hud_settings(self):
        # Native HUD callbacks only enqueue. Tk menus are opened on the UI thread.
        self.inbox.put(('hud_settings',self.run_id))
    def queue_panel_settings(self,panel):
        self.inbox.put(('panel_settings',(self.run_id,panel)))
    def queue_panel_toggle(self,panel):
        self.inbox.put(('panel_toggle',(self.run_id,panel)))
    def toggle_tracker_panel(self,panel):
        key={'progression':'show_xp','loot':'show_loot','vitals':'show_vitals'}.get(panel)
        if key is None or not self.running:return
        var=self.hud_show[key];var.set(not var.get());self.apply_hud_config()
    def show_hud_settings(self,panel='main'):
        if not self.running or getattr(self,'selecting',False) or getattr(self,'closing',False) or getattr(self,'update_busy',False):return
        if panel not in ('main','progression','loot','vitals'):return
        menus=getattr(self,'hud_menus',None)
        if menus is None:menus=self.hud_menus={}
        menu=menus.get(panel)
        if menu is None:
            menu=menus[panel]=tk.Menu(self.root,tearoff=False)
            if panel=='main':
                menu.add_command(label='View / edit bound areas…',command=lambda:self.select('chat',direct=True))
                menu.add_checkbutton(label='Show XP/SP',variable=self.hud_show['show_xp'],command=self.apply_hud_config)
                menu.add_checkbutton(label='Show Adena/Loot',variable=self.hud_show['show_loot'],command=self.apply_hud_config)
                menu.add_checkbutton(label='Show HP/MP',variable=self.hud_show['show_vitals'],command=self.apply_hud_config)
                menu.add_command(label='HP/MP and globe settings…',command=lambda:self.show_hud_settings('vitals'))
                menu.add_separator()
                menu.add_checkbutton(label='Pause when Lineage 2 loses focus',variable=self.focus_pause_var,command=self.change_focus_policy)
                font=tk.Menu(menu,tearoff=False)
                for size in ('compact','standard','large'):font.add_radiobutton(label=size.title(),variable=self.hud_size,value=size,command=self.apply_hud_config)
                menu.add_cascade(label='HUD font size',menu=font)
                opacity=tk.Menu(menu,tearoff=False)
                for value in (40,60,80,92,100):
                    opacity.add_radiobutton(label=f'{value}%',variable=self.hud_opacity_var,value=value,command=lambda:self.change_hud_opacity(self.hud_opacity_var.get()))
                menu.add_cascade(label='HUD opacity',menu=opacity)
                for k,v in self.hud_controls.items():menu.add_checkbutton(label='Show '+k,variable=v,command=self.apply_hud_config)
                menu.add_separator()
                menu.add_command(label='Stop session',command=self.stop)
                menu.add_command(label='HUD settings…',command=self.open_hud_settings)
            else:
                if panel=='progression':
                    menu.add_command(label='Set level / XP %…',command=self.open_quick_player_progress)
                    menu.add_command(label='Use automatic level / XP OCR',command=self.enable_player_ocr)
                    menu.add_command(label='Bind player frame…',command=lambda:self.select('frame',direct=True))
                    menu.add_command(label='Bind level digits…',command=lambda:self.select('level',direct=True))
                    menu.add_command(label='Bind XP percentage…',command=lambda:self.select('percent',direct=True))
                elif panel=='vitals':
                    menu.add_command(label='Bind player frame…',command=lambda:self.select('frame',direct=True))
                    style=tk.Menu(menu,tearoff=False)
                    for choice in ('Numbers','Globes'):
                        style.add_radiobutton(label=choice,variable=self.vital_style,value=choice,command=self.apply_hud_config)
                    menu.add_cascade(label='Display style',menu=style)
                    for k in VITALS:
                        mode=tk.Menu(menu,tearoff=False)
                        for choice in DISPLAY_MODES:
                            mode.add_radiobutton(label=choice,variable=self.vital_modes[k],value=choice,command=self.apply_hud_config)
                        menu.add_cascade(label=k.upper()+' text',menu=mode)
                        menu.add_command(label='Move '+k.upper()+' globe…',command=lambda k=k:self.place_globe(k))
                        menu.add_command(label='Resize '+k.upper()+' globe…',command=lambda k=k:self.resize_globe(k))
                else:
                    menu.add_command(label='Monster Library…',command=self.open_monster_library)
                    menu.add_command(label='Review monster kills…',command=self.open_monster_reviews)
                    menu.add_command(label='Select loot table…',command=lambda:self.capture_drop_window(direct=True))
                    menu.add_checkbutton(label='Net Adena/hr',variable=self.hud_net_adena_var,command=self.change_hud_net_adena)
                menu.add_separator()
                widgets=tk.Menu(menu,tearoff=False)
                keys={'progression':PROGRESSION,'loot':LOOT,'vitals':VITALS}[panel]
                for k in keys:
                    widgets.add_checkbutton(label=WIDGETS[k][0],variable=self.hud_vars[k],command=self.apply_hud_config)
                menu.add_cascade(label='Visible widgets',menu=widgets)
                rows=tk.Menu(menu,tearoff=False)
                for choice in ('Shared default',*ROW_OPTIONS[:2],*tuple(str(i) for i in range(1,len(keys)+1))):
                    rows.add_radiobutton(label=choice,variable=self.hud_panel_rows[panel],value=choice,command=self.apply_hud_config)
                menu.add_cascade(label='Widgets per row',menu=rows)
                menu.add_command(label='Hide this tracker',command=lambda:self.toggle_tracker_panel(panel))
        x,y=self.root.winfo_pointerxy()
        try:menu.tk_popup(x,y)
        finally:menu.grab_release()
    def place_globe(self,kind):
        globe=getattr(self.hud,'globes',{}).get(kind) if self.hud else None
        if not globe or not self.running or not self.hud_enabled.get() or not self.hud_config['show_vitals'] or self.hud_config['vital_style']!='Globes' or kind not in self.hud_config['enabled']:
            messagebox.showinfo('Move globe','Start tracking and enable the selected globe first.',parent=self.root);return
        if globe.editing:
            globe.end_move(save=False);self.status.set('Globe move cancelled.');return
        self.hud.cancel_placement();globe.begin_move()
        self.status.set(kind.upper()+' globe unlocked — drag the bar above it, then click the padlock to save.')
    def resize_globe(self,kind):
        value=simpledialog.askinteger('Resize '+kind.upper()+' globe','Diameter in pixels (80–240):',initialvalue=self.globe_sizes[kind],minvalue=80,maxvalue=240,parent=self.root)
        if value is not None:
            self.globe_sizes[kind]=value;self.apply_hud_config()
    def open_quick_player_progress(self):
        if not self.running or getattr(self,'selecting',False) or getattr(self,'update_busy',False) or getattr(self,'closing',False):return
        self.player.open_quick_manual()
    def enable_player_ocr(self):
        if not self.running or getattr(self,'selecting',False) or getattr(self,'update_busy',False) or getattr(self,'closing',False):return
        if len(self.player.protected())!=2:
            messagebox.showinfo('Player status','Bind both level and XP percentage regions first.',parent=self.root);return
        self.player.enable_auto()
    def open_hud_settings(self):
        if getattr(self,'selecting',False) or getattr(self,'update_busy',False):return
        self.root.deiconify();self.root.lift();self.navigate('settings')
        self.settings_tabs.select(self.settings_scroll['HUD'])
    def queue_loot_hud_move(self,position):
        self.inbox.put(('loot_hud_move',position))
    def monster_level(self):
        p=getattr(self,'player',None)
        if p is None:return None
        if p.config['mode']=='auto' and (p.progress.seen is None or time.monotonic()-p.progress.seen>max(15,p.config['interval']*4) or p.progress.candidate is not None):return None
        return p.progress.level
    def record_monster_context(self,initial=False):
        if not hasattr(self,'monster_library') or not (self.running or initial):return
        ctx=monsters.context(self.monster_library,self.monster_level(),not self.party_members)
        # Store only state changes. Use capture timestamps for delayed OCR.
        if not self.monster_contexts or self.monster_contexts[-1]['context']!=ctx:
            self.monster_contexts.append(dict(at='' if initial else datetime.now().isoformat(timespec='microseconds'),context=ctx))
    def set_monster_library(self,lib):
        monsters.save(lib);self.monster_library=lib
        if self.running:
            self.monster_tracking=True;self.record_monster_context();self.save_session(quiet=True)
        self.update_drop_targets()
        if getattr(self,'monster_window',None):self.monster_window.refresh()
    def save_monster_profile(self,p):
        from copy import deepcopy
        lib=deepcopy(self.monster_library);key=p['id']
        first=not lib['profiles']
        lib['profiles'][key]=p
        if key not in lib['active']:lib['active'].append(key)
        if first:lib['default']=key
        self.set_monster_library(lib)
    def open_monster_library(self):
        if getattr(self,'selecting',False) or getattr(self,'update_busy',False):return
        self.root.deiconify();self.root.lift();self.navigate('monsters')
    def open_monster_reviews(self):
        if getattr(self,'update_busy',False) or not self.session_id:return
        self.root.deiconify();self.root.lift();self.navigate('kill_review')
        self.build_monster_reviews()
    def build_monster_reviews(self):
        page=self.pages['kill_review'];old=getattr(self,'kill_review_window',None)
        if not self.session_id:
            for child in page.winfo_children():child.destroy()
            self.kill_review_window=None
            ttk.Label(page,text='No session selected.',style='Muted.TLabel').pack(anchor='w')
            ttk.Button(page,text='Back to reviews',command=self.open_reviews).pack(anchor='w',pady=5)
            return
        if old and old.session==self.session_id:
            old.refresh();return
        for child in page.winfo_children():child.destroy()
        self.kill_review_window=KillReviewWindow(self,page)
    def edit_monster(self,key):
        old=getattr(self,'drop_editor',None)
        if old and old.win.winfo_exists():old.win.destroy()
        self.drop_edit_profile=self.monster_library['profiles'][key]
        self.open_drop_editor()
    def open_drop_editor(self,image=None):
        if getattr(self,'selecting',False) or getattr(self,'update_busy',False):return
        existing=getattr(self,'drop_editor',None)
        if existing and existing.win.winfo_exists():existing.win.lift();return
        self.drop_editor=DropEditor(self,image)
        self.drop_edit_profile=None
    def queue_select_loot(self):
        # Native HUD click only queues an action; Tk handles the screenshot flow.
        self.inbox.put(('select_loot',self.run_id))
    def capture_drop_window(self,direct=False):
        if getattr(self,'selecting',False) or getattr(self,'closing',False) or getattr(self,'update_busy',False) or (self.pending and not self.running):return
        if not direct and not messagebox.askokcancel('Select loot table','Open the monster Drop tab and focus the game within five seconds. Select the whole table in the screenshot. Tracking pauses for capture; resume after importing. Existing monsters stay saved; importing another monster adds it to the library.',parent=self.root):return
        existing=getattr(self,'drop_editor',None)
        if existing and existing.win.winfo_exists():existing.win.destroy()
        if self.running and not self.pause_gate.snapshot()[0]:self.toggle_pause()
        self.selecting=True
        if self.hud:self.hud.cancel_placement();self.hud.hide()
        self.root.withdraw();self.root.after(150 if direct else 5000,lambda:self.take_drop_screenshot(direct))
    def take_drop_screenshot(self,direct=False):
        def finish(image=None):
            self.selecting=False;self.root.deiconify()
            if image is not None:
                self.drop_edit_profile=None;self.open_drop_editor(image)
        try:
            api=Windows();target=self.selection_target(api,direct)
            if self.target and (target.title,target.window_class)!=(self.target.title,self.target.window_class):raise RuntimeError('Focus the calibrated Lineage 2 client.')
            if not self.target and not messagebox.askyesno('Confirm game window',f'Capture {target.title!r}? Confirm only for Lineage 2.',parent=self.root):finish();return
            with mss.mss() as screen:
                full=dict(left=0,top=0,width=target.width,height=target.height)
                rect,reason=capture_region(api,target,full,screen.monitors[0],pause_on_blur=not direct)
                if not rect:raise RuntimeError(reason)
                shot=Image.frombytes('RGB',(rect['width'],rect['height']),screen.grab(rect).rgb)
                if capture_region(api,target,full,screen.monitors[0],pause_on_blur=not direct)[0]!=rect:raise RuntimeError('Game moved during capture.')
            try:OverlayCropWindow(self.root,shot,finish,finish,rect)
            except Exception as e:
                diagnostic('Loot selection overlay fallback: %s',e)
                CropWindow(self.root,shot,finish,finish)
        except Exception as e:
            self.selecting=False;self.root.deiconify()
            if direct:self.capture_drop_window()
            else:messagebox.showerror('Monster window',str(e),parent=self.root);self.open_drop_editor()
    def update_drop_targets(self):
        if not hasattr(self,'drop_config'):return
        if not hasattr(self,'monster_library'):return
        if self.monster_counts_cache is None:self.monster_counts_cache=monsters.counts(self.events,self.monster_kills)
        counts_by_monster,monster_names,unknown=self.monster_counts_cache
        if hasattr(self,'current_farm'):
            default=self.monster_library.get('default');p=self.monster_library['profiles'].get(default)
            farm_name=p['drop']['monster'] if p else 'No default monster selected'
            if self.current_farm.get()!=farm_name:self.current_farm.set(farm_name)
            farm_text=f'{counts_by_monster[default]:,} identified kills · Default' if p else 'Choose a monster in your library'
            if self.farm_kills.get()!=farm_text:self.farm_kills.set(farm_text)
        rows=monsters.forecasts(self.monster_library,counts_by_monster,self.active_seconds)
        if hasattr(self,'overview_drops'):
            for i,(name,wait) in enumerate(self.overview_drops):
                drop_name,drop_wait=rows[i] if i<len(rows) else ('No targets selected' if i==0 else '','')
                if name.get()!=drop_name:name.set(drop_name)
                if wait.get()!=drop_wait:wait.set(drop_wait)
        if isinstance(self.hud,HudPair):self.hud.set_targets('Monster targets',rows[:12])
        if hasattr(self,'drop_summary'):
            rates=' • '.join(f"{monster_names[k]}: {v:,} killed ({v*3600/max(1,self.active_seconds):,.0f}/h)" for k,v in counts_by_monster.items())
            summary=f'Monster kills: {rates or "none identified"} | Unidentified: {unknown:,}' + ('\nDesired drops (average waits): '+' • '.join(name+': '+value for name,value in rows) if rows else '')+('\nHUD shows first 12 targets; all listed here.' if len(rows)>12 else '')
            if self.drop_summary.get()!=summary:self.drop_summary.set(summary)
    def queue_hud_move(self,position):
        self.inbox.put(('hud_move',position))
    def save_hud_position(self,position):
        if not self.saved:return
        try:
            data=dict(self.saved,hud_position=list(position)); settings.save(data); self.saved=data
        except Exception as e:self.append(f'WARNING: HUD position could not be saved: {e}')
    def pitch_changed(self,*_):
        if self.running or self.pending or not self.saved: return
        try:
            data=dict(self.saved,pitch=int(self.pitch.get())); settings.save(data); self.saved=data
        except (ValueError, OSError): pass
    def select(self,kind='chat',direct=False):
        if getattr(self,'update_busy',False) or self.selecting or self.closing:return
        if self.pending and not self.running:
            messagebox.showinfo('Bound areas','Wait for the current session to finish processing.');return
        if not direct and not messagebox.askokcancel('Bound areas','Focus Lineage 2 within five seconds. A selection overlay will appear over the game. Tracking stays paused until you resume.'):return
        if self.running and not self.pause_gate.snapshot()[0]:self.toggle_pause()
        self.selection_direct=direct
        self.selecting=True
        if self.hud:self.hud.cancel_placement();self.hud.hide()
        self.player.generation+=1
        self.root.withdraw();self.root.after(150 if direct else 5000,lambda:self.selector(kind,direct))
    def selection_target(self,api,direct=False):
        # The HUD menu may briefly take focus. Only reuse the exact saved
        # client identity, and only capture if its entire client is unobscured.
        if direct and self.target and api.usable(self.target.hwnd) and api.pid(self.target.hwnd)==self.target.pid:
            if api.foreground()==self.target.hwnd:return api.bind_foreground()
            return self.target
        return api.bind_foreground()
    def selector(self,kind='chat',direct=False):
        try:
            api=Windows();target=self.selection_target(api,direct)
            previous=self.target
            if self.running and previous and (target.title,target.window_class)!=(previous.title,previous.window_class):
                raise RuntimeError('Focus the same Lineage 2 client type used by this session.')
            with mss.mss() as screen:
                full=dict(left=0,top=0,width=target.width,height=target.height)
                rect,reason=capture_region(api,target,full,screen.monitors[0],pause_on_blur=not direct)
                if not rect:raise RuntimeError(reason)
                shot=Image.frombytes('RGB',(rect['width'],rect['height']),screen.grab(rect).rgb)
                if capture_region(api,target,full,screen.monitors[0],pause_on_blur=not direct)[0]!=rect:raise RuntimeError('Game moved during capture. Try again.')
            if not previous or (target.hwnd,target.pid)!=(previous.hwnd,previous.pid):
                if not messagebox.askyesno('Confirm game window',f'Use {target.title!r}? Confirm only if this is your Lineage 2 game.',parent=self.root):
                    self.finish_region_editor(False);return
            regions=draft_regions(target,previous,self.region,self.player.config)
            def commit(t,r):
                self.apply_bound_regions(t,r)
                self.player.preview_regions(shot)
            try:OverlayRegionEditor(self,target,shot,regions,kind,commit,self.finish_region_editor,rect)
            except Exception as e:
                diagnostic('Selection overlay fallback: %s',e)
                RegionEditor(self,target,shot,regions,kind,commit,self.finish_region_editor)
        except Exception as e:
            self.finish_region_editor(False)
            if direct:self.select(kind)
            else:messagebox.showerror('Capture',str(e),parent=self.root)
    def apply_bound_regions(self,target,regions):
        if self.running and not self.pause_gate.snapshot()[0]:raise RuntimeError('Pause the session first.')
        if self.pending and not self.running:raise RuntimeError('Wait for the finishing session.')
        pitch=self.session_pitch if self.running else int(self.pitch.get())
        player=self.player;old=player.config
        data,status=calibration_data(target,regions,pitch,old,self.hud.preferred if self.hud else None)
        # Persist both calibration records before replacing the live binding.
        # Restore the original status preferences if the chat write fails.
        save_status(status)
        try:settings.save(data)
        except Exception:
            save_status(old);raise
        if self.running:self.pause_gate.replace_binding(target,data['region'])
        self.target=target;self.region=dict(data['region']);self.saved=data
        changed=status!=old
        player.config=status;player.generation+=1;player.next_read=0
        player.calibration_preview={};player.last_binding=binding_for(target);player.last_status_attempt=None
        if changed and status['mode']=='auto':player.progress.clear()
        if hasattr(player,'regions'):player.region_labels()
        self.capture_state='WAITING FOR CHAT'
        if self.running:self.append('SESSION: Bound areas updated while paused; chat will establish a fresh baseline.')
        self.status.set('Bound areas saved. Resume when ready.' if self.running else 'Bound areas saved. Ready to start.')
    def finish_region_editor(self,resume):
        self.selecting=False
        if getattr(self,'selection_direct',False):self.root.iconify()
        else:self.root.deiconify()
        self.selection_direct=False
        if resume and self.running and self.pause_gate.snapshot()[0]:self.toggle_pause()
    def start(self,rollover=None):
        if getattr(self,'update_busy',False):return
        lock=getattr(self,'archive_backup_lock',None)
        if lock is not None and lock.locked():
            messagebox.showinfo('History backup','A history backup is in progress. Start tracking after it finishes.',parent=self.root);return
        if self.running or self.pending or self.closing or getattr(self,'selecting',False):return
        if rollover is None and hasattr(self,'colour_vars') and not self.apply_chat_style():return
        if self.saved and (not self.target or not self.api.usable(self.target.hwnd) or self.api.pid(self.target.hwnd)!=self.target.pid):
            self.target=self.api.find_saved(self.saved)
        if not self.region or not self.target:
            messagebox.showwarning('Select area','Open the saved game at the original client size, or bind the game and select chat. If several matching clients are open, close the others or bind manually.'); return
        try:
            pitch=rollover['pitch'] if rollover is not None else int(self.pitch.get()); assert 10<=pitch<=40 and self.region['height']//pitch>=3
            pytesseract.get_tesseract_version()
        except Exception as e: messagebox.showerror('Setup',f'Check line height and Tesseract installation.\n{e}'); return
        if rollover is None:
            try: self.persist()
            except Exception as e: messagebox.showwarning('Settings',f'Calibration could not be saved: {e}')
            if not self.save_session():return
        if not self.archive:
            messagebox.showerror('Session storage','History storage is unavailable. Restart the tracker after fixing storage.');return
        self.session_prices=dict(rollover['prices'] if rollover is not None else self.default_prices);self.consumable_report=cost_report([])
        self.session_loot_prices=dict(rollover.get('loot_prices',self.default_loot_prices) if rollover is not None else self.default_loot_prices);self.loot_report=loot_report([]);self.loot_rows={}
        self.party_members=list(rollover['party'] if rollover is not None else self.next_party_members)
        self.party_periods=[dict(at='',seconds=0,members=list(self.party_members))];self.party_cache=None
        self.party_status.set(self.party_label('Session party',self.party_members))
        self.session_id=new_id(); self.session_date=now(); self.session_end=None; self.session_complete=None; self.last_archive_save=0
        if self.review_win and self.review_win.winfo_exists():
            self.review_tree.delete(*self.review_tree.get_children());self.review_selected=None
        self.reviews=ReviewQueue(); self.refresh_reviews()
        self.events=[]; self.raw=[]; self.kills=0; self.totals.clear(); self.tree.delete(*self.tree.get_children());
        if hasattr(self,'player'):self.player.begin_sp_session()
        if hasattr(self,'monster_library'):
            self.monster_kills={};self.monster_contexts=[];self.monster_counts_cache=None;self.monster_tracking=bool(self.monster_library['profiles'])
        if hasattr(self,'consumable_tree'):self.consumable_tree.delete(*self.consumable_tree.get_children())
        if hasattr(self,'cost_status'):self.cost_status.set('No recorded consumable costs.')
        if hasattr(self,'loot_status'):self.loot_status.set('No recorded loot values.')
        self.gaps=0; self.active_seconds=0.0; self.started=time.monotonic(); self.ended=None; self.run_id+=1; self.running=True; self.pending=2
        self.pause_gate=PauseGate(self.pause_on_blur); self.halt=threading.Event(); self.jobs=queue.Queue(maxsize=120); self.start_btn.config(state='disabled'); self.stop_btn.config(state='normal')
        paused=bool(rollover and rollover['paused'])
        if paused:self.pause_gate.toggle()
        self.pause_btn.config(text='Resume' if paused else 'Pause',state='normal')
        if hasattr(self,'reset_btn'):self.reset_btn.config(state='normal')
        self.log.config(state='normal'); self.log.delete('1.0','end'); self.log.config(state='disabled'); self.status.set('Fresh session paused — click Resume to continue.' if paused else 'Waiting for readable Lineage 2 chat. Existing messages will not be counted.')
        if hasattr(self,'dashboard'):self.dashboard.update_metrics(0,0,0,0)
        if not self.save_session():
            self.running=False; self.pending=0; self.started=None; self.session_id=None; self.start_btn.config(state='normal'); self.stop_btn.config(state='disabled'); self.pause_btn.config(state='disabled')
            if hasattr(self,'reset_btn'):self.reset_btn.config(state='disabled')
            return
        self.record_monster_context(initial=True)
        self.session_pitch=pitch;self.capture_state='WAITING FOR CHAT'
        self.session_templates=load_numeric_templates()
        self.ocr_evidence=OcrEvidence() if hasattr(self,'ocr_evidence_var') and self.ocr_evidence_var.get() else None
        self.session_colours=rollover['colours'] if rollover is not None else (dict(self.chat_style['colours']) if hasattr(self,'chat_style') else None)
        self.ocr_exited=threading.Event()
        try:
            threading.Thread(target=self.worker,args=(self.jobs,),daemon=True,name='ChatOCR').start()
        except Exception:
            diagnostic('OCR worker startup failed',exc_info=True)
            self.ocr_exited.set()
            self.inbox.put(('gap','Could not start OCR worker.'))
            self.inbox.put(('done','ocr'))
            self.inbox.put(('done','capture'))
            self.stop()
            return
        try:
            threading.Thread(target=self.capture,args=(self.target,dict(self.region),pitch,self.halt,self.jobs,self.pause_gate),daemon=True,name='ChatCapture').start()
        except Exception:
            diagnostic('Capture worker startup failed',exc_info=True)
            self.inbox.put(('gap','Could not start capture worker.'))
            signal_end(self.jobs,self.ocr_exited)
            self.inbox.put(('done','capture'))
            self.stop()
    def capture(self,target,region,pitch,halt,jobs,gate):
        revision=None; old=None; failures=0; last_active=None; last_status=None
        frames=0; batches=0; last_report=time.monotonic()
        alignment=None; last_alignment_check=0; state=None; old_rgb=None; clipped=False; obscured_since=None
        def capture_state(value):
            nonlocal state
            if value!=state:self.inbox.put(('capture_state',value));state=value
        def status(message):
            nonlocal last_status
            if message != last_status:
                self.inbox.put(('status',message)); last_status=message
                diagnostic('capture status: %s',message.replace(target.title,'[game]') if target.title else message)
        def pause(message):
            nonlocal old, failures, last_active, alignment, old_rgb, obscured_since
            old=None; old_rgb=None; failures=0; last_active=None;alignment=None;obscured_since=None
            capture_state('WAITING FOR CHAT');status(message)
        def wait_background(message):
            nonlocal last_active,obscured_since,old,old_rgb,alignment,failures
            with gate.lock:
                if halt.is_set() or not gate.accepts(revision):return
                now=time.monotonic()
                if last_active is not None:self.active_seconds+=max(0,now-last_active)
                last_active=now
                if obscured_since is None:obscured_since=now
                # Short interruptions may be recoverable via the usual row
                # overlap. After a long interruption a fresh baseline is safer.
                if old is not None and now-obscured_since>30:
                    old=None;old_rgb=None;alignment=None;failures=0
                    self.inbox.put(('gap','Chat was hidden for over 30 seconds; unread rewards may have been missed.'))
            capture_state('CHAT HIDDEN');status(message)
        try:
            api=Windows()
            with mss.mss() as s:
                while not halt.is_set():
                    tick=time.monotonic()
                    manual,current,pause_on_blur,target,region=gate.capture_context(target,region)
                    if current!=revision:
                        old=None;old_rgb=None; failures=0; last_active=None; revision=current;alignment=None;obscured_since=None
                        capture_state('WAITING FOR CHAT')
                    if manual:
                        pause('Manually paused — click Resume to continue.'); halt.wait(.05); continue
                    rect,reason=capture_region(api,target,region,s.monitors[0],pause_on_blur=pause_on_blur)
                    if rect is None:
                        if not pause_on_blur and reason and reason.startswith(BACKGROUND_WAIT):wait_background(reason)
                        else:pause(reason)
                        halt.wait(.05); continue
                    shot=s.grab(rect)
                    # Discard frames if focus or geometry changed while capturing.
                    after,reason=capture_region(api,target,region,s.monitors[0],pause_on_blur=pause_on_blur)
                    if after!=rect:
                        if not pause_on_blur and reason and reason.startswith(BACKGROUND_WAIT):wait_background(reason)
                        else:pause(reason or 'Paused — window moved during capture; resynchronising.')
                        halt.wait(.05); continue
                    rgb=np.asarray(shot)[:,:,:3][:,:,::-1]; colours=getattr(self,'session_colours',None)
                    if colours:
                        if alignment is None or tick-last_alignment_check>=2:
                            measured=row_alignment(rgb,pitch,colours);last_alignment_check=tick
                            # Reproject the last committed frame onto the new
                            # lattice instead of dropping messages that scrolled
                            # in while the detector was establishing confidence.
                            # Refine an uncertain zero-phase baseline as soon
                            # as a usable sparse anchor appears. Once confirmed,
                            # only a confident lattice may replace it.
                            refine=alignment is not None and not alignment[2] and not measured[2] and measured[1]!=0 and measured[0]==alignment[0] and alignment[1]==0
                            if alignment is None or refine or (measured[2] and measured[:2]!=alignment[:2]):
                                if old_rgb is not None and old_rgb.shape==rgb.shape:
                                    old,_=aligned_rows(old_rgb,*measured[:2],colours)
                                else:old=None
                                failures=0;alignment=measured
                                diagnostic('Chat row calibration: configured=%d detected=%d phase=%d confident=%s',pitch,*alignment)
                            elif measured[2] and measured[:2]==alignment[:2]:alignment=measured
                            clipped=bottom_clipped(rgb,*alignment[:2],colours)
                        new,row_rgb=aligned_rows(rgb,*alignment[:2],colours)
                    else:
                        new=rows_of(rgb,pitch);row_rgb=rgb[:len(new)*pitch].reshape(len(new),pitch,rgb.shape[1],3)
                    # Commit only if the same unpaused revision is still current.
                    # A pause/resume during screen capture discards the stale frame.
                    with gate.lock:
                        if halt.is_set() or not gate.accepts(revision):
                            old=None;old_rgb=None; failures=0; last_active=None; alignment=None;obscured_since=None;continue
                        now=time.monotonic()
                        if last_active is not None: self.active_seconds+=max(0,now-last_active)
                        last_active=now;frames+=1
                        returning=obscured_since is not None;obscured_since=None
                        if returning and old is None:
                            self.inbox.put(('gap','Chat became visible again; a fresh baseline is required. Some rewards may have been missed.'))
                        if now-last_report>=10:
                            diagnostic('capture progress: frames=%d queued_batches=%d active_seconds=%.1f',frames,batches,self.active_seconds)
                            last_report=now
                        if clipped:
                            status('Chat bottom is clipped. Rebind the system-message panel and use Auto-fit chat, or include the full last line and a small margin. Tracking complete rows only.')
                        else:status(f'Tracking {target.title} — '+('focused only.' if pause_on_blur else 'visible chat, including in background.'))
                        if old is None:
                            old=new;old_rgb=rgb.copy() if colours else None;capture_state('CHAT READY' if new.sum()>=24 else 'WAITING FOR CHAT')
                        else:
                            shift=overlap(old,new)
                            if shift is None:
                                failures+=1;capture_state('SYNCING CHAT')
                                if returning:failures=4
                                if failures>=4:
                                    self.inbox.put(('gap','No reliable row overlap; resynchronised without counting ambiguous lines.')); old=new;old_rgb=rgb.copy() if colours else None; failures=0
                            else:
                                failures=0;capture_state('SESSION ACTIVE' if batches else 'CHAT READY')
                                if shift:
                                    try:
                                        jobs.put_nowait((datetime.now().isoformat(timespec='microseconds'),row_rgb[-shift:].copy()));batches+=1;capture_state('SESSION ACTIVE')
                                        performance.observe_queue(jobs.qsize())
                                        if getattr(self,'ocr_evidence',None) is not None:self.ocr_evidence.frame(rgb,alignment,pitch)
                                    except queue.Full:
                                        performance.observe_queue(jobs.maxsize);performance.record_drop(int(shift))
                                        self.inbox.put(('gap','OCR backlog full; some lines dropped.'))
                                old=new;old_rgb=rgb.copy() if colours else None
                    halt.wait(max(0,.05-(time.monotonic()-tick)))
        except Exception as e:
            diagnostic('capture exception',exc_info=True)
            self.inbox.put(('gap',f'Capture stopped: {e}')); halt.set()
        finally:
            diagnostic('capture ended: frames=%d queued_batches=%d active_seconds=%.1f',frames,batches,self.active_seconds)
            signal_end(jobs,getattr(self,'ocr_exited',None))
            self.inbox.put(('done','capture'))
    def worker(self,jobs):
        try:self._worker_loop(jobs)
        except Exception:
            diagnostic('OCR worker terminated unexpectedly',exc_info=True)
            self.inbox.put(('gap','OCR worker stopped unexpectedly; buffered lines may be lost.'))
            if hasattr(self,'halt'):self.halt.set()
        finally:
            if hasattr(self,'ocr_exited'):self.ocr_exited.set()
            self.inbox.put(('done','ocr'))
    def _worker_loop(self,jobs):
        deferred=None
        while True:
            job=deferred if deferred is not None else jobs.get()
            deferred=None
            if job is None:break
            ts,rows=job
            # Coalesce compatible rows only: automatic alignment can change
            # pitch mid-session while previous OCR jobs remain queued.
            end=False; group=[rows]
            while sum(len(x) for x in group)<16:
                try: nxt=jobs.get_nowait()
                except queue.Empty:break
                if nxt is None: end=True; break
                if nxt[0]!=ts or nxt[1].shape[1:]!=rows.shape[1:]:
                    deferred=nxt;break
                group.append(nxt[1])
            started=time.perf_counter();failed=False
            try:
                performance.observe_queue(jobs.qsize()+(deferred is not None))
                colours=getattr(self,'session_colours',None)
                batch=group[0] if len(group)==1 else np.concatenate(group)
                evidence=getattr(self,'ocr_evidence',None)
                if colours and evidence is not None:results=configured_ocr_rows(batch,colours,use_templates=getattr(self,'session_templates',False),evidence=evidence)
                else:results=(configured_ocr_rows(batch,colours,use_templates=True) if getattr(self,'session_templates',False) else configured_ocr_rows(batch,colours)) if colours else ocr_rows(batch)
                for kind,line in results:
                    if line.strip():self.inbox.put((kind,(ts,line)))
            except Exception as e:
                failed=True;diagnostic('OCR exception',exc_info=True)
                self.inbox.put(('gap',f'OCR error: {e}'))
            finally:performance.record('chat_batch',time.perf_counter()-started,failed)
            if end:break
    def toggle_pause(self):
        if not self.running or getattr(self,'selecting',False):return
        paused=self.pause_gate.toggle()
        diagnostic('manual pause: %s',paused)
        self.pause_btn.config(text='Resume' if paused else 'Pause')
        self.status.set('Manually paused — click Resume to continue. Buffered lines may still finish.' if paused else 'Resuming — keep Lineage 2 chat visible. Chat will resynchronise.')
        self.append('SESSION: Manually paused.' if paused else 'SESSION: Resumed; skipped messages will not be recovered.')
    def reset_session(self):
        if not self.running or self.closing or getattr(self,'selecting',False) or getattr(self,'update_busy',False) or getattr(self,'reset_request',None) is not None:return
        # Keep the active configuration, not unapplied edits in Settings.
        colours=getattr(self,'session_colours',None)
        self.reset_request=dict(pitch=self.session_pitch, colours=dict(colours) if colours is not None else None, prices=dict(self.session_prices), loot_prices=dict(getattr(self,'session_loot_prices',{})), party=list(self.party_members), paused=self.pause_gate.snapshot()[0])
        self.stop()
        self.status.set('Resetting — saving this session and finishing buffered OCR…')
    def stop(self):
        # Signal the producer before touching any native window or UI control.
        if self.running:self.halt.set(); self.running=False; self.ended=time.monotonic(); self.session_end=now(); self.stop_btn.config(state='disabled'); self.pause_btn.config(text='Pause',state='disabled'); self.status.set('Stopped capturing; processing buffered lines…')
        if self.hud:
            try:self.hud.cancel_placement();self.hud.hide()
            except Exception:
                diagnostic('HUD shutdown failed',exc_info=True)
                hud,self.hud=self.hud,None
                try:hud.close()
                except Exception:diagnostic('HUD cleanup failed',exc_info=True)
        if hasattr(self,'reset_btn'):self.reset_btn.config(state='disabled')
    def append(self,s):
        # Bound only the display; raw messages and recorded events are untouched.
        follow=self.log.yview()[1]>=.999
        self.log.config(state='normal')
        try:
            self.log.insert('end',s+'\n',('accepted' if s.startswith('✓') else 'review' if 'REVIEW' in s or s.startswith('WARNING') else 'ignored',))
            lines=int(self.log.index('end-1c').split('.')[0])-1
            if lines>5500:self.log.delete('1.0',f'{lines-5000+1}.0')
            if follow:self.log.see('end')
        finally:self.log.config(state='disabled')
    def tick(self):
        try:
            with performance.timed('ui_tick'):self.process_inbox()
            if hasattr(self,'telemetry'):
                self.present('Telemetry',self.telemetry.refresh)
        except Exception:
            diagnostic('UI processing exception',exc_info=True)
            self.status.set('Tracker UI error — see tracker-diagnostics.log in LocalAppData. Stop and restart the session if needed.')
            if self.running:self.stop()
        finally:
            try:
                if self.root.winfo_exists():self.root.after(100,self.tick)
            except tk.TclError:pass
    def process_inbox(self):
        changed=False; finished=False; reviews_changed=False
        self.record_monster_context()
        performance.observe_inbox(self.inbox.qsize())
        for kind,data in drain_inbox(self.inbox):
            performance.record_ui_message()
            if kind=='hud_pause':
                if self.running and data==self.run_id:self.toggle_pause()
            elif kind=='hud_reset':
                if self.running and data==self.run_id:self.reset_session()
            elif kind=='hud_settings':
                if self.running and data==self.run_id:self.show_hud_settings()
            elif kind in ('panel_settings','panel_toggle'):
                run,panel=data
                if self.running and run==self.run_id:
                    if kind=='panel_settings':self.show_hud_settings(panel)
                    else:self.toggle_tracker_panel(panel)
            elif kind=='select_loot':
                if self.running and data==self.run_id:self.capture_drop_window(direct=True)
            elif kind=='hud_move':self.save_hud_position(data)
            elif kind in ('loot_hud_move','main_hud_move','vitals_hud_move','hp_globe_move','mp_globe_move'):
                try:write_preference({'loot_hud_move':'loot_hud_position','main_hud_move':'main_hud_position','vitals_hud_move':'vitals_hud_position','hp_globe_move':'hp_globe_position','mp_globe_move':'mp_globe_position'}[kind],list(data))
                except OSError as e:self.status.set('HUD position not saved: '+str(e))
            elif kind=='done':
                self.pending-=1
                if data in ('capture','ocr') and self.running:self.stop()
                if not self.pending:
                    finished=True; self.start_btn.config(state='normal'); self.status.set('Session complete. Review OCR lines and warnings before relying on totals.')
            elif kind=='capture_state':self.capture_state=data
            elif kind=='status':
                if self.running and not self.pause_gate.snapshot()[0] and not data.startswith('Manually paused'): self.status.set(data)
            elif kind=='gap':self.gaps+=1; self.append('WARNING: '+data); self.raw.append((datetime.now().isoformat(timespec='seconds'),'gap',data)); changed=True
            elif kind=='uncertain' or kind.startswith('uncertain:'):
                ts,line=data; self.gaps+=1; r=self.reviews.add(ts,line,category=kind.partition(':')[2] or None); self.raw.append((ts,'uncertain',f'#{r.id}: {line}')); self.append(f'REVIEW #{r.id} (not counted): '+line); reviews_changed=True; changed=True
            elif kind in ('xp_partial','sp_partial','xp_recovered'):
                ts,line=data; event=parse_xp_resolution(kind,line)
                self.raw.append((ts,kind,line))
                if event:
                    typ,who,item,q,sp=event; self.events.append((ts,typ,who,item,q,sp,line))
                    if q is not None: self.totals[(who,item)]+=q
                    if sp is not None: self.totals[(who,'SP')]+=sp
                    if q is None or sp is None:
                        self.gaps+=1; r=self.reviews.add(ts,line,len(self.events)-1,q,sp); reviews_changed=True
                        label='XP counted; SP unknown' if sp is None else 'SP counted; XP unknown'
                        self.append(f'REVIEW #{r.id} ({label}): '+line)
                    else: self.append('✓ (SP majority): '+line)
                    changed=True
            elif kind in ('line','template_line'):
                ts,line=data; event=parse(line); self.raw.append((ts,('template' if kind=='template_line' else 'parsed') if event else 'ignored',line)); self.append(('✓ [digit template] ' if kind=='template_line' and event else '✓ ' if event else '  ')+line)
                if event:
                    typ,who,item,q,sp=event; self.events.append((ts,typ,who,item,q,sp,line))
                    if typ!='consumable':self.totals[(who,item)]+=q
                    if typ=='xp':self.totals[(who,'SP')]+=sp
                    changed=True
        if reviews_changed:self.refresh_reviews()
        if changed: self.refresh_totals()
        if finished and hasattr(self,'player'):self.player.tick(finished=True)
        if self.session_id and (finished or (self.running and time.monotonic()-self.last_archive_save>=15)):
            saved=self.save_session(quiet=not finished)
            if saved and finished:self.status.set('Session saved. Open Session history to rename or merge it.')
            if finished and getattr(self,'reset_request',None) is not None:
                request=self.reset_request;self.reset_request=None
                if saved and not self.closing:
                    # Both old workers have finished and the archive is committed.
                    # Start with a fresh capture baseline and never replay old rows.
                    self.start(rollover=request)
                    if self.running and getattr(self,'history_window',None):self.history_window.refresh()
                elif not saved:self.status.set('Reset cancelled — previous session could not be saved. Retry saving before starting another session.')
        if self.closing and not self.pending:
            self.closing=False
            if self.close():return
        if hasattr(self,'player'):self.player.tick()
        self.record_monster_context()
        self.present('Live overview',self.refresh_live_presentation)
    def present(self,name,callback,*args,**kwargs):
        if not hasattr(self,'presentation_guard'):
            def failed(component,error):
                diagnostic('Presentation failed: %s',component,exc_info=True)
                try:self.append(f'WARNING: {component} display may be stale; tracking continues. See diagnostics.')
                except Exception:pass
            def recovered(component):
                diagnostic('Presentation recovered: %s',component)
            self.presentation_guard=PresentationGuard(failed,recovered)
        return self.presentation_guard.run(name,callback,*args,**kwargs)
    def refresh_live_presentation(self):
        self.present('Monster targets',self.update_drop_targets)
        if hasattr(self,'session_state'):
            state=('Paused' if self.pause_gate.snapshot()[0] else getattr(self,'capture_state','SESSION ACTIVE').title()) if self.running else ('Finishing session' if self.pending else 'Idle')
            if self.session_state.get()!=state:self.session_state.set(state)
            d=int(self.active_seconds);clock=f'{d//3600:02}:{d//60%60:02}:{d%60:02}'
            if self.session_clock.get()!=clock:self.session_clock.set(clock)
        if hasattr(self,'session_panel'):self.present('Session controls',self.session_panel.sync)
        loot,loot_types=personal_loot(self.totals) if hasattr(self,'session_panel') else (0,0)
        if hasattr(self,'recent_loot'):self.present('Recent loot',self.recent_loot.update_events,self.events)
        if hasattr(self,'trend'):
            if isinstance(self.trend,PrestigeTrend):self.present('Performance chart',self.trend.sample,self.session_id,self.active_seconds,self.totals['You','XP / SP'],self.running,self.totals['You','Adena'],self.kills,self.totals['You','SP'],loot)
            else:self.present('Performance chart',self.trend.sample,self.session_id,self.active_seconds,self.totals['You','XP / SP'],self.running,self.totals['You','Adena'],self.kills)
        if self.started is not None:
            dur=self.active_seconds; h=max(1,dur)/3600; xp=self.totals[('You','XP / SP')]; sp=self.totals[('You','SP')]; ad=self.totals[('You','Adena')]
            widgets=getattr(getattr(self,'player',None),'widgets',{})
            eta=widgets.get('eta',('', '—'))[1];left=widgets.get('killsnext',('', '—'))[1]
            if hasattr(self,'dashboard'):
                args=(dur,ad,xp,self.kills,self.consumable_report['cost'],self.consumable_report['unpriced'],eta,left)
                if isinstance(self.dashboard,PrestigeCards):self.present('Dashboard cards',self.dashboard.update_metrics,*args,sp=sp,loot=loot,types=loot_types)
                else:self.present('Dashboard cards',self.dashboard.update_metrics,*args)
            if hasattr(self,'session_panel'):self.present('Session statistics',self.session_panel.update_metrics,dur,xp,sp,ad,loot,self.kills,self.consumable_report['cost'],self.consumable_report['unpriced'])
        elif hasattr(self,'session_panel'):self.present('Session statistics',self.session_panel.update_metrics,0,0,0,0,0,0)
        if self.started is not None:
            if hasattr(self,'progress_ring'):self.progress_ring.update_metrics(widgets.get('level',('', '—'))[1],widgets.get('progress',('', '—'))[1],f'{sp:,}',eta)
            if hasattr(self,'cost_status'):self.cost_status.set(cost_summary(self.consumable_report,ad,dur))
            if hasattr(self,'loot_status'):self.loot_status.set(loot_summary(self.loot_report,dur))
            status=f'{"PAUSED  |  " if self.running and self.pause_gate.snapshot()[0] else ""}Active {int(dur)//3600:02}:{int(dur)%3600//60:02}:{int(dur)%60:02}  |  SP {sp:,}  |  Capture/OCR warnings {self.gaps}  |  Pending review {len(self.reviews.pending)}'
            extra=party_summary(self.current_party_report())
            if extra:status+='\n'+extra
            if self.stats.get()!=status:self.stats.set(status)
    def refresh_totals(self):
        self.party_cache=None
        if hasattr(self,'player'):self.player.sp_cache=None;self.player.manual_xp_cache=None
        stats=self.session_statistics()
        self.kills=stats.kills
        if hasattr(self,'monster_library'):
            if not hasattr(self,'live_monsters'):self.live_monsters=monsters.LiveMonsterCounts()
            self.monster_counts_cache=self.live_monsters.update(self.events,self.monster_kills,self.monster_contexts,self.monster_tracking)
        if hasattr(self,'loot_status'):self.loot_report=stats.loot
        if hasattr(self,'consumable_tree'):
            self.consumable_report=stats.cost
            rows=[]
            for r in self.consumable_report['rows']:
                unit=money(next(iter(r['prices']))) if len(r['prices'])==1 else 'Not set'
                rows.append((('cost',cost_key(r['item'])),(r['item'],f"{r['uses']:,}",unit,money(r['cost']) if r['priced'] else '—')))
            sync_rows(self.consumable_tree,rows)
            self.cost_status.set(cost_summary(self.consumable_report,self.totals['You','Adena'],self.active_seconds))
        valued={(r['who'],r['item']):r for r in self.loot_report['rows']} if hasattr(self,'loot_status') else {}
        rows=[];editable={}
        for (who,item),qty in sorted(self.totals.items()):
            if item in ('XP / SP','SP'):continue
            key=('reward',who,item)
            r=valued.get((who,item))
            if r is None:rows.append((key,(who,item,f'{qty:,}')));continue
            rows.append((key,(who,item,f'{qty:,}',unit_label(r),money(r['value']) if r['priced'] else '—')))
            editable[row_id(key)]=(who,item)
        if hasattr(self,'loot_status'):self.loot_status.set(loot_summary(self.loot_report,self.active_seconds))
        for row in party_rows(self.current_party_report()):
            # Keep observed and estimated rewards in separate, stable rows.
            if row[1]!='Adena/hr (estimated)':rows.append((('estimate',row[0],row[1]),row))
        sync_rows(self.tree,rows)
        self.loot_rows=editable
    def edit_loot_value(self,event=None):
        if getattr(self,'update_busy',False) or getattr(self,'reset_request',None) is not None:return
        if event is not None and self.tree.identify_region(event.x,event.y)!='cell':return
        selected=self.tree.selection()
        pair=self.loot_rows.get(selected[0]) if selected else None
        if not pair:
            messagebox.showinfo('Item value','Select an actual item drop, not Adena or an estimated party row.',parent=self.root);return
        _,item=pair;k=cost_key(item);session_id=self.session_id
        value=simpledialog.askstring('Item sell value',f'{item}: expected Adena received per individual item (e.g. NPC sell price). Blank removes the value. Applies to all copies of this item in this session.',initialvalue=self.session_loot_prices.get(k,''),parent=self.root)
        if value is None or self.session_id!=session_id or getattr(self,'reset_request',None) is not None:return
        try:
            if value.strip():self.session_loot_prices[k]=validate_price(value)
            else:self.session_loot_prices.pop(k,None)
        except ValueError as e:messagebox.showwarning('Item value',str(e),parent=self.root);return
        if self.running or self.pending:
            defaults=dict(self.default_loot_prices)
            if k in self.session_loot_prices:defaults[k]=self.session_loot_prices[k]
            else:defaults.pop(k,None)
            try:save_loot_prices(defaults);self.default_loot_prices=defaults
            except OSError as e:messagebox.showwarning('Item value',f'Session value changed; future default could not be saved: {e}',parent=self.root)
        self.refresh_totals();self.save_session()
    def edit_default_loot_value(self):
        if getattr(self,'update_busy',False):return
        selected=self.tree.selection()
        pair=self.loot_rows.get(selected[0]) if selected else None
        name=simpledialog.askstring('Default item value','Enter the item name exactly as shown in game.',initialvalue=pair[1] if pair else '',parent=self.root)
        if name is None or not cost_key(name):return
        k=cost_key(name)
        value=simpledialog.askstring('Default item value',f'{name}: expected Adena per item for future sessions. Blank removes the default; saved sessions are not repriced.',initialvalue=self.default_loot_prices.get(k,''),parent=self.root)
        if value is None:return
        try:
            defaults=dict(self.default_loot_prices)
            if value.strip():defaults[k]=validate_price(value)
            else:defaults.pop(k,None)
            save_loot_prices(defaults);self.default_loot_prices=defaults
        except (ValueError,OSError) as e:messagebox.showwarning('Item value',str(e),parent=self.root);return
        self.status.set('Default item value saved for future sessions. Edit a recorded item to change the current session.')
    def edit_consumable_cost(self,event=None):
        if getattr(self,'update_busy',False):return
        if event is not None and self.consumable_tree.identify_region(event.x,event.y)!='cell':return
        selection=self.consumable_tree.selection()
        if not selection:
            messagebox.showinfo('Consumable costs','Select a recorded consumable first, or use Set default cost to enter a price before use.',parent=self.root);return
        name=self.consumable_tree.item(selection[0],'values')[0];k=cost_key(name)
        value=simpledialog.askstring('Consumable cost',f'{name}: Adena per observed activation. If each use consumes multiple units, enter their combined cost. Blank removes the price. Applies to all uses in this session.',initialvalue=self.session_prices.get(k,''),parent=self.root)
        if value is None:return
        try:
            if value.strip():self.session_prices[k]=validate_price(value)
            else:self.session_prices.pop(k,None)
        except ValueError as e:messagebox.showwarning('Consumable cost',str(e),parent=self.root);return
        # A historical edit must not silently reprice future sessions.
        if self.running or self.pending:
            defaults=dict(self.default_prices)
            if k in self.session_prices:defaults[k]=self.session_prices[k]
            else:defaults.pop(k,None)
            try:save_prices(defaults);self.default_prices=defaults
            except OSError as e:messagebox.showwarning('Consumable cost',f'Session price changed; future default could not be saved: {e}',parent=self.root)
        self.refresh_totals();self.save_session()

    def edit_default_cost(self):
        if getattr(self,'update_busy',False):return
        selection=self.consumable_tree.selection()
        initial=self.consumable_tree.item(selection[0],'values')[0] if selection else ''
        name=simpledialog.askstring('Default consumable cost','Enter the consumable name exactly as shown in game (e.g. Soulshot: No Grade).',initialvalue=initial,parent=self.root)
        if name is None or not cost_key(name):return
        k=cost_key(name)
        value=simpledialog.askstring('Default cost',f'{name}: Adena per activation for future sessions. Blank removes the default. This does not reprice saved sessions.',initialvalue=self.default_prices.get(k,''),parent=self.root)
        if value is None:return
        try:
            defaults=dict(self.default_prices)
            if value.strip():defaults[k]=validate_price(value)
            else:defaults.pop(k,None)
            save_prices(defaults);self.default_prices=defaults
        except (ValueError,OSError) as e:messagebox.showwarning('Default cost',str(e),parent=self.root);return
        self.status.set('Default consumable cost saved for future sessions. Edit a recorded row to change the current session.')

    def refresh_reviews(self):
        label=f'Review ({len(self.reviews.pending)})'
        if self.review_count.get()!=label:self.review_count.set(label)
        label=f'Reviews ({len(self.reviews.pending)})'
        if hasattr(self,'tabs') and self.tabs.tab(self.pages['review'],'text')!=label:self.tabs.tab(self.pages['review'],text=label)
        if hasattr(self,'nav_buttons'):
            button=self.nav_buttons['review'];label='☷   '+label
            if button.cget('text')!=label:button.configure(text=label)
        if not self.review_win or not self.review_win.winfo_exists(): return
        # Preserve current selection and any unsaved manual edit as new OCR arrives.
        ids=set(self.review_tree.get_children())
        category=self.review_filter.get()
        if not hasattr(self,'review_groups'):self.review_groups=ReviewGroups()
        groups=self.review_groups.groups(self.reviews,lambda r:review_fields(r,parse,xp_numeric_candidate)['kind'])
        counts=Counter(groups.values())
        for key,button in self.review_filters.items():
            count=len(groups) if key=='all' else counts[key]
            label=f'{self.review_labels[key]} ({count})'
            if button.cget('text')!=label:button.configure(text=label)
        wanted={str(i) for i,c in groups.items() if category=='all' or c==category}
        for i in ids-wanted:self.review_tree.delete(i)
        for i,r in self.reviews.pending.items():
            if str(i) in wanted and str(i) not in ids:
                self.review_tree.insert('','end',iid=str(i),values=(r.timestamp, 'XP already counted' if r.xp_counted is not None else 'SP already counted' if r.sp_counted is not None else 'Not counted',r.text.split(' [',1)[0]))
        if not self.review_tree.selection() and wanted:
            first=self.review_tree.get_children()[0]; self.review_tree.selection_set(first); self.review_tree.focus(first); self.show_review()
        elif not wanted:self.show_review()
    def open_reviews(self):
        self.navigate('review')
    def build_reviews(self):
        if self.review_win and self.review_win.winfo_exists():return
        self.review_win=self.pages['review']
        self.review_scroll=ScrollPage(self.review_win);self.review_scroll.pack(fill='both',expand=True);win=self.review_scroll.content
        ttk.Label(win,text='OCR review',style='Title.TLabel',padding=(12,10,12,0)).pack(anchor='w')
        ttk.Button(win,text='Review unidentified monster kills…',command=self.open_monster_reviews).pack(anchor='w',padx=10,pady=4)
        ttk.Label(win,text='Select a message, confirm the type and enter the missing numbers. Already-counted amounts are locked.',wraplength=740,padding=10).pack(fill='x')
        filters=ttk.Frame(win,style='Page.Toolbar.TFrame',padding=(8,5));filters.pack(fill='x',padx=10,pady=(0,6))
        self.review_filter=tk.StringVar(value='all');self.review_filters={}
        self.review_labels={'all':'All','xp':'XP / SP','adena':'Adena','item':'Items','consumable':'Consumables'}
        for key,label in self.review_labels.items():
            b=ttk.Radiobutton(filters,text=label,value=key,variable=self.review_filter,command=self.refresh_reviews)
            b.pack(side='left',padx=(0,10));self.review_filters[key]=b
        frame=ttk.Frame(win); frame.pack(fill='both',expand=True,padx=10)
        self.review_tree=ttk.Treeview(frame,columns=('time','state','line'),show='headings',selectmode='browse',height=6)
        for c,t,w in [('time','Captured',155),('state','Status',130),('line','Message',460)]:
            self.review_tree.heading(c,text=t); self.review_tree.column(c,width=w)
        table_scroll(frame,self.review_tree)
        ttk.Label(win,text='Captured message and OCR evidence',style='Section.TLabel').pack(anchor='w',padx=10,pady=(9,2))
        evidence=ttk.Frame(win,style='Page.Toolbar.TFrame',padding=4);evidence.pack(fill='x',padx=10,pady=5)
        self.review_evidence=tk.Text(evidence,height=5,wrap='word',state='disabled'); self.review_evidence.pack(side='left',fill='x',expand=True)
        sb=ttk.Scrollbar(evidence,orient='vertical',command=self.review_evidence.yview);sb.pack(side='right',fill='y');self.review_evidence.configure(yscrollcommand=sb.set)
        editor=ttk.LabelFrame(win,text='Corrected values',padding=8);editor.pack(fill='x',padx=10)
        self.review_kind=tk.StringVar()
        self.review_type_buttons=[]
        types=ttk.Frame(editor);types.pack(fill='x')
        for label,value in [('XP / SP','xp'),('Adena','adena'),('Item','item'),('Consumable','consumable')]:
            b=ttk.Radiobutton(types,text=label,value=value,variable=self.review_kind,command=self.review_mode)
            b.pack(side='left',padx=(0,18));self.review_type_buttons.append(b)
        self.review_xp=tk.StringVar();self.review_sp=tk.StringVar();self.review_adena=tk.StringVar();self.review_who=tk.StringVar()
        self.review_xp_frame=ttk.Frame(editor)
        ttk.Label(self.review_xp_frame,text='XP').pack(side='left')
        self.review_xp_entry=ttk.Entry(self.review_xp_frame,textvariable=self.review_xp,width=13);self.review_xp_entry.pack(side='left',padx=(6,18))
        ttk.Label(self.review_xp_frame,text='SP').pack(side='left')
        self.review_sp_entry=ttk.Entry(self.review_xp_frame,textvariable=self.review_sp,width=13);self.review_sp_entry.pack(side='left',padx=6)
        self.review_adena_frame=ttk.Frame(editor)
        ttk.Label(self.review_adena_frame,text='Adena').pack(side='left')
        self.review_adena_entry=ttk.Entry(self.review_adena_frame,textvariable=self.review_adena,width=13);self.review_adena_entry.pack(side='left',padx=(6,18))
        ttk.Label(self.review_adena_frame,text='Recipient').pack(side='left')
        self.review_who_entry=ttk.Combobox(self.review_adena_frame,textvariable=self.review_who,width=20,values=['You',*getattr(self,'party_members',[])])
        self.review_who_entry.pack(side='left',padx=6)
        self.review_item_frame=ttk.Frame(editor)
        self.review_input=tk.StringVar(); self.review_edit=ttk.Combobox(self.review_item_frame,textvariable=self.review_input,state='normal')
        self.review_edit.pack(fill='x',expand=True)
        self.review_hint=tk.StringVar();self.review_hint_label=ttk.Label(editor,textvariable=self.review_hint,wraplength=740);self.review_hint_label.pack(fill='x',pady=(5,0))
        buttons=ttk.Frame(win,padding=10); buttons.pack(fill='x')
        self.approve_btn=ttk.Button(buttons,text='Approve & count',command=self.approve_review,style='Primary.TButton'); self.approve_btn.pack(side='left')
        self.dismiss_btn=ttk.Button(buttons,text='Dismiss (ignore)',command=self.dismiss_review); self.dismiss_btn.pack(side='left',padx=8)
        ttk.Button(buttons,text='Dashboard',command=lambda:self.navigate('dashboard')).pack(side='right')
        self.appearance.restyle(win)
        self.review_tree.bind('<<TreeviewSelect>>',self.show_review); self.review_selected=None; self.refresh_reviews()
    def selected_review(self):
        sel=self.review_tree.selection()
        return self.reviews.pending.get(int(sel[0])) if sel else None
    def show_review(self,*_):
        r=self.selected_review(); id=r.id if r else None
        if id==self.review_selected and r: return
        self.review_selected=id
        self.review_evidence.config(state='normal'); self.review_evidence.delete('1.0','end')
        self.review_evidence.insert('1.0',r.text if r else 'No pending reviews.'); self.review_evidence.config(state='disabled')
        fields=review_fields(r,parse,xp_numeric_candidate) if r else dict(kind='',xp='',sp='',adena='',who='',full='',options=[])
        for name in ('kind','xp','sp','adena','who'):
            getattr(self,'review_'+name).set(fields[name])
        self.review_who_entry.configure(values=['You',*getattr(self,'party_members',[])])
        self.review_edit.configure(values=fields['options'])
        self.review_input.set(fields['full'])
        self.review_mode()
        self.dismiss_btn.config(state='normal' if r else 'disabled')
    def review_mode(self):
        r=self.selected_review();kind=self.review_kind.get()
        partial=bool(r and r.event_index is not None)
        if partial:kind='xp';self.review_kind.set(kind)
        category=effective_category(r,parse) if r else None
        if not partial and category:kind=category;self.review_kind.set(kind)
        for b in self.review_type_buttons:
            b.config(state='disabled' if not r or partial or category else 'normal')
        for frame in (self.review_xp_frame,self.review_adena_frame,self.review_item_frame):frame.pack_forget()
        if kind=='xp' and r:
            self.review_xp_entry.config(state='readonly' if r.xp_counted is not None else 'normal')
            self.review_sp_entry.config(state='readonly' if r.sp_counted is not None else 'normal')
            self.review_xp_frame.pack(fill='x',pady=5,before=self.review_hint_label)
            self.review_hint.set('XP already counted; enter SP only.' if r.xp_counted is not None else 'SP already counted; enter XP only.' if r.sp_counted is not None else 'Enter XP and SP. Conflicting or unknown readings are left blank.')
            if self.review_win.winfo_viewable():(self.review_sp_entry if r.xp_counted is not None else self.review_xp_entry).focus_set()
        elif kind=='adena' and r:
            self.review_adena_frame.pack(fill='x',pady=5,before=self.review_hint_label)
            self.review_hint.set('Enter the Adena amount and confirm the recipient.')
            if self.review_win.winfo_viewable():self.review_adena_entry.focus_set()
        elif kind in ('item','consumable') and r:
            self.review_item_frame.pack(fill='x',pady=5,before=self.review_hint_label)
            self.review_hint.set('Correct the full usage message, e.g. Use Soulshot: No Grade.' if kind=='consumable' else 'Correct the full item message for personal or party loot.')
            if self.review_win.winfo_viewable():self.review_edit.focus_set()
        else:self.review_hint.set('Choose a message type.' if r else 'No pending reviews.')
        self.approve_btn.config(state='normal' if r and kind else 'disabled')
    def approve_review(self):
        r=self.selected_review()
        if not r:return
        try:
            corrected=correction_message(r,self.review_kind.get(),self.review_xp.get(),self.review_sp.get(),self.review_adena.get(),self.review_who.get(),self.review_input.get())
            self.reviews.approve(r.id,corrected,parse,self.events,self.totals)
            # Partial reviews can replace an existing event without changing length.
            if hasattr(self,'live_statistics'):self.live_statistics.invalidate()
            if hasattr(self,'live_monsters'):self.live_monsters.invalidate()
            self.party_cache=None
        except ValueError as e:messagebox.showwarning('Review',str(e),parent=self.review_win); return
        self.raw.append((r.timestamp,'review_approved',f'#{r.id}: {corrected} | original: {r.text}'))
        self.append(f'✓ REVIEW #{r.id} approved: {corrected}'+(' (SP only added; XP already counted)' if r.xp_counted is not None else ' (XP only added; SP already counted)' if r.sp_counted is not None else ''))
        self.refresh_totals(); self.refresh_reviews(); self.save_session()
    def dismiss_review(self):
        r=self.selected_review()
        if not r:return
        if not messagebox.askyesno('Dismiss review','Ignore this uncertain message? Already counted XP or SP will remain.',parent=self.review_win):return
        self.reviews.discard(r.id); self.raw.append((r.timestamp,'review_dismissed',f'#{r.id}: {r.text}')); self.append(f'REVIEW #{r.id} dismissed.'); self.refresh_reviews(); self.save_session()
    def arm_hud_move(self):
        if not self.running or not self.hud or not self.hud_enabled.get():
            messagebox.showinfo('Move HUD','Start a session and enable Game HUD first. You can also use Position HUD without starting.'); return
        if self.hud.placement is not None:
            self.hud.cancel_placement(); self.move_btn.config(text='Move HUD in game'); return
        self.hud.arm_placement()
        self.move_btn.config(text='Cancel HUD move')
        self.status.set('HUD move armed — return to Lineage 2, move the mouse, then tap Shift to save. Alt-tab again to cancel.')
    def open_position(self):
        if getattr(self,'update_busy',False):return
        if self.position_win and self.position_win.winfo_exists():self.position_win.lift();return
        if not self.hud or not self.region or not (self.target or self.saved):
            messagebox.showinfo('Position HUD','Bind the game and chat area first.');return
        WIDTH,HEIGHT=self.hud.dimensions();extra=self.player.protected_all()
        width,height=(self.target.width,self.target.height) if self.target else (self.saved['width'],self.saved['height'])
        geo=(0,0,width,height); region=dict(self.region)
        if not hud_position(geo,region,size=(WIDTH,HEIGHT),extra=extra):
            messagebox.showinfo('Position HUD','The calibrated game window is too small for the HUD.');return
        self.hud.cancel_placement()
        win=tk.Toplevel(self.root); self.position_win=win; win.title('Position game HUD'); win.transient(self.root); self.appearance.restyle(win)
        scale=min(1,760/width,490/height,max(0.1,(win.winfo_screenwidth()-100)/width),max(0.1,(win.winfo_screenheight()-230)/height))
        ttk.Label(win,text='Drag the HUD in this game layout, then click Save. The shaded chat area is protected.',wraplength=680,padding=10).pack()
        canvas=tk.Canvas(win,width=round(width*scale),height=round(height*scale),bg='#242b35',highlightthickness=0); canvas.pack(padx=12)
        l,t,r,b=(region[k] for k in ('left','top','width','height'))
        canvas.create_rectangle(l*scale,t*scale,(l+r)*scale,(t+b)*scale,fill='#583b36',outline='#be796a')
        canvas.create_text((l+r/2)*scale,(t+b/2)*scale,text='OCR chat area',fill='white')
        for r in extra:canvas.create_rectangle(r['left']*scale,r['top']*scale,(r['left']+r['width'])*scale,(r['top']+r['height'])*scale,fill='#365e83',outline='cyan')
        pos=list(hud_position(geo,region,preferred=self.hud.preferred,size=(WIDTH,HEIGHT),extra=extra)); offset=[]
        def draw():
            canvas.delete('hud'); x,y=pos
            canvas.create_rectangle(x*scale,y*scale,(x+WIDTH)*scale,(y+HEIGHT)*scale,fill='#151a22',outline='#98a6b8',width=2,tags='hud')
            canvas.create_text((x+WIDTH/2)*scale,(y+27)*scale,text='  |  '.join(WIDGETS[k][1] for k in self.hud_config['enabled']),fill='#f4d183',font=('Segoe UI',max(7,int(12*scale)),'bold'),tags='hud')
            canvas.create_text((x+WIDTH-54)*scale,(y+71)*scale,text='Pause',fill='#e6edf5',font=('Segoe UI',max(7,int(10*scale))),tags='hud')
        def down(e):
            x,y=e.x/scale,e.y/scale
            if pos[0]<=x<pos[0]+WIDTH and pos[1]<=y<pos[1]+HEIGHT:offset[:]=[x-pos[0],y-pos[1]]
        def drag(e):
            if offset:
                candidate=safe_position(geo,region,None,(round(e.x/scale-offset[0]),round(e.y/scale-offset[1])),(WIDTH,HEIGHT),extra)
                if candidate is not None:pos[:]=candidate;draw()
        def save():
            self.hud.preferred=tuple(pos); self.save_hud_position(tuple(pos));win.destroy()
        def reset():
            pos[:]=hud_position(geo,region,size=(WIDTH,HEIGHT),extra=extra);draw()
        canvas.bind('<Button-1>',down); canvas.bind('<B1-Motion>',drag);canvas.bind('<ButtonRelease-1>',lambda e:offset.clear());draw()
        buttons=ttk.Frame(win,padding=10); buttons.pack(fill='x')
        ttk.Button(buttons,text='Reset to default',command=reset).pack(side='left')
        ttk.Button(buttons,text='Save position',command=save).pack(side='right')
        ttk.Button(buttons,text='Cancel',command=win.destroy).pack(side='right',padx=8)
    def hud_tick(self):
        if self.hud and self.api:
            try:
                report=getattr(self,'consumable_report',{})
                net=getattr(self,'hud_net_adena',False)
                player=getattr(self,'player',None)
                widgets=dict(getattr(player,'widgets',{}),loot=('LOOT/H',rate_text(getattr(self,'loot_report',{}).get('value',0),self.active_seconds)),cost=('COST/H',rate_text(report.get('cost',0),self.active_seconds)))
                self.hud.update(self.api,self.target,self.region,self.running and self.hud_enabled.get() and not getattr(self,'selecting',False),self.active_seconds,self.totals[('You','Adena')],self.totals[('You','XP / SP')],self.kills,paused=self.pause_gate.snapshot()[0],consumable_cost=report.get('cost',0) if net else None,unpriced_uses=report.get('unpriced',0) if net else 0,widgets=widgets,protected=player.protected_all() if player else (),capture_state=getattr(self,'capture_state','SESSION ACTIVE'))
            except Exception as e:
                diagnostic('HUD update exception',exc_info=True)
                hud,self.hud=self.hud,None
                self.hud_enabled.set(False);self.append(f'HUD disabled: {e}')
                try:hud.close()
                except Exception:diagnostic('HUD close exception',exc_info=True)
        label='Cancel HUD move' if self.hud and self.hud.placement is not None else 'Move HUD in game'
        if self.move_btn.cget('text')!=label:self.move_btn.config(text=label)
        # Keep native input and position polling at full rate in active sessions.
        self.root.after(25 if self.running and self.hud else 150,self.hud_tick)
    def export(self):
        if getattr(self,'update_busy',False):return
        if self.pending: messagebox.showinfo('Export','Stop tracking and allow the OCR queue to finish first.');return
        path=filedialog.asksaveasfilename(defaultextension='.csv',filetypes=[('CSV','*.csv')],initialfile='l2-session.csv')
        if not path:return
        with open(path,'w',newline='',encoding='utf-8-sig') as f:
            w=csv.writer(f);w.writerow(['timestamp','type','player','item','quantity_or_xp','sp','raw_text']);w.writerows(self.events)
        rawpath=str(Path(path).with_suffix(''))+'-raw.csv'
        with open(rawpath,'w',newline='',encoding='utf-8-sig') as f:
            w=csv.writer(f);w.writerow(['timestamp','status','raw_text']);w.writerows(self.raw)
        costpath=str(Path(path).with_suffix(''))+'-consumables.csv'
        write_cost_csv(costpath,cost_report([dict(events=self.events,consumable_prices=self.session_prices)]))
        lootpath=str(Path(path).with_suffix(''))+'-loot-values.csv'
        write_loot_csv(lootpath,loot_report([dict(events=self.events,loot_prices=self.session_loot_prices)]))
        messagebox.showinfo('Exported',f'{path}\n{rawpath}\n{costpath}\n{lootpath}')
    def save_session(self,quiet=False):
        if not self.session_id:return True
        self.last_archive_save=time.monotonic()
        try:
            if not self.archive:raise RuntimeError('Session archive is unavailable.')
            self.archive.save(self.session_id,'Session '+self.session_date.replace('T',' '),snapshot(self))
            return True
        except Exception as e:
            if quiet:self.append(f'WARNING: Session checkpoint failed: {e}')
            else:messagebox.showerror('Session save failed',f'{e}\nYour current session remains in memory. Retry or export CSV before closing.')
            return False
    def clear_deleted_session(self):
        # The stopped session can no longer be checkpointed or resurrected.
        self.session_id=None;self.session_date=None;self.session_end=None;self.session_complete=None
        self.started=None;self.ended=None;self.active_seconds=0;self.events=[];self.raw=[];self.totals.clear()
        self.sp_anchor=None;self.sp_live=False
        self.monster_kills={};self.monster_contexts=[];self.monster_counts_cache=None;self.monster_tracking=False
        self.kills=0;self.gaps=0;self.party_members=[];self.party_periods=[];self.party_cache=None;self.reviews=ReviewQueue()
        self.log.config(state='normal');self.log.delete('1.0','end');self.log.config(state='disabled')
        self.refresh_totals();self.refresh_reviews()
        self.dashboard.update_metrics(0,0,0,0);self.stats.set('No session')
        if hasattr(self,'progress_ring'):self.progress_ring.update_metrics('—','—','—','—')
        self.party_status.set(self.party_label('Next session',self.next_party_members))
        self.status.set('Session deleted. Start a new session when ready.')
    def open_history(self):
        self.navigate('history')
    def restore_session(self,id):
        if getattr(self,'update_busy',False):return False
        if self.running or self.pending:
            messagebox.showinfo('History','Stop tracking and wait for buffered OCR before opening a previous session.');return False
        if not self.save_session():return False
        try:
            r=self.archive.records()[id]
            if r['kind']!='original':raise ValueError('Only original sessions can be opened for review.')
            d=r['data'];events=[tuple(e) for e in d['events']];raw=[tuple(e) for e in d['raw']];reviews=review_queue(d);totals=totals_for(events)
        except Exception as e:messagebox.showerror('History',str(e));return False
        self.session_prices=clean_prices(d.get('consumable_prices',{}))
        self.session_loot_prices=clean_prices(d.get('loot_prices',{}))
        self.party_members=list(d.get('party_members',[]));self.party_periods=list(d.get('party_periods',[]));self.party_cache=None
        self.party_status.set(self.party_label('Saved session party',self.party_members))
        self.sp_anchor=clean_anchor(d.get('sp_anchor'));self.sp_live=False
        self.monster_kills=dict(d.get('monster_kills',{}));self.monster_contexts=list(d.get('monster_contexts',[]));self.monster_tracking=bool(d.get('monster_tracking',False));self.monster_counts_cache=None
        self.session_id=id;self.session_date=d['start'];self.session_end=d['end'];self.session_complete=d['complete'];self.active_seconds=d['seconds'];self.events=events;self.raw=raw;self.reviews=reviews;self.totals=totals;self.gaps=d['gaps'];self.started=time.monotonic();self.ended=self.started
        self.log.config(state='normal');self.log.delete('1.0','end');self.log.config(state='disabled')
        for ts,status,line in self.raw[-100:]:self.append(f'{status}: {line}')
        if self.review_win and self.review_win.winfo_exists():
            self.review_tree.delete(*self.review_tree.get_children());self.review_selected=None
        self.refresh_totals();self.refresh_reviews();self.status.set(f"Opened saved session: {r['name']}. Reviews will update the archive and merged reports.")
        return True
    def close(self):
        lock=getattr(self,'archive_backup_lock',None)
        if lock is not None and lock.locked():
            messagebox.showinfo('History backup','A history backup is in progress. Close after it finishes.',parent=self.root);return False
        if getattr(self,'selecting',False):return False
        if getattr(self,'update_busy',False):
            messagebox.showinfo('Update in progress','The update is being verified. Close after it finishes or reports an error.');return False
        if self.running or self.pending:
            if self.closing:return
            self.reset_request=None
            self.closing=True;self.start_btn.config(state='disabled');self.stop();self.status.set('Saving session — finishing buffered OCR before closing…');return
        if not self.save_session():
            if not messagebox.askyesno('Quit without saving','Session could not be saved. Close anyway? Unsaved changes will be lost.'):return False
        if getattr(self,'hud_opacity_save_job',None) is not None:self.flush_hud_opacity()
        if self.hud:self.hud.close()
        self.root.destroy();return True

def portable_self_test(report):
    """Run without opening a session or changing real calibration/history."""
    import json, sqlite3
    from PIL import ImageDraw, ImageFont
    output = Path(report)
    try:
        exe = configure_ocr()
        if not exe: raise RuntimeError('Tesseract not found')
        version = str(pytesseract.get_tesseract_version())
        if 'eng' not in pytesseract.get_languages(config=''):
            raise RuntimeError('English OCR language is missing')
        font = ImageFont.truetype(str(Path(os.environ['WINDIR']) / 'Fonts' / 'arial.ttf'), 36)
        image = Image.new('RGB', (440, 90), 'white')
        ImageDraw.Draw(image).text((16, 16), '221 XP and 9 SP', font=font, fill='black')
        result = pytesseract.image_to_string(image, config='--psm 7', timeout=15).strip()
        if result != '221 XP and 9 SP': raise RuntimeError(f'OCR smoke test mismatch: {result!r}')
        # Include actual small game glyphs, not just clean Arial text.
        from ocr_fixture import reward_mask, EXPECTED
        game_result=single_ocr(reward_mask())
        if game_result!=EXPECTED:raise RuntimeError(f'Game glyph OCR smoke test mismatch: {game_result!r}')
        root = tk.Tk(); root.withdraw(); root.update_idletasks(); root.destroy()
        with sqlite3.connect(':memory:') as db: db.execute('SELECT 1').fetchone()
        # Exercise the packaged archive modules without accessing real history.
        import tempfile
        from managed_backups import daily_backup
        from instance_lock import InstanceLease
        with tempfile.TemporaryDirectory(prefix='L2TrackerSmoke-') as folder:
            base=Path(folder)
            archive=Archive(base/'sessions.sqlite3')
            stamp='2026-01-01T00:00:00'
            record=dict(start=stamp,end=stamp,seconds=60,
                        events=[(stamp,'xp','You','XP / SP',100,5,'smoke')],
                        raw=[],reviews=[],next_review=1,gaps=0,complete=True)
            archive.save('smoke','Smoke test',record)
            lease=InstanceLease(archive.path)
            competitor=InstanceLease(archive.path)
            try:
                if not lease.acquire() or competitor.acquire():
                    raise RuntimeError('Archive instance lease smoke test failed')
            finally:
                competitor.release();lease.release()
            saved=daily_backup(archive.path,base/'session-backups')
            if saved is None:raise RuntimeError('Archive backup smoke test did not create a snapshot')
            copied=Archive(saved)
            if not copied.inspect()['ok'] or copied.summary('smoke')['totals']['You','XP / SP']!=100:
                raise RuntimeError('Archive backup smoke test mismatch')
            copied.save('smoke','Smoke test',dict(record,seconds=120))
            if copied.summary('smoke')['seconds']!=120 or archive.summary('smoke')['seconds']!=60:
                raise RuntimeError('Archive backup write isolation smoke test failed')
        with mss.mss() as capture:
            if not capture.monitors: raise RuntimeError('Screen capture unavailable')
        output.write_text(json.dumps({'ok': True, 'ocr': version, 'text': result, 'game_text': game_result,'archive_backup': True,'archive_lease': True,'app_version':VERSION,'channel':BUILD_CHANNEL}, indent=2), encoding='utf-8')
        return 0
    except Exception as exc:
        output.write_text(json.dumps({'ok': False, 'error': repr(exc)}, indent=2), encoding='utf-8')
        return 1

if __name__=='__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--self-test':
        sys.exit(portable_self_test(sys.argv[2]))
    if os.name=='nt':
        try:
            import ctypes; ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:pass
    # All current tracker processes share the archive, including portable
    # installations and update-channel switches. Self-tests bypass this lease.
    from instance_lock import InstanceLease
    lease=InstanceLease(settings.settings_path().with_name('sessions.sqlite3'))
    try:
        acquired=lease.acquire()
    except OSError as exc:
        if '--after-update' in sys.argv:sys.exit(1)
        root=tk.Tk();root.withdraw()
        messagebox.showerror('Session storage',f'Could not acquire the history lock: {exc}',parent=root)
        root.destroy();sys.exit(1)
    if not acquired:
        if '--after-update' in sys.argv:sys.exit(1)
        root=tk.Tk();root.withdraw()
        messagebox.showinfo('Tracker already running','Close the other tracker before opening another installation. Both use the same session history.',parent=root)
        root.destroy();sys.exit(1)
    setup_diagnostics()
    if TAHOMA_EXPERIMENT:initialise_tahoma()
    root=tk.Tk()
    def callback_error(exc,value,tb):
        diagnostic('Tk callback exception',exc_info=(exc,value,tb))
        messagebox.showerror('Tracker error',f'A control failed.\n\nDiagnostic log:\n{settings.settings_path().parent / "tracker-diagnostics.log"}\n\nTo open the folder, use Settings → Advanced → Open diagnostic folder.',parent=root)
    root.report_callback_exception=callback_error
    def open_tracker():
        try:configure_ocr()
        except Exception as e:
            root.withdraw();messagebox.showerror('OCR setup',str(e));root.destroy();return
        App(root)
    if getattr(sys,'frozen',False) and '--after-update' not in sys.argv:
        from startup_update import StartupUpdater
        startup=StartupUpdater(root,open_tracker)
    else:open_tracker()
    try:root.mainloop()
    finally:lease.release()
,'5')==str(value) for t in damaged):return None
        try:
            return value if all(read_number(crop,nearest)==str(value) for nearest in (True,False)) else None
        except Exception:return None
    if valid=={value}:return value
    if valid and value not in valid:return None
    def close(other):
        a,b=str(value),str(other)
        return len(a)==len(b) and all(x==y or {x,y}=={'6','8'} for x,y in zip(a,b))
    if any(not close(v) for v in valid):return None
    if not valid and not any(re.search(r'\d[/]|[/]\d|\b(?:earned|obtained|eamed)\s+/\s*Adena\b',text,re.I) for text in reads):return None
    # Numeric-only OCR provides an independent check before settling a
    # valid 6/8 conflict or accepting a field containing a damaged slash.
    try:
        results=[read_number(crop,nearest) for nearest in (True,False)]
    except Exception:return None
    return value if all(x==str(value) for x in results) else None

def slash_reward_tokens(text):
    """Damaged numeric fields, not slash characters elsewhere in the line."""
    xp=re.search(r'(?<!\S)([0-9/]+)\s*XP\s*and\b',text.strip(),re.I)
    sp=re.search(r'\band\s*([0-9/]+)\s*S[PF]\b',text.strip(),re.I)
    return tuple(m[1] if m and '/' in m[1] else None for m in (xp,sp))

def recover_xp_slash(row,reads,read_number):
    # A slash is a trigger, not a digit vote. Only the complete verified Large
    # word/glyph shapes at both thresholds can propose an amount.
    damaged=[slash_reward_tokens(text) for text in reads]
    if not any(any(fields) for fields in damaged):return None
    try:result=strict_reward(row,'xp')
    except Exception:
        diagnostic('XP slash digit verification failed',exc_info=True);return None
    if result is None:return None
    values,crops=result
    # Do not override any valid conflicting number, even if it occurs once.
    for text in reads:
        event=parse(text)
        if event and event[0]!='xp':return None
    for index,candidate in enumerate((xp_field_candidate,sp_numeric_candidate)):
        value=values[index];votes=[v for text in reads if (v:=candidate(text)) is not None]
        if any(v!=value for v in votes):return None
        hints=[fields[index] for fields in damaged if fields[index] is not None]
        if len(votes)>=2:continue
        # Only accept the specific 7/slash ambiguity, with the remaining digits
        # unchanged. This comparison never supplies the output amount.
        if not hints or not any(t.replace('/','7')==str(value) for t in hints):return None
        try:
            if not all(read_number(crops[index],nearest)==str(value) for nearest in (True,False)):return None
        except Exception:return None
    return values

def recover_no_grade_soulshot(reads):
    """Recover observed OCR aliases only, from a blue consumable row.

    Require two complete independently preprocessed messages supporting the
    same activation. Do not infer a damaged item, arbitrary grade or prefix.
    A conflicting valid message or an explicit different grade blocks recovery.
    """
    votes=0;non_ao=0
    for raw in reads:
        text=re.sub(r'\s+',' ',raw).strip(' .,;:|')
        event=parse(text)
        if event is not None:
            if event[0]!='consumable' or event[1]!='You' or event[2].casefold()!='soulshot: no grade' or event[3]!=1:return None
            votes+=1;non_ao+=1;continue
        if re.fullmatch(r'Use Soulshot:\s*(?:No Grads|Ne Grace|(?:Ni|Nio|Ho|Wo|Heo) Grade)',text,re.I):
            votes+=1;non_ao+=1
        elif re.fullmatch(r'Use Soulshot:\s*(?:Ao|Wis) Grade',text,re.I):
            # Ao and Wis are weaker observed aliases. Require another
            # independently preprocessed, stronger No-grade-like reading.
            # A damaged prefix (e.g. Lise) never supplies a vote.
            votes+=1
        elif re.search(r'\b(?:Blessed\s+)?(?:Soulshot|Spiritshot)\s*:\s*[DCSBA]\b',text,re.I):
            return None
        elif re.search(r'\b(?:Blessed\s+Soulshot|Spiritshot)\b',text,re.I):
            return None
    return 'Use Soulshot: No Grade.' if votes>=2 and non_ao>=1 else None

def recover_blue_diamond_recipe(reads):
    """Resolve the observed C/D disagreement without general item-name guessing."""
    canonical='You have obtained Recipe: Blue Diamond Necklace.'
    alias='You have obtained Recipe: Blue Ciamond Necklace.'
    if len(reads)!=3:return None
    normalized=[re.sub(r'\s+',' ',r).strip(' .,;:|').casefold() for r in reads]
    good=canonical.rstrip('.').casefold();bad=alias.rstrip('.').casefold()
    # Require two complete correct names and only the observed single-letter
    # alternative. Never infer a quantity, recipient, or different recipe.
    if normalized.count(good)==2 and normalized.count(bad)==1:return canonical
    return None

def configured_ocr_rows(rows,colours,use_templates=False,evidence=None):
    """Respect shared colours: classify by text where a hue is not unique."""
    for row in rows:
        group=row_group(row,colours)
        if not group or group==('other',):continue
        passes=[]
        def read(im,nearest=False):
            result=single_ocr(im,nearest=nearest)
            if evidence is not None:
                try:passes.append((evidence_png(padded(im,nearest=nearest)),result,nearest))
                except Exception:pass
            return result
        def report(kind,text):
            if tahoma_active():
                native_kind='xp' if group==('xp',) and colours['xp'].upper()=='#FF00FF' else 'adena' if 'adena' in group and set(group)<={'adena','item'} and colours['adena'].upper()=='#FFFF00' else None
                if native_kind:
                    expected=None
                    if kind in ('line','template_line'):
                        pattern=r'You have acquired (\d+) XP and (\d+) SP\.' if native_kind=='xp' else r'You have (?:earned|obtained) (\d+) Adena\.'
                        m=re.fullmatch(pattern,text.strip(),re.I)
                        if m:expected=tuple(map(int,m.groups()))
                    compare_chat(row,native_kind,expected)
            if evidence is not None:evidence.record(row,group,passes,kind,text)
            return kind,text
        # Fast path is restricted to the exact calibrated reward colours and
        # verified word shapes. Any uncertainty uses the established OCR path.
        if use_templates:
            kind='xp' if group==('xp',) and colours['xp'].upper()=='#FF00FF' else 'adena' if 'adena' in group and set(group)<= {'adena','item'} and colours['adena'].upper()=='#FFFF00' else None
            if kind:
                try:result=recognise_numeric(row,kind)
                except Exception:
                    diagnostic('Numeric template recognition failed; using standard OCR',exc_info=True);result=None
                if result is not None:
                    if kind=='xp':yield report('template_line',f'You have acquired {result[0]} XP and {result[1]} SP.')
                    else:yield report('template_line',f'You have earned {result[0]} Adena.')
                    continue
        # Separate native-size libraries for obtained-Adena, XP and No Grade
        # Soulshots. Retain the older Large recogniser and all OCR fallbacks.
        if use_templates:
            native_kind=('xp' if group==('xp',) and colours['xp'].upper()=='#FF00FF' else
                         'adena' if 'adena' in group and set(group)<={'adena','item'} and colours['adena'].upper()=='#FFFF00' else
                         'shot' if group==('consumable',) and colours['consumable'].upper()=='#00AAFF' else None)
            if native_kind:
                try:native=recognise_native_chat(row,native_kind)
                except Exception:
                    diagnostic('Native chat recognition failed; using OCR',exc_info=True);native=None
                if native is not None:
                    line=(f'You have acquired {native[0]} XP and {native[1]} SP.' if native_kind=='xp' else
                          f'You have obtained {native[0]} Adena.' if native_kind=='adena' else 'Use Soulshot: No Grade.')
                    yield report('template_line',line);continue
        # Quest rewards share the cash hue in some clients. The words, not
        # the hue alone, distinguish an earned item from an Adena amount.
        allowed=set(group)
        if 'adena' in allowed:allowed.add('item')
        reads=[]
        for tolerance,nearest in ((40,False),(55,True),(30,False)):
            m=pixel_masks(row,colours,tolerance).get(group)
            if m is None:break
            text=read(np.where(m,0,255).astype(np.uint8),nearest=nearest)
            reads.append(text)
            e=parse(text)
            # Default beige also includes ordinary skill and status messages.
            # Ignore clean, non-target lines instead of flooding the review queue.
            if len(reads)==1 and 'other' in group and not e and not (
                xp_like(text) or adena_like(text) or re.search(r'\b(?:obtained|use|used)\b',text,re.I)
                and not re.match(r'You use\b',text,re.I)):
                break
            valid=[x for text in reads if (x:=parse(text)) and x[0] in allowed and x[3]>0]
            if len(valid)>=2 and len(set(valid))==1 and valid[0][0]!='xp' and not (valid[0][0]=='item' and any(currency_message(x) for x in reads)):
                yield report('line',next(text for text in reads if parse(text)==valid[0]))
                break
        else:
            # This rule is limited to an unshared, configured consumable hue.
            # Shared beige chat and ordinary messages must never trigger it.
            if group==('consumable',) and colours['consumable'].upper()=='#00AAFF':
                # Even when experimental templates are disabled, a failed
                # OCR row may use the exact Small full-line verifier. Never
                # override an independently parsed different consumable.
                conflicting=any(e!=('consumable','You','Soulshot: No Grade',1,0) for text in reads if (e:=parse(text)) is not None)
                if not conflicting:
                    try:small_match=recognise_small_shot(row)
                    except Exception:
                        diagnostic('Small Soulshot verification failed; using OCR',exc_info=True);small_match=False
                    if small_match:
                        yield report('template_line','Use Soulshot: No Grade.');continue
                recovered=recover_no_grade_soulshot(reads)
                if recovered is not None:
                    yield report('line',recovered)
                    continue
            # Item/loot hues only; a cash or other-message row cannot vote.
            if 'item' in group and set(group)<={'item','adena'} and not any(currency_message(x) for x in reads):
                recipe=recover_blue_diamond_recipe(reads)
                if recipe is not None:
                    yield report('line',recipe)
                    continue
            def read_number(crop,nearest):
                # Use the same isolated digits and sixfold scaling as
                # the screenshot benchmark; no replacement of / with 7.
                im=np.where(crop,0,255).astype(np.uint8)
                # Match the verified benchmark's compact white margin.
                im=np.pad(im,((6,6),(8,8)),constant_values=255)
                image=Image.fromarray(im).resize((im.shape[1]*6,im.shape[0]*6),Image.Resampling.NEAREST if nearest else Image.Resampling.LANCZOS)
                text=pytesseract.image_to_string(image,config='--psm 8 -c tessedit_char_whitelist=0123456789',timeout=5).strip()
                if evidence is not None:
                    try:passes.append((evidence_png(image),text,nearest))
                    except Exception:pass
                return text
            if 'adena' in group and set(group)<={'adena','item'} and colours['adena'].upper()=='#FFFF00':
                recovered=recover_adena_digits(row,reads,read_number)
                if recovered is not None:
                    yield report('template_line',f'You have earned {recovered} Adena.')
                    continue
            if 'xp' in group and (len(group)==1 or any(xp_like(x) for x in reads)):
                resolved=configured_xp_resolution(row,reads,read=read if evidence is not None else None)
                if (not resolved or resolved[0]!='line') and group==('xp',) and colours['xp'].upper()=='#FF00FF':
                    recovered=recover_xp_slash(row,reads,read_number)
                    if recovered is not None:
                        yield report('template_line',f'You have acquired {recovered[0]} XP and {recovered[1]} SP.')
                        continue
                if resolved:yield report(*resolved);continue
            targets=[k for k in group if k!='other']
            if 'adena' in targets and 'item' not in targets:
                if any((e:=parse(text)) and e[0]=='item' for text in reads):targets.append('item')
            parsed={e[0] for text in reads if (e:=parse(text)) and e[0] in targets}
            cash=any(currency_message(x) for x in reads)
            if cash and 'item' in parsed:category=None
            elif cash and set(targets)&{'adena','item'}:category='adena'
            elif len(targets)==1:category=targets[0]
            elif len(parsed)==1:category=next(iter(parsed))
            elif 'xp' in targets and any(xp_like(x) for x in reads):category='xp'
            elif 'adena' in targets and 'item' not in targets and any(adena_like(x) for x in reads):category='adena'
            elif 'consumable' in targets and any(re.match(r'(?:Use|You have used)\b',x,re.I) for x in reads):category='consumable'
            else:category=None
            review_text=f'{reads[0] or "(blank)"} [colour OCR: {" | ".join(x or "(blank)" for x in reads[1:])}]'
            yield report('uncertain:'+category if category else 'uncertain',review_text)


class App(DiagnosticActions):
    def __init__(self,root):
        self.root=root; root.title(f'L2 Legacy Farming Tracker — v{VERSION} {BUILD_CHANNEL.title()} Portable'); root.geometry('1320x840'); root.minsize(1040,660)
        self.appearance=Appearance(root)
        self.pause_on_blur=load_focus_pause();self.auto_update=load_auto_update();self.settings_win=None
        self.hud_opacity=load_hud_opacity();self.hud_opacity_save_job=None
        self.hud_net_adena=load_hud_net_adena();self.hud_config=load_hud();self.drop_config=load_drop_targets();self.monster_library=monsters.load();self.monster_kills={};self.monster_contexts=[];self.monster_counts_cache=None;self.monster_tracking=False
        self.default_prices=load_prices();self.session_prices=dict(self.default_prices);self.consumable_report=cost_report([])
        self.default_loot_prices=load_loot_prices();self.session_loot_prices=dict(self.default_loot_prices);self.loot_report=loot_report([]);self.loot_rows={}
        self.region=None; self.target=None; self.active_seconds=0.0; self.selecting=False; self.pitch=tk.StringVar(value='18'); self.status=tk.StringVar(value='Select the system-message panel and use Auto-fit chat.'); self.stats=tk.StringVar(value='No session'); self.events=[]; self.totals=Counter(); self.inbox=queue.Queue(); self.running=False; self.started=None; self.ended=None; self.gaps=0; self.pending=0; self.raw=[]; self.run_id=0
        self.party_members=[]; self.next_party_members=load_current_party(); self.party_periods=[];self.party_cache=None; self.kills=0; self.update_busy=False
        self.sp_anchor=None;self.sp_live=False
        self.archive=None; self.session_id=None; self.session_date=None; self.session_end=None; self.session_complete=None; self.history_window=None; self.last_archive_save=0; self.closing=False;self.reset_request=None
        self.pause_gate=PauseGate(self.pause_on_blur); self.position_win=None; self.reviews=ReviewQueue(); self.review_win=None; self.review_count=tk.StringVar(value="Review (0)"); self.saved=None; self.hud=None; self.api=None; self.hud_enabled=tk.BooleanVar(value=self.hud_config['visible'])
        try:
            self.api=Windows()
            self.saved=settings.load()
            if self.saved:
                self.region=dict(self.saved['region']); self.pitch.set(str(self.saved['pitch']))
                self.target=self.api.find_saved(self.saved)
                self.status.set('Saved chat calibration loaded. Start when the matching game is open.')
        except Exception as e: self.status.set(f'Could not restore calibration: {e}. Bind game again.')
        self.chat_style=load_style(fallback_pitch=int(self.pitch.get()));self.pitch.set(str(self.chat_style['pitch']))
        try: self.hud=Hud(preferred=tuple(self.saved["hud_position"]) if self.saved and self.saved.get("hud_position") is not None else None,on_move=self.queue_hud_move,opacity=self.hud_opacity,on_settings=lambda:self.queue_panel_settings('progression'))
        except Exception as e: self.hud_enabled.set(False); self.status.set(self.status.get()+f' HUD unavailable: {e}')
        if self.hud:
            try:
                loot=Hud(preferred=load_loot_position(),on_move=self.queue_loot_hud_move,opacity=self.hud_opacity,on_settings=lambda:self.queue_panel_settings('loot'),name_suffix='_loot',on_select_loot=self.queue_select_loot)
                self.hud=HudPair(self.hud,loot)
                self.hud.main=Hud(preferred=load_main_position(),on_move=lambda pos:self.inbox.put(('main_hud_move',pos)),on_pause=self.queue_hud_pause,opacity=self.hud_opacity,on_reset=self.queue_hud_reset,on_settings=self.queue_hud_settings,name_suffix='_main',on_panel_toggle=self.queue_panel_toggle)
                self.hud.vitals=Hud(preferred=load_vitals_position(),on_move=lambda pos:self.inbox.put(('vitals_hud_move',pos)),opacity=self.hud_opacity,on_settings=lambda:self.queue_panel_settings('vitals'),name_suffix='_vitals')
                for kind in VITALS:
                    self.hud.globes[kind]=GlobeHud(preferred=load_position(kind+'_globe_position'),on_move=lambda pos,k=kind:self.inbox.put((k+'_globe_move',pos)),opacity=self.hud_opacity,name_suffix='_'+kind+'_globe')
                self.hud.configure_layout(self.hud_config)
            except Exception as e:
                self.hud.close();self.hud=None;self.hud_enabled.set(False);self.status.set('HUD layout unavailable: '+str(e))
        self.player=PlayerStatus(self)
        self.archive_backup_lock=threading.Lock()
        try: self.archive=Archive()
        except Exception as e: messagebox.showerror("Session storage",f"Could not open session history: {e}")
        header=ttk.Frame(root,padding=(20,15,20,6));header.pack(fill='x')
        ttk.Label(header,text='SESSION INTELLIGENCE',style='Eyebrow.TLabel').pack(side='left')
        ttk.Label(header,text=f'PRESTIGE  /  v{VERSION}  /  {BUILD_CHANNEL.upper()}',style='Muted.TLabel').pack(side='right')
        self.dark_mode=tk.BooleanVar(value=self.appearance.mode=='dark')
        self.desktop_theme=tk.StringVar(value=self.appearance.theme.title())
        self.party_status=tk.StringVar(value=self.party_label('Next session',self.next_party_members))
        actions=ttk.Frame(root,padding=(20,3,20,8));actions.pack(fill='x')
        self.start_btn=ttk.Button(actions,text='Start session',command=self.start,style='Primary.TButton');self.start_btn.pack(side='left')
        self.pause_btn=ttk.Button(actions,text='Pause',command=self.toggle_pause,state='disabled');self.pause_btn.pack(side='left',padx=7)
        self.stop_btn=ttk.Button(actions,text='Stop',command=self.stop,state='disabled',style='Danger.TButton');self.stop_btn.pack(side='left')
        self.reset_btn=ttk.Button(actions,text='Reset',command=self.reset_session,state='disabled');self.reset_btn.pack(side='left',padx=7)
        ttk.Button(actions,text='Bound areas…',command=self.select,style='Compact.TButton').pack(side='left',padx=(4,0))
        ttk.Label(actions,textvariable=self.party_status,style='Muted.TLabel').pack(side='right')
        self.workspace=ttk.Frame(root)
        self.sidebar=ttk.Frame(self.workspace,style='Sidebar.TFrame',padding=(8,12));self.sidebar.pack(side='left',fill='y',padx=(0,12))
        brand=ttk.Frame(self.sidebar,style='Sidebar.TFrame');brand.pack(fill='x',pady=(3,18))
        PrestigeMark(brand,self.appearance).pack(side='left',padx=(3,7))
        identity=ttk.Frame(brand,style='Sidebar.TFrame');identity.pack(side='left')
        ttk.Label(identity,text='L2 Tool',style='SidebarBrand.TLabel').pack(anchor='w')
        ttk.Label(identity,text='LINEAGE II TRACKER',style='SidebarSub.TLabel').pack(anchor='w')
        ttk.Label(self.sidebar,text='WORKSPACE',style='SidebarCaption.TLabel',padding=(8,4)).pack(anchor='w',pady=(0,6))
        self.tabs=ttk.Notebook(self.workspace,style='Workspace.TNotebook')
        self.pages={};self.nav_buttons={};self.nav_labels={}
        for key,label in [('dashboard','Dashboard'),('progression','Progression'),('loot','Loot & Adena'),('monsters','Monster Library'),('party','Party'),('history','Session History'),('review','Reviews (0)'),('activity','Activity Log'),('settings','Settings'),('kill_review','Monster Reviews')]:
            page=ttk.Frame(self.tabs,padding=(8,5,12,8));self.pages[key]=page;self.tabs.add(page,text=label)
            if key!='kill_review':
                self.nav_labels[key]=label
                icons={'dashboard':'▦','progression':'↗','loot':'◇','monsters':'♧','party':'♙','history':'◷','review':'☷','activity':'≡','settings':'⚙'}
                button=ttk.Button(self.sidebar,text=icons[key]+'   '+label,width=21,style='Nav.TButton',command=lambda k=key:self.navigate(k))
                button.pack(fill='x',pady=1);self.nav_buttons[key]=button
        self.nav_buttons['dashboard'].state(['selected'])
        self.session_state=tk.StringVar(value='Idle');self.session_clock=tk.StringVar(value='00:00:00')
        ttk.Label(self.sidebar,text='LOCAL TRACKING',style='SidebarSub.TLabel',padding=(8,7)).pack(side='bottom',anchor='w')
        ttk.Label(self.sidebar,textvariable=self.session_state,style='SidebarCaption.TLabel',padding=(8,7),wraplength=180).pack(side='bottom',anchor='w')
        SidebarOrnament(self.sidebar,self.appearance).pack(side='bottom',fill='x',pady=(8,0))
        ttk.Button(self.sidebar,text='Search commands  Ctrl+K',style='Nav.TButton',command=self.open_command_search).pack(fill='x',pady=(12,0))
        root.bind('<Control-k>',lambda e:self.open_command_search())
        self.dashboard_scroll=ScrollPage(self.pages['dashboard']);self.dashboard_scroll.pack(fill='both',expand=True)
        overview=self.dashboard_scroll.content
        top=ttk.Frame(overview);top.pack(fill='x',pady=(0,14))
        intro=ttk.Frame(top);intro.pack(side='left')
        ttk.Label(intro,text='Dashboard',style='Title.TLabel').pack(anchor='w')
        ttk.Label(intro,text='Live tracking, session progress and performance overview.',style='Muted.TLabel').pack(anchor='w')
        ttk.Label(top,textvariable=self.session_state,style='Live.TLabel').pack(side='right')
        self.dashboard=PrestigeCards(overview);self.dashboard.pack(fill='x',pady=(0,10))
        middle=ttk.Frame(overview);middle.pack(fill='x',pady=(0,10))
        middle.columnconfigure(0,weight=3);middle.columnconfigure(1,weight=1,minsize=224)
        main=ttk.Frame(middle);main.grid(row=0,column=0,sticky='nsew',padx=(0,8))
        self.trend=PrestigeTrend(main,self.appearance);self.trend.pack(fill='x',pady=(0,8))
        pair=ttk.Frame(main);pair.pack(fill='both',expand=True);pair.columnconfigure(0,weight=1,uniform='pair');pair.columnconfigure(1,weight=1,uniform='pair')
        self.progress_ring=ProgressRing(pair,self.appearance);self.progress_ring.grid(row=0,column=0,sticky='nsew',padx=(0,4))
        self.recent_loot=RecentLoot(pair,lambda:self.navigate('loot'));self.recent_loot.grid(row=0,column=1,sticky='nsew',padx=(4,0))
        self.session_panel=SessionPanel(middle,self);self.session_panel.grid(row=0,column=1,sticky='nsew')
        def reflow_dashboard(event):
            narrow=event.width<790
            if getattr(middle,'narrow',None)==narrow:return
            middle.narrow=narrow
            middle.columnconfigure(1,weight=0 if narrow else 1,minsize=0 if narrow else 224)
            main.grid_configure(row=0,column=0,padx=(0,0 if narrow else 8))
            self.session_panel.grid_configure(row=1 if narrow else 0,column=0 if narrow else 1,pady=(8,0) if narrow else 0)
        middle.bind('<Configure>',reflow_dashboard)
        lower=ttk.Frame(overview);lower.pack(fill='x',pady=(0,10));lower.columnconfigure(0,weight=1,uniform='lower');lower.columnconfigure(1,weight=1,uniform='lower')
        farm=ttk.Frame(lower,style='Card.TFrame',padding=12);farm.grid(row=0,column=0,sticky='nsew',padx=(0,5))
        ttk.Label(farm,text='CURRENT FARM',style='CardLabel.TLabel').pack(anchor='w')
        self.current_farm=tk.StringVar(value='No default monster selected')
        self.farm_kills=tk.StringVar(value='—')
        farm_title=ttk.Label(farm,textvariable=self.current_farm,style='Gold.CardTitle.TLabel',wraplength=270);farm_title.pack(fill='x',pady=(7,1))
        farm_title.bind('<Configure>',lambda e:farm_title.configure(wraplength=max(100,e.width-4)))
        ttk.Label(farm,textvariable=self.farm_kills,style='CardBody.TLabel').pack(anchor='w',pady=(0,7))
        ttk.Button(farm,text='Monster library →',style='Compact.TButton',command=self.open_monster_library).pack(anchor='w')
        drops=ttk.Frame(lower,style='Card.TFrame',padding=12);drops.grid(row=0,column=1,sticky='nsew',padx=(5,0))
        ttk.Label(drops,text='DESIRED DROPS · AVERAGE WAIT',style='CardLabel.TLabel').pack(anchor='w')
        self.overview_drops=[]
        for i in range(3):
            line=ttk.Frame(drops,style='Card.TFrame',padding=(0,2));line.pack(fill='x')
            name=tk.StringVar(value='No targets selected' if i==0 else '');wait=tk.StringVar()
            ttk.Label(line,textvariable=wait,style='Gold.CardTitle.TLabel').pack(side='right')
            label=ttk.Label(line,textvariable=name,style='CardBody.TLabel',wraplength=220);label.pack(side='left',fill='x',expand=True)
            label.bind('<Configure>',lambda e,w=label:w.configure(wraplength=max(60,e.width-4)))
            self.overview_drops.append((name,wait))
        ttk.Button(drops,text='All loot & targets →',style='Compact.TButton',command=lambda:self.navigate('loot')).pack(anchor='w',pady=(5,0))
        summary=ttk.Label(overview,textvariable=self.stats,wraplength=720,padding=(0,3,0,12),style='Muted.TLabel');summary.pack(fill='x')
        summary.bind('<Configure>',lambda e:summary.configure(wraplength=max(100,e.width-8)))
        progression_scroll=ScrollPage(self.pages['progression']);progression_scroll.pack(fill='both',expand=True)
        progression=progression_scroll.content
        ttk.Label(progression,text='Progression',style='Title.TLabel').pack(anchor='w')
        ttk.Label(progression,text='Experience, levels and skill points',style='Muted.TLabel').pack(anchor='w',pady=(0,10))
        self.player.build_dashboard(progression)
        row=ttk.Frame(progression);row.pack(fill='x',pady=8)
        ttk.Button(row,text='Set level / XP %',command=self.open_quick_player_progress).pack(side='left')
        ttk.Button(row,text='Use automatic OCR',command=self.enable_player_ocr).pack(side='left',padx=5)
        ttk.Button(row,text='Player settings',command=lambda:self.open_settings_section('Player status')).pack(side='left',padx=5)
        loot_scroll=ScrollPage(self.pages['loot']);loot_scroll.pack(fill='both',expand=True)
        dash=loot_scroll.content
        ttk.Label(dash,text='Loot & Adena',style='Title.TLabel').pack(anchor='w')
        self.drop_summary=tk.StringVar(value='No desired drops selected.')
        targets=ttk.Frame(dash,style='Card.TFrame',padding=12);targets.pack(fill='x',pady=(8,12))
        ttk.Label(targets,text='Desired drops',style='CardTitle.TLabel').pack(anchor='w')
        drop_label=ttk.Label(targets,textvariable=self.drop_summary,wraplength=700,style='CardBody.TLabel');drop_label.pack(fill='x',pady=5)
        drop_label.bind('<Configure>',lambda e:drop_label.configure(wraplength=max(100,e.width-8)))
        ttk.Button(targets,text='Monster library',command=self.open_monster_library,style='Compact.TButton').pack(side='left')
        ttk.Button(targets,text='Review kills',command=self.open_monster_reviews,style='Compact.TButton').pack(side='left',padx=5)
        loot_header=ttk.Frame(dash);loot_header.pack(fill='x',pady=(2,8))
        ttk.Label(loot_header,text='Session loot',style='Section.TLabel').pack(side='left')
        ttk.Button(loot_header,text='Export CSV',command=self.export,style='Compact.TButton').pack(side='right')
        ttk.Button(loot_header,text='Default value…',command=self.edit_default_loot_value,style='Compact.TButton').pack(side='right',padx=5)
        ttk.Button(loot_header,text='Edit value…',command=self.edit_loot_value,style='Compact.TButton').pack(side='right',padx=5)
        loot=ttk.Frame(dash);loot.pack(fill='both',expand=True)
        self.tree=ttk.Treeview(loot,columns=('who','item','qty','unit','value'),show='headings',height=9,selectmode='browse')
        for c,t,w in [('who','Player',120),('item','Item',280),('qty','Quantity',90),('unit','Adena / item',110),('value','Est. sell value',130)]:
            self.tree.heading(c,text=t);self.tree.column(c,width=w,anchor='e' if c in ('qty','unit','value') else 'w',stretch=c=='item')
        self.tree.bind('<Double-1>',self.edit_loot_value)
        table_scroll(loot,self.tree)
        self.loot_status=tk.StringVar(value='No recorded loot values.')
        ttk.Label(dash,textvariable=self.loot_status,style='Muted.TLabel',wraplength=870).pack(fill='x',pady=(3,0))
        usage=ttk.LabelFrame(dash,text='Consumables used (observed activations)',padding=6);usage.pack(fill='x',pady=(8,0))
        cost_controls=ttk.Frame(usage);cost_controls.pack(fill='x')
        ttk.Button(cost_controls,text='Edit selected cost…',command=self.edit_consumable_cost).pack(side='left')
        ttk.Button(cost_controls,text='Set default cost…',command=self.edit_default_cost).pack(side='left',padx=6)
        ttk.Label(usage,text='Adena per activation; double-click a row to edit.',style='Muted.TLabel').pack(anchor='w',pady=3)
        cost_table=ttk.Frame(usage);cost_table.pack(fill='x')
        self.consumable_tree=ttk.Treeview(cost_table,columns=('item','uses','unit','cost'),show='headings',height=4,selectmode='browse')
        for c,label,w in [('item','Consumable',310),('uses','Uses',80),('unit','Adena / use',120),('cost','Known cost',130)]:
            self.consumable_tree.heading(c,text=label);self.consumable_tree.column(c,width=w,anchor='w' if c=='item' else 'e',stretch=c=='item')
        self.consumable_tree.bind('<Double-1>',self.edit_consumable_cost)
        table_scroll(cost_table,self.consumable_tree)
        self.cost_status=tk.StringVar(value='No recorded consumable costs.')
        ttk.Label(dash,textvariable=self.cost_status,style='Muted.TLabel',wraplength=870).pack(fill='x',pady=(3,0))
        activity=self.pages['activity']
        ttk.Label(activity,text='Activity log',style='Title.TLabel').pack(anchor='w')
        ttk.Label(activity,text='Accepted messages, review warnings and ignored OCR lines.',style='Muted.TLabel').pack(anchor='w',pady=(3,10))
        log_frame=ttk.Frame(activity);log_frame.pack(fill='both',expand=True)
        self.log=tk.Text(log_frame,height=12,wrap='word',state='disabled')
        log_scroll=ttk.Scrollbar(log_frame,orient='vertical',command=self.log.yview);self.log.configure(yscrollcommand=log_scroll.set)
        log_scroll.pack(side='right',fill='y');self.log.pack(fill='both',expand=True)
        self.telemetry=StatusStrip(root,self);self.telemetry.pack(side='bottom',fill='x')
        bottom=ttk.Frame(root,padding=(12,3,12,7));bottom.pack(side='bottom',fill='x')
        self.workspace.pack(fill='both',expand=True,padx=(12,8),pady=(0,4))
        self.tabs.pack(side='left',fill='both',expand=True)
        status_label=ttk.Label(bottom,textvariable=self.status,wraplength=600,style='Status.TLabel');status_label.pack(side='left',fill='x',expand=True)
        status_label.bind('<Configure>',lambda e:status_label.configure(wraplength=max(100,e.width-8)))
        self.updates=UpdateUI(self,bottom)
        self.pitch.trace_add('write',self.pitch_changed)
        self.build_settings(self.pages['settings'])
        self.tabs.bind('<<NotebookTabChanged>>',self.page_changed)
        self.appearance.restyle(root)
        root.after(100,self.tick);root.after(25,self.hud_tick);root.protocol('WM_DELETE_WINDOW',self.close)
        if self.archive:root.after(1500,self.schedule_archive_backup)
    def open_command_search(self):
        if self.update_busy or self.selecting:return
        old=getattr(self,'command_window',None)
        if old and old.winfo_exists():old.lift();return
        win=self.command_window=tk.Toplevel(self.root);win.title('Quick navigation');win.transient(self.root);win.geometry('430x360')
        frame=ttk.Frame(win,padding=14);frame.pack(fill='both',expand=True)
        query=tk.StringVar();entry=ttk.Entry(frame,textvariable=query);entry.pack(fill='x',pady=(0,8))
        items=tk.Listbox(frame,exportselection=False,activestyle='none');items.pack(fill='both',expand=True)
        matches=[]
        commands=[(label,lambda k=key:self.navigate(k)) for key,label in self.nav_labels.items()]+[('HUD settings',lambda:self.open_settings_section('HUD')),('Game capture settings',lambda:self.open_settings_section('Tracking')),('Player status settings',lambda:self.open_settings_section('Player status')),('Update settings',lambda:self.open_settings_section('Updates'))]
        def search(*_):
            matches[:]=[(label,cmd) for label,cmd in commands if query.get().casefold() in label.casefold()];items.delete(0,'end')
            for label,_ in matches:items.insert('end',label)
            if matches:items.selection_set(0)
        def choose(*_):
            sel=items.curselection()
            if sel:cmd=matches[sel[0]][1];win.destroy();cmd()
        def move(delta):
            if matches:
                sel=items.curselection();i=max(0,min(len(matches)-1,(sel[0] if sel else 0)+delta));items.selection_clear(0,'end');items.selection_set(i);items.see(i)
            return 'break'
        query.trace_add('write',search);entry.bind('<Down>',lambda e:move(1));entry.bind('<Up>',lambda e:move(-1));win.bind('<Return>',choose);win.bind('<Escape>',lambda e:win.destroy());items.bind('<Double-1>',choose)
        self.appearance.restyle(win);search();entry.focus_set()
    def navigate(self,key):
        if not self.update_busy:
            self.tabs.select(self.pages[key]);self.sync_navigation(key)
    def sync_navigation(self,key):
        active='review' if key=='kill_review' else key
        for name,button in self.nav_buttons.items():button.state(['selected'] if name==active else ['!selected'])
    def page_changed(self,*_):
        if self.update_busy:
            if self.tabs.select()!=str(self.pages['dashboard']):self.tabs.select(self.pages['dashboard'])
            return
        key=next((k for k,v in self.pages.items() if str(v)==self.tabs.select()),None)
        self.sync_navigation(key)
        if key=='history':
            if not self.archive:return
            if self.session_id and not self.save_session():return
            if self.history_window:self.history_window.refresh()
            else:self.history_window=HistoryWindow(self,self.pages['history'])
        elif key=='review':self.build_reviews()
        elif key=='monsters':
            if not getattr(self,'monster_window',None):self.monster_window=MonsterLibraryWindow(self,self.pages['monsters'])
        elif key=='kill_review':self.build_monster_reviews()
        elif key=='party':
            if not getattr(self,'party_setup_window',None):self.party_setup_window=PartySetup(self,self.pages['party'])
    def open_settings(self):
        self.navigate('settings')
    def open_settings_section(self,label):
        if self.update_busy:return
        self.navigate('settings');self.settings_tabs.select(self.settings_scroll[label])
    def build_settings(self,win):
        ttk.Label(win,text='Settings',style='Title.TLabel').pack(anchor='w',pady=(0,3))
        ttk.Label(win,text='Capture, overlays, appearance and application preferences',style='Muted.TLabel').pack(anchor='w',pady=(0,8))
        settings_tabs=self.settings_tabs=ttk.Notebook(win);settings_tabs.pack(fill='both',expand=True)
        self.settings_scroll={}
        for label in ('Tracking','HUD','Player status','Appearance','Updates','Advanced'):
            page=ScrollPage(settings_tabs,padding=8);settings_tabs.add(page,text=label);self.settings_scroll[label]=page
        content,hudpage,playerpage,appearancepage,updatepage,advancedpage=(self.settings_scroll[k].content for k in ('Tracking','HUD','Player status','Appearance','Updates','Advanced'))
        ttk.Label(content,text='Tracking settings',style='Title.TLabel').pack(anchor='w')
        ttk.Label(content,text='Game capture',style='Section.TLabel').pack(anchor='w',pady=(14,5))
        calibration=ttk.Frame(content);calibration.pack(fill='x',pady=(0,6))
        ttk.Button(calibration,text='View / edit bound areas',command=self.select).pack(side='left')
        ttk.Label(calibration,text='Text size:').pack(side='left',padx=(14,4))
        self.text_size=tk.StringVar(value=self.chat_style['size'])
        sizes=ttk.Combobox(calibration,textvariable=self.text_size,values=(*TEXT_SIZES,'Manual'),state='readonly',width=9);sizes.pack(side='left');sizes.bind('<<ComboboxSelected>>',self.select_text_size)
        ttk.Label(calibration,text='Line spacing (px):').pack(side='left',padx=(12,4))
        self.pitch_entry=ttk.Entry(calibration,textvariable=self.pitch,width=5,state='normal' if self.text_size.get()=='Manual' else 'readonly');self.pitch_entry.pack(side='left')
        hudtools=ttk.Frame(hudpage);hudtools.pack(fill='x',pady=(0,8))
        ttk.Button(hudtools,text='Position XP/SP…',command=self.open_position).pack(side='left')
        self.move_btn=ttk.Button(hudtools,text='Move XP/SP in game',command=self.arm_hud_move);self.move_btn.pack(side='left',padx=8)
        ttk.Label(hudtools,text='HUD: double-click lock to unlock; drag; click to lock.',style='Muted.TLabel').pack(side='left',padx=4)
        palette=ttk.LabelFrame(content,text='In-game system message colours',padding=6);palette.pack(fill='x',pady=(0,6))
        self.colour_vars={};self.colour_swatches={}
        for i,(key,label) in enumerate(LABELS.items()):
            cell=ttk.Frame(palette);cell.grid(row=i//3,column=i%3,sticky='w',padx=(0,12),pady=2)
            ttk.Label(cell,text=label).pack(side='left',padx=(0,4))
            var=tk.StringVar(value=self.chat_style['colours'][key]);self.colour_vars[key]=var
            ttk.Entry(cell,textvariable=var,width=9).pack(side='left')
            swatch=tk.Button(cell,text=' ',width=2,bg=var.get(),command=lambda k=key:self.choose_chat_colour(k));swatch.pack(side='left',padx=3);self.colour_swatches[key]=swatch
        controls=ttk.Frame(palette);controls.grid(row=2,column=0,columnspan=3,sticky='w',pady=(4,0))
        ttk.Button(controls,text='L2 defaults',command=lambda:self.set_chat_palette(DEFAULT_COLOURS)).pack(side='left')
        ttk.Button(controls,text='Distinct colours',command=lambda:self.set_chat_palette(CUSTOM_COLOURS)).pack(side='left',padx=5)
        ttk.Button(controls,text='Apply chat settings',command=self.apply_chat_style).pack(side='left',padx=5)
        self.numeric_templates_var=tk.BooleanVar(value=load_numeric_templates())
        ttk.Checkbutton(content,text='Native chat recognition — Large / Medium / Small (experimental)',variable=self.numeric_templates_var,command=self.change_numeric_templates).pack(anchor='w',pady=(3,0))
        ttk.Label(content,text='Experimental; off by default. Uses verified digit shapes for magenta XP/SP and yellow Adena. Uncertain rows fall back to OCR. Applies from the next session.',style='Muted.TLabel',wraplength=680).pack(anchor='w')
        if TAHOMA_EXPERIMENT:
            self.tahoma_var=tk.BooleanVar(value=tahoma_active())
            ttk.Checkbutton(content,text='Enable experimental Tahoma candidates',variable=self.tahoma_var,command=self.change_tahoma).pack(anchor='w',pady=(3,0))
            ttk.Label(content,text='Provisional HP/MP values use ~; chat candidates are compared locally without changing reward totals. Disable to use the existing verified recognition immediately.',style='Muted.TLabel',wraplength=680).pack(anchor='w')
        ttk.Label(content,text='Match your game colours and text size; apply before starting a session.',style='Muted.TLabel').pack(anchor='w')
        ttk.Label(content,text='Tracking',style='Section.TLabel').pack(anchor='w',pady=(4,5))
        self.focus_pause_var=tk.BooleanVar(master=win,value=self.pause_on_blur)
        ttk.Checkbutton(content,text='Pause when Lineage 2 loses focus',variable=self.focus_pause_var,command=self.change_focus_policy).pack(anchor='w')
        ttk.Label(content,text='Off by default. The session timer keeps running when chat is covered or the game is minimised. Rewards and player status are read only when their game regions are visible. Resized or closed windows still wait safely.',style='Muted.TLabel',wraplength=500).pack(anchor='w',pady=(3,10))
        hudappearance=ttk.Frame(hudpage);hudappearance.pack(fill='x',pady=(0,2))
        ttk.Checkbutton(hudappearance,text='Show floating game HUD',variable=self.hud_enabled,command=self.apply_hud_config).pack(side='left')
        ttk.Label(hudappearance,text='HUD opacity:').pack(side='left',padx=(16,5))
        self.hud_opacity_var=tk.DoubleVar(value=self.hud_opacity)
        self.hud_opacity_label=tk.StringVar(value=f'{self.hud_opacity}%')
        self.opacity_slider=ttk.Scale(hudappearance,from_=HUD_OPACITY_MIN,to=HUD_OPACITY_MAX,variable=self.hud_opacity_var,command=self.change_hud_opacity,length=160);self.opacity_slider.pack(side='left')
        ttk.Label(hudappearance,textvariable=self.hud_opacity_label,width=5).pack(side='left',padx=5)
        ttk.Button(hudappearance,text='Reset',command=self.reset_hud_opacity).pack(side='left')
        self.hud_net_adena_var=tk.BooleanVar(value=self.hud_net_adena)
        ttk.Checkbutton(hudpage,text='Subtract consumable costs from HUD Adena/hr (net)',variable=self.hud_net_adena_var,command=self.change_hud_net_adena).pack(anchor='w')
        ttk.Label(hudpage,text='Net Adena/h* indicates some recorded uses have no price. Only known costs are deducted.',style='Muted.TLabel',wraplength=760).pack(anchor='w',pady=(0,2))
        self.build_hud_widgets(hudpage)
        self.player.build(playerpage)
        ttk.Label(appearancepage,text='Appearance',style='Section.TLabel').pack(anchor='w')
        ttk.Label(appearancepage,text='Desktop theme',style='Muted.TLabel').pack(anchor='w',pady=(10,4))
        for name,description in (('Prestige','Ornate gold accents, fantasy typography and decorative details.'),('Classic','Clean, compact panels, neutral colours and modern typography.')):
            ttk.Radiobutton(appearancepage,text=name,value=name,variable=self.desktop_theme,command=self.toggle_appearance).pack(anchor='w',pady=(5,0))
            ttk.Label(appearancepage,text=description,style='Muted.TLabel',wraplength=560).pack(anchor='w',padx=(22,0))
        ttk.Separator(appearancepage).pack(fill='x',pady=12)
        ttk.Label(appearancepage,text='Colour mode',style='Section.TLabel').pack(anchor='w')
        ttk.Checkbutton(appearancepage,text='Light mode',variable=self.dark_mode,onvalue=False,offvalue=True,command=self.toggle_appearance).pack(anchor='w',pady=(6,5))
        ttk.Label(updatepage,text='Updates',style='Section.TLabel').pack(anchor='w')
        self.auto_update_var=tk.BooleanVar(master=win,value=self.auto_update)
        ttk.Checkbutton(updatepage,text='Automatically install updates',variable=self.auto_update_var,command=self.change_update_policy).pack(anchor='w',pady=(6,3))
        ttk.Label(updatepage,text='On by default. Checks GitHub on launch and every 30 minutes; installs published releases and restarts only when idle. Turn off to approve updates manually.',style='Muted.TLabel',wraplength=500).pack(anchor='w')
        channel_row=ttk.Frame(updatepage);channel_row.pack(fill='x',pady=(10,2))
        ttk.Label(channel_row,text='Update channel:').pack(side='left',padx=(0,8))
        self.update_channel_var=tk.StringVar(value=load_update_channel().title())
        channel_picker=ttk.Combobox(channel_row,textvariable=self.update_channel_var,values=('Stable','Experimental'),state='readonly',width=18);channel_picker.pack(side='left');channel_picker.bind('<<ComboboxSelected>>',self.change_update_channel)
        ttk.Label(updatepage,text=f'Installed: {BUILD_CHANNEL.title()} v{VERSION}. Experimental builds may contain bugs or inaccurate tracking. Switching channels requires confirmation; future updates follow your selected channel. Return to Dashboard to install.',style='Muted.TLabel',wraplength=620).pack(anchor='w')
        backup_row=ttk.Frame(updatepage);backup_row.pack(fill='x',pady=(8,2))
        ttk.Label(backup_row,text='Keep installation backups:').pack(side='left',padx=(0,8))
        self.backup_retention_var=tk.StringVar(value={1:'1 previous version',2:'2 previous versions',0:'Keep all'}[load_backup_retention()])
        backup_picker=ttk.Combobox(backup_row,textvariable=self.backup_retention_var,values=('1 previous version','2 previous versions','Keep all'),state='readonly',width=22);backup_picker.pack(side='left');backup_picker.bind('<<ComboboxSelected>>',self.change_backup_retention)
        ttk.Label(updatepage,text='Older recognised installation backups are removed on normal startup and after successful updates. Session history and preferences are stored separately.',style='Muted.TLabel',wraplength=620).pack(anchor='w')
        ttk.Label(updatepage,text='Preferences are saved automatically.',style='Muted.TLabel').pack(anchor='w',pady=(10,0))
        ttk.Label(advancedpage,text='OCR troubleshooting',style='Section.TLabel').pack(anchor='w')
        self.ocr_evidence_var=tk.BooleanVar(value=False)
        ttk.Checkbutton(advancedpage,text='Collect OCR evidence for next session',variable=self.ocr_evidence_var).pack(anchor='w')
        ttk.Label(advancedpage,text='Optional: retains up to 12 failed and 4 successful chat rows and the latest queued chat crop in memory. Export manually to share for diagnosis. Chat may contain player names. Nothing is uploaded automatically.',style='Muted.TLabel',wraplength=650).pack(anchor='w')
        ttk.Button(advancedpage,text='Export OCR evidence…',command=self.export_ocr_evidence).pack(anchor='w',pady=(6,0))
        if TAHOMA_EXPERIMENT:
            ttk.Button(advancedpage,text='Export Tahoma diagnostic report…',command=self.export_tahoma_report).pack(anchor='w',pady=(6,0))
            ttk.Label(advancedpage,text='Aggregate recognition counters and font profiles only. No screenshots, names, chat or session history.',style='Muted.TLabel',wraplength=650).pack(anchor='w')
        ttk.Label(advancedpage,text='Session archive',style='Section.TLabel').pack(anchor='w',pady=(12,4))
        ttk.Button(advancedpage,text='Check session archive integrity…',command=self.check_session_archive).pack(anchor='w')
        ttk.Button(advancedpage,text='Export session archive backup…',command=self.export_session_archive).pack(anchor='w',pady=(5,0))
        ttk.Button(advancedpage,text='Open automatic history backups',command=self.open_managed_backups).pack(anchor='w',pady=(5,0))
        ttk.Label(advancedpage,text='Automatic local snapshots: once per UTC day while idle, up to seven healthy copies. Restore is not available yet.',style='Muted.TLabel',wraplength=650).pack(anchor='w')
        ttk.Label(advancedpage,text='Checks local history without repairing it. Backup includes saved sessions, folders, reviews and reports; it may contain player names and chat.',style='Muted.TLabel',wraplength=650).pack(anchor='w')
        ttk.Button(advancedpage,text='Open diagnostic folder',command=self.open_diagnostic_folder).pack(anchor='w',pady=(7,0))
        self.appearance.restyle(win)
    def build_hud_widgets(self,parent):
        row=ttk.Frame(parent);row.pack(fill='x',pady=4)
        self.hud_size=tk.StringVar(value=self.hud_config['size']);self.hud_rows=tk.StringVar(value=row_choice(self.hud_config))
        self.hud_show={k:tk.BooleanVar(value=self.hud_config[k]) for k in ('show_xp','show_loot','show_vitals')}
        self.hud_panel_rows={k:tk.StringVar(value=self.hud_config['panel_rows'].get(k,'Shared default')) for k in ('progression','loot','vitals')}
        visibility=ttk.Frame(parent);visibility.pack(fill='x',pady=4)
        for k,label in [('show_xp','Show XP/SP'),('show_loot','Show Adena/Loot'),('show_vitals','Show HP/MP')]:ttk.Checkbutton(visibility,text=label,variable=self.hud_show[k],command=self.apply_hud_config).pack(side='left',padx=4)
        self.vital_modes={k:tk.StringVar(value=self.hud_config['vital_modes'][k]) for k in VITALS}
        self.vital_style=tk.StringVar(value=self.hud_config['vital_style'])
        self.globe_sizes=dict(self.hud_config['globe_sizes'])
        vital_row=ttk.Frame(parent);vital_row.pack(fill='x',pady=4)
        for label,var,options in [('HP/MP style',self.vital_style,('Numbers','Globes')),('HP text',self.vital_modes['hp'],DISPLAY_MODES),('MP text',self.vital_modes['mp'],DISPLAY_MODES)]:
            ttk.Label(vital_row,text=label).pack(side='left',padx=4)
            cb=ttk.Combobox(vital_row,textvariable=var,values=options,state='readonly',width=10)
            cb.pack(side='left');cb.bind('<<ComboboxSelected>>',self.apply_hud_config)
        globe_row=ttk.Frame(parent);globe_row.pack(fill='x',pady=4)
        for kind in VITALS:
            ttk.Button(globe_row,text='Move '+kind.upper()+' globe',command=lambda k=kind:self.place_globe(k)).pack(side='left',padx=3)
            ttk.Button(globe_row,text='Resize '+kind.upper(),command=lambda k=kind:self.resize_globe(k)).pack(side='left',padx=3)
        for label,var,options in [('Font',self.hud_size,('compact','standard','large')),('Default rows',self.hud_rows,ROW_OPTIONS)]:
            ttk.Label(row,text=label).pack(side='left',padx=4)
            cb=ttk.Combobox(row,textvariable=var,values=options,state='readonly',width=18 if var is self.hud_rows else 10);cb.pack(side='left');cb.bind('<<ComboboxSelected>>',self.apply_hud_config)
        presets=ttk.Frame(parent);presets.pack(fill='x',pady=3)
        for name in PRESETS:ttk.Button(presets,text=name,command=lambda n=name:self.hud_preset(n),style='Compact.TButton').pack(side='left',padx=3)
        self.hud_order=list(self.hud_config['order']);self.hud_vars={k:tk.BooleanVar(value=k in self.hud_config['enabled']) for k in WIDGETS}
        self.hud_list=ttk.Frame(parent);self.hud_list.pack(fill='x')
        self.draw_hud_list()
        row=ttk.Frame(parent);row.pack(fill='x',pady=4)
        self.hud_controls={k:tk.BooleanVar(value=self.hud_config[k]) for k in ('pause','reset')}
        for k,v in self.hud_controls.items():ttk.Checkbutton(row,text='Show '+k,variable=v,command=self.apply_hud_config).pack(side='left',padx=4)
        ttk.Button(row,text='Restore defaults',command=self.hud_defaults).pack(side='right')
        ttk.Label(parent,text='Widget order • drag the handles or use arrows to reorder',style='Muted.TLabel').pack(anchor='w')
        self.hud_preview= tk.Canvas(parent,height=110,bg='#454f35',highlightthickness=0);self.hud_preview.pack(fill='x',pady=4)
        self.hud_preview.bind('<Configure>',lambda e:self.preview_hud())
        self.preview_hud()
    def draw_hud_list(self):
        for child in self.hud_list.winfo_children():child.destroy()
        self.hud_order_rows=[]
        for i,k in enumerate(self.hud_order):
            r=ttk.Frame(self.hud_list);r.grid(row=i%4,column=i//4,sticky='ew',padx=5);self.hud_order_rows.append(r)
            grip=ttk.Label(r,text='☷',cursor='fleur');grip.pack(side='left',padx=3)
            grip.bind('<ButtonPress-1>',lambda e,j=i:setattr(self,'hud_drag_index',j))
            grip.bind('<ButtonRelease-1>',self.drop_widget)
            ttk.Checkbutton(r,text=WIDGETS[k][0],variable=self.hud_vars[k],command=self.apply_hud_config,width=24).pack(side='left')
            ttk.Button(r,text='↑',width=2,command=lambda j=i:self.move_widget(j,-1)).pack(side='left')
            ttk.Button(r,text='↓',width=2,command=lambda j=i:self.move_widget(j,1)).pack(side='left')
    def drop_widget(self,event):
        i=getattr(self,'hud_drag_index',None);self.hud_drag_index=None
        if i is None:return
        for j,row in enumerate(self.hud_order_rows):
            x,y=row.winfo_rootx(),row.winfo_rooty()
            if x<=event.x_root<x+row.winfo_width() and y<=event.y_root<y+row.winfo_height():
                if i!=j:self.hud_order.insert(j,self.hud_order.pop(i));self.draw_hud_list();self.apply_hud_config()
                break
    def move_widget(self,i,d):
        j=i+d
        if 0<=j<len(self.hud_order):
            self.hud_order[i],self.hud_order[j]=self.hud_order[j],self.hud_order[i];self.draw_hud_list();self.apply_hud_config()
    def hud_preset(self,name):
        self.hud_order=PRESETS[name]+[k for k in WIDGETS if k not in PRESETS[name]]
        self.draw_hud_list()
        for k,v in self.hud_vars.items():
            if k not in VITALS:v.set(k in PRESETS[name])
        self.apply_hud_config()
    def hud_defaults(self):
        self.hud_order=list(WIDGETS);self.hud_size.set('compact');self.hud_rows.set(ROW_OPTIONS[0])
        self.hud_enabled.set(True)
        for k,v in self.hud_show.items():v.set(k!='show_vitals')
        for k in VITALS:self.hud_vars[k].set(False)
        self.vital_style.set('Numbers');self.globe_sizes={k:120 for k in VITALS}
        for v in self.vital_modes.values():v.set('Both')
        for v in self.hud_panel_rows.values():v.set('Shared default')
        for v in self.hud_controls.values():v.set(True)
        self.draw_hud_list();self.hud_preset('Classic');self.reset_hud_opacity()
        self.hud_net_adena_var.set(False);self.change_hud_net_adena()
    def apply_hud_config(self,*_):
        show=getattr(self,'hud_show',{}).get('show_vitals')
        if show is not None:
            old=getattr(self,'hud_config',{})
            old_visible=old.get('show_vitals',False)
            old_enabled=set(old.get('enabled',[]))
            selected={k for k in VITALS if self.hud_vars[k].get()}
            if show.get() and not old_visible and not selected:
                for k in VITALS:self.hud_vars[k].set(True)
            elif not show.get() and not old_visible and selected-set(old_enabled):show.set(True)
        self.hud_config=clean_hud(dict(globe_sizes=getattr(self,'globe_sizes',{}),vital_style=self.vital_style.get() if hasattr(self,'vital_style') else 'Numbers',vital_modes={k:v.get() for k,v in getattr(self,'vital_modes',{}).items()},panel_rows={k:v.get() for k,v in getattr(self,'hud_panel_rows',{}).items()},**{k:v.get() for k,v in getattr(self,'hud_show',{}).items()},order=self.hud_order,enabled=[k for k,v in self.hud_vars.items() if v.get()],size=self.hud_size.get(),visible=self.hud_enabled.get(),**row_settings(self.hud_rows.get()),**{k:v.get() for k,v in self.hud_controls.items()}))
        try:save_hud(self.hud_config)
        except OSError as e:self.status.set('HUD preferences not saved: '+str(e))
        if self.hud:self.hud.configure_layout(self.hud_config)
        self.preview_hud()
    def preview_hud(self):
        if not hasattr(self,'hud_preview'):return
        cv=self.hud_preview;cv.delete('all');c=self.hud_config
        self.hud_preview_images=[]
        if not c['visible']:
            cv.configure(height=32);cv.create_text(10,16,text='HUD hidden',anchor='w',fill='white');return
        panels=[hud_geometry(main_config(c),'MAIN HUD',main_controls=True)]
        if c['show_xp']:panels.append(hud_geometry(panel_config(c,'progression'),'XP / SP'))
        if c['show_loot']:panels.append(hud_geometry(panel_config(c,'loot'),'ADENA / LOOT',select_loot=True))
        if c['show_vitals']:
            if c['vital_style']=='Globes':panels.extend(hud_geometry(c,k.upper()+' GLOBE') for k in VITALS if k in c['enabled'])
            else:panels.append(hud_geometry(panel_config(c,'vitals'),'HP / MP'))
        scale=min(1,max(1,cv.winfo_width()-8)/max(g['width'] for g in panels)) if cv.winfo_width()>10 else 1
        height=round(sum(g['height']+6 for g in panels)*scale)+6
        if int(cv.cget('height'))!=height:cv.configure(height=height)
        sample={'ad':'12,500','xp':'35,000','kills':'120','eta':'3h 48m','level':'19','progress':'16.91%','loot':'4,500','cost':'3,200','sp':'2,500','spnext':'8,400','killsnext':'~367','hp':'449/505','mp':'58/187'}
        sample.update({k:display_value(p[0]/p[1],p,c['vital_modes'][k]) for k,p in (('hp',(449,505)),('mp',(58,187)))})
        def blend(colour):
            foreground=tuple(int(colour[i:i+2],16) for i in (1,3,5));background=(69,79,53);a=self.hud_opacity/100
            return '#%02x%02x%02x'%tuple(round(a*f+(1-a)*b) for f,b in zip(foreground,background))
        y0=3
        for g in panels:
            def rect(l,t,r,b,fill):cv.create_rectangle((l+3)*scale,(t+y0)*scale,(r+3)*scale,(b+y0)*scale,fill=blend(fill),outline='')
            def text(x,y,value,colour='#FFFFFF',size=None,anchor='nw',bold=False):
                cv.create_text((x+3)*scale,(y+y0)*scale,text=value,anchor=anchor,font=('Segoe UI',-max(7,round((size or g['small'])*scale)), 'bold' if bold else 'normal'),fill=blend(colour))
            if g.get('standalone_globe'):
                k=g['cells'][0][0];d=g['orb_diameter']
                im=render_globe(k,d,449/505 if k=='hp' else 58/187,sample[k]).copy()
                if self.hud_opacity!=100:im.putalpha(im.getchannel('A').point(lambda a:round(a*self.hud_opacity/100)))
                if scale!=1:im=im.resize((max(1,round(d*scale)),)*2,Image.Resampling.LANCZOS)
                photo=ImageTk.PhotoImage(im)
                self.hud_preview_images.append(photo)
                cv.create_image(3*scale,y0*scale,image=photo,anchor='nw')
                y0+=g['height']+6;continue
            rect(0,0,g['width'],g['height'],'#111419')
            if g['title']:text(8,4,g['title'],'#A0A5B0')
            if g.get('toolbar'):rect(4,g['toolbar']-1,g['width']-4,g['toolbar'],'#30291F')
            text(g['width']-33,12,'▣',anchor='center');text(g['width']-11,12,'⚙',anchor='center')
            for k,x,y,w,rh in g['cells']:
                if k in VITALS and g.get('orb_diameter'):
                    d=g['orb_diameter'];left=x+(w-d)//2
                    for l,t,r,b,col in globe_rectangles(k,d,449/505 if k=='hp' else 58/187):
                        rect(left+l,y+t,left+r,y+b,'#%02x%02x%02x'%col)
                    text(x+w//2,y+d+11,WIDGETS[k][1],'#A0A5B0',anchor='center')
                    text(x+w//2,y+d+30,sample[k],'#%02x%02x%02x'%WIDGETS[k][2],anchor='center')
                    continue
                text(x,y+3,'NET ADENA/H' if k=='ad' and self.hud_net_adena else WIDGETS[k][1],'#A0A5B0')
                text(x,y+21,'9,300' if k=='ad' and self.hud_net_adena else sample.get(k,'—'),'#%02x%02x%02x'%WIDGETS[k][2],g['large'],bold=True)
            for k,(l,t,r,b) in g['toggles'].items():
                rect(l,t,r,b,'#30291F');enabled=c['show_xp' if k=='progression' else 'show_loot']
                text(l+5,(t+b)//2,('[x] ' if enabled else '[ ] ')+('Show XP/SP' if k=='progression' else 'Show Adena/Loot'),anchor='w')
            if g['select_loot']:
                l,t,r,b=g['select_loot'];rect(l,t,r,b,'#30291F');text(l+5,(t+b)//2,'Select loot table…',anchor='w')
            if g['footer']:
                if g['status']:text(8,g['height']-14,'SESSION ACTIVE','#86E0B7',anchor='w')
                for k in ('pause','reset'):
                    if g[k]:
                        l,t,r,b=g[k];rect(l,t,r,b,'#30291F');text((l+r)//2,(t+b)//2,k.title(),anchor='center')
            y0+=g['height']+6
    def select_text_size(self,*_):
        size=self.text_size.get()
        self.pitch_entry.configure(state='normal')
        if size in TEXT_SIZES:self.pitch.set(str(TEXT_SIZES[size]))
        self.pitch_entry.configure(state='normal' if size=='Manual' else 'readonly')

    def choose_chat_colour(self,key):
        current=self.colour_vars[key].get()
        try:_,colour=colorchooser.askcolor(color=current,parent=self.root)
        except tk.TclError:_,colour=colorchooser.askcolor(parent=self.root)
        if colour:
            self.colour_vars[key].set(colour.upper());self.colour_swatches[key].configure(bg=colour)

    def set_chat_palette(self,colours):
        for key,value in colours.items():
            self.colour_vars[key].set(value);self.colour_swatches[key].configure(bg=value)

    def change_tahoma(self):
        try:set_tahoma_active(bool(self.tahoma_var.get()))
        except OSError as e:
            self.tahoma_var.set(tahoma_active());messagebox.showwarning('Tahoma recognition',str(e),parent=self.root)
    def change_numeric_templates(self):
        try:save_numeric_templates(bool(self.numeric_templates_var.get()))
        except OSError as e:messagebox.showwarning('Numeric recognition',str(e),parent=self.root)
    def apply_chat_style(self):
        if self.running or self.pending or getattr(self,'selecting',False):
            messagebox.showwarning('Chat settings','Stop tracking before applying chat settings.',parent=self.root);return False
        try:
            style=validate_style(dict(colours={k:v.get() for k,v in self.colour_vars.items()},size=self.text_size.get(),pitch=int(self.pitch.get())))
            if self.region and self.region['height']//style['pitch']<3:raise ValueError('Select a chat area at least three lines high.')
            self.chat_style=save_style(style)
            self.pitch.set(str(style['pitch']))
            self.set_chat_palette(style['colours'])
            if self.target and self.region:self.persist()
            self.status.set('Chat settings saved. Rebind the chat region if changing font size shifted the text.')
            return True
        except (ValueError,OSError) as e:
            messagebox.showwarning('Chat settings',str(e),parent=self.root);return False

    def change_backup_retention(self,*_):
        try:save_backup_retention({'1 previous version':1,'2 previous versions':2,'Keep all':0}[self.backup_retention_var.get()])
        except OSError as e:messagebox.showwarning('Backups',f'Could not save retention setting: {e}',parent=self.root)
    def change_update_channel(self,*_):
        previous=load_update_channel();selected=self.update_channel_var.get().lower()
        if selected==previous:return
        if self.update_busy or selected not in ('stable','experimental'):
            self.update_channel_var.set(previous.title());return
        if selected=='experimental' and not messagebox.askyesno('Experimental updates','Opt into experimental builds? Recognition may be inaccurate or features unstable. You can return to Stable at any time. No data is uploaded automatically.',parent=self.root):
            self.update_channel_var.set(previous.title());return
        try:save_update_channel(selected)
        except OSError as e:
            self.update_channel_var.set(previous.title());messagebox.showwarning('Updates',str(e),parent=self.root);return
        self.status.set('Update channel: '+selected.title()+'. Return to Dashboard to install available builds.')
        self.updates.channel_changed()
    def change_update_policy(self):
        value=bool(self.auto_update_var.get())
        self.auto_update=value
        try:save_auto_update(value)
        except OSError as e:messagebox.showwarning('Settings',f'Changed for this run, but could not save: {e}',parent=self.root)
    def change_hud_opacity(self,value):
        percent=max(HUD_OPACITY_MIN,min(HUD_OPACITY_MAX,round(float(value))))
        if percent==self.hud_opacity:return
        try:
            if self.hud:self.hud.set_opacity(percent)
        except RuntimeError as e:
            self.hud_opacity_var.set(self.hud_opacity)
            self.status.set(str(e));return
        self.hud_opacity=percent;self.hud_opacity_label.set(f'{percent}%');self.preview_hud()
        # Avoid rewriting preferences for every mouse motion while dragging.
        if self.hud_opacity_save_job is not None:self.root.after_cancel(self.hud_opacity_save_job)
        self.hud_opacity_save_job=self.root.after(250,self.flush_hud_opacity)
    def reset_hud_opacity(self):
        self.hud_opacity_var.set(HUD_OPACITY_DEFAULT)
        self.change_hud_opacity(HUD_OPACITY_DEFAULT)
    def flush_hud_opacity(self):
        if self.hud_opacity_save_job is not None:
            self.root.after_cancel(self.hud_opacity_save_job);self.hud_opacity_save_job=None
        try:save_hud_opacity(self.hud_opacity)
        except OSError as e:self.status.set(f'HUD opacity changed, but could not save: {e}')
    def change_hud_net_adena(self):
        self.hud_net_adena=bool(self.hud_net_adena_var.get());self.preview_hud()
        try:save_hud_net_adena(self.hud_net_adena)
        except OSError as e:self.status.set(f'HUD Adena display changed, but could not save: {e}')
    def change_focus_policy(self):
        value=bool(self.focus_pause_var.get())
        self.pause_on_blur=value;self.pause_gate.set_focus_policy(value)
        try:save_focus_pause(value)
        except OSError as e:messagebox.showwarning('Settings',f'Changed for this run, but could not save: {e}',parent=self.root)
    def toggle_appearance(self):
        mode='dark' if self.dark_mode.get() else 'light'
        theme=self.desktop_theme.get().lower()
        self.appearance.apply(mode,theme)
        try:save_appearance(mode,theme)
        except OSError as e:messagebox.showwarning('Appearance',f'Theme changed, but preference could not be saved: {e}',parent=self.root)
    @staticmethod
    def party_label(prefix,members):
        return f'{prefix}: {len(members)+1}/12 members' if members else f'{prefix}: solo / no estimates'
    def setup_party(self):
        if getattr(self,'update_busy',False):return
        self.navigate('party')
    def apply_party_members(self,members):
        if self.update_busy or (self.pending and not self.running):
            raise RuntimeError('Wait for the update or finishing OCR to complete.')
        members=roster(','.join(members))
        remember_party(members)
        self.next_party_members=list(members)
        if self.running:
            # Serialize the boundary with capture's queue timestamp.
            with self.pause_gate.lock:
                if members!=self.party_members:
                    self.party_periods.append(dict(at=datetime.now().isoformat(timespec='microseconds'),seconds=self.active_seconds,members=list(members)))
                    self.party_members=list(members)
            self.party_cache=None
            self.record_monster_context()
            self.party_status.set(self.party_label('Session party',members))
            self.refresh_totals();self.save_session(quiet=True)
        else:self.party_status.set(self.party_label('Next session',members))
    def session_statistics(self,periods=None):
        if not hasattr(self,'live_statistics'):self.live_statistics=LiveStatistics()
        if periods is None:periods=live_periods(self)
        self.live_statistics.update(self.events,getattr(self,'session_prices',{}),
                                    getattr(self,'session_loot_prices',{}),periods)
        return self.live_statistics
    def current_party_report(self):
        periods=live_periods(self)
        key=(int(self.active_seconds),id(self.events),len(self.events),
             tuple((p['at'],p['seconds'],tuple(p['members'])) for p in periods))
        cached=getattr(self,'party_cache',None)
        if cached is None or cached[0]!=key:
            data=self.session_statistics(periods).party_report(periods,self.active_seconds)
            self.party_cache=(key,data)
        return self.party_cache[1]

    def persist(self):
        if not self.target or not self.region: return
        data=dict(schema=1,title=self.target.title,window_class=self.target.window_class,width=self.target.width,height=self.target.height,pitch=int(self.pitch.get()),region=dict(self.region))
        if self.hud and self.hud.preferred is not None:data['hud_position']=list(self.hud.preferred)
        settings.save(data); self.saved=data
    def queue_hud_pause(self):
        # Native WndProc can be dispatched from inside Tcl/Tk. Never call Tk,
        # take the capture lock or change session state in that callback.
        self.inbox.put(('hud_pause',self.run_id))
    def queue_hud_reset(self):
        # Native callback only enqueues a run-tagged request.
        self.inbox.put(('hud_reset',self.run_id))
    def queue_hud_settings(self):
        # Native HUD callbacks only enqueue. Tk menus are opened on the UI thread.
        self.inbox.put(('hud_settings',self.run_id))
    def queue_panel_settings(self,panel):
        self.inbox.put(('panel_settings',(self.run_id,panel)))
    def queue_panel_toggle(self,panel):
        self.inbox.put(('panel_toggle',(self.run_id,panel)))
    def toggle_tracker_panel(self,panel):
        key={'progression':'show_xp','loot':'show_loot','vitals':'show_vitals'}.get(panel)
        if key is None or not self.running:return
        var=self.hud_show[key];var.set(not var.get());self.apply_hud_config()
    def show_hud_settings(self,panel='main'):
        if not self.running or getattr(self,'selecting',False) or getattr(self,'closing',False) or getattr(self,'update_busy',False):return
        if panel not in ('main','progression','loot','vitals'):return
        menus=getattr(self,'hud_menus',None)
        if menus is None:menus=self.hud_menus={}
        menu=menus.get(panel)
        if menu is None:
            menu=menus[panel]=tk.Menu(self.root,tearoff=False)
            if panel=='main':
                menu.add_command(label='View / edit bound areas…',command=lambda:self.select('chat',direct=True))
                menu.add_checkbutton(label='Show XP/SP',variable=self.hud_show['show_xp'],command=self.apply_hud_config)
                menu.add_checkbutton(label='Show Adena/Loot',variable=self.hud_show['show_loot'],command=self.apply_hud_config)
                menu.add_checkbutton(label='Show HP/MP',variable=self.hud_show['show_vitals'],command=self.apply_hud_config)
                menu.add_command(label='HP/MP and globe settings…',command=lambda:self.show_hud_settings('vitals'))
                menu.add_separator()
                menu.add_checkbutton(label='Pause when Lineage 2 loses focus',variable=self.focus_pause_var,command=self.change_focus_policy)
                font=tk.Menu(menu,tearoff=False)
                for size in ('compact','standard','large'):font.add_radiobutton(label=size.title(),variable=self.hud_size,value=size,command=self.apply_hud_config)
                menu.add_cascade(label='HUD font size',menu=font)
                opacity=tk.Menu(menu,tearoff=False)
                for value in (40,60,80,92,100):
                    opacity.add_radiobutton(label=f'{value}%',variable=self.hud_opacity_var,value=value,command=lambda:self.change_hud_opacity(self.hud_opacity_var.get()))
                menu.add_cascade(label='HUD opacity',menu=opacity)
                for k,v in self.hud_controls.items():menu.add_checkbutton(label='Show '+k,variable=v,command=self.apply_hud_config)
                menu.add_separator()
                menu.add_command(label='Stop session',command=self.stop)
                menu.add_command(label='HUD settings…',command=self.open_hud_settings)
            else:
                if panel=='progression':
                    menu.add_command(label='Set level / XP %…',command=self.open_quick_player_progress)
                    menu.add_command(label='Use automatic level / XP OCR',command=self.enable_player_ocr)
                    menu.add_command(label='Bind player frame…',command=lambda:self.select('frame',direct=True))
                    menu.add_command(label='Bind level digits…',command=lambda:self.select('level',direct=True))
                    menu.add_command(label='Bind XP percentage…',command=lambda:self.select('percent',direct=True))
                elif panel=='vitals':
                    menu.add_command(label='Bind player frame…',command=lambda:self.select('frame',direct=True))
                    style=tk.Menu(menu,tearoff=False)
                    for choice in ('Numbers','Globes'):
                        style.add_radiobutton(label=choice,variable=self.vital_style,value=choice,command=self.apply_hud_config)
                    menu.add_cascade(label='Display style',menu=style)
                    for k in VITALS:
                        mode=tk.Menu(menu,tearoff=False)
                        for choice in DISPLAY_MODES:
                            mode.add_radiobutton(label=choice,variable=self.vital_modes[k],value=choice,command=self.apply_hud_config)
                        menu.add_cascade(label=k.upper()+' text',menu=mode)
                        menu.add_command(label='Move '+k.upper()+' globe…',command=lambda k=k:self.place_globe(k))
                        menu.add_command(label='Resize '+k.upper()+' globe…',command=lambda k=k:self.resize_globe(k))
                else:
                    menu.add_command(label='Monster Library…',command=self.open_monster_library)
                    menu.add_command(label='Review monster kills…',command=self.open_monster_reviews)
                    menu.add_command(label='Select loot table…',command=lambda:self.capture_drop_window(direct=True))
                    menu.add_checkbutton(label='Net Adena/hr',variable=self.hud_net_adena_var,command=self.change_hud_net_adena)
                menu.add_separator()
                widgets=tk.Menu(menu,tearoff=False)
                keys={'progression':PROGRESSION,'loot':LOOT,'vitals':VITALS}[panel]
                for k in keys:
                    widgets.add_checkbutton(label=WIDGETS[k][0],variable=self.hud_vars[k],command=self.apply_hud_config)
                menu.add_cascade(label='Visible widgets',menu=widgets)
                rows=tk.Menu(menu,tearoff=False)
                for choice in ('Shared default',*ROW_OPTIONS[:2],*tuple(str(i) for i in range(1,len(keys)+1))):
                    rows.add_radiobutton(label=choice,variable=self.hud_panel_rows[panel],value=choice,command=self.apply_hud_config)
                menu.add_cascade(label='Widgets per row',menu=rows)
                menu.add_command(label='Hide this tracker',command=lambda:self.toggle_tracker_panel(panel))
        x,y=self.root.winfo_pointerxy()
        try:menu.tk_popup(x,y)
        finally:menu.grab_release()
    def place_globe(self,kind):
        globe=getattr(self.hud,'globes',{}).get(kind) if self.hud else None
        if not globe or not self.running or not self.hud_enabled.get() or not self.hud_config['show_vitals'] or self.hud_config['vital_style']!='Globes' or kind not in self.hud_config['enabled']:
            messagebox.showinfo('Move globe','Start tracking and enable the selected globe first.',parent=self.root);return
        if globe.editing:
            globe.end_move(save=False);self.status.set('Globe move cancelled.');return
        self.hud.cancel_placement();globe.begin_move()
        self.status.set(kind.upper()+' globe unlocked — drag the bar above it, then click the padlock to save.')
    def resize_globe(self,kind):
        value=simpledialog.askinteger('Resize '+kind.upper()+' globe','Diameter in pixels (80–240):',initialvalue=self.globe_sizes[kind],minvalue=80,maxvalue=240,parent=self.root)
        if value is not None:
            self.globe_sizes[kind]=value;self.apply_hud_config()
    def open_quick_player_progress(self):
        if not self.running or getattr(self,'selecting',False) or getattr(self,'update_busy',False) or getattr(self,'closing',False):return
        self.player.open_quick_manual()
    def enable_player_ocr(self):
        if not self.running or getattr(self,'selecting',False) or getattr(self,'update_busy',False) or getattr(self,'closing',False):return
        if len(self.player.protected())!=2:
            messagebox.showinfo('Player status','Bind both level and XP percentage regions first.',parent=self.root);return
        self.player.enable_auto()
    def open_hud_settings(self):
        if getattr(self,'selecting',False) or getattr(self,'update_busy',False):return
        self.root.deiconify();self.root.lift();self.navigate('settings')
        self.settings_tabs.select(self.settings_scroll['HUD'])
    def queue_loot_hud_move(self,position):
        self.inbox.put(('loot_hud_move',position))
    def monster_level(self):
        p=getattr(self,'player',None)
        if p is None:return None
        if p.config['mode']=='auto' and (p.progress.seen is None or time.monotonic()-p.progress.seen>max(15,p.config['interval']*4) or p.progress.candidate is not None):return None
        return p.progress.level
    def record_monster_context(self,initial=False):
        if not hasattr(self,'monster_library') or not (self.running or initial):return
        ctx=monsters.context(self.monster_library,self.monster_level(),not self.party_members)
        # Store only state changes. Use capture timestamps for delayed OCR.
        if not self.monster_contexts or self.monster_contexts[-1]['context']!=ctx:
            self.monster_contexts.append(dict(at='' if initial else datetime.now().isoformat(timespec='microseconds'),context=ctx))
    def set_monster_library(self,lib):
        monsters.save(lib);self.monster_library=lib
        if self.running:
            self.monster_tracking=True;self.record_monster_context();self.save_session(quiet=True)
        self.update_drop_targets()
        if getattr(self,'monster_window',None):self.monster_window.refresh()
    def save_monster_profile(self,p):
        from copy import deepcopy
        lib=deepcopy(self.monster_library);key=p['id']
        first=not lib['profiles']
        lib['profiles'][key]=p
        if key not in lib['active']:lib['active'].append(key)
        if first:lib['default']=key
        self.set_monster_library(lib)
    def open_monster_library(self):
        if getattr(self,'selecting',False) or getattr(self,'update_busy',False):return
        self.root.deiconify();self.root.lift();self.navigate('monsters')
    def open_monster_reviews(self):
        if getattr(self,'update_busy',False) or not self.session_id:return
        self.root.deiconify();self.root.lift();self.navigate('kill_review')
        self.build_monster_reviews()
    def build_monster_reviews(self):
        page=self.pages['kill_review'];old=getattr(self,'kill_review_window',None)
        if not self.session_id:
            for child in page.winfo_children():child.destroy()
            self.kill_review_window=None
            ttk.Label(page,text='No session selected.',style='Muted.TLabel').pack(anchor='w')
            ttk.Button(page,text='Back to reviews',command=self.open_reviews).pack(anchor='w',pady=5)
            return
        if old and old.session==self.session_id:
            old.refresh();return
        for child in page.winfo_children():child.destroy()
        self.kill_review_window=KillReviewWindow(self,page)
    def edit_monster(self,key):
        old=getattr(self,'drop_editor',None)
        if old and old.win.winfo_exists():old.win.destroy()
        self.drop_edit_profile=self.monster_library['profiles'][key]
        self.open_drop_editor()
    def open_drop_editor(self,image=None):
        if getattr(self,'selecting',False) or getattr(self,'update_busy',False):return
        existing=getattr(self,'drop_editor',None)
        if existing and existing.win.winfo_exists():existing.win.lift();return
        self.drop_editor=DropEditor(self,image)
        self.drop_edit_profile=None
    def queue_select_loot(self):
        # Native HUD click only queues an action; Tk handles the screenshot flow.
        self.inbox.put(('select_loot',self.run_id))
    def capture_drop_window(self,direct=False):
        if getattr(self,'selecting',False) or getattr(self,'closing',False) or getattr(self,'update_busy',False) or (self.pending and not self.running):return
        if not direct and not messagebox.askokcancel('Select loot table','Open the monster Drop tab and focus the game within five seconds. Select the whole table in the screenshot. Tracking pauses for capture; resume after importing. Existing monsters stay saved; importing another monster adds it to the library.',parent=self.root):return
        existing=getattr(self,'drop_editor',None)
        if existing and existing.win.winfo_exists():existing.win.destroy()
        if self.running and not self.pause_gate.snapshot()[0]:self.toggle_pause()
        self.selecting=True
        if self.hud:self.hud.cancel_placement();self.hud.hide()
        self.root.withdraw();self.root.after(150 if direct else 5000,lambda:self.take_drop_screenshot(direct))
    def take_drop_screenshot(self,direct=False):
        def finish(image=None):
            self.selecting=False;self.root.deiconify()
            if image is not None:
                self.drop_edit_profile=None;self.open_drop_editor(image)
        try:
            api=Windows();target=self.selection_target(api,direct)
            if self.target and (target.title,target.window_class)!=(self.target.title,self.target.window_class):raise RuntimeError('Focus the calibrated Lineage 2 client.')
            if not self.target and not messagebox.askyesno('Confirm game window',f'Capture {target.title!r}? Confirm only for Lineage 2.',parent=self.root):finish();return
            with mss.mss() as screen:
                full=dict(left=0,top=0,width=target.width,height=target.height)
                rect,reason=capture_region(api,target,full,screen.monitors[0],pause_on_blur=not direct)
                if not rect:raise RuntimeError(reason)
                shot=Image.frombytes('RGB',(rect['width'],rect['height']),screen.grab(rect).rgb)
                if capture_region(api,target,full,screen.monitors[0],pause_on_blur=not direct)[0]!=rect:raise RuntimeError('Game moved during capture.')
            try:OverlayCropWindow(self.root,shot,finish,finish,rect)
            except Exception as e:
                diagnostic('Loot selection overlay fallback: %s',e)
                CropWindow(self.root,shot,finish,finish)
        except Exception as e:
            self.selecting=False;self.root.deiconify()
            if direct:self.capture_drop_window()
            else:messagebox.showerror('Monster window',str(e),parent=self.root);self.open_drop_editor()
    def update_drop_targets(self):
        if not hasattr(self,'drop_config'):return
        if not hasattr(self,'monster_library'):return
        if self.monster_counts_cache is None:self.monster_counts_cache=monsters.counts(self.events,self.monster_kills)
        counts_by_monster,monster_names,unknown=self.monster_counts_cache
        if hasattr(self,'current_farm'):
            default=self.monster_library.get('default');p=self.monster_library['profiles'].get(default)
            farm_name=p['drop']['monster'] if p else 'No default monster selected'
            if self.current_farm.get()!=farm_name:self.current_farm.set(farm_name)
            farm_text=f'{counts_by_monster[default]:,} identified kills · Default' if p else 'Choose a monster in your library'
            if self.farm_kills.get()!=farm_text:self.farm_kills.set(farm_text)
        rows=monsters.forecasts(self.monster_library,counts_by_monster,self.active_seconds)
        if hasattr(self,'overview_drops'):
            for i,(name,wait) in enumerate(self.overview_drops):
                drop_name,drop_wait=rows[i] if i<len(rows) else ('No targets selected' if i==0 else '','')
                if name.get()!=drop_name:name.set(drop_name)
                if wait.get()!=drop_wait:wait.set(drop_wait)
        if isinstance(self.hud,HudPair):self.hud.set_targets('Monster targets',rows[:12])
        if hasattr(self,'drop_summary'):
            rates=' • '.join(f"{monster_names[k]}: {v:,} killed ({v*3600/max(1,self.active_seconds):,.0f}/h)" for k,v in counts_by_monster.items())
            summary=f'Monster kills: {rates or "none identified"} | Unidentified: {unknown:,}' + ('\nDesired drops (average waits): '+' • '.join(name+': '+value for name,value in rows) if rows else '')+('\nHUD shows first 12 targets; all listed here.' if len(rows)>12 else '')
            if self.drop_summary.get()!=summary:self.drop_summary.set(summary)
    def queue_hud_move(self,position):
        self.inbox.put(('hud_move',position))
    def save_hud_position(self,position):
        if not self.saved:return
        try:
            data=dict(self.saved,hud_position=list(position)); settings.save(data); self.saved=data
        except Exception as e:self.append(f'WARNING: HUD position could not be saved: {e}')
    def pitch_changed(self,*_):
        if self.running or self.pending or not self.saved: return
        try:
            data=dict(self.saved,pitch=int(self.pitch.get())); settings.save(data); self.saved=data
        except (ValueError, OSError): pass
    def select(self,kind='chat',direct=False):
        if getattr(self,'update_busy',False) or self.selecting or self.closing:return
        if self.pending and not self.running:
            messagebox.showinfo('Bound areas','Wait for the current session to finish processing.');return
        if not direct and not messagebox.askokcancel('Bound areas','Focus Lineage 2 within five seconds. A selection overlay will appear over the game. Tracking stays paused until you resume.'):return
        if self.running and not self.pause_gate.snapshot()[0]:self.toggle_pause()
        self.selection_direct=direct
        self.selecting=True
        if self.hud:self.hud.cancel_placement();self.hud.hide()
        self.player.generation+=1
        self.root.withdraw();self.root.after(150 if direct else 5000,lambda:self.selector(kind,direct))
    def selection_target(self,api,direct=False):
        # The HUD menu may briefly take focus. Only reuse the exact saved
        # client identity, and only capture if its entire client is unobscured.
        if direct and self.target and api.usable(self.target.hwnd) and api.pid(self.target.hwnd)==self.target.pid:
            if api.foreground()==self.target.hwnd:return api.bind_foreground()
            return self.target
        return api.bind_foreground()
    def selector(self,kind='chat',direct=False):
        try:
            api=Windows();target=self.selection_target(api,direct)
            previous=self.target
            if self.running and previous and (target.title,target.window_class)!=(previous.title,previous.window_class):
                raise RuntimeError('Focus the same Lineage 2 client type used by this session.')
            with mss.mss() as screen:
                full=dict(left=0,top=0,width=target.width,height=target.height)
                rect,reason=capture_region(api,target,full,screen.monitors[0],pause_on_blur=not direct)
                if not rect:raise RuntimeError(reason)
                shot=Image.frombytes('RGB',(rect['width'],rect['height']),screen.grab(rect).rgb)
                if capture_region(api,target,full,screen.monitors[0],pause_on_blur=not direct)[0]!=rect:raise RuntimeError('Game moved during capture. Try again.')
            if not previous or (target.hwnd,target.pid)!=(previous.hwnd,previous.pid):
                if not messagebox.askyesno('Confirm game window',f'Use {target.title!r}? Confirm only if this is your Lineage 2 game.',parent=self.root):
                    self.finish_region_editor(False);return
            regions=draft_regions(target,previous,self.region,self.player.config)
            def commit(t,r):
                self.apply_bound_regions(t,r)
                self.player.preview_regions(shot)
            try:OverlayRegionEditor(self,target,shot,regions,kind,commit,self.finish_region_editor,rect)
            except Exception as e:
                diagnostic('Selection overlay fallback: %s',e)
                RegionEditor(self,target,shot,regions,kind,commit,self.finish_region_editor)
        except Exception as e:
            self.finish_region_editor(False)
            if direct:self.select(kind)
            else:messagebox.showerror('Capture',str(e),parent=self.root)
    def apply_bound_regions(self,target,regions):
        if self.running and not self.pause_gate.snapshot()[0]:raise RuntimeError('Pause the session first.')
        if self.pending and not self.running:raise RuntimeError('Wait for the finishing session.')
        pitch=self.session_pitch if self.running else int(self.pitch.get())
        player=self.player;old=player.config
        data,status=calibration_data(target,regions,pitch,old,self.hud.preferred if self.hud else None)
        # Persist both calibration records before replacing the live binding.
        # Restore the original status preferences if the chat write fails.
        save_status(status)
        try:settings.save(data)
        except Exception:
            save_status(old);raise
        if self.running:self.pause_gate.replace_binding(target,data['region'])
        self.target=target;self.region=dict(data['region']);self.saved=data
        changed=status!=old
        player.config=status;player.generation+=1;player.next_read=0
        player.calibration_preview={};player.last_binding=binding_for(target);player.last_status_attempt=None
        if changed and status['mode']=='auto':player.progress.clear()
        if hasattr(player,'regions'):player.region_labels()
        self.capture_state='WAITING FOR CHAT'
        if self.running:self.append('SESSION: Bound areas updated while paused; chat will establish a fresh baseline.')
        self.status.set('Bound areas saved. Resume when ready.' if self.running else 'Bound areas saved. Ready to start.')
    def finish_region_editor(self,resume):
        self.selecting=False
        if getattr(self,'selection_direct',False):self.root.iconify()
        else:self.root.deiconify()
        self.selection_direct=False
        if resume and self.running and self.pause_gate.snapshot()[0]:self.toggle_pause()
    def start(self,rollover=None):
        if getattr(self,'update_busy',False):return
        lock=getattr(self,'archive_backup_lock',None)
        if lock is not None and lock.locked():
            messagebox.showinfo('History backup','A history backup is in progress. Start tracking after it finishes.',parent=self.root);return
        if self.running or self.pending or self.closing or getattr(self,'selecting',False):return
        if rollover is None and hasattr(self,'colour_vars') and not self.apply_chat_style():return
        if self.saved and (not self.target or not self.api.usable(self.target.hwnd) or self.api.pid(self.target.hwnd)!=self.target.pid):
            self.target=self.api.find_saved(self.saved)
        if not self.region or not self.target:
            messagebox.showwarning('Select area','Open the saved game at the original client size, or bind the game and select chat. If several matching clients are open, close the others or bind manually.'); return
        try:
            pitch=rollover['pitch'] if rollover is not None else int(self.pitch.get()); assert 10<=pitch<=40 and self.region['height']//pitch>=3
            pytesseract.get_tesseract_version()
        except Exception as e: messagebox.showerror('Setup',f'Check line height and Tesseract installation.\n{e}'); return
        if rollover is None:
            try: self.persist()
            except Exception as e: messagebox.showwarning('Settings',f'Calibration could not be saved: {e}')
            if not self.save_session():return
        if not self.archive:
            messagebox.showerror('Session storage','History storage is unavailable. Restart the tracker after fixing storage.');return
        self.session_prices=dict(rollover['prices'] if rollover is not None else self.default_prices);self.consumable_report=cost_report([])
        self.session_loot_prices=dict(rollover.get('loot_prices',self.default_loot_prices) if rollover is not None else self.default_loot_prices);self.loot_report=loot_report([]);self.loot_rows={}
        self.party_members=list(rollover['party'] if rollover is not None else self.next_party_members)
        self.party_periods=[dict(at='',seconds=0,members=list(self.party_members))];self.party_cache=None
        self.party_status.set(self.party_label('Session party',self.party_members))
        self.session_id=new_id(); self.session_date=now(); self.session_end=None; self.session_complete=None; self.last_archive_save=0
        if self.review_win and self.review_win.winfo_exists():
            self.review_tree.delete(*self.review_tree.get_children());self.review_selected=None
        self.reviews=ReviewQueue(); self.refresh_reviews()
        self.events=[]; self.raw=[]; self.kills=0; self.totals.clear(); self.tree.delete(*self.tree.get_children());
        if hasattr(self,'player'):self.player.begin_sp_session()
        if hasattr(self,'monster_library'):
            self.monster_kills={};self.monster_contexts=[];self.monster_counts_cache=None;self.monster_tracking=bool(self.monster_library['profiles'])
        if hasattr(self,'consumable_tree'):self.consumable_tree.delete(*self.consumable_tree.get_children())
        if hasattr(self,'cost_status'):self.cost_status.set('No recorded consumable costs.')
        if hasattr(self,'loot_status'):self.loot_status.set('No recorded loot values.')
        self.gaps=0; self.active_seconds=0.0; self.started=time.monotonic(); self.ended=None; self.run_id+=1; self.running=True; self.pending=2
        self.pause_gate=PauseGate(self.pause_on_blur); self.halt=threading.Event(); self.jobs=queue.Queue(maxsize=120); self.start_btn.config(state='disabled'); self.stop_btn.config(state='normal')
        paused=bool(rollover and rollover['paused'])
        if paused:self.pause_gate.toggle()
        self.pause_btn.config(text='Resume' if paused else 'Pause',state='normal')
        if hasattr(self,'reset_btn'):self.reset_btn.config(state='normal')
        self.log.config(state='normal'); self.log.delete('1.0','end'); self.log.config(state='disabled'); self.status.set('Fresh session paused — click Resume to continue.' if paused else 'Waiting for readable Lineage 2 chat. Existing messages will not be counted.')
        if hasattr(self,'dashboard'):self.dashboard.update_metrics(0,0,0,0)
        if not self.save_session():
            self.running=False; self.pending=0; self.started=None; self.session_id=None; self.start_btn.config(state='normal'); self.stop_btn.config(state='disabled'); self.pause_btn.config(state='disabled')
            if hasattr(self,'reset_btn'):self.reset_btn.config(state='disabled')
            return
        self.record_monster_context(initial=True)
        self.session_pitch=pitch;self.capture_state='WAITING FOR CHAT'
        self.session_templates=load_numeric_templates()
        self.ocr_evidence=OcrEvidence() if hasattr(self,'ocr_evidence_var') and self.ocr_evidence_var.get() else None
        self.session_colours=rollover['colours'] if rollover is not None else (dict(self.chat_style['colours']) if hasattr(self,'chat_style') else None)
        self.ocr_exited=threading.Event()
        try:
            threading.Thread(target=self.worker,args=(self.jobs,),daemon=True,name='ChatOCR').start()
        except Exception:
            diagnostic('OCR worker startup failed',exc_info=True)
            self.ocr_exited.set()
            self.inbox.put(('gap','Could not start OCR worker.'))
            self.inbox.put(('done','ocr'))
            self.inbox.put(('done','capture'))
            self.stop()
            return
        try:
            threading.Thread(target=self.capture,args=(self.target,dict(self.region),pitch,self.halt,self.jobs,self.pause_gate),daemon=True,name='ChatCapture').start()
        except Exception:
            diagnostic('Capture worker startup failed',exc_info=True)
            self.inbox.put(('gap','Could not start capture worker.'))
            signal_end(self.jobs,self.ocr_exited)
            self.inbox.put(('done','capture'))
            self.stop()
    def capture(self,target,region,pitch,halt,jobs,gate):
        revision=None; old=None; failures=0; last_active=None; last_status=None
        frames=0; batches=0; last_report=time.monotonic()
        alignment=None; last_alignment_check=0; state=None; old_rgb=None; clipped=False; obscured_since=None
        def capture_state(value):
            nonlocal state
            if value!=state:self.inbox.put(('capture_state',value));state=value
        def status(message):
            nonlocal last_status
            if message != last_status:
                self.inbox.put(('status',message)); last_status=message
                diagnostic('capture status: %s',message.replace(target.title,'[game]') if target.title else message)
        def pause(message):
            nonlocal old, failures, last_active, alignment, old_rgb, obscured_since
            old=None; old_rgb=None; failures=0; last_active=None;alignment=None;obscured_since=None
            capture_state('WAITING FOR CHAT');status(message)
        def wait_background(message):
            nonlocal last_active,obscured_since,old,old_rgb,alignment,failures
            with gate.lock:
                if halt.is_set() or not gate.accepts(revision):return
                now=time.monotonic()
                if last_active is not None:self.active_seconds+=max(0,now-last_active)
                last_active=now
                if obscured_since is None:obscured_since=now
                # Short interruptions may be recoverable via the usual row
                # overlap. After a long interruption a fresh baseline is safer.
                if old is not None and now-obscured_since>30:
                    old=None;old_rgb=None;alignment=None;failures=0
                    self.inbox.put(('gap','Chat was hidden for over 30 seconds; unread rewards may have been missed.'))
            capture_state('CHAT HIDDEN');status(message)
        try:
            api=Windows()
            with mss.mss() as s:
                while not halt.is_set():
                    tick=time.monotonic()
                    manual,current,pause_on_blur,target,region=gate.capture_context(target,region)
                    if current!=revision:
                        old=None;old_rgb=None; failures=0; last_active=None; revision=current;alignment=None;obscured_since=None
                        capture_state('WAITING FOR CHAT')
                    if manual:
                        pause('Manually paused — click Resume to continue.'); halt.wait(.05); continue
                    rect,reason=capture_region(api,target,region,s.monitors[0],pause_on_blur=pause_on_blur)
                    if rect is None:
                        if not pause_on_blur and reason and reason.startswith(BACKGROUND_WAIT):wait_background(reason)
                        else:pause(reason)
                        halt.wait(.05); continue
                    shot=s.grab(rect)
                    # Discard frames if focus or geometry changed while capturing.
                    after,reason=capture_region(api,target,region,s.monitors[0],pause_on_blur=pause_on_blur)
                    if after!=rect:
                        if not pause_on_blur and reason and reason.startswith(BACKGROUND_WAIT):wait_background(reason)
                        else:pause(reason or 'Paused — window moved during capture; resynchronising.')
                        halt.wait(.05); continue
                    rgb=np.asarray(shot)[:,:,:3][:,:,::-1]; colours=getattr(self,'session_colours',None)
                    if colours:
                        if alignment is None or tick-last_alignment_check>=2:
                            measured=row_alignment(rgb,pitch,colours);last_alignment_check=tick
                            # Reproject the last committed frame onto the new
                            # lattice instead of dropping messages that scrolled
                            # in while the detector was establishing confidence.
                            # Refine an uncertain zero-phase baseline as soon
                            # as a usable sparse anchor appears. Once confirmed,
                            # only a confident lattice may replace it.
                            refine=alignment is not None and not alignment[2] and not measured[2] and measured[1]!=0 and measured[0]==alignment[0] and alignment[1]==0
                            if alignment is None or refine or (measured[2] and measured[:2]!=alignment[:2]):
                                if old_rgb is not None and old_rgb.shape==rgb.shape:
                                    old,_=aligned_rows(old_rgb,*measured[:2],colours)
                                else:old=None
                                failures=0;alignment=measured
                                diagnostic('Chat row calibration: configured=%d detected=%d phase=%d confident=%s',pitch,*alignment)
                            elif measured[2] and measured[:2]==alignment[:2]:alignment=measured
                            clipped=bottom_clipped(rgb,*alignment[:2],colours)
                        new,row_rgb=aligned_rows(rgb,*alignment[:2],colours)
                    else:
                        new=rows_of(rgb,pitch);row_rgb=rgb[:len(new)*pitch].reshape(len(new),pitch,rgb.shape[1],3)
                    # Commit only if the same unpaused revision is still current.
                    # A pause/resume during screen capture discards the stale frame.
                    with gate.lock:
                        if halt.is_set() or not gate.accepts(revision):
                            old=None;old_rgb=None; failures=0; last_active=None; alignment=None;obscured_since=None;continue
                        now=time.monotonic()
                        if last_active is not None: self.active_seconds+=max(0,now-last_active)
                        last_active=now;frames+=1
                        returning=obscured_since is not None;obscured_since=None
                        if returning and old is None:
                            self.inbox.put(('gap','Chat became visible again; a fresh baseline is required. Some rewards may have been missed.'))
                        if now-last_report>=10:
                            diagnostic('capture progress: frames=%d queued_batches=%d active_seconds=%.1f',frames,batches,self.active_seconds)
                            last_report=now
                        if clipped:
                            status('Chat bottom is clipped. Rebind the system-message panel and use Auto-fit chat, or include the full last line and a small margin. Tracking complete rows only.')
                        else:status(f'Tracking {target.title} — '+('focused only.' if pause_on_blur else 'visible chat, including in background.'))
                        if old is None:
                            old=new;old_rgb=rgb.copy() if colours else None;capture_state('CHAT READY' if new.sum()>=24 else 'WAITING FOR CHAT')
                        else:
                            shift=overlap(old,new)
                            if shift is None:
                                failures+=1;capture_state('SYNCING CHAT')
                                if returning:failures=4
                                if failures>=4:
                                    self.inbox.put(('gap','No reliable row overlap; resynchronised without counting ambiguous lines.')); old=new;old_rgb=rgb.copy() if colours else None; failures=0
                            else:
                                failures=0;capture_state('SESSION ACTIVE' if batches else 'CHAT READY')
                                if shift:
                                    try:
                                        jobs.put_nowait((datetime.now().isoformat(timespec='microseconds'),row_rgb[-shift:].copy()));batches+=1;capture_state('SESSION ACTIVE')
                                        performance.observe_queue(jobs.qsize())
                                        if getattr(self,'ocr_evidence',None) is not None:self.ocr_evidence.frame(rgb,alignment,pitch)
                                    except queue.Full:
                                        performance.observe_queue(jobs.maxsize);performance.record_drop(int(shift))
                                        self.inbox.put(('gap','OCR backlog full; some lines dropped.'))
                                old=new;old_rgb=rgb.copy() if colours else None
                    halt.wait(max(0,.05-(time.monotonic()-tick)))
        except Exception as e:
            diagnostic('capture exception',exc_info=True)
            self.inbox.put(('gap',f'Capture stopped: {e}')); halt.set()
        finally:
            diagnostic('capture ended: frames=%d queued_batches=%d active_seconds=%.1f',frames,batches,self.active_seconds)
            signal_end(jobs,getattr(self,'ocr_exited',None))
            self.inbox.put(('done','capture'))
    def worker(self,jobs):
        try:self._worker_loop(jobs)
        except Exception:
            diagnostic('OCR worker terminated unexpectedly',exc_info=True)
            self.inbox.put(('gap','OCR worker stopped unexpectedly; buffered lines may be lost.'))
            if hasattr(self,'halt'):self.halt.set()
        finally:
            if hasattr(self,'ocr_exited'):self.ocr_exited.set()
            self.inbox.put(('done','ocr'))
    def _worker_loop(self,jobs):
        deferred=None
        while True:
            job=deferred if deferred is not None else jobs.get()
            deferred=None
            if job is None:break
            ts,rows=job
            # Coalesce compatible rows only: automatic alignment can change
            # pitch mid-session while previous OCR jobs remain queued.
            end=False; group=[rows]
            while sum(len(x) for x in group)<16:
                try: nxt=jobs.get_nowait()
                except queue.Empty:break
                if nxt is None: end=True; break
                if nxt[0]!=ts or nxt[1].shape[1:]!=rows.shape[1:]:
                    deferred=nxt;break
                group.append(nxt[1])
            started=time.perf_counter();failed=False
            try:
                performance.observe_queue(jobs.qsize()+(deferred is not None))
                colours=getattr(self,'session_colours',None)
                batch=group[0] if len(group)==1 else np.concatenate(group)
                evidence=getattr(self,'ocr_evidence',None)
                if colours and evidence is not None:results=configured_ocr_rows(batch,colours,use_templates=getattr(self,'session_templates',False),evidence=evidence)
                else:results=(configured_ocr_rows(batch,colours,use_templates=True) if getattr(self,'session_templates',False) else configured_ocr_rows(batch,colours)) if colours else ocr_rows(batch)
                for kind,line in results:
                    if line.strip():self.inbox.put((kind,(ts,line)))
            except Exception as e:
                failed=True;diagnostic('OCR exception',exc_info=True)
                self.inbox.put(('gap',f'OCR error: {e}'))
            finally:performance.record('chat_batch',time.perf_counter()-started,failed)
            if end:break
    def toggle_pause(self):
        if not self.running or getattr(self,'selecting',False):return
        paused=self.pause_gate.toggle()
        diagnostic('manual pause: %s',paused)
        self.pause_btn.config(text='Resume' if paused else 'Pause')
        self.status.set('Manually paused — click Resume to continue. Buffered lines may still finish.' if paused else 'Resuming — keep Lineage 2 chat visible. Chat will resynchronise.')
        self.append('SESSION: Manually paused.' if paused else 'SESSION: Resumed; skipped messages will not be recovered.')
    def reset_session(self):
        if not self.running or self.closing or getattr(self,'selecting',False) or getattr(self,'update_busy',False) or getattr(self,'reset_request',None) is not None:return
        # Keep the active configuration, not unapplied edits in Settings.
        colours=getattr(self,'session_colours',None)
        self.reset_request=dict(pitch=self.session_pitch, colours=dict(colours) if colours is not None else None, prices=dict(self.session_prices), loot_prices=dict(getattr(self,'session_loot_prices',{})), party=list(self.party_members), paused=self.pause_gate.snapshot()[0])
        self.stop()
        self.status.set('Resetting — saving this session and finishing buffered OCR…')
    def stop(self):
        # Signal the producer before touching any native window or UI control.
        if self.running:self.halt.set(); self.running=False; self.ended=time.monotonic(); self.session_end=now(); self.stop_btn.config(state='disabled'); self.pause_btn.config(text='Pause',state='disabled'); self.status.set('Stopped capturing; processing buffered lines…')
        if self.hud:
            try:self.hud.cancel_placement();self.hud.hide()
            except Exception:
                diagnostic('HUD shutdown failed',exc_info=True)
                hud,self.hud=self.hud,None
                try:hud.close()
                except Exception:diagnostic('HUD cleanup failed',exc_info=True)
        if hasattr(self,'reset_btn'):self.reset_btn.config(state='disabled')
    def append(self,s):
        # Bound only the display; raw messages and recorded events are untouched.
        follow=self.log.yview()[1]>=.999
        self.log.config(state='normal')
        try:
            self.log.insert('end',s+'\n',('accepted' if s.startswith('✓') else 'review' if 'REVIEW' in s or s.startswith('WARNING') else 'ignored',))
            lines=int(self.log.index('end-1c').split('.')[0])-1
            if lines>5500:self.log.delete('1.0',f'{lines-5000+1}.0')
            if follow:self.log.see('end')
        finally:self.log.config(state='disabled')
    def tick(self):
        try:
            with performance.timed('ui_tick'):self.process_inbox()
            if hasattr(self,'telemetry'):
                self.present('Telemetry',self.telemetry.refresh)
        except Exception:
            diagnostic('UI processing exception',exc_info=True)
            self.status.set('Tracker UI error — see tracker-diagnostics.log in LocalAppData. Stop and restart the session if needed.')
            if self.running:self.stop()
        finally:
            try:
                if self.root.winfo_exists():self.root.after(100,self.tick)
            except tk.TclError:pass
    def process_inbox(self):
        changed=False; finished=False; reviews_changed=False
        self.record_monster_context()
        performance.observe_inbox(self.inbox.qsize())
        for kind,data in drain_inbox(self.inbox):
            performance.record_ui_message()
            if kind=='hud_pause':
                if self.running and data==self.run_id:self.toggle_pause()
            elif kind=='hud_reset':
                if self.running and data==self.run_id:self.reset_session()
            elif kind=='hud_settings':
                if self.running and data==self.run_id:self.show_hud_settings()
            elif kind in ('panel_settings','panel_toggle'):
                run,panel=data
                if self.running and run==self.run_id:
                    if kind=='panel_settings':self.show_hud_settings(panel)
                    else:self.toggle_tracker_panel(panel)
            elif kind=='select_loot':
                if self.running and data==self.run_id:self.capture_drop_window(direct=True)
            elif kind=='hud_move':self.save_hud_position(data)
            elif kind in ('loot_hud_move','main_hud_move','vitals_hud_move','hp_globe_move','mp_globe_move'):
                try:write_preference({'loot_hud_move':'loot_hud_position','main_hud_move':'main_hud_position','vitals_hud_move':'vitals_hud_position','hp_globe_move':'hp_globe_position','mp_globe_move':'mp_globe_position'}[kind],list(data))
                except OSError as e:self.status.set('HUD position not saved: '+str(e))
            elif kind=='done':
                self.pending-=1
                if data in ('capture','ocr') and self.running:self.stop()
                if not self.pending:
                    finished=True; self.start_btn.config(state='normal'); self.status.set('Session complete. Review OCR lines and warnings before relying on totals.')
            elif kind=='capture_state':self.capture_state=data
            elif kind=='status':
                if self.running and not self.pause_gate.snapshot()[0] and not data.startswith('Manually paused'): self.status.set(data)
            elif kind=='gap':self.gaps+=1; self.append('WARNING: '+data); self.raw.append((datetime.now().isoformat(timespec='seconds'),'gap',data)); changed=True
            elif kind=='uncertain' or kind.startswith('uncertain:'):
                ts,line=data; self.gaps+=1; r=self.reviews.add(ts,line,category=kind.partition(':')[2] or None); self.raw.append((ts,'uncertain',f'#{r.id}: {line}')); self.append(f'REVIEW #{r.id} (not counted): '+line); reviews_changed=True; changed=True
            elif kind in ('xp_partial','sp_partial','xp_recovered'):
                ts,line=data; event=parse_xp_resolution(kind,line)
                self.raw.append((ts,kind,line))
                if event:
                    typ,who,item,q,sp=event; self.events.append((ts,typ,who,item,q,sp,line))
                    if q is not None: self.totals[(who,item)]+=q
                    if sp is not None: self.totals[(who,'SP')]+=sp
                    if q is None or sp is None:
                        self.gaps+=1; r=self.reviews.add(ts,line,len(self.events)-1,q,sp); reviews_changed=True
                        label='XP counted; SP unknown' if sp is None else 'SP counted; XP unknown'
                        self.append(f'REVIEW #{r.id} ({label}): '+line)
                    else: self.append('✓ (SP majority): '+line)
                    changed=True
            elif kind in ('line','template_line'):
                ts,line=data; event=parse(line); self.raw.append((ts,('template' if kind=='template_line' else 'parsed') if event else 'ignored',line)); self.append(('✓ [digit template] ' if kind=='template_line' and event else '✓ ' if event else '  ')+line)
                if event:
                    typ,who,item,q,sp=event; self.events.append((ts,typ,who,item,q,sp,line))
                    if typ!='consumable':self.totals[(who,item)]+=q
                    if typ=='xp':self.totals[(who,'SP')]+=sp
                    changed=True
        if reviews_changed:self.refresh_reviews()
        if changed: self.refresh_totals()
        if finished and hasattr(self,'player'):self.player.tick(finished=True)
        if self.session_id and (finished or (self.running and time.monotonic()-self.last_archive_save>=15)):
            saved=self.save_session(quiet=not finished)
            if saved and finished:self.status.set('Session saved. Open Session history to rename or merge it.')
            if finished and getattr(self,'reset_request',None) is not None:
                request=self.reset_request;self.reset_request=None
                if saved and not self.closing:
                    # Both old workers have finished and the archive is committed.
                    # Start with a fresh capture baseline and never replay old rows.
                    self.start(rollover=request)
                    if self.running and getattr(self,'history_window',None):self.history_window.refresh()
                elif not saved:self.status.set('Reset cancelled — previous session could not be saved. Retry saving before starting another session.')
        if self.closing and not self.pending:
            self.closing=False
            if self.close():return
        if hasattr(self,'player'):self.player.tick()
        self.record_monster_context()
        self.present('Live overview',self.refresh_live_presentation)
    def present(self,name,callback,*args,**kwargs):
        if not hasattr(self,'presentation_guard'):
            def failed(component,error):
                diagnostic('Presentation failed: %s',component,exc_info=True)
                try:self.append(f'WARNING: {component} display may be stale; tracking continues. See diagnostics.')
                except Exception:pass
            def recovered(component):
                diagnostic('Presentation recovered: %s',component)
            self.presentation_guard=PresentationGuard(failed,recovered)
        return self.presentation_guard.run(name,callback,*args,**kwargs)
    def refresh_live_presentation(self):
        self.present('Monster targets',self.update_drop_targets)
        if hasattr(self,'session_state'):
            state=('Paused' if self.pause_gate.snapshot()[0] else getattr(self,'capture_state','SESSION ACTIVE').title()) if self.running else ('Finishing session' if self.pending else 'Idle')
            if self.session_state.get()!=state:self.session_state.set(state)
            d=int(self.active_seconds);clock=f'{d//3600:02}:{d//60%60:02}:{d%60:02}'
            if self.session_clock.get()!=clock:self.session_clock.set(clock)
        if hasattr(self,'session_panel'):self.present('Session controls',self.session_panel.sync)
        loot,loot_types=personal_loot(self.totals) if hasattr(self,'session_panel') else (0,0)
        if hasattr(self,'recent_loot'):self.present('Recent loot',self.recent_loot.update_events,self.events)
        if hasattr(self,'trend'):
            if isinstance(self.trend,PrestigeTrend):self.present('Performance chart',self.trend.sample,self.session_id,self.active_seconds,self.totals['You','XP / SP'],self.running,self.totals['You','Adena'],self.kills,self.totals['You','SP'],loot)
            else:self.present('Performance chart',self.trend.sample,self.session_id,self.active_seconds,self.totals['You','XP / SP'],self.running,self.totals['You','Adena'],self.kills)
        if self.started is not None:
            dur=self.active_seconds; h=max(1,dur)/3600; xp=self.totals[('You','XP / SP')]; sp=self.totals[('You','SP')]; ad=self.totals[('You','Adena')]
            widgets=getattr(getattr(self,'player',None),'widgets',{})
            eta=widgets.get('eta',('', '—'))[1];left=widgets.get('killsnext',('', '—'))[1]
            if hasattr(self,'dashboard'):
                args=(dur,ad,xp,self.kills,self.consumable_report['cost'],self.consumable_report['unpriced'],eta,left)
                if isinstance(self.dashboard,PrestigeCards):self.present('Dashboard cards',self.dashboard.update_metrics,*args,sp=sp,loot=loot,types=loot_types)
                else:self.present('Dashboard cards',self.dashboard.update_metrics,*args)
            if hasattr(self,'session_panel'):self.present('Session statistics',self.session_panel.update_metrics,dur,xp,sp,ad,loot,self.kills,self.consumable_report['cost'],self.consumable_report['unpriced'])
        elif hasattr(self,'session_panel'):self.present('Session statistics',self.session_panel.update_metrics,0,0,0,0,0,0)
        if self.started is not None:
            if hasattr(self,'progress_ring'):self.progress_ring.update_metrics(widgets.get('level',('', '—'))[1],widgets.get('progress',('', '—'))[1],f'{sp:,}',eta)
            if hasattr(self,'cost_status'):self.cost_status.set(cost_summary(self.consumable_report,ad,dur))
            if hasattr(self,'loot_status'):self.loot_status.set(loot_summary(self.loot_report,dur))
            status=f'{"PAUSED  |  " if self.running and self.pause_gate.snapshot()[0] else ""}Active {int(dur)//3600:02}:{int(dur)%3600//60:02}:{int(dur)%60:02}  |  SP {sp:,}  |  Capture/OCR warnings {self.gaps}  |  Pending review {len(self.reviews.pending)}'
            extra=party_summary(self.current_party_report())
            if extra:status+='\n'+extra
            if self.stats.get()!=status:self.stats.set(status)
    def refresh_totals(self):
        self.party_cache=None
        if hasattr(self,'player'):self.player.sp_cache=None;self.player.manual_xp_cache=None
        stats=self.session_statistics()
        self.kills=stats.kills
        if hasattr(self,'monster_library'):
            if not hasattr(self,'live_monsters'):self.live_monsters=monsters.LiveMonsterCounts()
            self.monster_counts_cache=self.live_monsters.update(self.events,self.monster_kills,self.monster_contexts,self.monster_tracking)
        if hasattr(self,'loot_status'):self.loot_report=stats.loot
        if hasattr(self,'consumable_tree'):
            self.consumable_report=stats.cost
            rows=[]
            for r in self.consumable_report['rows']:
                unit=money(next(iter(r['prices']))) if len(r['prices'])==1 else 'Not set'
                rows.append((('cost',cost_key(r['item'])),(r['item'],f"{r['uses']:,}",unit,money(r['cost']) if r['priced'] else '—')))
            sync_rows(self.consumable_tree,rows)
            self.cost_status.set(cost_summary(self.consumable_report,self.totals['You','Adena'],self.active_seconds))
        valued={(r['who'],r['item']):r for r in self.loot_report['rows']} if hasattr(self,'loot_status') else {}
        rows=[];editable={}
        for (who,item),qty in sorted(self.totals.items()):
            if item in ('XP / SP','SP'):continue
            key=('reward',who,item)
            r=valued.get((who,item))
            if r is None:rows.append((key,(who,item,f'{qty:,}')));continue
            rows.append((key,(who,item,f'{qty:,}',unit_label(r),money(r['value']) if r['priced'] else '—')))
            editable[row_id(key)]=(who,item)
        if hasattr(self,'loot_status'):self.loot_status.set(loot_summary(self.loot_report,self.active_seconds))
        for row in party_rows(self.current_party_report()):
            # Keep observed and estimated rewards in separate, stable rows.
            if row[1]!='Adena/hr (estimated)':rows.append((('estimate',row[0],row[1]),row))
        sync_rows(self.tree,rows)
        self.loot_rows=editable
    def edit_loot_value(self,event=None):
        if getattr(self,'update_busy',False) or getattr(self,'reset_request',None) is not None:return
        if event is not None and self.tree.identify_region(event.x,event.y)!='cell':return
        selected=self.tree.selection()
        pair=self.loot_rows.get(selected[0]) if selected else None
        if not pair:
            messagebox.showinfo('Item value','Select an actual item drop, not Adena or an estimated party row.',parent=self.root);return
        _,item=pair;k=cost_key(item);session_id=self.session_id
        value=simpledialog.askstring('Item sell value',f'{item}: expected Adena received per individual item (e.g. NPC sell price). Blank removes the value. Applies to all copies of this item in this session.',initialvalue=self.session_loot_prices.get(k,''),parent=self.root)
        if value is None or self.session_id!=session_id or getattr(self,'reset_request',None) is not None:return
        try:
            if value.strip():self.session_loot_prices[k]=validate_price(value)
            else:self.session_loot_prices.pop(k,None)
        except ValueError as e:messagebox.showwarning('Item value',str(e),parent=self.root);return
        if self.running or self.pending:
            defaults=dict(self.default_loot_prices)
            if k in self.session_loot_prices:defaults[k]=self.session_loot_prices[k]
            else:defaults.pop(k,None)
            try:save_loot_prices(defaults);self.default_loot_prices=defaults
            except OSError as e:messagebox.showwarning('Item value',f'Session value changed; future default could not be saved: {e}',parent=self.root)
        self.refresh_totals();self.save_session()
    def edit_default_loot_value(self):
        if getattr(self,'update_busy',False):return
        selected=self.tree.selection()
        pair=self.loot_rows.get(selected[0]) if selected else None
        name=simpledialog.askstring('Default item value','Enter the item name exactly as shown in game.',initialvalue=pair[1] if pair else '',parent=self.root)
        if name is None or not cost_key(name):return
        k=cost_key(name)
        value=simpledialog.askstring('Default item value',f'{name}: expected Adena per item for future sessions. Blank removes the default; saved sessions are not repriced.',initialvalue=self.default_loot_prices.get(k,''),parent=self.root)
        if value is None:return
        try:
            defaults=dict(self.default_loot_prices)
            if value.strip():defaults[k]=validate_price(value)
            else:defaults.pop(k,None)
            save_loot_prices(defaults);self.default_loot_prices=defaults
        except (ValueError,OSError) as e:messagebox.showwarning('Item value',str(e),parent=self.root);return
        self.status.set('Default item value saved for future sessions. Edit a recorded item to change the current session.')
    def edit_consumable_cost(self,event=None):
        if getattr(self,'update_busy',False):return
        if event is not None and self.consumable_tree.identify_region(event.x,event.y)!='cell':return
        selection=self.consumable_tree.selection()
        if not selection:
            messagebox.showinfo('Consumable costs','Select a recorded consumable first, or use Set default cost to enter a price before use.',parent=self.root);return
        name=self.consumable_tree.item(selection[0],'values')[0];k=cost_key(name)
        value=simpledialog.askstring('Consumable cost',f'{name}: Adena per observed activation. If each use consumes multiple units, enter their combined cost. Blank removes the price. Applies to all uses in this session.',initialvalue=self.session_prices.get(k,''),parent=self.root)
        if value is None:return
        try:
            if value.strip():self.session_prices[k]=validate_price(value)
            else:self.session_prices.pop(k,None)
        except ValueError as e:messagebox.showwarning('Consumable cost',str(e),parent=self.root);return
        # A historical edit must not silently reprice future sessions.
        if self.running or self.pending:
            defaults=dict(self.default_prices)
            if k in self.session_prices:defaults[k]=self.session_prices[k]
            else:defaults.pop(k,None)
            try:save_prices(defaults);self.default_prices=defaults
            except OSError as e:messagebox.showwarning('Consumable cost',f'Session price changed; future default could not be saved: {e}',parent=self.root)
        self.refresh_totals();self.save_session()

    def edit_default_cost(self):
        if getattr(self,'update_busy',False):return
        selection=self.consumable_tree.selection()
        initial=self.consumable_tree.item(selection[0],'values')[0] if selection else ''
        name=simpledialog.askstring('Default consumable cost','Enter the consumable name exactly as shown in game (e.g. Soulshot: No Grade).',initialvalue=initial,parent=self.root)
        if name is None or not cost_key(name):return
        k=cost_key(name)
        value=simpledialog.askstring('Default cost',f'{name}: Adena per activation for future sessions. Blank removes the default. This does not reprice saved sessions.',initialvalue=self.default_prices.get(k,''),parent=self.root)
        if value is None:return
        try:
            defaults=dict(self.default_prices)
            if value.strip():defaults[k]=validate_price(value)
            else:defaults.pop(k,None)
            save_prices(defaults);self.default_prices=defaults
        except (ValueError,OSError) as e:messagebox.showwarning('Default cost',str(e),parent=self.root);return
        self.status.set('Default consumable cost saved for future sessions. Edit a recorded row to change the current session.')

    def refresh_reviews(self):
        label=f'Review ({len(self.reviews.pending)})'
        if self.review_count.get()!=label:self.review_count.set(label)
        label=f'Reviews ({len(self.reviews.pending)})'
        if hasattr(self,'tabs') and self.tabs.tab(self.pages['review'],'text')!=label:self.tabs.tab(self.pages['review'],text=label)
        if hasattr(self,'nav_buttons'):
            button=self.nav_buttons['review'];label='☷   '+label
            if button.cget('text')!=label:button.configure(text=label)
        if not self.review_win or not self.review_win.winfo_exists(): return
        # Preserve current selection and any unsaved manual edit as new OCR arrives.
        ids=set(self.review_tree.get_children())
        category=self.review_filter.get()
        if not hasattr(self,'review_groups'):self.review_groups=ReviewGroups()
        groups=self.review_groups.groups(self.reviews,lambda r:review_fields(r,parse,xp_numeric_candidate)['kind'])
        counts=Counter(groups.values())
        for key,button in self.review_filters.items():
            count=len(groups) if key=='all' else counts[key]
            label=f'{self.review_labels[key]} ({count})'
            if button.cget('text')!=label:button.configure(text=label)
        wanted={str(i) for i,c in groups.items() if category=='all' or c==category}
        for i in ids-wanted:self.review_tree.delete(i)
        for i,r in self.reviews.pending.items():
            if str(i) in wanted and str(i) not in ids:
                self.review_tree.insert('','end',iid=str(i),values=(r.timestamp, 'XP already counted' if r.xp_counted is not None else 'SP already counted' if r.sp_counted is not None else 'Not counted',r.text.split(' [',1)[0]))
        if not self.review_tree.selection() and wanted:
            first=self.review_tree.get_children()[0]; self.review_tree.selection_set(first); self.review_tree.focus(first); self.show_review()
        elif not wanted:self.show_review()
    def open_reviews(self):
        self.navigate('review')
    def build_reviews(self):
        if self.review_win and self.review_win.winfo_exists():return
        self.review_win=self.pages['review']
        self.review_scroll=ScrollPage(self.review_win);self.review_scroll.pack(fill='both',expand=True);win=self.review_scroll.content
        ttk.Label(win,text='OCR review',style='Title.TLabel',padding=(12,10,12,0)).pack(anchor='w')
        ttk.Button(win,text='Review unidentified monster kills…',command=self.open_monster_reviews).pack(anchor='w',padx=10,pady=4)
        ttk.Label(win,text='Select a message, confirm the type and enter the missing numbers. Already-counted amounts are locked.',wraplength=740,padding=10).pack(fill='x')
        filters=ttk.Frame(win,style='Page.Toolbar.TFrame',padding=(8,5));filters.pack(fill='x',padx=10,pady=(0,6))
        self.review_filter=tk.StringVar(value='all');self.review_filters={}
        self.review_labels={'all':'All','xp':'XP / SP','adena':'Adena','item':'Items','consumable':'Consumables'}
        for key,label in self.review_labels.items():
            b=ttk.Radiobutton(filters,text=label,value=key,variable=self.review_filter,command=self.refresh_reviews)
            b.pack(side='left',padx=(0,10));self.review_filters[key]=b
        frame=ttk.Frame(win); frame.pack(fill='both',expand=True,padx=10)
        self.review_tree=ttk.Treeview(frame,columns=('time','state','line'),show='headings',selectmode='browse',height=6)
        for c,t,w in [('time','Captured',155),('state','Status',130),('line','Message',460)]:
            self.review_tree.heading(c,text=t); self.review_tree.column(c,width=w)
        table_scroll(frame,self.review_tree)
        ttk.Label(win,text='Captured message and OCR evidence',style='Section.TLabel').pack(anchor='w',padx=10,pady=(9,2))
        evidence=ttk.Frame(win,style='Page.Toolbar.TFrame',padding=4);evidence.pack(fill='x',padx=10,pady=5)
        self.review_evidence=tk.Text(evidence,height=5,wrap='word',state='disabled'); self.review_evidence.pack(side='left',fill='x',expand=True)
        sb=ttk.Scrollbar(evidence,orient='vertical',command=self.review_evidence.yview);sb.pack(side='right',fill='y');self.review_evidence.configure(yscrollcommand=sb.set)
        editor=ttk.LabelFrame(win,text='Corrected values',padding=8);editor.pack(fill='x',padx=10)
        self.review_kind=tk.StringVar()
        self.review_type_buttons=[]
        types=ttk.Frame(editor);types.pack(fill='x')
        for label,value in [('XP / SP','xp'),('Adena','adena'),('Item','item'),('Consumable','consumable')]:
            b=ttk.Radiobutton(types,text=label,value=value,variable=self.review_kind,command=self.review_mode)
            b.pack(side='left',padx=(0,18));self.review_type_buttons.append(b)
        self.review_xp=tk.StringVar();self.review_sp=tk.StringVar();self.review_adena=tk.StringVar();self.review_who=tk.StringVar()
        self.review_xp_frame=ttk.Frame(editor)
        ttk.Label(self.review_xp_frame,text='XP').pack(side='left')
        self.review_xp_entry=ttk.Entry(self.review_xp_frame,textvariable=self.review_xp,width=13);self.review_xp_entry.pack(side='left',padx=(6,18))
        ttk.Label(self.review_xp_frame,text='SP').pack(side='left')
        self.review_sp_entry=ttk.Entry(self.review_xp_frame,textvariable=self.review_sp,width=13);self.review_sp_entry.pack(side='left',padx=6)
        self.review_adena_frame=ttk.Frame(editor)
        ttk.Label(self.review_adena_frame,text='Adena').pack(side='left')
        self.review_adena_entry=ttk.Entry(self.review_adena_frame,textvariable=self.review_adena,width=13);self.review_adena_entry.pack(side='left',padx=(6,18))
        ttk.Label(self.review_adena_frame,text='Recipient').pack(side='left')
        self.review_who_entry=ttk.Combobox(self.review_adena_frame,textvariable=self.review_who,width=20,values=['You',*getattr(self,'party_members',[])])
        self.review_who_entry.pack(side='left',padx=6)
        self.review_item_frame=ttk.Frame(editor)
        self.review_input=tk.StringVar(); self.review_edit=ttk.Combobox(self.review_item_frame,textvariable=self.review_input,state='normal')
        self.review_edit.pack(fill='x',expand=True)
        self.review_hint=tk.StringVar();self.review_hint_label=ttk.Label(editor,textvariable=self.review_hint,wraplength=740);self.review_hint_label.pack(fill='x',pady=(5,0))
        buttons=ttk.Frame(win,padding=10); buttons.pack(fill='x')
        self.approve_btn=ttk.Button(buttons,text='Approve & count',command=self.approve_review,style='Primary.TButton'); self.approve_btn.pack(side='left')
        self.dismiss_btn=ttk.Button(buttons,text='Dismiss (ignore)',command=self.dismiss_review); self.dismiss_btn.pack(side='left',padx=8)
        ttk.Button(buttons,text='Dashboard',command=lambda:self.navigate('dashboard')).pack(side='right')
        self.appearance.restyle(win)
        self.review_tree.bind('<<TreeviewSelect>>',self.show_review); self.review_selected=None; self.refresh_reviews()
    def selected_review(self):
        sel=self.review_tree.selection()
        return self.reviews.pending.get(int(sel[0])) if sel else None
    def show_review(self,*_):
        r=self.selected_review(); id=r.id if r else None
        if id==self.review_selected and r: return
        self.review_selected=id
        self.review_evidence.config(state='normal'); self.review_evidence.delete('1.0','end')
        self.review_evidence.insert('1.0',r.text if r else 'No pending reviews.'); self.review_evidence.config(state='disabled')
        fields=review_fields(r,parse,xp_numeric_candidate) if r else dict(kind='',xp='',sp='',adena='',who='',full='',options=[])
        for name in ('kind','xp','sp','adena','who'):
            getattr(self,'review_'+name).set(fields[name])
        self.review_who_entry.configure(values=['You',*getattr(self,'party_members',[])])
        self.review_edit.configure(values=fields['options'])
        self.review_input.set(fields['full'])
        self.review_mode()
        self.dismiss_btn.config(state='normal' if r else 'disabled')
    def review_mode(self):
        r=self.selected_review();kind=self.review_kind.get()
        partial=bool(r and r.event_index is not None)
        if partial:kind='xp';self.review_kind.set(kind)
        category=effective_category(r,parse) if r else None
        if not partial and category:kind=category;self.review_kind.set(kind)
        for b in self.review_type_buttons:
            b.config(state='disabled' if not r or partial or category else 'normal')
        for frame in (self.review_xp_frame,self.review_adena_frame,self.review_item_frame):frame.pack_forget()
        if kind=='xp' and r:
            self.review_xp_entry.config(state='readonly' if r.xp_counted is not None else 'normal')
            self.review_sp_entry.config(state='readonly' if r.sp_counted is not None else 'normal')
            self.review_xp_frame.pack(fill='x',pady=5,before=self.review_hint_label)
            self.review_hint.set('XP already counted; enter SP only.' if r.xp_counted is not None else 'SP already counted; enter XP only.' if r.sp_counted is not None else 'Enter XP and SP. Conflicting or unknown readings are left blank.')
            if self.review_win.winfo_viewable():(self.review_sp_entry if r.xp_counted is not None else self.review_xp_entry).focus_set()
        elif kind=='adena' and r:
            self.review_adena_frame.pack(fill='x',pady=5,before=self.review_hint_label)
            self.review_hint.set('Enter the Adena amount and confirm the recipient.')
            if self.review_win.winfo_viewable():self.review_adena_entry.focus_set()
        elif kind in ('item','consumable') and r:
            self.review_item_frame.pack(fill='x',pady=5,before=self.review_hint_label)
            self.review_hint.set('Correct the full usage message, e.g. Use Soulshot: No Grade.' if kind=='consumable' else 'Correct the full item message for personal or party loot.')
            if self.review_win.winfo_viewable():self.review_edit.focus_set()
        else:self.review_hint.set('Choose a message type.' if r else 'No pending reviews.')
        self.approve_btn.config(state='normal' if r and kind else 'disabled')
    def approve_review(self):
        r=self.selected_review()
        if not r:return
        try:
            corrected=correction_message(r,self.review_kind.get(),self.review_xp.get(),self.review_sp.get(),self.review_adena.get(),self.review_who.get(),self.review_input.get())
            self.reviews.approve(r.id,corrected,parse,self.events,self.totals)
            # Partial reviews can replace an existing event without changing length.
            if hasattr(self,'live_statistics'):self.live_statistics.invalidate()
            if hasattr(self,'live_monsters'):self.live_monsters.invalidate()
            self.party_cache=None
        except ValueError as e:messagebox.showwarning('Review',str(e),parent=self.review_win); return
        self.raw.append((r.timestamp,'review_approved',f'#{r.id}: {corrected} | original: {r.text}'))
        self.append(f'✓ REVIEW #{r.id} approved: {corrected}'+(' (SP only added; XP already counted)' if r.xp_counted is not None else ' (XP only added; SP already counted)' if r.sp_counted is not None else ''))
        self.refresh_totals(); self.refresh_reviews(); self.save_session()
    def dismiss_review(self):
        r=self.selected_review()
        if not r:return
        if not messagebox.askyesno('Dismiss review','Ignore this uncertain message? Already counted XP or SP will remain.',parent=self.review_win):return
        self.reviews.discard(r.id); self.raw.append((r.timestamp,'review_dismissed',f'#{r.id}: {r.text}')); self.append(f'REVIEW #{r.id} dismissed.'); self.refresh_reviews(); self.save_session()
    def arm_hud_move(self):
        if not self.running or not self.hud or not self.hud_enabled.get():
            messagebox.showinfo('Move HUD','Start a session and enable Game HUD first. You can also use Position HUD without starting.'); return
        if self.hud.placement is not None:
            self.hud.cancel_placement(); self.move_btn.config(text='Move HUD in game'); return
        self.hud.arm_placement()
        self.move_btn.config(text='Cancel HUD move')
        self.status.set('HUD move armed — return to Lineage 2, move the mouse, then tap Shift to save. Alt-tab again to cancel.')
    def open_position(self):
        if getattr(self,'update_busy',False):return
        if self.position_win and self.position_win.winfo_exists():self.position_win.lift();return
        if not self.hud or not self.region or not (self.target or self.saved):
            messagebox.showinfo('Position HUD','Bind the game and chat area first.');return
        WIDTH,HEIGHT=self.hud.dimensions();extra=self.player.protected_all()
        width,height=(self.target.width,self.target.height) if self.target else (self.saved['width'],self.saved['height'])
        geo=(0,0,width,height); region=dict(self.region)
        if not hud_position(geo,region,size=(WIDTH,HEIGHT),extra=extra):
            messagebox.showinfo('Position HUD','The calibrated game window is too small for the HUD.');return
        self.hud.cancel_placement()
        win=tk.Toplevel(self.root); self.position_win=win; win.title('Position game HUD'); win.transient(self.root); self.appearance.restyle(win)
        scale=min(1,760/width,490/height,max(0.1,(win.winfo_screenwidth()-100)/width),max(0.1,(win.winfo_screenheight()-230)/height))
        ttk.Label(win,text='Drag the HUD in this game layout, then click Save. The shaded chat area is protected.',wraplength=680,padding=10).pack()
        canvas=tk.Canvas(win,width=round(width*scale),height=round(height*scale),bg='#242b35',highlightthickness=0); canvas.pack(padx=12)
        l,t,r,b=(region[k] for k in ('left','top','width','height'))
        canvas.create_rectangle(l*scale,t*scale,(l+r)*scale,(t+b)*scale,fill='#583b36',outline='#be796a')
        canvas.create_text((l+r/2)*scale,(t+b/2)*scale,text='OCR chat area',fill='white')
        for r in extra:canvas.create_rectangle(r['left']*scale,r['top']*scale,(r['left']+r['width'])*scale,(r['top']+r['height'])*scale,fill='#365e83',outline='cyan')
        pos=list(hud_position(geo,region,preferred=self.hud.preferred,size=(WIDTH,HEIGHT),extra=extra)); offset=[]
        def draw():
            canvas.delete('hud'); x,y=pos
            canvas.create_rectangle(x*scale,y*scale,(x+WIDTH)*scale,(y+HEIGHT)*scale,fill='#151a22',outline='#98a6b8',width=2,tags='hud')
            canvas.create_text((x+WIDTH/2)*scale,(y+27)*scale,text='  |  '.join(WIDGETS[k][1] for k in self.hud_config['enabled']),fill='#f4d183',font=('Segoe UI',max(7,int(12*scale)),'bold'),tags='hud')
            canvas.create_text((x+WIDTH-54)*scale,(y+71)*scale,text='Pause',fill='#e6edf5',font=('Segoe UI',max(7,int(10*scale))),tags='hud')
        def down(e):
            x,y=e.x/scale,e.y/scale
            if pos[0]<=x<pos[0]+WIDTH and pos[1]<=y<pos[1]+HEIGHT:offset[:]=[x-pos[0],y-pos[1]]
        def drag(e):
            if offset:
                candidate=safe_position(geo,region,None,(round(e.x/scale-offset[0]),round(e.y/scale-offset[1])),(WIDTH,HEIGHT),extra)
                if candidate is not None:pos[:]=candidate;draw()
        def save():
            self.hud.preferred=tuple(pos); self.save_hud_position(tuple(pos));win.destroy()
        def reset():
            pos[:]=hud_position(geo,region,size=(WIDTH,HEIGHT),extra=extra);draw()
        canvas.bind('<Button-1>',down); canvas.bind('<B1-Motion>',drag);canvas.bind('<ButtonRelease-1>',lambda e:offset.clear());draw()
        buttons=ttk.Frame(win,padding=10); buttons.pack(fill='x')
        ttk.Button(buttons,text='Reset to default',command=reset).pack(side='left')
        ttk.Button(buttons,text='Save position',command=save).pack(side='right')
        ttk.Button(buttons,text='Cancel',command=win.destroy).pack(side='right',padx=8)
    def hud_tick(self):
        if self.hud and self.api:
            try:
                report=getattr(self,'consumable_report',{})
                net=getattr(self,'hud_net_adena',False)
                player=getattr(self,'player',None)
                widgets=dict(getattr(player,'widgets',{}),loot=('LOOT/H',rate_text(getattr(self,'loot_report',{}).get('value',0),self.active_seconds)),cost=('COST/H',rate_text(report.get('cost',0),self.active_seconds)))
                self.hud.update(self.api,self.target,self.region,self.running and self.hud_enabled.get() and not getattr(self,'selecting',False),self.active_seconds,self.totals[('You','Adena')],self.totals[('You','XP / SP')],self.kills,paused=self.pause_gate.snapshot()[0],consumable_cost=report.get('cost',0) if net else None,unpriced_uses=report.get('unpriced',0) if net else 0,widgets=widgets,protected=player.protected_all() if player else (),capture_state=getattr(self,'capture_state','SESSION ACTIVE'))
            except Exception as e:
                diagnostic('HUD update exception',exc_info=True)
                hud,self.hud=self.hud,None
                self.hud_enabled.set(False);self.append(f'HUD disabled: {e}')
                try:hud.close()
                except Exception:diagnostic('HUD close exception',exc_info=True)
        label='Cancel HUD move' if self.hud and self.hud.placement is not None else 'Move HUD in game'
        if self.move_btn.cget('text')!=label:self.move_btn.config(text=label)
        # Keep native input and position polling at full rate in active sessions.
        self.root.after(25 if self.running and self.hud else 150,self.hud_tick)
    def export(self):
        if getattr(self,'update_busy',False):return
        if self.pending: messagebox.showinfo('Export','Stop tracking and allow the OCR queue to finish first.');return
        path=filedialog.asksaveasfilename(defaultextension='.csv',filetypes=[('CSV','*.csv')],initialfile='l2-session.csv')
        if not path:return
        with open(path,'w',newline='',encoding='utf-8-sig') as f:
            w=csv.writer(f);w.writerow(['timestamp','type','player','item','quantity_or_xp','sp','raw_text']);w.writerows(self.events)
        rawpath=str(Path(path).with_suffix(''))+'-raw.csv'
        with open(rawpath,'w',newline='',encoding='utf-8-sig') as f:
            w=csv.writer(f);w.writerow(['timestamp','status','raw_text']);w.writerows(self.raw)
        costpath=str(Path(path).with_suffix(''))+'-consumables.csv'
        write_cost_csv(costpath,cost_report([dict(events=self.events,consumable_prices=self.session_prices)]))
        lootpath=str(Path(path).with_suffix(''))+'-loot-values.csv'
        write_loot_csv(lootpath,loot_report([dict(events=self.events,loot_prices=self.session_loot_prices)]))
        messagebox.showinfo('Exported',f'{path}\n{rawpath}\n{costpath}\n{lootpath}')
    def save_session(self,quiet=False):
        if not self.session_id:return True
        self.last_archive_save=time.monotonic()
        try:
            if not self.archive:raise RuntimeError('Session archive is unavailable.')
            self.archive.save(self.session_id,'Session '+self.session_date.replace('T',' '),snapshot(self))
            return True
        except Exception as e:
            if quiet:self.append(f'WARNING: Session checkpoint failed: {e}')
            else:messagebox.showerror('Session save failed',f'{e}\nYour current session remains in memory. Retry or export CSV before closing.')
            return False
    def clear_deleted_session(self):
        # The stopped session can no longer be checkpointed or resurrected.
        self.session_id=None;self.session_date=None;self.session_end=None;self.session_complete=None
        self.started=None;self.ended=None;self.active_seconds=0;self.events=[];self.raw=[];self.totals.clear()
        self.sp_anchor=None;self.sp_live=False
        self.monster_kills={};self.monster_contexts=[];self.monster_counts_cache=None;self.monster_tracking=False
        self.kills=0;self.gaps=0;self.party_members=[];self.party_periods=[];self.party_cache=None;self.reviews=ReviewQueue()
        self.log.config(state='normal');self.log.delete('1.0','end');self.log.config(state='disabled')
        self.refresh_totals();self.refresh_reviews()
        self.dashboard.update_metrics(0,0,0,0);self.stats.set('No session')
        if hasattr(self,'progress_ring'):self.progress_ring.update_metrics('—','—','—','—')
        self.party_status.set(self.party_label('Next session',self.next_party_members))
        self.status.set('Session deleted. Start a new session when ready.')
    def open_history(self):
        self.navigate('history')
    def restore_session(self,id):
        if getattr(self,'update_busy',False):return False
        if self.running or self.pending:
            messagebox.showinfo('History','Stop tracking and wait for buffered OCR before opening a previous session.');return False
        if not self.save_session():return False
        try:
            r=self.archive.records()[id]
            if r['kind']!='original':raise ValueError('Only original sessions can be opened for review.')
            d=r['data'];events=[tuple(e) for e in d['events']];raw=[tuple(e) for e in d['raw']];reviews=review_queue(d);totals=totals_for(events)
        except Exception as e:messagebox.showerror('History',str(e));return False
        self.session_prices=clean_prices(d.get('consumable_prices',{}))
        self.session_loot_prices=clean_prices(d.get('loot_prices',{}))
        self.party_members=list(d.get('party_members',[]));self.party_periods=list(d.get('party_periods',[]));self.party_cache=None
        self.party_status.set(self.party_label('Saved session party',self.party_members))
        self.sp_anchor=clean_anchor(d.get('sp_anchor'));self.sp_live=False
        self.monster_kills=dict(d.get('monster_kills',{}));self.monster_contexts=list(d.get('monster_contexts',[]));self.monster_tracking=bool(d.get('monster_tracking',False));self.monster_counts_cache=None
        self.session_id=id;self.session_date=d['start'];self.session_end=d['end'];self.session_complete=d['complete'];self.active_seconds=d['seconds'];self.events=events;self.raw=raw;self.reviews=reviews;self.totals=totals;self.gaps=d['gaps'];self.started=time.monotonic();self.ended=self.started
        self.log.config(state='normal');self.log.delete('1.0','end');self.log.config(state='disabled')
        for ts,status,line in self.raw[-100:]:self.append(f'{status}: {line}')
        if self.review_win and self.review_win.winfo_exists():
            self.review_tree.delete(*self.review_tree.get_children());self.review_selected=None
        self.refresh_totals();self.refresh_reviews();self.status.set(f"Opened saved session: {r['name']}. Reviews will update the archive and merged reports.")
        return True
    def close(self):
        lock=getattr(self,'archive_backup_lock',None)
        if lock is not None and lock.locked():
            messagebox.showinfo('History backup','A history backup is in progress. Close after it finishes.',parent=self.root);return False
        if getattr(self,'selecting',False):return False
        if getattr(self,'update_busy',False):
            messagebox.showinfo('Update in progress','The update is being verified. Close after it finishes or reports an error.');return False
        if self.running or self.pending:
            if self.closing:return
            self.reset_request=None
            self.closing=True;self.start_btn.config(state='disabled');self.stop();self.status.set('Saving session — finishing buffered OCR before closing…');return
        if not self.save_session():
            if not messagebox.askyesno('Quit without saving','Session could not be saved. Close anyway? Unsaved changes will be lost.'):return False
        if getattr(self,'hud_opacity_save_job',None) is not None:self.flush_hud_opacity()
        if self.hud:self.hud.close()
        self.root.destroy();return True

def portable_self_test(report):
    """Run without opening a session or changing real calibration/history."""
    import json, sqlite3
    from PIL import ImageDraw, ImageFont
    output = Path(report)
    try:
        exe = configure_ocr()
        if not exe: raise RuntimeError('Tesseract not found')
        version = str(pytesseract.get_tesseract_version())
        if 'eng' not in pytesseract.get_languages(config=''):
            raise RuntimeError('English OCR language is missing')
        font = ImageFont.truetype(str(Path(os.environ['WINDIR']) / 'Fonts' / 'arial.ttf'), 36)
        image = Image.new('RGB', (440, 90), 'white')
        ImageDraw.Draw(image).text((16, 16), '221 XP and 9 SP', font=font, fill='black')
        result = pytesseract.image_to_string(image, config='--psm 7', timeout=15).strip()
        if result != '221 XP and 9 SP': raise RuntimeError(f'OCR smoke test mismatch: {result!r}')
        # Include actual small game glyphs, not just clean Arial text.
        from ocr_fixture import reward_mask, EXPECTED
        game_result=single_ocr(reward_mask())
        if game_result!=EXPECTED:raise RuntimeError(f'Game glyph OCR smoke test mismatch: {game_result!r}')
        root = tk.Tk(); root.withdraw(); root.update_idletasks(); root.destroy()
        with sqlite3.connect(':memory:') as db: db.execute('SELECT 1').fetchone()
        # Exercise the packaged archive modules without accessing real history.
        import tempfile
        from managed_backups import daily_backup
        from instance_lock import InstanceLease
        with tempfile.TemporaryDirectory(prefix='L2TrackerSmoke-') as folder:
            base=Path(folder)
            archive=Archive(base/'sessions.sqlite3')
            stamp='2026-01-01T00:00:00'
            record=dict(start=stamp,end=stamp,seconds=60,
                        events=[(stamp,'xp','You','XP / SP',100,5,'smoke')],
                        raw=[],reviews=[],next_review=1,gaps=0,complete=True)
            archive.save('smoke','Smoke test',record)
            lease=InstanceLease(archive.path)
            competitor=InstanceLease(archive.path)
            try:
                if not lease.acquire() or competitor.acquire():
                    raise RuntimeError('Archive instance lease smoke test failed')
            finally:
                competitor.release();lease.release()
            saved=daily_backup(archive.path,base/'session-backups')
            if saved is None:raise RuntimeError('Archive backup smoke test did not create a snapshot')
            copied=Archive(saved)
            if not copied.inspect()['ok'] or copied.summary('smoke')['totals']['You','XP / SP']!=100:
                raise RuntimeError('Archive backup smoke test mismatch')
            copied.save('smoke','Smoke test',dict(record,seconds=120))
            if copied.summary('smoke')['seconds']!=120 or archive.summary('smoke')['seconds']!=60:
                raise RuntimeError('Archive backup write isolation smoke test failed')
        with mss.mss() as capture:
            if not capture.monitors: raise RuntimeError('Screen capture unavailable')
        output.write_text(json.dumps({'ok': True, 'ocr': version, 'text': result, 'game_text': game_result,'archive_backup': True,'archive_lease': True,'app_version':VERSION,'channel':BUILD_CHANNEL}, indent=2), encoding='utf-8')
        return 0
    except Exception as exc:
        output.write_text(json.dumps({'ok': False, 'error': repr(exc)}, indent=2), encoding='utf-8')
        return 1

if __name__=='__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--self-test':
        sys.exit(portable_self_test(sys.argv[2]))
    if os.name=='nt':
        try:
            import ctypes; ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:pass
    # All current tracker processes share the archive, including portable
    # installations and update-channel switches. Self-tests bypass this lease.
    from instance_lock import InstanceLease
    lease=InstanceLease(settings.settings_path().with_name('sessions.sqlite3'))
    try:
        acquired=lease.acquire()
    except OSError as exc:
        if '--after-update' in sys.argv:sys.exit(1)
        root=tk.Tk();root.withdraw()
        messagebox.showerror('Session storage',f'Could not acquire the history lock: {exc}',parent=root)
        root.destroy();sys.exit(1)
    if not acquired:
        if '--after-update' in sys.argv:sys.exit(1)
        root=tk.Tk();root.withdraw()
        messagebox.showinfo('Tracker already running','Close the other tracker before opening another installation. Both use the same session history.',parent=root)
        root.destroy();sys.exit(1)
    setup_diagnostics()
    if TAHOMA_EXPERIMENT:initialise_tahoma()
    root=tk.Tk()
    def callback_error(exc,value,tb):
        diagnostic('Tk callback exception',exc_info=(exc,value,tb))
        messagebox.showerror('Tracker error',f'A control failed.\n\nDiagnostic log:\n{settings.settings_path().parent / "tracker-diagnostics.log"}\n\nTo open the folder, use Settings → Advanced → Open diagnostic folder.',parent=root)
    root.report_callback_exception=callback_error
    def open_tracker():
        try:configure_ocr()
        except Exception as e:
            root.withdraw();messagebox.showerror('OCR setup',str(e));root.destroy();return
        App(root)
    if getattr(sys,'frozen',False) and '--after-update' not in sys.argv:
        from startup_update import StartupUpdater
        startup=StartupUpdater(root,open_tracker)
    else:open_tracker()
    try:root.mainloop()
    finally:lease.release()
