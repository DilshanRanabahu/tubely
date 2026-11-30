"""Tubely: a small local YouTube downloader (Flask + yt-dlp)."""
import glob
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import uuid
import webbrowser

import yt_dlp
from yt_dlp.utils import sanitize_filename
from flask import Flask, jsonify, request, send_from_directory

HERE = os.path.dirname(os.path.abspath(__file__))
DOWNLOAD_DIR = os.path.join(os.path.expanduser("~"), "Downloads", "Tubely")
PORT = int(os.environ.get("TUBELY_PORT", 5170))

os.makedirs(DOWNLOAD_DIR, exist_ok=True)
app = Flask(__name__, static_folder=os.path.join(HERE, "static"), static_url_path="/static")

jobs = {}
jobs_lock = threading.Lock()
# Playlists queue many jobs at once; only run a couple at a time so YouTube doesn't throttle us.
MAX_PARALLEL = 2
slots = threading.Semaphore(MAX_PARALLEL)

BASE_OPTS = {
    "quiet": True,
    "no_warnings": True,
    "noplaylist": True,
    "noprogress": True,
}
# yt-dlp needs a JS runtime for YouTube; use Node when it's installed.
if shutil.which("node"):
    BASE_OPTS["js_runtimes"] = {"node": {}}

QUALITY_LABELS = {2160: "4K Ultra HD", 1440: "2K QHD", 1080: "Full HD", 720: "HD", 480: "SD", 360: "Data saver", 240: "Low", 144: "Tiny"}


PLATFORMS = {"Youtube": "YouTube", "YoutubeTab": "YouTube", "Facebook": "Facebook", "FacebookReel": "Facebook",
             "Instagram": "Instagram", "InstagramIOS": "Instagram", "InstagramStory": "Instagram"}


def fmt_size(f, duration=0):
    size = f.get("filesize") or f.get("filesize_approx")
    if not size and f.get("tbr") and duration:
        size = int(f["tbr"] * 1000 / 8 * duration)
    return size or 0


def has_audio(f):
    return f.get("acodec") not in (None, "none")


def clean_title(info):
    """Facebook titles look like '122K views · 3.9K reactions | caption #tags | Page'. Keep the caption."""
    title = (info.get("title") or "").strip()
    if platform_of(info) == "Facebook":
        title = re.sub(r"^[\d.,]+\s*[KMB]?\s+views?\s*·\s*[\d.,]+\s*[KMB]?\s+reactions?\s*\|\s*", "", title, flags=re.I)
        owner = (info.get("uploader") or info.get("channel") or "").strip()
        if owner and title.endswith("| " + owner):
            title = title[: -len(owner) - 2]
        title = re.sub(r"(\s+(#\S+|[^\w\s#]+))+\s*$", "", title).strip(" |")
        if not title:
            title = f"Facebook video by {owner}" if owner else "Facebook video"
    elif platform_of(info) == "Instagram":
        # Instagram's title is always "Video by <user>"; the real caption is in the description.
        caption = re.sub(r"[#@]\S+", " ", info.get("description") or "")
        caption = re.sub(r"\s+", " ", caption).strip(" .|-")
        user = info.get("channel") or info.get("uploader_id") or ""
        if re.search(r"\w{2,}", caption):
            title = caption[:140]
        else:
            title = f"Reel by @{user}" if user else "Instagram reel"
    return title


def platform_of(info):
    key = info.get("extractor_key") or ""
    return PLATFORMS.get(key, info.get("extractor") or key)


