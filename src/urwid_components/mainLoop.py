import queue
import threading
from typing import Literal

import urwid

from src.keybindsConfig import load_keybinds_config
from src.logging_config import setup_logging
from src.media import AudioPlayer

# from src.keyHandler import KeyHandler
from src.newkeyhandler import KeyHandler
from src.urwid_components.help import HelpDialog
from src.urwid_components.viewManager import ViewManager
from src.viewInfo import ViewInfo

logger = setup_logging(__name__)


class MainLoopManager:
    Palette = [
        ("Title", "black", "light blue"),
        ("Notification", "black", "dark red"),
        ("streak", "black", "dark red"),
        ("bg", "black", "dark blue"),
        ("reversed", "standout", ""),
        ("normal", "black", "light blue"),
        ("complete", "black", "dark magenta"),
        ("main shadow", "dark gray", "black"),
        ("bg background", "light gray", "black"),
        ("bg 1", "black", "dark blue", "standout"),
        ("bg 1 smooth", "dark blue", "black"),
        ("bg 2", "black", "dark cyan", "standout"),
        ("bg 2 smooth", "dark cyan", "black"),
    ]

    def __init__(self, dir):
        self.view_info = ViewInfo(dir)
        self.keybinds_config = load_keybinds_config()
        self.key_handler = KeyHandler(config=self.keybinds_config)
        self.audio_player = AudioPlayer()
        self.initialize_key_handler()
        self.view_manager = ViewManager(self.audio_player, self.key_handler, self.view_info)

        self.view_manager.current_view_frame = self.view_manager.get_view("music")
        self.loop = urwid.MainLoop(
            self.view_manager.current_view_frame,
            palette=self.Palette,
            unhandled_input=self._unhandled_input,
        )

        self._alarms = {}

        self.register_timed_update("update_progress_bar", 0.1, self._update_progress_bar)
        self.register_timed_update("update_visualizer", 1 / 30, self._update_visualizer)
        self.register_timed_update("check_message", 0.5, self._check_messages)

    def initialize_key_handler(self):
        """Initialize the key handler."""
        self.key_handler.register_action("app_exit", self._handle_exit, needs_context=False)
        self.key_handler.register_action("show_help", self._handle_help, needs_context=False)
        self.key_handler.register_action(
            "view_switch_0", lambda: self.change_view("music"), needs_context=False
        )
        self.key_handler.register_action(
            "view_switch_1", lambda: self.change_view("edit"), needs_context=False
        )
        self.key_handler.register_action(
            "view_switch_2", lambda: self.change_view("music"), needs_context=False
        )

    def _unhandled_input(self, key):
        """Last-resort handler for keys not consumed by any widget."""
        return key

    def _check_messages(self, *_args):
        main_display = self.view_manager.get_view("edit")

        try:
            msg = main_display.youtube.message_queue.get_nowait()
            if msg and main_display.text_info:
                main_display.text_info.set_text(msg)
        except queue.Empty:
            pass

    def register_timed_update(self, name: str, interval: float, callback):
        """Register a recurring alarm. Returns cancel function."""

        def wrapper(loop, data):
            callback()

            loop.set_alarm_in(interval, wrapper)

        handle = self.loop.set_alarm_in(interval, wrapper)
        self._alarms[name] = handle

        return lambda: self._cancel_alarm(name)

    def _cancel_alarm(self, name):
        if name in self._alarms:
            self.loop.remove_alarm(self._alarms[name])
            del self._alarms[name]

    def change_view(self, key):
        self.loop.widget = self.view_manager.change_view(key)
        self.loop.screen.clear()
        self.loop.draw_screen()

    def _handle_exit(self):
        """Handle exit key."""
        self.audio_player.stop_event.set()
        raise urwid.ExitMainLoop()

    def _handle_help(self):
        """Handle help key."""
        self.dialog(self.keybinds_config, "center")

    def reset_layout(self, button):
        self.loop.widget = self.view_manager.current_view_frame
        self.loop.draw_screen()

    def main_shadow(self, bg, w):
        """Wrap a shadow and background around widget w."""
        bg = self.view_manager.get_view("background")
        shadow = urwid.AttrMap(urwid.SolidFill(" "), "main shadow")
        width = 50
        height = 30
        align = urwid.CENTER

        bg = urwid.Overlay(
            shadow,
            bg,
            align=align,
            width=width,
            valign=urwid.MIDDLE,
            height=height,
            left=3,
            right=1,
            top=2,
            bottom=1,
        )

        w = urwid.Overlay(
            w,
            bg,
            align=align,
            width=width,
            valign=urwid.MIDDLE,
            height=height,
            left=2,
            right=3,
            top=1,
            bottom=2,
        )

        return w

    def dialog(self, text, align=Literal["center", "left", "right"]):
        dialog = HelpDialog(text, self.reset_layout)

        self.loop.widget = self.main_shadow(self.view_manager.current_view_frame, dialog.layout)

    def start(self):
        self.loop.run()

    def _update_progress_bar(self):
        view = self.view_manager.current_view
        if view and view.audio_player.is_playing():
            sound_length = view.audio_player.sound_length
            play_position = view.audio_player.get_play_position()
            view.footer.music_bar.update_position(sound_length, play_position)

    def _update_visualizer(self):
        view = self.view_manager.current_view
        if view and hasattr(view, "visualizer") and self.audio_player.is_playing():
            bar_heights, safe_max = view.visualizer.update_graph()
            view.visualizer.set_data(bar_heights, safe_max)
            view.visualizer._invalidate()
