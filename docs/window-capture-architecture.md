# Window capture evolution — 0.63.62 development

## Phase 1: isolated read-only prototype

Microsoft Windows Graphics Capture supports selecting a window by HWND (Windows 10 1903+ for CreateForWindow). Reference:
https://learn.microsoft.com/en-us/windows/win32/api/windows.graphics.capture.interop/nf-windows-graphics-capture-interop-igraphicscaptureiteminterop-createforwindow

The candidate Python adapter is windows-capture 2.0.1, optional Windows x64 dependency, not in production or portable requirements. PyPI wheel SHA-256: 209c2318e2168802b9afd1005e99499639e8835e71a1e188a3ddc77c7ccc3f04. No publishing provenance on PyPI; a hash pins identity, not trust. The upstream main wrapper exposes window_hwnd, cursor_capture, event callbacks, start_free_threaded, timespan, frame_buffer and capture control. Exact installed wheel API and native dependencies still require review and Windows smoke validation; no guarantee of compatibility based on main source alone.
https://pypi.org/project/windows-capture/2.0.1/
https://github.com/NiiightmareXD/windows-capture/blob/main/windows-capture-python/windows_capture/__init__.py

The adapter binds the existing explicit target HWND/PID/class and calibrated client size; DWM extended bounds supply candidate frame-to-client offsets. Accept only matching uint8 BGRA dimensions; copy requested client-local RGB crops together into one bounded latest-frame batch. Never resize, guess a border, silently switch to another capture target, or use desktop pixels as a hidden fallback. Cursor capture disabled; OS capture indicator and protections retained. Duplicate/non-increasing native timestamps, stale callback receipt, invalid geometry, minimised/closed windows and any wholly black requested crop are not passed on as fresh data. Callback-receipt freshness is not proof of source age or game rendering; late delivery, frame freezes, HDR, exact alignment and change-only delivery require separate tests. Latest-frame replacement can lose intermediate content and is not an event queue.

No access to game process memory, injected code, renderer hooks, file changes, input synthesis, packets or restriction bypass. Follow the applicable game/server policy. This is not live tracking, and nothing imports the backend from tracker.py. No change to the published release.

## Developer smoke probe

Use a separate Windows x64 Python environment. Review the native wheel/source and dependency chain before installing the optional requirements. Normal installation remains unchanged.

    python -m pip download --only-binary=:all: --no-deps --require-hashes -r requirements-window-capture.txt -d wheel-audit
    python audit_window_capture_wheel.py wheel-audit/windows_capture-2.0.1-cp39-abi3-win_amd64.whl --output window-capture-wheel-audit.json

Do not install or execute the native dependency until its exact wheel, transitive dependencies and license have been reviewed. After that review, in an isolated Windows environment with those reviewed dependencies installed, the developer probe is:

    python probe_window_capture.py --region LEFT TOP WIDTH HEIGHT --seconds 30

Replace the four uppercase placeholders with a real calibrated client-local rectangle containing continuously changing visible content. During the countdown focus only the intended game window. Keep it visible briefly, then cover it with another application without minimising it. Output is counts only, not screenshots, titles or text. Positive changing background batches are preliminary evidence of capture; they do not establish glyph parity or complete tracking. Try a benign test window before the game. Do not use against protected content. A minimized client or blocked/black capture must remain unavailable. No forced restore. DPI awareness is set before window queries in the isolated process; production executable DPI configuration still needs verification.

## Integration gates

1. Review pinned native dependency, packaging, and native stop/join behaviour (including errors and device loss).
2. Verify precise client geometry and RGB parity against MSS on stationary UI, multiple DPIs, monitors, HDR and windowed/borderless modes. Reject mismatched or uncertain geometry.
3. Measure freshness, dropped intermediate frames, capture/copy cost and CPU/GPU/working set. Native timestamps need explicit monotonic-clock validation and baseline resets; callback receipt is not source time.
4. Add a user-facing opt-in capture test/preview and fixed privacy-safe diagnostics; keep Desktop capture the default.
5. Integrate a single shared capture source for chat, then vitals and target regions. Respect manual/focus pause; rebind/resize/source changes require a fresh baseline. Distinguish unavailable from unchanged without replaying stale rewards. Never silently switch sources.
6. Verify independent gameplay counts with covered and visible game windows, restoration after minimisation, shutdown/updater lifecycle, and fallback. Only then consider enabling the experimental backend in a portable release.

Eight mocked/synthetic tests cover geometry, colour conversion, identity, crop bounds, latest buffer, stop, minimisation/restore, invalid frame and revalidation. They do not exercise the native WGC implementation. Production packaging remains unchanged.

## Phase 1B: continuity and visible pixel parity

Precompute fixed region slices once per session. Each accepted batch includes a continuity generation; geometry invalidation, black regions, malformed frames, regressing timestamps and expired or interrupted callback delivery create a new generation. Identical source timestamps never refresh a batch. A callback receipt gap greater than 0.5s forces a new baseline even if no reader polled during the gap. Source status failure closes the buffer; a failed native stop retains the control for explicit retry. The conservative all-black veto can reject a legitimate dark crop; it is not a general protected-content detector. Native timespan ordering is used without assuming clock-unit equivalence; Microsoft documents SystemRelativeTime as compositor QPC time, but the exact wheel conversion still requires verification.

Add `--compare-visible` to the developer smoke probe to opt into desktop parity. It samples the desktop only when the bound game is focused, fully visible and the region passes the conservative occlusion check. Distinct WGC batches must bracket the read by callback receipt time, share a generation, fit within 250ms and have identical pixels to each other. Changed WGC crops, missing brackets and visibility changes are excluded, not mismatches. Report only compared pixel totals, count of different pixels and channel delta aggregates. No frames saved, no desktop fallback. The comparison is not simultaneous compositor timestamp validation; static delivery may produce too few brackets, and even matching samples do not prove all game pixels are correctly aligned. Compare stationary UI under multiple DPI settings before allowing the live glyph engine to use these frames.

