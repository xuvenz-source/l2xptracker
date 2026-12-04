"""Verified native masks by colour profile and threshold; no chat text or player names."""
DATA = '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'

# Native white chat calibration, 334x147 PNG, 2026-12-01.
# Only the isolated letter masks are retained; no sender or background.
# Q and j preserve their 12-row geometry; other letters have 9-row bodies.
WHITE_CALIBRATION = {
  "110": {
    "E": [
      [
        9,
        5,
        "fc210fc210f8"
      ]
    ],
    "I": [
      [
        9,
        3,
        "e92492e0"
      ]
    ],
    "J": [
      [
        9,
        4,
        "71111113e0"
      ]
    ],
    "K": [
      [
        9,
        6,
        "8e6b38e2c9268c"
      ]
    ],
    "L": [
      [
        9,
        5,
        "8421084210f8"
      ]
    ],
    "M": [
      [
        9,
        7,
        "c78fbd5bb264c182"
      ]
    ],
    "O": [
      [
        9,
        8,
        "3c46c3818181c3463c"
      ]
    ],
    "Q": [
      [
        12,
        8,
        "3c46c3818181c3473e0c0c07"
      ]
    ],
    "V": [
      [
        9,
        7,
        "838d1226c50a1c10"
      ]
    ],
    "Z": [
      [
        9,
        6,
        "fc3084308430fc"
      ]
    ],
    "j": [
      [
        12,
        3,
        "21924925e0"
      ]
    ],
    "x": [
      [
        9,
        6,
        "000cd230c312cc"
      ]
    ],
    "z": [
      [
        9,
        5,
        "003e331198f8"
      ]
    ]
  },
  "130": {
    "E": [
      [
        9,
        5,
        "fc210fc210f8"
      ]
    ],
    "I": [
      [
        9,
        3,
        "e92492e0"
      ]
    ],
    "J": [
      [
        9,
        4,
        "71111111e0"
      ]
    ],
    "K": [
      [
        9,
        6,
        "8e6b28e2c9228c"
      ]
    ],
    "L": [
      [
        9,
        5,
        "8421084210f8"
      ]
    ],
    "M": [
      [
        9,
        7,
        "c78f3d5bb260c182"
      ]
    ],
    "O": [
      [
        9,
        8,
        "3c428381818183423c"
      ]
    ],
    "Q": [
      [
        12,
        8,
        "3c428381818183433e0c0c07"
      ]
    ],
    "V": [
      [
        9,
        7,
        "83851226450a1c10"
      ]
    ],
    "Z": [
      [
        9,
        6,
        "fc3084308430fc"
      ]
    ],
    "j": [
      [
        12,
        3,
        "21924924e0"
      ]
    ],
    "x": [
      [
        9,
        6,
        "000cd230c312cc"
      ]
    ],
    "z": [
      [
        9,
        5,
        "003e311118f8"
      ]
    ]
  },
  "180": {
    "E": [
      [
        9,
        5,
        "fc210fc210f8"
      ]
    ],
    "I": [
      [
        9,
        3,
        "e92492e0"
      ]
    ],
    "J": [
      [
        9,
        4,
        "71111111e0"
      ]
    ],
    "K": [
      [
        9,
        6,
        "8a4928e289228c"
      ]
    ],
    "L": [
      [
        9,
        5,
        "8421084210f8"
      ]
    ],
    "M": [
      [
        9,
        7,
        "878e0d5a3260c182"
      ]
    ],
    "O": [
      [
        9,
        8,
        "3c428081818180423c"
      ]
    ],
    "Q": [
      [
        12,
        8,
        "38428081818181423e0c0c07"
      ]
    ],
    "V": [
      [
        9,
        7,
        "82851220450a0c10"
      ]
    ],
    "Z": [
      [
        9,
        6,
        "fc0084008420fc"
      ]
    ],
    "j": [
      [
        12,
        3,
        "21924924e0"
      ]
    ],
    "x": [
      [
        9,
        4,
        "0089666910"
      ]
    ],
    "z": [
      [
        9,
        5,
        "003e211108f8"
      ]
    ]
  },
  "195": {
    "E": [
      [
        9,
        5,
        "fc210fc210f8"
      ]
    ],
    "I": [
      [
        9,
        3,
        "e92492e0"
      ]
    ],
    "J": [
      [
        9,
        4,
        "71111111e0"
      ]
    ],
    "K": [
      [
        9,
        6,
        "8a0828c2892284"
      ]
    ],
    "L": [
      [
        9,
        5,
        "8421084210f8"
      ]
    ],
    "M": [
      [
        9,
        7,
        "878e0d583260c182"
      ]
    ],
    "O": [
      [
        9,
        8,
        "384280818181804238"
      ]
    ],
    "Q": [
      [
        12,
        8,
        "38428081818181423e0c0407"
      ]
    ],
    "V": [
      [
        9,
        7,
        "82011220050a0810"
      ]
    ],
    "Z": [
      [
        9,
        6,
        "fc0084008400fc"
      ]
    ],
    "j": [
      [
        12,
        3,
        "21924924e0"
      ]
    ],
    "x": [
      [
        9,
        4,
        "0009666910"
      ]
    ],
    "z": [
      [
        9,
        5,
        "003e211100f8"
      ]
    ]
  }
}

