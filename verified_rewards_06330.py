"""Exact paired foreground witnesses from the second 0.63.30 archive.

Only verified personal rewards and consumable activations, not fuzzy OCR substitutions.
Yellow earned items are not numeric Adena. Unknown geometry abstains.
"""
import hashlib
import numpy as np
from chat_native import colour_mask
from glyph_core import ink_bounds

# (colour profile, ink height, ink width, low digest, high digest): result
PAIRS={
# 0.63.57 04:21 UTC, visually confirmed rows 01/04/12 and one
# repeated Soulshot foreground pair (rows 05–10). No bottom-edge exception.
('adena',12,211,'d1c8a7d0601bdc6c2ffc2c1ce705b83197726edc1049445682559021e783ba0a','72836a5d494a54d0c1c256cf70b5252026de799f741e7f4e827ffa6619eb2ed7'):'You have earned Bloody Axe Insignia.',
('adena',12,211,'d9570cab6a39e68ff04b1d8371ba995e19018dece5f3df89840594ad6196a07f','faca64da405554e0af7b413baf495159228ccc3f326f9c5acff961a8d5e26b72'):'You have earned Bloody Axe Insignia.',
('adena',12,211,'be26e5e2edee107fa27b6332740d2e62655efc864b35efa0eb3742c5dc53ff43','2b7b7cfa24d07dbd4a7686b717965a62ccbc3903c6046d3dd638a82d6f45788f'):'You have earned Bloody Axe Insignia.',
('shot',9,129,'d5936c17cecdfd3fab359cbcab4d542c5cfb88faef49ad1d373c2ab6ee21173e','eb8ffdc2cb91b599a4799acaaed3250bf7574b0f7eaa07994891feaec0544864'):'Use Soulshot: D Grade.',
# 0.63.57 03:05 UTC: rows 01,04,07,12, exact reviewed pixels.
('xp', 11, 206, '0a70cea7d5d7a710defa4e16d15395a620d7078537539fb711dc95de22db777b', '8d4e03bd1c9d7ad491f4e0ca4c0a8160cddc615ac4ace55d1e038681233b355c'):'You have acquired 818 XP and 41 SP.',
('adena', 12, 211, '202f33eb095b6e058d3e5846bcd1a57e88ff9daa6d45b2af0af4e47b2f8def1b', '79edfe9f3e173d125b40d392e5bc43a1dd36f55b66a0dcd90b34403ffd1b246a'):'You have earned Bloody Axe Insignia.',
('adena', 12, 211, 'efaa8dbc1e41a2a5db0ee8e7460077c03b06847171d66bfc74455490f3e6d85e', 'a61d7c0b215b1f2c637eedf64925c68a690954460c4f2e905babd3e390276c58'):'You have earned Bloody Axe Insignia.',
('adena', 12, 211, 'fbc1a3eba5b2ac10dd968e5591305d860747cfa20a63eb57018260d5f440841a', 'aea01a6cb4beaee49ca2bbfb3f93f18d4c1eeb72dc544401b25e9945ebc7b63e'):'You have earned Bloody Axe Insignia.',
# 0.63.38 14:14 UTC snapshot, rows 02,03,05,12,16,27: visually verified.
('xp',12,201,'6a44edde2fe8b6cfdc814877c018012c0bb5401f0f20b997fdc086020b9cd6e3','2920c089464a61c6e446cdcfbf019efb25f733e0c013d5fd512f3d4afc1ed871'):'You have acquired 187 XP and 6 SP.',
('item',9,135,'fe8b63d82bb8ecff4e7c645e8909fa3d73814482440014935809f7a216f548d4','4a0e7199f5bc9e2291bb3753afb88d68aeb10221b8080921e131ca4ce0d0560a'):'You have obtained Coal.',
('adena',9,153,'d7dac3f5bff78f8c4a6ef48f116529f3dc2b61e729ed10fc2cab6857d4975193','6d5202137f7e8566a3fed6cf803fcfecb0fe24780df257fb924a1f6a10bc5fc1'):'You have earned 89 Adena.',
('xp',12,201,'9e195c59f052ad2b36c21a638252527ac07b69fc8bcfe6ccbb5b32566ac68845','afca9f7cfdd4355b986b26354eeacf1cf82d12c6d891d8526ba10fe8157948e1'):'You have acquired 187 XP and 6 SP.',
('adena',9,155,'3e2658ad299e1baabff7702a7936cb4bac0aac668ab3962817bb5a80d034ab8b','b668ab2a9857a85c30ecc2c399eff7af66bb0549a83f323167015f7f173390c2'):'You have earned 97 Adena.',
('adena',9,152,'ecca1b7b1f6e66da1640504f51083fd5513903e2c5da61ec36205ca0ca26ddfe','5cb20d809b11207ff35382cd3c16d27556b1bfad9dd475353cac7b896df2a943'):'You have earned 88 Adena.',
# 0.63.38 30-minute snapshot: independently inspected rows 02, 05, 07.
('xp',12,206,'fa845d78d3c75700843545207692fb33d7bd19d6cdeead056e980eca21d2f761','b9923fe382b0e9da1be96ee106bb5159ee35eeb89355cc8ccb78aed64c7e51c9'):'You have acquired 284 XP and 10 SP.',
('adena',9,153,'a97b6a86b54f288963809513a4d4eae06c3287dbaa111ccea1c1373b54b09704','be35ed78bf8899e43ae16004d9747a2f2af6297d239f47f4cc81b90dafece148'):'You have earned 90 Adena.',
('xp',12,206,'575bb257ff07eaebee087e875890c8b02a4c4ea0c89da5fc6d0af0d712ad02ce','8939bb56832344f9df8cc8360bb4d6eaec04eeea157593c4f056602b37282f79'):'You have acquired 284 XP and 10 SP.',
# 0.63.38 recent snapshot rows 14, 17: visually verified 94 Adena, 239 XP / 8 SP.
('adena',9,154,'1ec6771aa3122fed083fcd1b3831369e7713755bd67ff9f1a3d4e7e147c61fd1','d98c19fdb0620cae09c05b566807633a04c20c9495f75edab48fc20ec25485e7'):'You have earned 94 Adena.',
('xp',12,200,'557346706b00975a343920139fdff13d49f02d17ad3f2e0f4d312b101b40dacc','b9432553aca58ac73913afcae2bcb9ef6a67385a094d1f6d1fecf34695b675d5'):'You have acquired 239 XP and 8 SP.',
# Rows 16, 18, 19: full blue foreground witnesses including grade and punctuation.
('shot',12,139,'9e49c853c7f8ed8e3f8bef277312038089159fe7591717c08c16c09f934e495b','241e842091fd12642f0c299cca1aaeef14452963fcaf2be38818d61756f4521d'):'Use Spiritshot: No Grade.',
('shot',12,139,'2f15b65ca82b7814da4ae860022faf7daba2c9e1c796009e82a9bc1da4acc814','0cb9ab8a96910561e03fb9f0af8a9b1d30f93990861c207e66f01ffd50d52677'):'Use Spiritshot: No Grade.',
('shot',12,190,'f470963275235a3d126d44c25479dde6a1fd0c342b5a8ed9cecb162de5bd8f90','09cd4f4b24b9029e9618623fb5b74db832b484ef1ff1680b35e1388fb01e25ac'):'Use Blessed Spiritshot: No Grade.',
# 0.63.38 bundle row 03: highlighted background; visually verified 87.
('adena',9,154,'204b9d3e25c47574c18d50a35de831462d57bb8d93e0d27944b30948247222bf','a4f452fc88e9ddb63b4e1da5eee0de7cdb16bf653bada29b098de4ad8982c277'):'You have earned 87 Adena.',
# 0.63.38 bundle row 07: OCR 86/G6/86, actual 96.
('adena',9,154,'62cb6ff8cf9696ee57e47081a7d84ce3df88de96121af3243c619cbfeedc077e','a90e9f2708654f175052441e242a169aa406d3a9e54e9027361641f1e325fcf1'):'You have earned 96 Adena.',
# 0.63.37 final snapshot row 03: 109 Adena; OCR alternatives 10°, 109, 10.
('adena',9,169,'73dc8d4ef057ee5cd1d75d40ffea20d4d70d3afd08f2db239bd8c4f9e8526101','26672a070ef08a9279aee35de2a575a05819153b69f661dbd51d608467db677d'):'You have obtained 109 Adena.',
# 0.63.37 row 01: visually confirmed 118; OCR voted 116, 116, 118.
('adena',9,169,'ede684aded4d6780e6fb3c6359419c4bf72f76869691241f028949c538194d6b','a5672a286903e6413a5b7f2008c143b84636c7d68525f92974776a4eb98045b7'):'You have obtained 118 Adena.',
# 0.63.31 row 02: visually confirmed 168 XP and 6 SP, complete acquired descender.
('xp',12,200,'9c0a8b3a354f6d97dc84e4e56d159bff972df0b6c61f7ca2d6aff93b28ac1f72','bd639f32d541556af24d62ed0a3778d96a513dac4704927f0d2fbbf6864c6e7e'):'You have acquired 168 XP and 6 SP.',
# 0.63.31 row 01: complete 50 Wooden Arrow(s) stack, including parentheses.
('adena',12,215,'274c6d8ca7045be5364a4361db4b27c3cf5d5cd148dd25fdc36a341994171b56','800a9e33d802625f742c094a039aa11bf45bc424a267676159f83bf3a2976bb8'):'You have earned 50 Wooden Arrow.',
('adena',9,154,'d0cf578564cd73fd9e0f667dbc4ff5dfabb5b80ac0e9f8cbebe2b489180ed9f3','422bd539be037ae33afd2bb3b849fe60319237a0fe217859dbeb9d8bea9cf481'):'You have earned 92 Adena.',
('xp',12,201,'5109946a5ec67b5209024bf968c5daf2888d132cf5ea03736e09adb995af57a6','0accdd9bcb181f6e416ee9500b0f0403987aa4c4529bad76f5a32b7f6e00d86c'):'You have acquired 199 XP and 6 SP.',
('adena',9,199,'a593b0647f85bf48ce7bcc33d9137d9813b2829194e94df729762f3a10cf31de','26e6b1177251f3f66c3246cc8016370ffc1c8f48be36981f5beadb2f4d394be9'):'You have earned Orcish Arrowhead.',
('adena',9,199,'48ac7b25383d416b745bc213fceb7f9f034246111e4cd2e2d77592300d1858df','13e7b14af88b849fb4b3713300b85a7942b31bf056df0ae5bf096548871dccbb'):'You have earned Orcish Arrowhead.',
('adena',9,199,'629592f503e12bc63aac526ec462f9c7d896a44b23c72b00d3e8496944585eaf','458a73da272a342e7fdfabd69128d3e590209cafc14b38753570d10c9a1fc41f'):'You have earned Orcish Arrowhead.',
('adena',9,199,'eb974ce41273c4a5d97b37d887c7c364e878104d067c904aae6adf03dcd5518f','7e10c75a5ef13c14ca3f3307284a787457525dc5181f70964e7846c19039101d'):'You have earned Orcish Arrowhead.',
('adena',9,199,'2d0d36c7dd1f05e4668465f36c803cba738683026b750cadac403ee46fdf8b1a','7e10c75a5ef13c14ca3f3307284a787457525dc5181f70964e7846c19039101d'):'You have earned Orcish Arrowhead.',
('adena',9,199,'c9f3d32466fb502e25794ef00b2a520f498110c7e6a1f9401a789cdd053063f6','bad0e62347217fa4d3db41453e702a7248fd7fddd10665cf3d4913905be89712'):'You have earned Orcish Arrowhead.',
('adena',9,153,'c91866888a7499b73dd869ad541f5221804738df8d8fd3b9ee0045dfe3295699','654c93e3e9260d796a763741f0cd8a4b95b293873f56e66f65eb1af069119fc8'):'You have earned 83 Adena.',
('xp',12,200,'7bcc45bd3c06c9ce02a58cd2e03cf508eb7ebe3a4c0e21a369f0bbe49938a39d','3c885fbee8de5cbc1b508445e898c92bf01a5ccfa2debdf98200a11df4a3d278'):'You have acquired 290 XP and 9 SP.',
('adena',9,154,'9379757f2d84d95c013bff798a2e2020c3a2bdcb03ebc7e61751242dbdd1169f','86874b50f17be529b0c6aea51b6ad481669ee6df84861fbcd79cce8245dfd884'):'You have earned 96 Adena.',
('xp',12,200,'f2b3adea461b852180db942ff9ff2d7c4fd2c2f068c2f4088689786ec85c807c','5c71a4f8183a9e1ab12521247bbd60f9cf8b2675eea757f53297712e5af0f5fa'):'You have acquired 290 XP and 9 SP.',
('item',9,148,'73d019d222725c1864fa9accab8507fae9825491d8e436281ae25be7e5e25f22','aed29f2e07e34095f3b5eca488ecc7308225ab432a7dfc33b0cdd98e17a1ee5f'):'You have obtained Gloves.',
('item',9,151,'7fbbf18f53f2a728b6ad50306dbc78a3b6d4a55ed8570127cdf7832de0025e81','133cb8ca04b8f9dd3eda235bf68fb91e316a50d22a49ebff85a8c00fa8a62d87'):'You have obtained Varnish.',
('item',9,151,'11a412f28a119b1106050c56f4e40a689c693ef28fc838e34eb672ad38a154db','3d9f1d1bc516125c00f9e91e15f4bbcb6a12dfc3125dede1042529e6257dcdaa'):'You have obtained Varnish.',
# Final 0.63.40 bundle 02:59 UTC: exact XP and yellow stacked item witnesses.
('xp',12,208,'439111cbb3790f6bd92040cb932ae7c601a3df45bba4eefe91eca87046ba3991','702abb9aa06d470acd5c7e58ed64cac0dc6e0d55c6b31db52dd8deabcc18584c'):'You have acquired 499 XP and 21 SP.',
('xp',12,206,'f33a1a5875da425c23fbb58e156a894247b981958ab2d76dc6584ae01ecac835','eca134db466cae1b6567a96344334ab0a04473a0d0bc0d31aff1d593f6337002'):'You have acquired 260 XP and 10 SP.',
('adena',9,162,'ca444bceec6fd5f361c2b139efdf511fb627ed9f239ba4cf1277c2724d8151b2','2d2fc94a6ace98216d57ffabae4924247b261bf5ba11d29eaee78aca92d31550'):'You have obtained 2 Varnish.',
('adena',9,168,'c26a8c488b515e8d8e5f2c6be05945d76d90874adf3f61761b2831c50c045a20','db74bf272dbc233581663530805f70cd987a78d5c0c79735c32076c7c795d976'):'You have obtained 2 Iron Ore.',
# 0.63.40 03:38 UTC recent snapshot: visually verified yellow rewards.
('adena',9,183,'b5b601e214f85487df38946b9d00779300ff145c5c78e8bbb86a79d57256f85b','0d6773df4206250036899d03e1bdb3ac64c8fc2340faadde889591bd0259c69f'):"You have earned Orc's Necklace.",
('adena',9,183,'b95bf17f1f1a875c1282a4ac076aa70ea3e25f3736da24a116a9a1cd295887a9','c07278825f8ca2e95eb8730e7bc2b6a62f9ddc9e59fc817ce290d8c949e70d93'):"You have earned Orc's Necklace.",
('adena',12,193,'1ee1c6696fed308135ec7f85175c0cdf512e9360abba7c0643f96d9c469fe332','a79e984813ca25375f23a91e2222fb2269519406233d53a4988860354d871efe'):"You have earned Werewolf's Fang.",
('adena',9,183,'c085065b90e22a2382c28e1123e4e1f6d7f6c31d9e89fc7bdc3e4799e87ef207','45d9a7746ecfbe1396c5fcaaacd44dc8b2b757585334d6f0a1e2bb29b8cd1aba'):"You have earned Orc's Necklace.",
('adena',9,162,'a0926efc1df1ffb29294c82256079c7c086222880b3abd4d70aef856ed72b01f','d67030d7a697f3b90c487f134897d3436811b36d074604acc7e920482528eadb'):'You have obtained 58 Adena.',
('adena',9,162,'fec10e589baac983619afe3dfdc15e1aeff131ef8f819b779dea95b0774ad98a','bae8b7092130b818b355e8796bb115b2eb5bc5af3d0d0598b7ddb35e14604d1b'):'You have obtained 58 Adena.',
# 0.63.41 04:14 UTC bundle: visually verified personal Iron Ore and XP.
('item',9,157,'6943eaa19f394ef9daaf556bada0d72715b0ee8e3d43db45808be371b532cae2','0e3cdf3838f2822e60806200dd0a40436bc58218d29ef2d27584f548fb3923e5'):'You have obtained Iron Ore.',
('xp',12,201,'5810f4a00550e160ab32f09855d317e84fbbe702dd34546a3f1b805f977022b8','aceb2393d2d85ca114936e0347e398f2835dd2c52cd7c571c19900cfd3944227'):'You have acquired 154 XP and 6 SP.',
# 0.63.42 08:40 UTC bundle, rows 01–04: visually verified exact foreground.
("xp",12,207,"7de34bec2d8682980322b82741b00a366859e4e0fad8fcff2b9a785863eaa799","823afc82804e2d8890c79eeaa8939a4fdcd87ec9e3e448d212f0eefc8454bdfc"):"You have acquired 484 XP and 19 SP.",
("adena",9,169,"66a422e6d2f0754467a4d7fd9fde820591a78abf957123b013483586b3e68313","ffcbc68ac553a0191f63021eb0a392dfe5be512b67667a4eadb92514f1bfff9e"):"You have obtained 182 Adena.",
("item",12,259,"1126e1a5cab5bc90bc98588535378c4ab0affb12d5eac5af3a240b8c351b9f15","0b2722bad8add632252f54b79ef104421211f49d66ac7938a7d3de9ccbf609e8"):"You have obtained Necklace of Anguish Chain.",
("item",9,151,"041af0dbecf549287bfc6829fdb8d6163e7d02f06d397580f4d3f57caa2d1a32","f64dad2a447cc7e9a4934efebba52230abc51f36cbaaf40031a060560ae5573e"):"You have obtained Varnish.",
# Final 0.63.42 snapshot 08:55 UTC row 09: verified alternate Necklace foreground, no clipped descender.
("item",12,259,"86852d111209a574e5bd0726b634499dcfaee02d8f7b9e16955463fcc6baecb5","7f7036c34798cd7445169668358306c115db21fa90a67077474d4b2a2922e492"):"You have obtained Necklace of Anguish Chain.",
# 0.63.43 09:28 UTC bundle rows 01–03; visually verified foreground.
("item",9,157,"9cbbe89ffca40ef8b759ae5c731d608c47d6825560103be4d29fef2cb801a3f1","d663dd63e7378e1163c82d47dfa6208c47f6933b9c9fa6efec6da1245c57cdfe"):"You have obtained Iron Ore.",
("item",9,157,"48995512df3da7573dc461f1a32c552cab6b4576bbf4e81d9311305bf61834b7","d663dd63e7378e1163c82d47dfa6208c47f6933b9c9fa6efec6da1245c57cdfe"):"You have obtained Iron Ore.",
("shot",12,139,"2f15b65ca82b7814da4ae860022faf7daba2c9e1c796009e82a9bc1da4acc814","5b214d0be6403504acdabbf821d49f8cce940e3b13cf7ef03482e9b54d29a85e"):"Use Spiritshot: No Grade.",
# 0.63.44 11:09 UTC bundle rows 01–05: visually verified, complete foreground.
("item",9,260,"fc466ce71bfaf3e60a11ef4b8b149c0b3af7d4a0e6ef27d2dc5ee6f0c9e1f0a9","caf79f5ba32a8afa43ff34862abbe5186a01b360989aa96fab3f77252c648105"):"You have obtained Necklace of Wisdom Chain.",
("adena",9,171,"d61257e706a7d23b2d166e1c4630d90e18da2c0242e58833d028d9c0bdf1eff5","fdfd7315946338b5cb1ed171699cab029e82e5970fb1e180cc63c2dbc68aa6ef"):"You have obtained 147 Adena.",
("shot",9,129,"98b574426b36c828f57f07733e44fee3cfef1f5a782d71bd5088a624ee3383d7","089758d58eb985662a45c11a23a7f7f93d799a8dab958a4eb3c03e6bf103800d"):"Use Soulshot: D Grade.",
("item",9,273,"1bd11da6acd78972935aee6979470a47c3aed7af602f01cf908bf139452db420","0e3946c03e59898182c630ca75d789c774b52f68cde7147d8b5effc34abc0986"):"You have obtained Blue Diamond Necklace Gem.",
("adena",9,169,"d04b053c0bd5372f4d309fa69b42f3384aec4d712ae1b1ff4dacfc60a55fc6fa","22aeb731e15cbf49fa7ce296de080ecce063c3cc5e5743673b39c2423cbfa66c"):"You have obtained 182 Adena.",
# 0.63.49 05:25 UTC diagnostic bundle, visually verified rows 01–12.
# Full exact paired foregrounds, not inferred glyphs or OCR spelling aliases.
("xp",12,208,"735c5373156fc06748af9cfdc9ee496cf13d3a491911a75a67494fdb16c4f3a4","55c028eee243db1b68b6dbecf8b9dc74cd65d8c3d1a8a4c0cf7e0ea644583760"):"You have acquired 496 XP and 22 SP.", # row 01
("xp",12,208,"a4dc7587ecc7cfd1c8b73c292c95cbe986a65be6ec49ed963a3fad5cc993bf68","89e59113dbb2b8c08fc4bb190f8348ac432d52ce666426a974b94b129a687b9e"):"You have acquired 559 XP and 25 SP.", # row 03
("xp",12,208,"fede8edefa8fdae2e4a3eb055a2bb84a019930991838d38dd4d0620e636613a4","72a9016fdd4cf430f2b0ae9154056ea347740eb2a52ec6afd2c55d000fa005fc"):"You have acquired 559 XP and 25 SP.", # row 07
("xp",12,208,"6217a1720dce72719dbfc6d3544595d27d0f69da8d7de865b1f5fb8f2adea382","b4775f5a17940e133fdd43516695ab86a6ee95b2f6e8529e5a8bea5a0b4587c6"):"You have acquired 559 XP and 25 SP.", # row 12
("shot",12,190,"f244a0828629c749de620792a1fe19e0fe6e9abacb1d6a1db7f17cc022f5aa54","af0fc9701ff3a14d6789ed19bcbfc0f8a36b06657135ad3773f5567c7304915e"):"Use Blessed Spiritshot - No Grade.", # row 02
("shot",12,190,"72c7d9be5d3c9e2616ce88dedb712f0bb63a679835c432e5de6bbfc7bee15b18","f96de58cba7fc0d7121277abe6edad4dae1a976ee4fbcabcb3137e213d04bfaa"):"Use Blessed Spiritshot - No Grade.", # row 04
("shot",12,190,"bc99ced9cfcfd928b1b01b35b2736ac700d8717760408c218cc3a19729f13c5d","94403a58c3754278060c5ecc28e6fbab0409c6f79d0dc6c1f36f7cddc7bb3b24"):"Use Blessed Spiritshot - No Grade.", # row 05
("shot",12,190,"9e38953e0bfa4402778115f4245ee681ce45a3d1a1edc8693fa12b3c21e205df","815bb9c91060e14f483348471c63bb22fbebe5e9b212bd0a7565ec02cfc9942e"):"Use Blessed Spiritshot - No Grade.", # row 06
("shot",12,190,"c4a1e59666d0599f84a672fb3aeb69830dabb2d6c479171f5a8954ea3f0b72f2","d769007f83c02326b4c0a566b76b4b9462684a2df7ff8c4f99b607776386db9a"):"Use Blessed Spiritshot - No Grade.", # row 08
("shot",12,190,"3f0ae24213cde0bf6b9bdacdb0ae43cc4648dccd0d21929b3c7ff5e4cb664457","f96de58cba7fc0d7121277abe6edad4dae1a976ee4fbcabcb3137e213d04bfaa"):"Use Blessed Spiritshot - No Grade.", # row 09
("shot",12,190,"8c061664b3bf27eb3fdfcedec05f4d55fa7c47d30768039ca8de09dd69a0b46d","f96de58cba7fc0d7121277abe6edad4dae1a976ee4fbcabcb3137e213d04bfaa"):"Use Blessed Spiritshot - No Grade.", # row 10
("shot",12,190,"54681dffaf6c2d583989cae1c175a60000d0b7b993a13d52d7b2e2cfe8b9341a","bac98b884d843ba0450012482927f7a19235b6e3132c96ac94b3aac02e1ce77d"):"Use Blessed Spiritshot - No Grade.", # row 11
# 0.63.49 07:55 UTC bundle rows 01, 02, 03, 09: visually checked complete lines.
# Row 09 was incorrectly credited as 146; exact foreground says 148.
("adena",9,170,"aec158649fc234ead0893f8fd515075d814ccdbfe7094a879c26e6d64e573a05","2fad3128ccbe2c78b04c5fe54c4046da9f66a49f9856d3cc36207ac01e668a0e"):"You have obtained 143 Adena.",
("shot",9,72,"bf5f23c9773245d7524f5ba921992e249976ecd9579711f2ae9e6874a38a593f","05fd7641cc901283002cec50a18d4ed6bbe00483d5d0aa85857a8e4d79ef9d52"):"Use Antidote.",
("adena",9,190,"5dd3b14771fefcac4ab4ce606dc8cd2b3c2290ec0ba9b05c00edd343b5ca848c","c6ae5b27bc541d31ade28fcdf4b20a7bc02d03be451bb07f6e1e0d97e623b598"):"You have obtained 30 Bone Arrow.",
("adena",9,169,"94eefc4d0f9d92169e86d3a4ca982be1159438cbfae6860b8ed513e8582789d2","0d293cc3c156a94c6ece4e876a4427d30cc38abc7771a3db45e06f81dcb084ba"):"You have obtained 148 Adena.",
# 0.63.50 11:31 UTC row 01: visually verified Blue Diamond Necklace Gem.
('item',9,273,'00604f8928448c408a164f6e16f646f3bd3b5655cb90dffcee39074c338e3834','a2b77d6233ddc2ba6638a6b0879624b545b01d69515f6e086b42f00b1b2e9693'):'You have obtained Blue Diamond Necklace Gem.',
# Final 0.63.50 13:11 UTC bundle: visually verified nine reviews and one partial.
("adena",9,169,"d9c9eb11d376872690f03ebd39bd754be07c1d1e1ef3763650e0c6ed1ff80f7b","b6a17da890473cd26374f9a3cc5e88c97e8586fd6a655a21eba425766d3d1524"):"You have obtained 148 Adena.",
("item",9,159,"8b756b272147da49e9b24a42f2d836163d461906b0a0f7aea992daa64eed6bf5","115486f50d29599746a6afff3d688dc520e086b8982b92ce01db9c80954f958b"):"You have obtained Charcoal.",
("xp",12,210,"b4cce9e00caea49755a528524e014c02e7dbe42e5f4252d1101fa6c0f18dc383","38c623bba0b8d9663f5efa2582dea81a00bdc1f2dea94ba03fc11bc3d91eaba7"):"You have acquired 761 XP and 37 SP.",
("item",9,273,"a63aea570e195c9e39cd41426df3582f74ad24954787fe382a9b986662936af1","71d3268da2587cf14ddaba9c9e2b19e2a77b8b62abd79be7314c93552d3b7741"):"You have obtained Blue Diamond Necklace Gem.",
("item",9,273,"64751e1e65f264d7195e43dbc7635a49ce6a31eeeb06fb083a4b45a2b3bab551","bfc1fcee8b2b23a7646a1bd10b297989a827c853983da1251d197c890ea4cab5"):"You have obtained Blue Diamond Necklace Gem.",
("shot",9,72,"c155db8fb42113216a0600162121f54f1086e085d919748ebe57ac9efb8b6508","2a59eca74757782527d4319dc25d49f43c2c5693e8bc85baffe0618d8dc84cab"):"Use Antidote.",
("adena",9,169,"7c71ffaad0619fa7fbd6ab33bf61411beac9cf3fd627f19976081969e06cfa39","ae5171246b7c227cf45a1fc282c83785e86ad60070bc5352cf857d57a20950cb"):"You have obtained 168 Adena.",
("adena",9,169,"d5c0709f8ee6be68343e25af40ac992634a234f1a616eddfaeb184242fc7523a","10cb12e1cafbd715e008de57169d8196703f4c7ba4a16d6a2f8fe219c4825094"):"You have obtained 128 Adena.",
("item",9,159,"11863872d0e825145bfb7f87c7a366b0af773d90ee4d85ff43218f6fabf27867","ce6eca139e6578673b2f8736687b9d6ddff7bb1bb82f66cb65c73bdb99d40ebc"):"You have obtained Charcoal.",
("adena",9,170,"f2e489e1b1a40d5d1e3f472b95c69fd4c8465aeb39b6f1cb97d8394438192c9a","0df890cf81ec89859c641905aa186ab7121d1d56d250a89574f372663d7f2aa5"):"You have obtained 178 Adena.",
# 0.63.51 14:13 UTC rows 01–08, complete visually verified foregrounds.
("item",9,159,"2838c3f0199926e47204aac724f585e5262c96c91b783d8b950b785a878ad79e","97eba0a16932e3a631b3105101a7e2bb6f5d0c78ac1a1f939804460bc80def54"):"You have obtained Charcoal.",
("item",9,273,"a256207e92da20eb28c47400888239694254709134782f84bdabb137e2fbc206","ad4d0c0ca9de0758b605fd51bd79b515e8cdbddb0d1d2cbd515791216d788a8a"):"You have obtained Blue Diamond Necklace Gem.",
("item",9,273,"295b5987ad987706aaa20e0915cfe1838703795c93dd7fa0f7884d01fc6021b8","a2b77d6233ddc2ba6638a6b0879624b545b01d69515f6e086b42f00b1b2e9693"):"You have obtained Blue Diamond Necklace Gem.",
("shot",9,129,"dbadc44f4cc9afb342efae2b40ff16371408b720db51b7553b53e44421a3f149","46194d0c3524de7833bca44542ed9c5cd28a4232b74ea61e3ef366a707616246"):"Use Soulshot: D Grade.",
("adena",9,169,"8fdbf60a233d47a1cc7292a38f84a03281c90f5d06870e6123242a62b88e2257","2f8f0c8084668bc231cdbc35c881113a5e4eb8f3e55639944c8b5a4c08ca2554"):"You have obtained 181 Adena.",
("adena",9,169,"6dfdf5113bd29bba1cbea3e8de825b3da248a94f851bbdd148848ef2d9ab7907","8869d7131cf6b028600c21346ec8f864ca4184a33c04226713e463698a308e52"):"You have obtained 148 Adena.",
("adena",9,170,"23827e1a60533e2360ff33ff665f0d26026aa9b1919580c8d408a3a706fdf242","e786fccf3cc936c4cadfb0e632b595e7ffe209ef6e9eb5e23b636a7aa8d6d410"):"You have obtained 219 Adena.",
("item",9,273,"e182deee7e5b357509dd36265a272a71384f38dd914f5275043a897b3b2ed0bb","a2b77d6233ddc2ba6638a6b0879624b545b01d69515f6e086b42f00b1b2e9693"):"You have obtained Blue Diamond Necklace Gem.",
# 0.63.52 07:48 UTC: ten distinct complete visually verified foregrounds.
("xp",12,208,"2543ee50cdaa5c871f236cca5423396dffcd4189b85098af29c380c320090c12","6fa48e219583adbe4fa70a27090d2cbebd2bd50511d06a56dfb312f71bb860cf"):"You have acquired 692 XP and 33 SP.",
("xp",12,208,"f97efad6dd33b0b0381102248438d9bc0a6583d6a01d52716a83f3fbf50698a8","f8f9f5d43a21be18984a51c2cc39bbf24e5b7324d463ede898121594cda6a0af"):"You have acquired 692 XP and 33 SP.",
("shot",9,129,"329a3cc39a8d787857ba42dd1959cc8b473b59bef74a18fb3fd68ac2ef51aa1e","c74d4ec145243f6a9e400bd0bf7bfb97faff247d52c199379361f848626fea84"):"Use Soulshot: D Grade.",
("shot",9,129,"5221000b1292274d151f368beb776323d8f55a4fd8e41aa01d2967bfb6a489e4","9ed7526809f5bf61de5346daa7b602390d51e0fac3df20e72788d882e9a4adb9"):"Use Soulshot: D Grade.",
("shot",9,129,"616b7eee53e11b61852375d69edb6800bd28aaeee6e8bf6d2c1f2aee82fcb063","13f4bbc63fae552a8f989c7d72b121a2ef37a5814fdaa2ab02eec4ee76cd8d49"):"Use Soulshot: D Grade.",
("shot",9,129,"8350a29bae164b56998262a98cd9b6e693039c0d9b2a6b7dc58524f597522c05","e0f1c6ce8d5924fc82b620cd5d3ccc1e5902b09239d5448ca6710c12221eb50b"):"Use Soulshot: D Grade.",
("shot",9,129,"91cfe16a30f5783f413605e17f3136e69825995713a2f9814f908f3873d94d9e","0ce22f59a11ed3ae57d57b16ae2777da585f15082e555bc9daf17efacc6a9781"):"Use Soulshot: D Grade.",
("item",9,273,"0212596078cc7d2308630d9db8865dff0825d7f10e57e18956a6ff83a452822b","2b6b8371b7067b79c906b8eeba63a0a7b29de9dcd53d93069523d2b704632b20"):"You have obtained Blue Diamond Necklace Gem.",
("item",9,273,"2479065593fbfa5021bac4d6ac944a026bf0a73527e7d6b86d5ee96714170001","a2b77d6233ddc2ba6638a6b0879624b545b01d69515f6e086b42f00b1b2e9693"):"You have obtained Blue Diamond Necklace Gem.",
("item",9,149,"26e0ee42fddcc523249d0ea4086ed4bc9aea934264569b06d1a31f60e60f30d5","53fcb69e0ccf5f5db571174dfdf627383e0307ed7e57f2a3ce0c3b7f14737f30"):"You have obtained Thread.",
# 0.63.56 final 13:40 UTC: individually visually reviewed native rows.
("xp",12,218,"115ab72bd49fb15f6101e52f8bc47879d7be9549fb4dbb5e81a14739275aaa27","e0232adbe4639d23829ee136cb26d74af272b937153e43223cbea3643542b7a1"):"You have acquired 1622 XP and 82 SP.",
("xp",12,218,"def9853be2a89cb5b7fc2daf6712c530132b59c257348627f9eb758c5c60c666","e0232adbe4639d23829ee136cb26d74af272b937153e43223cbea3643542b7a1"):"You have acquired 1622 XP and 82 SP.",
("xp",12,218,"916d414d456b540065ead060d77a12643508220f83fca0cb5715e53ea6b3aa45","f7c61898c24df1998690275dcf4428262725798dbc2f8f5b5c25b9b1401276fc"):"You have acquired 1622 XP and 82 SP.",
("xp",12,218,"3cc35cb98283f0f1b8f070d6df8dbaafa1daad16e0fa2ff402c9aec8bc8ba0a1","e0232adbe4639d23829ee136cb26d74af272b937153e43223cbea3643542b7a1"):"You have acquired 1622 XP and 82 SP.",
("xp",12,218,"49761ff20547414bca49c51795398b70dc921c2be834c48b4b6194db6f34e9eb","e0232adbe4639d23829ee136cb26d74af272b937153e43223cbea3643542b7a1"):"You have acquired 1622 XP and 82 SP.",
("adena",9,170,"797f2e29dbd7af1ed3e6b43934e861590008afc293f7259ab1feb6f24a02ddd5","0f489afa7171a801bbee5ff04caf0f966565e642d0b45872d321d9337f400ba6"):"You have obtained 387 Adena.",
("adena",12,211,"acffea100454a3a27d2c1c1c478b3c55861790f42e8c97cbd0c62dd5c95a3ed4","b42f2baeb177cec638ecfc4c54a69f2f5cb11f5d7e434a2afc9a07af9af3e613"):"You have earned Bloody Axe Insignia.",
("adena",12,211,"36026e1f97cb14086da0133ed40b5f8013c75f8bee2b21b022aa36c163f71e4a","2e0af693506d0f81fcb0f2e9a1abcee58851e9781162588c54538ac151b4af35"):"You have earned Bloody Axe Insignia.",
("adena",12,211,"b2424092315d7b0e2323f441c21f10a7988d5104259d28b59834176d000b900f","b876da9c9dcaef94bd800df71bf3215eac6593da38d7de75e8e1c9f6c3f9c0a1"):"You have earned Bloody Axe Insignia.",
("shot",9,129,"94d68027e8f8e80258ec087688cb396fc58b5392b754a749a5179168b0924f74","ba90503747da79c2f31baade4eaab8a688345be9c170b67ac997eb7dcb4dc339"):"Use Soulshot: D Grade.",
("shot",9,129,"c41d8a6849ee816d270dc1694c5f4c545f6bc93e86bfff439450a93879535074","8a3fb3f576db07c5be3a6d78809a65f986e79c3adaf008c6db52d3870876f4fb"):"Use Soulshot: D Grade.",
("shot",9,129,"cf63ce57ae1e2f2e721da76660e9e6ad51ac7d7d0cd2c51e061c3475af45c310","011281069e001d2df57c8541e245e4021a9d5e256dea5bf98fda6fd018e8f68d"):"Use Soulshot: D Grade.",
("shot",9,129,"98b574426b36c828f57f07733e44fee3cfef1f5a782d71bd5088a624ee3383d7","011281069e001d2df57c8541e245e4021a9d5e256dea5bf98fda6fd018e8f68d"):"Use Soulshot: D Grade.",
# 0.63.58 07:28 UTC bundle rows 01–05: visually reviewed complete masks.
("adena",12,211,"abf759c93160ea91253b748d2c2a90952f798c3a22e35f0b892ca892c8af246c","984c0ba3e0b38103ecc82819003e6eb57df481748f3cdac8f1570f2ec37951a1"):"You have earned Bloody Axe Insignia.",
("adena",12,211,"0fb83c080b88cd5bb7642e9c2df1badf8cb5dc67aa601a6c7e7ac98890f1d033","26ba279d439a95bd12db971b09f77b9f1b494acb7351033face40d2026eda123"):"You have earned Bloody Axe Insignia.",
("adena",12,211,"eb91e2b21d1d47ea1560bc6dcf0afae53a0c127903c18ccd03e530ba3d852557","0cbe69ff00e756f647d1d2d9271f0b96b79dadc16bc0c72000acb2bb63ed2f0a"):"You have earned Bloody Axe Insignia.",
("adena",12,211,"0275df869449ae87cc97ecabb1eb5e137a759ba5142b8e7a05c486c350379037","64a0fab410b41a8395ba0924a1c422f8f65081fca535ed95c338a896da402194"):"You have earned Bloody Axe Insignia.",
("item",9,151,"7d06a0669f347b8050829af16d922eb1097a54d7d6c055ec482f484b2b9e1a42","f263217dfbcc825c93fced9ea20f4b586663442660fdf13824b742236e959d8d"):"You have obtained Varnish.",
# 0.63.58 10:53 UTC, raw images visually reviewed; rows 07/08 reserved.
("item",9,157,"b4e39215da3d0335bb9736e31e37938834d7857d190dc5ef1efd398ec83690c4","8774d3fc58e143416c1fc307ac517d6871c5e30037b7ae2dfcfb5a375c832537"):"You have obtained Iron Ore.", # row 1
("adena",12,211,"605cddb5dd8e45fd18b8b1b1fd401bca0f5145d6eb9b5b61effb756c04204a90","fb064767b538850c6ea4aed5916f5a3c9a4fdc446366a15f4f3122a001d359d0"):"You have earned Bloody Axe Insignia.", # row 2
("item",9,151,"ee752291cda673d760d9c0f7e6ed74a42b1f30992460d45086996ed8d00c875f","f64dad2a447cc7e9a4934efebba52230abc51f36cbaaf40031a060560ae5573e"):"You have obtained Varnish.", # row 3
("adena",12,211,"5022296d148159800ee62224fe27092ff88c68c9b9037d1ca1765f7429786061","ca17f3ddd980f88bb3eef6de7f6b65c897ebc60ff8bc9b93cb012ecf4c2bfd7a"):"You have earned Bloody Axe Insignia.", # row 4
("adena",9,169,"3ad91f7d0112301345e96d9aa255978efec800f5edeac0899145758530f85ec8","7a5b4eaee99a57ac24300fee9716ba23b7663d90d08ba1185ba631a21c851747"):"You have obtained 228 Adena.", # row 5
("adena",12,211,"e1ac82592eeafc3727e8874596139a83106ac7092be22bd133e43e94460d0588","f8ac3ea77d2229f173053876bad02600e70303e452b5cc3809d8cd0a125f2372"):"You have earned Bloody Axe Insignia.", # row 6
# 0.63.58 11:49 bundle: visually checked rows 01, 05, 18.
("adena",9,160,"f2df9d9ee38a435d12d59d13f67c957a71df2a9a4e1ce4599af8222a066e3ec2","fdefb683f64f8b2ef9b28c4e7ff5f68fc9e00cd7aabb39598bafc360c4a1423c"):"You have earned 358 Adena.",
("adena",9,169,"0e3cb68d4ebf88e3e3ca647cd1bad186cb65d21cdeb355b1225f8f875a7b858d","7efd7c9d468144b17e88cfab421d0615cd3ce9a56112b791c8c7b3110b4dbbf4"):"You have obtained 468 Adena.",
("adena",12,211,"7aa148ff720f3b2a266245f360f75de70545a22f2e3c52513c848874f64f168c","33f6665194fe38fa839fc8ff6603b36f542027968519f47640950d858f758843"):"You have earned Bloody Axe Insignia.",
}
# Exact complete Blessed descender pairs from edge-touching 16px rows only.
BLESSED_EDGE_PAIRS=frozenset((k[3],k[4]) for k in PAIRS if k[:3]==('shot',12,190) and k[3] in {
    "f244a0828629c749de620792a1fe19e0fe6e9abacb1d6a1db7f17cc022f5aa54",
    "bc99ced9cfcfd928b1b01b35b2736ac700d8717760408c218cc3a19729f13c5d",
    "9e38953e0bfa4402778115f4245ee681ce45a3d1a1edc8693fa12b3c21e205df",
    "c4a1e59666d0599f84a672fb3aeb69830dabb2d6c479171f5a8954ea3f0b72f2",
    "3f0ae24213cde0bf6b9bdacdb0ae43cc4648dccd0d21929b3c7ff5e4cb664457",
    "8c061664b3bf27eb3fdfcedec05f4d55fa7c47d30768039ca8de09dd69a0b46d",
    "54681dffaf6c2d583989cae1c175a60000d0b7b993a13d52d7b2e2cfe8b9341a",
})
GEOMETRY=frozenset(key[:3] for key in PAIRS)
LOW_WITNESSES=frozenset(key[:4] for key in PAIRS)

