# Local item artwork catalogue

This is a personal-use importer, not an asset distribution feature. No game
images or downloaded catalogue data are committed to GitHub. L2Hub states
that rights to the game and its elements belong to NCsoft:
https://l2hub.info/c1/aboutus

## Compile on your own PC

Only proceed if the source's access conditions and applicable permissions
allow the import. The tool checks robots.txt, rejects redirects, and stops
on denied, unavailable or unrecognized responses; do not bypass these.

With Python 3.10+ installed, download compile_item_icons.py from this
development branch and run in PowerShell:

    py -m pip install Pillow
    py compile_item_icons.py --chronicle c1 --confirm-permitted

Default request spacing is two seconds or the source's longer declared
delay. No concurrent requests, automatic retries, or tracking-time downloads.
If interrupted, rerunning reuses verified cached icons, although it reads
the listing pages again. It never activates an unfinished download.

The default destination is:
%LOCALAPPDATA%\L2LegacyTracker\item-icons\catalogue\c1

The compiler records source item URLs, exact observed names, source icon
URLs and SHA-256-addressed PNGs; numeric item IDs are not collected from
detail pages. One icon per unique content, with distinct names retained.
Conflicting artwork for a normalized name is excluded, not guessed.
The report includes skipped rows and ambiguous names; it is not a
guarantee of complete site coverage. The parser is tested with synthetic
HTML fixtures, not live downloaded raw HTML in the development environment.

The activated chronicle is recorded in active-catalogue.json. Existing
manual manifest and PNG assignments remain untouched and take precedence.
0.63.60 development includes the offline fallback loader; 0.63.59 does
not yet read this separate catalogue. Use the history refresh button to
reload the local library after importing on a compatible version.

C1 is the default. Other supported chronicle selectors are lu4, c2, c3,
c4, c5, il, ct1 and gf; their actual page structures are not yet verified.
No name matching is used for OCR acceptance or reward attribution.