# Native white punctuation calibration (194x26 PNG, 2026-12-01).
# Preserve the common baseline and optional descenders; no sender/background.
# A double quote and two apostrophes can share the same complete mask.
# Keep both segmentation possibilities; the decoder must abstain.
WHITE_PUNCTUATION = {
  "110": {
    ".": [
      [
        9,
        1,
        "0180"
      ]
    ],
    ",": [
      [
        12,
        3,
        "0000006960"
      ]
    ],
    ":": [
      [
        9,
        1,
        "3180"
      ]
    ],
    ";": [
      [
        12,
        2,
        "05015e"
      ]
    ],
    "!": [
      [
        9,
        1,
        "fe80"
      ]
    ],
    "?": [
      [
        9,
        4,
        "e313644040"
      ]
    ],
    "+": [
      [
        9,
        7,
        "000040811fc40810"
      ]
    ],
    "-": [
      [
        9,
        3,
        "0001c000"
      ]
    ],
    "/": [
      [
        12,
        4,
        "113222444c88"
      ]
    ],
    "(": [
      [
        12,
        3,
        "2b49249910"
      ]
    ],
    ")": [
      [
        12,
        3,
        "9932496b40"
      ]
    ],
    "[": [
      [
        12,
        3,
        "f249249270"
      ]
    ],
    "]": [
      [
        12,
        3,
        "e4924924f0"
      ]
    ],
    "%": [
      [
        9,
        10,
        "e2248942d0e98291a44b3380"
      ]
    ],
    "'": [
      [
        9,
        1,
        "f000"
      ]
    ],
    "\"": [
      [
        9,
        3,
        "b6d00000"
      ]
    ],
    "&": [
      [
        9,
        7,
        "7132278f53a36676"
      ]
    ],
    "@": [
      [
        12,
        9,
        "3e31b7f65a2d16dbbe601f000000"
      ]
    ],
    "#": [
      [
        9,
        7,
        "144bf942813f2850"
      ]
    ],
    "$": [
      [
        12,
        5,
        "233f4e3ca5f10840"
      ]
    ],
    "=": [
      [
        9,
        7,
        "000007f0003f8000"
      ]
    ]
  },
  "130": {
    ".": [
      [
        9,
        1,
        "0180"
      ]
    ],
    ",": [
      [
        12,
        2,
        "0000ea"
      ]
    ],
    ":": [
      [
        9,
        1,
        "3180"
      ]
    ],
    ";": [
      [
        12,
        2,
        "05005a"
      ]
    ],
    "!": [
      [
        9,
        1,
        "fe80"
      ]
    ],
    "?": [
      [
        9,
        4,
        "e313644040"
      ]
    ],
    "+": [
      [
        9,
        7,
        "000040811fc40810"
      ]
    ],
    "-": [
      [
        9,
        3,
        "0001c000"
      ]
    ],
    "/": [
      [
        12,
        4,
        "113222444880"
      ]
    ],
    "(": [
      [
        12,
        3,
        "2949248910"
      ]
    ],
    ")": [
      [
        12,
        3,
        "9932496b40"
      ]
    ],
    "[": [
      [
        12,
        3,
        "f249249270"
      ]
    ],
    "]": [
      [
        12,
        3,
        "e4924924f0"
      ]
    ],
    "%": [
      [
        9,
        10,
        "622489425069829124491180"
      ]
    ],
    "'": [
      [
        9,
        1,
        "f000"
      ]
    ],
    "\"": [
      [
        9,
        3,
        "b6d00000"
      ]
    ],
    "&": [
      [
        9,
        7,
        "7112268753a36672"
      ]
    ],
    "@": [
      [
        12,
        9,
        "3e31b7d45a2d16dbb6600f000000"
      ]
    ],
    "#": [
      [
        9,
        7,
        "1449f942813f2050"
      ]
    ],
    "$": [
      [
        12,
        5,
        "213f4e38a5f10840"
      ]
    ],
    "=": [
      [
        9,
        7,
        "000007f0003f8000"
      ]
    ]
  }
}
for _threshold, _labels in WHITE_PUNCTUATION.items():
    for _label, _variants in _labels.items():
        WHITE_CALIBRATION[_threshold].setdefault(_label, []).extend(_variants)

