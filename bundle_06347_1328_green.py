"""Three visually audited personal green loot rows from 0.63.47 13:28 UTC.

Exact production threshold masks only. The party row is intentionally
excluded; no character identifiers or raw game backgrounds are retained.
"""
import hashlib
import numpy as np
from bundle_06346_0833_replay import masks

RECORDS=(
(5,'Varnish',('You haye obtained Yarnish.','You heave obtained Varnish,','You haye obtained Yarnish.'),'97d5738db4475aa490e2df25a079afeb2bf0ff44df89b18a25ed492440350139','eJxjYBiugIOBgQlMK7AwMCg0AbEALqVMCgyMIJoFpEIAqhkHUDjisOGJMkPSvUIdiQpBmdCOpw24lAYIKbhwMjhwsrBMZHLhaFRSaVLApVSgVUCJZZKCUxeTx0QlBoeJQo44Hcvh1CEo5PhB0ZVTxX8io5NHp0wHLqUsii4cEwUaBBZ1TFLhaFik4tLogkspE6MSi0cPA8MEF08BFgdDISWHRQ44lDIy8zIpO/Ax9kku6ShcIJApqDwRp79GwZACNMozDKA8wwzJMxYE8gyTggsHgwMjKM+wEJNnGEB5ZoISAwPBPMMIyzNMBPMMA3F5hgE5zygSzjM84DyTOBLzDABWIEfA'),
(6,'Iron Ore',('You haye obtained Iron Cre,','You heave obtained Iren Ore,','You haye obtained Iron Cre,'),'9c87e3eb912084d05e0c6d941fdad2aaa61184f2df0cad8f4e1544c7e051b5d4','eJzt0zFKA1EQBuB5s1O8lSizQSSCxcsmpQewHMMzrJVeQU9grCw3YOAhItmcQIwH8BA5h1h4AI9g3q7tsGksDP7FvObnMVN8ANsaC4D16wjA3QAkpVZFBya+xOvB64GsfutW8vY5gOv3yXHvzi4P0Iy16mXX+RQkJarQkxRTLLUVeMY5LdzoAYsqx3xfpl60u0Yh655+9c/S4UVlsh0nyw+lSn1vKy75JSyGtgwzdpm2K5qcikeAuT9nEk/BFkapmmQXB7Jnng5fw+T5tuOT1ZF213/+VH7JDEQzSWPmpMUMOm9BTDRDJLbVDEQz8x8z6l3RjNncDGxmBhoz3JiBVjOd2sxVbea+p921lfkG3c5HEA=='),
(13,'Leather Helmet Design',('You have obtained Leather Helmet Design.','You have obtained Leather Helmet Design.'),'92bc28823f0c8f5252cdd1af4ac0c3370555043828c51867534667634cbfa092','eJzl07FKA0EQBuDZzQT3JOpmqwiS7F0ObHwBwWKJK1yqxDcwvkG0sUhxCYobiXp3hXVQH8BHsLAQLOwsrfIAlpbeWbkkYhSCoH+xyw7DwA58AH81DIC+3xIBpAJUQFha4WWA0G6lEkh2I08PLrM3HKYVxtTYWHmnbkZV2H1ur5UOeGn/qdCslS52HpEcVx/s1m0htSOVgxhTzSiarnRpYARlvvDtyfyIe5jI2gkNYg+LVAdRJfZ1n+SFI6T9r5opivqLu+X4jZgu9b3Ve9ZIvE7Yex31udWKrmYxD/mlSXzWRRYLRN8pSqXUvDb2CoiHwUBBousCVQ+DPqUCTSRdmfe0tS+SW6BVvUjOl69Ne9hpX+l1wvb05qA8t3HqjW/ss4Rfdvwg5HYWU/9LZmQGMjO5qcw0qdQMFMnMoG2GTzQDmZnIQ56a4ZXI112SpxPNkOnNwDfMAES6zlGFGBhKOZpQujDRjCqQs9RMa9hpfTCz8vtmZjLVzhs6VnF8'),
)

def cases():
    for source,name,reads,digest,encoded in RECORDS:
        lo,hi=masks(19,345,encoded)
        raw=b''.join(np.packbits(m).tobytes() for m in (lo,hi))
        if hashlib.sha256(raw).hexdigest()!=digest:raise ValueError('green mask digest')
        row=np.zeros((19,345,3),np.uint8)
        row[lo]=(0,230,0);row[hi]=(0,255,0)
        yield source,('You',name,1),row,reads
