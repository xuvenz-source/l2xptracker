# 0.63.63 experimental candidate

Status: development PR, not published.

## Required checks before merging

- Windows full regression suite and existing evidence replay gates.
- Exact native wheel static audit, dependency closure and isolated synthetic-window probe.
- Full portable candidate build and frozen app/native self-tests.
- Actual ZIP native package capability and MIT notice verification.
- Version availability, prior package checksum and real delta reconstruction.
- Verify experimental-only opt-in, existing desktop defaults and retained archives; no new permanent target or character attribution authority.
- Review live evidence separately: native capture context, missed chat rows, pause/rebind/minimise/restore, shutdown, auxiliary availability, CPU and memory. Passing synthetic CI is not proof of client compatibility.

## Evidence reviewed during consolidation

0.63.62 full diagnostic bundle, created 2026-12-11 09:38:34 UTC: 21 retained OCR rows, 7200 retained resource samples (15754 total), 32 target frames (2196 accepted desktop samples). Target frame size 173x46 is unsupported by the currently reviewed 160x45 exact target presence/track profile. This is not evidence of a native capture failure. No native session report was included. Keep target profile authority unchanged until an explicit reviewed calibration cohort exists.

## Release boundary

No merge, release tag, publication, or stable-channel modification is authorised by this preparation. Review CI artifacts and any failures before requesting publication.

## Tester-facing compatibility review

The previous portable README and Settings tracking descriptions still described native capture as a trial-only or chat-only facility. Updated them to match the actual runtime opt-in: default desktop chat, application-run-only native chat preference, focus-pause restriction, pre-session diagnostic collection for calibrated auxiliary recognition, no desktop chat fallback, no native kill or character attribution, stop before rebinding. This is a copy-only correction; configuration, archive schema, recognition code and release conditions are unchanged. Revalidate the revised candidate via CI before publication.
