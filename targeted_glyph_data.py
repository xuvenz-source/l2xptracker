"""Targeted archive observations from visually checked earlier source rows.

Only isolated foreground masks, not full lines or player identifiers.
The six training pairs are separate from the reserved replay source rows.
The quantities are visually read from original green loot messages;
some reserved masks repeat trained shapes and are not unseen glyph tests.
"""
OBSERVATIONS=(
    ('20261201T135841504470/row-08','adena','o',9,6,'0007b286187270','00073286187270'),
    ('20261202T052544643582/row-01','item','O',9,8,'384280818181804238','184280818181804218'),
    ('20261201T143007825111/row-04','item','4',9,6,'0862928bf08208','0862928bf08208'),
    ('20261201T155510154462/row-01','item','2',9,5,'7042111000f8','7042110000f8'),
    ('20261201T143007825111/row-05','item','3',9,4,'e1060110c0','e1040110c0'),
    ('20261201T171228263372/row-07','item','5',9,5,'fc21c00422e0','fc21c00420e0'),
)

# The 12-row source baseline is preserved, including empty descender rows.
QUANTITY_VALIDATION=(
    ('20261201T153712747523/row-08','2',12,5,'7042111000f80000','7042110000f80000'),
    ('20261201T171228263372/row-08','3',12,4,'e1060110c000','e1040110c000'),
    ('20261202T094452881549/row-22','2',12,5,'7042111000f80000','6042010000f80000'),
    ('20261202T094452881549/row-23','4',12,6,'0862928bf082080000','0862928bf082080000'),
    ('20261202T111944364438/row-02','5',12,5,'fc21c00422e00000','fc21c00420e00000'),
    ('20261202T142539808045/row-02','23',12,12,'70e081080086100001001000f8c000000000','60e001080004100001001000f8c000000000'),
    ('20261204T121327143396/row-01','2',12,5,'7042111000f80000','7042110000f80000'),
)