# Verified magenta Small 0 in 420 XP and 310 XP, v0.63.19 rows 01/03/04/06.
# One internal blank column is part of this exact native digit, not a gap.
XP_06319 = {'235': {'0': [[9,5,'602318c62060']]}, '245': {'0': [[9,5,'602318c62060']]}}

# Verified native masks from 0.63.19 rows 02/04/06/08/09/11.
# 'ow' is a joined pair; preserve the entire ink rather than guessing a split.
ARROW_SHOT_06319 = {
  "adena": {
    "180": {
      "a": [
        [
          9,
          5,
          "003c11f633f8"
        ]
      ],
      "W": [
        [
          9,
          11,
          "846989392524acc50c618c3180"
        ]
      ],
      "ow": [
        [
          9,
          15,
          "00000001e88e69285550aaa17766c47888"
        ]
      ]
    },
    "195": {
      "W": [
        [
          9,
          11,
          "846889392524a4450c618c3180"
        ]
      ],
      "o": [
        [
          9,
          6,
          "0007b386187270"
        ]
      ],
      "ow": [
        [
          9,
          15,
          "00000001e88e49285550aaa17564447888"
        ]
      ]
    }
  },
  "consumable": {
    "230": {
      "S": [
        [
          9,
          6,
          "7a082030304070"
        ]
      ],
      "-": [
        [
          9,
          3,
          "0001c000"
        ]
      ]
    },
    "250": {
      "-": [
        [
          9,
          3,
          "0001c000"
        ]
      ]
    }
  }
}

# Verified native yellow W and P variants, 0.63.21 Wolf Pelt rows 01–11.
# Only independent letter shapes, no item-name templates.
YELLOW_06321 = {
  "180": {
    "W": [
      [
        9,
        10,
        "845114a5294a08a308c63180"
      ],
      [
        9,
        10,
        "845114a5294a48a308c63180"
      ],
      [
        9,
        10,
        "845114a5294a48a318c63180"
      ]
    ],
    "P": [
      [
        9,
        5,
        "f4e3197a1080"
      ]
    ]
  },
  "195": {
    "W": [
      [
        9,
        10,
        "84111485294a08a308c63100"
      ],
      [
        9,
        10,
        "841114a5294a08a308c63100"
      ]
    ],
    "P": [
      [
        9,
        5,
        "f4e319721080"
      ]
    ]
  }
}

