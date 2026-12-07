"""First 0.63.48 accepted chat cohort, 14:57 UTC, visually audited."""
import base64,hashlib,zlib
import numpy as np

ENCODED='eNrt2UFPG0cUB/C348EsyIHxEqkYITJeb0MPPQTqA0ioGjubZjkFesqttOIDmJsr9TAG2tgtFV73FKkHSiPl0EuOPaJAG7g036DaJki9Qnrh2FnbBRl7l3Fqp+129mJbGrC9sz//33sLENVDB0DNpxzoZ2crUADAgzfg97aliIJ2/oJQpiep/8eOhjr83wP25DgD3jP37fEiofmBZOyrUbCgRNpWLhnU1oHp4NQQHplMx8rcYnyMs3LbUvI5MXEN8Lq1SEzxkm+CYTECCdb+vfLlpKGdGDnD2naB3mYv+aJBxdf9sW0pTtu6CzxJK4atc0JhGewKAQxL7adAM7GzBTq3KxSLN6U2N23/c+r08lItdg1l2Ejs9kS2urZT8PaAXTOzo99qByRwM7QuNo7LL2Wgjv+KmRh4+8LMXNPMYIAZ1GpG0/ti5vummbm/ZQa6NJOom/lYmVFmpM3I5MwlMzFhxulTzpD+5AxWZpSZvuTMqMoZZSYKBxab7RFLE5fIJ+KZeAg8EPE3FQFHMNN4Frz5+m+8tPrDL/ffOyRfaPB4NBG8dpNTtm6XTbw5zDhnrBS8NJ+DxB3TTqYZtuhdajnBS9OTZ7Drpg+rO+jDt2i1Nr0XuJSUGCw71evOkjakE6dihP3CcNAtZ5g6bEvHll0OPgfaxgPtmZGZJ/s0P669mMjOh+4Dkt+yPslSx2uYyffJDMDjAQkzIMxA78yMn4Hppsu9NQN/mdHZFlxlJq79ZGRm6mbg6UR2RpmJam1GG7WZdnVtVg6pzWh3c7MhUZth2bkZ9WuzpExtljuvze72o58h9Mp+Rs3NVD/TVT+jZs3KTCTNrDTM6FRUZZQU/J/ioPKhaQb7m07mnFuTgYWc9t2xMDMNf/y69u5cEZvvDE/NPfE6r12uiZy5yY6y2J1dRUlrIDVrB3wG30yiRvNfxh3X1PRdLB4Cqj7fzOziSfpOyrrnwuZHG8f33NmA8tQ3M87Jbrlm6TxPS4YlDHU+BambwsxKomYvjmGWprmBMexUO5+CwW2U+Xkq9jx1XD71igW6XnyVOVQXXBTM0L6YSR/Uzbzo0oztm0lKmwHxgN+sGbPFDBswgs2InPlgKradenRhxlEXXPTMzJ/oWNIM5SNI0oy4tkYn7xdkzNxYQOWHQRAumdkHy3HjUmZo6dX04UMpM4RVBAQuY6bKUGU9YBJxyczaXm7h0+QjdcFFqJ95HTPx3pjxZwAWq1zHrlk3o7thZrBvBl2YQW/eDPPNGJhR3wySMbNTnNnLZZWZSPYz1JOuzQrVsH6mxYxuS9dm2JTuZ1BSup8p6dK1GdvMydZmNO/3M4tStdmJp/qZiOZMr8ykuzRznjPCTHg/c5EzKAn/jJnznMmzsBlABzOqn4lgzqQ86dosoYf0MxdzswVhZhiL2qwo0c+soqEE2pLtZzaQbD/zwJOuzRgNrc0ac7Nv7CM/Z8jKU9HPHIbPzebrc7Mhz+9njtUFFz0zQz0y05ozdTNyMwBhpvxvNtNSm5EV6RlAw4zqZyJo5lR+BoDD5mbNfuZlwwySnZutorj83EyTN8NZb3OmaeZW6Nzs67qZ5w0zp2puFh0zrbPmtW7MSM/NrjZjsaNGP+ObkZybwYb03Kx3Zlr6GSo7N6ubUXOzaObMWUHaDGNX50z392em3pfPGXddOmecnLQZi0rnTIZK12aeqs2imjNdmYn37p7mec4IM7L3ZzSXS+dMz8y05EyaSt+fEWb+ZznzJ97NkUY='
DIGEST='4ab3d60fcc1dd416e9c6f1b4a81310c3f24e81b67903e7b9681bb7d1a6217b88'
XP='You have acquired 559 XP and 25 SP.'
META=[('xp',XP),('xp',XP),('shot','Use Spiritshot: No-Grade.'),('xp',XP)]+[
    ('adena',f'You have obtained {amount} Adena.') for amount in (104,165,110,143,135,156)]
def cases():
    raw=zlib.decompress(base64.b64decode(ENCODED,validate=True))
    if len(raw)!=16400 or hashlib.sha256(raw).hexdigest()!=DIGEST:raise ValueError('1457 chat evidence digest')
    for i,(kind,line) in enumerate(META):
        pair=raw[i*1640:(i+1)*1640]
        lo,hi=(np.unpackbits(np.frombuffer(pair[j:j+820],np.uint8),count=6555).reshape(19,345).astype(bool) for j in (0,820))
        if np.any(hi & ~lo):raise ValueError('threshold nesting')
        row=np.zeros((19,345,3),np.uint8)
        low,high={'xp':((235,0,235),(255,0,255)),'shot':((0,170,230),(0,170,255)),'adena':((180,180,0),(255,255,0))}[kind]
        row[lo]=low;row[hi]=high
        yield i+1,kind,line,row
