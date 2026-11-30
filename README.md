# Tubely

A small local video downloader with a clean one-page UI. It runs on your own computer: paste a link, pick a quality (or audio only), and the file is saved to `Downloads/Tubely`.

## Supported

| Site | What works |
|---|---|
| YouTube | Videos (144p–4K), whole playlists, MP3/M4A audio |
| Facebook | Public videos and reels |
| Instagram | Public reels and video posts |

Private, login-only and age-restricted videos aren't supported. TikTok blocks automated downloads, so TikTok links show a message pointing to TikTok's own "Save video" option.

## Features

- Paste a link anywhere on the page (Ctrl+V) and it loads automatically
- Quality options with estimated file sizes; video and audio merged into one MP4
- Audio only as MP3 (192 kbps) or M4A
- Playlists: tick the videos you want; files are numbered and saved in a folder named after the playlist
- Live progress with speed and time left; cancel, retry, play, show in folder
- At most 2 downloads at a time; cancelled downloads clean up their partial files

## Requirements

- [Python 3.10+](https://www.python.org/downloads/)
- [FFmpeg](https://ffmpeg.org/download.html) on your PATH (used to merge video + audio and make MP3s)
- [Node.js](https://nodejs.org/) (recommended: yt-dlp uses it for YouTube)

## Run

**Windows:** double-click `Start Tubely.bat`. It installs the Python packages on first run and opens the app in your browser.

**Any OS:**

```bash
pip install -r requirements.txt
python app.py
```

Then open http://localhost:5170. Set `TUBELY_PORT` to use a different port.

If downloads start failing after a site changes something, update the downloader:

```bash
pip install -U yt-dlp
```

## How it works

- `app.py`: Flask backend. Uses [yt-dlp](https://github.com/yt-dlp/yt-dlp) to read video info and run downloads in background threads.
- `static/index.html`: the whole UI (HTML, CSS and vanilla JavaScript, no build step).

## Note

Only download videos you have the right to save, such as your own or ones you'll watch offline yourself, and respect each site's terms of service.
