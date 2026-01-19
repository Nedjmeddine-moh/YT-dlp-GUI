#!/usr/bin/env python3

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib

import subprocess
import threading
import re
import os
import signal
import platform

# ─────────────────────────────────────────────
IS_WINDOWS = platform.system() == "Windows"

PROGRESS_RE = re.compile(
    r"\[download\]\s+(\d+\.\d+)%.*?at\s+([\w\.\/]+).*?ETA\s+([\w:]+)"
)


class YTDLPGUI(Gtk.Window):
    def __init__(self):
        super().__init__(title="YT-dlp-GUI")
        self.set_border_width(10)
        self.set_default_size(650, 450)

        self.settings = Gtk.Settings.get_default()
        self.process = None
        self.paused = False

        main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.add(main_box)

        # ── Theme toggle ──────────────────────
        theme_box = Gtk.Box(spacing=10)
        theme_label = Gtk.Label(label="Dark Theme")
        self.theme_switch = Gtk.Switch()
        self.theme_switch.connect("state-set", self.on_theme_toggle)
        theme_box.pack_start(theme_label, False, False, 0)
        theme_box.pack_start(self.theme_switch, False, False, 0)
        main_box.pack_start(theme_box, False, False, 0)

        # ── URL entry ─────────────────────────
        url_box = Gtk.Box(spacing=10)
        url_label = Gtk.Label(label="URL:")
        self.url_entry = Gtk.Entry()
        self.url_entry.set_placeholder_text("Paste video or playlist URL")
        url_box.pack_start(url_label, False, False, 0)
        url_box.pack_start(self.url_entry, True, True, 0)
        main_box.pack_start(url_box, False, False, 0)

        # ── Save location ─────────────────────
        path_box = Gtk.Box(spacing=10)
        path_label = Gtk.Label(label="Save to:")
        self.path_chooser = Gtk.FileChooserButton(
            title="Select download folder",
            action=Gtk.FileChooserAction.SELECT_FOLDER,
        )
        self.path_chooser.set_filename(os.path.expanduser("~"))
        path_box.pack_start(path_label, False, False, 0)
        path_box.pack_start(self.path_chooser, True, True, 0)
        main_box.pack_start(path_box, False, False, 0)

        # ── Video / Audio ─────────────────────
        type_box = Gtk.Box(spacing=10)
        self.video_radio = Gtk.RadioButton.new_with_label_from_widget(None, "Video")
        self.audio_radio = Gtk.RadioButton.new_with_label_from_widget(
            self.video_radio, "Audio"
        )
        type_box.pack_start(self.video_radio, False, False, 0)
        type_box.pack_start(self.audio_radio, False, False, 0)
        main_box.pack_start(type_box, False, False, 0)

        # ── Buttons ───────────────────────────
        button_box = Gtk.Box(spacing=10)

        self.download_button = Gtk.Button(label="Download")
        self.download_button.connect("clicked", self.on_download_clicked)

        self.pause_button = Gtk.Button(label="Pause")
        self.pause_button.set_sensitive(False)
        self.pause_button.connect("clicked", self.on_pause_clicked)

        self.cancel_button = Gtk.Button(label="Cancel")
        self.cancel_button.set_sensitive(False)
        self.cancel_button.connect("clicked", self.on_cancel_clicked)

        button_box.pack_start(self.download_button, True, True, 0)
        button_box.pack_start(self.pause_button, True, True, 0)
        button_box.pack_start(self.cancel_button, True, True, 0)

        main_box.pack_start(button_box, False, False, 0)

        # ── Progress bar ──────────────────────
        self.progress_bar = Gtk.ProgressBar()
        self.progress_bar.set_show_text(True)
        main_box.pack_start(self.progress_bar, False, False, 0)

    # ── UI callbacks ─────────────────────────
    def on_theme_toggle(self, switch, state):
        self.settings.set_property(
            "gtk-application-prefer-dark-theme", state
        )

    def on_download_clicked(self, button):
        url = self.url_entry.get_text().strip()
        path = self.path_chooser.get_filename()

        if not url or not path:
            self.progress_bar.set_text("Missing URL or save location")
            return

        self.download_button.set_sensitive(False)
        self.pause_button.set_sensitive(True)
        self.cancel_button.set_sensitive(True)

        self.progress_bar.set_fraction(0.0)
        self.progress_bar.set_text("Starting yt-dlp...")

        thread = threading.Thread(
            target=self.run_ytdlp, args=(url, path), daemon=True
        )
        thread.start()

    def on_pause_clicked(self, button):
        if not self.process:
            return

        if IS_WINDOWS:
            # Soft pause on Windows
            self.process.terminate()
            self.process = None
            self.pause_button.set_sensitive(False)
            self.download_button.set_sensitive(True)
            self.progress_bar.set_text("Paused (click Download to resume)")
        else:
            # Real pause on Linux
            if not self.paused:
                os.kill(self.process.pid, signal.SIGSTOP)
                self.paused = True
                self.pause_button.set_label("Resume")
                self.progress_bar.set_text("Paused")
            else:
                os.kill(self.process.pid, signal.SIGCONT)
                self.paused = False
                self.pause_button.set_label("Pause")

    def on_cancel_clicked(self, button):
        if self.process:
            self.process.terminate()
            self.process = None
            self.progress_bar.set_text("Cancelled")

        self.reset_buttons()

    # ── yt-dlp logic ─────────────────────────
    def run_ytdlp(self, url, path):
        cmd = [
            "yt-dlp",
            "--newline",
            "--progress",
            "--continue",
            "-P", path,
        ]

        if self.audio_radio.get_active():
            cmd += [
                "-x",
                "--audio-format", "mp3",
                "--embed-thumbnail",
                "--add-metadata",
            ]

        cmd.append(url)

        try:
            self.process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )

            for line in self.process.stdout:
                self.handle_output(line.strip())

            self.process.wait()
        finally:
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
        if self.progress_bar.get_fraction() >= 1.0:
            self.progress_bar.set_text("Download complete")

        self.process = None
        self.paused = False
        self.pause_button.set_label("Pause")
        self.reset_buttons()

    def reset_buttons(self):
        self.download_button.set_sensitive(True)
        self.pause_button.set_sensitive(False)
        self.cancel_button.set_sensitive(False)


def main():
    win = YTDLPGUI()
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
