"""Historical foreground-only XP observations; offline overlay, not live inventory.

Visual labels checked against raw screenshots from diagnostics.7z.
Source export UTC and row are retained. No RGB backgrounds, player names,
OCR text or generated shapes. Joined internal gaps are not split.
"""
from historical_glyph_training import EARLIER_XP as OBSERVATIONS

# 0.63.44 12:13 UTC archive, not used for the above observations.
# Full paired foreground masks differ from earlier archive rows after
# translation normalization. Earlier repository evidence may still overlap
# at character/word level. Expected numeric labels independently read.
# row, profile, y, x, height, width, expected tuple, compressed pair
VALIDATION=(
('row-03','adena',4,23,9,154,(99,),'eJxrY2BQYIAAFnY+hgYHBgZBBgYOqBAjs4pDgQADA1u7INPhCXOY20UTDx9o5RCxKUw8sFjFoUPIp3GCistJAUUnVkEjFw6BVgElnkkKLpKCSi48AU0qHhPZWBRdOGaq/JA3cvGfyPj5wU/hJz6NHIFMKm4KLBwThViA1im5NAopOKs4dAr2MDapuBwUYGIRCDRwmSlQcEHJJPGBTaagnA07H4vw8YlyDg34Xcuk4mAAdC0LLtd6NAqouHQCXcsCdCDYtSxA13KCOAENpLq2A2idSyPQtQyBCkBDEa41AbnWfaKUAwBA9VAN'),
('row-04','xp',4,23,12,203,(217,7),'eJy10LFKxEAQBuA/m8EsV22CxSGCk70TLBWusJIcLLgp7X0BSzsrmWhh7Mw9geAL+AgBlXTiI6TwQdw7PIRDDxT8y5kp5v8EYCyioeKrHYklTC6jVy0gLFPo1tgCYVJUwHPx+D5C3zW7w4tIk6qrlxsxxm5SnSoYhWwsFXLIuaHaKEVTfaK4ZHjrGsWamRiNhQwlH7DzSVuSnx05EEUdZuPC4JRypxtIyreZC69U2BPrasIA4qtsBMWp9ZGBgb4j34Qfp2b/zU7QTw4eymQr6UIfnKX3HNe8rPFVaDXy08J8c/knsBj9UwA7/AS7XoBhBSz/LRii4zkYsL0GTK8Fa+dgG/8H9gGIjlki'),
('row-05','xp',4,23,12,200,(258,9),'eJy10DFKA0EUxvHvvR2SEcLybEV0WaawsMhCithtYAgzjWdIaZkjzCriVpF4BT3INrbiEVJ4EGcSNSgaRPBVA38ew/sFoMB6NDi7XSCPzzDL5/YjAAy3r1wKUtSo5PRMd+PqxU+PYuC2ebxpdGFP9qRUKBSMJ8a5ztpg6hTkOoY7qEvjpUTIScO4Rg/qFEy2MjEcl8AyW5Bx4YLmKViG3WxgyS3HAKol/mFnsGw8YhDlUhBMZPhcjrAaVfe+f9B/GkDTwzR0h5P3G7bXfJ1fh/A3K3TjYbTK36yu1lb0yQqkv7fq/WjFGyvssKKdVl2y6v2X1SvPt1L1'),
('row-06','xp',4,23,12,200,(258,9),'eJy10DFKA0EUxvHvvR3iBMIwtiK6LFNYWGQhRew2MISZxjOktMwRZhOCW0XiFfQg29iKR0jhQZxJjEHRIIKvGvjzGN4vADk2I8HZ3RIqPsNETe1HABjuWLgUdF6h1JdXsh2Wr358FgM39dNtLXN70dWFQC5gPDGuZdYEU6WgFzHcQ8yM1wWCIgnjatmrUjDZ2sRwXgCrbEnGhRuapmAZdruBFTccA6jS8Q87gWXjEYMWLgWNke6/FAOsB+WD75wcPStIehyH9nS0u2F/zdf5dQh/s0I77Ecr9W4131jRJyuQ/N6q86MVb61wwIoOWrU7q95/WL0B0TRS9g=='),
('row-07','xp',4,23,12,200,(258,9),'eJy10DFKA0EUxvFv3g5xhDA8W5G4LFNYpMhCithtYAgzTc6QMmWOMKuIWyXEK+hBtrEVj5DCgziTGEVRkEBeNfDjMbx/AHJsR4Gy1RI6PsNML+wnAAR3Jl0CziuU3L9W7ah885NeBGrq5/ta5fbqlAuJXMJ4QZiqrAmmSsB3ER4gb4znAkELBeNq1a0SmGxjIlwWwDpbCuPCXCwSWILdbWBNDUWAqDj+YWewZDwisHQJGGMevBZDbIblo++cn7xoKPE0Ce3FeH/D1zU/598QDmuFdjSIrfRHq9ttK/GtFYT6vVXnz1a0a4WDW7X7Vt1jtHoH1RRS/g=='),
)
