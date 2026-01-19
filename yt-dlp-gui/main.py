#!/usr/bin/env python3

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib

import subprocess
import threading
import re


PROGRESS_RE = re.compile(
    r"\[download\]\s+(\d+\.\d+)%.*?at\s+([\w\.\/]+).*?ETA\s+([\w:]+)"
)


class YTDLP_GUI(Gtk.Window):
    def __init__(self):
        super().__init__(title="YT-dlp-GUI")
        self.set_border_width(10)
        self.set_default_size(600, 400)

        self.settings = Gtk.Settings.get_default()

        main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.add(main_box)

        # ── Theme Toggle ─────────────────────
        theme_box = Gtk.Box(spacing=10)
        theme_label = Gtk.Label(label="Dark Theme")
        self.theme_switch = Gtk.Switch()
        self.theme_switch.connect("state-set", self.on_theme_toggle)
        theme_box.pack_start(theme_label, False, False, 0)
        theme_box.pack_start(self.theme_switch, False, False, 0)
        main_box.pack_start(theme_box, False, False, 0)

        # ── URL Entry ────────────────────────
        url_box = Gtk.Box(spacing=10)
        url_label = Gtk.Label(label="URL:")
        self.url_entry = Gtk.Entry()
        self.url_entry.set_placeholder_text("Paste video or playlist URL here")
        url_box.pack_start(url_label, False, False, 0)
        url_box.pack_start(self.url_entry, True, True, 0)
        main_box.pack_start(url_box, False, False, 0)

        # ── Video / Audio ────────────────────
        type_box = Gtk.Box(spacing=10)
        self.video_radio = Gtk.RadioButton.new_with_label_from_widget(None, "Video")
        self.audio_radio = Gtk.RadioButton.new_with_label_from_widget(
            self.video_radio, "Audio"
        )
        type_box.pack_start(self.video_radio, False, False, 0)
        type_box.pack_start(self.audio_radio, False, False, 0)
        main_box.pack_start(type_box, False, False, 0)

        # ── Format Selectors (simple for now) ─
        format_box = Gtk.Box(spacing=10)

        self.resolution_combo = Gtk.ComboBoxText()
        self.resolution_combo.append_text("Best")
        self.resolution_combo.append_text("1080p")
        self.resolution_combo.append_text("720p")
        self.resolution_combo.set_active(0)

        self.codec_combo = Gtk.ComboBoxText()
        self.codec_combo.append_text("mp4")
        self.codec_combo.append_text("webm")
        self.codec_combo.set_active(0)

        format_box.pack_start(Gtk.Label(label="Resolution"), False, False, 0)
        format_box.pack_start(self.resolution_combo, False, False, 0)
        format_box.pack_start(Gtk.Label(label="Codec"), False, False, 0)
        format_box.pack_start(self.codec_combo, False, False, 0)
        main_box.pack_start(format_box, False, False, 0)

        # ── Download Button ──────────────────
        self.download_button = Gtk.Button(label="Download")
        self.download_button.connect("clicked", self.on_download_clicked)
        main_box.pack_start(self.download_button, False, False, 0)

        # ── Progress Bar ─────────────────────
        self.progress_bar = Gtk.ProgressBar()
        self.progress_bar.set_show_text(True)
        main_box.pack_start(self.progress_bar, False, False, 0)

    # ── Callbacks ───────────────────────────
    def on_theme_toggle(self, switch, state):
        self.settings.set_property(
            "gtk-application-prefer-dark-theme", state
        )

    def on_download_clicked(self, button):
        url = self.url_entry.get_text().strip()
        if not url:
            self.progress_bar.set_text("Please enter a URL")
            return

        self.download_button.set_sensitive(False)
        self.progress_bar.set_fraction(0.0)
        self.progress_bar.set_text("Starting yt-dlp...")

        thread = threading.Thread(
            target=self.run_ytdlp, args=(url,), daemon=True
        )
        thread.start()

    # ── yt-dlp Logic ────────────────────────
    def run_ytdlp(self, url):
        cmd = ["yt-dlp", "--newline", "--progress"]

        if self.audio_radio.get_active():
            cmd += [
                "-x",
                "--audio-format", "mp3",
                "--embed-thumbnail",
                "--add-metadata",
            ]
        else:
            codec = self.codec_combo.get_active_text()
            if codec:
                cmd += ["-f", f"bv*+ba/best"]

        cmd.append(url)

        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )

        for line in process.stdout:
            self.handle_output(line.strip())

        process.wait()
        GLib.idle_add(self.download_finished)

    def handle_output(self, line):
        match = PROGRESS_RE.search(line)
        if match:
            percent = float(match.group(1))
            speed = match.group(2)
            eta = match.group(3)

            GLib.idle_add(
                self.update_progress,
                percent / 100.0,
                f"{percent:.1f}% • {speed} • ETA {eta}",
            )

    def update_progress(self, fraction, text):
        self.progress_bar.set_fraction(fraction)
        self.progress_bar.set_text(text)

    def download_finished(self):
        self.progress_bar.set_fraction(1.0)
        self.progress_bar.set_text("Download complete")
        self.download_button.set_sensitive(True)


def main():
    win = YTDLP_GUI()
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
