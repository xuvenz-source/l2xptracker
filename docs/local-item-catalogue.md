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

## Optional GitHub-hosted experimental asset pack

The public application repository now has a separate item-icons workflow on the development branch. Its pull-request probe reads robots.txt and one listing page only, never downloads artwork or publishes anything. The manual compiler/publisher requires explicit confirmation that both automated collection and public redistribution are permitted. No public asset release is authorized merely by testing the application.

After the workflow is available on the default branch (GitHub's manual dispatch requirement) and on experimental, select experimental in the Actions UI and run Item icon catalogue with the permission confirmation. It produces a standalone C1 ZIP and SHA-256 sidecar, verifies every PNG against its content hash and publishes a separate item-icons-c1-<run-id> prerelease, not a v-numbered application update. It does not change the latest stable release. Extract the ZIP into %LOCALAPPDATA%\\L2LegacyTracker\\item-icons, not into a versioned application folder; no automatic installation is implemented. Do not run if source permission cannot be established. No actual artwork has been committed or published as part of this change.

### Initial experimental run

The repository owner requested public experimental publication and stated that they believe artwork permission exists. This is not independent verification of a licence. The successful live listing probe reconciled all 50 first-page entries and robots.txt permitted the tested icon path. The one-time request at .github/item-icon-requests/c1-initial.json triggers compilation on the development branch without merging application changes. Every fetch still checks robots.txt, obeys pacing and fails on blocked responses. Only a validated complete archive can progress to the standalone release job. Subsequent ordinary development commits do not trigger bulk collection.

### In-app pack installation

0.63.60 adds Install icon pack… in Target History. Download the separate ZIP and its adjacent .sha256 sidecar with original filenames, then select the ZIP. The worker checks the checksum, bounded member sizes, strict JSON and every PNG content hash; it never extracts arbitrary archive paths. A fresh local pack directory is staged and the active catalogue pointer is replaced atomically. Existing manual assignments take precedence and prior packs remain on disk. No network request occurs in the installer. Windows visual interaction and the actual full source pack remain to be validated.

First public compilation run 48574017398 stopped on listing page 52 after 2,505 mapped records across 51 pages; no release was created. Diagnose the source structure at pages 51–52 before another bulk run.

### Source artwork availability

Second full attempt 48575942916 reconciled all 85 pages: 4,221 mapped records, five unparsed item rows, 815 unique icon URLs. It stopped after more than 300 PNG retrievals at an HTTP 404. The importer now records explicit 404/410 artwork responses in provenance with a null file and excludes every normalized name with an unavailable candidate. Other HTTP errors, invalid PNGs, denied requests and transport failures still abort. Reports distinguish unavailable URLs, item records and names; never describe this pack as fully covering every item if source rows or files are absent. The publisher validates the actual ZIP using the same application installer and caches verified PNG downloads between explicitly requested runs. No artwork is downloaded during gameplay.

### Published C1 experimental asset pack

Third run 48580006339 succeeded and published https://github.com/xuvenz-source/l2xptracker/releases/tag/item-icons-c1-48580006339 . The same installer used by the application successfully verified the archive. Counts: 85 pages, 4,226 declared rows, 4,221 parsed item records, 3,937 unambiguous names, 85 conflicting names, five unparsed rows, one unavailable icon URL/record/name, 809 distinct PNG contents from 815 referenced URLs. These are different denominators; do not treat unique names as unique database records. Use the ZIP and adjacent checksum with 0.63.60's installer. The currently published app build remains 0.63.59. Source attribution is retained; the owner requested experimental public publication on their understanding of permissions, not an independent licence determination.
