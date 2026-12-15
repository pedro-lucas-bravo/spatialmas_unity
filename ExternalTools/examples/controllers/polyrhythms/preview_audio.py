"""Short, polyphonic preview notes for the laptop controller."""

import io
import math
import wave
from array import array
from sys import byteorder

from shapes import NOTES


def _note_sample(midi_note, accented):
    """Make a mono 16-bit WAV click; leave headroom for five notes at once."""
    rate = 44100
    frames = int(0.055 * rate)
    frequency = 440 * 2 ** ((midi_note - 69) / 12)
    samples = array("h")
    for i in range(frames):
        t = i / rate
        phase = math.tau * frequency * t
        tone = 0.8 * math.sin(phase) + 0.2 * math.sin(2 * phase)
        envelope = min(1.0, t / 0.0015, (frames - 1 - i) / (rate * 0.006))
        envelope *= math.exp(-t / 0.024)
        peak = 6200 if accented else 4700
        samples.append(round(peak * envelope * tone))
    if byteorder != "little":
        samples.byteswap()
    data = io.BytesIO()
    with wave.open(data, "wb") as wav:
        wav.setparams((1, 2, rate, frames, "NONE", "not compressed"))
        wav.writeframes(samples.tobytes())
    data.seek(0)
    return data


class PreviewAudio:
    def __init__(self):
        try:
            import pygame
        except (ImportError, OSError) as error:
            raise RuntimeError(
                "Laptop audio needs pygame-ce. Install it with "
                "'python -m pip install pygame-ce' or use visual-only preview."
            ) from error

        self._mixer = pygame.mixer
        self._owns_mixer = not self._mixer.get_init()
        self._channels = {}
        self._enabled = set(NOTES)
        try:
            if self._owns_mixer:
                self._mixer.init(frequency=44100, size=-16, channels=2, buffer=256)
            if self._mixer.get_num_channels() < len(NOTES):
                self._mixer.set_num_channels(len(NOTES))
            self._channels = {n: self._mixer.Channel(i) for i, n in enumerate(NOTES)}
            self._sounds = {
                (n, accent): self._mixer.Sound(file=_note_sample(pitch, accent))
                for n, pitch in NOTES.items() for accent in (False, True)
            }
        except (pygame.error, OSError) as error:
            self.close()
            raise RuntimeError(
                f"Could not start laptop audio ({error}). Select an audio output "
                "device or use visual-only preview."
            ) from error

    def beats(self, beats, now):
        for n, index in beats:
            if n in self._enabled:
                self._channels[n].play(self._sounds[n, index == 0])

    def set_enabled(self, n, enabled):
        if enabled:
            self._enabled.add(n)
        else:
            self._enabled.discard(n)
            self._channels[n].stop()

    def tick(self, now):
        """The mixer releases each voice when its sample ends."""

    def silence(self):
        for channel in self._channels.values():
            channel.stop()

    def close(self):
        if self._mixer.get_init():
            self.silence()
            if self._owns_mixer:
                self._mixer.quit()
