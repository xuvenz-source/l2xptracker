# 0.63.58 retained foreground character expansion

The 07:28 evidence already retained in test_06358_0728_rewards.py
contains two reconstructed, manually labelled foreground pairs. This
staged research adds 21 green name/context intervals and 29 yellow character
intervals. These are observations, not necessarily novel shapes.
Green gains its first separately staged same-capture name corpus here;
the existing independent green reader remains unchanged. Yellow keeps
its existing temporal corpus and adds the explicit reviewed intervals.

Only common outer bounds are admitted. Internal blank columns within
one character are retained; the damaged Ax group is excluded because
its high mask loses the right outer column. Nine-row glyphs are padded
only to the calibrated 12-row chat baseline. Existing conflicting
labels remain a veto. No inference from OCR text or automatic splitting.

Tests reconstruct every interval from the retained fixture, verify
index isolation and compare word results without accepting incorrect
text. The green 'v' also loses an upper-threshold outer edge and stays excluded.
The joined green 'bt' is recorded as one indivisible group. The extraction
regression accounts for all foreground columns, with only those two
explicit exclusions. Two upper-threshold e masks from the initial staged
commit were corrected against the original bytes after the CI mismatch.
The source rows were already used for whole-row witnesses, so
results are in-sample and must not be reported as held-out improvement.
No live reader or existing recognition authority is changed.
