"""0.63.46 snapshot 20261206T100558197683Z; exact foreground only.

XP rows keep original 18x345 geometry. Loot suffixes omit the recipient
and prefix; rows 02 and 05 repeat the same foreground pair. These are
targeted regression observations, not independent validation.
"""
from bundle_06346_0833_replay import masks

XP=(
(8,'eNrtk7FKQzEUhv/kxksqirl3KkUwhgyODp2c0hJK6+bu4uh2wRfIrVVTHKQ+ga9ycfExxL5AoYujqQWXVPQqCKJnSg4fIef8fMCvKgGw5YkAppjOZBE6CeYuQpkBfbtIxnkmETqmXPFsx5cnDz1S3ajD/RkFX8uS6y0qjI/RO228gBOYaMbJBku80/2SSxuju+vSNjQarH+rLAkfHyHXZpTKFXNdCKXPH/VQD3YUMMTUDXJ5gOMY5V2fKQLVybXPgC6OYMdhL3sxyqjlkyYyjHPDFxuyTllPKBMRStMW67nt9LJ9KqfmuQrb3VTtFE/8/TDo53MjNTJ2+K/6ImApwtn3RCALEVJSXQURijoicJZwp82HIsgvidD6aRGaryLc/0URXgBbtlXv'),
(16,'eNrtkzFKBDEUhv9kgkRwJRMsZEHIZkewsrIYu8yYYu08gh5hOguLrIw6A4K7ewKP4BG2WPEaFh7A0tKgqwhZcQatFl/18vPxSPL4gGUtDtB566DS4kWkPiFufxqgVIF8HgRljI/gE2Xcgrkzc/fUx+PDeHvzlIDRanh/NeTKhuSRVJbDcAwmlOGSkpmRypRCh6i4EJpNwM6Tw1jDUeRYlSqPxIJ35VUss2eZyeRmDJehmCa12MJuiLKe5R6JVS0td+hhx2lbARshSolmg2twZ2vFjA+0ibX1N+EBSqIO7Zv16KC7Nypuz479766MuxEK9v0ySIvFueaowX+1FwF/J0L0LkL6gwj0qwglJWUTEUQTEciHCJiL0PmtCGgpwtqbCCdLI8Ircf9Ylw=='),
(18,'eNrtk7FKAzEYx//JBYlgSy44lE5peoKTk8O5pWeGuvkI+gi3OTikeuodCPb6BD6Cj1Cw4mt08AEcHRukipAWLCJC8ZuSf36EL/n4AetaHKDzpYNK8zekPiHuYBygVIF8bgRljA/hE2Xcgnsn5uGli+lzvdM6I2C0HDzdDLiyIXksleUwHP0RZbimZGKkMoXQISquhGYjsIvkyB87igybUmWRWPCurIwleZU9mdzVQA/5OKlEA3shyjqW13CxqqTlDh3sOm1LYDtEKdGsfwvubKWY8YE2sba+Ex6gJGrQrmlGh+39YX5/fuJ/d6NuR8jZ8mGQFQbnvo8a/NefihBh+uhFSOciXC4RgX4VoaCk+AURzIcIzZ+JgBVF2HoX4XRtRJgBXvtXjQ=='),
(21,'eNrtk01KAzEYht/8IBFsyQQX0lWajuDKlYtxl45Z1J3eQI8wOxcuUh1xBgQ7PYFH8AgFFa/RhQdw6dKARZC0YBERit8qefMQvuTjAVa1BEBnSw+dFW/IQkL8/iRCqQb53EjKuRghJNr6Ofc+2vuXHqbPzfbWGQGn1fDpeii0i8kjpZ2AFRiMKUdJSWmVtqU0MSqvpOFj8Iv0MBx7ihzrSudMznlXXiWKvKq+Sm8boI9iktayhd0Y5V0nGvhE18oJjy52vHEVsBmjlBg+uIHwrtbchsDYxLjQiYhQwlq0Z9vsoLM3Or07Pwm/u9Z0GAq+eBhkicH576MW//WnIjBMH4II2UyEywUi0K8i4DdEsDj+EKH9MxGwpAgbKybCO8TAVxo='),
(23,'eNrtk0FKAzEUhv9k4pgKYmZWpRSMIQuXLnqAWEKx3bl349LdgBfIlKopLqSeQPAkgxuPIc4FuuzSaKUgacEiIqJvlTw+wsv7+YBfVQJg8xMBTFFPUYROgnMXocyALi6ScZ5JhI4plzxLfHn62CPVjRocTCn4RpZc71BhfIzeaeMFnMBEM044S7zTpuTSxujelrQNjQY7upWWhMFHyLUZpXLJvy6E0smTHur+rgKGqF0/ly2cxCjv+kwRqMNc+wzo4hh2HPayH6OMWj5pIsM4N/x1Q9Yp68MkIkJp2mI9104vO2eyNrMqbHdbdVI889Vh0M/nRtbI2OG/flSElFRXQYTiXYTNFSKwjyIQ/g0iONzPRWh/TQSsKULzTYSHvyjCC+DsUy8='),
(25,'eNrtk7FKAzEYx//JBYlgSy44lE5peoKTk8O5pWeGuukb6CPc5uCQ6ol3INjrE/gIPkLBiq/RwQdwdGzQIkhasIgIxW9K/vkRvuTjB6xrcYDOlw4qzd+Q+oS4g3GAUgXyuRGUMT6ET5RxC+6dmIeXLqbP9U7rnIDRcvB0M+DKhuSxVJbDcPRHlKGgZGKkMoXQISquhWYjsMvkyB87igybUmWRWPCurIwleZU9mdzVQA/5OKlEA3shyjqW13CxqqTlDh3sOm1LYDtEKdGsfwvubKWY8YE2sba+Ex6gJGrQrmlGh+39YX5/cep/d6NuR8jZ8mGQFQbnvo8a/NefihBh+uhFSOciXC0RgX4VAcUviGBw8iFC82ciYEURtt5FOFsbEWYrTldq'),
)

