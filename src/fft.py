import threading
from typing import Literal

import numpy as np


class AmortizedBuffer:
    def __init__(self, maxlen, multiplier=10):
        self.maxlen = maxlen
        self.capacity = maxlen * multiplier
        # Use C-contiguous memory alignment to ensure np.fft plays nicely
        self.buffer = np.zeros(self.capacity, dtype=np.float32)
        self.head = 0

    def extend(self, data):
        data_len = len(data)
        if data_len == 0:
            return

        # Edge case: Incoming chunk is bigger than our window
        if data_len >= self.maxlen:
            # NOTE: Change this to data[:self.maxlen] if you want to
            # match your original SimpleBuffer's exact behavior!
            data = data[-self.maxlen :]
            data_len = self.maxlen

        # Shift operation:
        # When we run out of physical capacity, copy the LAST 'maxlen' elements
        # back to the beginning of the array.
        if self.head + data_len > self.capacity:
            self.buffer[: self.maxlen] = self.buffer[self.head - self.maxlen : self.head]
            self.head = self.maxlen

        # Insert new data
        self.buffer[self.head : self.head + data_len] = data
        self.head += data_len

    def get_window(self):
        # Cold start (buffer hasn't filled a single window yet)
        if self.head < self.maxlen:
            return self.buffer[: self.head]

        # Hot loop: returns exactly 'maxlen' elements ending at 'head'
        return self.buffer[self.head - self.maxlen : self.head]


class NumpyDeque:
    def __init__(self, maxlen):
        self.buffer = np.zeros(maxlen, dtype=np.float32)
        self.head = 0
        self.maxlen = maxlen
        self.total_filled = 0

    def extend(self, data):
        data_len = len(data)

        if data_len > self.maxlen:
            data = data[-self.maxlen :]
            data_len = self.maxlen

        end_space = self.maxlen - self.head

        if data_len <= end_space:
            self.buffer[self.head : self.head + data_len] = data
        else:
            self.buffer[self.head :] = data[:end_space]
            self.buffer[: data_len - end_space] = data[end_space:]

        self.head = (self.head + data_len) % self.maxlen
        self.total_filled = min(self.total_filled + data_len, self.maxlen)

    def get_window(self):
        if self.total_filled < self.maxlen:
            return self.buffer[: self.total_filled]
        if self.head >= self.maxlen:
            return self.buffer[self.head - self.maxlen : self.head]
        else:
            return np.concatenate([self.buffer[self.head :], self.buffer[: self.head]])


class SimpleBuffer:
    def __init__(self, maxlen):
        self.maxlen = maxlen
        self.buffer = np.zeros(maxlen, dtype=np.float32)
        self.filled = 0

    def extend(self, data):
        data_len = len(data)

        if self.filled < self.maxlen:
            # Buffer not full yet - append data
            avail = self.maxlen - self.filled
            write_len = min(data_len, avail)
            self.buffer[self.filled : self.filled + write_len] = data[:write_len]
            self.filled = min(self.filled + write_len, self.maxlen)
        else:
            # Buffer full - shift left and add new data at end
            shift = min(data_len, self.maxlen)
            self.buffer[:-shift] = self.buffer[shift:]
            self.buffer[-shift:] = data[-shift:]

    def get_window(self):
        return self.buffer[: self.filled]


class MirroredRingBuffer:
    def __init__(self, maxlen):
        self.maxlen = maxlen
        # Allocate 2x the memory
        self.buffer = np.zeros(maxlen * 2, dtype=np.float32)
        self.head = 0
        self.filled = False

    def extend(self, data):
        data_len = len(data)
        if data_len > self.maxlen:
            data = data[-self.maxlen :]
            data_len = self.maxlen

        end_space = self.maxlen - self.head

        # Write data normally, and ALSO write it exactly 'maxlen' steps ahead
        if data_len <= end_space:
            self.buffer[self.head : self.head + data_len] = data
            self.buffer[self.head + self.maxlen : self.head + self.maxlen + data_len] = data
        else:
            # Handling the wrap-around write
            self.buffer[self.head : self.maxlen] = data[:end_space]
            self.buffer[self.head + self.maxlen : self.maxlen * 2] = data[:end_space]

            rem = data_len - end_space
            self.buffer[:rem] = data[end_space:]
            self.buffer[self.maxlen : self.maxlen + rem] = data[end_space:]

        self.head = (self.head + data_len) % self.maxlen

        # Simple tracking for cold starts
        if not self.filled and self.head < data_len:
            self.filled = True

    def get_window(self):
        # Always returns a contiguous slice, zero copy, no concatenation!
        if self.filled:
            return self.buffer[self.head : self.head + self.maxlen]
        else:
            return self.buffer[: self.head]


class FFT:
    def __init__(self, window_size=2048, type: Literal["simple", "circle"] = "simple"):
        self.window_size = window_size
        self.window = np.kaiser(window_size, 6)
        self.window_constant = 2 / window_size
        self.previous_result = np.zeros(window_size // 2 + 1)
        self.type = type
        self.lock = threading.Lock()
        if type == "simple":
            self.buffer = SimpleBuffer(window_size)

        elif type == "circle":
            self.buffer = NumpyDeque(window_size)

        elif type == "amortized":
            self.buffer = AmortizedBuffer(window_size)

        elif type == "mirrored":
            self.buffer = MirroredRingBuffer(window_size)

        else:
            raise ValueError(f"Invalid type: {type}")

    def process_pcm_to_fft(self, sample_data, num_channels):
        audio_int16 = np.frombuffer(sample_data, dtype=np.int16)

        if num_channels == 2:
            audio_float = audio_int16.reshape(-1, 2).mean(axis=1, dtype=np.float32)
            audio_float /= 32768.0
        else:
            audio_float = audio_int16.astype(np.float32)
            audio_float /= 32768.0

        return audio_float

    def ingest_audio(self, sample_data, num_channels):
        """Called by the AudioPlayer thread whenever new audio is played."""
        if not sample_data:
            return
        audio_float = self.process_pcm_to_fft(sample_data, num_channels)
        # Lock while writing
        with self.lock:
            self.buffer.extend(audio_float)

    def calculate_fft(self):
        """Called by the UI thread at 30 FPS to get the current visual state."""
        with self.lock:
            window_data = self.buffer.get_window()

        if len(window_data) < self.window_size:
            return None

        windowed = window_data * self.window
        magnitudes = np.abs(np.fft.rfft(windowed)) * self.window_constant
        return magnitudes

    def fft(self, player):
        if not (player.ffmpegInstance and player.ffmpegInstance.stdout):
            return None

        sample_data = player.sample_data
        if sample_data is None or len(sample_data) == 0:
            return None

        audio_float = self.process_pcm_to_fft(sample_data, player._num_channels)
        self.buffer.extend(audio_float)
        window_data = self.buffer.get_window()

        if len(window_data) < self.window_size:
            return None

        windowed = window_data * self.window
        magnitudes = np.abs(np.fft.rfft(windowed)) * self.window_constant

        return magnitudes
