import os
import sys
import tkinter as tk
from tkinter import messagebox, filedialog
from tkinter import ttk  
import threading
import yt_dlp
import re  
import urllib.request
import subprocess

try:
    from PIL import Image, ImageTk
    PILLOW_AVAILABLE = True
except ImportError:
    PILLOW_AVAILABLE = False

ICON_PATH = "C:\\Users\\user\\Desktop\\LoderYT\\images.ico" 
DEFAULT_DOWNLOAD_DIR = os.path.join(os.path.expanduser("~"), "Downloads")

current_download_dir = DEFAULT_DOWNLOAD_DIR
download_cancelled = False  
preview_image_tk = None  
last_clipboard_url = ""

def check_clipboard_auto():
    global last_clipboard_url
    try:
        text = root.clipboard_get().strip()
        if "youtube.com" in text or "youtu.be" in text:
            # Полная очистка: убираем привязку ко времени и любой рекламный/делительный мусор
            text = re.sub(r'([&?])t=[0-9smh]+', '', text)
            text = re.sub(r'([&?])(feature|pp|si|index|list)=[^&]+', '', text)
            text = text.rstrip('?&')
            
        if not last_clipboard_url:
            last_clipboard_url = text
        elif ("youtube.com" in text or "youtu.be" in text) and text != last_clipboard_url:
            last_clipboard_url = text
            root.deiconify()
            root.lift()
            root.focus_force()
            url_entry.delete(0, tk.END)
            url_entry.insert(0, text)
            fetch_video_preview()
            root.after(1000, download_video)
    except Exception:
        pass
    root.after(500, check_clipboard_auto)



def update_ytdlp_core():
    try:
        root.after(0, lambda: status_label.config(text="Обновление компонентов YouTube движка...", fg="#3498DB"))
        subprocess.run(
            ["python", "-m", "pip", "install", "-U", "yt-dlp[default]"], 
            stdout=subprocess.DEVNULL, 
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW
        )
        root.after(0, lambda: status_label.config(text="Проверка обновлений движка скачивания...", fg="#3498DB"))
        ydl_opts = {"quiet": True, "nocheckcertificate": True, "check_formats": False}
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.update() 
        root.after(0, lambda: status_label.config(text="Программа готова к работе. Движок обновлен.", fg="#2ECC71"))
    except Exception:
        root.after(0, lambda: status_label.config(text="Программа готова к работе (режим офлайн).", fg="#888888"))


def fetch_video_preview():
    global preview_image_tk
    url = url_entry.get().strip()
    if not url:
        return
    root.after(0, lambda: video_title_label.config(text="Загрузка информации...", fg="#3498DB"))
    def run_fetch():
        global preview_image_tk
        ydl_opts = {"quiet": True, "nocheckcertificate": True}
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                # ЗАЩИТА ОТ None: если имя пустое или сбойное, ставим "Видео YouTube"
                title = info.get("title")
                if not title or title is None:
                    title = "Видео YouTube"
                thumbnail_url = info.get("thumbnail")
            root.after(0, lambda: video_title_label.config(text=title, fg="#FFFFFF"))
            if thumbnail_url and PILLOW_AVAILABLE:
                temp_thumb = os.path.join(current_download_dir, "temp_thumb.jpg")
                urllib.request.urlretrieve(thumbnail_url, temp_thumb)
                img = Image.open(temp_thumb)
                width, height = img.size
                is_shorts = height > width
                window_is_maximized = root.state() == "zoomed" or root.winfo_width() > 1200
                if is_shorts:
                    if window_is_maximized:
                        img.thumbnail((350, 550))
                    else:
                        img.thumbnail((240, 400))
                else:
                    if window_is_maximized:
                        img.thumbnail((700, 400))
                    else:
                        img.thumbnail((450, 250))
                preview_image_tk = ImageTk.PhotoImage(img)
                root.after(0, lambda: preview_image_label.config(image=preview_image_tk, text=""))
                try:
                    os.remove(temp_thumb)
                except:
                    pass
            elif not PILLOW_AVAILABLE:
                root.after(0, lambda: preview_image_label.config(text="Установите Pillow", fg="#888888"))
        except Exception:
            root.after(0, lambda: video_title_label.config(text="Ошибка загрузки инфо", fg="#E74C3C"))
    threading.Thread(target=run_fetch, daemon=True).start()