LOOT=(
(2,(2,'Iron Ore.'),59,'eNorkGFgYPjAwMgIpBQZGBSU5kVwmFqwsLh5NDL1NDJ0tAooBAokCAosYuGyk2BSEnFodmFjcEnp4PA4+EOmfSLDR36FAnQj5kRwiEKN6IAZ4YBkRAPMiEagEYIgIwBdth3K'),
(4,(2,'Varnish.'),53,'eNorUGhg4GBhcGhhYGBQYGJxF02yTBBQYumYxNHIMCHFZYKLBKukkkqRYoNGp6BCoATDEY9Ops4fLFIunk88CvDpVQHqFcCtFwCGPh3P'),
(5,(2,'Iron Ore.'),59,'eNorkGFgYPjAwMgIpBQZGBSU5kVwmFqwsLh5NDL1NDJ0tAooBAokCAosYuGyk2BSEnFodmFjcEnp4PA4+EOmfSLDR36FAnQj5kRwiEKN6IAZ4YBkRAPMiEagEYIgIwBdth3K'),
(6,(68,'Wooden Arrow.'),99,'eNqzeNCSwMDEwMDCwMDAocbZwcDgwMB4gIGBicXRUs6m4tEBjVdVajU3VNV8Zhq5sApKPuk4x7KmlUvFo1FISTSQK8FVYKHLTwE7F6dVii48SSIaE5RYPDpij2U29qScFGZxbBWcKVjxwLC9X86mQ2GRnJKCxYMWB7h9ShzI9mnKWIDsW1WlVHMBaN9EJZB9KkD7liDsU0CxTwlqX6ibB9Q+VsGJggVA+/hg9gEAQNE+5A=='),
(9,(48,'Wooden Arrow.'),99,'eNrjeNDiwMDEwMDCwMDArMTRwcDgwMB4AMhZ4qgpY1Hx6IDGqiIllQuqaj4TjVxYBSVVOvpYFrRyqXg0CimJBv5ScBVY6PJTwM7FaRWTC4+SiMYEJRaPjlAHj8aelJPCLA6sghMFOR4YtvfJ2XQoLJJRUuB40MKAbh8DxD5FmH0KKgdA9im5sCDZ14DHvkCIfUJw+9j5pKD2AQBrTTs3'),
(13,(93,'Wooden Arrow.'),100,'eNorfOCkwMDIwMDEwMDA08ikxMAgwMBQAOS0CKgqt/PLRLCK+rl4uDEFpZwUVnEIFJzk0WKgqqIRqOTCMVFgVftBRhGnVuEnDj8FuVYwCEi4aAQqgCUamhl7gDpYHFgFJwoWPpA4fJxfzkUgkF9QoOCBEwPMQg6YhQZgC1VQLewUgloooMoCspABj4WLGppAFgohLGznBVnIJygAANyNNoE='),
(19,(109,'Wooden Arrow.'),106,'eNpTeNzIcYCBhYGBg4GBwcJzgpICAyMDAzuQwyToxHni4+PjYoyuwRcFWgKaglJOTlZxCBSc5KEopjBlwkKXTgElF6dVHC4/BF00Au1c+CcKrGoSZGAz5BLxEGRScdF60NLI2JNyUpjFkVVwouCHxw3J/HI2lQKOLjYuDgpAexkQ9gpA7GWG2uvx8DDY3olQe4Wh9oooTBEA2cuEzV5BqL0aCyD2CrE4wOzlkwHba+HiAACe6T+s'),
)

