"""Historical foreground-only training observations, separate from replay fixtures.

Read-only data for offline benchmarks and evidence-gated reward shadow.
Never modifies the existing live glyph inventory or authorizes events.
"""
import base64
import hashlib
import json
import zlib

EARLIER_XP=(
('20261129T135700/row-03','3',9,4,'e1060110c0','e1040110c0'),
('20261129T135700/row-03','8',9,5,'746287463070','746283463060'),
('20261129T135700/row-03','2',9,5,'7042110000f8','7042110000f8'),
('20261129T135700/row-03','1',9,3,'592492e0','592492e0'),
('20261129T135700/row-03','9',9,6,'30286184d00260','30286184d00260'),
('20261129T135700/row-04','7',9,6,'fc108210420040','fc108210020040'),
('20261129T135700/row-04','0',9,5,'602318c62060','602318c62060'),
('20261129T135700/row-05','4',9,6,'0862928bf08208','0862928bf08208'),
('20261129T140656/row-16','8',9,5,'746287463060','746203463060'),
('20261201T115035/row-14','3',9,4,'e1040110c0','e1040110c0'),
('20261201T115035/row-16','5',9,5,'fc21c00420e0','fc21c00420e0'),
('20261201T124241/row-13','6',9,6,'19002c82184030','19002c82184030'),
('20261201T155510/row-05','2',9,5,'7042111000f8','7042110000f8'),
('20261201T155510/row-05','5',9,5,'fc21c00422e0','fc21c00420e0'),
('20261129T135700/row-03','Y',9,6,'81108a10410410','81100a10410410'),
('20261129T135700/row-03','o',9,6,'00030286184230','00030286184230'),
('20261129T135700/row-03','u',9,5,'002318c63168','002318c63168'),
('20261129T135700/row-03','h',9,5,'842d18c63188','842d18c63188'),
('20261129T135700/row-03','a',9,5,'001c10a63168','001c10a63168'),
('20261129T135700/row-03','e',9,5,'000c18fe0038','000c187e0030'),
('20261129T135700/row-03','c',9,4,'0030888030','0030888030'),
('20261129T135700/row-03','q',12,5,'001e18c631684210','000e18c631684210'),
('20261129T135700/row-03','i',9,1,'bf80','bf80'),
('20261129T135700/row-03','r',9,3,'02c92480','02c92480'),
('20261129T135700/row-03','e',9,5,'000c187e0038','000c187e0030'),
('20261129T135700/row-03','d',9,5,'085e18c63168','084e18c63168'),
('20261129T135700/row-03','X',9,5,'0454e2395100','045442295100'),
('20261129T135700/row-03','P',9,5,'e42318721080','e42318721080'),
('20261129T135700/row-03','n',9,5,'002d18c63188','002d18c63188'),
('20261129T135700/row-03','S',9,6,'3a082030104070','3a082030004070'),
('20261129T135700/row-03','.',9,1,'0180','0180'),
)