def on_url_change(event=None):
    root.after(100, fetch_video_preview)
def choose_directory():
    global current_download_dir
    selected_dir = filedialog.askdirectory(initialdir=current_download_dir, title="Выберите папку")
    if selected_dir:
        current_download_dir = selected_dir
        path_entry.config(state=tk.NORMAL)
        path_entry.delete(0, tk.END)
        path_entry.insert(0, current_download_dir)
        path_entry.config(state=tk.DISABLED)

def cancel_download():
    global download_cancelled
    download_cancelled = True
    status_label.config(text="Отмена загрузки...", fg="#E74C3C")
    cancel_button.pack_forget() 

def run_yt_dlp_thread(url, download_dir, fmt, quality):
    def progress_hook(d):
        if download_cancelled:
            raise Exception("Загрузка отменена пользователем")
        if d["status"] == "downloading":
            downloaded = d.get("downloaded_bytes", 0)
            total = d.get("total_bytes") or d.get("total_bytes_estimate", 0)
            if total > 0:
                percent_value = (downloaded / total) * 100
                percent_str = f"{percent_value:.1f}%"
            else:
                percent_str = d.get("_percent_str", "0%").strip()
                clean_percent = re.sub(r"\x1b\[[0-9;]*m", "", percent_str)
                clean_percent = "".join(c for c in clean_percent if c.isdigit() or c == ".")
                try:
                    percent_value = float(clean_percent)
                except ValueError:
                    percent_value = 0
            root.after(0, lambda: update_progress(percent_value, percent_str))

    ydl_opts = {
        "outtmpl": f"{download_dir}/%(title)s.%(ext)s",
        "format": fmt,
        "progress_hooks": [progress_hook],
        "nocheckcertificate": True,
        "quiet": True,
        "no_warnings": True,
    }
    if quality == "Только аудио (MP3)":
        ydl_opts["postprocessors"] = [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "192",
        }]
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
        root.after(0, success_finish)
    except Exception as e:
        if "Загрузка отменена пользователем" in str(e):
            root.after(0, cancel_finish)
        else:
            root.after(0, lambda: error_finish(str(e)))

def download_video():
    global download_cancelled
    url = url_entry.get().strip()
    if not url:
        messagebox.showerror("Ошибка", "Пожалуйста, введите ссылку на видео!")
        return
    download_dir = current_download_dir
    download_cancelled = False  
    download_button.config(state=tk.DISABLED, text="Загрузка...", bg="#4A4A4A")
    cancel_button.pack(side=tk.RIGHT, fill=tk.Y, padx=(10, 0)) 
    progress_bar["value"] = 0
    status_label.config(text="Подключение к YouTube...", fg="#3498DB")
    quality = quality_var.get()
    if quality == "1080p (Максимум)":
        fmt = "bestvideo[ext=mp4][height<=1080]+bestaudio[ext=m4a]/best[ext=mp4]/best"
    elif quality == "720p (Хорошее)":
        fmt = "bestvideo[ext=mp4][height<=720]+bestaudio[ext=m4a]/best[ext=mp4][height<=720]/best"
    elif quality == "480p (Экономия)":
        fmt = "bestvideo[ext=mp4][height<=480]+bestaudio[ext=m4a]/best[ext=mp4][height<=480]/best"
    else:  
        fmt = "bestaudio/best"
    threading.Thread(target=run_yt_dlp_thread, args=(url, download_dir, fmt, quality), daemon=True).start()

def update_progress(val, text_percent):
    progress_bar["value"] = val
    status_label.config(text=f"Скачивание: {text_percent}", fg="#3498DB")

def reset_ui_buttons():
    download_button.config(state=tk.NORMAL, text="Скачать видео", bg="#4CAF50")
    cancel_button.pack_forget() 

def success_finish():
    progress_bar["value"] = 100
    reset_ui_buttons()
    status_label.config(text="Готово! Видео успешно сохранено.", fg="#2ECC71")
    messagebox.showinfo("Успех", f"Видео скачано в папку:\n{current_download_dir}")
    clear_text()

def cancel_finish():
    progress_bar["value"] = 0
    reset_ui_buttons()
    status_label.config(text="Загрузка была отменена.", fg="#E74C3C")
    messagebox.showwarning("Отмена", "Вы прервали скачивание видео.")