def recognise(row,kind,*,_mask_for=None):
    if kind not in ('xp','adena','shot','item') or getattr(row,'ndim',None)!=3 or row.shape[2]!=3:
        return None
    if not 14<=row.shape[0]<=40 or not 30<=row.shape[1]<=2048:return None
    bounds=None;pair=[];shot_boundary=False;blessed_boundary=False;short_xp_boundary=False;insignia_boundary=False;cropped_xp_boundary=False
    for t in ((235,245) if kind=='xp' else (180,195) if kind=='adena' else (230,250)):
        if kind=='item':
            r,g,b=row.transpose(2,0,1)
            mask=(g>=t)&(r<90)&(b<90) if _mask_for is None else _mask_for(t)
        else:mask=colour_mask(row,kind,t) if _mask_for is None else _mask_for(t)
        if mask[0].any() or mask[:,0].any() or mask[:,-1].any():return None
        current=ink_bounds(mask)
        if current is None:return None
        top,bottom,left,right=current
        if bounds is not None and current!=bounds:return None
        bounds=current
        h,w=bottom-top,right-left
        if (kind,h,w) not in GEOMETRY:return None
        # Only verified descender/parenthesis edge geometry may touch the bottom.
        if bottom==row.shape[0]:
            edge=np.flatnonzero(mask[-1]).tolist()
            xp_edge=kind=='xp' and row.shape[0] in (16,17) and edge==[left+74]
            short_xp_edge=(kind,h,w)==('xp',12,208) and row.shape[0]==14 and edge==[left+74]
            if short_xp_edge:short_xp_boundary=True
            cropped_xp_edge=(kind,h,w)==('xp',11,206) and row.shape[0]==14 and edge==[left+74]
            if cropped_xp_edge:cropped_xp_boundary=True
            arrow_edge=(kind,h,w)==('adena',12,215) and row.shape[0]==17 and edge==[left+200,left+209]
            fang_edge=(kind,h,w)==('adena',12,193) and row.shape[0]==16 and edge==[left+186,left+187,left+188]
            necklace_edge=(kind,h,w)==('item',12,259) and row.shape[0]==16 and edge==[left+193,left+194]
            shot_edge=(kind,h,w)==('shot',12,139) and row.shape[0]==16 and edge==[left+32]
            blessed_edge=(kind,h,w)==('shot',12,190) and row.shape[0]==16 and edge==[left+79]
            insignia_edge=(kind,h,w)==('adena',12,211) and row.shape[0] in (16,17) and edge in ([left+132,left+187,left+188,left+189],[left+131,left+132,left+187,left+188,left+189],[left+187,left+188,left+189])
            if insignia_edge:insignia_boundary=True
            if not (xp_edge or short_xp_edge or cropped_xp_edge or arrow_edge or fang_edge or necklace_edge or shot_edge or blessed_edge or insignia_edge):return None
            if blessed_edge:blessed_boundary=True
            if shot_edge:shot_boundary=True
        pair.append(hashlib.sha256(np.packbits(mask[top:bottom,left:right]).tobytes()).hexdigest())
        # A paired witness cannot match if its first exact digest is absent.
        # On a possible match, preserve every high-mask and edge guard.
        if len(pair)==1 and (kind,h,w,pair[0]) not in LOW_WITNESSES:return None
    if short_xp_boundary and tuple(pair)!=("2543ee50cdaa5c871f236cca5423396dffcd4189b85098af29c380c320090c12","6fa48e219583adbe4fa70a27090d2cbebd2bd50511d06a56dfb312f71bb860cf"):return None
    if shot_boundary and tuple(pair)!=("2f15b65ca82b7814da4ae860022faf7daba2c9e1c796009e82a9bc1da4acc814","5b214d0be6403504acdabbf821d49f8cce940e3b13cf7ef03482e9b54d29a85e"):return None
    if blessed_boundary and tuple(pair) not in BLESSED_EDGE_PAIRS:return None
    if cropped_xp_boundary and tuple(pair)!=("0a70cea7d5d7a710defa4e16d15395a620d7078537539fb711dc95de22db777b","8d4e03bd1c9d7ad491f4e0ca4c0a8160cddc615ac4ace55d1e038681233b355c"):return None
    if (kind,h,w)==('xp',11,206) and not cropped_xp_boundary:return None
    result=PAIRS.get((kind,h,w,*pair))
    if insignia_boundary and result!='You have earned Bloody Axe Insignia.':return None
    if insignia_boundary and row.shape[0]==16 and tuple(pair) not in {
        ("202f33eb095b6e058d3e5846bcd1a57e88ff9daa6d45b2af0af4e47b2f8def1b","79edfe9f3e173d125b40d392e5bc43a1dd36f55b66a0dcd90b34403ffd1b246a"),
        ("efaa8dbc1e41a2a5db0ee8e7460077c03b06847171d66bfc74455490f3e6d85e","a61d7c0b215b1f2c637eedf64925c68a690954460c4f2e905babd3e390276c58"),
    }:return None
    return result