# Existing pooled labels independently witnessed in yellow Wolf Pelt rows.
# Record colour/threshold provenance without introducing new spellings.
YELLOW_PROVENANCE_06321 = {
  "180": {
    "Y": [
      [
        9,
        7,
        "8689a14102040810"
      ]
    ],
    "u": [
      [
        9,
        5,
        "002318c63168"
      ],
      [
        9,
        5,
        "002318c63368"
      ],
      [
        9,
        5,
        "002318c63378"
      ]
    ],
    "l": [
      [
        9,
        1,
        "ff80"
      ]
    ],
    "f": [
      [
        9,
        4,
        "34f4444440"
      ]
    ],
    "t": [
      [
        9,
        4,
        "44f4444430"
      ]
    ],
    "P": [
      [
        9,
        5,
        "f4e319fa1080"
      ]
    ]
  },
  "195": {
    "l": [
      [
        9,
        1,
        "ff80"
      ]
    ],
    "f": [
      [
        9,
        4,
        "34f4444440"
      ]
    ],
    "t": [
      [
        9,
        4,
        "44f4444430"
      ]
    ],
    "Y": [
      [
        9,
        7,
        "8289214102040810"
      ]
    ]
  }
}
for _threshold, _labels in YELLOW_PROVENANCE_06321.items():
    for _label, _variants in _labels.items():
        YELLOW_06321[_threshold].setdefault(_label, []).extend(_variants)