TRAINING = {
    "xp": [
        "1f8f327fab237b7e093206147fffaafcc2e2fcea6d834c78b3cd42745f5bca12",
        "eNqNlM2O1DAMx9+l5wK246TOWyDBATSaw2ymFVxY7UrA6+PESTuZpZ2VRtP87V8Txx89nQYCCkjAX4F89H6KPMXw6fX57wfAYTxy07F76tzOe4qCMYj7n1sYiBwReW5nn8fTCcbh+zDGMYyDIIJcELj8BjPAZlBc6edKA4ADkoDC5DJdDFAMuqj070z77CSHkoLDIMOdNPJHJXW7q7kkk5008rLuiQnhsu15I438s8WqQXHUZ4IaazZINRg9r/tCQllmvY/tm+WUZSNTJjm7HIgI1PuvwqiXYUSqgc7ttkxo8J3JXvmZN8ZxeFokU+VhntfscfoipUhcvOvSiGsLX/x8m2rh+S7V3NIigSLJ0wJCYGxnMDpWulbbX7V4IZ/fyl8NRn9by+h5Jhc9WsJVpiaN/FzJmXMvTJqEcqtOGvlra6Lb1uikkVTJCTSpehTAkslOGok1n15TGGnOJ69LI760e19yNhzoEMBU7l0NYAajP9bKAVpt0KLHfrzgeLzwvgmnvSbEvr2Wd7QXaeS1b2eEAHp6KgnPFzNhVKgBo84LJSGtuXX4ZmgTTlvB4bjgOdWVXBKhTh2TpX2VMDfyYepxTT0/+iJtBqPffBNo95vA7/kmSCV3x89346ektCbl4CT/YbmbrqhICO30nWHqpJHdMMXdYeI348wH48xbJaZHlTif/wFWfHUM"
    ],
    "adena": [
        "1e30e2708b9ccf4e2020e73fc8a1863226eb6a39fb3132dac5c3eb7ec67928a2",
        "eNqVVsuS7CYM/RevO4leYLHMP2STmppFd49dySa3KnWT/H7AYBtjDL6z6ClJxwIdDhIfHwMBWSSQ34CMM2Z0Mjr7y9/f/vsJaXi0wtwOSztsDmFmJSYLI2Jt7VO4+NoYcorOKte2dgpLO3xMLihiUUVNDINrhhEO4ZEdgbMGGWtrqwD5yoiMxOTUDBfJ1RgD6sxYr9uBNYE0cGNt52UYx+Hz8fEBj+H34eEe42NQq+6JwuDxoMviyYWby3/iv/gWvrCPAQDGF6knZORRh+jg6CDviOh/AtqEIDHq2/KKXU27Iv9ISBX6WkKoAXkwI/K55eQ34rTnxGjilvPffa9qSBwxvBmGkyOipy0vfjmdJ19IyrubFQ54K7ngYM37+h7gztdCgvw1s+hTDJFjmVkXqn2AsgDJjAqncrFT7p8BiX7Becm6/IuRv3bKcnL9MZTkfq1INbNbQnG13IxIDEjxMpto+ZsXxe5GREmiCtX6uvQ1gxLEjAdHRP+a5Iheq157IrNDT2a4KrlLgqu7Xzzu9+fEDuDCDiSGsXOcr8NxYl/S6TwwlzS3JF3fAV8ICtuCwk1QXBUU5mKglhiweSMwmBDJpVMfwU4foWofubpDPfSrRF8SRP0b5z93abGY+G1mkJDbO3h1wL6YTWh2oDzptJ1d5qCNqJsKh6Rw7rZoKqjlfiNLx8Z3D2FFdzvRhjzdSq7eSo+khBzhTYjo/AYDcvSUY7CDGZH3eF45qPEsB54h51m6Ei55lpKP+aoze6RJyNkX6fcpxEu33Eya1py68iGWn6NMPueiPG9q+MFYoWmLHDsiN5UtUXVLdj+iuX1E9g7pB3GPJenvyvuDc9LHE+lTSTpHaY1tucJ+PB7JW4VCNjueYEIyPVLbIqGzSPRua9eE7nVc3ZD3XhX1IaB9GhM52n5uZTS6dqei8xBwtVlqa7PUlbu4vGvuB55beCbGNVtX/gDC209hWOEnPWK1BIS7A+xiwmN7qezMAnQbdsfZ5h20VJANuwBvXnE+9VUsZnfGSnTQkSaqaAKrmgjQc5m2Wmb5JKBGt6yoInxf9OXYiM99OUD3kZY1yHO/xIvXAORswonNXJ9Ye/Cmmrl7H8tmhdw5q0LS/AMzqMZqfaZTMdNNttxRq9rUqlwUc3E/pSGRG40Dpa3G/H5LXyIwb1DYhPeM+k8V52aAmsp75KLBmBsqGqtQ1xCczS/JVD5envklsd039n6Un5//A8WxDXk="
    ],
    "item": [
        "57433226ffa82cd635904123672e18dc29dd7fd5f9f6808898896448396bdec0",
        "eNqNVV2v0zAM/S95LmA7aeo8Ai8gIUDiipdpD6NrAPEx6QKCn48dp2m7O8Y2aavPOXYc20l3O0dAEQnCHVCf+n5IYUjxyf3p9yNE163ogCFE5MC9LzT8hx429OATQYo9erTgcJ3eBucARJ6I+mDB/XU6XKeT23e7HXTuqetSN3QOwcMBAUJOAMjkFEI4QIVAIHERj+/q0XcOgI7IY/TI7M5MU/5UZehcCDnox+uOV4apPqsKO/chs/Llz5jjvBL3k4WOZSUOi2nKU1kK5Ql0D96PJG0glB8gWWrUyDMFjQKjLMbU9gUjcp6kIrYvNYcJoGX8uGYsdbK4lrEgL5XxEitRSDQp2x5NcV8VQKMQ5j8/muKkilgW9kCsE0WlcgWABpj6jaq5c34MxMBYviCCUTw8n4GlXnRT12HVdfH4ph6pJCH5HlG6PIZIXh+4ZneJMO9Dqy2OEr51cm2a8mutbbZpyLnFeFbrkon4AJmkEpCLZguY+pYq1o7Sw97D5d5L315VpYRDKD9ZlRvTlJ8W5fqcbExTfnQdUi1Pnic7wFTTnRbIhlWO1I+loEdgz4SDqVfmjco4K1/UkmltIsoBKEVyDwBTv61xJ6krpkG3X8ZdTa6mKa8cTrpyOKkdTlnldc1tHCSJxLHn6C23LWDqsV482jedwtr4Zpjqy9KgXgaCEs0NWkxTbsdj+Nd4iOKU214l+QcXkWzSLdTmIlLKYqzHYdv7y+Mgyl/LnezXN+XaNOX1cYB5HETxvCr9wUZb1e7MFKU05X29TZgAkQiglxuEy/tNIVAoVEg8RPmuttMLSFI9FL7kMQNggKnvavw8yctMo9Q/dwEyjz9tAOSVGmPCWrsUQ0xa6P3+LypFs5Y="
    ],
    "consumable": [
        "748768d6635da9b3d7619888b6578b8f702625b057c591967173e30d4382805c",
        "eNqdVMmO1DAQ/RefM1CLlwpHhMSNC3Bq9SHjSQQS0qABxO9TXrK4p5Nu0WolcdXLy6vyK59OhoA8EvAXJAocxCF49/bl+e8DONMdpcNxWtq0ZUYMbJlKmpo0Y+8ELaKvad+mGUhc6AP6nMYbaTlO9+bcnU7Qma+m6zvfGfE4/ymAaQLAkOCK/pXQrjMA+ATCQpixzbIgxwUJEWUaEVjMvAwjrJyfq4IwgKhYQLCQWbkNFPRzRUNioKKXiwYNQArYlfvPooIYJXpGX1RslgX5IyGxM9MkiS3f9mqedmr+VpFi6anQS/pas6xV/M6f0yetDtQYkaw4Qr2A+gRi/kJNwWWqcLyripU2dwsXxR9SJmgRCANYFAYPlrLqV6HyxkN6g3MTMerFbB4L4mPl5Kh+sCCTEgzIUZEYdZvW0Fzjy8xJsdfqMuf8WBDD2tmoutbd2SwL8mlGihu3+yh2vNjHS9/Bru/e1P5B6R/U/uHVmQBuZ2L2GN4xE35GttrCnjZcZ4L3ZgKWmcBrM2H3ZgL/23uweA9XN1xs/Ws3YN4Xuqun8zlDt/jhCv/GIdOBQ/i6kp0Tz3bmp+mQ6hGi+6lMNFrCOiI1BDVUXvlejfVYjpLHepRoJnde79ZONv1yAzaLgvpUBcagSnrxTjyLTQLbgKLdLfvBbD93rRQ4LMUdzJ1ruurumbuM9PfKGBYZaoP3tSMTkQwwkVoaynHWBgp6/7AYVtHn8z+QL7XD"
    ]
}
def decode(record):
    digest,packed=record
    raw=zlib.decompress(base64.b64decode(packed,validate=True))
    if hashlib.sha256(raw).hexdigest()!=digest:
        raise ValueError('Historical glyph fixture checksum mismatch')
    return json.loads(raw)

def observations(*,profiles=None):
    """Decode only requested colour profiles; default preserves offline replay."""
    selected=None if profiles is None else frozenset(profiles)
    for profile,record in TRAINING.items():
        if selected is not None and profile not in selected:continue
        sources,rows=decode(record)
        for source,label,h,w,lo,hi in rows:
            yield sources[source],profile,label,h,w,lo,hi