def error_finish(error_msg):
    progress_bar["value"] = 0
    reset_ui_buttons()
    if "ffmpeg" in error_msg.lower():
        friendly_err = "Требуется FFmpeg для склейки качества или конвертации в MP3."
    else:
        friendly_err = error_msg
    status_label.config(text="Произошла ошибка во время скачивания.", fg="#E74C3C")
    messagebox.showerror("Ошибка", f"Не удалось скачать видео:\n{friendly_err}")

def clear_text():
    url_entry.delete(0, tk.END)
    url_entry.focus()
    preview_image_label.config(image="", text="")
    video_title_label.config(text="")

def paste_click():
    try:
        text = root.clipboard_get()
        if "youtube.com" in text or "youtu.be" in text:
            url_entry.delete(0, tk.END)
            url_entry.insert(0, text)
            status_label.config(text="Ссылка успешно вставлена из буфера", fg="#2ECC71")
            fetch_video_preview()
    except tk.TclError:
        pass
root = tk.Tk()
root.title("YouTube Downloader")
root.geometry("950x600")  
root.minsize(750, 550)    
root.resizable(True, True) 
root.configure(bg="#1E1E1E")

style = ttk.Style()
style.theme_use("default")
style.configure("Horizontal.TProgressbar", background="#007ACC", troughcolor="#2D2D2D", bordercolor="#1E1E1E", lightcolor="#007ACC", darkcolor="#007ACC")

if ICON_PATH and os.path.exists(ICON_PATH):
    try:
        if ICON_PATH.lower().endswith(".ico"):
            root.iconbitmap(ICON_PATH)
        else:
            img = tk.PhotoImage(file=ICON_PATH)
            root.iconphoto(False, img)
    except Exception:
        pass

main_frame = tk.Frame(root, bg="#1E1E1E", padx=20, pady=15)
main_frame.pack(fill=tk.BOTH, expand=True)

title_label = tk.Label(main_frame, text="Вставьте ссылку на YouTube видео", font=("Segoe UI", 11, "bold"), bg="#1E1E1E", fg="#FFFFFF")
title_label.pack(anchor="w", pady=(0, 5))

input_frame = tk.Frame(main_frame, bg="#1E1E1E")
input_frame.pack(fill=tk.X, pady=(0, 10))

url_entry = tk.Entry(input_frame, font=("Segoe UI", 11), bg="#2D2D2D", fg="#FFFFFF", insertbackground="#FFFFFF", bd=1, relief=tk.SOLID)
url_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=6)
url_entry.focus()

url_entry.bind("<Return>", on_url_change)
url_entry.bind("<Control-v>", on_url_change)
url_entry.bind("<Control-V>", on_url_change)

paste_button = tk.Button(input_frame, text="Вставить", font=("Segoe UI", 10, "bold"), bg="#007ACC", fg="#FFFFFF", activebackground="#0062A3", activeforeground="#FFFFFF", bd=0, cursor="hand2", padx=15, command=paste_click)
paste_button.pack(side=tk.RIGHT, fill=tk.Y, padx=(10, 0))

clear_button = tk.Button(input_frame, text="Очистить", font=("Segoe UI", 10), bg="#333333", fg="#CCCCCC", activebackground="#444444", activeforeground="#FFFFFF", bd=0, cursor="hand2", padx=15, command=clear_text)
clear_button.pack(side=tk.RIGHT, fill=tk.Y, padx=(10, 0))

preview_frame = tk.LabelFrame(main_frame, text=" Информация о видео ", font=("Segoe UI", 10, "bold"), bg="#1E1E1E", fg="#888888", bd=1, relief=tk.SOLID, padx=15, pady=15)
preview_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 15))

preview_image_label = tk.Label(preview_frame, bg="#2D2D2D")
preview_image_label.pack(side=tk.LEFT, padx=(0, 15), anchor="n")

video_title_label = tk.Label(preview_frame, text="", font=("Segoe UI", 14, "bold"), bg="#1E1E1E", fg="#FFFFFF", justify=tk.LEFT, anchor="nw")
video_title_label.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

