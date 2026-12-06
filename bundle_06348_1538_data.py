"""0.63.48 15:38 UTC snapshot: disputed blue, green and cash rows.

Human-checked original transcripts and exact threshold masks. No RGB
background, player identity or unverified numeric labels.
"""
import base64,hashlib,zlib
import numpy as np
ENCODED='eNrt3E9PG0cUAPA3u4MzRls6dlBrIgvNmm3ooYdAORiJw9gsdDnlz6U9EhSpV8iJ3sbg4HWEEptee6AJUg698BFQYzVwab9BZBI+QP9c6K2zNiCIPPa6tevEnjlgCy2SmZnfvvdmZg3Qrw0zQFXqIMCwIt/JF2UzKCD5E4QBU4CIfKdsiByL3IOffv3my8PRLQQvPrbU1+YF4xuun3Lzw54Q3MupL81m6MhCyo3ZHDvsK+Z4QnmpnTxFz8r2YWnXuPcpK+1MHigvpTkOd73SqHcHjRHqFePqD0DELo463rDj8W0fO25R3QdmoYBexSe+oy9ZNoHe3JiZbToORvghQ20MrwDdumEGLsxAG2YgpBka1gzOD3Nphjc1A9YVM9DMDLRvJtrKjJyERJph0gyRZnx1H6DNrcDM7IWZKW1Gm+mFGWqFjzO9NlO4akbHmT40k+2SGYAX10KYAWkGOhdnEqeQKtt+Z83AuRnCt6GVmUhgZqpmBn7WcaavzJiVYMzMA+YZ8kYaYTDXuK8DM8F8QnJ8cYDMpCDFcYWZopU+LuSMo69/2P9WILLMRo+PhcJMjgmH53CRulGAPUJJlLLGcWbOK2XiLPFYIssKyGbJifyrxnGGTr5K/k3RQmq+bPPVz2wcj7unjc2Qe5DhvgxM7PPSLsRKG9FYijesZwSOAhMuxCUyXgJyIPJ+mTW41twsmJX028IN84mz+NDeAmyLufnFAms6GuEHrkvIdGvDDDozI3+R7JiZzfBmWN2MHN89oIQozMCcRzPGO2agmRlo3wxVmwGBSc0MDcxQaQakmUZ9IOsZs3Lr7dZlM8n5xS1tZnDXzbpVz3i9rGdar5sJiIarZ0xdz+h65r+Y6UE9k6zVM91aAwhTz1xaNwO9btZHjZwNF2FSC1uV90dlNxusPlw4qB8orSFSNVbh+ycTsPJ67YvEOnn+iYEWVZfeiTOXAI9iXDZcLOOMIVQfgT6iKbzDso8Nr5wyUqM853LV/5X1Y/HM7/ZC1LldRrFhxp9XVbcN2yVlEPSZv+MQ4T+iLKbsApTC3jZAyV2imLvYJ55qBiPzI2OCj6AnY3v+2u5DyzXzST2D+9MM6ogZCMyYdTPpFmaMmhkUmMGYk5ZmIDBTOjMDzcygjpuBuhlaNwMtzVg1M/frZhLajK5nBq+eAV3P6KbrGV3P6NZmbrZ8OTejq1VKwuVmactPKoGhH09kbjYJf71em0uvY8MdHk/vK3KjuzvMjd7kRzO4PP3AQDNDY9MuUedmVlDPRGQ9g9AIli+WOjebXpK52ZjMzSBX3Dy5XZ5ukpslznOzTD4Td2Su1rgLxm7ipe1l63v36Drm9sb9oet4qdS4C649NSZ+GTd/mz3x/6iun1Y31v+cONQTrh/MsH9rBjczY1dqZt7IeqYdM25gJtYFM6RTZoJ6ZtnacZdqZthQHHsqM7KeWRw3n8p65sKMpydcf+RmV/c0I53c0yy0vad5dg6A9PIcQOg9zfNzAI33NPU5gEEx07VzADBa/T/PASQunQOIdcoMtHMOIGJWbr2M1Mys1M0k9DmAgV43I4N5DqD+/Mz5ullRr5vpdbMerjV/UOtm+vkZbUY/P9NpMzrO6Dij92egzf2Zy8/P6Dij65me1TPvx/cBhK9n9PcB6DjzIcWZ9+fZ5kGMM/8AHPWGyw=='
DIGEST='59757c6894b4e06c9d619513f041688dca83fc9dc24510eb8ad9689af9ef7c13'
S='Use Spiritshot: No-Grade.'
B='Use Blessed Spiritshot - No Grade.'
N='Use Spiritshot: No-Grade,'
H='Use Spiritshot: Ho-Grade,'
I='Use Spiritshot: Nio-Grade,'
META=(
(1,'shot',S,(N,N,N)),
(2,'shot',S,(H,N,'Lise Spiritshot: Ho-Grade,')),
(3,'shot',B,('Use Blessed Spiritshot - No Grade,','Use Blessed Spiritshot - Noe Grade,','Use Blessed Spiritshot - io Grade,')),
(4,'shot',S,(N,N,H)),
(5,'item','You have obtained Iron Ore.',('You haye obtained Iron Cre,','You heave obtained Iren Ore,','You haye obtained Iron Cre,')),
(6,'shot',S,(N,N,H)),
(7,'adena','You have obtained 128 Adena.',('You haye obtained 128 Adena.','You have obtained 126 Adena,','You have obtained 1286 Adena,')),
(8,'shot',B,('Use Blessed Spiritshot - io Grade,','Use Blessed Spiritshot - We Grade,','Lisa Blessed Spiritshot - Ho Grade,')),
(11,'shot',S,(N,N,I)),
(14,'shot',S,(I,N,H)),
(15,'shot',S,(N,N,I)),
)
def cases():
    raw=zlib.decompress(base64.b64decode(ENCODED,validate=True))
    if len(raw)!=1640*len(META) or hashlib.sha256(raw).hexdigest()!=DIGEST:raise ValueError('1538 evidence digest')
    for i,(source,kind,line,reads) in enumerate(META):
        packed=raw[i*1640:(i+1)*1640]
        lo,hi=(np.unpackbits(np.frombuffer(packed[j:j+820],np.uint8),count=6555).reshape(19,345).astype(bool) for j in (0,820))
        if np.any(hi & ~lo):raise ValueError('threshold nesting')
        row=np.zeros((19,345,3),np.uint8)
        low,high={'item':((0,230,0),(0,255,0)),'shot':((0,170,230),(0,170,255)),'adena':((180,180,0),(255,255,0))}[kind]
        row[lo]=low;row[hi]=high
        yield source,kind,line,row,reads
