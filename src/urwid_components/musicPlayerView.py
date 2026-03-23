import urwid

from src.newkeyhandler import CTX_MUSIC_PLAYER
from src.urwid_components.graph import Visualizer
from src.urwid_components.simpleTrackInfo import SimpleTrackInfo
from src.urwid_components.view import View


class MusicPlayerView(View):
    context = CTX_MUSIC_PLAYER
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
        super().__init__(audio_player, footer, header, song_list, widget_map, view_info, key_handler)
        self.song_list.set_view(self)

        self.visualizer = Visualizer(self.audio_player._num_channels)
        self.audio_player.audio_callback = self.visualizer._on_audio_data
        self.info_panel = SimpleTrackInfo(self.view_info)

        self.simple_track_info = self.info_panel
        self.complete_pile = urwid.Pile([urwid.LineBox(self.visualizer), self.info_panel])
        self.info_pile = urwid.Pile([self.info_panel])
        self.visualizer_pile = urwid.Pile([urwid.LineBox(self.visualizer)])
        self.right_panel = urwid.WidgetPlaceholder(self.complete_pile)
        self.columns = urwid.Columns(
            [urwid.LineBox(self.song_list), self.right_panel],
            dividechars=4,
        )

        self.body = self.columns
        self.visualizer.update_graph()

        if self.key_handler:
            self.key_handler.register_action("toggle_info", self.toggle_info)
            self.key_handler.register_action("toggle_visualizer", self.toggle_visualizer)

    def update(self, pos, title, album, artist, album_art):
        """Update the view."""
        song_filename = self.view_info.song_file_name(pos)
        self.simple_track_info.update_track(song_filename)

    def toggle_info(self):
        """Toggle the info panel."""
        current = self.right_panel.original_widget
        self.right_panel.original_widget = self.complete_pile if current is self.info_pile else self.info_pile

    def toggle_visualizer(self):
        """Toggle the visualizer panel."""
        current = self.right_panel.original_widget
        self.right_panel.original_widget = self.complete_pile if current is self.visualizer_pile else self.visualizer_pile
