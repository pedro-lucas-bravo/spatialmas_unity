import math
import random
import unittest
from array import array
from types import SimpleNamespace
from unittest.mock import patch

from microphone_claps import ClapDetector, MicrophoneClaps
from shapes import NOTES


RATE = 48000


def detect(samples):
    detector = ClapDetector(RATE)
    count = round(detector.BLOCK_SECONDS * RATE)
    onsets = []
    for pos in range(0, len(samples), count):
        onset = detector.feed(samples[pos:pos+count], pos / RATE)
        if onset is not None:
            onsets.append(onset)
    return onsets


class AcousticClapTests(unittest.TestCase):
    def test_broadband_claps_preserve_onset_at_fastest_subdivision(self):
        rng = random.Random(17)
        samples = [rng.randint(-70, 70) for _ in range(RATE // 2)]
        times = [0.109 + i * 0.0625 for i in range(5)]
        for onset in times:
            start = round(RATE * onset)
            for i in range(900):
                samples[start + i] += int(rng.uniform(-16000, 16000) * math.exp(-i / 210))
        actual = detect(samples)
        self.assertEqual(len(actual), len(times))
        for found, expected in zip(actual, times):
            self.assertAlmostEqual(found, expected, delta=0.004)

    def test_held_noise_and_preview_chord_do_not_count(self):
        rng = random.Random(3)
        sustained = [0] * 1000 + [rng.randint(-12000, 12000) for _ in range(RATE // 2)] + [0] * 3000
        self.assertEqual(detect(sustained), [])
        # The preview voices span C3 to E5 with a second harmonic and a quick attack.
        chord = []
        for i in range(RATE // 8):
            t = i / RATE
            tones = 0.0
            for midi in NOTES.values():
                phase = math.tau * (440 * 2 ** ((midi - 69) / 12)) * t
                tones += 0.8 * math.sin(phase) + 0.2 * math.sin(2 * phase)
            chord.append(round(6200 * tones * min(1, t / .0015) * math.exp(-t / .024)))
        self.assertEqual(detect(chord), [])

    def test_short_echo_does_not_double_count(self):
        rng = random.Random(12)
        sound = [rng.randint(-9000, 9000) for _ in range(360)]
        samples = [0] * 700 + sound + [0] * 800 + [v // 2 for v in sound] + [0] * 2500
        self.assertEqual(len(detect(samples)), 1)

    def test_callback_delivers_capture_time_even_if_ui_polls_later(self):
        # A synthetic PortAudio stream tests the bridge between the two clocks.
        stream = SimpleNamespace(start=lambda: None, close=lambda: None, active=True, latency=.020)
        driver = SimpleNamespace(PortAudioError=OSError,
                                 query_devices=lambda *args: {"default_samplerate": RATE},
                                 RawInputStream=lambda **kwargs: stream)
        with patch.dict("sys.modules", sounddevice=driver):
            mic = MicrophoneClaps()
        rng = random.Random(22)
        pulse = array("h", [rng.randint(-10000, 10000) for _ in range(192)])
        for index, samples in enumerate((pulse, array("h", [0]) * 192)):
            at = 1 + index * .004
            timing = SimpleNamespace(currentTime=at + .020, inputBufferAdcTime=at)
            with patch("microphone_claps.time.monotonic", return_value=at + 100.020):
                mic._receive(samples.tobytes(), len(samples), timing, SimpleNamespace(input_overflow=False))
        onsets = mic.poll()
        self.assertEqual(len(onsets), 1)
        self.assertAlmostEqual(onsets[0], 101, delta=.001)
        self.assertEqual(mic.poll(), [])
        mic.close()


if __name__ == "__main__":
    unittest.main()