def adjust_title_wrap(event):
    new_width = event.width - preview_image_label.winfo_width() - 60
    if event.width > 1200:
        video_title_label.config(font=("Segoe UI", 18, "bold"))
    else:
        video_title_label.config(font=("Segoe UI", 14, "bold"))
    if new_width > 100:
        video_title_label.config(wraplength=new_width)

preview_frame.bind("<Configure>", adjust_title_wrap)

settings_frame = tk.Frame(main_frame, bg="#1E1E1E")
settings_frame.pack(fill=tk.X, pady=(0, 15))

folder_subframe = tk.Frame(settings_frame, bg="#1E1E1E")
folder_subframe.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 15))

path_title_label = tk.Label(folder_subframe, text="Папка для сохранения", font=("Segoe UI", 11, "bold"), bg="#1E1E1E", fg="#FFFFFF")
path_title_label.pack(anchor="w", pady=(0, 5))

path_inner_frame = tk.Frame(folder_subframe, bg="#1E1E1E")
path_inner_frame.pack(fill=tk.X)

path_entry = tk.Entry(path_inner_frame, font=("Segoe UI", 10), bg="#FFFFFF", fg="#000000", disabledbackground="#FFFFFF", disabledforeground="#000000", bd=1, relief=tk.SOLID)
path_entry.insert(0, current_download_dir)
path_entry.config(state=tk.DISABLED)
path_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=5)

browse_button = tk.Button(path_inner_frame, text="Обзор...", font=("Segoe UI", 10), bg="#444444", fg="#FFFFFF", activebackground="#555555", activeforeground="#FFFFFF", bd=0, cursor="hand2", padx=10, command=choose_directory)
browse_button.pack(side=tk.RIGHT, fill=tk.Y, padx=(5, 0))

quality_subframe = tk.Frame(settings_frame, bg="#1E1E1E")
quality_subframe.pack(side=tk.RIGHT, fill=tk.Y)

quality_title_label = tk.Label(quality_subframe, text="Качество", font=("Segoe UI", 11, "bold"), bg="#1E1E1E", fg="#FFFFFF")
quality_title_label.pack(anchor="w", pady=(0, 5))

quality_var = tk.StringVar(root)
quality_options = ["1080p (Максимум)", "720p (Хорошее)", "480p (Экономия)", "Только аудио (MP3)"]
quality_var.set(quality_options)

quality_combobox = tk.OptionMenu(quality_subframe, quality_var, *quality_options)
quality_combobox.config(font=("Segoe UI", 10), bg="#FFFFFF", fg="#000000", activebackground="#E0E0E0", activeforeground="#000000", bd=1, relief=tk.SOLID, width=18, highlightthickness=0)
quality_combobox["menu"].config(bg="#FFFFFF", fg="#000000", activebackground="#007ACC", activeforeground="#FFFFFF", font=("Segoe UI", 10))
quality_combobox.pack(ipady=2)

progress_bar = ttk.Progressbar(main_frame, orient="horizontal", length=200, mode="determinate", style="Horizontal.TProgressbar")
progress_bar.pack(fill=tk.X, pady=(15, 15))

bottom_frame = tk.Frame(main_frame, bg="#1E1E1E")
bottom_frame.pack(fill=tk.X, pady=(0, 5))

buttons_center_frame = tk.Frame(bottom_frame, bg="#1E1E1E")
buttons_center_frame.pack(anchor="center")

download_button = tk.Button(buttons_center_frame, text="Скачать видео", font=("Segoe UI", 11, "bold"), bg="#4CAF50", fg="#FFFFFF", activebackground="#45a049", activeforeground="#FFFFFF", bd=0, cursor="hand2", padx=35, pady=8, command=download_video)
download_button.pack(side=tk.LEFT)

cancel_button = tk.Button(buttons_center_frame, text="Отмена", font=("Segoe UI", 11, "bold"), bg="#D32F2F", fg="#FFFFFF", activebackground="#B71C1C", activeforeground="#FFFFFF", bd=0, cursor="hand2", padx=20, pady=8, command=cancel_download)

status_label = tk.Label(main_frame, text="", font=("Segoe UI", 10), bg="#1E1E1E", fg="#888888")
status_label.pack(anchor="center", pady=(10, 0))

root.after(500, check_clipboard_auto)
threading.Thread(target=update_ytdlp_core, daemon=True).start()

root.mainloop()


