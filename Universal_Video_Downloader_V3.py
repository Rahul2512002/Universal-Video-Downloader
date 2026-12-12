import os
import sys
import json
import queue
import threading
import subprocess
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from datetime import datetime
from urllib.request import urlopen
from io import BytesIO

import yt_dlp

try:
    from PIL import Image, ImageTk
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False


APP_TITLE = "Universal Video Downloader V3"
if getattr(sys, "frozen", False):
    FFMPEG_BIN = os.path.join(os.path.dirname(sys.executable), "ffmpeg")
else:
    FFMPEG_BIN = r"D:\\ffmpeg-master-latest-win64-gpl\\ffmpeg-master-latest-win64-gpl\\bin"
DEFAULT_FOLDER = os.path.join(os.path.expanduser("~"), "Downloads")
HISTORY_FILE = os.path.join(os.path.expanduser("~"), "video_downloader_history.json")


class DownloaderApp:
    def __init__(self, root):
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry("1050x760")
        self.root.minsize(900, 650)
        self.root.configure(bg="#101827")

        self.download_folder = DEFAULT_FOLDER
        os.makedirs(self.download_folder, exist_ok=True)

        self.ui_queue = queue.Queue()
        self.jobs = []
        self.worker_thread = None
        self.cancel_event = threading.Event()
        self.is_downloading = False
        self.preview_image = None
        self.current_preview_url = None
        self.history = self.load_history()

        self.quality_var = tk.StringVar(value="Best available")
        self.status_var = tk.StringVar(value="Ready")
        self.folder_var = tk.StringVar(value=self.download_folder)
        self.progress_var = tk.DoubleVar(value=0)
        self.speed_var = tk.StringVar(value="Speed: —")
        self.eta_var = tk.StringVar(value="Time remaining: —")
        self.preview_title_var = tk.StringVar(value="Add a video URL and select Preview")
        self.preview_detail_var = tk.StringVar(value="Video information will appear here.")
        self.build_ui()
        self.root.after(100, self.process_ui_queue)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def build_ui(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(
            "TCombobox",
            fieldbackground="#1e293b",
            background="#334155",
            foreground="#f8fafc",
            arrowcolor="#f8fafc"
        )
        style.configure(
            "Horizontal.TProgressbar",
            troughcolor="#263449",
            background="#22c55e",
            bordercolor="#263449",
            lightcolor="#22c55e",
            darkcolor="#22c55e"
        )

        header = tk.Frame(self.root, bg="#101827")
        header.pack(fill="x", padx=26, pady=(22, 12))
        tk.Label(
            header, text="UNIVERSAL VIDEO DOWNLOADER",
            bg="#101827", fg="#60a5fa",
            font=("Segoe UI", 23, "bold")
        ).pack(anchor="w")
        tk.Label(
            header, text="Free desktop downloader • powered by yt-dlp and FFmpeg",
            bg="#101827", fg="#94a3b8", font=("Segoe UI", 10)
        ).pack(anchor="w", pady=(4, 0))

        main = tk.Frame(self.root, bg="#101827")
        main.pack(fill="both", expand=True, padx=26, pady=10)

        url_card = self.card(main)
        url_card.pack(fill="x", pady=(0, 12))
        tk.Label(url_card, text="VIDEO URL", bg="#1b2738", fg="#cbd5e1",
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=16, pady=(13, 5))
        url_row = tk.Frame(url_card, bg="#1b2738")
        url_row.pack(fill="x", padx=16, pady=(0, 12))
        self.url_entry = tk.Entry(
            url_row, bg="#0f172a", fg="#f8fafc", insertbackground="white",
            relief="flat", font=("Segoe UI", 11)
        )
        self.url_entry.pack(side="left", fill="x", expand=True, ipady=10)
        self.url_entry.bind("<Return>", lambda _e: self.add_to_queue())
        self.make_button(url_row, "Preview", self.preview_video, "#475569").pack(side="left", padx=(8, 0))
        self.make_button(url_row, "Add to queue", self.add_to_queue, "#2563eb").pack(side="left", padx=(8, 0))

        preview_card = self.card(main)
        preview_card.pack(fill="x", pady=(0, 12))
        tk.Label(preview_card, text="VIDEO PREVIEW", bg="#1b2738", fg="#cbd5e1",
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=16, pady=(12, 7))
        preview_row = tk.Frame(preview_card, bg="#1b2738")
        preview_row.pack(fill="x", padx=16, pady=(0, 13))
        self.thumbnail_label = tk.Label(
            preview_row, text="Thumbnail\npreview", width=23, height=7,
            bg="#0f172a", fg="#64748b", font=("Segoe UI", 10)
        )
        self.thumbnail_label.pack(side="left", padx=(0, 14))
        preview_text = tk.Frame(preview_row, bg="#1b2738")
        preview_text.pack(side="left", fill="both", expand=True)
        tk.Label(preview_text, textvariable=self.preview_title_var, bg="#1b2738",
                 fg="#f8fafc", font=("Segoe UI", 13, "bold"),
                 wraplength=700, justify="left").pack(anchor="w", pady=(5, 7))
        tk.Label(preview_text, textvariable=self.preview_detail_var, bg="#1b2738",
                 fg="#94a3b8", font=("Segoe UI", 10),
                 wraplength=700, justify="left").pack(anchor="w")

        controls = self.card(main)
        controls.pack(fill="x", pady=(0, 12))
        control_row = tk.Frame(controls, bg="#1b2738")
        control_row.pack(fill="x", padx=16, pady=13)
        tk.Label(control_row, text="QUALITY", bg="#1b2738", fg="#cbd5e1",
                 font=("Segoe UI", 9, "bold")).pack(side="left")
        quality = ttk.Combobox(
            control_row, textvariable=self.quality_var, state="readonly",
            values=["Best available", "2160p (4K)", "1440p", "1080p", "720p",
                    "480p", "360p", "Audio only"],
            width=17
        )
        quality.pack(side="left", padx=(9, 20), ipady=4)
        tk.Label(control_row, text="SAVE TO", bg="#1b2738", fg="#cbd5e1",
                 font=("Segoe UI", 9, "bold")).pack(side="left")
        tk.Label(control_row, textvariable=self.folder_var, bg="#1b2738",
                 fg="#94a3b8", font=("Segoe UI", 9),
                 anchor="w").pack(side="left", padx=9, fill="x", expand=True)
        self.make_button(control_row, "Choose folder", self.choose_folder, "#475569").pack(side="right")

        queue_card = self.card(main)
        queue_card.pack(fill="both", expand=True, pady=(0, 12))
        queue_header = tk.Frame(queue_card, bg="#1b2738")
        queue_header.pack(fill="x", padx=16, pady=(12, 6))
        tk.Label(queue_header, text="DOWNLOAD QUEUE", bg="#1b2738", fg="#cbd5e1",
                 font=("Segoe UI", 9, "bold")).pack(side="left")
        self.queue_count = tk.Label(queue_header, text="0 items", bg="#1b2738",
                                    fg="#94a3b8", font=("Segoe UI", 9))
        self.queue_count.pack(side="right")
        list_frame = tk.Frame(queue_card, bg="#1b2738")
        list_frame.pack(fill="both", expand=True, padx=16, pady=(0, 10))
        self.queue_list = tk.Listbox(
            list_frame, height=5, bg="#0f172a", fg="#e2e8f0",
            selectbackground="#1d4ed8", relief="flat",
            font=("Segoe UI", 9), activestyle="none"
        )
        self.queue_list.pack(side="left", fill="both", expand=True)
        scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=self.queue_list.yview)
        scrollbar.pack(side="right", fill="y")
        self.queue_list.configure(yscrollcommand=scrollbar.set)

        queue_buttons = tk.Frame(queue_card, bg="#1b2738")
        queue_buttons.pack(fill="x", padx=16, pady=(0, 12))
        self.make_button(queue_buttons, "Remove selected", self.remove_selected, "#475569").pack(side="left")
        self.make_button(queue_buttons, "Clear queue", self.clear_queue, "#475569").pack(side="left", padx=8)
        self.start_button = self.make_button(queue_buttons, "Start downloads", self.start_downloads, "#16a34a")
        self.start_button.pack(side="right")
        self.cancel_button = self.make_button(queue_buttons, "Cancel", self.cancel_downloads, "#b91c1c")
        self.cancel_button.pack(side="right", padx=8)
        self.cancel_button.configure(state="disabled")

        bottom = self.card(main)
        bottom.pack(fill="x")
        bottom_inner = tk.Frame(bottom, bg="#1b2738")
        bottom_inner.pack(fill="x", padx=16, pady=13)
        tk.Label(bottom_inner, textvariable=self.status_var, bg="#1b2738",
                 fg="#e2e8f0", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        ttk.Progressbar(bottom_inner, variable=self.progress_var, maximum=100,
                        style="Horizontal.TProgressbar").pack(fill="x", pady=9)
        metrics = tk.Frame(bottom_inner, bg="#1b2738")
        metrics.pack(fill="x")
        tk.Label(metrics, textvariable=self.speed_var, bg="#1b2738",
                 fg="#94a3b8", font=("Segoe UI", 9)).pack(side="left")
        tk.Label(metrics, textvariable=self.eta_var, bg="#1b2738",
                 fg="#94a3b8", font=("Segoe UI", 9)).pack(side="right")

        tk.Label(main, text="Only download videos you own or are permitted to save. Platform restrictions may apply.",
                 bg="#101827", fg="#64748b", font=("Segoe UI", 8)).pack(anchor="w", pady=(8, 0))

    def card(self, parent):
        return tk.Frame(parent, bg="#1b2738", highlightthickness=1,
                        highlightbackground="#29384d")

    def make_button(self, parent, text, command, color):
        return tk.Button(
            parent, text=text, command=command, bg=color, fg="white",
            activebackground=color, activeforeground="white",
            relief="flat", bd=0, padx=14, pady=9,
            font=("Segoe UI", 9, "bold"), cursor="hand2"
        )

    def choose_folder(self):
        folder = filedialog.askdirectory(initialdir=self.download_folder)
        if folder:
            self.download_folder = folder
            self.folder_var.set(folder)

    def add_to_queue(self):
        url = self.url_entry.get().strip()
        if not url:
            messagebox.showwarning("Missing URL", "Paste a video URL first.")
            return
        if not url.lower().startswith(("http://", "https://")):
            messagebox.showwarning("Invalid URL", "Enter a complete URL beginning with http:// or https://.")
            return
        if any(job["url"] == url for job in self.jobs):
            messagebox.showinfo("Already queued", "That URL is already in the queue.")
            return
        self.jobs.append({"url": url, "title": "Waiting for information", "state": "Queued"})
        self.refresh_queue()
        self.url_entry.delete(0, "end")
        self.status_var.set("URL added to queue.")

    def refresh_queue(self):
        self.queue_list.delete(0, "end")
        for i, job in enumerate(self.jobs, 1):
            self.queue_list.insert("end", f"{i}. [{job['state']}] {job['title']} — {job['url']}")
        self.queue_count.configure(text=f"{len(self.jobs)} items")

    def remove_selected(self):
        selection = self.queue_list.curselection()
        if not selection:
            return
        if self.is_downloading:
            messagebox.showinfo("Download running", "Cancel the current queue before removing items.")
            return
        del self.jobs[selection[0]]
        self.refresh_queue()

    def clear_queue(self):
        if self.is_downloading:
            messagebox.showinfo("Download running", "Cancel the current queue before clearing it.")
            return
        self.jobs.clear()
        self.refresh_queue()

    def quality_format(self):
        quality = self.quality_var.get()
        limits = {
            "2160p (4K)": 2160, "1440p": 1440, "1080p": 1080,
            "720p": 720, "480p": 480, "360p": 360
        }
        if quality == "Audio only":
            return "bestaudio/best", True
        if quality in limits:
            height = limits[quality]
            return f"bestvideo[height<={height}]+bestaudio/best[height<={height}]", False
        return "bestvideo+bestaudio/best", False

    def base_options(self):
        options = {
            "quiet": True,
            "no_warnings": False,
            "noplaylist": True,
            "windowsfilenames": True,
            "ffmpeg_location": FFMPEG_BIN if os.path.isdir(FFMPEG_BIN) else None,
            "js_runtimes": {"node": {}},
            "socket_timeout": 30,
        }
        if not options["ffmpeg_location"]:
            options.pop("ffmpeg_location")
        return options

    def preview_video(self):
        url = self.url_entry.get().strip()
        if not url:
            messagebox.showwarning("Missing URL", "Paste a video URL first.")
            return
        self.status_var.set("Getting video information...")
        threading.Thread(target=self.preview_worker, args=(url,), daemon=True).start()

    def preview_worker(self, url):
        try:
            opts = self.base_options()
            opts.update({"skip_download": True, "extract_flat": False})
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=False)
            if info.get("_type") == "playlist":
                entries = info.get("entries") or []
                info = next((entry for entry in entries if entry), info)
            title = info.get("title") or "Untitled video"
            duration = info.get("duration")
            duration_text = self.format_duration(duration)
            uploader = info.get("uploader") or info.get("channel") or "Unknown creator"
            resolution = info.get("resolution") or "Available formats vary"
            thumbnail = info.get("thumbnail")
            self.ui_queue.put(("preview", title, f"{uploader} • {duration_text} • {resolution}", thumbnail))
        except Exception as exc:
            self.ui_queue.put(("status", f"Preview failed: {exc}"))

    @staticmethod
    def format_duration(seconds):
        if seconds is None:
            return "Duration unknown"
        seconds = int(seconds)
        return f"{seconds // 3600:02d}:{(seconds % 3600) // 60:02d}:{seconds % 60:02d}"

    def fetch_thumbnail(self, url):
        if not url:
            self.ui_queue.put(("thumbnail_error", "No thumbnail"))
            return
        if not PIL_AVAILABLE:
            self.ui_queue.put(("thumbnail_error", "Install Pillow\nfor thumbnails"))
            return
        try:
            with urlopen(url, timeout=12) as response:
                raw = response.read(5 * 1024 * 1024)
            self.ui_queue.put(("thumbnail", raw))
        except Exception:
            self.ui_queue.put(("thumbnail_error", "Thumbnail unavailable"))

    def start_downloads(self):
        if self.is_downloading:
            return
        if not self.jobs:
            messagebox.showinfo("Empty queue", "Add at least one video URL.")
            return
        self.cancel_event.clear()
        self.is_downloading = True
        self.start_button.configure(state="disabled")
        self.cancel_button.configure(state="normal")
        self.worker_thread = threading.Thread(target=self.download_worker, daemon=True)
        self.worker_thread.start()

    def cancel_downloads(self):
        if self.is_downloading:
            self.cancel_event.set()
            self.status_var.set("Cancellation requested...")

    def download_worker(self):
        fmt, audio_only = self.quality_format()
        remaining_jobs = list(self.jobs)
        for job in remaining_jobs:
            if self.cancel_event.is_set():
                break
            job["state"] = "Downloading"
            self.ui_queue.put(("queue",))
            self.ui_queue.put(("status", f"Preparing: {job['title']}"))
            opts = self.base_options()
            opts.update({
                "format": fmt,
                "outtmpl": os.path.join(self.download_folder, "%(title).150s [%(id)s].%(ext)s"),
                "progress_hooks": [self.progress_hook],
                "continuedl": True,
                "overwrites": False,
                "merge_output_format": "mp4",
                "postprocessors": ([{
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "192"
                }] if audio_only else []),
            })
            try:
                with yt_dlp.YoutubeDL(opts) as ydl:
                    info = ydl.extract_info(job["url"], download=True)
                job["title"] = info.get("title") or job["title"]
                job["state"] = "Completed"
                self.save_history(job["url"], job["title"], "Completed")
                self.ui_queue.put(("status", f"Completed: {job['title']}"))
            except Exception as exc:
                if self.cancel_event.is_set():
                    job["state"] = "Cancelled"
                    self.ui_queue.put(("status", "Download cancelled."))
                else:
                    job["state"] = "Failed"
                    self.save_history(job["url"], job["title"], f"Failed: {exc}")
                    self.ui_queue.put(("status", f"Failed: {exc}"))
            self.ui_queue.put(("queue",))
        self.ui_queue.put(("finished",))

    def progress_hook(self, data):
        if self.cancel_event.is_set():
            raise Exception("Download cancelled by user")
        if data.get("status") == "downloading":
            total = data.get("total_bytes") or data.get("total_bytes_estimate")
            downloaded = data.get("downloaded_bytes", 0)
            percent = (downloaded / total * 100) if total else 0
            speed = data.get("speed")
            eta = data.get("eta")
            speed_text = f"Speed: {speed / 1024 / 1024:.2f} MB/s" if speed else "Speed: —"
            eta_text = f"Time remaining: {self.format_duration(eta)}" if eta is not None else "Time remaining: —"
            self.ui_queue.put(("progress", percent, speed_text, eta_text))
        elif data.get("status") == "finished":
            self.ui_queue.put(("progress", 100, "Speed: —", "Processing / merging..."))

    def process_ui_queue(self):
        try:
            while True:
                item = self.ui_queue.get_nowait()
                kind = item[0]
                if kind == "status":
                    self.status_var.set(item[1])
                elif kind == "progress":
                    self.progress_var.set(item[1])
                    self.speed_var.set(item[2])
                    self.eta_var.set(item[3])
                elif kind == "preview":
                    _, title, details, thumbnail = item
                    self.preview_title_var.set(title)
                    self.preview_detail_var.set(details)
                    self.status_var.set("Video information loaded.")
                    threading.Thread(target=self.fetch_thumbnail, args=(thumbnail,), daemon=True).start()
                elif kind == "thumbnail":
                    raw = item[1]
                    image = Image.open(BytesIO(raw))
                    image.thumbnail((230, 125))
                    self.preview_image = ImageTk.PhotoImage(image)
                    self.thumbnail_label.configure(image=self.preview_image, text="")
                elif kind == "thumbnail_error":
                    self.preview_image = None
                    self.thumbnail_label.configure(image="", text=item[1])
                elif kind == "queue":
                    self.refresh_queue()
                elif kind == "finished":
                    self.is_downloading = False
                    self.start_button.configure(state="normal")
                    self.cancel_button.configure(state="disabled")
                    self.progress_var.set(0 if self.cancel_event.is_set() else 100)
                    self.speed_var.set("Speed: —")
                    self.eta_var.set("Time remaining: —")
                    if self.cancel_event.is_set():
                        self.status_var.set("Queue stopped.")
                    else:
                        self.status_var.set("Queue finished.")
                    self.refresh_queue()
        except queue.Empty:
            pass
        self.root.after(100, self.process_ui_queue)

    def load_history(self):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as file:
                data = json.load(file)
                return data if isinstance(data, list) else []
        except (OSError, json.JSONDecodeError):
            return []

    def save_history(self, url, title, status):
        self.history.append({
            "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "title": title,
            "url": url,
            "status": status
        })
        try:
            with open(HISTORY_FILE, "w", encoding="utf-8") as file:
                json.dump(self.history[-500:], file, indent=2, ensure_ascii=False)
        except OSError:
            pass

    def on_close(self):
        if self.is_downloading:
            if not messagebox.askyesno("Exit", "A download is running. Cancel it and exit?"):
                return
            self.cancel_event.set()
        self.root.destroy()


if __name__ == "__main__":
    missing = []
    try:
        import yt_dlp  # noqa: F401
    except ImportError:
        missing.append("yt-dlp")
    if missing:
        print("Install required package:", ", ".join(missing))
        print("Run: python -m pip install -U yt-dlp")
        input("Press Enter to exit...")
        sys.exit(1)

    root = tk.Tk()
    app = DownloaderApp(root)
    root.mainloop()
