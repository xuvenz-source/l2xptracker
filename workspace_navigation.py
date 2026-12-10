"""Workspace information architecture, independent of Tk and tracker state.

Page IDs stay stable for HUD links, command search and existing callbacks.
Only the presentation/navigation layer changes.
"""
SECTIONS=(
    ('dashboard','Overview','▦',(('dashboard','Dashboard'),('progression','Progression'),('loot','Loot & Adena'))),
    ('history','History','◷',(('history','Sessions'),('target_history','Monster history'))),
    ('monsters','Library','◇',(('monsters','Monster library'),('item_library','Item artwork'),('price_library','Prices & valuations'))),
    ('review','Activity','☷',(('review','OCR reviews'),('kill_review','Monster reviews'),('activity','Activity log'))),
    ('settings','Settings','⚙',(('settings','Preferences'),('party','Party setup'))),
)
PAGE_GROUP={page:group for group,_,_,pages in SECTIONS for page,_ in pages}
SECTION_PAGES={group:pages for group,_,_,pages in SECTIONS}
SECTION_LABELS={group:label for group,label,_,_ in SECTIONS}
SECTION_ICONS={group:icon for group,_,icon,_ in SECTIONS}


def group_for(page):
    return PAGE_GROUP.get(page)


def primary_caption(group,collapsed=False,reviews=0):
    label=SECTION_ICONS[group]
    count=max(0,int(reviews)) if group=='review' else 0
    badge=str(min(count,99))+('+' if count>99 else '') if count else ''
    if not collapsed:label+='   '+SECTION_LABELS[group]
    if badge:label+='  '+badge
    return label


def child_caption(page,label,reviews):
    if page=='review' and reviews:return f'{label} ({reviews})'
    return label

# Keep established settings keys; use task-oriented captions and groups.
SETTINGS_GROUPS=(
    ('GAME',(('Tracking','Capture & tracking'),('Recognition','Chat recognition'))),
    ('DISPLAY',(('HUD','Game HUD'),('Player status','Health & mana'),('Appearance','Theme'))),
    ('APPLICATION',(('Updates','Updates'),('Advanced','Diagnostics & data'))),
)
