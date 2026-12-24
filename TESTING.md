# Verification on Windows 11 x64

## Local checks

- Python 3.12.16. All 67 pytest checks passed. Coverage includes unsafe extensions, mismatched content, Defender scan failure, PIN setup, unlock throttling and redacted API responses. Includes routing, URL restrictions, mixed DNS results, redirect blocking, Host and Origin checks, format selection, Unicode filenames, error handling, HTML, gallery and LinkedIn parsing, cookie isolation, deletion and settings validation. The installed Starlette version warns that its httpx test transport is deprecated.
- TypeScript and the production Vite build passed.
- The default queue reached five simultaneous downloads of the MDN flower sample. A separate test temporarily reduced the minimum size from 8 MiB to 1 MiB for this small sample. All four range requests returned HTTP 206. All six files matched byte for byte, and ffprobe confirmed 540p video and audio. This checks concurrency and integrity, without assuming a fixed speed gain.
- Live transfer test passed with a single worker and a 160 KiB/s limit. Paused with 131072 bytes saved, cancelled the queued item, restarted the app lifespan using the same SQLite file, resumed the partial file and retried the cancelled job. Both completed and were probed.
- setup.bat succeeded in a fresh copy with no project tools, venv or node_modules. start.bat launched the app on 127.0.0.1:18761, and the root and engine health returned HTTP 200. The update endpoint returned HTTP 200 on the test copy. The host was an existing Windows 11 installation with caches and development tools, not a factory-clean VM.
- Actual engine versions in the installation were yt-dlp 2026.12.12, yt-dlp-ejs 0.9.0, gallery-dl 1.32.23, Deno 2.9.10, FFmpeg and ffprobe 9.1, Playwright 1.66.1.

## Browser checks

The light-only workspace passed live Chromium runs at 1440 and 390 pixels, including a pasted URL, thumbnail loading, Enter and button submission, SSE completion, a duplicate warning, settings save, history filtering and blocked-local-address feedback. Layout checks at 1440, 1215, 1024, 768, 390 and 320 pixels verify that the toolbar stays centered near the top and the panels line up below it across Downloads, Queue and History. The launcher was verified on the normal local address, separate from the automated browser profile.

The browser tests configure a random PIN in a disposable profile. They check that a single PIN unlock persists across Downloads, Queue and History, that the toolbar eye locks all views together and that refreshing each view preserves an active unlock while a manual lock survives refresh. The custom control checks cover keyboard selection and focus return in quality menus, touch opening, audio mode changes, number steppers, thumbnail toggling, clearing history search, and the settings layout at 320 pixels. The optional Instagram check uses the public carousel below to exercise touch selection, the partial selection indicator, ZIP switching, keyboard select-all and disabling download when nothing is selected. Set `TEST_CAROUSEL=1` when running `tests/browser.py` to include it.

The Windows folder picker passed selection and cancellation checks, including a folder name with Punjabi characters. The quick picker saved a folder across refresh. The browser test also entered a separate writable path in Files and naming, reloaded the page and verified the downloaded file in that folder.

The README screenshots use a disposable profile with the MDN flower clip and the YouTube sample below. The folder field shows an example path. The conversion run saved a three-second 360p MP4 copy from the 540p flower clip. The History captures show a favorite, file details and the locked view after conversion.

Set `TEST_SCREENSHOT=1` to capture a workspace example in `.testbrowser/workspace.png`. Check that paths and visible history are safe to share before publishing any screenshot. Live tests depend on network access.

## Web companion

Build with `npm run build:web`, then run `.venv\Scripts\python tests\companion.py` to check the compiled site on loopback. Pass `--production` to test the public URL. The test checks six guide images, desktop and phone layouts, app shortcuts, duplicate removal, drag and drop, and blocked file types. It verifies that preparing a draft makes no API calls. The Windows browser suite checks that the three shortcuts open the requested local views.

## Live media

| Input | Observed result |
| --- | --- |
| [YouTube](https://www.youtube.com/watch?v=nhgm68gn8vI) | 1080p compatible MP4, 1920 × 1080 H.264 and AAC. Best download MKV, 1920 × 1080 H.264 and Opus. |
| [YouTube Short](https://www.youtube.com/shorts/YJRO0QM2Md8) | 1080 × 1918 AV1 and Opus in WebM. |
| [Me at the zoo](https://www.youtube.com/watch?v=jNQXAC9IVRw) | Desktop and phone-width browser downloads, 320 × 240 WebM with Opus. Also saved a trimmed H.264/AAC MP4, WebP thumbnail and MP3 audio. |
| [Instagram Reel](https://www.instagram.com/reel/CDUMkliABpa/) | 720 × 1280 H.264 and AAC. |
| [Instagram carousel](https://www.instagram.com/p/BQ0eAlwhDrw/) | gallery-dl returned 401 without a session. Public yt-dlp inspection exposed three video slides. Downloaded the first slide and verified a two-slide ZIP. First file was 640 × 640 H.264. None of the source formats reported an audio track. |
| [Direct MP4](https://interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.mp4) | 960 × 540 H.264 and AAC. |
| [Apple HLS page](https://developer.apple.com/streaming/examples/advanced-stream-ts.html) | Page and standalone manifest both downloaded at 480 × 270 H.264 with AC-3. |
| [LinkedIn](https://www.linkedin.com/posts/the-mathworks_2_what-is-mathworks-cloud-center-activity-7151241570371948544-4Gu7) | Inspected video and image links and saved both text formats. Video and document downloads were not verified on this site. |

Every listed completed video went through ffprobe, including the video files inside the archive. These tests cover the specific links above. The unavailable YouTube sample BaW_jenozKc was replaced with the working public inputs listed here.

## Limits of this run

No personal or authenticated sessions were used. Instagram authenticated galleries, photos, stories, highlights and avatar downloads, LinkedIn document rendering, real playlist batches, subtitle downloads, other platform extractors and Windows file associations remain unverified. Chromium was exercised on a public Apple page. No end-to-end result is claimed for a JS-only source. Networks, location, account access, content availability and engine versions can change these results.