# Verified threshold-specific glyph observations from six 0.63.21 yellow
# loot rows (01,02,04,06,09,11). Keep the joined f' group intact.
# Includes existing shapes with new provenance; no whole-item aliases.
YELLOW_POSSESSIVE_06322 = {
  "180": {
    "Y": [
      [
        9,
        7,
        "8689a14102040810"
      ],
      [
        9,
        7,
        "8689a14302040810"
      ],
      [
        9,
        7,
        "8689a1c302040810"
      ],
      [
        9,
        7,
        "8689b14302040810"
      ]
    ],
    "o": [
      [
        9,
        6,
        "00073286187278"
      ],
      [
        9,
        6,
        "0007b286187278"
      ],
      [
        9,
        6,
        "0007b286187378"
      ],
      [
        9,
        6,
        "0007b386187378"
      ]
    ],
    "u": [
      [
        9,
        5,
        "002318c63368"
      ],
      [
        9,
        5,
        "002318c63378"
      ]
    ],
    "h": [
      [
        9,
        5,
        "842d18c63188"
      ],
      [
        9,
        5,
        "843d18c63188"
      ]
    ],
    "a": [
      [
        9,
        5,
        "001c11e63168"
      ],
      [
        9,
        5,
        "001c11e63178"
      ],
      [
        9,
        5,
        "001c11e63378"
      ],
      [
        9,
        5,
        "001c11f63378"
      ],
      [
        9,
        5,
        "001c11fe3378"
      ],
      [
        9,
        5,
        "003c11e63378"
      ],
      [
        9,
        5,
        "003c11f63378"
      ],
      [
        9,
        5,
        "003c11fe3378"
      ],
      [
        9,
        5,
        "003c11fe33f8"
      ]
    ],
    "v": [
      [
        9,
        6,
        "00085249230c30"
      ]
    ],
    "e": [
      [
        9,
        5,
        "001d98fe1878"
      ]
    ],
    "r": [
      [
        9,
        3,
        "02c92480"
      ],
      [
        9,
        3,
        "03c92480"
      ]
    ],
    "n": [
      [
        9,
        5,
        "002d18c63188"
      ],
      [
        9,
        5,
        "003d18c63188"
      ]
    ],
    "d": [
      [
        9,
        5,
        "085f98c63178"
      ],
      [
        9,
        5,
        "085f98c63378"
      ]
    ],
    "W": [
      [
        9,
        11,
        "846889392524ac450c618c3180"
      ],
      [
        9,
        11,
        "846989392524a4c50c618c3180"
      ]
    ],
    "w": [
      [
        9,
        9,
        "000022292552a9dc442200"
      ],
      [
        9,
        9,
        "0000227925d2a9dcc42200"
      ]
    ],
    "l": [
      [
        9,
        1,
        "ff80"
      ]
    ],
    "f'": [
      [
        9,
        6,
        "7d1f5141041040"
      ]
    ],
    "s": [
      [
        9,
        5,
        "001d083821f0"
      ],
      [
        9,
        5,
        "001f083871f0"
      ]
    ],
    "F": [
      [
        9,
        5,
        "fc210fc21080"
      ]
    ],
    "g": [
      [
        12,
        5,
        "001f98c6317846e0"
      ],
      [
        12,
        5,
        "001f98c6337846e0"
      ]
    ],
    ".": [
      [
        9,
        1,
        "0180"
      ]
    ],
    "O": [
      [
        9,
        8,
        "3c428381818183423c"
      ]
    ],
    "c": [
      [
        9,
        4,
        "007c888c70"
      ],
      [
        9,
        5,
        "001d88421878"
      ],
      [
        9,
        5,
        "001f88421878"
      ]
    ],
    "A": [
      [
        9,
        7,
        "1070a1444f914182"
      ]
    ],
    "m": [
      [
        9,
        9,
        "00002cd1188c4623118880"
      ]
    ],
    "t": [
      [
        9,
        4,
        "44f4444430"
      ]
    ],
    "'": [
      [
        9,
        1,
        "f000"
      ]
    ],
    "N": [
      [
        9,
        6,
        "c71a699658e38c"
      ],
      [
        9,
        6,
        "c71a699659e38c"
      ]
    ],
    "k": [
      [
        9,
        5,
        "84256e729288"
      ],
      [
        9,
        5,
        "84256e729298"
      ]
    ]
  },
  "195": {
    "Y": [
      [
        9,
        7,
        "8289214102040810"
      ],
      [
        9,
        7,
        "8689a14102040810"
      ]
    ],
    "o": [
      [
        9,
        6,
        "00073286187270"
      ],
      [
        9,
        6,
        "00073286187278"
      ],
      [
        9,
        6,
        "0007b286187278"
      ]
    ],
    "u": [
      [
        9,
        5,
        "002318c63168"
      ],
      [
        9,
        5,
        "002318c63368"
      ],
      [
        9,
        5,
        "002318c63378"
      ]
    ],
    "h": [
      [
        9,
        5,
        "842d18c63188"
      ]
    ],
    "a": [
      [
        9,
        5,
        "001c10e63168"
      ],
      [
        9,
        5,
        "001c11e63168"
      ],
      [
        9,
        5,
        "001c11e63178"
      ],
      [
        9,
        5,
        "001c11e63378"
      ]
    ],
    "v": [
      [
        9,
        6,
        "00085249230c30"
      ]
    ],
    "e": [
      [
        9,
        5,
        "001d18fe1078"
      ],
      [
        9,
        5,
        "001d18fe1878"
      ],
      [
        9,
        5,
        "001d98fe1078"
      ],
      [
        9,
        5,
        "001d98fe1878"
      ]
    ],
    "r": [
      [
        9,
        3,
        "02c92480"
      ]
    ],
    "n": [
      [
        9,
        5,
        "002d18c63188"
      ]
    ],
    "d": [
      [
        9,
        5,
        "085f18c63178"
      ],
      [
        9,
        5,
        "085f98c63178"
      ]
    ],
    "W": [
      [
        9,
        10,
        "845114e5294a08a308c63180"
      ],
      [
        9,
        11,
        "846889392524a4450c218c3180"
      ]
    ],
    "w": [
      [
        9,
        9,
        "000022292552a95c442200"
      ],
      [
        9,
        9,
        "000022292552a9dc442200"
      ]
    ],
    "l": [
      [
        9,
        1,
        "ff80"
      ]
    ],
    "f'": [
      [
        9,
        6,
        "3d1f5141041040"
      ]
    ],
    "s": [
      [
        9,
        5,
        "001d083821f0"
      ]
    ],
    "F": [
      [
        9,
        5,
        "fc210fc21080"
      ]
    ],
    "g": [
      [
        12,
        5,
        "001f98c6317846e0"
      ]
    ],
    ".": [
      [
        9,
        1,
        "0180"
      ]
    ],
    "O": [
      [
        9,
        8,
        "3c428081818180423c"
      ],
      [
        9,
        8,
        "3c428181818181423c"
      ],
      [
        9,
        8,
        "3c428381818181423c"
      ],
      [
        9,
        8,
        "3c428381818183423c"
      ]
    ],
    "c": [
      [
        9,
        4,
        "007c888c70"
      ],
      [
        9,
        5,
        "001d88421878"
      ],
      [
        9,
        5,
        "001f88421870"
      ],
      [
        9,
        5,
        "001f88421878"
      ]
    ],
    "A": [
      [
        9,
        7,
        "1070a1444f910182"
      ]
    ],
    "m": [
      [
        9,
        9,
        "00002cd1188c4623118880"
      ]
    ],
    "t": [
      [
        9,
        4,
        "44f4444430"
      ]
    ],
    "'": [
      [
        9,
        1,
        "f000"
      ]
    ],
    "N": [
      [
        9,
        6,
        "c71a699658e384"
      ],
      [
        9,
        6,
        "c71a699658e38c"
      ],
      [
        9,
        6,
        "c71a699659e38c"
      ]
    ],
    "k": [
      [
        9,
        5,
        "84254e729288"
      ]
    ]
  }
}
for _threshold, _labels in YELLOW_POSSESSIVE_06322.items():
    for _label, _variants in _labels.items():
        YELLOW_06321[_threshold].setdefault(_label, []).extend(_variants)