def xp_cases():
    import numpy as np
    for n,encoded in XP:
        lo,hi=masks(18,345,encoded)
        row=np.zeros((18,345,3),np.uint8)
        row[lo]=(235,0,235);row[hi]=(255,0,255)
        yield n,row

def loot_cases():
    for n,label,w,encoded in LOOT:
        yield n,'adena',label,*masks(9,w,encoded)

# Earlier independently captured partials with the same upper-threshold 7.
EARLIER_XP=(
('0833/02',17,'eNrlkrFKQzEUhv/kxmsqirl3KqVgDBkcHTo5xRKKdXN3cXS74Avk1iopDlKfQPBJShcfQ7wv0NHR1IoU0oJCEapnSg4f4eT8H7BWJQA2OxHAFNVEFqGT4MpFKDOgXxfJOM8kQseUC54lvrx47pDRvTo9nFDwjSy526XC+Bh91MYLOIGhZpxss8Q7bUoubYzub0lb06ixkwdpSRi8j1ybfioX/OtGKH39onu6u6eAHirXzeURzmOUt32mCNRxrn0GtHEGOwh7OYhRRi0f1pFhkBs+3ZB1yvowiYhQmjZYxzXT29alrMzbKGx3R7VSvPLlYdDv50Z+kLHDf63IbqzO7nRmd/Fp9+YSu9m83ZwlfGV2J3N2P03tbqD5u3bXP+we/xm73wEg71QB'),
('0913/07',18,'eNrtkzFOwzAUhn87FnKHVo7FgDq5bpCYmBjC5gQPZesR4AjZGBhcCJBISDQ9AUfgCB2KuAYDB+jIiCUqhORWotCp4k3270/Ws58+YFuLA3SxdFBp8S5SnxB3PA1QqkC+NoIyxsfwiTJuyb0z8/TWx+tLs793QcBoNXq+G3FlQ3IoleUwHIMJZbilZGakMqXQISpuhGYTsKvk1B87ihwtqfJILHlXXsUym8tMJg8NkKGYJrVo4zBEWc/yBi5WtbTcoYcDp20F7IYoJZoN7sGdrRUzPtAm1tZ3wgOURG3aN53opHs0Lh4vz/zv7jTdCAVbPQyyxuDcz1GD/1pfBGxOhOhThHQhwvUKEeh3EUpKyo2JQEIROn8TAb8S4XxrRPgA0mJX5A=='),
('0913/08',18,'eNrtkzFKBDEUhv9kgkRwl0ywkAUhmx3Byspi7DJjirXzCF5hOguLrI46A4I7ewKP4BG2WPEaFh7A0tKIo00UZkEsFl/18vPxSPL4gFUtDtC2dVBp8SpSnxB3MA9QqkC+DoIyxqfwiTIuHKsW5v55hKfHZmfrlIDRavJwPeHKhuixVJbDcIxnlOGKkoWRypRCh6i4FJrNwM6To1jDUeRYlyqPxDfvyqtYZi8yk8ltA5ehmCe12MZeiLKh5R6JVS0tdxhi12lbAZshSolm4xtwZ2vFjA+0ibX1N+EBSqIeHZl+dDjYnxZ3Zyf+d9eaQYSC/bwMssTiXHfU4L+WFwG/IgLeRYg+REhbES66iFBSUnYRQXQRgXyKgFaEHvp/K8LGionwBgeeWLQ='),
)

def earlier_xp_cases():
    import numpy as np
    for n,h,encoded in EARLIER_XP:
        lo,hi=masks(h,345,encoded)
        row=np.zeros((h,345,3),np.uint8)
        row[lo]=(235,0,235);row[hi]=(255,0,255)
        yield n,row