def summarize(info):
    formats = info.get("formats") or []
    duration = info.get("duration") or 0
    audios = [f for f in formats if f.get("vcodec") == "none" and has_audio(f)]
    best_audio = max(audios, key=lambda f: f.get("abr") or f.get("tbr") or 0, default=None)
    audio_size = fmt_size(best_audio, duration) if best_audio else 0

    # Group by the short side so a 1080x1920 reel counts as 1080p, not 1920p.
    by_quality = {}
    for f in formats:
        w, h = f.get("width"), f.get("height")
        if not h or f.get("vcodec") in (None, "none") or f.get("protocol", "").startswith("mhtml"):
            continue
        q = min(w, h) if w else h
        cur = by_quality.get(q)
        # Prefer H.264 (plays everywhere), plain https over streams, then the best bitrate.
        score = (str(f.get("vcodec", "")).startswith("avc1"), f.get("protocol") == "https",
                 fmt_size(f, duration) > 0, f.get("tbr") or 0)
        if not cur or score > cur[0]:
            by_quality[q] = (score, f)

    videos = []
    for q in sorted(by_quality, reverse=True):
        f = by_quality[q][1]
        size = fmt_size(f, duration)
        videos.append({
            "height": q,
            "format_id": f["format_id"],
            "has_audio": has_audio(f),
            "label": f"{q}p",
            "tag": QUALITY_LABELS[min(QUALITY_LABELS, key=lambda x: abs(x - q))],
            "fps": f.get("fps"),
            "size": size + (0 if has_audio(f) else audio_size) if size else 0,
        })

    w, h = info.get("width"), info.get("height")
    return {
        "id": info.get("id"),
        "url": info.get("webpage_url") or info.get("original_url"),
        "platform": platform_of(info),
        "portrait": bool(w and h and h > w),
        "title": clean_title(info),
        "channel": (info.get("channel") or info.get("uploader") or "").strip(),
        "likes": info.get("like_count"),
        "duration": duration,
        "views": info.get("view_count"),
        "upload_date": info.get("upload_date"),
        "thumbnail": info.get("thumbnail"),
        "videos": videos,
        "audio": [
            {"format": "mp3", "label": "MP3", "tag": "192 kbps · plays anywhere", "size": int(duration * 192000 / 8)},
            {"format": "m4a", "label": "M4A", "tag": "Original quality", "size": audio_size},
        ],
    }


@app.get("/")
def index():
    return send_from_directory(os.path.join(HERE, "static"), "index.html")


@app.post("/api/info")
def api_info():
    url = (request.json or {}).get("url", "").strip()
    if not url:
        return jsonify(error="Paste a YouTube link first."), 400
    try:
        # "in_playlist" lists a playlist's videos without opening each one; single videos are unaffected.
        with yt_dlp.YoutubeDL(dict(BASE_OPTS, extract_flat="in_playlist")) as ydl:
            info = ydl.extract_info(url, download=False)
    except Exception as e:
        return jsonify(error=clean_error(e)), 400
    if info.get("_type") == "playlist":
        pl = summarize_playlist(info)
        if not pl:
            return jsonify(error="This playlist is empty, or all its videos are private."), 400
        return jsonify(pl)
    return jsonify(summarize(info))


def summarize_playlist(info):
    entries = []
    for e in info.get("entries") or []:
        if not e or not e.get("id"):
            continue
        title = e.get("title") or ""
        if title in ("[Private video]", "[Deleted video]") or e.get("availability") in ("private", "needs_auth"):
            continue
        thumbs = e.get("thumbnails") or []
        thumb = (f"https://i.ytimg.com/vi/{e['id']}/mqdefault.jpg" if e.get("ie_key") == "Youtube"
                 else (thumbs[-1]["url"] if thumbs else None))
        entries.append({
            "vid": e["id"],
            "url": e.get("url") or e.get("webpage_url"),
            "title": title or e["id"],
            "duration": e.get("duration") or 0,
            "thumbnail": thumb,
        })
    if not entries:
        return None
    return {
        "type": "playlist",
        "id": info.get("id"),
        "url": info.get("webpage_url"),
        "platform": platform_of(info),
        "title": info.get("title") or "Playlist",
        "channel": (info.get("channel") or info.get("uploader") or "").strip(),
        "thumbnail": entries[0]["thumbnail"],
        "duration": sum(e["duration"] for e in entries),
        "skipped": max(0, (info.get("playlist_count") or len(entries)) - len(entries)),
        "entries": entries,
        "qualities": [{"height": h, "label": f"{h}p", "tag": QUALITY_LABELS[h]} for h in (1080, 720, 480, 360)],
    }


def clean_error(e):
    msg = re.sub(r"\x1b\[[0-9;]*m", "", str(e)).replace("ERROR: ", "")
    if "Unsupported URL" in msg or "is not a valid URL" in msg:
        return "That doesn't look like a video link."
    if "Private video" in msg:
        return "This video is private."
    if "Video unavailable" in msg:
        return "This video is unavailable."
    if "Sign in to confirm your age" in msg:
        return "This video is age-restricted and needs a signed-in account."
    if "[TikTok]" in msg:
        return "TikTok blocks direct downloads. Use Share → Save video in the TikTok app instead."
    if "[instagram" in msg.lower():
        if "There is no video" in msg:
            return "That Instagram post is a photo, not a video."
        return "Instagram didn't share this video. It may be private, or Instagram requires a login for it."
    if "[facebook" in msg.lower() and ("login" in msg.lower() or "Cannot parse data" in msg or "No video formats" in msg):
        return "This Facebook video is private or needs a login, so it can't be downloaded."
    return msg.split("\n")[0][:220]


