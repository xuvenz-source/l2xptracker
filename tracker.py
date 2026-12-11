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
from review import ReviewQueue, ReviewGroups, candidates, review_fields, correction_message, effective_category, currency_message,native_suggestion
from history import Archive, new_id, now, snapshot, totals_for, review_queue, rate
from character_identity import clean_character
from target_tracking import validate_tracking
from target_calibration import preserve_calibration
from live_statistics import LiveStatistics, live_periods
from item_quantity import item_name_review_reason
from sweeper import claim as sweep_claim, hint as sweep_hint, consensus as sweep_consensus, native_tail as sweep_tail, wrapped_consensus
from capture_continuity import SweepCaptureBuffer
from chat_row_overlap import overlap
from table_updates import sync_rows, row_id, OwnedTableSnapshot
from consumable_costs import canonical_shot_name, key as cost_key, price as validate_price, activation_price, load_prices, save_prices, clean_prices, cost_report, cost_summary, money, write_cost_csv
from loot_values import load_loot_prices, save_loot_prices, loot_report, loot_summary, unit_label, write_loot_csv
from history_ui import HistoryWindow
from runtime_ocr import configure_ocr
from version import VERSION,BUILD_CHANNEL
from diagnostics import setup_diagnostics, diagnostic
from performance_stats import performance
from inbox_processing import drain_inbox
from presentation_guard import PresentationGuard
from worker_lifecycle import signal_end,discard_unread_jobs
from diagnostic_ui import DiagnosticActions
from appearance import Appearance, Dashboard, ProgressRing, PrestigeMark, save_appearance
from prestige_dashboard import PrestigeCards,PrestigeTrend,SessionPanel,RecentLoot,SidebarOrnament,DashboardLootSnapshot,DashboardSummaryCache,GrossRateFrame,set_text
from status_strip import StatusStrip
from resource_monitor import ResourceMonitor
from preferences import load_focus_pause, save_focus_pause, load_auto_update, save_auto_update, load_hud_opacity, save_hud_opacity, HUD_OPACITY_MIN, HUD_OPACITY_MAX, HUD_OPACITY_DEFAULT, load_hud_net_adena, save_hud_net_adena
from party_setup_ui import PartySetup
from update_ui import UpdateUI
from preferences import load_backup_retention,save_backup_retention,load_numeric_templates,save_numeric_templates,load_update_channel,save_update_channel
from numeric_templates import recognise as recognise_numeric, strict_adena, strict_reward
from chat_native import recognise as recognise_native_chat, recognise_small_shot, recognise_wisdom_chain, recognise_wisdom_necklace, recognise_blue_diamond_recipe, shot_mask_reader, reward_mask_reader, green_mask_reader
from small_reward import recognise as recognise_small_reward
from recognition_row_cache import result_reader
from experimental_tahoma import compare_chat,ENABLED as TAHOMA_EXPERIMENT,initialise as initialise_tahoma,active as tahoma_active,set_active as set_tahoma_active
from ocr_evidence import OcrEvidence, png as evidence_png, LINE_PROFILE, NUMERIC_PROFILE
from workspace_widgets import PageHeader,wrapped_label,fit_columns,reflow_controls,ResponsiveFields,bind_navigation_focus
from scroll_ui import ScrollPage,table_scroll
from player_ui import PlayerStatus
from region_editor import RegionEditor,OverlayRegionEditor,draft_regions,calibration_data,verified_auto_reading
from leveling import save_status,binding_for
from sp_forecast import clean_anchor
from hud_pair import HudPair,load_loot_position,load_main_position,load_vitals_position,load_position
from drop_targets import load as load_drop_targets
from drop_ui import DropEditor,CropWindow,OverlayCropWindow
import monster_library as monsters
from monster_ui import MonsterLibraryWindow,KillReviewWindow
from preferences import write_preference,load_diagnostics,read_bool,read_preferences
from vitals import DISPLAY_MODES,display_value
from vital_globes import globe_rectangles
from ornate_globe import render_globe
from hud_layout import WIDGETS, PRESETS, ROW_OPTIONS, PROGRESSION, LOOT, VITALS, MAIN_TOTALS, panel_config, main_config, row_choice, row_settings, clean as clean_hud, load as load_hud, save as save_hud, geometry as hud_geometry
from hud import rate_text
from chat_style import TEXT_SIZES, DEFAULT_COLOURS, CUSTOM_COLOURS, LABELS, load_style, save_style, validate_style, pixel_masks, row_group, row_palette_reader, row_palette_mask, row_alignment, aligned_rows, aligned_rows_reusing_baseline, bottom_clipped, stabilize_alignment
from consumable_overlap_audit import anchored_consumable_shift
from chat_capture_cadence import capture_interval,remaining_wait
from party import roster, display_rows as party_rows, summary_text as party_summary, load_current_party, remember_party


def parse(line):
    s = re.sub(r'\s+', ' ', line).strip(' .,;:|')
    # Only correct known word-level errors, never guess XP or SP digits.
    s = re.sub(r'^You haye (?=acquired |obtained |earned |used )', 'You have ', s, flags=re.I)
    # Observed personal Adena prefix typo. Limit correction to the complete
    # currency sentence, preserving every digit and rejecting damaged amounts.
    s = re.sub(r'^You heave (?=(?:obtained|earned|eamed) [0-9]+(?:,[0-9]{3})* Adena$)', 'You have ', s, flags=re.I)
    # Reserve the observed Sweeper syntax before the generic acquisition parser.
    if sweep_hint(s):return sweep_claim(s)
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
        if re.match(r'(?:Blessed\s+)?(?:Soulshot|Spiritshot)\s*:|Blessed\s+Spiritshot\s*-',item,re.I):
            item=canonical_shot_name(item)
            if item is None:return None
        if item: return ('consumable','You',item,1,0)
    return None


LEGACY_COLOUR_KINDS=('xp','adena','item','consumable')


def _colour_mask_channels(r,g,b,category,threshold,contrast):
    """Existing legacy hue policy, evaluated only for the requested category."""
    if category=='xp':
        strength=np.minimum(r,b)
        return (strength>threshold)&(strength-g>contrast)
    if category=='adena':
        strength=np.minimum(r,g)
        return (strength>threshold)&(strength-b>contrast)
    if category=='item':
        return (g>threshold)&(g-np.maximum(r,b)>contrast)
    if category=='consumable':
        return (b>threshold)&(g>threshold-50)&(np.minimum(g,b)-r>contrast)&(b-g>15)
    raise KeyError(category)


def colour_mask_for(rgb,category,threshold=140,contrast=75):
    r,g,b=np.moveaxis(rgb.astype(np.int16),-1,0)
    return _colour_mask_channels(r,g,b,category,threshold,contrast)


def colour_masks(rgb, threshold=140, contrast=75):
    r,g,b=np.moveaxis(rgb.astype(np.int16),-1,0)
    return {category:_colour_mask_channels(r,g,b,category,threshold,contrast)
            for category in LEGACY_COLOUR_KINDS}


def colour_category(rgb):
    masks=colour_masks(rgb)
    counts=sorted(((int(m.sum()),k) for k,m in masks.items()),reverse=True)
    if counts[0][0]<24 or counts[0][0]<2*counts[1][0]:return None
    return counts[0][1]


def _yellow_mask_channels(r,g,b):
    return (r>145)&(g>125)&(r-b>15)&(g-b>10)


def mask(rgb):
    return _yellow_mask_channels(*np.moveaxis(rgb.astype(np.int16),-1,0))


def rows_of(rgb,pitch):
    # The legacy union only needs one signed conversion and one temporary
    # colour mask at a time; preserve the original pixel union exactly.
    r,g,b=np.moveaxis(rgb.astype(np.int16),-1,0)
    m=_yellow_mask_channels(r,g,b)
    for category in LEGACY_COLOUR_KINDS:
        m |= _colour_mask_channels(r,g,b,category,140,75)
    n = len(m)//pitch
    return m[:n*pitch].reshape(n,pitch,m.shape[1])


def yellow_strength(rgb):
    r,g,b=np.moveaxis(rgb.astype(np.int16),-1,0)
    return np.minimum(r,g)-b


def row_images(rgb):
    # Isolate yellow loot text by colour contrast before thresholding.
    y=yellow_strength(rgb)
    yellow=(y>105)&(rgb[:,:,0]>155)&(rgb[:,:,1]>155)
    is_yellow=yellow.sum()>35
    if is_yellow:
        img=ocr_mask_image(y>105)
    else:
        img=ocr_mask_image(mask(rgb))
    return img,is_yellow


def ocr_mask_image(mask):
    """Black text on white, allocating uint8 directly instead of int64."""
    return np.where(mask,np.uint8(0),np.uint8(255))


def padded(im,scale=4,nearest=False):
    im=np.pad(im,((8,8),(12,12)),constant_values=255)
    return Image.fromarray(im).resize((im.shape[1]*scale,im.shape[0]*scale),Image.Resampling.NEAREST if nearest else Image.Resampling.LANCZOS)


def single_ocr(im,config='--psm 7',nearest=False):
    with performance.timed('chat_ocr_call'):
        return pytesseract.image_to_string(padded(im,nearest=nearest),config=config,timeout=5).strip()


def single_numeric_ocr(image,*,nearest=False):
    """Fixed numeric retry OCR on an already padded/scaled image.

    nearest describes the preparation mode for exact evidence replay.
    The runtime call still uses the original whitelist, PSM and timeout.
    """
    return pytesseract.image_to_string(image,config='--psm 8 -c tessedit_char_whitelist=0123456789',timeout=5).strip()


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
        reads.append(single_ocr(ocr_mask_image(m)))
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
        extra.append(single_ocr(ocr_mask_image(m),nearest=nearest))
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
        crop=ocr_mask_image(y>threshold)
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
    lines=[[] for _ in rows]
    # Yellow rows are deliberately omitted from the shared sheet and
    # always receive isolated reads. When every row is yellow there is
    # no batch hint to recover; avoid the blank sheet and OCR subprocess.
    # Mixed sheets retain their exact original dimensions and positions.
    if any(not is_yellow for _,is_yellow in processed):
        h,w=rows.shape[1:3]; step=h+28
        sheet=np.full((len(rows)*step+10,w+24),255,np.uint8)
        for i,(im,is_yellow) in enumerate(processed):
            if not is_yellow: sheet[14+i*step:14+i*step+h,12:12+w]=im
        scale=4
        big=Image.fromarray(sheet).resize((sheet.shape[1]*scale,sheet.shape[0]*scale),Image.Resampling.LANCZOS)
        data=pytesseract.image_to_data(big,config='--psm 6',output_type=pytesseract.Output.DICT,timeout=10)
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
            alt=single_ocr(ocr_mask_image(mask(row))); alt_event=parse(alt)
            if event and event==alt_event:
                yield ('line',first); continue
            yield ('uncertain',f'{first} [alternative: {alt}]'); continue
        if is_yellow and event and event[0]=='item' and re.search(r'\b(?:earned|eamed)\b',first,re.I):
            alt=single_ocr(ocr_mask_image(mask(row)))
            if parse(alt)==event:yield ('line',first)
            else:yield ('uncertain',f'{first} [alternative: {alt}]')
            continue
        if is_yellow and not event:
            alt=single_ocr(ocr_mask_image(mask(row))); alt_event=parse(alt)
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
        m=colour_mask_for(row,category,threshold,contrast)
        reads.append(single_ocr(ocr_mask_image(m),nearest=nearest))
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
                m=colour_mask_for(row,'xp',threshold,contrast)
                reads.append(read(ocr_mask_image(m)))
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

def check_xp_pixel_conflict(row,resolved,reads,*,_mask_for=None,_small_for=None):
    """Exact verified pixels may flag an OCR disagreement, never guess a value."""
    if not resolved or resolved[0]!='line':return resolved
    event=parse(resolved[1])
    if not event or event[0]!='xp':return resolved
    try:verified=strict_reward(row,'xp') if _mask_for is None else strict_reward(row,'xp',_mask_for=_mask_for)
    except Exception:
        diagnostic('XP pixel cross-check failed',exc_info=True);return resolved
    if verified is None:
        try:small=(_small_for() if _small_for is not None else
                   recognise_small_reward(row,'xp') if _mask_for is None else recognise_small_reward(row,'xp',_mask_for=_mask_for))
        except Exception:
            diagnostic('Small XP pixel cross-check failed',exc_info=True);small=None
        if small is None:return resolved
        verified=(small,None)
    values,_=verified
    xp,sp=event[3:5]
    if tuple(values)==(xp,sp):return resolved
    evidence=' | '.join(reads)+f' | verified pixel candidate: {values[0]} XP and {values[1]} SP'
    if values[1]==sp:return 'sp_partial',f'You have acquired {sp} SP; XP unknown. [XP conflict or unreadable: {evidence}]'
    if values[0]==xp:return 'xp_partial',f'You have acquired {xp} XP; SP unknown. [SP conflict: {evidence}]'
    return 'uncertain:xp',f'{resolved[1]} [XP pixel conflict: {evidence}]'

def adena_pixel_conflict(row,value,*,_mask_for=None,_layout_for=None,_shared_for=None):
    """Comparison only: never authorize a different Adena amount."""
    try:
        from chat_glyphs import reward_candidate
        candidate=(_shared_for() if _shared_for is not None else
                   reward_candidate(row,'adena') if _mask_for is None else reward_candidate(row,'adena',_mask_for=_mask_for))
        if candidate is not None:
            return candidate[0] if candidate!=(value,) else None
        from shared_item import partial_adena_pattern,partial_amount_conflict
        pattern=partial_adena_pattern(row) if _layout_for is None else partial_adena_pattern(row,_layout_for=_layout_for)
        if partial_amount_conflict(pattern,value):return pattern
    except Exception:
        diagnostic('Adena glyph cross-check failed; existing OCR unchanged',exc_info=True)
    return None

def recover_adena_digits(row,reads,read_number,*,_mask_for=None):
    """Conservative second opinion for known 6/8 and 7/slash ambiguities.

    Never accept a number from a guessed string. Require the complete
    personal earned-Adena word shapes and a strict match at both thresholds.
    Conflicts beyond 6/8 substitutions stay in review.
    """
    try:result=strict_adena(row) if _mask_for is None else strict_adena(row,_mask_for=_mask_for)
    except Exception:
        diagnostic('Adena digit verification failed',exc_info=True);return None
    if result is None:return None
    value,crop=result
    events=[e for text in reads if (e:=parse(text)) is not None]
    if any(e[0]!='adena' or e[1]!='You' for e in events):return None
    valid={e[3] for e in events}
    # Observed G/6 and dollar/5 damage only triggers independent verification.
    damaged=[]
    for text in reads:
        m=re.fullmatch(r'You have (?:earned|obtained|eamed) ([0-9G$]+) Adena[.,]?',text.strip(),re.I)
        if m and re.search(r'[G$]',m[1],re.I):damaged.append(m[1])
    if damaged:
        if valid-{value}:return None
        if not all(t.upper().replace('G','6').replace(chr(36),'5')==str(value) for t in damaged):return None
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

def recover_xp_slash(row,reads,read_number,*,_mask_for=None):
    # A slash is a trigger, not a digit vote. Only the complete verified Large
    # word/glyph shapes at both thresholds can propose an amount.
    damaged=[slash_reward_tokens(text) for text in reads]
    if not any(any(fields) for fields in damaged):return None
    try:result=strict_reward(row,'xp') if _mask_for is None else strict_reward(row,'xp',_mask_for=_mask_for)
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

def recover_wisdom_necklace(row,reads,*,_mask_for=None):
    """Recognise the complete necklace, never its Chain crafting material."""
    normalized=[re.sub(r'\s+',' ',r).strip(' .,;:|').casefold() for r in reads]
    pattern=r'you (?:have|haye|heave) obtained (?:necklace|hecklace) of wisdom'
    if len(normalized)!=3 or not all(re.fullmatch(pattern,r) for r in normalized):return None
    if not any(re.fullmatch(r'you (?:have|haye|heave) obtained necklace of wisdom',r) for r in normalized):return None
    if (recognise_wisdom_necklace(row) if _mask_for is None else recognise_wisdom_necklace(row,_mask_for=_mask_for)):return 'You have obtained Necklace of Wisdom.'
    return None

def recover_wisdom_chain(row,reads,*,_mask_for=None):
    """Require a verified full green pixel line and corroborating text.

    Only the observed spelling variations are permitted, and at least
    one read must contain the exact item name. Never infer quantity.
    """
    normalized=[re.sub(r'\s+',' ',r).strip(' .,;:|').casefold() for r in reads]
    pattern=r'you (?:have|haye|heave) obtained (?:necklace of (?:wisdom|yisdom)|hercklace of yisdom) chain'
    if len(normalized)!=3 or not all(re.fullmatch(pattern,r) for r in normalized):return None
    if not any(re.fullmatch(r'you (?:have|haye|heave) obtained necklace of wisdom chain',r) for r in normalized):return None
    if (recognise_wisdom_chain(row) if _mask_for is None else recognise_wisdom_chain(row,_mask_for=_mask_for)):return 'You have obtained Necklace of Wisdom Chain.'
    return None

def recover_blue_diamond_pixels(row,reads,*,_mask_for=None):
    """Require the exact native recipe line plus three observed full OCR names.

    No fuzzy item matching, guessed quantity or non-recipe conversion.
    """
    names={
        'you have obtained recipe: blue diamond necklace',
        'you have obtained recipe: blue ciamond necklace',
        'you have obtained recipe: blue giamiond necklace',
        'you have obtained recipe: blue ciameond weacklace',
    }
    normalized=[re.sub(r'\s+',' ',r).strip(' .,;:|').casefold() for r in reads]
    if len(normalized)!=3 or not all(n in names for n in normalized):return None
    if (recognise_blue_diamond_recipe(row) if _mask_for is None else recognise_blue_diamond_recipe(row,_mask_for=_mask_for)):return 'You have obtained Recipe: Blue Diamond Necklace.'
    return None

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

def _wrapped_sweeper_rows(prefix,continuation,colours,evidence):
    """Decode an already witnessed adjacent pair, preserving both raw rows."""
    votes=[[],[]];passes=[];locations=[];failed_attempts=[]
    for physical,(row,reads) in enumerate(zip((prefix,continuation),votes),1):
        palette_for=row_palette_reader(row,colours)
        for attempt,(tolerance,nearest) in enumerate(((40,False),(55,True),(30,False)),1):
            try:
                mask=row_palette_mask(palette_for,tolerance,('item',))
                if mask is None:
                    failed_attempts.append((physical,attempt,'no_mask'))
                    reads.append('');continue
                im=ocr_mask_image(mask)
                text=single_ocr(im,nearest=nearest)
            except Exception:
                # One failed pass must not discard this pair or later rewards.
                diagnostic('Wrapped Sweeper OCR pass failed',exc_info=True)
                failed_attempts.append((physical,attempt,'ocr_error'))
                reads.append('');continue
            reads.append(text)
            if evidence is not None:
                try:
                    passes.append((evidence_png(padded(im,nearest=nearest)),text,nearest,LINE_PROFILE))
                    locations.append((physical,attempt))
                except Exception:failed_attempts.append((physical,attempt,'image_error'))
    line=wrapped_consensus(*votes)
    event=sweep_claim(line) if line else None
    if event is not None and not item_name_review_reason(event):
        kind='line';performance.record_recognition('ocr')
    else:
        kind='uncertain:item';performance.record_recognition('review')
        joined=[(p or '(blank)')+' '+(c or '(blank)') for p,c in zip(*votes)]
        line=f'{joined[0]} [colour OCR: {" | ".join(joined[1:])} | native Sweeper suffix: adjacent verified rows]'
    if evidence is not None:
        # A two-row raw image is explicitly distinguishable by its height;
        # all six OCR images retain their original row-major order.
        kwargs={'accepted_item':tuple(event[1:4])} if kind=='line' else {}
        evidence.record(np.concatenate((prefix,continuation),axis=0),('item',),passes,kind,line,sweeper=True,row_count=2,
                        pass_locations=locations,failed_attempts=failed_attempts,**kwargs)
    return kind,line