Six additional synthetic tests cover parity, black-region rejection, native status/stop errors, and gap/expiry/timestamp continuity. All native capture and installer gates remain open. No production tracking integration or dependency change.

## Phase 2A: in-app capture research panel

Experimental Settings / Capture & tracking includes a Background window capture — research panel. The optional native module is detected without starting capture; absent component disables the test button. This is a source-checkout feature until native packaging is verified. Component presence does not establish native compatibility. Explicit consent starts a 20-second chat-only trial of the already bound HWND and fixed client-local region. No live events, screenshot storage, setting changes or automatic capture. Latest progress is bounded to one message; worker startup, native stop and sampling stay off Tk. Cancel requests termination, but native start/stop latency is not bounded by the 20-second sampling period. The application heartbeat polls completion. Start, rebind, close and updater restart are guarded while active. Archive backup and artwork installation must be idle when starting. Failed native stop prevents repeat tests until restart; native cleanup still requires actual Windows testing. Results distinguish received foreground/background frames, same-generation changing samples and interrupted/cancelled trials. Unfocused does not prove occlusion; changed pixels do not prove tracking accuracy. No images or private labels exported. The panel currently uses aggregate counts, not the standalone desktop parity comparison, and does not display a live image preview. DPI parity, native wheel review and packaging remain open.

Previous Windows CI run 2204 passed 2,650 tests with two skipped. Eight new tests exercise trial worker, bounded progress, cancellation, failure cleanup, busy guards, dependency absence and completion presentation. Latest CI pending. Existing published 0.63.61 remains unaffected.

## Phase 2B: native dependency gate and owned-window smoke

Dedicated Window capture dependency audit workflow downloads the exact Windows x64 ABI3 wheel with hash enforcement, without installing the binary or resolving dependencies. Static inspection validates member paths and bounded archive size, distribution metadata, wheel tag, native extension presence, and the Python wrapper constructor/frame/control API via AST. It exports metadata, dependency requirements and notice paths only. Matching digest or API is not a security audit. Inspect actual results before selecting/pinning transitive dependencies. No release workflow changes or automatic native execution. Four synthetic tests exercise hash, path, wrapper and metadata gates.

Once dependencies are reviewed and installed in a separate interactive Windows environment, run `python smoke_window_capture.py`. It creates only tool-owned synthetic coloured windows, targets the exact owned HWND, and checks exact RGB samples of a changing client area while visible, covered, changing under cover and restored. The cover is an opaque owned test window; Z-order overlap and unfocused state are checked. It never selects the game or sends inputs to it. No screenshots are written. This is a manual native smoke harness, not yet executed, and it may be inconclusive in noninteractive/remote desktop environments. Native package review, frozen executable test, user display parity and actual Lineage 2 coverage remain blockers. Normal desktop tracker packaging remains unchanged. Previous application CI run 2213 passed; latest tests pending.

## Phase 2C: covered-window evidence and auditable trial results

PyPI release metadata independently confirms the exact candidate Windows x64 wheel name and SHA-256. Direct binary retrieval in the development environment failed; native content has not been inspected. The separate audit workflow has not returned a run result. Added the same static, nonexecuting audit as a dedicated job in the existing Windows workflow, limited to this same-repository experimental PR. It prints metadata and saves a JSON artifact for review; release publication and ordinary build dependency lists are unchanged.

The in-app trial separates focused, background with no detected overlap, background with suspected overlap, uncertain and unavailable observations. Desktop context is sampled before/after each delivered batch; focus changes and continuity generation changes cannot count as changing content in the same cohort. Changes observed without a new frame discard the comparison baseline. A conservative Z-order check may reject transparent overlays or uncertain geometry; no-overlap is not proof of on-screen visibility. Observations are read-time context, not compositor timestamps or proof of opaque occlusion. Actual covered-game tests remain necessary. The explicit Copy results action returns schema-2 aggregate trial counters and fixed error labels only; it does not export pixels, game text, HWND, or titles. This lets testers supply useful capture diagnostics directly. Two new tests cover observation context and transitions, and the existing mapped panel test now exercises the clipboard result. No live game integration or native packaging change.

## Phase 2D: audit regression and bounded native smoke execution

Windows run 2219 (commit a20e349) ran 2,662 tests, with one failure in the synthetic unsafe ZIP path test and two skips. Python's ZIP writer normalizes backslashes on Windows; preserve raw fixture names and inspect ZipInfo.orig_filename before normalized filename. Reject case-insensitive archive collisions and noncanonical path segments. Added an alias regression. The corrected tests have not yet run in Windows CI. PyPI still confirms the candidate's exact metadata, but direct wheel retrieval remains unavailable and no run for the dedicated audit job has been returned by GitHub. Do not treat either as a successful native audit.

After reviewing the exact native wheel and dependencies, use `python run_capture_smoke.py --reviewed-dependency` to execute the owned-window smoke in a separate Python process. The 45-second subprocess timeout contains a native start/stop hang in the test process; it is not a security sandbox. Explicit exit status and four strictly boolean checks must agree for success. Report only fixed outcomes and known check names, never arbitrary stdout/stderr. Ignore Python environment/user site while retaining local harness imports. Four mocked tests cover pass/fail consistency, malformed reports, timeout/crash/start failure and invocation. Native execution is still pending. No runtime or release packaging changes.
