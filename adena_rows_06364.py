"""Exact 180/195 yellow foregrounds from completed 0.63.64 evidence.

Archive SHA256 68932a38f797a8edc025867eb46c2f10191833c4d1e4ae868bbf34fa44e7850f.
Mask-carrier RGB only, not original OCR inputs or new capture evidence.
Thirteen reserved complete rows never supply glyph observations.
"""
import base64,hashlib,zlib
import numpy as np

DATA='eNrt3MFP21YcB3D7YcAg2jqBA1QVPDtWyqQeshRNmYQqJ7gsSGhVb70tSBx62CGoOzCJgxOCairWLnDqNLUbq3ruH7BDQF2VXtZtf0CXAlOvaXuh0g57dhKIEc/+GZkWs5cDufgAyB993+/9fu9xXKg+UoUT7G9N5DgNbxtYoj0qaByyvkVMfuC8mUuJtEc7JqqFmeqX/Otft27k66IuDYzPzVQOf/YXVTOj04XVmz3KbFUYE3uTsybld5B7sT6kaksDfWVFR2dFkXwNUv6uJUmZXatl7iSzDxVeXOmuPlRmD39UzJgR5VNOvhpRsxGuNI3Il0L5FySnxbXBypBqrsZFI/N1R29cLONDH0XnhoUvVsa7H9x6Htmu1F9vCG92Jr/n2OekQtCODAG7QTBtCL/5gDBKIJhCQuxVfEEQQRDMoCDoYrkBQSUQLqFelQrh7HlhkkAYvjzFIJyuj5hrQSB0sFSvSVQICHO8/eJYb7SUEswLAu1R/ucd7cnORe7dy7lLqXkB6b3DqSe1w5+9vor1nrj2fEwoJ2dR11jnUJIGIUEg9K3izJ2ubFnh+bsC+eqjQ0hO1eWrQ+q1MmdkF3eulZMUCLIFwZDWbQiamo4SCJR/wdBjYWol17eqT/ULGk7OLF0Wpg6HwHffQ7Fnwx0vhnbMN7X5eq04/zZWZS9cSCDkg4Lw1Iaw5ROCjroSnZGkWyLYEJAFgbMhCB8WgiJk2yDgzqiQpUH4DsUmhzvuDT3ah5BlL1w4IKTmKvRVlBMCmpLoqygnBF4xXVZRDghc+aZLOSG1JwJn/uhSTjghlK67rKKcEDZHi/RVlBPChqrRywknhIU5too64RDw0SEM0iHIPiBECQRVWx4QyGvNlXOiortBEFqJQCBw9HLiOCFoFoRoA4JKh3BmH8JPDELYlkY58NJIT4BrBGWULI3qoBrhvAquEboVcI1Q+hu8NMrggtvSKN6sEZ6TRJAT6aV+WI2wkMesRggVBBwQBEeNYEMA1AiKjgZVjxpBOBKEr4KCsLc0IokgS+nOfnqNcKa9RmhAYDVCaCDkRQEIoU87i7wSYfvl3LhVLGud5y7cyEOKZf4KWrlPq4Al565RhCxiyl0eEEYsCAUz/fZi9T4EQrqEl0kFbFATIbufCIu4uFxUq+6J8Lm9a7RbT49/G3nEXrhw1Ah+IAhuEGTnrhEEwkALgukKQWiDYBAICJIIBTEoCO01glzAiEDIQhJht8YghCkRBjV4ItS8E6FZI/RKBMI8IBFmUY8ITgSxhACJYEO4vcVDIWgyB00ELBlFFwiNXaNmIvQwCKFKBDEoCE9bS6M9CIClEakRCARAIqB9COjDQmhPBAIBnAgMwsf4HJg1ulWhV8AHRiw0lwrYmjV61Zg1ms/XCRmXCtg5a3RFcNkKmnGMWERKLhWwBeEba8Tiij1iMdlBr4APjFjEeXoF3Jo1erxszRpNfMbT28UHZo3esXZxqCDM+YAguUFozBr905g1AkMw3SHI/iC0zRrpwUGwZo3i9tDdRJynbwW1Zo0cENhWUFgg1HJgCFWPRGibPs2MghNBVsEQpHUwhG635oATguG2J9qC8NiGoGFrT5SaCOebiWAP3dVYc+CEQ3BOn9YwGIKZ6KPXCM7pU28I2db0KYEQUTwhCA0I3HFA4Fwh2DVCc/pUwxp9gGgvES63QWCJEJZEkGpgCIOG99KoCWHAAC+NogvwpVEMnAjn/oBDyKa9E6FxHkGLp72XRs0x7AhbGoUqEXxBACeCN4RGIug2BPdE6NlLhEiMo4+UHhcERyIogERoQagUbzIIp2T71NlHeF8Db59qIriPgAVwH2G4D95ZXgT3EQytAN4+xZp7H8GaNVpr9BESuU1oZ/mNvX26w164/xkE2dFHsCHARiwIBPNkQ2j2ESwIOFeE9hFesT5CqCDsBpsIWz4hkERA8EQowiFMwBtqMVBn2YYQ45B7Z/nZPoQ6S4STDQEfHUIXdNbIG4JqzxqRGoFAMMuwzjJf5KCdZSMTFARHZ9mCgICJwIbuQpUIKfhRTQw/s4zhZ5ZHxiBHNRuzRr/Dx7A/gY9hD6TdzyPsJ4L8w4zbGLbjzPI8a0KHKhGCgnAgEeBnlkcSLhtMzunTBgTQmeXSaFAQlLYaQV51PbPsPI9QYxtMYUqEf/MCAkJAQjdPTwTnGDZCt+9eSkEg8DyvT9PWOwdqBJ6PqtlF0NKoYLzv35k2IEujgqGT9Y4GqRE2DF7fiKoQCNoufjBu/sVeuJAkgi8IHTwwEbwh7NUIFoSsG4S2GoHnCIQCDAIXEARHjWBBKDAIp7NGABfL2GcfAbZrNALfNRI3wbtGpRi4WM70exbLezXCmteukXUeoQFhjhXLIasRfEA4jl2jEfiukbgJ3jUqKUFC2EuENfiuEYMQqkRIYTAElK96H8xpXuciZqCJwJVkaCJwRakITYSN7g0ohIoB7iNUNFwEJsJCnXWWw5QIviCY0EQAQGglggUBmAgEAvzMcmAQ2m+xIBCgidCEwBIhLIng54Iv7H3T3bbPm+5mubLucl/wgZvu1sE33T0N7IKvuOOmu6L3TXcv2E13YUwEXxACuunOkQgWBOhNd+sf/aY7A3jTnQ3hz1MA4T+7zxac'
DIGEST='df4e1bb09d4417bb2cb5674b30d9b4a963c324c0aafcda258a9aa65220f90fe1'
SAMPLES=((1,182),(4,138),(7,208),(10,184),(16,126),(17,141),(18,162),(19,194),
         (20,146),(21,153),(22,152),(23,168),(24,172),(25,162),(26,219),(27,200))
SHAPE=(18,345)
BYTES=(18*345+7)//8

def cases():
    raw=zlib.decompress(base64.b64decode(DATA,validate=True))
    if len(raw)!=len(SAMPLES)*2*BYTES or hashlib.sha256(raw).hexdigest()!=DIGEST:
        raise ValueError('06364 cash row evidence digest')
    for i,(source,amount) in enumerate(SAMPLES):
        lo,hi=(np.unpackbits(np.frombuffer(raw[(2*i+j)*BYTES:(2*i+j+1)*BYTES],np.uint8),
            count=18*345).reshape(SHAPE).astype(bool) for j in (0,1))
        if np.any(hi&~lo):raise ValueError('Non-nested foreground')
        row=np.zeros((*SHAPE,3),np.uint8)
        row[lo]=(180,180,0);row[hi]=(255,255,0)
        yield source,amount,row