def configured_ocr_rows(rows,colours,use_templates=False,evidence=None):
    """Respect shared colours: classify by text where a hue is not unique.

    Adjacent wrapped Sweeper rows may be paired only inside this capture.
    """
    rows=list(rows);skip_next=False
    flow=getattr(evidence,'consumable_flow',None)
    for index,row in enumerate(rows):
        if skip_next:
            skip_next=False;continue
        palette_for=row_palette_reader(row,colours)
        group=row_group(row,colours,_masks_for=palette_for)
        if not group or group==('other',):continue
        passes=[]
        strict_item=None
        strict_stack=None
        strict_number=None
        adena_conflict=None
        adena_checked=False
        partial_checked=False
        partial_claim=None
        partial_conflict=None
        shared_item=None
        shared_kind=None
        shared_layout_for=None
        shot_shadow=None
        shot_mask_for=(shot_mask_reader(row) if group==('consumable',) and colours['consumable'].upper()=='#00AAFF' else None)
        reward_kind=('xp' if group==('xp',) and colours['xp'].upper()=='#FF00FF' else
                     'adena' if 'adena' in group and set(group)<={'adena','item'} and colours['adena'].upper()=='#FFFF00' else None)
        reward_mask_for=reward_mask_reader(row,reward_kind) if reward_kind else None
        # The early Small attempt and post-OCR XP cross-check must see the
        # same exact candidate. Cache normal abstentions as well as matches;
        # a failed call can still be retried by the established fallback.
        small_for=None;shared_reward_for=None;native_reward_for=None
        if reward_kind:
            # Only the existing experimental recognition opt-in admits the
            # additional exact paired cash fallback. XP and stable unchanged.
            small_for=result_reader(lambda:recognise_small_reward(
                row,reward_kind,_mask_for=reward_mask_for,
                **({'allow_observed_adena':True} if reward_kind=='adena' and tahoma_active() else {})))
            native_reward_for=result_reader(lambda:recognise_native_chat(row,reward_kind,_mask_for=reward_mask_for))
            def shared_reward():
                from chat_glyphs import reward_candidate
                return reward_candidate(row,reward_kind,_mask_for=reward_mask_for)
            shared_reward_for=result_reader(shared_reward)
        green_mask_for=green_mask_reader(row) if group==('item',) and colours['item'].upper()=='#00FF00' else None
        reads=[]
        # Exact text parsing is deterministic. Keep only a row-local
        # memo: duplicate OCR strings still count as separate votes.
        parsed_events={}
        def parsed_text(text):
            if text not in parsed_events:parsed_events[text]=parse(text)
            return parsed_events[text]
        suffix_name=None
        suffix_recipient=None
        suffix_checked=False
        def verified_item_suffix():
            nonlocal suffix_name,suffix_recipient,suffix_checked
            if not suffix_checked:
                suffix_checked=True
                if use_templates and tahoma_active() and group==('item',) and colours['item'].upper()=='#00FF00':
                    try:
                        from party_item_suffix import recognise_details
                        details=recognise_details(row) if green_mask_for is None else recognise_details(row,_mask_for=green_mask_for)
                        if details:suffix_name,suffix_recipient=details
                    except Exception:diagnostic('Party item suffix comparison failed',exc_info=True)
            return suffix_name
        def read(im,nearest=False):
            result=single_ocr(im,nearest=nearest)
            if evidence is not None:
                try:passes.append((evidence_png(padded(im,nearest=nearest)),result,nearest,LINE_PROFILE))
                except Exception:pass
            return result
        def item_fields_conflict(event):
            nonlocal partial_checked,partial_claim,partial_conflict
            if not event or event[0]!='item' or shared_item is not None or not shared_kind:
                return False
            if not use_templates or not tahoma_active():return False
            if not partial_checked:
                partial_checked=True
                try:
                    from shared_item import partial_item_fields
                    with performance.timed('recognition_shared_stack_partial'):
                        partial_claim=partial_item_fields(row,shared_kind,_layout_for=shared_layout_for)
                except Exception:
                    diagnostic('Partial stack verification failed; existing OCR unchanged',exc_info=True)
                if partial_claim is not None:
                    from experimental_tahoma import count
                    count('shared_item_partial_candidate')
                    if partial_claim[1] is not None:count('shared_stack_partial_candidate')
            from shared_item import partial_item_conflict
            reason=partial_item_conflict(partial_claim,event)
            if reason is None:return False
            if not partial_conflict:
                from experimental_tahoma import count
                count('shared_item_partial_conflict_'+reason)
                if partial_claim[1] is not None and reason in ('recipient','quantity'):
                    count('shared_stack_partial_conflict')
                partial_conflict=reason
            return True
        def partial_description():
            recipient,number,words=partial_claim
            details=[]
            if number is not None:details.append(f'native partial stack: {recipient}, quantity {number}')
            else:details.append(f'native partial recipient: {recipient}')
            if words:details.append('native partial words: '+' '.join(word or '?' for word in words))
            return ' | '.join(details)
        def report(kind,text,engine='ocr'):
            # Defence in depth for every recovery path. A matching native
            # candidate cannot authorize a known damaged spelling either.
            event=parsed_text(text) if kind in ('line','template_line') else None
            reason=item_name_review_reason(event)
            if item_fields_conflict(event):
                kind='uncertain:item'
                text=f'{reads[0] or "(blank)"} [colour OCR: {" | ".join(x or "(blank)" for x in reads[1:])} | {partial_description()}]' if reads else text
            if reason:
                if tahoma_active():
                    from experimental_tahoma import count
                    count('item_name_review_'+reason)
                kind='uncertain:item'
                if reads and not partial_conflict:
                    text=f'{reads[0] or "(blank)"} [colour OCR: {" | ".join(x or "(blank)" for x in reads[1:])}]'
            if kind.startswith('uncertain'):engine='review'
            elif kind in ('xp_partial','sp_partial'):engine='partial'
            performance.record_recognition(engine)
            if flow is not None:flow.observe_outcome(group,kind,event,engine)
            if strict_item is not None or strict_stack is not None:
                try:
                    from experimental_tahoma import count
                    from shared_item import shadow_ocr_outcome
                    # Comparison only: never change kind, text or engine.
                    strict=strict_item if strict_item is not None else strict_stack
                    prefix='shared_item_strict_' if strict_item is not None else 'shared_stack_strict_'
                    outcome=('review' if kind.startswith('uncertain') else
                             'agree' if kind in ('line','template_line') and parsed_text(text)==parsed_text(strict) else 'disagree')
                    count(prefix+outcome)
                    count(prefix+'ocr_'+shadow_ocr_outcome(shared_item,reads))
                except Exception:
                    diagnostic('Strict item outcome comparison failed; existing recognition unchanged',exc_info=True)
            # Evidence-only composition comparison, after the final row
            # decision. Only the calibrated shared-item fallback path;
            # never use a stale rejected event as an accepted control.
            if (evidence is not None and use_templates and tahoma_active()
                    and shared_kind in ('item','adena')
                    and (kind=='uncertain:item' or
                         kind in ('line','template_line') and event is not None
                         and event[0]=='item' and event[1]=='You' and event[3]==1)):
                try:
                    from experimental_tahoma import compare_native_item_composition
                    compare_native_item_composition(row,shared_kind,
                        None if kind=='uncertain:item' else tuple(event[1:4]),
                        _layout_for=shared_layout_for)
                except Exception:
                    diagnostic('Native composition comparison failed; recognition unchanged',exc_info=True)
            # Explicit green stack diagnostics use OCR/pooled quantity
            # hints only for scheduling; independent pixel readers never
            # receive them. Preserve the singular comparison cohort.
            if evidence is not None and use_templates and tahoma_active() and shared_kind=='item':
                try:
                    from native_stack_shadow import eligible
                    if eligible(kind,event,reads,shared_item):
                        from experimental_tahoma import compare_native_stack_composition
                        compare_native_stack_composition(row,
                            None if kind=='uncertain:item' else tuple(event[1:4]),
                            _layout_for=shared_layout_for)
                except Exception:
                    diagnostic('Native stack comparison failed; recognition unchanged',exc_info=True)
            # Observe the new prefix-only reader on unresolved personal
            # green singular acquisitions, after all credit decisions.
            if (evidence is not None and use_templates and tahoma_active()
                    and kind=='uncertain:item' and shared_kind=='item'
                    and shared_item is not None and shared_item[1][0]=='implicit'
                    and shared_item[1][1][0]=='You' and shared_item[1][1][2]==1
                    and strict_item is None):
                try:
                    from experimental_tahoma import compare_item_context
                    compare_item_context(row,shared_item[1][1],_layout_for=shared_layout_for)
                except Exception:
                    diagnostic('Context item comparison failed; recognition unchanged',exc_info=True)
            # Yellow singular acquisitions have a separate reviewed-shape
            # shadow. Run only with evidence, exact calibrated colour, and
            # a withheld item or accepted personal singular control. The
            # earlier shared layout and reward masks are reused when present.
            if (evidence is not None and use_templates and tahoma_active()
                    and reward_kind=='adena' and strict_item is None
                    and (kind=='uncertain:item' or
                         kind in ('line','template_line') and event is not None
                         and event[0]=='item' and event[1]=='You' and event[3]==1)):
                try:
                    from experimental_tahoma import compare_reviewed_yellow_name
                    from shared_item import item_layout_reader
                    layout_for=shared_layout_for
                    if layout_for is None:
                        layout_for=item_layout_reader(row,'adena',
                            _masks_for=lambda:(reward_mask_for(v) for v in (180,195)))
                    compare_reviewed_yellow_name(row,None if kind=='uncertain:item' else tuple(event[1:4]),
                                                 _layout_for=layout_for)
                except Exception:
                    diagnostic('Reviewed yellow name comparison failed; recognition unchanged',exc_info=True)
            if (evidence is not None and use_templates and tahoma_active()
                    and kind=='uncertain:consumable' and shot_mask_for is not None
                    and shot_shadow is None):
                try:
                    from experimental_tahoma import compare_shot_tokens
                    compare_shot_tokens(row,_mask_for=shot_mask_for)
                except Exception:
                    diagnostic('Blue token review comparison failed; recognition unchanged',exc_info=True)
            if shot_shadow is not None:
                try:
                    from experimental_tahoma import count
                    expected=parsed_text(shot_shadow[1])
                    actual=parsed_text(text) if kind in ('line','template_line') else None
                    if kind.startswith('uncertain'):outcome='review'
                    elif expected is None or actual!=expected:outcome='disagree'
                    elif engine in ('native','small','numeric'):outcome='native_agree'
                    else:outcome='ocr_agree'
                    count('shared_shot_shadow_'+outcome)
                except Exception:
                    diagnostic('Blue glyph comparison failed; recognition unchanged',exc_info=True)
            if strict_number is not None:
                try:
                    from experimental_tahoma import count
                    from shared_item import shadow_number_outcome
                    count('shared_stack_number_ocr_'+shadow_number_outcome(shared_item,reads))
                    if evidence is not None:
                        from shared_item import shadow_prefix_number_outcome
                        count('shared_stack_number_prefix_audit_'+shadow_prefix_number_outcome(shared_item,reads))
                except Exception:
                    diagnostic('Strict stack number comparison failed; recognition unchanged',exc_info=True)
            if evidence is not None and shared_kind=='adena' and shared_item is not None and shared_item[1][0]=='explicit':
                try:
                    from shared_item import shadow_stack_corroboration
                    from experimental_tahoma import count
                    count('shared_stack_full_corroboration_'+shadow_stack_corroboration(shared_item,strict_stack,reads))
                except Exception:
                    diagnostic('Full stack corroboration audit failed; recognition unchanged',exc_info=True)
            if tahoma_active():
                native_kind=reward_kind
                if native_kind:
                    expected=None
                    if kind in ('line','template_line'):
                        pattern=r'You have acquired (\d+) XP and (\d+) SP\.' if native_kind=='xp' else r'You have (?:earned|obtained) (\d+) Adena\.'
                        m=re.fullmatch(pattern,text.strip(),re.I)
                        if m:expected=tuple(map(int,m.groups()))
                    compare_chat(row,native_kind,expected,_mask_for=reward_mask_for,_shared_for=shared_reward_for,_baseline_for=native_reward_for)
                    if use_templates and evidence is not None and (expected is not None or kind=='uncertain:'+native_kind or native_kind=='xp' and kind in ('xp_partial','sp_partial')):
                        from experimental_tahoma import compare_paired_reward
                        compare_paired_reward(row,native_kind,expected,_mask_for=reward_mask_for)
            if evidence is not None:
                if kind=='line' and engine=='ocr' and event and event[0]=='item':
                    evidence.record(row,group,passes,kind,text,accepted_item=tuple(event[1:4]),**({'sweeper':True} if sweep_claim(text)==event else {}))
                elif (kind=='line' and engine=='ocr' or kind=='template_line') and event and event[0]=='adena':
                    evidence.record(row,group,passes,kind,text,accepted_adena=(event[1],event[3]))
                else:evidence.record(row,group,passes,kind,text,**({'sweeper':True} if kind=='uncertain:item' and (sweep_hint(text.split(' [',1)[0]) or 'native Sweeper suffix:' in text or any(sweep_hint(x) for x in reads)) else {}))
            return kind,text
        # Exact personal green acquisition witnesses never infer recipients,
        # quantities, or damaged item names from a partial line.
        if use_templates and tahoma_active() and group==('item',) and colours['item'].upper()=='#00FF00':
            try:
                from verified_rewards_06330 import recognise as verified_item
                with performance.timed('recognition_exact_item'):
                    witnessed=verified_item(row,'item') if green_mask_for is None else verified_item(row,'item',_mask_for=green_mask_for)
                if witnessed is not None:
                    event=parsed_text(witnessed)
                    if event and event[0]=='item' and event[1]=='You' and event[3]==1:
                        from experimental_tahoma import count
                        count('verified_personal_item_native')
                        yield report('template_line',witnessed,'native');continue
            except Exception:
                diagnostic('Exact personal item verification failed; using OCR',exc_info=True)
        # Exact Small reward masks are restricted to the native configured
        # colours and the existing opt-in. No generated digits are trusted.
        if use_templates:
            small_kind=reward_kind
            if small_kind:
                try:
                    with performance.timed('recognition_small'):
                        small=small_for()
                        if small is None and small_kind=='xp' and tahoma_active():
                            from xp_exact17 import recognise_fallback
                            small,suffix=recognise_fallback(row,_mask_for=reward_mask_for)
                            if small is not None:
                                from experimental_tahoma import count
                                count('small_xp_'+suffix)
                except Exception:
                    diagnostic('Small reward verification failed; using established OCR path',exc_info=True);small=None
                if small is not None:
                    line=f'You have acquired {small[0]} XP and {small[1]} SP.' if small_kind=='xp' else f'You have earned {small[0]} Adena.'
                    yield report('template_line',line,'small');continue
                if tahoma_active():
                    try:
                        from verified_rewards_06330 import recognise as verified_reward
                        with performance.timed('recognition_small'):
                            witnessed=verified_reward(row,small_kind,_mask_for=reward_mask_for)
                    except Exception:
                        diagnostic('Verified reward replay failed; using established OCR',exc_info=True);witnessed=None
                    if witnessed is not None:
                        event=parsed_text(witnessed)
                        if event and event[1]=='You' and event[3]>0 and (event[0]==small_kind or small_kind=='adena' and event[0]=='item'):
                            from experimental_tahoma import count
                            count('verified_reward_06330_'+event[0])
                            yield report('template_line',witnessed,'small');continue
        # Fast path is restricted to the exact calibrated reward colours and
        # verified word shapes. Any uncertainty uses the established OCR path.
        if use_templates:
            kind=reward_kind
            if kind:
                try:
                    with performance.timed('recognition_numeric'):result=recognise_numeric(row,kind,_mask_for=reward_mask_for)
                except Exception:
                    diagnostic('Numeric template recognition failed; using standard OCR',exc_info=True);result=None
                if result is not None:
                    if kind=='xp':yield report('template_line',f'You have acquired {result[0]} XP and {result[1]} SP.','numeric')
                    else:yield report('template_line',f'You have earned {result[0]} Adena.','numeric')
                    continue
        # Exact verified blue D-grade full line; a use is one activation,
        # not the number of shots consumed. Other grades remain on OCR.
        if use_templates and tahoma_active() and group==('consumable',) and colours['consumable'].upper()=='#00AAFF':
            try:
                from shared_consumable import candidate_details
                from experimental_tahoma import count
                with performance.timed('recognition_shared_consumable'):
                    shot_shadow=candidate_details(row,_mask_for=shot_mask_for)
                count('shared_shot_shadow_candidate' if shot_shadow is not None else 'shared_shot_shadow_abstain')
                if shot_shadow is not None:
                    count('shared_shot_strict_'+('error' if shot_shadow[2] is None else 'candidate' if shot_shadow[2] else 'abstain'))
                    # Only the previously observed exact nine-row D-grade
                    # spelling is authorized here. Other candidates remain
                    # comparison-only and use the established paths.
                    if shot_shadow[0]=='Use Soulshot: D-Grade.' and shot_shadow[3]==9:
                        count('shared_d_grade_native')
                        yield report('template_line',shot_shadow[1],'native');continue
            except Exception:
                diagnostic('Native D-grade verification failed; using OCR',exc_info=True)
        # Authorize only complete, exact paired Spiritshot witnesses, never
        # a pooled grade candidate or a general No/Ho spelling correction.
        if use_templates and tahoma_active() and group==('consumable',) and colours['consumable'].upper()=='#00AAFF':
            try:
                from verified_rewards_06330 import recognise as verified_reward
                from experimental_tahoma import count
                with performance.timed('recognition_exact_consumable'):
                    witnessed=verified_reward(row,'shot',_mask_for=shot_mask_for)
                if witnessed is not None:
                    event=parsed_text(witnessed)
                    if event and event[0]=='consumable' and event[1]=='You' and event[3]==1:
                        count('shared_spiritshot_exact_native')
                        yield report('template_line',witnessed,'native');continue
            except Exception:
                diagnostic('Exact Spiritshot verification failed; using OCR',exc_info=True)
        # Separate native-size libraries for obtained-Adena, XP and No Grade
        # Soulshots. Retain the older Large recogniser and all OCR fallbacks.
        if use_templates:
            native_kind=reward_kind or ('shot' if shot_mask_for is not None else None)
            if native_kind:
                try:
                    with performance.timed('recognition_native'):
                        native=(native_reward_for() if native_reward_for is not None else
                                recognise_native_chat(row,native_kind,_mask_for=shot_mask_for if native_kind=='shot' else reward_mask_for))
                except Exception:
                    diagnostic('Native chat recognition failed; using OCR',exc_info=True);native=None
                if native is not None:
                    line=(f'You have acquired {native[0]} XP and {native[1]} SP.' if native_kind=='xp' else
                          f'You have obtained {native[0]} Adena.' if native_kind=='adena' else 'Use Soulshot: No Grade.')
                    yield report('template_line',line,'native');continue
        # Quest rewards share the cash hue in some clients. The words, not
        # the hue alone, distinguish an earned item from an Adena amount.
        allowed=set(group)
        if 'adena' in allowed:allowed.add('item')
        performance.record_ocr_fallback()
        shared_item=None
        shared_kind=('item' if group==('item',) and colours['item'].upper()=='#00FF00' else
                     'adena' if 'adena' in group and set(group)<={'adena','item'} and colours['adena'].upper()=='#FFFF00' else None)
        if use_templates and tahoma_active() and shared_kind:
            try:
                from shared_item import item_candidate_details,item_layout_reader,item_mask_reader
                from experimental_tahoma import count
                # Yellow loot and native Adena use exactly the same inclusive
                # RGB mask; never share the differently calibrated green hue.
                masks_for=(lambda:(reward_mask_for(v) for v in (180,195))) if shared_kind=='adena' else (lambda:(green_mask_for(v) for v in (230,250))) if green_mask_for is not None else item_mask_reader(row,shared_kind)
                shared_layout_for=item_layout_reader(row,shared_kind,_masks_for=masks_for)
                with performance.timed('recognition_shared_item'):
                    shared_item,item_reason=item_candidate_details(row,shared_kind,_masks_for=masks_for)
                count('shared_item_'+shared_kind+('_candidate' if shared_item else '_abstain'))
                if shared_item is None:
                    count('shared_item_'+shared_kind+'_reason_'+item_reason)
                if shared_item is not None:
                    try:
                        from shared_item import strict_item_candidate,strict_stack_checks
                        with performance.timed('recognition_shared_item_strict'):
                            if shared_item[1][0]=='explicit':
                                strict_stack,strict_number=strict_stack_checks(row,shared_kind,shared_item,_layout_for=shared_layout_for)
                                count('shared_stack_number_candidate' if strict_number is not None else 'shared_stack_number_abstain')
                            else:
                                strict_item=strict_item_candidate(row,shared_kind,shared_item,_layout_for=shared_layout_for)
                        if shared_item[1][0]=='explicit':
                            count('shared_stack_strict_candidate' if strict_stack else 'shared_stack_strict_abstain')
                        else:
                            count('shared_item_strict_candidate' if strict_item else 'shared_item_strict_abstain')
                        # Bounded abstention diagnostics only. Distinguish
                        # missing common segmentation from ambiguity, and
                        # prefix vs quantity vs item-name failures.
                        if strict_item is None and strict_stack is None:
                            try:
                                from shared_item import strict_failure_reason
                                prefix='shared_stack_strict_reason_' if shared_item[1][0]=='explicit' else 'shared_item_strict_reason_'
                                with performance.timed('recognition_shared_item_diagnosis'):
                                    reason=strict_failure_reason(row,shared_kind,shared_item,_layout_for=shared_layout_for)
                                count(prefix+reason)
                            except Exception:
                                diagnostic('Strict abstention diagnosis failed; recognition unchanged',exc_info=True)
                    except Exception:
                        count('shared_item_strict_error')
                        diagnostic('Strict item comparison failed; existing recognition unchanged',exc_info=True)
            except Exception:
                diagnostic('Shared item candidate failed; using established OCR',exc_info=True)
        sweep_pixel=None
        if group==('item',) and colours['item'].upper()=='#00FF00':
            try:sweep_pixel=sweep_tail(row)
            except Exception:diagnostic('Sweeper suffix comparison failed',exc_info=True)
        if sweep_pixel=='by using' and index+1<len(rows):
            next_row=rows[index+1]
            try:
                adjacent=(next_row.shape==row.shape and row_group(next_row,colours)==('item',)
                          and sweep_tail(next_row)=='continuation')
            except Exception:
                diagnostic('Wrapped Sweeper adjacency check failed',exc_info=True);adjacent=False
            if adjacent:
                # Consume both physical rows once even if recognition is uncertain.
                # Do not carry a pending prefix across batches, pauses or gaps.
                skip_next=True
                yield _wrapped_sweeper_rows(row,next_row,colours,evidence)
                continue
        for tolerance,nearest in ((40,False),(55,True),(30,False)):
            m=row_palette_mask(palette_for,tolerance,group)
            if m is None:
                if flow is not None:flow.observe_outcome(group,None,None,None)
                break
            text=read(ocr_mask_image(m),nearest=nearest)
            reads.append(text)
            if 'item' in allowed and (sweep_pixel or any(sweep_hint(x) for x in reads)):
                # Source must agree as well as the quantity and recipient.
                # A wrapped prefix/continuation is not a complete reward.
                if sweep_pixel not in ('by using','continuation') and group==('item',) and sweep_consensus(reads):
                    yield report('line',reads[0]);break
                continue
            e=parsed_text(text)
            # Default beige also includes ordinary skill and status messages.
            # Ignore clean, non-target lines instead of flooding the review queue.
            if len(reads)==1 and 'other' in group and not e and not (
                xp_like(text) or adena_like(text) or re.search(r'\b(?:obtained|use|used)\b',text,re.I)
                and not re.match(r'You use\b',text,re.I)):
                break
            valid=[x for text in reads if (x:=parsed_text(text)) and x[0] in allowed and x[3]>0]
            if len(valid)>=2 and len(set(valid))==1 and valid[0][0]!='xp' and not (valid[0][0]=='item' and any(currency_message(x) for x in reads)):
                if shared_item is not None:
                    from shared_item import agrees
                    if not agrees(shared_item,valid[0]):
                        count('shared_item_pixel_conflict')
                        continue
                if (valid[0][0]=='adena' and use_templates and tahoma_active()
                        and 'adena' in group and set(group)<={'adena','item'}
                        and colours['adena'].upper()=='#FFFF00'):
                    if not adena_checked:
                        adena_checked=True
                        adena_conflict=adena_pixel_conflict(row,valid[0][3],_mask_for=reward_mask_for,_layout_for=shared_layout_for,_shared_for=shared_reward_for)
                        if adena_conflict is not None:
                            from experimental_tahoma import count
                            count('shared_adena_pixel_conflict')
                    if adena_conflict is not None:continue
                if valid[0][0]=='item':
                    suffix=verified_item_suffix()
                    if suffix and (valid[0][2]!=suffix or valid[0][3]!=1 or (suffix_recipient and valid[0][1].casefold()!=suffix_recipient.casefold())):continue
                    if item_fields_conflict(valid[0]):continue
                    reason=item_name_review_reason(valid[0])
                    if reason:
                        # Do not short-circuit on correlated OCR typos;
                        # collect the third reading and keep the raw votes.
                        if len(reads)==3 and tahoma_active():
                            from experimental_tahoma import count
                            count('item_name_review_'+reason)
                        continue
                    from item_quantity import requires_verification,verified_quantity
                    if requires_verification(reads):
                        try:
                            confirmed=verified_quantity(reads,valid[0],row if group==('item',) and colours['item'].upper()=='#00FF00' else None)
                        except Exception:
                            diagnostic('Item quantity verification failed; retaining review',exc_info=True);confirmed=False
                        # A provisional stack needs all three readings;
                        # malformed or conflicting quantities go to review.
                        if not confirmed:continue
                        if shared_item is not None and shared_item[1][0]=='explicit':
                            count('shared_item_stack_pixel_agree')
                yield report('line',next(text for text in reads if parsed_text(text)==valid[0]))
                break
        else:
            if 'item' in allowed and (sweep_pixel or any(sweep_hint(x) for x in reads)):
                # Preserve OCR alternatives and the exact suffix hint. No
                # joining across rows until capture continuity is verified.
                note=' | native Sweeper suffix: '+sweep_pixel if sweep_pixel else ''
                yield report('uncertain:item',f'{reads[0] if reads else "(blank)"} [colour OCR: {" | ".join(reads[1:])}{note}]');continue
            # This rule is limited to an unshared, configured consumable hue.
            # Shared beige chat and ordinary messages must never trigger it.
            if group==('consumable',) and colours['consumable'].upper()=='#00AAFF':
                # Even when experimental templates are disabled, a failed
                # OCR row may use the exact Small full-line verifier. Never
                # override an independently parsed different consumable.
                # Observed malformed names can parse as generic consumables.
                # Ignore only these exact verified aliases,
                # and only when the complete two-mask verifier succeeds.
                conflicting=any(e!=('consumable','You','Soulshot: No Grade',1,0)
                                and not re.fullmatch(r'Use (?:Seulshot: Wo Grade|Soulshet: (?:Noe?|Wo) Grade)',re.sub(r'\s+',' ',text).strip(' .,;:|'),re.I)
                                for text in reads if (e:=parsed_text(text)) is not None)
                if not conflicting:
                    try:
                        with performance.timed('recognition_fallback'):small_match=recognise_small_shot(row,_mask_for=shot_mask_for)
                    except Exception:
                        diagnostic('Small Soulshot verification failed; using OCR',exc_info=True);small_match=False
                    if small_match:
                        yield report('template_line','Use Soulshot: No Grade.','recovery');continue
                recovered=recover_no_grade_soulshot(reads)
                if recovered is not None:
                    yield report('line',recovered,'recovery')
                    continue
            # An independently witnessed item suffix cannot repair an
            # unknown character name. Keep all recipient readings in review.
            suffix=verified_item_suffix()
            if suffix and not any(currency_message(x) for x in reads):
                recipient_note=f' | native partial recipient: {suffix_recipient}' if suffix_recipient else ''
                review=f'{reads[0] or "(blank)"} [colour OCR: {" | ".join(x or "(blank)" for x in reads[1:])} | native partial words: {suffix}{recipient_note}]'
                yield report('uncertain:item',review);continue
            # Shared yellow and green loot candidates require independent
            # text corroboration, and must not override an OCR cash claim.
            if shared_item is not None and not any(currency_message(x) for x in reads):
                from shared_item import corroborated,corroborated_spelling,corroborated_apostrophe,agrees
                candidate=corroborated(shared_item,reads)
                spelling=False
                if candidate is None:
                    candidate=corroborated_spelling(shared_item,reads)
                    spelling=candidate is not None
                apostrophe=False
                if candidate is None:
                    candidate=corroborated_apostrophe(shared_item,reads)
                    apostrophe=candidate is not None
                if candidate is not None and agrees(shared_item,parsed_text(candidate)):
                    if shared_item[1][0]=='implicit':
                        count('shared_item_'+shared_kind+'_recovery')
                        if spelling:count('shared_item_spelling_recovery')
                        if apostrophe:count('shared_item_apostrophe_recovery')
                        yield report('template_line',candidate,'recovery');continue
            paired_stack_for=None
            # Full yellow stack recovery is restricted to the experimental
            # native colour and three unanimous complete OCR claims. It
            # never repairs item names, quantities, verbs or recipients.
            if use_templates and tahoma_active() and shared_kind=='adena' and not any(currency_message(x) for x in reads):
                try:
                    from shared_item import recover_strict_yellow_stack,yellow_stack_reader
                    paired_stack_for=yellow_stack_reader(row,_layout_for=shared_layout_for)
                    with performance.timed('recognition_shared_stack_recovery'):
                        recovered_stack=recover_strict_yellow_stack(row,reads,shared_item,strict_stack,_paired_for=paired_stack_for)
                    if recovered_stack is not None:
                        event=parsed_text(recovered_stack)
                        if event and event[0]=='item' and event[1]=='You' and event[3]>=2 and not item_name_review_reason(event) and not item_fields_conflict(event):
                            from experimental_tahoma import count
                            count('shared_stack_strict_recovery')
                            yield report('template_line',recovered_stack,'recovery');continue
                except Exception:
                    diagnostic('Strict yellow stack recovery failed; retaining established review',exc_info=True)
            # Item/loot hues only; a cash or other-message row cannot vote.
            if 'item' in group and set(group)<={'item','adena'} and not any(currency_message(x) for x in reads):
                if group==('item',) and colours['item'].upper()=='#00FF00':
                    try:
                        from item_words import recover_item_words
                        with performance.timed('recognition_fallback'):
                            chain=(recover_item_words(row,reads) or recover_wisdom_chain(row,reads) or recover_wisdom_necklace(row,reads) or recover_blue_diamond_pixels(row,reads)) if green_mask_for is None else (
                                recover_item_words(row,reads,_mask_for=green_mask_for) or recover_wisdom_chain(row,reads,_mask_for=green_mask_for) or
                                recover_wisdom_necklace(row,reads,_mask_for=green_mask_for) or recover_blue_diamond_pixels(row,reads,_mask_for=green_mask_for))
                    except Exception:
                        diagnostic('Item pixel verification failed; using OCR',exc_info=True);chain=None
                    if shared_item is not None:
                        from shared_item import agrees
                        if chain is not None and not agrees(shared_item,parsed_text(chain)):
                            chain=None
                    if chain is not None:
                        yield report('template_line',chain,'recovery');continue
                recipe=recover_blue_diamond_recipe(reads)
                if recipe is not None:
                    if shared_item is None or agrees(shared_item,parsed_text(recipe)):
                        yield report('line',recipe,'recovery')
                        continue
            def read_number(crop,nearest):
                # Use the same isolated digits and sixfold scaling as
                # the screenshot benchmark; no replacement of / with 7.
                im=ocr_mask_image(crop)
                # Match the verified benchmark's compact white margin.
                im=np.pad(im,((6,6),(8,8)),constant_values=255)
                image=Image.fromarray(im).resize((im.shape[1]*6,im.shape[0]*6),Image.Resampling.NEAREST if nearest else Image.Resampling.LANCZOS)
                text=single_numeric_ocr(image,nearest=nearest)
                if evidence is not None:
                    try:passes.append((evidence_png(image),text,nearest,NUMERIC_PROFILE))
                    except Exception:pass
                return text
            if adena_conflict is None and shared_item is None and 'adena' in group and set(group)<={'adena','item'} and colours['adena'].upper()=='#FFFF00':
                recovered=recover_adena_digits(row,reads,read_number,_mask_for=reward_mask_for)
                if recovered is not None:
                    yield report('template_line',f'You have earned {recovered} Adena.','recovery')
                    continue
            if 'xp' in group and (len(group)==1 or any(xp_like(x) for x in reads)):
                resolved=configured_xp_resolution(row,reads,read=read if evidence is not None else None)
                if (not resolved or resolved[0]!='line') and group==('xp',) and colours['xp'].upper()=='#FF00FF':
                    recovered=recover_xp_slash(row,reads,read_number,_mask_for=reward_mask_for)
                    if recovered is not None:
                        yield report('template_line',f'You have acquired {recovered[0]} XP and {recovered[1]} SP.','recovery')
                        continue
                if group==('xp',) and colours['xp'].upper()=='#FF00FF':resolved=check_xp_pixel_conflict(row,resolved,reads,_mask_for=reward_mask_for,_small_for=small_for)
                if resolved:yield report(*resolved);continue
            targets=[k for k in group if k!='other']
            if 'adena' in targets and 'item' not in targets:
                if any((e:=parsed_text(text)) and e[0]=='item' for text in reads):targets.append('item')
            parsed={e[0] for text in reads if (e:=parsed_text(text)) and e[0] in targets}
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
            if adena_conflict is not None:
                label='native partial amount' if isinstance(adena_conflict,str) else 'native pixel candidate'
                review_text=review_text[:-1]+f' | {label}: {adena_conflict} Adena]'
            if partial_conflict:
                review_text=review_text[:-1]+f' | {partial_description()}]'
            if shared_item is not None:
                # Preserve both the native candidate and every OCR reading.
                # Conflicting quantities must remain uncounted until review.
                review_text=review_text[:-1]+' | native pixel candidate: '+shared_item[0]+']'
                if not cash and category in (None,'adena','item'):category='item'
            elif use_templates and tahoma_active() and shared_kind=='adena' and not cash:
                try:
                    from shared_item import strict_yellow_review_hint
                    with performance.timed('recognition_shared_stack_review'):
                        hint=strict_yellow_review_hint(row,reads,_paired_for=paired_stack_for)
                    if hint:
                        review_text=review_text[:-1]+' | native pixel candidate: '+hint+']'
                        if category in (None,'adena','item'):category='item'
                except Exception:
                    diagnostic('Strict stack review hint failed; retaining raw OCR',exc_info=True)
            yield report('uncertain:'+category if category else 'uncertain',review_text)