# 0.63.25 visually labelled loot rows 02,03,05,07,08,11.
# 75 exact threshold-specific observations; retain colour provenance.
# Isolated fragmented glyphs keep their internal blank columns. Joined
# bt, of and m are not divided into guessed component shapes. A 12-row
# glyph with three empty baseline-padding rows is stored at height 9.
LOOT_06325 = 'eNrFVU1v1EAM/S85R+jZ40yc3oALXOCGhKo9pJNMqaCtBIVLtf8dT2Z2Nkt3+RIt2ihZ+cUfz/ab3DdXd/N1c3bfsEN6vGrOzs+H1reNerIrzumu0mw2bTNnsGsbAIG0nwGnzaZdG2Mx2vuX6X3ijJFFCt6RV0HAgn/K8ahtYtRs+lBTqPCUPTRHG1fZKRDGJdgCfVlDE9QpU58D3lZCVp4DL2wS2QRe3GV0sHQsxFOE6Cgd8wCxevNbV7XMi12ZN6uEP5Q57SHtKucFepehPmUDETPQYYRSDvo5w848OQwsJdezmh67it7vp0QEHQmyXHkUxYyV2Xy+rkt2B3V9W/fIxiNDGiWyX1f9YmAyqzDPGXpe+ZC11tJBormS8gJf1+ZaOKM0kfUoiLfs9qdQeVFzR2YdERnqETPoMii2egRvLdttzpvqFXpb0EF9p96VNQ3VK008ZSrj/rhers7y8MBlarexdBnJK0CcCzaBjsluYHFU2vGyxnAjW++F07oZtG0bi/l3GsJDueAp5QImj5WOdxryRzWEhQ2eSEPyMw0haUj+gYb+WCySt9rW3Z8WCo4IxSaRHJNQ8DhCkaNC0ccTCqpQ8DtCMaWM03wzJq2kadjD7XtnbctHdKH2uk50tnkOu7PnxKAPVrV3y3Hfc//LjXubIbVqg7AVSvlndYQHuqVp0CTqXo8vlxGkoTvk1Sdey+H5P3mh8MIJXunzTTjJa7v9DvxL5KQ='


# 0.63.44 11:09 UTC diagnostic bundle. Manually isolated character spans
# with blank adjacent columns at both thresholds, retaining internal gaps.
# Source row index, colour profile, label, height, width, low/high packed masks.
# XP 6 and item E have three empty descender rows removed, not rescaled.
GLYPHS_06344=(
    (4,"item","G",9,7,"3c860408f060a13c","1c820408f060a13c"),
    (11,"item","E",9,5,"fc210fc210f8","fc210fc210f8"),
    (8,"consumable","A",9,7,"1030a1004f900182","1010a0000f900082"),
    (3,"consumable","D",9,7,"f10a0418306042f0","f10a0418306042f0"),
    (9,"xp","6",9,6,"19002c82184030","19002c82184030"),
    (2,"adena","1",9,4,"2e222222f0","2e222222f0"),
    (2,"adena","4",9,6,"0862928bf08208","0862928bf08208"),
    (2,"adena","7",9,6,"fc108210421840","fc108210421840"),
    (5,"adena","8",9,5,"7463a7463370","7463a7463170"),
)

