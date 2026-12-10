"""Observed numeric foreground groups from the final 0.63.56 archive.

Rows 01 and 04: 1,622 XP / 82 SP. Rows 03, 05, 09 are reserved
temporal controls, not independent number values. Row 06: 387 Adena.
No inferred glyphs, cross-colour pooling, or screenshot backgrounds.
"""
NUMERIC_RECORDS={
    'xp':(
        ('1',9,3,'592492e0','592492e0'),
        ('6',9,6,'19002c82184030','19002c82184030'),
        ('2',9,5,'7042110000f8','7042110000f8'),
        ('8',9,5,'746287463060','746203463060'),
        (',',12,1,'0060','0060'),
    ),
    'adena':(
        ('3',9,5,'f042618423f0','7042600422f0'),
        ('8',9,5,'746387463170','746387463170'),
        ('7',9,6,'fc108210421840','fc108210420840'),
    ),
}
NUMERIC_TEMPORAL={'xp':(('8',9,5,'746287463070','746283463060'),),'adena':()}
