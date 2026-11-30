<div align="center">

<img src="assets/icon.svg" width="112" alt="Tubely icon">

# Tubely

**Save any video, any quality.**<br>
A fast, good-looking video downloader that runs on your own computer.

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.x-000000?logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![yt-dlp](https://img.shields.io/badge/powered%20by-yt--dlp-ff3d81)](https://github.com/yt-dlp/yt-dlp)
[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-7b5cff)](#-getting-started)
[![No build step](https://img.shields.io/badge/frontend-no%20build%20step-22c55e)](static/index.html)
[![License: MIT](https://img.shields.io/badge/license-MIT-f59e0b)](LICENSE)

[Features](#-features) · [Screenshots](#-screenshots) · [Getting started](#-getting-started) · [How it works](#-how-it-works) · [FAQ](#-faq) · [License](#-license)

<br>

<img src="assets/screenshots/video.png" alt="Tubely: a YouTube video with quality options and live downloads" width="100%">

</div>

<br>

## ✨ Features

|  |  |
|---|---|
| 🎬 **Any quality** | Pick from 144p up to 4K, with estimated file sizes. Video and sound are merged into one MP4. |
| 🎵 **Audio only** | Grab just the sound as **MP3** (192 kbps) or **M4A** (original quality). |
| 📚 **Whole playlists** | Paste a YouTube playlist, tick the videos you want, and get them numbered in their own folder. |
| 🌐 **Three platforms** | **YouTube** videos and playlists, **Facebook** videos and reels, **Instagram** reels. |
| ⚡ **Paste and go** | Press <kbd>Ctrl</kbd> + <kbd>V</kbd> anywhere on the page and the video loads by itself. |
| 📊 **Live progress** | Speed, time left and a progress bar for every download. Cancel, retry, play or show in folder. |
| 🧹 **Tidy by default** | Two downloads at a time, clean filenames, and cancelled downloads remove their partial files. |
| 🔒 **Private** | Everything runs on `localhost`. No accounts, no ads, no tracking. |

## 📸 Screenshots

<table>
  <tr>
    <td width="50%"><img src="assets/screenshots/playlist.png" alt="Downloading a YouTube playlist"></td>
    <td width="50%"><img src="assets/screenshots/audio.png" alt="Audio-only download as MP3 or M4A"></td>
  </tr>
  <tr>
    <td align="center"><b>Playlists</b>: pick videos, download them in order</td>
    <td align="center"><b>Audio only</b>: MP3 or M4A</td>
  </tr>
  <tr>
    <td colspan="2"><img src="assets/screenshots/home.png" alt="Tubely start screen"></td>
  </tr>
  <tr>
    <td colspan="2" align="center"><b>One screen, no scrolling</b>: paste a link to get started</td>
  </tr>
</table>

<sub>Screenshots use sample data.</sub>

## 🚀 Getting started

### Requirements

| Tool | Why | Get it |
|---|---|---|
| **Python 3.10+** | Runs the app | [python.org](https://www.python.org/downloads/) |
| **FFmpeg** | Merges video + audio and makes MP3s | [ffmpeg.org](https://ffmpeg.org/download.html) (or `winget install Gyan.FFmpeg`) |
| **Node.js** *(recommended)* | Lets yt-dlp read YouTube reliably | [nodejs.org](https://nodejs.org/) |

### Install and run

```bash
git clone https://github.com/DilshanRanabahu/tubely.git
cd tubely
pip install -r requirements.txt
python app.py
```

Tubely opens in your browser at **http://localhost:5170**. Downloads are saved to `Downloads/Tubely`.

> **Windows:** just double-click **`Start Tubely.bat`**. It installs the Python packages on first run and opens the app.

### Options

| Setting | Default | Example |
|---|---|---|
| `TUBELY_PORT` | `5170` | `TUBELY_PORT=8080 python app.py` |
| `--no-browser` | opens browser | `python app.py --no-browser` |

## 🧭 Supported links

| Platform | Link types | Notes |
|---|---|---|
| ![YouTube](https://img.shields.io/badge/-YouTube-FF0033?logo=youtube&logoColor=white) | `watch?v=`, `youtu.be/`, `shorts/`, `playlist?list=` | Videos up to 4K, playlists, audio |
| ![Facebook](https://img.shields.io/badge/-Facebook-1877F2?logo=facebook&logoColor=white) | `facebook.com/share/v/`, `/watch`, `/reel` | Public videos and reels |
| ![Instagram](https://img.shields.io/badge/-Instagram-E4405F?logo=instagram&logoColor=white) | `instagram.com/share/`, `/reel/`, `/p/` | Public reels and video posts |

Private, login-only and age-restricted videos aren't supported. TikTok blocks automated downloads, so Tubely points you to TikTok's own **Share → Save video** instead.

## 🛠 How it works

```
┌──────────────────────────┐   JSON over HTTP   ┌──────────────────────────┐
│  static/index.html       │ ─────────────────▶ │  app.py (Flask)          │
│  HTML + CSS + vanilla JS │ ◀───────────────── │  yt-dlp + FFmpeg         │
│  polls /api/jobs         │   progress, files  │  background threads      │
└──────────────────────────┘                    └──────────────────────────┘
```

- **`app.py`**: a small Flask server. It asks [yt-dlp](https://github.com/yt-dlp/yt-dlp) for a video's details, groups its formats into clean quality options, and runs each download in a background thread (two at a time).
- **`static/index.html`**: the whole interface in one file. No framework and no build step.

| Endpoint | What it does |
|---|---|
| `POST /api/info` | Video or playlist details and quality options |
| `POST /api/download` | Start one download |
| `POST /api/download-many` | Queue several playlist videos |
| `GET /api/jobs` | Progress of every download |
| `POST /api/jobs/<id>/cancel` | Cancel one download |
| `POST /api/jobs/cancel-all` · `POST /api/jobs/clear` | Cancel everything · clear finished |

## ❓ FAQ

<details>
<summary><b>Downloads suddenly stopped working.</b></summary>

Sites change often. Update the downloader and restart Tubely:

```bash
pip install -U yt-dlp
```
</details>

<details>
<summary><b>The page keeps loading and nothing shows.</b></summary>

Another copy of Tubely may be running. Close every Tubely window and start it again. Tubely refuses to start a second copy on the same port.
</details>

<details>
<summary><b>A Facebook or Instagram video won't play.</b></summary>

Those sites deliver AV1 or VP9 video. VLC, Chrome and Edge play both. For the Windows Media Player app, install the free *AV1 Video Extension* from the Microsoft Store.
</details>

<details>
<summary><b>Where are my files?</b></summary>

In `Downloads/Tubely`. Playlists get their own folder, with files numbered in playlist order. Click **Downloads folder** in the app to open it.
</details>

## ⚖️ Responsible use

Only download videos you have the right to save, such as your own, ones with a permissive license, or ones you'll watch offline yourself. Respect creators and each site's terms of service.

## 📄 License

Tubely is released under the [MIT License](LICENSE). You're free to use, change and share it, as long as you keep the copyright notice.

<div align="center">
<br>
<img src="assets/icon.svg" width="40" alt=""><br>
<sub>Built with Flask and yt-dlp</sub>
</div>