# Second audit of the same 11:09 UTC bundle: complete, manually labelled
# spans with common blank neighbours, including the joined ot group.
# Retain original threshold/profile pairs; duplicates removed by inventory().
GLYPHS_06344_EXTENDED=(
    (3,"consumable","U",9,6,"86186186186030","86186186186030"),
    (3,"consumable","s",9,5,"001d08382170","001d08302160"),
    (3,"consumable","e",9,5,"000c187e0038","000c187e0030"),
    (3,"consumable","S",9,6,"3a082030104070","3a082030004070"),
    (3,"consumable","o",9,6,"00030286184230","00030086184030"),
    (3,"consumable","u",9,5,"002318c63168","002318c63168"),
    (3,"consumable","l",9,1,"ff80","ff80"),
    (3,"consumable","h",9,5,"842d18c63188","842d18c63188"),
    (3,"consumable","ot",9,10,"0100433c24852148502430c0","0100433c04852148500430c0"),
    (3,"consumable",":",9,1,"3180","3180"),
    (3,"consumable","-",9,3,"0001c000","0001c000"),
    (3,"consumable","G",9,7,"1c820408f060a13c","1c800408f060a118"),
    (3,"consumable","r",9,3,"02c92480","02c92480"),
    (3,"consumable","a",9,5,"001c10a63168","001c10a63168"),
    (3,"consumable","d",9,5,"085e18c63168","084a18c63168"),
    (3,"consumable",".",9,1,"0180","0180"),
    (8,"consumable","n",9,5,"002d18c63188","002d18c63188"),
    (8,"consumable","t",9,4,"44f4444430","44f4444430"),
    (8,"consumable","i",9,1,"bf80","bf80"),
    (8,"consumable","d",9,5,"085e18c63168","084e18c63168"),
    (9,"xp","7",9,6,"fc108210420040","fc108210020040"),
    (9,"xp","1",9,3,"592492e0","592492e0"),
    (9,"xp","3",9,4,"e1040110c0","e1040110c0"),
    (9,"xp","X",9,5,"0454e2395100","045442295100"),
    (9,"xp","P",9,5,"e42318721080","e42318721080"),
    (9,"xp","S",9,6,"3a082030104070","3a082030004070"),
    (4,"item","B",9,6,"f228a0f21861f0","f228a0f20860f0"),
    (4,"item","l",9,1,"ff80","ff80"),
    (4,"item","u",9,5,"002318c63168","002318c63168"),
    (4,"item","e",9,5,"000c18fe1038","000c187e0038"),
    (4,"item","D",9,7,"f10a0418306042f0","f10a0418306042f0"),
    (4,"item","i",9,1,"bf80","bf80"),
    (4,"item","a",9,5,"001c10a63168","001c10a63168"),
    (4,"item","m",9,9,"00002cd1188c4623118880","00002cd1188c4623118880"),
    (4,"item","o",9,6,"00030286184230","00030286184030"),
    (4,"item","n",9,5,"002d18c63188","002d18c63188"),
    (4,"item","d",9,5,"085f18c63168","085e18c63168"),
    (12,"adena","1",9,4,"2e222222f0","2e222222f0"),
    (12,"adena","3",9,5,"f042618423f0","f042608422f0"),
    (12,"adena","9",9,6,"73286185f04270","72286185f00270"),
    (13,"adena","8",9,5,"7463a74e3370","7463a7463370"),
    (13,"adena","6",9,6,"39083e8e187378","39083e8e187378"),
    (14,"adena","6",9,6,"39083e8e187378","39083e8e187278"),
    (14,"adena","4",9,6,"1862928bf08208","0862928bf08208"),
    (15,"adena","5",9,5,"fc21e18422e0","fc21e18422e0"),
    (15,"adena","3",9,5,"f042618423f0","7042608422f0"),
    (16,"adena","6",9,6,"39083e8e187278","39083e8e185270"),
    (16,"adena","2",9,5,"7042111998f8","7042111198f8"),
    (18,"adena","0",9,5,"74a318c63270","74a318c63270"),
    (18,"adena","9",9,6,"73286185f00270","72286185f00270"),
    (19,"adena","8",9,5,"7463a7463170","746387463170"),
    (20,"adena","8",9,5,"7463a7463370","746387463170"),
    (20,"adena","4",9,6,"0862928bf08208","0862928bf08208"),
    (21,"adena","7",9,6,"fc108210421840","fc108210421840"),
)
