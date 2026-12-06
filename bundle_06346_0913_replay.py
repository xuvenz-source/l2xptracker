"""0.63.46 09:13 UTC diagnostic: selected raw foreground masks, not training.

Rows 1–12 include all withheld/partial messages, plus comparison rows 13
and 17. Loot crops omit acquisition prefix; no complete item authority.
Row 4 contains overlapping game text, so no glyph promotion from this set.
"""
from bundle_06346_0833_replay import masks

RECORDS=(
(1,'adena','loot_suffix',(35,'Wooden Arrow.'),9,100,'eNr7+MFJgYGRgYGJAQgmMCkxMAgwMBQA2ZwMqsrt/DIRrKJ+Ls5yTEEpJyerOAQKTvKQMFBV0QhUcuGYKLCqoZFRxKlV+InDT0GuFRwCEi4agQpgicYmxp6Uk8IsjqyCEwU/HpA4fLxfzkUgkE9QoPCDEwOGhQZgC1XgFjKDLRSCWMhhoMoCspABj4WLGplAFgqxOEAtbG7nhVoIAMMyNXc='),
(2,'adena','loot_suffix',(2,'Varnish.'),9,53,'eNorUGhg4GBhcGhhYGBQYGJxF02yTBBQYumYxNHIMCHFZYKLAKukkkqRYoNGp6BCoATDEY9Ops4fLFIunk88CvDpVcGvFwCDhh3H'),
(3,'adena','loot_suffix',(98,'Wooden Arrow.'),9,99,'eNoreNDiwMDEwMDCwMAgqcTRwcDgwMB4gIGBScRRU8ai4tEBjVVFSk4XVNV8Jhq5sApKqnT4sSxo5VLxaBRSEg34peAqsNDlp4Cdi9MqBhceJRGNCUosHh2hDh6NPSknhVkcWAUnChY8MGznk7PpUFgkp6RQ8KCFAWafINQ+Boh9ijD7FJwOqKr4TFRCsa8Bj32BEPuE4Pax80mB7JNRUgAASmw7Fg=='),
(4,'xp','reward',(237,9),12,202,'eNq10MFKAzEQBuDZZDRpkTW7BxUPdQx5gAo9eIwl4PboG6g332JqEbfgwZUePRR8EUEQjz7CPoZH08WlqLQHwf+WmUDyfwxA0ESDkLcHLDlO9tRjtpi0YUMU4kInAkFm4uX+Tk56YXZRI5iuVTs9pLGZO1+aeBcqhzrRKEt2xVhTMDfG4gPgtRsZCyxgCJ2cLqXBw6Cn9NGhaX76xkB8XOeh3ObdRJ8J5wkLGypBoH2XdGUBNsA7P804MbpyUMavYSFcEd88Mf13O4B6cPQ0UvvqNdaBq2zeV8a3LZZ9fkSsWgD/Pv+Ja0tO0jA7b7nShgu/cyWanV/NNfzigiUXNFwpqzVcuJbrecG1+W9cn6oNUsw='),
(5,'adena','loot_suffix',(118,'Wooden Arrow.'),9,106,'eNpTcDzI0cDAwsDAwcDAYFHQoaTAwMjAwA7kMLEocXo8PHxcjNE1eKJAIy9TUMpJYRWHQMFJHgqOB6YILHTpFGBycVrFIdAh6KIRaOfCP1FgVROLEpsgl4iHIJOKi9aCRo7GHqAmFgdWwYmCHx8eSOaTsakUcHSxcHFQANrLgGEvM9ReDpi9DI08QHs7hVQcHLHYy4jVXg2ovUJwe5P4ZEyg9gIAjhE7Sw=='),
(6,'adena','loot_suffix',(3,'Silver Nugget.'),12,86,'eNr7wK/CwMCmwMDA4KDgIMDAINHAwMDI0MgUMCcgyKXi43keNk6Vk4yeQmo+EyT4VSapsCzxmKjkoMA2yX+C0EQll58MDVxuCg5uLp1CLGwsmRIHGSWNVHwEP8irJD5hSXbvlzNhgAAmFgYYkDCAsRgPNzAUEOGATqADVDwmcIAdoILTASwsmhKNjJJApYIf+EAOUMbuAAQAOQAAHaYxhg=='),
(7,'xp','reward',(237,9),12,202,'eNq10L9KA0EQBvC53TE3CUHmrlCxiOOyDxAhheUmLHgpfQMtfYs9RbwDC08sLQI+iiCWPkIew9L14PBPUNP4dTuzsPv9AoBAGwKlr/ZKHeJkR99n75MugUV8XFCiEHSmHm+u9cXI350uEXhg0q0RSskL6yqOd6GxSMkQdRWsK0k8X7LBW8BzO2cDQcEM+rnMNOO+p1pe+1LnR88BJBwuc1/1wnZCx8o6wcL4RgmQGwg1BmADnHV1FhKmxkIVv4aFskV8c8rjFzOB5eTgYZ7upk+xDpxli3HKrmvx0edb1E8LCKvnL1xhTa5hy3XScW22XPiZi1DTWlywypX+woV/c/X+jesNsvNTQg=='),
(8,'xp','reward',(237,9),12,202,'eNq10LFKA0EQBuC53dWbhBDmrlCxiOOyDxAhheUaFryUvoGWvsWcQbwDC08sLQK+iCCIpY+Qx7B0EzxEDxEE/25nFnb/TwAY1kFQ+mqv1BInO/o+W03aCDGHuMBEGZhn6unmWs9H4e5saYD6Nt0aGS5p4XxF8S40zmAyMLoS50vkQJdkzS2YCzfLLIiCKfRynmoy+wFrfutxnR+/iGc5XOahGsp2gifKeTaFDY1iQN9nbCzABnjn60wSwsZBFb9mCuWK+OYRjV/tBJaTg4dZups+xzpwni3GKfm2xWefb1E/LUC65y9c8juXXnEN1lynLdewy4VGY5eLulzQcsEH16akf+Z6/F+ud22pVCw='),
(9,'adena','reward',(128,),9,169,'eNprY2BQYACCJgYHBiZGdj5GhgYGBiUGBgGQoCMQMzI3nGg84MDAICXnws3nVMBv+1zocHuDg4rDwsfdfKySSiwOk1J4Jjt4Cqs5KAg7BE5WcWjkCGRSOKnEorEgpVNIQUDggQuQOtCi0SisMp9JJHCSy08BDokZdi4/hRWcRBw6BTsYuTQ6lRw6WCRcBJUcOgUUJyW4zDjGcNLEZ6KBC5OEmkCggUunQMUHJZvEBzaf53n0y7H393Go9yvZNLQR4XwPiPNlwM7n08XlfBWg8xkChYlzvkAHPucruHQAna/iAna+EgPY+QUXlEwSH1h8nIVwvkkDACNVYro='),
(10,'adena','loot_suffix',(26,'Wooden Arrow.'),9,100,'eNorKHBSYGBkYGBiAIIOJiUGBgEGhgIgm5NBXbm9XyaCVdTfxWE+U1DKyckqDoGCkzwEJVRVNAKVXDgmCqxqFmgUcWoVfuLwU5BrRSKHxBGNQAWQxOoeycaelJPCLI6sghMFf3yQOHy8X85FIJBfUKCgwIkBw0IDsIWqyu38IAv9oBYKwS1kAVnIALSwCc1CF6iFq3okGYEWCrE4gC18IHG4nR9kIZ+gAABI7zeq'),
(11,'adena','loot_suffix',(86,'Wooden Arrow.'),9,99,'eNoreNDiwMDEwMDCwMAgqMDRwcDgwMB4gIGBSYNRU8am4tEBjVVFSpkfVNV8Zhq5sApKqrQrsyxp5VLxaBRSEg0UUXAVWOjyU8DOxWmVUguPkojGBCUWj47QI5GMPSknhVkcWQUnChYeMGznk7PpUFgkp6RQ8KCFAd0+Boh9ijIWEPsUEkH2TVSC2bcAZF8DHvsCXTxB9gmxOEDtY4fYJ6OkAAC5iTld'),
(12,'adena','loot_suffix',(4,'Iron Ore.'),9,59,'eNrjkGFgYPjAwMwIpBQZGBYozYngMLVQYXHzaGTq6WjoaBVQCBT8ISiwiIXLjolJScSh2YXBwSWlg8PjIIdMuyDDR34FDixGsEKN6MBmRAPMiEaYEQCnRB50'),
(13,'xp','reward',(237,9),12,202,'eNq10LFKA0EQBuC53TE3CRL2rlCxiOOyhWWEFJZrWDApfQMtfYuJQbwDC09SWgR8EUEQSx/hHiOlm8ghKgYU/LudWdj9PwFgWIVA6es90RInO/o+W06aiGEOcUGJQtCZerq90dNemJ3XCKZj060e8sTMnS9MvAuVQ0oIdSHOT4iDuTIW7wAv3dhYEAVDaOc81Ab3A5WwaHOZn7wIsBzVeShasp3QqXKecWRDpRjId5gqC7AB3vkyk8RQ5aCIX8ORcqP45rHpv9oB1IPDh3G6mz7HOnCRzfup8U2Ljz5fon5agHw//4lrU0+7YXbWcHVXXPiZK6HfcsHBO1e6hgvXcj0uuVr/xvUG9eBSWw=='),
(17,'adena','reward',(122,),9,170,'eNprY2BQYACCJgYHBiZGdj6GBgcGBkEGBg6QoEIDkGg8oOBQIMDAwNY+kenwhDnM5yuPbHj4QIBDQMSmMPHAYhWHDiGfxkkZnEopJ1iYWFgljVw4BFoFlHgmKTh1sXlMVGJkZGJS8ZjIxqLowjFT5YfAop5J6icaHBobfgo/8WnkCGRScVNg0Vik0smkIJBwQMmlUUjBWeVAp2AP4ySPTqWEDhaDBIFAA5dOgYoLSiaJDyw+zvLol2Pvn88ifHyilEMTUe43ALqfpV0Q7P5uXO536QC5X1AJ4n4WkPuZIO5nALqfCd39DPjc79Ap2AF2vwPI/QyBCkD3FyDcLwV2vzvQ/QDwgmiD'),
)