class Cancelled(Exception):
    pass


def run_job(job):
    # Wait for a free slot; a queued job can still be cancelled while it waits.
    while not slots.acquire(timeout=0.5):
        if job["cancel"]:
            with jobs_lock:
                job.update(status="cancelled", stage="Cancelled")
            return
    try:
        if job["cancel"]:
            with jobs_lock:
                job.update(status="cancelled", stage="Cancelled")
            return
        download_job(job)
    finally:
        slots.release()


def download_job(job):
    def update(**kw):
        with jobs_lock:
            job.update(kw)

    update(stage="Starting…")

    def progress_hook(d):
        if job["cancel"]:
            raise Cancelled()
        part = "audio" if d.get("info_dict", {}).get("vcodec") == "none" and job["kind"] == "video" else job["kind"]
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            done = d.get("downloaded_bytes") or 0
            update(status="downloading", stage=f"Downloading {part}",
                   percent=round(done * 100 / total, 1) if total else job["percent"],
                   speed=d.get("speed") or 0, eta=d.get("eta"), total=total)
        elif d["status"] == "finished":
            update(percent=100, filepath=d.get("filename"))

    def pp_hook(d):
        if d["status"] == "started":
            update(status="processing", stage="Converting" if job["kind"] == "audio" else "Merging video + audio", speed=0, eta=None)
        elif d["status"] == "finished" and d.get("info_dict", {}).get("filepath"):
            update(filepath=d["info_dict"]["filepath"])

    # Name files after the cleaned title (Facebook's raw titles are long and full of hashtags).
    name = sanitize_filename(job["title"], restricted=False)[:120].strip() or "video"
    name = f"{name} [{job['vid']}]{job['suffix']}" if job.get("vid") else name + job["suffix"]
    out_dir = DOWNLOAD_DIR
    if job.get("folder"):
        # Playlist videos go in their own folder, numbered in playlist order.
        out_dir = os.path.join(DOWNLOAD_DIR, sanitize_filename(job["folder"], restricted=False)[:80].strip() or "Playlist")
        name = f"{job['index']:03d} - {name}"
    opts = dict(BASE_OPTS,
                outtmpl=os.path.join(out_dir, name.replace("%", "%%") + ".%(ext)s"),
                windowsfilenames=True,
                progress_hooks=[progress_hook],
                postprocessor_hooks=[pp_hook])
    if job["kind"] == "video":
        fid, h = job.get("format_id"), job["height"]
        if fid:
            opts["format"] = fid if job.get("has_audio") else f"{fid}+ba[ext=m4a]/{fid}+ba/{fid}"
            opts["format"] += f"/bv*[height<={h}]+ba/b"
        elif h:
            opts["format"] = (f"bv*[height<={h}][vcodec^=avc1]+ba[ext=m4a]/"
                              f"bv*[height<={h}]+ba/b[height<={h}]/b")
        else:
            opts["format"] = "bv*[vcodec^=avc1]+ba[ext=m4a]/bv*+ba/b"
        opts["merge_output_format"] = "mp4"
    elif job["format"] == "mp3":
        opts["format"] = "bestaudio/best"
        opts["postprocessors"] = [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}]
    else:
        opts["format"] = "bestaudio[ext=m4a]/bestaudio"

    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.download([job["url"]])
        path = job.get("filepath")
        update(status="done", stage="Saved", percent=100, speed=0, eta=None,
               size=os.path.getsize(path) if path and os.path.exists(path) else job.get("total", 0))
    except Cancelled:
        # Remove this job's half-downloaded pieces (.part files and unmerged .fNNN streams).
        for leftover in glob.glob(os.path.join(glob.escape(out_dir), glob.escape(name) + ".*")):
            if re.search(r"\.(part|ytdl)$|\.f[\w-]+\.\w+$", leftover):
                try:
                    os.remove(leftover)
                except OSError:
                    pass
        update(status="cancelled", stage="Cancelled", speed=0, eta=None)
    except Exception as e:
        update(status="error", stage=clean_error(e), speed=0, eta=None)


