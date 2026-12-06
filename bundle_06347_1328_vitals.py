"""0.63.47 13:28 UTC exact vital threshold and fill masks, comparison only.

Retains eleven native fill conflicts and four missing-fill MP observations.
No RGB images, player identities, or inferred pixels.
"""
import base64,zlib,hashlib
import numpy as np
ENCODED='eNrt2s9u4kYcwPGxscBZITNzqbwSBfcNyI1KaHHaqH0Ntjn0muMeVsKsI7iskjxC+yZGRPFt+wp2OezVaQ9JpSzumJnx2P4hQiEb9TDsxfnxJ9/g3weQWIS2XCKH/ouT9TExXuuEEHYFnpgOwb31sW7hD/VXOrvihJguiZz1sUnwhUaM9bGmXV+fEOyuf+ha9abVMdCel8gZIVl1VK1CeZVeqhptqsKlKmS92lY1NLWUXvylH/sf+MhDYzryYi/xPD4K0JCOglHQd9kjo26Eu3QU9UZtXoFaidmiowdMPg54cuPBaNDRo2nefmuyUe3xl2y0aqJa85SNtNVx9lgrHWmX/M9DKcpulWqTyWwiWj/+mI2COFrEcz4b27x/kfePRX+QeBPR76z7z0F/0nvbPi/3P+Ljav+K9ner/cZZp9JfrxX67Rbrn88m4lm85P13yzgW/e1JNgvvF3fhtNQ/p/1z/mcOb0X/uyDvJ6w/rvav7OPLN3a53876sehf36p9eta5Ef3fZ4+Vlvuv1k+sPw9F//jq12wUf/nn8126yA7Tp7ZaWVPWlLVDrS13sZYUrGEit5poWFrrED235uJEWtN0o7DVbmGrmwdZiyK0pQrlVbqsiqS1chUqVBk7WtOgNQ9ac913VWvOaACs4Ta0ZgFrPzWAtdoMWNNm0NoSWvN9YC3rr1iD/YkTDYC1Xhtas4C1sAGtzYA1LYTW7qE1PwTWPGiN9letOX9W+1e41wHWmhawFragtRBa+wNYS9OdrdGnl24222pMt/q12GrkEGLyre5Qa5j9DrfXc0ls8q3W6FazKzR6QLf6mm+1Ra3VD7IWjQpVR5ur9LwKY5e8fbqKWtu7Kr90C9ZQ1dp7B1rrb7Oms109/Vla05g1vQatadLaBdvV+XwhlhANuTVN2/u14j14regNtlrj/Tdhp9Jff6J/yq3Fy8JrxeTQ14pH+FrxptpvmwVrOrNG+29K/Snv91g/s1arZdayOwzHn86yURTHn+M4yA5XypqypqwdYA1ttJam0NoT72tBJK0ZpGDthMitNkjRWiKtGbrcauSeyK2m0g6x5hassaqjzVXSWiStlas0WWUYz2otFh9g5Ll+iJx8Js71Oc5vJc5138xHfFfTjpHfUZzrq6n8lXxX/Vnh8y6zFi/nhRmzNvMLI7arCwFNWtu539mhv2sEO/SHYSFsyvtjOePWQgFNWiv3r63dbewPdugflPrXn267Tdh/W+y/Yv217Ayk6Zd0xa39fR/TNmVNWVPWDrbmbbKWKmvKmrL2Iu9rypqypqx9bWs+t5Yqa8qasvb139f+UtaUNWXtpT5D/ndrra5uWRYS3/t+R8g1/x8aNT3fVy1ynNHvvC/7orjDr0DYdcXqI2IYuQkUuUHMsexxsbrIsuqFKiyqULnKKVZ9s0MVin4bPYc1MIoweGoTszqi57o6oue6OqLn2q7OUgTuObz4AX4Xb8ORB0f/j/4p7B/boHa8qd95+f7LDFNi98/pIwtr2YvAQ3PQN5stZU1ZU9b269eBtaABrKXKmrKmrD2/tQ3va8qasqasvcxnSGDtX6PRoIU='
DIGEST='04c9383890f49e2aa2e2fac8531a2ee57613b5de51f3d52113c1b05a61815df9'
def cases():
    raw=zlib.decompress(base64.b64decode(ENCODED,validate=True))
    if len(raw)!=13140 or hashlib.sha256(raw).hexdigest()!=DIGEST:raise ValueError('vital evidence digest')
    for i in range(15):
        record=raw[i*876:(i+1)*876]
        lo,hi=(np.unpackbits(np.frombuffer(record[j:j+150],np.uint8),count=1200).reshape(12,100).astype(bool) for j in (0,150))
        fills=tuple(np.unpackbits(np.frombuffer(record[j:j+192],np.uint8),count=1530).reshape(10,153).astype(bool) for j in (300,492,684))
        if np.any(hi & ~lo) or any(np.any(a & ~b) for a,b in zip(fills,fills[1:])):raise ValueError('threshold nesting')
        gray=np.zeros(lo.shape,np.uint8);gray[lo]=140;gray[hi]=175
        yield i,('hp' if i<3 else 'mp'),gray,fills
