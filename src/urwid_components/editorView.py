import urwid

from src.logging_config import setup_logging
from src.urwid_components.ansiText import ANSIText
from src.urwid_components.metadataEditor import MetadataEditor
from src.urwid_components.view import View
from src.urwid_components.youtubeEdit import CustomEdit
from src.youtube import Youtube

logger = setup_logging(__name__)


class EditorView(View):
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
        self.youtube = Youtube(self)

        self.metadata_editor = MetadataEditor(
            self.song_list, "metadata_editor", footer=self.footer, view_info=self.view_info
        )

        self.info_panel = urwid.LineBox(self.metadata_editor)

        self.text_info = ANSIText("")
        self.url_input = CustomEdit(
            "Escribe link: ", parent=self, multiline=True, youtube=self.youtube
        )

        self.youtube_panel = urwid.LineBox(
            urwid.Pile(
                [
                    urwid.Filler(urwid.LineBox(self.url_input)),
                    # self.text_info,
                    urwid.Filler(urwid.LineBox(self.text_info)),
                ]
            ),
        )

        # Create a focusable wrapper for the main panel
        class FocusablePile(urwid.Pile):
            def keypress(self, size, key):
                # Allow switching between panels without stealing keys from children.
                if key in ("tab",):
                    self.focus_position = (self.focus_position + 1) % len(self.contents)
                    return None
                if key in ("shift tab", "backtab"):
                    self.focus_position = (self.focus_position - 1) % len(self.contents)
                    return None

                return super().keypress(size, key)

        self.main_panel = FocusablePile([self.info_panel, self.youtube_panel])
        self.columns = urwid.Columns(
            [urwid.LineBox(self.song_list), self.main_panel],
            dividechars=4,
        )
        self.body = self.columns

    def change_focus(self, button, song_name):
        """Change focus between the song list and the main panel."""

        for i in range(self.view_info.songs_len()):
            if self.view_info.song_file_name(i) == song_name:
                title, album, artist, album_art = self.view_info.song_info(i)
                self.song_list._update_metadata_panel(i, title, album, artist, album_art)
                break

        self.columns.focus_col = 1 if self.columns.focus_col == 0 else 0

    def update(self, pos, title, album, artist, album_art):
        logger.debug(f"Updating metadata editor for position: {pos}")
        logger.debug(f"Title: {title}")
        logger.debug(f"Album: {album}")
        logger.debug(f"Artist: {artist}")
        logger.debug(f"Album art: {album_art}")
        self.metadata_editor.contents[1].set_text(self.view_info.song_file_name(pos))
        self.metadata_editor.contents[3].set_edit_text(title)
        self.metadata_editor.contents[5].set_edit_text(album)
        self.metadata_editor.contents[7].set_edit_text(artist)
        self.metadata_editor.contents[8].original_widget.set_label(album_art)
