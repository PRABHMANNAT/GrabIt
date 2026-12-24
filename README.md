# GrabIt

A local media downloader for Windows 11. Paste a link or an Instagram username, preview what’s available, and save the files you choose. One link box handles videos, playlists, posts, galleries and documents.

[Download the Windows project](https://github.com/PRABHMANNAT/GrabIt/archive/refs/heads/main.zip) · [Open the web companion](https://grabit-prabhmannat.vercel.app) · [Test results](TESTING.md)

![GrabIt desktop workspace showing a flower video preview, quality controls and a completed download](docs/workspace.png)

*Live Chromium capture with a public MDN flower clip and a test download. The desktop UI uses Manrope, translucent panels, custom keyboard controls and a compact queue.*

## Choose where to start

| Windows app | Web companion |
| --- | --- |
| Inspects links, shows quality choices, downloads, scans and verifies files locally. | Recognizes common link patterns in the browser and prepares a list for the Windows app. |
| Requires 64-bit Windows 11, internet access, a working Microsoft Defender Antivirus installation and free disk space. | Open on the same PC with the Windows app running. Select **Open GrabIt**, review the pasted list, then press Enter on the local page. |

The companion uses a URL fragment for the handoff. It never requests your PIN or cookies. Avoid sharing the handoff URL, which can contain private links. The public site has no download workers or access to your local history.


## Start

1. Extract the project to a writable local folder on 64-bit Windows 11. Keep the folder path short. Run **setup.bat** with an internet connection. Allow several GB for tools, temporary downloads and conversions.
2. Run **start.bat**. It starts FastAPI and opens [the local app](http://127.0.0.1:18761). Leave the console open. Press Ctrl+C there to stop the server. Running the launcher twice reopens the same app.
3. Paste a public link. The preview opens automatically. Select a quality, then choose **Download**. With one preview and an empty link field, Enter starts the download. For keyboard entry use Shift+Enter between links and Enter to inspect.

This is a standalone repository. It uses its own port, virtual environment, built frontend, settings, history and session files. It does not install a service or expose a LAN listener. Phone-width support is a responsive layout on the same PC.

The toolbar switches between Downloads, Queue and History. The link field expands for multiple lines. Click the folder name below the paste box to choose a download location in Windows. Selecting a folder saves it for future downloads and conversions. Cancel leaves the current location unchanged. Existing files and queued jobs keep their original locations. The filename template can still create subfolders inside the chosen folder.

Select the quality and sliders button beside the folder to expand settings in place. Under **Files and naming**, use **Browse** or type a local path and choose **Save settings**. For files directly in the chosen folder use a template such as `{title} [{id}] {quality}`. **Files and naming**, **Site sessions** and **Engine health** open independently.

## Hide details

Select the eye in the toolbar. On a new installation, set your own 5–12 digit PIN. Once configured, the app hides titles and thumbnails by default, and hides job URLs, paths and file actions in locked views. Use the toolbar eye to enter your PIN once for Downloads, Queue and History. You can switch between all three views without entering it again. Click the eye in any view to lock all three immediately. Refreshing the same tab keeps your current view and lock state for the remainder of the five-minute session. The server checks the temporary token on refresh. The PIN is never stored in the browser. Switching away from the tab or reaching the timeout locks the app. Five incorrect attempts trigger a one-minute delay.

The PIN verifier uses a random salt and PBKDF2-HMAC-SHA256. This feature provides screen privacy. Anyone with access to your Windows account can still read files and local data. Use Windows account security and disk encryption for stronger protection.

## Convert a download

Choose **Container** in the preview to set a video format before downloading. **Download as** switches to audio extraction when an audio stream is available. Use **More options** for trimming, removing audio, or stripping source tags and chapters. Set a custom name under **File name** without the extension.

Already saved a file? In **History**, select **Convert** (the two arrows on narrow screens), choose an output and select **Convert copy**. The app reads the existing file on disk and queues a separate copy in the current download folder. The source must still be in its recorded location. The converter accepts completed app downloads only. **Re-download** inspects the website again.

| Output | Available choices |
| --- | --- |
| Video | MP4 and MOV use H.264 and AAC. WebM uses VP9 and Opus. MKV copies the main streams when no trimming or resizing is needed. |
| Audio | Original codec, MP3, M4A, Opus, PCM WAV or FLAC. Choose a target bitrate for MP3, M4A and Opus. |
| Still images | JPEG with a white background, PNG or WebP. Keep the original for animated files. |

**Output size** offers the source size and smaller heights. FFprobe verifies the saved resolution. Converting to a lossless format cannot restore detail lost in the original. Encoding can take time and use considerable CPU. Progress follows the encoded timestamps when duration is known. Resume restarts an interrupted conversion.

<details>
<summary>See the converter on a phone-width screen</summary>

![The History conversion controls with MP4 and a 144p output size selected](docs/convert-phone.png)

</details>

## Manage several downloads

- Drop web links into the paste box or paste one per line. Configure each preview and use **Queue all selected**. Review the count in each preview. Searching a playlist or gallery preserves selections outside the search. **Select by number** replaces the selection with entries such as `1, 3-6, 9`.
- In **Queue**, move a waiting item to the front, pause or resume the group, or retry failed jobs. Active jobs finish before a priority item takes their slot.
- In **History**, open the three dots for technical details, copy actions, favorites and archiving. Archive keeps files on disk and removes finished entries from the main list. Under **History filters**, select **View archive** to restore them. Recorded sizes and stream details may be unavailable for older files.
- Filter by status or saved format, sort by date, title or size, and export matching records to JSON. Exports include titles and technical details. File paths and source URLs are omitted. Treat copied links as private because some include access tokens.

## Download options

- Video uses yt-dlp and Deno with matching EJS scripts. Best quality uses the highest reported non-upscaled height and a matching audio stream where available. Max quality keeps the source codecs. Most compatible copies H.264/AAC when possible and converts other codecs to MP4. Exact heights can differ on vertical videos. Source quality choices come from the inspected streams. Estimates refer to the source streams before conversion.
- More options offers time cuts in seconds, subtitles and thumbnail files when available. Original audio copies the source codec. Cuts made by stream copy can follow packet boundaries. Encoding a large file can take longer than downloading it.
- For playlists paste the playlist URL. A watch URL with a list parameter downloads the individual video. The first playable item supplies the shared quality menu. Other entries are checked at download time and fail individually if the exact height is missing.
- Instagram accepts a post, Reel, story, highlight, profile URL or @username. Choose profile picture, stories, highlights or posts after inspecting a profile. Gallery results are limited to the first 500 files. When gallery access requires a session the public video extractor can still return public video slides. It may omit photos.
- LinkedIn tries public post metadata and the public embed, then Chromium when more information is needed. Pick TXT or Markdown for post text. A PDF requires a published PDF or accessible document page images.
- Any website checks for direct files, yt-dlp including generic extraction, gallery-dl, static markup and browser-loaded media. The Chromium scan can be requested from a site preview. Multi-item results have filters, checkboxes and ZIP export. Media dimensions, previews and sizes depend on available metadata. The first 24 page items receive additional metadata checks. The scanner samples a page for a few seconds without clicking controls or signing in.
- Queue supports pause, resume, cancel and retry. Partial files resume where the server and transfer protocol support it. A conversion may restart. Cancel discards the working files. Completed files stay in the selected folder. History can search titles, sites, URLs and states. Re-download inspects the original URL again so expiring links can be refreshed. Duplicate names get a numbered suffix.

## Settings and local storage

The default destination is `%USERPROFILE%\Downloads\Media`. The default template is `{platform}/{author}/{title} [{id}] {quality}`. Use a local absolute path. The app cleans Windows filenames, shortens paths and preserves Unicode. New installations start with **five simultaneous downloads** and **no speed limit**. Set concurrency from 1 to 6 and speed per download in KiB/s. Zero means unlimited.

With the limit at zero, GrabIt requests up to eight fragments at once for supported HLS and DASH streams. Direct files of at least 8 MiB can use four parallel transfers when the server advertises byte ranges and a strong ETag. Each piece resumes independently. Assembly can temporarily require another file’s worth of free space. If the server ignores ranges or changes the file version, GrabIt discards the pieces and downloads one fresh copy. A manual rate limit restores single-stream transfers. Speed depends on the source, connection and disk. Changes apply to new jobs. If the preferred quality is absent, the preview defaults to Best quality.

SQLite history, signed media links, temporary work and site sessions live under `%LOCALAPPDATA%\LinkFetcher`. Keep this directory private. Sessions are plaintext files protected by your Windows account permissions. Keep your account password out of the app.

1. Export your own authorized session in Netscape cookies.txt format using a trusted local tool. Treat it as sensitive. Do not send it to anyone.
2. In Settings enter the site domain such as `instagram.com`, choose **Import cookies.txt** and select the file. The app keeps entries for that domain and its subdomains. The API lists imported domains only.
3. Reinspect the link. Delete the imported session in Settings when finished. Delete the original export yourself if you no longer need it. A job already running may retain a temporary copy until the engine exits.

Use only content you may download and are allowed to access. There is no DRM bypass or CAPTCHA solver. HTTP and HTTPS use ports 80 and 443. A local forwarding proxy validates public addresses at connection time and pins the resolved IP. External media and browser traffic still contact the source sites. Keep this single-user service on loopback. Do not expose it through a tunnel.

## Download safety

GrabIt blocks recognized installer, executable, script, Office and archive links. It checks file signatures, verifies recognized image files, rejects common active PDF features, and uses ffprobe to check media streams. [Microsoft Defender](https://learn.microsoft.com/en-us/defender-endpoint/command-line-arguments-microsoft-defender-antivirus) must clear each completed output before it moves to your download folder. ZIP exports are assembled locally from checked items. Remote ZIP downloads are blocked.

Some untrusted bytes must reach temporary storage for inspection. These layers reduce risk and cannot guarantee a file is harmless. Keep Windows and the media engines current, use trusted sources, and review Windows Security if Defender blocks or cannot scan a file.

## Updates and fixes

- Pause active downloads before **Download settings → Engine health → Update engines**. It refreshes yt-dlp with EJS, gallery-dl, Deno, FFmpeg and ffprobe. Rerun setup after code changes or to reinstall Chromium and rebuild the UI. Setup uses Windows PowerShell, curl and tar, downloads project-local uv and Node 24, and creates a Python 3.12 virtual environment. The initial archive downloads are verified against publisher checksums.
- For a login error, check access in your own browser and import fresh cookies. For rate limits wait at least five minutes. The app applies a five-minute host cooldown after a detected limit. Do not repeatedly retry.
- If inspection expires or a CDN rejects a saved URL, paste the source again. For disk errors check free space on both the profile and destination drives. For unavailable quality inspect again.
- If the launcher reports a port conflict it leaves the other process alone. The address is configured by HOST in backend/core.py. Use exactly the 127.0.0.1 address. A proxy, localhost alias or different Origin is rejected.
- Select **Show details** on an error for filtered diagnostics. The backend suppresses access logs and filters session-related lines and URLs from error details.
- The display name is defined once in src/api.ts. Rebuild the frontend after changing it.

## Development

Run these in PowerShell from the project folder after setup.

```powershell
$env:Path = "$PWD\.tools\node;$env:Path"
.\.tools\node\npm.cmd run build
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe tests\transfer.py
.\.venv\Scripts\python.exe tests\speed.py
.\.venv\Scripts\python.exe tests\conversion.py
.\.venv\Scripts\python.exe tests\browser.py
```

Run `npm run build:web` to build the Vercel companion in `web-dist`. The Windows build goes into `dist`. The frontend uses React, TypeScript, Vite and Tailwind. The local API uses FastAPI, SQLite and server-sent events.

Use the project Node directory on PATH when building manually. The last four tests need internet. The browser test uses a separate profile on 127.0.0.1 port 18762. See [verification notes](TESTING.md) for live coverage.

FastAPI serves the Vite build from dist. API calls changing state need the X-Local header set to 1. POST /api/inspect accepts a URL, section and optional scope. POST /api/jobs accepts a preview key, zero-based indices and options. Job lists and SSE are at /api/jobs and /api/jobs/events. POST to /api/jobs/{id}/pause, resume, cancel, retry, open or folder. Settings support GET and PUT. Health uses GET /api/health and updates use POST /api/engines/update.

For local conversion, send a JSON options object to `POST /api/library/{id}/convert?index=0`. The index refers to a published file. For example, `{"mode":"mp4","quality":"360"}` creates a 360p copy of a larger video. Use `{"audio":"mp3","bitrate":192}` for MP3. A configured PIN requires an active reveal token. The response is the new queue ID.
