from __future__ import annotations

import numpy as np
import urwid

from fft import FFT

UPDATE_INTERVAL = 1 / 30  # 30 FPS

palette = [
    ("bg background", "light gray", "black"),
    ("bg 1", "black", "dark blue", "standout"),
    ("bg 1 smooth", "dark blue", "black"),
    ("bg 2", "black", "dark cyan", "standout"),
    ("bg 2 smooth", "dark cyan", "black"),
]


class Visualizer(urwid.BarGraph):
    def __init__(self, num_channels):
        self.fft = FFT(window_size=2048, type="simple")
        satt = {(1, 0): "bg 1 smooth", (2, 0): "bg 2 smooth"}

        super().__init__(["bg background", "bg 1", "bg 2"], satt=satt)

        self.num_bars = 64
        self.current_max = 0.1
        self.target_bars = np.zeros(self.num_bars, dtype=np.float32)
        self.current_bars = np.zeros(self.num_bars, dtype=np.float32)
        self.indices = np.logspace(
            np.log10(1), np.log10(self.fft.window_size / 2 - 1), self.num_bars
        ).astype(int)
        self.num_channels = num_channels

    def update_graph(self) -> bool:
        result = self.get_fft_data()
        if result is None:
            return True

        bar_heights = [
            [0, float(val)] if i % 2 else [float(val), 0] for i, val in enumerate(result)
        ]

        frame_peak = np.max(result)
        self.current_max = max(self.current_max * 0.95, frame_peak)

        safe_max = max(self.current_max, 0.001)

        return bar_heights, safe_max

    def _on_audio_data(self, sample_data):
        """Receives data from the audio thread and pushes it to the FFT buffer."""
        self.fft.ingest_audio(sample_data, self.num_channels)

    def render(self, size: tuple[int, int], focus: bool = False) -> urwid.canvas.CompositeCanvas:
        # bar_heights, safe_max = self.update_graph()
        # self.set_data(bar_heights, safe_max)
        return super().render(size, focus)

    def get_fft_data(self):
        current_data = self.fft.calculate_fft()
        if current_data is not None:
            new_targets = np.maximum.reduceat(current_data, self.indices)
            self.target_bars = new_targets

        attack = 0.85  # Smooths the jump up slightly
        release = 0.85  # Smooths the fall down

        self.current_bars = np.where(
            self.target_bars > self.current_bars,
            self.current_bars + (self.target_bars - self.current_bars) * attack,
            self.current_bars * release,
        )

        return self.current_bars
