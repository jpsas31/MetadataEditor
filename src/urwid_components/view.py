import os
from abc import ABC, abstractmethod

import urwid

from src.newkeyhandler import CTX_GLOBAL
from src.urwid_components.footer import Footer
from src.urwid_components.header import Header


class View(urwid.Frame, ABC):
    context = CTX_GLOBAL

    def __init__(
        self,
        audio_player=None,
        footer=None,
        header=None,
        song_list=None,
        widget_map=None,
        view_info=None,
        key_handler=None,
    ):
        self.view_info = view_info
        self._widget_map = widget_map
        self.song_list = song_list
        self.should_update_song_list = False
        self.audio_player = audio_player
        self.footer = footer if footer is not None else Footer()
        self.header = header if header is not None else Header()
        self.key_handler = key_handler
        # Initialize Frame with a placeholder; subclasses replace it with self.body = ...
        urwid.Frame.__init__(self, urwid.SolidFill(" "), header=self.header, footer=self.footer)

    def keypress(self, size, key):
        key = super().keypress(size, key)
        if key and self.key_handler:
            if self.key_handler.handle_key(key, self.context):
                return None
        return key

    def _update_song_list(self, *_args):
        """Update the song list based on the current directory."""
        current_songs = os.listdir(self.view_info.get_dir())
        current_songs = [song for song in current_songs if song.endswith(".mp3")]

        new_songs = sorted(set(current_songs) - set(self.view_info.songs))
        for song in new_songs:
            self.view_info.add_song(song)
            button = urwid.Button(song)
            urwid.connect_signal(button, "click", self.change_focus, user_args=[song])
            widget = urwid.AttrMap(button, None, focus_map="reversed")
            self.song_list.walker.append(widget)

            self._widget_map[song] = widget

        removed_songs = [song for song in self.view_info.songs if song not in current_songs]
        for song in removed_songs:
            self.view_info.delete_song(song)

            if song in self._widget_map:
                self.song_list.walker.remove(self._widget_map[song])
                del self._widget_map[song]

    def _generate_menu(self):
        """Generate the initial menu of songs."""
        body = []
        for i in range(self.view_info.songs_len()):
            song_name = self.view_info.song_file_name(i)
            button = urwid.Button(song_name)
            urwid.connect_signal(button, "click", self.change_focus, user_args=[song_name])
            widget = urwid.AttrMap(button, None, focus_map="reversed")
            body.append(widget)

            self._widget_map[song_name] = widget
        return body

    @abstractmethod
    def update(self, pos, title, album, artist, album_art):
        ...