def new_job(item, opts, created):
    kind = opts.get("kind")
    job = {
        "id": uuid.uuid4().hex[:10],
        "url": item["url"],
        "title": item.get("title") or "Video",
        "thumbnail": item.get("thumbnail"),
        "vid": re.sub(r"[^\w-]", "", str(item.get("vid") or ""))[:40],
        "platform": opts.get("platform") or "",
        "kind": kind,
        "height": int(opts.get("height") or 0),
        "format_id": item.get("format_id") or None,
        "has_audio": bool(item.get("has_audio")),
        "format": opts.get("format") if opts.get("format") in ("mp3", "m4a") else "mp3",
        "folder": opts.get("folder") or None,
        "index": int(item.get("index") or 0),
        "status": "queued", "stage": "Waiting in queue…", "percent": 0, "speed": 0, "eta": None,
        "total": 0, "size": 0, "filepath": None, "cancel": False, "created": created,
    }
    if kind == "video":
        job["quality"] = f"{job['height']}p" if job["height"] else "Best"
    else:
        job["quality"] = job["format"].upper()
    job["suffix"] = f" [{job['quality']}]"
    with jobs_lock:
        jobs[job["id"]] = job
    threading.Thread(target=run_job, args=(job,), daemon=True).start()
    return job["id"]


@app.post("/api/download")
def api_download():
    data = request.json or {}
    if data.get("kind") not in ("video", "audio") or not data.get("url"):
        return jsonify(error="Bad request."), 400
    data.setdefault("height", 720)
    return jsonify(id=new_job(data, data, time.time()))


@app.post("/api/download-many")
def api_download_many():
    """Queue every selected playlist video; they run MAX_PARALLEL at a time."""
    data = request.json or {}
    items = [i for i in data.get("items") or [] if i.get("url")]
    if data.get("kind") not in ("video", "audio") or not items:
        return jsonify(error="Pick at least one video."), 400
    now = time.time()
    # Later items get slightly older timestamps so the list shows them in playlist order.
    ids = [new_job(item, data, now - n * 1e-3) for n, item in enumerate(items)]
    return jsonify(ids=ids)


@app.post("/api/jobs/clear")
def api_clear():
    with jobs_lock:
        for jid in [k for k, j in jobs.items() if j["status"] in ("done", "error", "cancelled")]:
            del jobs[jid]
    return jsonify(ok=True)


@app.post("/api/jobs/cancel-all")
def api_cancel_all():
    with jobs_lock:
        for j in jobs.values():
            if j["status"] in ("queued", "downloading", "processing"):
                j["cancel"] = True
    return jsonify(ok=True)


@app.get("/api/jobs")
def api_jobs():
    with jobs_lock:
        out = [{k: v for k, v in j.items() if k not in ("cancel", "suffix")} for j in jobs.values()]
    out.sort(key=lambda j: j["created"], reverse=True)
    return jsonify(jobs=out, folder=DOWNLOAD_DIR)


@app.post("/api/jobs/<job_id>/cancel")
def api_cancel(job_id):
    with jobs_lock:
        if job_id in jobs:
            jobs[job_id]["cancel"] = True
    return jsonify(ok=True)


@app.delete("/api/jobs/<job_id>")
def api_remove(job_id):
    with jobs_lock:
        jobs.pop(job_id, None)
    return jsonify(ok=True)


@app.post("/api/open")
def api_open():
    data = request.json or {}
    target = None
    if data.get("id"):
        with jobs_lock:
            j = jobs.get(data["id"])
            target = j and j.get("filepath")
    if target and os.path.exists(target):
        if data.get("play"):
            open_path(target)
        elif sys.platform == "win32":
            subprocess.Popen(["explorer", "/select,", os.path.normpath(target)])
        else:
            open_path(os.path.dirname(target))
    else:
        open_path(DOWNLOAD_DIR)
    return jsonify(ok=True)


def open_path(path):
    if sys.platform == "win32":
        os.startfile(path)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


def already_running():
    # Windows lets two servers share a port, which splits requests between them. Refuse to start a second one.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", PORT)) == 0


if __name__ == "__main__":
    if already_running():
        print(f"\n  Tubely is already running at http://localhost:{PORT}. Opening it in your browser.\n"
              f"  To restart it, close the other Tubely window first.\n")
        if "--no-browser" not in sys.argv:
            webbrowser.open(f"http://localhost:{PORT}")
        sys.exit(0)
    print(f"\n  Tubely is running at http://localhost:{PORT}\n  Files are saved to {DOWNLOAD_DIR}\n")
    if "--no-browser" not in sys.argv:
        threading.Timer(1.0, lambda: webbrowser.open(f"http://localhost:{PORT}")).start()
    app.run(host="127.0.0.1", port=PORT, threaded=True)
