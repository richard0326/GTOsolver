import time
import tkinter as tk
from tkinter import ttk, messagebox

import mss
from PIL import Image, ImageTk


class ScreenShareApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Python Screen Share (Monitor Capture)")
        self.geometry("1100x750")

        # state
        self.sct = mss.mss()
        self.running = False
        self.after_id = None
        self.last_photo = None  # keep reference

        self._build_ui()
        self._load_monitors()

        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def _build_ui(self):
        top = ttk.Frame(self, padding=10)
        top.pack(side=tk.TOP, fill=tk.X)

        ttk.Label(top, text="Capture Source").grid(row=0, column=0, sticky="w")
        self.source_cb = ttk.Combobox(top, state="readonly", width=55)
        self.source_cb.grid(row=1, column=0, sticky="we", padx=(0, 10))

        ttk.Label(top, text="Interval (ms)").grid(row=0, column=1, sticky="w")
        self.interval_entry = ttk.Entry(top, width=12)
        self.interval_entry.insert(0, "1000")
        self.interval_entry.grid(row=1, column=1, sticky="w", padx=(0, 10))

        self.refresh_btn = ttk.Button(top, text="Refresh", command=self.on_refresh)
        self.refresh_btn.grid(row=1, column=2, padx=(0, 10))

        self.start_btn = ttk.Button(top, text="Start", command=self.on_start)
        self.start_btn.grid(row=1, column=3, padx=(0, 10))

        self.stop_btn = ttk.Button(top, text="Stop", command=self.on_stop)
        self.stop_btn.grid(row=1, column=4)

        top.columnconfigure(0, weight=1)

        # preview area
        self.preview = ttk.Label(self)
        self.preview.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))

        # status
        self.status = ttk.Label(self, text="Stopped", padding=(10, 0))
        self.status.pack(side=tk.BOTTOM, fill=tk.X)

    def _load_monitors(self):
        """
        mss.sct.monitors:
          [0] = virtual bounding box (all monitors)
          [1..n] = each monitor rect
        """
        monitors = self.sct.monitors
        items = []

        # Show each physical monitor
        for i in range(1, len(monitors)):
            m = monitors[i]
            items.append((i, f"[Screen {i}] {m['width']}x{m['height']}  (left={m['left']}, top={m['top']})"))

        # Optional: all monitors combined (can be huge)
        allm = monitors[0]
        items.insert(0, (0, f"[All Screens] {allm['width']}x{allm['height']}  (left={allm['left']}, top={allm['top']})"))

        self._monitor_items = items
        self.source_cb["values"] = [text for _, text in items]
        self.source_cb.current(0)

    def get_selected_monitor_index(self) -> int:
        idx = self.source_cb.current()
        if idx < 0:
            return 0
        return self._monitor_items[idx][0]

    def get_interval_ms(self) -> int:
        try:
            ms = int(self.interval_entry.get().strip())
            if ms < 50:
                raise ValueError
            return ms
        except Exception:
            raise ValueError("Interval(ms)은 50 이상 정수로 입력해줘. (예: 1000)")

    def on_refresh(self):
        if self.running:
            messagebox.showinfo("Info", "캡처 중에는 Refresh를 하지 않는 걸 추천해. Stop 후 Refresh 해줘.")
            return
        self._load_monitors()

    def on_start(self):
        if self.running:
            return
        try:
            _ = self.get_interval_ms()
        except ValueError as e:
            messagebox.showerror("Invalid interval", str(e))
            return

        self.running = True
        self.status.config(text="Capturing...")
        self._tick()  # capture immediately

    def on_stop(self):
        self.running = False
        self.status.config(text="Stopped")
        if self.after_id is not None:
            try:
                self.after_cancel(self.after_id)
            except Exception:
                pass
            self.after_id = None

    def _tick(self):
        if not self.running:
            return

        try:
            ms = self.get_interval_ms()
            monitor_index = self.get_selected_monitor_index()
            mon = self.sct.monitors[monitor_index]

            raw = self.sct.grab(mon)

            # mss returns BGRA; Pillow expects RGB(A)
            img = Image.frombytes("RGB", (raw.width, raw.height), raw.rgb)

            # Fit to window nicely (like "Uniform")
            # Keep aspect ratio
            max_w = self.preview.winfo_width()
            max_h = self.preview.winfo_height()
            if max_w > 10 and max_h > 10:
                img = self._resize_uniform(img, max_w, max_h)

            photo = ImageTk.PhotoImage(img)
            self.preview.configure(image=photo)
            self.last_photo = photo  # prevent GC

        except Exception as e:
            self.on_stop()
            messagebox.showerror("Capture error", str(e))
            return

        self.after_id = self.after(ms, self._tick)

    @staticmethod
    def _resize_uniform(img: Image.Image, max_w: int, max_h: int) -> Image.Image:
        w, h = img.size
        if w <= 0 or h <= 0:
            return img
        scale = min(max_w / w, max_h / h)
        if scale >= 1.0:
            return img
        new_w = max(1, int(w * scale))
        new_h = max(1, int(h * scale))
        return img.resize((new_w, new_h), Image.BILINEAR)

    def on_close(self):
        self.on_stop()
        try:
            self.sct.close()
        except Exception:
            pass
        self.destroy()


if __name__ == "__main__":
    app = ScreenShareApp()
    app.mainloop()
