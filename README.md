# <img src="public/grabit.png" width="48" height="48" align="center" alt=""> GrabIt

A local media downloader and converter for Windows 11. Paste a link or an Instagram username, choose from the available formats, and save the result on your PC.

**[Download the Windows ZIP](https://github.com/PRABHMANNAT/GrabIt/archive/refs/heads/main.zip)** · [Web companion](https://grabit-prabhmannat.vercel.app) · [Tested links and limitations](TESTING.md)

![GrabIt showing a flower video preview with quality and format choices beside a finished YouTube download](docs/workspace.png)

## Quick start

You’ll need 64-bit Windows 11, an internet connection, Microsoft Defender Antivirus, and several GB of free space for the tools and temporary files.

1. Extract the ZIP to a writable folder with a short path. Run **setup.bat** once to install the tools and build the app.
2. Run **start.bat**. It opens [GrabIt on this PC](http://127.0.0.1:18761/). Keep the console open while downloading. Press `Ctrl+C` there to stop the server.
3. Paste or drop a web link. GrabIt inspects it automatically. Try the [five-second MDN flower clip](https://interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.mp4) shown above.
4. Choose a quality and format, then select **Download**. When the job finishes, select **Open file** or **Open folder**.

**Using the keyboard?** Use `Shift+Enter` between links and `Enter` to inspect them. With one preview ready and the paste box empty, press `Enter` again to download.

The [web companion](https://grabit-prabhmannat.vercel.app) prepares links for the Windows app. With GrabIt running on the same PC, select **Open GrabIt**, review the links and press `Enter`. Use the toolbar shortcuts to open **Queue**, **History** or **Settings** on the same PC. The **Windows guide** lets you browse and enlarge the six screenshots without installing the app. The handoff URL can contain private links. Downloads, conversions, site sessions and history stay on the PC.

## What’s new

| Task | Where to find it |
| --- | --- |
| [Change the save location](#choose-a-download-folder) | Click the folder name below the paste box to open the Windows folder picker. |
| [Save another format](#convert-a-saved-file) | In History, select **Convert** to trim, resize or extract audio from an existing file. |
| [Manage a batch](#manage-a-batch) | Paste several links, set options per preview, then select **Queue all selected**. |
| [Find a download](#find-and-organize-downloads) | Search History, filter by file type, star favorites or restore archived entries. |
| [Hide titles and thumbnails](#hide-download-details) | The toolbar eye controls all three views. Refresh keeps your current view and lock state. |

## Choose a download folder

**Click the folder name or pencil below the paste box.** Choose a folder in Windows to save it immediately. Cancel keeps the previous location. New downloads and conversions use the new folder. Queued jobs and existing files stay where they were.

To type a path or change the naming rules, click the sliders beside **Best quality**, expand **Files and naming**, then select **Browse** or enter a writable local path. Choose **Save settings**.

![Files and naming expanded with the Download folder field, Browse button, filename template, concurrency and speed controls](docs/location.png)

The default location is `%USERPROFILE%\Downloads\Media`. The screenshot uses `C:\Downloads\Media` as an example. Use the filename template to decide whether GrabIt creates subfolders.

| Save files | Filename template |
| --- | --- |
| Inside platform and author folders (default) | `{platform}/{author}/{title} [{id}] {quality}` |
| Directly in the selected folder | `{title} [{id}] {quality}` |
| Grouped by platform only | `{platform}/{title} [{id}]` |

For a single download, expand **File name** in the preview and enter a name without the extension. GrabIt cleans Windows filenames, preserves Unicode, shortens long paths and adds a numbered suffix when a name already exists.

## Convert a saved file

Open **History → Convert** on a completed download. Choose **Convert to** and, for a smaller video, **Output size**. Select **Convert copy** to queue a new file. GrabIt reads the original from disk and leaves it untouched.

![History with a 540p MP4 selected for conversion to a 360p copy trimmed to the first three seconds](docs/convert.png)

**Try the example above.** Choose **Compatible MP4**, set **Output size** to **360p**, expand **Trim copy** and set **End** to **3** seconds. Leave **Start** at zero. The result is a three-second clip with audio.

| Output | Choices |
| --- | --- |
| Video | MP4 or MOV with H.264 and AAC, WebM with VP9 and Opus, or MKV. MKV keeps the main streams when no resizing or trimming is needed. |
| Audio | Original codec, MP3, M4A, Opus, 16-bit PCM WAV or FLAC. MP3, M4A and Opus offer target bitrates from 96 to 320 kbps. |
| Still images | JPEG with a white background, PNG or WebP. Keep the original for animated images. |

The converter works with completed GrabIt downloads that are still at their recorded paths. If the original moved, restore it or use **Re-download** to inspect the source again. Video sizes are limited to the original height or smaller. FFprobe checks the saved resolution and streams. An interrupted conversion starts over when resumed.

<details>
<summary>See the converter at phone width</summary>

![Compact History row with the two-arrow conversion control, MP4 settings and Convert copy button](docs/convert-phone.png)

The layout adapts to narrow browser windows on the same PC. GrabIt listens only on `127.0.0.1`.

</details>

## Manage a batch

- **Multiple links** — Paste one per line. Set a format for each preview, then choose **Queue all selected**. Duplicate warnings help you spot links already in the queue or history.
- **Playlists and galleries** — Search by title, author or type. Selections outside the search stay checked. **Select by number** replaces your selection with entries such as `1, 3-6, 9`. Eligible galleries can be saved as a ZIP.
- **Queue controls** — Move a waiting item to the front, pause or resume all eligible jobs, or retry failed jobs together. Partial downloads resume when the source supports it. Cancel discards the working files.
- **Speed** — New installations start with **five simultaneous downloads** and **no speed limit**. The sliders below the paste box let you set 1–6 downloads and a per-download limit in KiB/s. Zero means unlimited.

<details>
<summary>How parallel downloads work</summary>

With no speed limit, GrabIt requests up to eight fragments at once for supported HLS and DASH streams. Direct files of at least 8 MiB can use four parallel transfers when the server advertises byte ranges and a strong ETag. Each piece resumes independently. Assembly can temporarily require another file’s worth of free space.

If the server ignores ranges or changes the file version, GrabIt starts a fresh copy. A manual speed limit restores single-stream transfers. Actual speed depends on the source, connection and disk.

</details>

## Find and organize downloads

Use **History** to search titles, sites, URLs or states. The filter button beside the star opens **Status**, **File type** and **Sort by**. Sort by date, title or total saved size.

![History showing the filters, a favorite, file metadata, Copy path, Archive and Export JSON](docs/history.png)

- Open **…** on a row to inspect codecs, duration, sample rate and audio channels. Older entries may have fewer details. **Copy path** and **Copy source link** put the selected value on your clipboard. Source links can contain private tokens.
- Choose **Favorite** and use the star beside search to show only favorites.
- **Archive** hides a completed record and keeps its files on disk. To bring it back, open **History filters → View archive → … → Restore**.
- **Export JSON** saves the filtered records with titles, dates and technical details. It omits local file paths and source URLs.

## Hide download details

Select the toolbar eye to set a **5–12 digit PIN**. One unlock covers Downloads, Queue and History. Click the eye again to lock all three. Locked views hide titles, thumbnails, job URLs, file paths and file actions. Platform and progress remain visible.

![Locked History with three hidden titles and the platform, output choice and status still visible](docs/locked.png)

Refreshing the same tab preserves the current view and the remaining time in the **five-minute** unlock session. Refreshing never extends the timer. Switching away from the tab or reaching the timeout locks the app. Five incorrect PIN attempts trigger a one-minute delay.

The browser uses a temporary token on refresh. The local app stores a salted PBKDF2-HMAC-SHA256 PIN verifier. The PIN protects what appears on screen. Anyone with access to your Windows account can still read saved files and local data.

## Links and download options

GrabIt chooses an extractor from the link. Availability depends on the page, region and your account’s access. See [live test results and unverified cases](TESTING.md#live-media) for specific examples.

| Paste | What to expect |
| --- | --- |
| Video or Short | **Quality** lists reported resolutions. **Best quality** selects the highest available source. **Max quality** keeps source codecs. **Compatible MP4** copies compatible streams or converts them to H.264 and AAC. |
| Playlist URL | The first playable video supplies the shared quality choices. Each item is checked separately. A watch URL containing a playlist parameter downloads the individual video. |
| Instagram link or `@username` | Post, Reel, carousel, story and highlight links are detected automatically. A profile offers profile picture, stories, highlights or posts. Galleries are limited to 500 files. Public video fallback can omit photos. |
| LinkedIn post | GrabIt checks public metadata and the public embed before Chromium. Text can be saved as TXT or Markdown. PDF export requires an accessible document or page images. |
| Direct file or other website | GrabIt tries direct files, yt-dlp, gallery-dl, HTML and browser-loaded media. **Scan page with Chromium** is available on eligible previews. The first 24 page items receive extra metadata checks. |

**Download as** offers audio extraction when a track is available. For clips longer than 30 seconds, use **First 30s** or **Last 30s** to set the trim range. **More options** can trim by time, remove audio or source tags and chapters, and save available subtitles or a thumbnail. Cuts that copy streams may follow packet boundaries. Size estimates describe the source before conversion.

## Site sessions and local storage

Use only content you have permission to save. GrabIt does not bypass DRM or solve CAPTCHAs. When a site requires a login, use your own authorized session.

1. Export a Netscape-format `cookies.txt` file with a trusted local tool. Keep the file private.
2. Open **Download settings → Site sessions**. Enter the site domain, such as `instagram.com`, then select **Import cookies.txt**.
3. Inspect the link again. Use **Delete** beside the domain to remove the imported session. Remove the original export separately when you no longer need it.

The app retains matching cookies for the domain and its subdomains. The session list shows domain names only. A running job may keep a temporary copy until its engine exits.

SQLite history, signed media links, temporary work and site sessions live under `%LOCALAPPDATA%\LinkFetcher`. Session files are plaintext. Keep this directory private and protect your Windows account.

## Download safety

GrabIt blocks recognized software, script, Office and external archive links. It checks file signatures, verifies images, rejects common active PDF features and inspects media streams with ffprobe. [Microsoft Defender](https://learn.microsoft.com/en-us/defender-endpoint/command-line-arguments-microsoft-defender-antivirus) must clear each completed output before it moves to the download folder. ZIP exports are assembled locally from checked files.

Untrusted bytes can reach temporary storage during inspection. These checks reduce risk but cannot guarantee every file is harmless. Use trusted sources and keep Windows and the media engines current.

The single-user server listens on `127.0.0.1:18761`. External media requests contact the source sites. A local forwarding proxy checks public addresses at connection time and pins the resolved IP. HTTP and HTTPS use ports 80 and 443. Keep the app on loopback and avoid exposing it through a tunnel.

## Updates and fixes

| Issue | What to do |
| --- | --- |
| Extraction stops working | Pause active downloads. Open **Download settings → Engine health → Update engines** to refresh yt-dlp, EJS, gallery-dl, Deno, FFmpeg and ffprobe. |
| Login or rate limit | Check the page in your browser and import a fresh session if needed. After a rate limit, allow the five-minute host cooldown to finish. |
| Expired link or missing quality | Inspect the original link again. Choose an available resolution. If the preferred default is unavailable, the preview falls back to **Best quality**. |
| Folder or disk error | Pick a writable local folder. Check space on both the destination and Windows profile drives. |
| Defender scan failed | Check Windows Security and verify Microsoft Defender Antivirus is running. |
| App won’t open | Use [the exact local address](http://127.0.0.1:18761/). A proxy, localhost alias or different origin can be rejected. The launcher leaves a conflicting process alone. |
| Updated source code | Run **setup.bat** again to rebuild the UI and install dependencies, then **start.bat**. |

Select **Show details** on an error for filtered diagnostics. The backend suppresses access logs and filters session-related lines and URLs from error details.

## Development

The Windows app uses React, TypeScript, Vite, Tailwind, FastAPI, SQLite and server-sent events. Setup uses Windows PowerShell, curl and tar to install project-local uv and Node 24, create a Python 3.12 environment and install Playwright Chromium. The initial archive downloads are checked against publisher checksums.

<details>
<summary>Build and run tests</summary>

Run these commands in PowerShell from the project folder after setup.

```powershell
$env:Path = "$PWD\.tools\node;$env:Path"
.\.tools\node\npm.cmd run build
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe tests\transfer.py
.\.venv\Scripts\python.exe tests\speed.py
.\.venv\Scripts\python.exe tests\conversion.py
.\.venv\Scripts\python.exe tests\browser.py
```

The last four commands use the internet. Browser tests use a disposable profile on `127.0.0.1:18762`. See [verification notes](TESTING.md) for coverage.

FastAPI serves the Windows build from `dist`. Run `npm run build:web` to build the Vercel companion in `web-dist`. The display name lives in `src/api.ts` and the loopback address in `backend/core.py`.

</details>

<details>
<summary>Local API reference</summary>

Send `X-Local: 1` with state-changing requests. With a PIN configured, protected operations also require a valid `X-Reveal` token.

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/api/inspect` | Inspect a URL with an optional section and scope. |
| POST | `/api/jobs` | Queue a preview key, zero-based item indices and options. |
| GET | `/api/jobs`, `/api/jobs/events` | Read jobs or follow the event stream. |
| POST | `/api/jobs/{id}/{action}` | Pause, resume, cancel, retry, move to front (`first`), open a file or show its folder. |
| POST | `/api/queue/{action}` | Pause, resume or retry eligible jobs together. |
| POST | `/api/library/{id}/convert?index=0` | Convert the published file at the specified index. Returns the new job ID. |
| GET, PUT | `/api/settings` | Read or replace settings. |
| POST | `/api/settings/browse` | Open the Windows folder picker. Add `?save_location=true` to save the selection immediately. |
| GET | `/api/health` | List installed engine versions. |
| POST | `/api/engines/update` | Update the media engines. |

For conversion, send `{"mode":"mp4","quality":"360"}` to downscale a larger video or `{"audio":"mp3","bitrate":192}` to extract an MP3.

</details>
