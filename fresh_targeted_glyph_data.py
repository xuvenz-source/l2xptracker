"""Six visually verified historical pairs found by the fresh gap audit.

Source rows predate the 13:39 UTC cohort. Both threshold shapes match
the highlighted target span exactly, after removing empty descender
padding. These are targeted recovery observations, not unseen validation.
"""
OBSERVATIONS=(
    ('20261203T131958141162/row-09','xp','X',9,5,'0454c2395100','045442295100'),
    ('20261203T131958141162/row-20','adena','Y',9,7,'8289214102040810','8089214102040810'),
    ('20261203T131958141162/row-27','adena','A',9,7,'1070a1404f910182','1030a1004f910182'),
    ('20261201T135841504470/row-02','adena','6',9,6,'39083e8e187270','39083e8e185270'),
    ('20261202T142539808045/row-23','item','A',9,7,'1030a1004f910182','1030a1004f900182'),
    ('20261203T131958141162/row-30','adena','Y',9,7,'8289a14102040810','8089214102040810'),
)