class App(DiagnosticActions):
    def __init__(self,root):
        self.root=root; root.title(f'L2 Legacy Farming Tracker — v{VERSION} {BUILD_CHANNEL.title()} Portable'); root.geometry('1320x840'); root.minsize(1040,660)
        self.appearance=Appearance(root)
        prefs=read_preferences()
        self.pause_on_blur=load_focus_pause(snapshot=prefs);self.auto_update=load_auto_update(snapshot=prefs);self.settings_win=None
        self.hud_opacity=load_hud_opacity(snapshot=prefs);self.hud_opacity_save_job=None
        self.hud_net_adena=load_hud_net_adena(snapshot=prefs);self.hud_config=load_hud(snapshot=prefs);self.drop_config=load_drop_targets();self.monster_library=monsters.load();self.monster_kills={};self.monster_contexts=[];self.monster_counts_cache=None;self.monster_tracking=False
        self.default_prices=load_prices();self.session_prices=dict(self.default_prices);self.consumable_report=cost_report([])
        self.default_loot_prices=load_loot_prices();self.session_loot_prices=dict(self.default_loot_prices);self.loot_report=loot_report([]);self.loot_rows={}
        self.region=None; self.target=None; self.active_seconds=0.0; self.selecting=False; self.pitch=tk.StringVar(value='18'); self.status=tk.StringVar(value='Select the system-message panel and use Auto-fit chat.'); self.stats=tk.StringVar(value='No session'); self.events=[]; self.totals=Counter(); self.inbox=queue.Queue(); self.running=False; self.started=None; self.ended=None; self.gaps=0; self.pending=0; self.raw=[]; self.run_id=0
        self.party_members=[]; self.next_party_members=load_current_party(); self.party_periods=[];self.party_cache=None; self.kills=0; self.update_busy=False
        self.sp_anchor=None;self.sp_live=False
        self.session_character=None; self.session_character_changed=False
        self.target_tracking=None;self.target_timeline=None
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
                loot=Hud(preferred=load_loot_position(snapshot=prefs),on_move=self.queue_loot_hud_move,opacity=self.hud_opacity,on_settings=lambda:self.queue_panel_settings('loot'),name_suffix='_loot',on_select_loot=self.queue_select_loot)
                self.hud=HudPair(self.hud,loot)
                self.hud.main=Hud(preferred=load_main_position(snapshot=prefs),on_move=lambda pos:self.inbox.put(('main_hud_move',pos)),on_pause=self.queue_hud_pause,opacity=self.hud_opacity,on_reset=self.queue_hud_reset,on_settings=self.queue_hud_settings,name_suffix='_main',on_panel_toggle=self.queue_panel_toggle)
                self.hud.vitals=Hud(preferred=load_vitals_position(snapshot=prefs),on_move=lambda pos:self.inbox.put(('vitals_hud_move',pos)),opacity=self.hud_opacity,on_settings=lambda:self.queue_panel_settings('vitals'),name_suffix='_vitals')
                for kind in VITALS:
                    self.hud.globes[kind]=GlobeHud(preferred=load_position(kind+'_globe_position',snapshot=prefs),on_move=lambda pos,k=kind:self.inbox.put((k+'_globe_move',pos)),opacity=self.hud_opacity,name_suffix='_'+kind+'_globe')
                self.hud.configure_layout(self.hud_config)
            except Exception as e:
                self.disable_failed_hud_setup(e)
        self.player=PlayerStatus(self)
        self.archive_backup_lock=threading.Lock()
        try: self.archive=Archive()
        except Exception as e: messagebox.showerror("Session storage",f"Could not open session history: {e}")
        header=ttk.Frame(root,padding=(20,15,20,6));header.pack(fill='x')
        ttk.Label(header,text='SESSION INTELLIGENCE',style='Eyebrow.TLabel').pack(side='left')
        self.sidebar_hint=tk.StringVar(value='')
        ttk.Label(header,textvariable=self.sidebar_hint,style='Muted.TLabel').pack(side='left',padx=12)
        self.header_status=tk.StringVar(value=self.header_text(self.appearance.theme))
        ttk.Label(header,textvariable=self.header_status,style='Muted.TLabel').pack(side='right')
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
        self.sidebar_collapsed=read_bool('sidebar_collapsed',False,snapshot=prefs)
        self.sidebar_toggle=ttk.Button(self.sidebar,style='Compact.TButton',command=self.toggle_sidebar);self.sidebar_toggle.pack(fill='x',pady=(0,6))
        self.sidebar_toggle.bind('<Enter>',lambda e:self.sidebar_hint.set('Expand sidebar' if self.sidebar_collapsed else 'Collapse sidebar'))
        self.sidebar_toggle.bind('<Leave>',lambda e:self.sidebar_hint.set(''))
        self.sidebar_toggle.bind('<FocusIn>',lambda e:self.sidebar_hint.set('Expand sidebar' if self.sidebar_collapsed else 'Collapse sidebar'))
        self.sidebar_toggle.bind('<FocusOut>',lambda e:self.sidebar_hint.set(''))
        brand=self.sidebar_brand=ttk.Frame(self.sidebar,style='Sidebar.TFrame');brand.pack(fill='x',pady=(3,10))
        PrestigeMark(brand,self.appearance).pack(side='left',padx=(3,7))
        identity=ttk.Frame(brand,style='Sidebar.TFrame');identity.pack(side='left')
        ttk.Label(identity,text='L2 Tool',style='SidebarBrand.TLabel').pack(anchor='w')
        ttk.Label(identity,text='LINEAGE II TRACKER',style='SidebarSub.TLabel').pack(anchor='w')
        self.sidebar_caption=ttk.Label(self.sidebar,text='WORKSPACE',style='SidebarCaption.TLabel',padding=(8,4));self.sidebar_caption.pack(anchor='w',pady=(0,4))
        from workspace_navigation import SECTIONS
        self.content_workspace=ttk.Frame(self.workspace)
        self.section_bar=ttk.Frame(self.content_workspace,padding=(8,3,12,6))
        self.section_bar.pack(fill='x')
        self.tabs=ttk.Notebook(self.content_workspace,style='Workspace.TNotebook')
        self.pages={};self.nav_buttons={};self.nav_labels={}
        self.section_children={};self.section_frames={};self.section_last={}
        self.current_section=None
        for shortcut,(group,label,icon,pages) in enumerate(SECTIONS,1):
            button=ttk.Button(self.sidebar,text=self.nav_caption(group),width=18,style='Nav.TButton',command=lambda k=group:self.navigate_section(k))
            hint=f'{label} (Alt+{shortcut})'
            button.bind('<Enter>',lambda e,t=hint:self.sidebar_hint.set(t))
            button.bind('<Leave>',lambda e:self.sidebar_hint.set(''))
            button.bind('<FocusIn>',lambda e,t=hint:self.sidebar_hint.set(t))
            button.bind('<FocusOut>',lambda e:self.sidebar_hint.set(''))
            button.pack(fill='x',pady=1);self.nav_buttons[group]=button
            strip=ttk.Frame(self.section_bar)
            self.section_frames[group]=strip
            self.section_last[group]=pages[0][0]
            for key,child_label in pages:
                page=ttk.Frame(self.tabs,padding=(8,5,12,8));self.pages[key]=page
                self.tabs.add(page,text=child_label)
                self.nav_labels[key]=child_label
                child=ttk.Button(strip,text=child_label,style='SectionNav.TButton',command=lambda k=key:self.navigate(k))
                child.pack(side='left',padx=(0,5));self.section_children[key]=child
            bind_navigation_focus({key:self.section_children[key] for key,_ in pages})
        bind_navigation_focus(self.nav_buttons,vertical=True)
        self.nav_buttons['dashboard'].state(['selected'])
        self.session_state=tk.StringVar(value='Idle');self.session_clock=tk.StringVar(value='00:00:00')
        self.sidebar_local=ttk.Label(self.sidebar,text='LOCAL TRACKING',style='SidebarSub.TLabel',padding=(8,7));self.sidebar_local.pack(side='bottom',anchor='w')
        self.sidebar_state=ttk.Label(self.sidebar,textvariable=self.session_state,style='SidebarCaption.TLabel',padding=(8,7),wraplength=180);self.sidebar_state.pack(side='bottom',anchor='w')
        self.sidebar_ornament=SidebarOrnament(self.sidebar,self.appearance);self.sidebar_ornament.pack(side='bottom',fill='x',pady=(8,0))
        self.sidebar_search=ttk.Button(self.sidebar,text='Search commands  Ctrl+K',style='Nav.TButton',command=self.open_command_search);self.sidebar_search.pack(fill='x',pady=(8,0))
        self.sidebar_search.bind('<Enter>',lambda e:self.sidebar_hint.set('Search commands (Ctrl+K)'))
        self.sidebar_search.bind('<Leave>',lambda e:self.sidebar_hint.set(''))
        self.sidebar_search.bind('<FocusIn>',lambda e:self.sidebar_hint.set('Search commands (Ctrl+K)'))
        self.sidebar_search.bind('<FocusOut>',lambda e:self.sidebar_hint.set(''))
        self.apply_sidebar_layout()
        root.bind('<Control-k>',self.command_shortcut)
        for number,(group,_,_,_) in enumerate(SECTIONS,1):
            root.bind(f'<Alt-Key-{number}>',lambda e,k=group:self.section_shortcut(k),add='+')
        self.dashboard_scroll=ScrollPage(self.pages['dashboard']);self.dashboard_scroll.pack(fill='both',expand=True)
        overview=self.dashboard_scroll.content
        top=PageHeader(overview,'Dashboard','Your current farming session at a glance.');top.pack(fill='x',pady=(0,10))
        ttk.Label(top.actions,textvariable=self.session_state,style='Live.TLabel').pack(side='right')
        self.dashboard=PrestigeCards(overview);self.dashboard.pack(fill='x',pady=(0,6))
        middle=ttk.Frame(overview);middle.pack(fill='x',pady=(0,6))
        middle.columnconfigure(0,weight=3);middle.columnconfigure(1,weight=1,minsize=224)
        main=ttk.Frame(middle);main.grid(row=0,column=0,sticky='nsew',padx=(0,8))
        self.trend=PrestigeTrend(main,self.appearance);self.trend.pack(fill='x',pady=(0,6))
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
        lower=ttk.Frame(overview);lower.pack(fill='x',pady=(0,6));lower.columnconfigure(0,weight=1,uniform='lower');lower.columnconfigure(1,weight=1,uniform='lower')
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
        lower.bind('<Configure>',lambda e:self.reflow_card_pair(lower,farm,drops,e.width))
        pair.bind('<Configure>',lambda e:self.reflow_card_pair(pair,self.progress_ring,self.recent_loot,e.width))
        summary=ttk.Label(overview,textvariable=self.stats,wraplength=720,padding=(0,3,0,12),style='Muted.TLabel');summary.pack(fill='x')
        summary.bind('<Configure>',lambda e:summary.configure(wraplength=max(100,e.width-8)))
        progression_scroll=ScrollPage(self.pages['progression']);progression_scroll.pack(fill='both',expand=True)
        progression=progression_scroll.content
        PageHeader(progression,'Progression','Experience, levels and skill points.').pack(fill='x',pady=(0,10))
        self.player.build_dashboard(progression)
        row=ttk.Frame(progression);row.pack(fill='x',pady=8)
        ttk.Button(row,text='Set level / XP %',command=self.open_quick_player_progress).pack(side='left')
        ttk.Button(row,text='Use automatic OCR',command=self.enable_player_ocr).pack(side='left',padx=5)
        ttk.Button(row,text='Player settings',command=lambda:self.open_settings_section('Player status')).pack(side='left',padx=5)
        loot_scroll=ScrollPage(self.pages['loot']);loot_scroll.pack(fill='both',expand=True)
        dash=loot_scroll.content
        PageHeader(dash,'Loot & Adena','Recorded acquisitions, item values and consumable expenses.').pack(fill='x',pady=(0,6))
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
        ttk.Button(loot_header,text='Price library →',command=lambda:self.navigate('price_library'),style='Compact.TButton').pack(side='right',padx=5)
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
        ttk.Button(cost_controls,text='Price library →',command=lambda:self.navigate('price_library')).pack(side='left',padx=6)
        wrapped_label(usage,text='Counts are activations, not physical units. Enter combined cost, or unit price × units (e.g. 8 x 2).').pack(fill='x',pady=3)
        cost_table=ttk.Frame(usage);cost_table.pack(fill='x')
        self.consumable_tree=ttk.Treeview(cost_table,columns=('item','uses','unit','cost'),show='headings',height=4,selectmode='browse')
        for c,label,w in [('item','Consumable',310),('uses','Activations',90),('unit','Adena / activation',145),('cost','Known cost',130)]:
            self.consumable_tree.heading(c,text=label);self.consumable_tree.column(c,width=w,anchor='w' if c=='item' else 'e',stretch=c=='item')
        self.consumable_tree.bind('<Double-1>',self.edit_consumable_cost)
        table_scroll(cost_table,self.consumable_tree)
        self.cost_status=tk.StringVar(value='No recorded consumable costs.')
        ttk.Label(dash,textvariable=self.cost_status,style='Muted.TLabel',wraplength=870).pack(fill='x',pady=(3,0))
        activity=self.pages['activity']
        PageHeader(activity,'Activity log','Filter displayed messages without changing recorded events or exports.').pack(fill='x',pady=(0,10))
        log_controls=ttk.Frame(activity,style='Page.Toolbar.TFrame',padding=(8,5));log_controls.pack(fill='x',pady=(0,6))
        ttk.Label(log_controls,text='Show:',style='Page.Caption.TLabel').pack(side='left',padx=(0,6))
        self.activity_filter=tk.StringVar(value='All messages')
        log_filter=ttk.Combobox(log_controls,textvariable=self.activity_filter,values=tuple(self.ACTIVITY_FILTERS),state='readonly',width=21);log_filter.pack(side='left')
        log_filter.bind('<<ComboboxSelected>>',self.filter_activity_log)
        log_frame=ttk.Frame(activity);log_frame.pack(fill='both',expand=True)
        self.log=tk.Text(log_frame,height=12,wrap='word',state='disabled')
        log_scroll=ttk.Scrollbar(log_frame,orient='vertical',command=self.log.yview);self.log.configure(yscrollcommand=log_scroll.set)
        log_scroll.pack(side='right',fill='y');self.log.pack(fill='both',expand=True)
        self.filter_activity_log()
        self.diagnostics_enabled=load_diagnostics(snapshot=prefs)
        self.resource_monitor=ResourceMonitor(self.diagnostics_enabled)
        self.telemetry=StatusStrip(root,self);self.telemetry.pack(side='bottom',fill='x')
        bottom=ttk.Frame(root,padding=(12,3,12,7));bottom.pack(side='bottom',fill='x')
        self.workspace.pack(fill='both',expand=True,padx=(12,8),pady=(0,4))
        self.content_workspace.pack(side='left',fill='both',expand=True)
        self.tabs.pack(fill='both',expand=True)
        self.sync_navigation('dashboard')
        status_label=ttk.Label(bottom,textvariable=self.status,wraplength=600,style='Status.TLabel');status_label.pack(side='left',fill='x',expand=True)
        status_label.bind('<Configure>',lambda e:status_label.configure(wraplength=max(100,e.width-8)))
        self.updates=UpdateUI(self,bottom)
        self.pitch.trace_add('write',self.pitch_changed)
        self.build_settings(self.pages['settings'],snapshot=prefs)
        self.tabs.bind('<<NotebookTabChanged>>',self.page_changed)
        self.appearance.restyle(root)
        root.after(100,self.tick);root.after(25,self.hud_tick);root.protocol('WM_DELETE_WINDOW',self.close)
        if self.archive:root.after(1500,self.schedule_archive_backup)
    @staticmethod
    def reflow_card_pair(container,first,second,width):
        stacked=width<480
        if getattr(container,'_stacked_cards',None)==stacked:return
        container._stacked_cards=stacked
        container.columnconfigure(0,weight=1,uniform='' if stacked else 'pair')
        container.columnconfigure(1,weight=0 if stacked else 1,uniform='' if stacked else 'pair')
        first.grid_configure(row=0,column=0,padx=(0,0 if stacked else 4))
        second.grid_configure(row=1 if stacked else 0,column=0 if stacked else 1,
                              padx=(0 if stacked else 4,0),pady=(6,0) if stacked else 0)

    def nav_caption(self,key):
        from workspace_navigation import primary_caption
        return primary_caption(key,self.sidebar_collapsed,len(self.reviews.pending))
    def navigate_section(self,group):
        self.navigate(self.section_last[group])
    def section_shortcut(self,group):
        if not self.update_busy and not self.selecting:
            self.navigate_section(group)
        return 'break'
    def open_target_history_workspace(self):
        if self.update_busy or not self.archive:return
        self.navigate('target_history')
    def apply_sidebar_layout(self):
        collapsed=self.sidebar_collapsed
        self.sidebar_toggle.configure(text='»' if collapsed else '«  Collapse sidebar',width=5 if collapsed else 18)
        for key,button in self.nav_buttons.items():
            button.configure(text=self.nav_caption(key),width=5 if collapsed else 18,style='Rail.TButton' if collapsed else 'Nav.TButton')
        self.sidebar_search.configure(text='⌕' if collapsed else 'Search commands  Ctrl+K',width=5 if collapsed else 18,style='Rail.TButton' if collapsed else 'Nav.TButton')
        for widget in (self.sidebar_brand,self.sidebar_caption,self.sidebar_local,self.sidebar_state,self.sidebar_ornament):widget.pack_forget()
        if not collapsed:
            first=self.nav_buttons['dashboard']
            self.sidebar_brand.pack(fill='x',pady=(3,10),before=first)
            self.sidebar_caption.pack(anchor='w',pady=(0,4),before=first)
            self.sidebar_local.pack(side='bottom',anchor='w')
            self.sidebar_state.pack(side='bottom',anchor='w')
            self.sidebar_ornament.pack(side='bottom',fill='x',pady=(8,0))
    def toggle_sidebar(self):
        self.sidebar_collapsed=not self.sidebar_collapsed
        self.apply_sidebar_layout()
        try:write_preference('sidebar_collapsed',self.sidebar_collapsed)
        except OSError as exc:self.status.set('Sidebar preference not saved: '+str(exc))
    def navigation_commands(self):
        commands=[(label,lambda k=key:self.navigate(k)) for key,label in self.nav_labels.items() if key!='kill_review']
        commands.append(('Monster reviews',self.open_monster_reviews))
        from workspace_navigation import SECTIONS
        for group,label,_,_ in SECTIONS:
            if label not in {name for name,_ in commands} and label!='Settings':
                commands.append((label,lambda k=group:self.navigate_section(k)))
        commands.extend((('Session history',lambda:self.navigate('history')),
                         ('Party',lambda:self.navigate('party')),
                         ('Reviews',lambda:self.navigate('review')),
                         ('Settings',lambda:self.navigate('settings')),
                         ('Target / kill tracker',self.open_target_history_command)))
        for section in self.settings_scroll:
            commands.append((section+' settings',lambda s=section:self.open_settings_section(s)))
        commands.append(('Game capture settings',lambda:self.open_settings_section('Tracking')))
        commands.append(('Chat recognition settings',lambda:self.open_settings_section('Recognition')))
        from workspace_navigation import SETTINGS_GROUPS
        existing={label for label,_ in commands}
        for _,entries in SETTINGS_GROUPS:
            for key,caption in entries:
                label=caption+' settings'
                if key in self.settings_scroll and label not in existing:
                    commands.append((label,lambda k=key:self.open_settings_section(k)))
                    existing.add(label)
        commands.append(('Expand sidebar' if self.sidebar_collapsed else 'Collapse sidebar',self.toggle_sidebar))
        return commands
    @staticmethod
    def matching_commands(commands,query):
        words=query.casefold().split()
        return [(label,cmd) for label,cmd in commands if all(word in label.casefold() for word in words)]
    def open_target_history_command(self):
        self.open_target_history_workspace()
    def command_shortcut(self,event=None):
        self.open_command_search()
        return 'break'
    def run_navigation_command(self,window,command):
        if self.update_busy or self.selecting:return False
        window.destroy()
        command()
        return True
    def dismiss_command_search(self,window,previous_focus):
        window.destroy()
        if previous_focus is not None and not self.update_busy and not self.selecting:
            try:
                if previous_focus.winfo_exists() and previous_focus.winfo_viewable():
                    previous_focus.focus_set()
            except tk.TclError:pass
        return 'break'
    def open_command_search(self):
        if self.update_busy or self.selecting:return
        old=getattr(self,'command_window',None)
        if old and old.winfo_exists():
            old.deiconify();old.lift();self.command_entry.focus_set()
            return
        previous_focus=self.root.focus_get()
        win=self.command_window=tk.Toplevel(self.root);win.title('Quick navigation');win.transient(self.root);win.geometry('430x360');win.minsize(300,240)
        frame=ttk.Frame(win,padding=14);frame.pack(fill='both',expand=True)
        ttk.Label(frame,text='Quick navigation',style='Title.TLabel').pack(anchor='w',pady=(0,5))
        query=tk.StringVar(master=win);entry=self.command_entry=ttk.Entry(frame,textvariable=query);entry.pack(fill='x',pady=(0,8))
        results=ttk.Frame(frame);results.pack(fill='both',expand=True)
        items=tk.Listbox(results,exportselection=False,activestyle='none')
        scroll=ttk.Scrollbar(results,orient='vertical',command=items.yview);items.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right',fill='y');items.pack(side='left',fill='both',expand=True)
        hint=tk.StringVar(master=win)
        wrapped_label(frame,textvariable=hint).pack(fill='x',pady=(6,0))
        matches=[]
        commands=self.navigation_commands()
        def search(*_):
            matches[:]=self.matching_commands(commands,query.get());items.delete(0,'end')
            for label,_ in matches:items.insert('end',label)
            if matches:
                items.selection_set(0);items.activate(0);items.see(0)
                hint.set(f'{len(matches)} commands · ↑ ↓ Navigate · Enter Open · Esc Close')
            else:hint.set('No matching commands. Try a different search.')
        def choose(*_):
            sel=items.curselection()
            if sel and sel[0]<len(matches):
                self.run_navigation_command(win,matches[sel[0]][1])
            return 'break'
        def choose_pointer(event):
            if matches:
                index=items.nearest(event.y);bounds=items.bbox(index)
                if bounds and bounds[1]<=event.y<bounds[1]+bounds[3]:
                    items.selection_clear(0,'end');items.selection_set(index)
                    return choose()
            return 'break'
        def move(delta):
            if matches:
                sel=items.curselection();i=max(0,min(len(matches)-1,(sel[0] if sel else 0)+delta));items.selection_clear(0,'end');items.selection_set(i);items.activate(i);items.see(i)
            return 'break'
        def dismiss(*_):
            return self.dismiss_command_search(win,previous_focus)
        trace=query.trace_add('write',search)
        def cleanup(event):
            if event.widget is not win:return
            try:query.trace_remove('write',trace)
            except tk.TclError:pass
            if self.command_window is win:
                self.command_window=None;self.command_entry=None
            matches.clear();commands.clear()
        win.bind('<Destroy>',cleanup,add='+')
        entry.bind('<Down>',lambda e:move(1));entry.bind('<Up>',lambda e:move(-1))
        win.bind('<Return>',choose);win.bind('<Escape>',dismiss);items.bind('<Double-1>',choose_pointer)
        win.bind('<Control-k>',self.command_shortcut)
        win.protocol('WM_DELETE_WINDOW',dismiss)
        self.appearance.restyle(win);search();entry.focus_set()
    def navigate(self,key):
        if not self.update_busy:
            self.tabs.select(self.pages[key]);self.sync_navigation(key)
    def sync_navigation(self,key):
        from workspace_navigation import group_for
        active=group_for(key)
        if active is None:return
        self.section_last[active]=key
        for name,button in self.nav_buttons.items():
            state='selected' if name==active else '!selected'
            if not button.instate([state]):button.state([state])
        if self.current_section!=active:
            if self.current_section is not None:self.section_frames[self.current_section].pack_forget()
            self.section_frames[active].pack(fill='x')
            self.current_section=active
        for name,button in self.section_children.items():
            state='selected' if name==key else '!selected'
            if not button.instate([state]):button.state([state])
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
        elif key=='target_history':
            if not self.archive:return
            if self.session_id and not self.save_session():return
            if self.history_window is None:self.history_window=HistoryWindow(self,self.pages['history'])
            from target_history_ui import TargetHistoryWindow
            current=getattr(self.history_window,'target_history_window',None)
            if current is None or not current.win.winfo_exists():
                self.history_window.target_history_window=TargetHistoryWindow(self.history_window,self.pages['target_history'])
            else:current.refresh()
        elif key=='review':self.build_reviews()
        elif key=='monsters':
            if not getattr(self,'monster_window',None):self.monster_window=MonsterLibraryWindow(self,self.pages['monsters'])
            else:self.monster_window.sync_reward_mode()
        elif key=='item_library':
            if not getattr(self,'item_library_page',None):
                from item_library_ui import ItemLibraryPage
                self.item_library_page=ItemLibraryPage(self.pages['item_library'],self.refresh_history_artwork)
                self.item_library_page.pack(fill='both',expand=True)
                self.appearance.restyle(self.pages['item_library'])
            else:self.item_library_page.refresh()
        elif key=='price_library':
            if not getattr(self,'price_library_page',None):
                from price_library_ui import PriceLibraryPage
                self.price_library_page=PriceLibraryPage(self.pages['price_library'],self.read_price_defaults,self.write_price_defaults)
                self.price_library_page.pack(fill='both',expand=True)
                self.appearance.restyle(self.pages['price_library'])
            else:self.price_library_page.refresh()
        elif key=='kill_review':self.build_monster_reviews()
        elif key=='party':
            if not getattr(self,'party_setup_window',None):self.party_setup_window=PartySetup(self,self.pages['party'])
            else:self.party_setup_window.refresh_observed()
    def read_price_defaults(self,consumable):
        return dict(self.default_prices if consumable else self.default_loot_prices)
    def write_price_defaults(self,consumable,values):
        if self.update_busy:raise RuntimeError('Cannot change defaults during an application update.')
        if consumable:
            save_prices(values);self.default_prices=dict(values)
        else:
            save_loot_prices(values);self.default_loot_prices=dict(values)
        self.status.set('Default prices saved for future sessions. Current and saved sessions are unchanged.')
    def refresh_history_artwork(self):
        history=getattr(self,'history_window',None)
        if history is None:return
        history.inventory.reload_artwork()
        target=getattr(history,'target_history_window',None)
        if target is not None and target.win.winfo_exists():
            target.grid.reload_icons();target.render_loot()
    def open_settings(self):
        self.navigate('settings')
    def open_settings_section(self,label):
        if self.update_busy or getattr(self,'selecting',False) or label not in self.settings_scroll:return
        self.navigate('settings');self.settings_tabs.select(self.settings_scroll[label])
        self.sync_settings_navigation()
    def sync_settings_navigation(self,*_):
        active=self.settings_tabs.select()
        for label,button in self.settings_buttons.items():
            selected=str(self.settings_scroll[label])==active
            state='selected' if selected else '!selected'
            if not button.instate([state]):button.state([state])
            if selected and hasattr(self,'settings_choice'):
                caption=self.settings_captions[label]
                if self.settings_choice.get()!=caption:self.settings_choice.set(caption)
    def choose_settings_section(self,*_):
        label=next((key for key,caption in self.settings_captions.items()
                    if caption==self.settings_choice.get()),None)
        if label is not None:self.open_settings_section(label)
        self.sync_settings_navigation()
    def reflow_settings_index(self,width):
        if width<=1:return
        # Reserve enough space for the settings form, scaled with the native index.
        compact=width<self.settings_index.winfo_reqwidth()+max(440,self.settings_index.winfo_reqwidth()*2)
        if compact==self.settings_compact:return
        self.settings_compact=compact
        if compact:
            self.settings_index.pack_forget()
            self.settings_compact_bar.pack(side='top',fill='x',before=self.settings_tabs,pady=(0,6))
        else:
            self.settings_compact_bar.pack_forget()
            self.settings_index.pack(side='left',fill='y',before=self.settings_tabs)
        self.sync_settings_navigation()
    def build_settings(self,win,*,snapshot=None):
        if snapshot is None:snapshot=read_preferences()
        PageHeader(win,'Settings','Capture, overlays, appearance and application preferences.').pack(fill='x',pady=(0,10))
        from workspace_navigation import SETTINGS_GROUPS
        layout=ttk.Frame(win);layout.pack(fill='both',expand=True)
        index=self.settings_index=ttk.Frame(layout,padding=(0,0,8,0));index.pack(side='left',fill='y')
        self.settings_compact=False
        self.settings_captions={key:caption for _,entries in SETTINGS_GROUPS for key,caption in entries}
        self.settings_compact_bar=ttk.Frame(layout)
        ttk.Label(self.settings_compact_bar,text='Preferences:').pack(side='left',padx=(0,6))
        self.settings_choice=tk.StringVar(master=win)
        self.settings_picker=ttk.Combobox(self.settings_compact_bar,textvariable=self.settings_choice,
                                         values=tuple(self.settings_captions.values()),state='readonly',width=24)
        self.settings_picker.pack(side='left',fill='x',expand=True)
        self.settings_picker.bind('<<ComboboxSelected>>',self.choose_settings_section)
        settings_tabs=self.settings_tabs=ttk.Notebook(layout,style='Workspace.TNotebook')
        settings_tabs.pack(side='left',fill='both',expand=True)
        self.settings_scroll={};self.settings_buttons={}
        for heading,entries in SETTINGS_GROUPS:
            ttk.Label(index,text=heading,style='Muted.TLabel').pack(anchor='w',pady=(7,3))
            for label,caption in entries:
                page=ScrollPage(settings_tabs,padding=8);settings_tabs.add(page,text=caption)
                self.settings_scroll[label]=page
                button=ttk.Button(index,text=caption,style='SettingsNav.TButton',
                    command=lambda name=label:self.open_settings_section(name))
                button.pack(fill='x',pady=(0,3));self.settings_buttons[label]=button
        bind_navigation_focus(self.settings_buttons,vertical=True)
        settings_tabs.bind('<<NotebookTabChanged>>',self.sync_settings_navigation,add='+')
        layout.bind('<Configure>',lambda e:self.reflow_settings_index(e.width),add='+')
        layout.bind('<Map>',lambda e:self.reflow_settings_index(layout.winfo_width()),add='+')
        self.sync_settings_navigation()
        content,hudpage,playerpage,appearancepage,updatepage,recognitionpage,advancedpage=(self.settings_scroll[k].content for k in ('Tracking','HUD','Player status','Appearance','Updates','Recognition','Advanced'))
        ttk.Label(content,text='Session tracking',style='Section.TLabel').pack(anchor='w')
        ttk.Label(content,text='Game binding and pause behaviour.',style='Muted.TLabel').pack(anchor='w',pady=(2,10))
        ttk.Button(content,text='View / edit bound areas',command=self.select).pack(anchor='w',pady=(0,8))
        wrapped_label(content,text='For busy system messages, show 10–12 lines if possible. Bind the text column only (exclude scrollbars, arrows and borders); leave room for long messages and the complete bottom line. Use Auto-fit chat after binding.').pack(fill='x',pady=(0,8))
        ttk.Button(content,text='Calibrate target frame (experimental)',command=lambda:self.select('target_frame')).pack(anchor='w',pady=(0,4))
        if TAHOMA_EXPERIMENT:
            wrapped_label(content,text='Calibrate the frame and enemy-name region, then enable Collect diagnostic information before your next session. Automatic target recognition and kill attribution are not enabled.',limit=440).pack(fill='x',pady=(0,4))
            ttk.Button(content,text='Target evidence settings →',command=lambda:self.open_settings_section('Advanced'),style='Compact.TButton').pack(anchor='w',pady=(0,8))
        else:
            wrapped_label(content,text='Save target geometry for testing. Live target evidence is available only in Experimental.',limit=440).pack(fill='x',pady=(0,8))
        ttk.Button(content,text='Chat recognition settings →',command=lambda:self.open_settings_section('Recognition'),style='Compact.TButton').pack(anchor='w',pady=(0,8))
        ttk.Label(recognitionpage,text='Chat recognition',style='Section.TLabel').pack(anchor='w',pady=(0,5))
        calibration=ttk.Frame(recognitionpage);calibration.pack(fill='x',pady=(0,6))
        ttk.Label(calibration,text='Text size:').pack(side='left',padx=(14,4))
        self.text_size=tk.StringVar(value=self.chat_style['size'])
        sizes=ttk.Combobox(calibration,textvariable=self.text_size,values=(*TEXT_SIZES,'Manual'),state='readonly',width=9);sizes.pack(side='left');sizes.bind('<<ComboboxSelected>>',self.select_text_size)
        ttk.Label(calibration,text='Line spacing (px):').pack(side='left',padx=(12,4))
        self.pitch_entry=ttk.Entry(calibration,textvariable=self.pitch,width=5,state='normal' if self.text_size.get()=='Manual' else 'readonly');self.pitch_entry.pack(side='left')
        hudtools=ttk.Frame(hudpage);hudtools.pack(fill='x',pady=(0,8))
        ttk.Button(hudtools,text='Position XP/SP…',command=self.open_position).pack(side='left')
        self.move_btn=ttk.Button(hudtools,text='Move HUD in game',command=self.arm_hud_move);self.move_btn.pack(side='left',padx=8)
        wrapped_label(hudpage,text='HUD: double-click lock to unlock; drag; click to lock.').pack(fill='x',pady=(0,8))
        palette=ttk.LabelFrame(recognitionpage,text='In-game system message colours',padding=6);palette.pack(fill='x',pady=(0,6))
        self.colour_vars={};self.colour_swatches={};palette_cells=[]
        for i,(key,label) in enumerate(LABELS.items()):
            cell=ttk.Frame(palette);cell.grid(row=i//3,column=i%3,sticky='w',padx=(0,12),pady=2);palette_cells.append(cell)
            ttk.Label(cell,text=label).pack(side='left',padx=(0,4))
            var=tk.StringVar(value=self.chat_style['colours'][key]);self.colour_vars[key]=var
            ttk.Entry(cell,textvariable=var,width=9).pack(side='left')
            swatch=tk.Button(cell,text=' ',width=2,bg=var.get(),command=lambda k=key:self.choose_chat_colour(k));swatch.pack(side='left',padx=3);self.colour_swatches[key]=swatch
        controls=ttk.Frame(palette);controls.grid(row=(len(palette_cells)+2)//3,column=0,columnspan=3,sticky='w',pady=(4,0))
        ttk.Button(controls,text='L2 defaults',command=lambda:self.set_chat_palette(DEFAULT_COLOURS)).pack(side='left')
        ttk.Button(controls,text='Distinct colours',command=lambda:self.set_chat_palette(CUSTOM_COLOURS)).pack(side='left',padx=5)
        ttk.Button(controls,text='Apply chat settings',command=self.apply_chat_style).pack(side='left',padx=5)
        def resize_palette(event):
            if event.width<=1:return
            cell_width=max(c.winfo_reqwidth()+12 for c in palette_cells)
            columns=fit_columns(event.width-12,cell_width,3)
            if getattr(palette,'_columns',None)==columns:return
            palette._columns=columns
            reflow_controls(palette_cells,columns,controls)
        palette.bind('<Configure>',resize_palette,add='+')
        self.numeric_templates_var=tk.BooleanVar(value=load_numeric_templates(snapshot=snapshot))
        ttk.Checkbutton(recognitionpage,text='Native chat recognition — Large / Medium / Small (experimental)',variable=self.numeric_templates_var,command=self.change_numeric_templates).pack(anchor='w',pady=(3,0))
        wrapped_label(recognitionpage,text='Experimental; off by default. Uses verified digit shapes for magenta XP/SP and yellow Adena. Uncertain rows fall back to OCR. Applies from the next session.',limit=680).pack(fill='x')
        if TAHOMA_EXPERIMENT:
            self.tahoma_var=tk.BooleanVar(value=tahoma_active())
            ttk.Checkbutton(recognitionpage,text='Enable experimental Tahoma candidates',variable=self.tahoma_var,command=self.change_tahoma).pack(anchor='w',pady=(3,0))
            wrapped_label(recognitionpage,text='Enables experimental Tahoma recognition paths, including eligible chat rewards when native chat recognition is enabled. Uncertain readings may require review; ~ marks provisional HP/MP values. Disable to use the existing recognition paths.',limit=680).pack(fill='x')
        ttk.Label(recognitionpage,text='Match your game colours and text size; apply before starting a session.',style='Muted.TLabel').pack(anchor='w')
        ttk.Label(content,text='Tracking',style='Section.TLabel').pack(anchor='w',pady=(4,5))
        self.focus_pause_var=tk.BooleanVar(master=win,value=self.pause_on_blur)
        ttk.Checkbutton(content,text='Pause when Lineage 2 loses focus',variable=self.focus_pause_var,command=self.change_focus_policy).pack(anchor='w')
        wrapped_label(content,text='Off by default. Desktop mode keeps session time running when chat is covered or the game is minimised, but reads only visible regions. Experimental native mode counts validated chat capture time and waits when capture is interrupted. Resized or closed windows wait safely.',limit=500).pack(fill='x',pady=(3,10))
        if TAHOMA_EXPERIMENT:
            from window_capture_test_ui import CaptureTestPanel
            self.capture_test_panel=CaptureTestPanel(content,self)
            self.capture_test_panel.pack(fill='x',pady=(0,8))
            self.native_chat_var=tk.BooleanVar(master=win,value=getattr(self,'native_chat_requested',False) is True)
            ttk.Checkbutton(content,text='Use experimental background chat capture',variable=self.native_chat_var,
                            command=self.change_native_chat_mode).pack(anchor='w')
            wrapped_label(content,text='Optional, for this application run only; applies to the next session. With focus pause off, native chat can read behind other windows. Enable diagnostic collection before starting to try calibrated native HP/MP and level/XP readings and target/character diagnostics. Ordinary desktop readings remain preferred when visible. Stop before rebinding. Capture interruptions can miss messages.',limit=500).pack(fill='x',pady=(3,8))
        hudappearance=ttk.LabelFrame(hudpage,text='General appearance',padding=8);hudappearance.pack(fill='x',pady=(0,8))
        ttk.Checkbutton(hudappearance,text='Show floating game HUD',variable=self.hud_enabled,command=self.apply_hud_config).pack(anchor='w',pady=(0,4))
        opacity=ttk.Frame(hudappearance);opacity.pack(fill='x')
        ttk.Label(opacity,text='HUD opacity:').pack(side='left',padx=(0,5))
        self.hud_opacity_var=tk.DoubleVar(value=self.hud_opacity)
        self.hud_opacity_label=tk.StringVar(value=f'{self.hud_opacity}%')
        self.opacity_slider=ttk.Scale(opacity,from_=HUD_OPACITY_MIN,to=HUD_OPACITY_MAX,variable=self.hud_opacity_var,command=self.change_hud_opacity,length=160);self.opacity_slider.pack(side='left',fill='x',expand=True)
        ttk.Label(opacity,textvariable=self.hud_opacity_label,width=5).pack(side='left',padx=5)
        ttk.Button(opacity,text='Reset',command=self.reset_hud_opacity).pack(side='left')
        self.hud_net_adena_var=tk.BooleanVar(value=self.hud_net_adena)
        ttk.Checkbutton(hudappearance,text='Subtract consumable costs from HUD Adena/hr (net)',variable=self.hud_net_adena_var,command=self.change_hud_net_adena).pack(anchor='w')
        wrapped_label(hudappearance,text='Net Adena/h* indicates some recorded uses have no price. Only known costs are deducted.').pack(fill='x',pady=(0,2))
        self.build_hud_widgets(hudpage)
        self.player.build(playerpage)
        ttk.Label(appearancepage,text='Appearance',style='Section.TLabel').pack(anchor='w')
        ttk.Label(appearancepage,text='Desktop theme',style='Muted.TLabel').pack(anchor='w',pady=(10,4))
        for name,description in (('Prestige','Ornate gold accents, fantasy typography and decorative details.'),('Classic','Clean, compact panels, neutral colours and modern typography.')):
            ttk.Radiobutton(appearancepage,text=name,value=name,variable=self.desktop_theme,command=self.toggle_appearance).pack(anchor='w',pady=(5,0))
            wrapped_label(appearancepage,text=description,limit=560).pack(fill='x',padx=(22,0))
        ttk.Separator(appearancepage).pack(fill='x',pady=12)
        ttk.Label(appearancepage,text='Colour mode',style='Section.TLabel').pack(anchor='w')
        ttk.Checkbutton(appearancepage,text='Light mode',variable=self.dark_mode,onvalue=False,offvalue=True,command=self.toggle_appearance).pack(anchor='w',pady=(6,5))
        ttk.Label(updatepage,text='Updates',style='Section.TLabel').pack(anchor='w')
        self.auto_update_var=tk.BooleanVar(master=win,value=self.auto_update)
        ttk.Checkbutton(updatepage,text='Automatically install updates',variable=self.auto_update_var,command=self.change_update_policy).pack(anchor='w',pady=(6,3))
        wrapped_label(updatepage,text='On by default. Checks GitHub on launch and every 30 minutes; installs published releases and restarts only when idle. Turn off to approve updates manually.',limit=500).pack(fill='x')
        channel_row=ResponsiveFields(updatepage);channel_row.pack(fill='x',pady=(10,2))
        self.update_channel_var=tk.StringVar(value=load_update_channel(snapshot=snapshot).title())
        channel_picker=channel_row.add('Update channel:',ttk.Combobox(channel_row,textvariable=self.update_channel_var,values=('Stable','Experimental'),state='readonly',width=18));channel_picker.bind('<<ComboboxSelected>>',self.change_update_channel)
        wrapped_label(updatepage,text=f'Installed: {BUILD_CHANNEL.title()} v{VERSION}. Experimental builds may contain bugs or inaccurate tracking. Switching channels requires confirmation; future updates follow your selected channel. Return to Dashboard to install.',limit=620).pack(fill='x')
        backup_row=ResponsiveFields(updatepage);backup_row.pack(fill='x',pady=(8,2))
        self.backup_retention_var=tk.StringVar(value={1:'1 previous version',2:'2 previous versions',0:'Keep all'}[load_backup_retention(snapshot=snapshot)])
        backup_picker=backup_row.add('Keep installation backups:',ttk.Combobox(backup_row,textvariable=self.backup_retention_var,values=('1 previous version','2 previous versions','Keep all'),state='readonly',width=22));backup_picker.bind('<<ComboboxSelected>>',self.change_backup_retention)
        wrapped_label(updatepage,text='Older recognised installation backups are removed on normal startup and after successful updates. Session history and preferences are stored separately.',limit=620).pack(fill='x')
        ttk.Label(updatepage,text='Preferences are saved automatically.',style='Muted.TLabel').pack(anchor='w',pady=(10,0))
        ttk.Label(advancedpage,text='Diagnostics',style='Section.TLabel').pack(anchor='w')
        wrapped_label(advancedpage,text='One collection preference and one export for troubleshooting. Nothing is sent automatically.').pack(fill='x',pady=(2,8))
        if not hasattr(self,'diagnostics_var'):
            self.diagnostics_var=tk.BooleanVar(master=self.root,value=self.diagnostics_enabled)
        ttk.Checkbutton(advancedpage,text='Collect diagnostic information',variable=self.diagnostics_var,
                        command=self.change_diagnostics_preference).pack(anchor='w')
        wrapped_label(advancedpage,text='Enable before starting a session. Collects bounded chat/OCR evidence, HP/MP diagnostics, CPU and memory samples, and calibrated target frames on Experimental. Automatically saves one ZIP on stop. Images may contain player names; nothing is uploaded. Change collection only while stopped.',limit=650).pack(fill='x',pady=(2,6))
        self.resource_summary=tk.StringVar(value='Recording — collecting samples…' if self.resource_monitor.enabled else 'Recording disabled.')
        wrapped_label(advancedpage,textvariable=self.resource_summary,limit=650).pack(fill='x',pady=(2,3))
        if TAHOMA_EXPERIMENT:
            ttk.Button(advancedpage,text='Check target evidence status',command=self.show_target_evidence_status,style='Compact.TButton').pack(anchor='w',pady=(2,4))
        ttk.Separator(advancedpage).pack(fill='x',pady=(10,8))
        ttk.Label(advancedpage,text='Export evidence',style='Section.TLabel').pack(anchor='w')
        self.unified_diagnostic_export_controls(advancedpage).pack(fill='x',pady=(8,0))
        wrapped_label(advancedpage,text='Full export includes all retained diagnostic components. Recent export limits retained chat, resource, vital and target evidence to the selected time window. Review files before sharing.',limit=650).pack(fill='x',pady=(2,6))
        ttk.Label(advancedpage,text='Diagnostic files',style='Section.TLabel').pack(anchor='w',pady=(12,4))
        actions=ttk.Frame(advancedpage);actions.pack(fill='x',pady=(5,0))
        diagnostic_buttons=[]
        for label,command in (('Open diagnostics folder',self.open_diagnostic_folder),
                              ('Clean up outdated diagnostics…',self.clear_outdated_diagnostics)):
            button=ttk.Button(actions,text=label,command=command)
            button.grid(row=0,column=len(diagnostic_buttons),sticky='w',padx=(0,8),pady=2)
            diagnostic_buttons.append(button)
        def reflow_diagnostic_actions(event):
            if event.width<=1:return
            columns=2 if event.width>=sum(b.winfo_reqwidth()+8 for b in diagnostic_buttons) else 1
            if getattr(actions,'_columns',None)==columns:return
            actions._columns=columns
            reflow_controls(diagnostic_buttons,columns)
        actions.bind('<Configure>',reflow_diagnostic_actions,add='+')
        wrapped_label(advancedpage,text='Generated ZIPs older than 30 days can be removed after confirmation. The newest of each type, manually named exports and session history are kept.',limit=650).pack(fill='x',pady=(2,0))
        ttk.Button(advancedpage,text='Open application logs (AppData)',command=self.open_application_logs).pack(anchor='w',pady=(5,0))
        ttk.Label(advancedpage,text='Session archive',style='Section.TLabel').pack(anchor='w',pady=(12,4))
        ttk.Button(advancedpage,text='Check session archive integrity…',command=self.check_session_archive).pack(anchor='w')
        ttk.Button(advancedpage,text='Export session archive backup…',command=self.export_session_archive).pack(anchor='w',pady=(5,0))
        ttk.Button(advancedpage,text='Open automatic history backups',command=self.open_managed_backups).pack(anchor='w',pady=(5,0))
        wrapped_label(advancedpage,text='Automatic local snapshots: once per UTC day while idle, up to seven healthy copies. Restore is not available yet.',limit=650).pack(fill='x')
        wrapped_label(advancedpage,text='Checks local history without repairing it. Backup includes saved sessions, folders, reviews and reports; it may contain player names and chat.',limit=650).pack(fill='x')

        self.appearance.restyle(win)
    def build_hud_widgets(self,parent):
        self.hud_size=tk.StringVar(value=self.hud_config['size']);self.hud_rows=tk.StringVar(value=row_choice(self.hud_config))
        self.hud_show={k:tk.BooleanVar(value=self.hud_config[k]) for k in ('show_xp','show_loot','show_vitals')}
        self.hud_panel_rows={k:tk.StringVar(value=self.hud_config['panel_rows'].get(k,'Shared default')) for k in ('progression','loot','vitals')}
        self.vital_modes={k:tk.StringVar(value=self.hud_config['vital_modes'][k]) for k in VITALS}
        self.vital_style=tk.StringVar(value=self.hud_config['vital_style'])
        self.globe_sizes=dict(self.hud_config['globe_sizes'])
        def group(title):
            frame=ttk.LabelFrame(parent,text=title,padding=8);frame.pack(fill='x',pady=(4,8));return frame
        def choices(frame,entries):
            fields=ResponsiveFields(frame);fields.pack(fill='x')
            for label,var,options in entries:
                cb=fields.add(label,ttk.Combobox(fields,textvariable=var,values=options,state='readonly',width=18))
                cb.bind('<<ComboboxSelected>>',self.apply_hud_config)
        visibility=group('Visible panels')
        for k,label in [('show_xp','XP / SP'),('show_loot','Adena / Loot'),('show_vitals','Health / Mana')]:
            ttk.Checkbutton(visibility,text=label,variable=self.hud_show[k],command=self.apply_hud_config).pack(anchor='w',pady=2)
        layout=group('Panel layout')
        choices(layout,[('Font',self.hud_size,('compact','standard','large')),('Default widgets per row',self.hud_rows,ROW_OPTIONS)]+[
            (title,self.hud_panel_rows[panel],('Shared default',*ROW_OPTIONS[:2],*tuple(str(i) for i in range(1,len(keys)+1))))
            for panel,title,keys in (('progression','XP / SP rows',PROGRESSION),('loot','Adena / Loot rows',LOOT),('vitals','Health / Mana rows',VITALS))])
        vitals=group('Health & mana appearance')
        choices(vitals,[('HP/MP style',self.vital_style,('Numbers','Globes')),('HP text',self.vital_modes['hp'],DISPLAY_MODES),('MP text',self.vital_modes['mp'],DISPLAY_MODES)])
        for kind in VITALS:
            buttons=ttk.Frame(vitals);buttons.pack(anchor='w',pady=3)
            ttk.Button(buttons,text='Move '+kind.upper()+' globe',command=lambda k=kind:self.place_globe(k)).pack(side='left',padx=(0,5))
            ttk.Button(buttons,text='Resize '+kind.upper(),command=lambda k=kind:self.resize_globe(k)).pack(side='left')
        controls=group('Session controls')
        self.hud_controls={k:tk.BooleanVar(value=self.hud_config[k]) for k in ('pause','reset')}
        for k,v in self.hud_controls.items():ttk.Checkbutton(controls,text='Show '+k,variable=v,command=self.apply_hud_config).pack(anchor='w',pady=2)
        ttk.Button(controls,text='Restore HUD defaults',command=self.hud_defaults).pack(anchor='w',pady=(6,0))
        widgets=group('Widgets & presets')
        presets=ttk.Frame(widgets);presets.pack(fill='x',pady=(0,4))
        preset_buttons=[]
        for i,name in enumerate(PRESETS):
            button=ttk.Button(presets,text=name,command=lambda n=name:self.hud_preset(n),style='Compact.TButton')
            button.grid(row=i//3,column=i%3,sticky='w',padx=(0,4),pady=2);preset_buttons.append(button)
        def reflow_presets(event):
            if event.width<=1:return
            columns=fit_columns(event.width,max(b.winfo_reqwidth()+4 for b in preset_buttons),3)
            if getattr(presets,'_columns',None)==columns:return
            presets._columns=columns;reflow_controls(preset_buttons,columns)
        presets.bind('<Configure>',reflow_presets,add='+')
        wrapped_label(widgets,text='Choose visible widgets and use the handles or arrows to change their order.').pack(fill='x',pady=(2,4))
        self.hud_order=list(self.hud_config['order']);self.hud_vars={k:tk.BooleanVar(value=k in self.hud_config['enabled']) for k in WIDGETS}
        self.hud_list=ttk.Frame(widgets);self.hud_list.pack(fill='x')
        self.hud_list.bind('<Configure>',lambda e:self.reflow_hud_list(e.width),add='+')
        self.draw_hud_list()
        preview=group('Live layout preview (sample values)')
        self.hud_preview=tk.Canvas(preview,height=110,bg='#454f35',highlightthickness=0);self.hud_preview.pack(fill='x',pady=4)
        self.hud_preview.bind('<Configure>',lambda e:self.preview_hud())
        self.preview_hud()
    def draw_hud_list(self):
        # Keep widget identities stable through reordering and presets. Commands
        # resolve the current position by key instead of capturing an old index.
        if getattr(self,'_hud_rows_parent',None) is not self.hud_list:
            self._hud_rows_parent=self.hud_list;self._hud_rows_by_key={}
        rows=self._hud_rows_by_key
        for key in tuple(rows):
            if key not in self.hud_order:
                rows.pop(key).destroy()
        self.hud_order_rows=[]
        for k in self.hud_order:
            if k not in rows:
                r=rows[k]=ttk.Frame(self.hud_list)
                grip=ttk.Label(r,text='☷',cursor='fleur');grip.pack(side='left',padx=3)
                grip.bind('<ButtonPress-1>',lambda e,key=k:setattr(self,'hud_drag_key',key))
                grip.bind('<ButtonRelease-1>',self.drop_widget)
                ttk.Checkbutton(r,text=WIDGETS[k][0],variable=self.hud_vars[k],command=self.apply_hud_config,width=24).pack(side='left')
                ttk.Button(r,text='↑',width=2,command=lambda key=k:self.move_hud_key(key,-1)).pack(side='left')
                ttk.Button(r,text='↓',width=2,command=lambda key=k:self.move_hud_key(key,1)).pack(side='left')
                r.grid(row=len(self.hud_order_rows),column=0,sticky='w',padx=(0,5),pady=1)
            self.hud_order_rows.append(rows[k])
        self._hud_list_columns=None
        self.reflow_hud_list(max(2,self.hud_list.winfo_width()))
    def move_hud_key(self,key,delta):
        if key in self.hud_order:self.move_widget(self.hud_order.index(key),delta)
    def reflow_hud_list(self,width):
        if width<=1 or not self.hud_order_rows:return
        columns=fit_columns(width,max(r.winfo_reqwidth()+5 for r in self.hud_order_rows),3)
        if self._hud_list_columns==columns:return
        self._hud_list_columns=columns
        # Match logical reading order; drag indices remain attached to rows.
        reflow_controls(self.hud_order_rows,columns)
    def drop_widget(self,event):
        key=getattr(self,'hud_drag_key',None);self.hud_drag_key=None
        if key not in self.hud_order:return
        i=self.hud_order.index(key)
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
            if k not in (*VITALS,*MAIN_TOTALS):v.set(k in PRESETS[name])
        self.apply_hud_config()
    def hud_defaults(self):
        self.hud_order=list(WIDGETS);self.hud_size.set('compact');self.hud_rows.set(ROW_OPTIONS[0])
        self.hud_enabled.set(True)
        for k,v in self.hud_show.items():v.set(k!='show_vitals')
        for k in (*VITALS,*MAIN_TOTALS):self.hud_vars[k].set(False)
        self.vital_style.set('Numbers');self.globe_sizes={k:120 for k in VITALS}
        for v in self.vital_modes.values():v.set('Both')
        for v in self.hud_panel_rows.values():v.set('Shared default')
        for v in self.hud_controls.values():v.set(True)
        self.hud_preset('Classic');self.reset_hud_opacity()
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
        cv=self.hud_preview;c=self.hud_config
        if not c['visible']:
            key=(cv,False)
            if getattr(self,'_hud_preview_key',None)==key:return
            self._hud_preview_key=None
            cv.delete('all');self.hud_preview_images=[]
            if int(cv.cget('height'))!=32:cv.configure(height=32)
            cv.create_text(10,16,text='HUD hidden',anchor='w',fill='white')
            self._hud_preview_key=key;return
        panels=[hud_geometry(main_config(c),'MAIN HUD',main_controls=True)]
        if c['show_xp']:panels.append(hud_geometry(panel_config(c,'progression'),'XP / SP'))
        if c['show_loot']:panels.append(hud_geometry(panel_config(c,'loot'),'ADENA / LOOT',select_loot=True))
        if c['show_vitals']:
            if c['vital_style']=='Globes':panels.extend(hud_geometry(c,k.upper()+' GLOBE') for k in VITALS if k in c['enabled'])
            else:panels.append(hud_geometry(panel_config(c,'vitals'),'HP / MP'))
        width=cv.winfo_width()
        scale=min(1,max(1,width-8)/max(g['width'] for g in panels)) if width>10 else 1
        # Configure also fires when changing the canvas height. Only rebuild
        # if the actual preview geometry or displayed settings have changed.
        key=(cv,True,panels,scale,self.hud_opacity,self.hud_net_adena,
             tuple(c['vital_modes'].items()),c['show_xp'],c['show_loot'])
        if getattr(self,'_hud_preview_key',None)==key:return
        self._hud_preview_key=None
        cv.delete('all');self.hud_preview_images=[]
        height=round(sum(g['height']+6 for g in panels)*scale)+6
        if int(cv.cget('height'))!=height:cv.configure(height=height)
        sample={'ad':'12,500','xp':'35,000','kills':'120','eta':'3h 48m','level':'19','progress':'16.91%','loot':'4,500','cost':'3,200','sp':'2,500','spnext':'8,400','killsnext':'~367','hp':'449/505','mp':'58/187','session_kills':'127','session_adena':'18,450','session_xp':'36,820'}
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
            if g.get('main_controls') and g['cells']:rect(8,27,g['width']-8,28,'#30291F')
            for k,x,y,w,rh in g['cells']:
                if g.get('main_controls'):
                    text(x,y+rh//2,WIDGETS[k][1],'#A0A5B0',anchor='w')
                    text(x+g['session_label_width'],y+rh//2,sample[k],'#%02x%02x%02x'%WIDGETS[k][2],anchor='w')
                    continue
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
        self._hud_preview_key=key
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
    def change_native_chat_mode(self):
        from window_capture_test import dependency_available,eligible
        previous=getattr(self,'native_chat_requested',False) is True
        enabled=self.native_chat_var.get() is True
        if not eligible(self) or getattr(getattr(self,'capture_test_panel',None),'busy',False) is True:
            self.native_chat_var.set(previous);return
        if enabled:
            if not dependency_available():
                self.native_chat_var.set(previous)
                messagebox.showinfo('Background capture','Native capture is unavailable in this build.',parent=self.root);return
            if not messagebox.askokcancel('Experimental background chat capture',
                    'Use experimental native window capture for chat in the next session? With diagnostic collection enabled, calibrated auxiliary regions can also supply experimental HUD readings and target/character diagnostics. Some rewards may be missed; there is no automatic desktop chat fallback. Stop before changing bound areas.',parent=self.root):
                self.native_chat_var.set(previous);return
        if not eligible(self):
            self.native_chat_var.set(previous);return
        self.native_chat_requested=enabled
    def change_focus_policy(self):
        value=bool(self.focus_pause_var.get())
        self.pause_on_blur=value;self.pause_gate.set_focus_policy(value)
        try:save_focus_pause(value)
        except OSError as e:messagebox.showwarning('Settings',f'Changed for this run, but could not save: {e}',parent=self.root)
    @staticmethod
    def header_text(theme):
        return f'{theme.upper()}  /  v{VERSION}  /  {BUILD_CHANNEL.upper()}'
    def toggle_appearance(self):
        mode='dark' if self.dark_mode.get() else 'light'
        theme=self.desktop_theme.get().lower()
        self.appearance.apply(mode,theme)
        if hasattr(self,'header_status'):set_text(self.header_status,self.header_text(self.appearance.theme))
        try:save_appearance(mode,theme)
        except OSError as e:messagebox.showwarning('Appearance',f'Theme changed, but preference could not be saved: {e}',parent=self.root)
    @staticmethod
    def party_label(prefix,members):
        return f'{prefix}: {len(members)+1}/12 members' if members else f'{prefix}: automatic loot / no estimates'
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
        # Observed-only recipients have no time-dependent estimates. Do
        # not rebuild their report on every timer second in random parties.
        clock=int(self.active_seconds) if any(p['members'] for p in periods) else None
        key=(clock,id(self.events),len(self.events),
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
        data=preserve_calibration(data,getattr(self,'saved',None))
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
                totals=tk.Menu(menu,tearoff=False)
                for k in MAIN_TOTALS:
                    totals.add_checkbutton(label=WIDGETS[k][0],variable=self.hud_vars[k],command=self.apply_hud_config)
                menu.add_cascade(label='Session totals',menu=totals)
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
    def reduced_reward_mode(self):
        # This control applies to the active session, or the next session
        # when idle. Opening history never changes the next-session choice.
        return getattr(self,'session_reduced_rewards' if self.running or self.pending else 'next_reduced_rewards',False) is True
    def set_reduced_reward_mode(self,value):
        if type(value) is not bool or getattr(self,'update_busy',False) or getattr(self,'reset_request',None) is not None or (self.pending and not self.running):return False
        if self.running:
            if value==getattr(self,'session_reduced_rewards',False):return True
            self.session_reduced_rewards=value
            self.record_monster_context()
            self.save_session(quiet=True)
        else:self.next_reduced_rewards=value
        return True
    def record_monster_context(self,initial=False):
        if not hasattr(self,'monster_library') or not (self.running or initial):return
        if not hasattr(self,'monster_context_cache'):self.monster_context_cache=monsters.LiveContextCache()
        previous=self.monster_contexts[-1]['context'] if self.monster_contexts else None
        ctx=self.monster_context_cache.changed(self.monster_library,self.monster_level(),not self.party_members,
                                              self.party_members,getattr(self,'session_reduced_rewards',False),previous)
        # Store only state changes. Use capture timestamps for delayed OCR.
        if ctx is not None:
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
        first=not lib['profiles'];new=key not in lib['profiles']
        if not new and lib['profiles'][key]==p:return
        lib['profiles'][key]=p
        # New imports retain the existing auto-activate behaviour; editing a
        # saved inactive profile must not silently add it to the roster.
        if new and key not in lib['active']:lib['active'].append(key)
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
            PageHeader(page,'Monster reviews','Open a saved session or begin tracking to review recorded kills.').pack(fill='x',pady=(0,10))
            ttk.Button(page,text='Open session history',command=lambda:self.navigate('history')).pack(anchor='w',pady=5)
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
        if not hasattr(self,'overview_forecast_cache'):self.overview_forecast_cache=monsters.OverviewForecastCache()
        rows=self.overview_forecast_cache.get(self.monster_library,counts_by_monster,self.active_seconds)
        if hasattr(self,'overview_drops'):
            for i,(name,wait) in enumerate(self.overview_drops):
                drop_name,drop_wait=rows[i] if i<len(rows) else ('No targets selected' if i==0 else '','')
                if name.get()!=drop_name:name.set(drop_name)
                if wait.get()!=drop_wait:wait.set(drop_wait)
        if isinstance(self.hud,HudPair):
            if not hasattr(self,'hud_forecast_cache'):self.hud_forecast_cache=monsters.HudForecastCache()
            self.hud.set_targets('Monster targets',self.hud_forecast_cache.get(self.monster_library))
        if hasattr(self,'drop_summary'):
            rates=' • '.join(f"{monster_names[k]}: {v:,} killed ({v*3600/max(1,self.active_seconds):,.0f}/h)" for k,v in counts_by_monster.items())
            summary=f'Monster kills: {rates or "none identified"} | Unidentified: {unknown:,}' + ('\nDesired drops (average waits): '+' • '.join(name+': '+value for name,value in rows) if rows else '')+('\nHUD shows first 12 targets; all listed here.' if len(rows)>12 else '')
            if self.drop_summary.get()!=summary:self.drop_summary.set(summary)
    def retire_failed_hud(self):
        """Detach a broken overlay, but keep failed native ownership alive."""
        failed,self.hud=self.hud,None
        if failed is not None:
            try:failed.close()
            except Exception:
                diagnostic('HUD retirement cleanup failed',exc_info=True)
                # One HUD owner per launch; retry at final application close.
                self._failed_hud_setup=failed

    def disable_failed_hud_setup(self,error):
        """A failed optional overlay must not abort the main application."""
        self.retire_failed_hud()
        self.hud_enabled.set(False)
        self.status.set('HUD layout unavailable: '+str(error))

    def retry_failed_hud_setup_cleanup(self):
        failed=getattr(self,'_failed_hud_setup',None)
        if failed is None:return
        try:failed.close()
        except Exception:diagnostic('HUD setup cleanup retry failed',exc_info=True)
        else:self._failed_hud_setup=None

    def queue_hud_move(self,position):
        self.inbox.put(('hud_move',position))
    def save_hud_position(self,position):
        if not self.saved:return
        try:
            data=dict(self.saved,hud_position=list(position)); settings.save(data); self.saved=data
        except Exception as e:self.lifecycle_ui(self.append,f'WARNING: HUD position could not be saved: {e}')
    def pitch_changed(self,*_):
        if self.running or self.pending or not self.saved: return
        try:
            data=dict(self.saved,pitch=int(self.pitch.get())); settings.save(data); self.saved=data
        except (ValueError, OSError): pass
    def select(self,kind='chat',direct=False):
        if getattr(getattr(self,'capture_test_panel',None),'busy',False) is True:return
        if getattr(self,'running',False) is True and getattr(self,'session_native_chat',False) is True:
            messagebox.showinfo('Background capture','Stop the native chat session before changing bound areas.',parent=self.root);return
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
            regions=draft_regions(target,previous,self.region,self.player.config,
                                  (self.saved or {}).get('target_calibration'))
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
        verified=verified_auto_reading(regions)
        player.config=status;player.generation+=1;player.next_read=0
        player.calibration_preview={};player.last_binding=binding_for(target);player.last_status_attempt=None
        if verified is not None:player.seed_auto_calibration(verified)
        elif changed and status['mode']=='auto':player.progress.clear()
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
        if getattr(self,'native_capture_stop_failed',False) is True:
            messagebox.showwarning('Window capture','Restart the tracker before starting another session; native capture did not stop cleanly.',parent=self.root);return
        if getattr(getattr(self,'capture_test_panel',None),'busy',False) is True:
            messagebox.showinfo('Window capture','Cancel or finish the window capture test before tracking.',parent=self.root);return
        if getattr(self,'update_busy',False):return
        lock=getattr(self,'archive_backup_lock',None)
        if lock is not None and lock.locked():
            messagebox.showinfo('History backup','A history backup is in progress. Start tracking after it finishes.',parent=self.root);return
        if self.running or self.pending or self.closing or getattr(self,'selecting',False):return
        if getattr(self,'diagnostic_export_busy',False):
            messagebox.showinfo('Diagnostics','Finish the diagnostic export before starting another session.',parent=self.root);return
        if getattr(self,'_diagnostic_save_failed',False) and not self.diagnostic_session_replacement_allowed():return
        if rollover is None and hasattr(self,'colour_vars') and not self.apply_chat_style():return
        native_requested=TAHOMA_EXPERIMENT and getattr(self,'native_chat_requested',False) is True
        if native_requested:
            from window_capture_test import dependency_available
            if not dependency_available():
                messagebox.showwarning('Background capture','Native capture is unavailable. Disable the experimental capture setting before starting a desktop session.',parent=self.root);return
        if self.saved and (not self.target or not self.api.usable(self.target.hwnd) or self.api.pid(self.target.hwnd)!=self.target.pid):
            self.target=self.api.find_saved(self.saved)
        if not self.region or not self.target:
            messagebox.showwarning('Select area','Open the saved game at the original client size, or bind the game and select chat. If several matching clients are open, close the others or bind manually.'); return
        try:
            pitch=rollover['pitch'] if rollover is not None else int(self.pitch.get()); assert 10<=pitch<=40 and self.region['height']//pitch>=3
            self.check_ocr_runtime()
        except Exception as e: messagebox.showerror('Setup',f'Check line height and Tesseract installation.\n{e}'); return
        if rollover is None:
            try: self.persist()
            except Exception as e: messagebox.showwarning('Settings',f'Calibration could not be saved: {e}')
            if not self.save_session():return
        if not self.archive:
            messagebox.showerror('Session storage','History storage is unavailable. Restart the tracker after fixing storage.');return
        self.session_prices=dict(rollover['prices'] if rollover is not None else self.default_prices);self.consumable_report=cost_report([])
        self.session_loot_prices=dict(rollover.get('loot_prices',self.default_loot_prices) if rollover is not None else self.default_loot_prices);self.loot_report=loot_report([]);self.loot_rows={}
        self.session_reduced_rewards=(rollover.get('reduced_rewards',False) if rollover is not None else getattr(self,'next_reduced_rewards',False)) is True
        self.party_members=list(rollover['party'] if rollover is not None else self.next_party_members)
        self.party_periods=[dict(at='',seconds=0,members=list(self.party_members))];self.party_cache=None
        self.lifecycle_ui(self.party_status.set,self.party_label('Session party',self.party_members))
        self.session_character=None; self.session_character_changed=False
        self.target_tracking=None;self.target_timeline=None
        self.session_id=new_id(); self.session_date=now(); self.session_end=None; self.session_complete=None; self.last_archive_save=0
        self.reviews=ReviewQueue(); self.review_selected=None
        self.lifecycle_ui(self.clear_session_review_rows)
        self._inbox_reviews_dirty=True
        if self.present('Review list',self.refresh_reviews):self._inbox_reviews_dirty=False
        self.events=[]; self.raw=[]; self.kills=0; self.totals.clear()
        # The live tables are explicitly cleared at session start. Forget
        # their committed row snapshots before any native mutation.
        self._reward_table_snapshots={}
        self.lifecycle_ui(self.clear_table_rows,self.tree)
        if hasattr(self,'player'):self.lifecycle_ui(self.player.begin_sp_session)
        if hasattr(self,'monster_library'):
            self.monster_kills={};self.monster_contexts=[];self.monster_counts_cache=None;self.monster_tracking=bool(self.monster_library['profiles'])
        if hasattr(self,'consumable_tree'):self.lifecycle_ui(self.clear_table_rows,self.consumable_tree)
        if hasattr(self,'cost_status'):self.lifecycle_ui(self.cost_status.set,'No recorded consumable costs.')
        if hasattr(self,'loot_status'):self.lifecycle_ui(self.loot_status.set,'No recorded loot values.')
        self.gaps=0; self.active_seconds=0.0; self.started=time.monotonic(); self.ended=None; self.run_id+=1; self.running=True; self.pending=2
        self.pause_gate=PauseGate(self.pause_on_blur); self.halt=threading.Event(); self.jobs=queue.Queue(maxsize=120)
        self.lifecycle_ui(self.start_btn.config,state='disabled')
        self.lifecycle_ui(self.stop_btn.config,state='normal')
        paused=bool(rollover and rollover['paused'])
        if paused:self.pause_gate.toggle()
        self.lifecycle_ui(self.pause_btn.config,text='Resume' if paused else 'Pause',state='normal')
        if hasattr(self,'reset_btn'):self.lifecycle_ui(self.reset_btn.config,state='normal')
        self.lifecycle_ui(self.clear_activity_log)
        self.lifecycle_ui(self.status.set,'Fresh session paused — click Resume to continue.' if paused else 'Waiting for readable Lineage 2 chat. Existing messages will not be counted.')
        if hasattr(self,'dashboard'):self.present('Dashboard cards',self.dashboard.update_metrics,0,0,0,0)
        if not self.save_session():
            self.running=False; self.pending=0; self.started=None; self.session_id=None
            self.lifecycle_ui(self.start_btn.config,state='normal')
            self.lifecycle_ui(self.stop_btn.config,state='disabled')
            self.lifecycle_ui(self.pause_btn.config,state='disabled')
            if hasattr(self,'reset_btn'):self.lifecycle_ui(self.reset_btn.config,state='disabled')
            return
        self.session_native_chat=native_requested
        self.start_session_workers(pitch,rollover)
    def start_session_workers(self,pitch,rollover):
        # Clear previous evidence before preparation so a failed new session
        # cannot export another session's evidence under its own metadata.
        self.ocr_evidence=None;self.ocr_evidence_saved=None;self.ocr_evidence_note=None
        self._diagnostic_save_failed=False
        self.target_evidence_sampler=None
        self.native_chat_report=None
        self.native_region_plan=None
        self.target_evidence_setup='session_preparation_failed' if TAHOMA_EXPERIMENT else 'unsupported_channel'
        self.ocr_exited=threading.Event()
        self._completed_chat_workers=set()
        try:
            self.record_monster_context(initial=True)
            self.session_pitch=pitch;self.capture_state='WAITING FOR CHAT'
            self.session_templates=load_numeric_templates()
            self.session_colours=rollover['colours'] if rollover is not None else (dict(self.chat_style['colours']) if hasattr(self,'chat_style') else None)
            self.ocr_evidence=OcrEvidence() if self.diagnostic_collection_requested() else None
        except Exception:
            diagnostic('Session worker preparation failed',exc_info=True)
            self.ocr_exited.set()
            self.inbox.put(('gap','Could not prepare capture and OCR workers.'))
            self.inbox.put(('done','ocr'))
            self.inbox.put(('done','capture'))
            self.stop()
            return
        if getattr(self,'session_native_chat',False) is True:
            self.target_evidence_setup='native_chat_not_integrated'
            if self.ocr_evidence is not None:
                try:
                    from native_region_session import prepare_region_plan
                    self.native_region_plan=prepare_region_plan(self.target,self.region,
                        getattr(getattr(self,'player',None),'config',{}),self.saved)
                    if self.native_region_plan is not None:self.native_region_plan.session_id=self.session_id
                except Exception:
                    diagnostic('Native auxiliary recognition setup unavailable',exc_info=True)
        elif TAHOMA_EXPERIMENT:
            try:
                from target_evidence_sampler import prepare_target_sampler
                requested=self.diagnostic_collection_requested(target=True)
                self.target_evidence_sampler,self.target_evidence_setup=prepare_target_sampler(
                    self.target,(self.saved or {}).get('target_calibration'),requested)
            except Exception:
                self.target_evidence_setup='setup_error'
                diagnostic('Target evidence setup unavailable',exc_info=True)
            if self.target_evidence_setup not in ('configured','not_requested'):
                self.lifecycle_ui(self.append,'Target evidence unavailable — calibrate the target frame before starting a new session.')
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
            producer=self.capture_native_chat if getattr(self,'session_native_chat',False) is True else self.capture
            threading.Thread(target=producer,args=(self.target,dict(self.region),pitch,self.halt,self.jobs,self.pause_gate),daemon=True,name='ChatCapture').start()
        except Exception:
            diagnostic('Capture worker startup failed',exc_info=True)
            self.inbox.put(('gap','Could not start capture worker.'))
            signal_end(self.jobs,self.ocr_exited)
            self.inbox.put(('done','capture'))
            self.stop()
    def capture_native_chat(self,target,region,pitch,halt,jobs,gate):
        from native_session_worker import run_native_session
        run_native_session(self,target,region,pitch,halt,jobs,gate)
    def capture(self,target,region,pitch,halt,jobs,gate):
        revision=None; old=None; failures=0; last_active=None; last_status=None
        frames=0; batches=0; last_report=time.monotonic()
        alignment=None; last_alignment_check=0; state=None; old_rgb=None; clipped=False; obscured_since=None
        last_rect=None;old_context=None
        sweep_buffer=SweepCaptureBuffer()
        target_sampler=getattr(self,'target_evidence_sampler',None)
        flow=getattr(getattr(self,'ocr_evidence',None),'consumable_flow',None)
        def enqueue_captured(entries):
            nonlocal batches
            dropped=False
            for entry in entries:
                rows=entry[1]
                try:
                    jobs.put_nowait(entry);batches+=1
                    performance.observe_queue(jobs.qsize())
                    if flow is not None and getattr(self,'session_colours',None):
                        flow.observe_queue(rows,self.session_colours,True)
                except queue.Full:
                    dropped=True
                    performance.observe_queue(jobs.maxsize);performance.record_drop(len(rows))
                    if flow is not None and getattr(self,'session_colours',None):
                        flow.observe_queue(rows,self.session_colours,False)
                    self.inbox.put(('gap','OCR backlog full; some lines dropped.'))
            return not dropped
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
            enqueue_captured(sweep_buffer.flush())
            old=None; old_rgb=None; failures=0; last_active=None;alignment=None;obscured_since=None
            capture_state('WAITING FOR CHAT');status(message)
        def wait_background(message):
            nonlocal last_active,obscured_since,old,old_rgb,alignment,failures
            with gate.lock:
                if halt.is_set() or not gate.accepts(revision):return
                now=time.monotonic()
                if last_active is not None:self.active_seconds+=max(0,now-last_active)
                last_active=now
                if obscured_since is None:
                    enqueue_captured(sweep_buffer.flush());obscured_since=now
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
                        enqueue_captured(sweep_buffer.flush())
                        old=None;old_rgb=None; failures=0; last_active=None; revision=current;alignment=None;obscured_since=None
                        capture_state('WAITING FOR CHAT')
                    if manual:
                        pause('Manually paused — click Resume to continue.'); halt.wait(.05); continue
                    with performance.timed('chat_capture_validate'):
                        rect,reason=capture_region(api,target,region,s.monitors[0],pause_on_blur=pause_on_blur)
                    if rect is None:
                        if not pause_on_blur and reason and reason.startswith(BACKGROUND_WAIT):wait_background(reason)
                        else:pause(reason)
                        halt.wait(.05); continue
                    with performance.timed('chat_capture_grab'):
                        shot=s.grab(rect)
                    # Discard frames if focus or geometry changed while capturing.
                    with performance.timed('chat_capture_validate'):
                        after,reason=capture_region(api,target,region,s.monitors[0],pause_on_blur=pause_on_blur)
                    if after!=rect:
                        if not pause_on_blur and reason and reason.startswith(BACKGROUND_WAIT):wait_background(reason)
                        else:pause(reason or 'Paused — window moved during capture; resynchronising.')
                        halt.wait(.05); continue
                    rect_changed=last_rect is not None and rect!=last_rect
                    if rect_changed:
                        enqueue_captured(sweep_buffer.flush())
                    last_rect=dict(rect)
                    reused=False;mask_context=None;measured=None
                    with performance.timed('chat_row_masks'):
                        rgb=np.asarray(shot)[:,:,:3][:,:,::-1]; colours=getattr(self,'session_colours',None)
                        if colours:
                            if alignment is None or tick-last_alignment_check>=2:
                                measured=row_alignment(rgb,pitch,colours);last_alignment_check=tick
                                chosen=stabilize_alignment(alignment,measured,rgb,old_rgb,colours) if not rect_changed else measured
                                # Reproject the last committed frame onto the new
                                # lattice instead of dropping messages that scrolled
                                # in while the detector was establishing confidence.
                                # Refine an uncertain zero-phase baseline as soon
                                # as a usable sparse anchor appears. Once confirmed,
                                # only a confident lattice may replace it.
                                refine=alignment is not None and not alignment[2] and not measured[2] and measured[1]!=0 and measured[0]==alignment[0] and alignment[1]==0
                                if alignment is None or refine or (chosen[2] and chosen[:2]!=alignment[:2]):
                                    enqueue_captured(sweep_buffer.flush())
                                    if old_rgb is not None and old_rgb.shape==rgb.shape:
                                        old,_=aligned_rows(old_rgb,*chosen[:2],colours)
                                        old_context=(*chosen[:2],tuple(colours.items()))
                                    else:old=None;old_context=None
                                    failures=0;alignment=chosen
                                    diagnostic('Chat row calibration: configured=%d detected=%d phase=%d confident=%s',pitch,*alignment)
                                elif chosen[2] and chosen[:2]==alignment[:2]:alignment=chosen
                                clipped=bottom_clipped(rgb,*alignment[:2],colours)
                            new,row_rgb,mask_context,reused=aligned_rows_reusing_baseline(
                                rgb,*alignment[:2],colours,old_rgb,old,old_context)
                        else:
                            new=rows_of(rgb,pitch);row_rgb=rgb[:len(new)*pitch].reshape(len(new),pitch,rgb.shape[1],3)
                    # Commit only if the same unpaused revision is still current.
                    # A pause/resume during screen capture discards the stale frame.
                    with gate.lock:
                        if halt.is_set() or not gate.accepts(revision):
                            enqueue_captured(sweep_buffer.flush())
                            old=None;old_rgb=None; failures=0; last_active=None; alignment=None;obscured_since=None;continue
                        now=time.monotonic()
                        frame_interval=now-last_active if last_active is not None else None
                        if last_active is not None: self.active_seconds+=max(0,now-last_active)
                        last_active=now;frames+=1
                        if colours:performance.record_chat_mask_frame(reused)
                        if measured is not None and getattr(self,'ocr_evidence',None) is not None:
                            self.ocr_evidence.record_alignment(pitch,measured,alignment,clipped,rgb.shape[:2])
                        returning=obscured_since is not None;obscured_since=None
                        if returning and old is None:
                            self.inbox.put(('gap','Chat became visible again; a fresh baseline is required. Some rewards may have been missed.'))
                        if now-last_report>=10:
                            diagnostic('capture progress: frames=%d queued_batches=%d active_seconds=%.1f',frames,batches,self.active_seconds)
                            last_report=now
                        if clipped:
                            status('Chat bottom is clipped. Rebind the system-message panel and use Auto-fit chat, or include the full last line and a small margin. Tracking complete rows only.')
                        else:status(f'Tracking {target.title} — '+('focused only.' if pause_on_blur else 'visible chat, including in background.'))
                        baseline=old is None;shift=None;stable=False;resynced=False
                        recovering=bool(failures);context_changed=not baseline and old_context!=mask_context
                        if baseline:
                            old=new;old_rgb=rgb.copy() if colours else None;old_context=mask_context;capture_state('CHAT READY' if new.sum()>=24 else 'WAITING FOR CHAT')
                        else:
                            with performance.timed('chat_overlap'):shift=overlap(old,new)
                            live_shift=shift
                            stable=bool(colours and alignment and alignment[2] and not clipped and not returning
                                        and not failures and not rect_changed and measured is None
                                        and old_context==mask_context)
                            if stable and not reused and live_shift is not None:
                                with performance.timed('chat_repeat_continuity'):
                                    shift=anchored_consumable_shift(old,new,row_rgb,colours,live_shift)
                            evidence=getattr(self,'ocr_evidence',None)
                            audit=getattr(evidence,'consumable_overlap',None)
                            if stable and audit is not None:
                                audit.observe(old,new,row_rgb,colours,live_shift,reused,now,effective_shift=shift)
                                trace=getattr(evidence,'consumable_transition_trace',None)
                                if trace is not None and not reused:
                                    trace.observe(old,new,row_rgb,colours,live_shift,shift,now,frame_interval)
                            if stable and flow is not None:flow.observe_interval(frame_interval)
                            if shift is None:
                                enqueue_captured(sweep_buffer.flush())
                                failures+=1;capture_state('SYNCING CHAT')
                                if returning:failures=4
                                if failures>=4:
                                    self.inbox.put(('gap','No reliable row overlap; resynchronised without counting ambiguous lines.')); old=new;old_rgb=rgb.copy() if colours else None;old_context=mask_context; failures=0;resynced=True
                            else:
                                continuous=bool(colours and alignment and alignment[2] and not clipped and not returning and not failures)
                                failures=0;capture_state('SESSION ACTIVE' if batches else 'CHAT READY')
                                if shift or sweep_buffer.pending is not None:
                                    stamp=datetime.now().isoformat(timespec='microseconds') if shift else None
                                    # Recheck clipping for a possible cross-frame pair rather
                                    # than rely on the periodic alignment sample.
                                    if continuous and sweep_buffer.pending is not None:
                                        continuous=not bottom_clipped(rgb,*alignment[:2],colours)
                                    context=None
                                    if shift and alignment is not None and getattr(self,'ocr_evidence',None) is not None:
                                        context=(stamp,pitch,tuple(alignment),bool(clipped),*rgb.shape[:2])
                                    entries=sweep_buffer.observe(stamp,now,row_rgb,old,new,shift,colours,continuous,**({'context':context} if context is not None else {}))
                                    before=batches
                                    if not enqueue_captured(entries):
                                        # Never bridge a queue-overflow gap; report any
                                        # subsequent dropped prefix through the same path.
                                        enqueue_captured(sweep_buffer.flush())
                                    if batches!=before:
                                        if shift and getattr(self,'ocr_evidence',None) is not None:self.ocr_evidence.frame(rgb,alignment,pitch)
                                        capture_state('SESSION ACTIVE')
                                old=new;old_context=mask_context
                                if not reused:old_rgb=rgb.copy() if colours else None
                    if target_sampler is not None:
                        try:
                            evidence_tick=time.monotonic()
                            if target_sampler.ready(evidence_tick):
                                with performance.timed('target_evidence_poll'):
                                    target_sampler.poll(api,target,s.monitors[0],
                                        lambda r:np.asarray(s.grab(r))[:,:,:3][:,:,::-1],
                                        gate,halt,evidence_tick,revision)
                        except Exception:
                            diagnostic('Target evidence sampler disabled after failure',exc_info=True)
                            self.target_evidence_setup='poll_disabled_after_error'
                            target_sampler=None
                    interval=capture_interval(len(new),configured=bool(colours),
                                              confirmed=bool(alignment and alignment[2]),clipped=clipped,
                                              backlog=jobs.qsize())
                    if flow is not None and colours:
                        flow.observe_frame(len(new),shift,stable=stable,reused=reused,fast_requested=interval<.05,baseline=baseline)
                        flow.observe_continuity(baseline=baseline,confirmed=bool(alignment and alignment[2]),clipped=clipped,
                            returning=returning,recovering=recovering,rect_changed=rect_changed,measured=measured is not None,
                            context_changed=context_changed,resynced=resynced)
                    halt.wait(remaining_wait(interval,time.monotonic()-tick))
        except Exception as e:
            diagnostic('capture exception',exc_info=True)
            self.inbox.put(('gap',f'Capture stopped: {e}')); halt.set()
        finally:
            try:
                enqueue_captured(sweep_buffer.flush())
            except Exception:
                diagnostic('Capture final pending-row flush failed',exc_info=True)
                self.inbox.put(('gap','Could not flush the final pending chat row.'))
            finally:
                # A final flush error cannot strand the OCR reader.
                try:
                    diagnostic('capture ended: frames=%d queued_batches=%d active_seconds=%.1f',frames,batches,self.active_seconds)
                finally:
                    try:signal_end(jobs,getattr(self,'ocr_exited',None))
                    finally:self.inbox.put(('done','capture'))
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
            ts,rows=job[:2]
            colours=getattr(self,'session_colours',None)
            # Configured OCR is row-oriented. Keep each physical capture
            # independent, so a failed job cannot consume later captures.
            # The legacy OCR path still benefits from compatible batching.
            end=False
            if not colours:
                group=[rows];count=len(rows)
                while count<16:
                    try:nxt=jobs.get_nowait()
                    except queue.Empty:break
                    if nxt is None:end=True;break
                    if nxt[0]!=ts or nxt[1].shape[1:]!=rows.shape[1:]:
                        deferred=nxt;break
                    group.append(nxt[1]);count+=len(nxt[1])
                if len(group)>1:rows=np.concatenate(group)
            started=time.perf_counter();failed=False
            try:
                performance.observe_queue(jobs.qsize()+(deferred is not None))
                evidence=getattr(self,'ocr_evidence',None)
                if colours and evidence is not None:
                    if len(job)==3:
                        from ocr_evidence import BatchEvidence
                        evidence=BatchEvidence(evidence,job[2])
                    results=configured_ocr_rows(rows,colours,use_templates=getattr(self,'session_templates',False),evidence=evidence)
                elif colours:
                    results=(configured_ocr_rows(rows,colours,use_templates=True) if getattr(self,'session_templates',False) else configured_ocr_rows(rows,colours))
                else:results=ocr_rows(rows)
                for kind,line in results:
                    # Legacy/unconfigured OCR uses separate acceptance
                    # functions. Keep the same name safety veto at the
                    # worker boundary before any event reaches accounting.
                    if kind in ('line','template_line') and (item_name_review_reason(parse(line)) or (sweep_hint(line) and (not colours or not sweep_claim(line)))):
                        kind='uncertain:item'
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
        self.present('Activity log',self.append,'SESSION: Manually paused.' if paused else 'SESSION: Resumed; skipped messages will not be recovered.')
    def reset_session(self):
        if not self.running or self.closing or getattr(self,'selecting',False) or getattr(self,'update_busy',False) or getattr(self,'reset_request',None) is not None:return
        # Keep the active configuration, not unapplied edits in Settings.
        colours=getattr(self,'session_colours',None)
        self.reset_request=dict(pitch=self.session_pitch, colours=dict(colours) if colours is not None else None, prices=dict(self.session_prices), loot_prices=dict(getattr(self,'session_loot_prices',{})), party=list(self.party_members), paused=self.pause_gate.snapshot()[0],reduced_rewards=getattr(self,'session_reduced_rewards',False))
        self.stop()
        self.status.set('Resetting — saving this session and finishing buffered OCR…')
    def lifecycle_ui(self,callback,*args,**kwargs):
        # Lifecycle transitions are one-shot, so attempt each control update
        # independently rather than letting a cooldown skip a later transition.
        try:callback(*args,**kwargs)
        except Exception:diagnostic('Session control display failed',exc_info=True)
    def stop(self):
        # Signal the producer before touching any native window or UI control.
        if self.running:
            self.halt.set(); self.running=False; self.ended=time.monotonic(); self.session_end=now()
            self.lifecycle_ui(self.stop_btn.config,state='disabled')
            self.lifecycle_ui(self.pause_btn.config,text='Pause',state='disabled')
            self.lifecycle_ui(self.status.set,'Stopped capturing; processing buffered lines…')
        if self.hud:
            try:self.hud.cancel_placement();self.hud.hide()
            except Exception:
                diagnostic('HUD shutdown failed',exc_info=True)
                self.retire_failed_hud()
        if hasattr(self,'reset_btn'):self.lifecycle_ui(self.reset_btn.config,state='disabled')
    @staticmethod
    def clear_table_rows(tree):
        tree.delete(*tree.get_children())
    def clear_session_review_rows(self):
        if self.review_win and self.review_win.winfo_exists():self.clear_table_rows(self.review_tree)
    ACTIVITY_FILTERS={'All messages':None,'Accepted rewards':'accepted','Reviews & warnings':'review','Other / ignored':'ignored'}
    def filter_activity_log(self,*_):
        selected=self.ACTIVITY_FILTERS.get(self.activity_filter.get())
        follow=self.log.yview()[1]>=.999
        for category in ('accepted','review','ignored'):
            self.log.tag_configure(category,elide=selected is not None and category!=selected)
        if follow:self.log.see('end')
    def clear_activity_log(self):
        self.log.config(state='normal')
        try:self.log.delete('1.0','end')
        finally:self.log.config(state='disabled')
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
            if getattr(self,'_diagnostic_poll_recovery',None) is not None:self.recover_diagnostic_poll()
            library=getattr(self,'item_library_page',None)
            if library is not None and library.installing and library.poll_job is None:
                self.present('Artwork installation completion',library.poll)
            trial=getattr(self,'capture_test_panel',None)
            if trial is not None and trial.busy:self.present('Window capture test',trial.poll)
            with performance.timed('ui_tick'):self.process_inbox()
            if hasattr(self,'telemetry'):
                self.present('Telemetry',self.telemetry.refresh)
        except Exception:
            diagnostic('UI processing exception',exc_info=True)
            # Even a broken status widget must not prevent a mandatory
            # capture stop after an unexpected accounting/UI exception.
            self.lifecycle_ui(self.status.set,'Tracker UI error — see tracker-diagnostics.log in LocalAppData. Stop and restart the session if needed.')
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
                except OSError as e:self.lifecycle_ui(self.status.set,'HUD position not saved: '+str(e))
            elif kind=='done':
                completed=getattr(self,'_completed_chat_workers',None)
                if completed is None:completed=self._completed_chat_workers=set()
                if data not in ('capture','ocr') or data in completed or self.pending<=0:
                    diagnostic('Ignored unexpected or repeated chat worker completion')
                    continue
                completed.add(data)
                self.pending-=1
                if self.running:self.stop()
                if not self.pending:
                    finished=True
                    self.lifecycle_ui(self.start_btn.config,state='normal')
                    self.lifecycle_ui(self.status.set,'Session complete. Review OCR lines and warnings before relying on totals.')
            elif kind=='capture_state':self.capture_state=data
            elif kind=='status':
                if self.running and not self.pause_gate.snapshot()[0] and not data.startswith('Manually paused'):self.lifecycle_ui(self.status.set,data)
            elif kind=='gap':
                self.gaps+=1; self.raw.append((datetime.now().isoformat(timespec='seconds'),'gap',data)); changed=True
                self.present('Activity log',self.append,'WARNING: '+data)
            elif kind=='uncertain' or kind.startswith('uncertain:'):
                ts,line=data; self.gaps+=1; r=self.reviews.add(ts,line,category=kind.partition(':')[2] or None); self.raw.append((ts,'uncertain',f'#{r.id}: {line}')); reviews_changed=True; changed=True
                self.present('Activity log',self.append,f'REVIEW #{r.id} (not counted): '+line)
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
                        self.present('Activity log',self.append,f'REVIEW #{r.id} ({label}): '+line)
                    else: self.present('Activity log',self.append,'✓ (SP majority): '+line)
                    changed=True
            elif kind in ('line','template_line'):
                ts,line=data; event=parse(line); self.raw.append((ts,('template' if kind=='template_line' else 'parsed') if event else 'ignored',line))
                if event:
                    typ,who,item,q,sp=event; self.events.append((ts,typ,who,item,q,sp,line))
                    if typ!='consumable':self.totals[(who,item)]+=q
                    if typ=='xp':self.totals[(who,'SP')]+=sp
                    changed=True
                # The activity display is optional; accounting and raw evidence are not.
                self.present('Activity log',self.append,('✓ [digit template] ' if kind=='template_line' and event else '✓ ' if event else '  ')+line)
        # Retry a stale review display even if no more OCR messages arrive.
        if reviews_changed:self._inbox_reviews_dirty=True
        if getattr(self,'_inbox_reviews_dirty',False):
            if self.present('Review list',self.refresh_reviews):self._inbox_reviews_dirty=False
        if finished:
            # Both completion markers are FIFO after their last events.
            # Any unread capture jobs left by a failed worker must not
            # retain pixels indefinitely or be replayed into a new session.
            jobs=getattr(self,'jobs',None)
            if jobs is not None:
                batches,rows=discard_unread_jobs(jobs)
                if rows:
                    performance.record_unread_capture(batches,rows)
                    self.gaps+=1
                    message=f'OCR worker exited with {rows} unread physical rows in {batches} capture batches; those rows were not counted.'
                    self.raw.append((now(),'gap',message))
                    diagnostic('%s',message)
                    self.present('Activity log',self.append,'WARNING: '+message)
                    changed=True
        if changed:self._inbox_totals_dirty=True
        if getattr(self,'_inbox_totals_dirty',False):
            # Derived tables can fail independently of the authoritative
            # event list. A retry must never prevent final persistence.
            if self.present('Session totals',self.refresh_totals):self._inbox_totals_dirty=False
        elif getattr(self,'_reward_table_dirty',False):self.present('Reward tables',self.render_reward_tables)
        if finished and hasattr(self,'player'):self.lifecycle_ui(self.player.tick,finished=True)
        evidence_ok=True
        if finished:
            try:evidence_ok=self.finalize_ocr_evidence()
            except Exception:
                diagnostic('OCR evidence finalization failed',exc_info=True)
                evidence_ok=False
        if finished:self.lifecycle_ui(self.save_resource_diagnostics)
        if self.session_id and (finished or (self.running and time.monotonic()-self.last_archive_save>=15)):
            saved=self.save_session(quiet=not finished)
            if saved and finished:
                self.lifecycle_ui(self.status.set,'Session saved. Diagnostic bundle saved in diagnostics.' if getattr(self,'ocr_evidence_saved',None) else 'Session saved. Open Session history to rename or merge it.')
                if not evidence_ok:self.lifecycle_ui(self.status.set,'Session saved. Diagnostic export failed — export manually in Advanced settings.')
                elif getattr(self,'ocr_evidence_note',None):self.lifecycle_ui(self.status.set,'Session saved. '+self.ocr_evidence_note)
            if finished and getattr(self,'reset_request',None) is not None:
                request=self.reset_request;self.reset_request=None
                if saved and evidence_ok and not self.closing:
                    # Both old workers have finished and the archive is committed.
                    # Start with a fresh capture baseline and never replay old rows.
                    self.start(rollover=request)
                    if self.running and getattr(self,'history_window',None):self.history_window.refresh()
                elif not saved:self.lifecycle_ui(self.status.set,'Reset cancelled — previous session could not be saved. Retry saving before starting another session.')
                elif not evidence_ok:self.lifecycle_ui(self.status.set,'Reset cancelled — export diagnostics manually before restarting.')
        if self.closing and not self.pending:
            self.closing=False
            if evidence_ok:
                if self.close():return
            else:self.lifecycle_ui(self.status.set,'Close cancelled — export OCR evidence manually before closing.')
        if hasattr(self,'player'):self.present('Player status',self.player.tick)
        self.record_monster_context()
        self.refresh_overview_if_due(force=changed or finished)
    def refresh_overview_if_due(self,force=False):
        """Only idle presentation is throttled; inbox and live vitals stay fast."""
        now=time.monotonic()
        busy=bool(self.running or self.pending)
        if not (force or busy or now>=getattr(self,'_next_idle_overview',0)):return
        self._next_idle_overview=now+.5
        with performance.timed('dashboard_refresh'):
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
        loot=loot_types=0
        if hasattr(self,'session_panel') or hasattr(self,'recent_loot'):
            if not hasattr(self,'dashboard_loot_snapshot'):self.dashboard_loot_snapshot=DashboardLootSnapshot()
            units,types,rows=self.dashboard_loot_snapshot.get(self.totals,self.events)
            if hasattr(self,'session_panel'):loot,loot_types=units,types
            if hasattr(self,'recent_loot'):self.present('Recent loot',self.recent_loot.update_rows,rows)
        if hasattr(self,'trend'):
            if isinstance(self.trend,PrestigeTrend):self.present('Performance chart',self.trend.sample,self.session_id,self.active_seconds,self.totals['You','XP / SP'],self.running,self.totals['You','Adena'],self.kills,self.totals['You','SP'],loot)
            else:self.present('Performance chart',self.trend.sample,self.session_id,self.active_seconds,self.totals['You','XP / SP'],self.running,self.totals['You','Adena'],self.kills)
        if self.started is not None:
            dur=self.active_seconds; xp=self.totals[('You','XP / SP')]; sp=self.totals[('You','SP')]; ad=self.totals[('You','Adena')]
            gross_rates=GrossRateFrame(dur,xp,sp,ad) if isinstance(getattr(self,'dashboard',None),PrestigeCards) and isinstance(getattr(self,'session_panel',None),SessionPanel) else None
            widgets=getattr(getattr(self,'player',None),'widgets',{})
            eta=widgets.get('eta',('', '—'))[1];left=widgets.get('killsnext',('', '—'))[1]
            if hasattr(self,'dashboard'):
                args=(dur,ad,xp,self.kills,self.consumable_report['cost'],self.consumable_report['unpriced'],eta,left)
                if isinstance(self.dashboard,PrestigeCards):self.present('Dashboard cards',self.dashboard.update_metrics,*args,sp=sp,loot=loot,types=loot_types,gross_rates=gross_rates)
                else:self.present('Dashboard cards',self.dashboard.update_metrics,*args)
            if hasattr(self,'session_panel'):
                rate_options={'gross_rates':gross_rates} if gross_rates is not None else {}
                self.present('Session statistics',self.session_panel.update_metrics,dur,xp,sp,ad,loot,self.kills,self.consumable_report['cost'],self.consumable_report['unpriced'],**rate_options)
        elif hasattr(self,'session_panel'):self.present('Session statistics',self.session_panel.update_metrics,0,0,0,0,0,0)
        if self.started is not None:
            if hasattr(self,'progress_ring'):self.present('Character progression',self.progress_ring.update_metrics,widgets.get('level',('', '—'))[1],widgets.get('progress',('', '—'))[1],f'{sp:,}',eta)
            if hasattr(self,'cost_status') or hasattr(self,'loot_status'):
                if not hasattr(self,'dashboard_summary_cache'):self.dashboard_summary_cache=DashboardSummaryCache()
                if hasattr(self,'cost_status'):set_text(self.cost_status,self.dashboard_summary_cache.cost(self.consumable_report,ad,dur))
                if hasattr(self,'loot_status'):set_text(self.loot_status,self.dashboard_summary_cache.loot(self.loot_report,dur))
            status=f'{"PAUSED  |  " if self.running and self.pause_gate.snapshot()[0] else ""}Active {int(dur)//3600:02}:{int(dur)%3600//60:02}:{int(dur)%60:02}  |  SP {sp:,}  |  Capture/OCR warnings {self.gaps}  |  Pending review {len(self.reviews.pending)}'
            extra=party_summary(self.current_party_report())
            if extra:status+='\n'+extra
            if self.stats.get()!=status:self.stats.set(status)
    def refresh_totals(self):
        self.party_cache=None
        if hasattr(self,'dashboard_loot_snapshot'):self.dashboard_loot_snapshot.invalidate()
        if hasattr(self,'player'):self.player.sp_cache=None;self.player.manual_xp_cache=None
        stats=self.session_statistics()
        self.kills=stats.kills
        if hasattr(self,'monster_library'):
            if not hasattr(self,'live_monsters'):self.live_monsters=monsters.LiveMonsterCounts()
            self.monster_counts_cache=self.live_monsters.update(self.events,self.monster_kills,self.monster_contexts,self.monster_tracking)
        if hasattr(self,'loot_status'):self.loot_report=stats.loot
        if hasattr(self,'consumable_tree'):self.consumable_report=stats.cost
        self._reward_table_dirty=True
        self.present('Reward tables',self.render_reward_tables)
        if getattr(self,'party_setup_window',None):self.present('Observed party recipients',self.party_setup_window.refresh_observed)
    def sync_reward_rows(self,slot,tree,rows):
        if not hasattr(self,'_reward_table_snapshots'):self._reward_table_snapshots={}
        snapshot=self._reward_table_snapshots.get(slot)
        if snapshot is None:
            snapshot=self._reward_table_snapshots[slot]=OwnedTableSnapshot()
        snapshot.sync(tree,rows,writer=sync_rows)
    def render_reward_tables(self):
        # Derived reports above are mandatory; native widgets are not.
        if hasattr(self,'consumable_tree'):
            rows=[]
            for r in self.consumable_report['rows']:
                unit=money(next(iter(r['prices']))) if len(r['prices'])==1 else 'Not set'
                rows.append((('cost',cost_key(r['item'])),(r['item'],f"{r['uses']:,}",unit,money(r['cost']) if r['priced'] else '—')))
            self.sync_reward_rows('cost',self.consumable_tree,rows)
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
        self.sync_reward_rows('loot',self.tree,rows)
        self.loot_rows=editable
        self._reward_table_dirty=False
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
            messagebox.showinfo('Consumable costs','Select a recorded consumable first, or use Library → Prices & valuations to set a future default.',parent=self.root);return
        name=self.consumable_tree.item(selection[0],'values')[0];k=cost_key(name)
        value=simpledialog.askstring('Consumable cost',f'{name}: Adena per observed activation. Enter the combined cost, or unit price x units (e.g. 8 x 2 for two shots). Blank removes the price. Applies to ALL recorded activations in this session; do not use a single rate across different weapons.',initialvalue=self.session_prices.get(k,''),parent=self.root)
        if value is None:return
        try:
            if value.strip():self.session_prices[k]=activation_price(value)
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
        value=simpledialog.askstring('Default cost',f'{name}: Adena per activation for future sessions. Enter total, or unit price x units (e.g. 8 x 2). Blank removes the default. This does not reprice saved sessions.',initialvalue=self.default_prices.get(k,''),parent=self.root)
        if value is None:return
        try:
            defaults=dict(self.default_prices)
            if value.strip():defaults[k]=activation_price(value)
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
            from workspace_navigation import child_caption
            button=self.nav_buttons['review']
            label=self.nav_caption('review')
            if button.cget('text')!=label:button.configure(text=label)
            child=self.section_children['review']
            text=child_caption('review','OCR reviews',len(self.reviews.pending))
            if child.cget('text')!=text:child.configure(text=text)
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
        PageHeader(win,'OCR reviews','Correct uncertain messages. Already-counted amounts remain locked.',padding=(10,0)).pack(fill='x',pady=(0,8))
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
        evidence_header=ttk.Frame(win);evidence_header.pack(fill='x',padx=10,pady=(9,2))
        ttk.Label(evidence_header,text='Captured message & evidence',style='Section.TLabel').pack(side='left')
        ttk.Button(evidence_header,text='Diagnostics settings →',command=lambda:self.open_settings_section('Advanced'),style='Compact.TButton').pack(side='right')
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
        self.review_edit.pack(side='left',fill='x',expand=True)
        self.review_native_btn=ttk.Button(self.review_item_frame,text='Use native suggestion',command=self.select_native_review)
        self.review_native_btn.pack(side='right',padx=(8,0))
        self.review_hint=tk.StringVar();self.review_hint_label=wrapped_label(editor,textvariable=self.review_hint,limit=740);self.review_hint_label.pack(fill='x',pady=(5,0))
        buttons=ttk.Frame(win,padding=10); buttons.pack(fill='x')
        self.approve_btn=ttk.Button(buttons,text='Approve & count',command=self.approve_review,style='Primary.TButton'); self.approve_btn.pack(side='left')
        self.dismiss_btn=ttk.Button(buttons,text='Dismiss (ignore)',command=self.dismiss_review); self.dismiss_btn.pack(side='left',padx=8)
        ttk.Label(buttons,textvariable=self.review_count,style='Muted.TLabel').pack(side='right')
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
        from party import saved_names
        observed=[x['name'] for x in self.current_party_report().get('observed_recipients',[])]
        self.review_who_entry.configure(values=['You',*saved_names([*getattr(self,'party_members',[]),*observed])])
        self.review_edit.configure(values=fields['options'])
        self.review_input.set(fields['full'])
        self.review_mode()
        self.dismiss_btn.config(state='normal' if r else 'disabled')
    def select_native_review(self):
        r=self.selected_review()
        if not r:return
        suggestion=native_suggestion(r,parse)
        if suggestion and effective_category(r,parse) in (None,'item'):
            self.review_kind.set('item')
            self.review_input.set(suggestion)
            self.review_mode()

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
            suggestion=native_suggestion(r,parse) if kind=='item' else ''
            self.review_native_btn.configure(state='normal' if suggestion else 'disabled')
            self.review_hint.set('Correct the full usage message, e.g. Use Soulshot: D-Grade.' if kind=='consumable' else 'Native suggestion available — select it, check the recipient and quantity, then approve.' if suggestion else 'Correct the full item message for personal or party loot.')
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
        active=False
        if self.hud and self.api:
            try:
                report=getattr(self,'consumable_report',{})
                net=getattr(self,'hud_net_adena',False)
                player=getattr(self,'player',None)
                seconds=self.active_seconds
                def widgets():
                    return dict(getattr(player,'widgets',{}),loot=('LOOT/H',rate_text(getattr(self,'loot_report',{}).get('value',0),seconds)),cost=('COST/H',rate_text(report.get('cost',0),seconds)))
                active=self.running and self.hud_enabled.get() and not getattr(self,'selecting',False)
                with performance.timed('hud_update'):
                    self.hud.update(self.api,self.target,self.region,active,seconds,self.totals[('You','Adena')],self.totals[('You','XP / SP')],self.kills,paused=self.pause_gate.snapshot()[0],consumable_cost=report.get('cost',0) if net else None,unpriced_uses=report.get('unpriced',0) if net else 0,widgets=widgets,vital_widgets=getattr(player,'widgets',{}),protected=player.protected_all() if player and active else (),capture_state=getattr(self,'capture_state','SESSION ACTIVE'))
            except Exception as e:
                diagnostic('HUD update exception',exc_info=True)
                self.retire_failed_hud()
                self.lifecycle_ui(self.hud_enabled.set,False)
                self.lifecycle_ui(self.append,f'HUD disabled: {e}')
        label='Cancel HUD move' if self.hud and self.hud.placement is not None else 'Move HUD in game'
        if self.move_btn.cget('text')!=label:self.move_btn.config(text=label)
        # Full-rate input/position polling matters only for enabled overlays.
        # A hidden HUD still receives a periodic update and resumes promptly.
        self.root.after(25 if active and self.hud else 150,self.hud_tick)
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
            with performance.timed('session_checkpoint'):
                self.archive.save(self.session_id,'Session '+self.session_date.replace('T',' '),snapshot(self))
            return True
        except Exception as e:
            if quiet:
                diagnostic('Session checkpoint failed',exc_info=True)
                self.present('Activity log',self.append,f'WARNING: Session checkpoint failed: {e}')
            else:self.lifecycle_ui(messagebox.showerror,'Session save failed',f'{e}\nYour current session remains in memory. Retry or export CSV before closing.')
            return False
    def clear_deleted_session(self):
        # The stopped session can no longer be checkpointed or resurrected.
        self.session_character=None;self.session_character_changed=False
        self.target_tracking=None;self.target_timeline=None
        self.session_id=None;self.session_date=None;self.session_end=None;self.session_complete=None
        self.started=None;self.ended=None;self.active_seconds=0;self.events=[];self.raw=[];self.totals.clear()
        self.sp_anchor=None;self.sp_live=False
        self.monster_kills={};self.monster_contexts=[];self.monster_counts_cache=None;self.monster_tracking=False
        self.kills=0;self.gaps=0;self.party_members=[];self.party_periods=[];self.party_cache=None;self.reviews=ReviewQueue()
        self.lifecycle_ui(self.clear_activity_log)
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
            r=self.archive.record(id)
            if r['kind']!='original':raise ValueError('Only original sessions can be opened for review.')
            d=r['data'];events=[tuple(e) for e in d['events']];raw=[(ts,status,line) for ts,status,line in d['raw']]
            # Stage every required field and conversion before replacing
            # the active session. A damaged saved record must not leave a
            # hybrid of the previous and selected sessions in memory.
            staged=dict(session_id=id,session_date=d['start'],session_end=d['end'],
                session_complete=d['complete'],active_seconds=d['seconds'],events=events,raw=raw,
                session_character=clean_character(d.get('character')),session_character_changed=d.get('character_changed') is True,
                target_tracking=validate_tracking(d.get('target_tracking')),target_timeline=None,
                reviews=review_queue(d),totals=totals_for(events),gaps=d['gaps'],
                session_prices=clean_prices(d.get('consumable_prices',{})),
                session_loot_prices=clean_prices(d.get('loot_prices',{})),
                party_members=list(d.get('party_members',[])),party_periods=list(d.get('party_periods',[])),
                sp_anchor=clean_anchor(d.get('sp_anchor')),monster_kills=dict(d.get('monster_kills',{})),
                monster_contexts=list(d.get('monster_contexts',[])),monster_tracking=bool(d.get('monster_tracking',False)))
            label=f"Opened saved session: {r['name']}. Reviews will update the archive and merged reports."
        except Exception as e:messagebox.showerror('History',str(e));return False
        self.__dict__.update(staged)
        self.party_cache=None;self.sp_live=False;self.monster_counts_cache=None
        self.started=time.monotonic();self.ended=self.started
        self.lifecycle_ui(lambda:self.party_status.set(self.party_label('Saved session party',self.party_members)))
        self.lifecycle_ui(self.clear_activity_log)
        for ts,status,line in self.raw[-100:]:self.present('Activity log',self.append,f'{status}: {line}')
        self.review_selected=None
        self.lifecycle_ui(self.clear_session_review_rows)
        self._inbox_totals_dirty=not self.present('Session totals',self.refresh_totals)
        self._inbox_reviews_dirty=not self.present('Review list',self.refresh_reviews)
        self.lifecycle_ui(self.status.set,label)
        return True
    def close(self):
        trial=getattr(self,'capture_test_panel',None)
        if getattr(trial,'busy',False) is True:
            trial.cancel()
            messagebox.showinfo('Window capture','The capture test is stopping. Close after it finishes.',parent=self.root);return False
        if getattr(getattr(self,'item_library_page',None),'installing',False) is True:
            messagebox.showinfo('Item artwork','Artwork installation is in progress. Close after it finishes.',parent=self.root);return False
        if getattr(self,'diagnostic_export_busy',False) is True:
            messagebox.showinfo('Diagnostics','A diagnostic operation is in progress. Close after it finishes.',parent=self.root);return False
        lock=getattr(self,'archive_backup_lock',None)
        if lock is not None and lock.locked():
            messagebox.showinfo('History backup','A history backup is in progress. Close after it finishes.',parent=self.root);return False
        if getattr(self,'selecting',False):return False
        if getattr(self,'update_busy',False):
            messagebox.showinfo('Update in progress','The update is being verified. Close after it finishes or reports an error.');return False
        if self.running or self.pending:
            if self.closing:return
            self.reset_request=None
            self.closing=True
            self.stop()
            self.lifecycle_ui(self.start_btn.config,state='disabled')
            self.lifecycle_ui(self.status.set,'Saving session — finishing buffered OCR before closing…');return
        if getattr(self,'_diagnostic_save_failed',False) and not self.diagnostic_session_replacement_allowed():return False
        if not self.save_session():
            if not messagebox.askyesno('Quit without saving','Session could not be saved. Close anyway? Unsaved changes will be lost.'):return False
        if getattr(self,'hud_opacity_save_job',None) is not None:self.lifecycle_ui(self.flush_hud_opacity)
        if self.hud:
            try:self.hud.close()
            except Exception:diagnostic('HUD close failed during application shutdown',exc_info=True)
        if getattr(self,'_failed_hud_setup',None) is not None:
            self.retry_failed_hud_setup_cleanup()
        App.lifecycle_ui(self,self.save_resource_diagnostics)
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
        # Exercise lazy runtime-only comparison modules in the frozen app,
        # rather than trusting source imports or bundling the training tools.
        reviewed_indexes=False
        composition_indexes=False
        if BUILD_CHANNEL=='experimental':
            from reviewed_yellow_shadow import DIGITS,NAMES,numeric_index,name_index,numeric_candidate,name_candidate
            from reviewed_colour_shadow import RECORDS,colour_index,blue_candidate,green_candidate
            from paired_glyphs import profile_index
            checks=[('adena',180,9,label,w,bits,numeric_index()) for label,w,bits,_ in DIGITS]
            checks.extend(('adena',t,12,label,w,bits,name_index(t)) for t,label,w,bits,_ in NAMES)
            checks.extend((p,t,h,label,w,bits,colour_index(p,t)) for p,t,h,label,w,bits,_ in RECORDS)
            for profile,t,h,label,w,bits,index in checks:
                key=bytes.fromhex(bits)
                baseline=profile_index(profile,t,h).get(w,{}).get(key)
                if index[w][key]!=(baseline if baseline is not None else {label}):
                    raise RuntimeError('Frozen reviewed glyph index mismatch')
            blank=np.zeros((19,345,3),dtype=np.uint8)
            if any(reader(blank)[0] is not None for reader in (numeric_candidate,name_candidate,blue_candidate,green_candidate)):
                raise RuntimeError('Frozen reviewed glyph blank control failed')
            reviewed_indexes=True
            from native_candidate_selftest import verify
            verify()
            composition_indexes=True
        with mss.mss() as capture:
            if not capture.monitors: raise RuntimeError('Screen capture unavailable')
        output.write_text(json.dumps({'ok': True, 'ocr': version, 'text': result, 'game_text': game_result,'archive_backup': True,'archive_lease': True,'reviewed_indexes':reviewed_indexes,'composition_indexes':composition_indexes,'app_version':VERSION,'channel':BUILD_CHANNEL}, indent=2), encoding='utf-8')
        return 0
    except Exception as exc:
        output.write_text(json.dumps({'ok': False, 'error': repr(exc)}, indent=2), encoding='utf-8')
        return 1

def native_capture_self_test(report):
    """Explicit build-only owned-window check, no session or saved game binding."""
    import json, importlib
    output=Path(report)
    try:
        if BUILD_CHANNEL!='experimental':
            raise RuntimeError('Experimental only')
        if importlib.util.find_spec('cv2') is not None:
            raise RuntimeError('Unexpected OpenCV in minimal capture build')
        result=importlib.import_module('smoke_window_capture').run()
        output.write_text(json.dumps(result,indent=2),encoding='utf-8')
        return 0 if result['passed'] else 1
    except Exception:
        output.write_text(json.dumps({'passed':False,'error':'native_self_test_failed'}),encoding='utf-8')
        return 1


if __name__=='__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--native-capture-self-test':
        sys.exit(native_capture_self_test(sys.argv[2]))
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
        with performance.timed('startup_ui'):
            App(root)
    if getattr(sys,'frozen',False) and '--after-update' not in sys.argv:
        from startup_update import StartupUpdater
        startup=StartupUpdater(root,open_tracker)
    else:open_tracker()
    try:root.mainloop()
    finally:lease.release()