def cases(role):
    for n,p,r,label,h,w,data in RECORDS:
        if r==role:yield n,p,label,*masks(h,w,data)

def run_replay():
    from snapshot_06345_1621_loot_replay import run_snapshot_loot
    from bundle_06344_1339_replay import reward_row
    from contextual_glyph_replay import numeric_reference
    import paired_glyphs as paired
    import paired_reward_glyphs as strict
    import expanded_reward_shadow as shadow
    from glyph_gap_audit import audit_pair
    rows=[]
    paired._paired_packed.cache_clear();shadow._shadow_word.cache_clear()
    try:
        for n,p,label,lo,hi in cases('reward'):
            row=reward_row(p,lo,hi)
            geometry,why=strict._reward_geometry(row,p)
            entry=dict(row=n,profile=p,expected=label)
            for name,reader,numeric,index in (
                    ('strict',strict.candidate_details,lambda a,b,p:paired.paired_word_details(a,b,p,max_gap=4),paired.profile_index),
                    ('expanded',shadow.candidate_details,lambda a,b,p:shadow.word_details(a,b,p,numeric=True),shadow.expanded_index)):
                value,reason=reader(row,p)
                tokens=[]
                for i,expected in numeric_reference(p,label).items():
                    if geometry is None:
                        tokens.append(dict(expected=expected,candidate=None,reason=why))
                        continue
                    a,b,spans=geometry;l,r=spans[i]
                    candidate,token_reason=numeric(a[:,l:r],b[:,l:r],p)
                    token=dict(expected=expected,candidate=candidate,reason=token_reason)
                    if candidate!=expected:
                        token['audit']=audit_pair(a[:,l:r],b[:,l:r],p,expected,index)
                    tokens.append(token)
                entry[name]=dict(candidate=value,reason=reason,tokens=tokens)
            rows.append(entry)
    finally:
        paired._paired_packed.cache_clear();shadow._shadow_word.cache_clear()
    return dict(scope=__doc__.strip(),rewards=rows,loot=run_snapshot_loot(list(cases('loot_suffix'))))


if __name__=='__main__':
    import json
    print(json.dumps(run_replay(),indent=2))
