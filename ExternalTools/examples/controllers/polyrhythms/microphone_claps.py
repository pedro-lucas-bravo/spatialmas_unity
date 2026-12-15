"""Detect acoustic claps from a local microphone. Only onset times leave the callback."""

import math
import queue
import time


class ClapDetector:
    """Detect short, broadband attacks in successive 4 ms blocks of mono int16 PCM."""

    BLOCK_SECONDS = 0.004
    MAX_DECAY_SECONDS = 0.040
    MIN_INTERVAL = 0.045

    def __init__(self, rate):
        self.rate = rate
        # A high-pass filter suppresses the bass and pitched laptop preview.
        self.alpha = math.exp(-math.tau * 1600 / rate)
        self.previous = self.high_pass = self.previous_rms = 0.0
        self.noise_rms = 50.0
        self.pending = None
        self.last_attack = -math.inf
        self.peak = 0.0
        self.ready = True

    def feed(self, samples, start_time):
        """Return the sample onset time after its decay confirms a single clap."""
        threshold = max(210, 3.8 * self.noise_rms)
        level_energy = high_energy = 0.0
        first = None
        previous, high = self.previous, self.high_pass
        for i, value in enumerate(samples):
            high = self.alpha * (high + value - previous)
            previous = value
            level_energy += value * value
            high_energy += high * high
            if first is None and abs(high) >= threshold:
                first = i
        self.previous, self.high_pass = previous, high
        rms = math.sqrt(high_energy / len(samples))
        clap = None
        if self.pending is not None:
            self.peak = max(self.peak, rms)
            if start_time - self.pending > self.MAX_DECAY_SECONDS:
                self.pending = None
            elif rms < self.peak * 0.42:
                clap, self.pending = self.pending, None
        elif self.ready and first is not None and rms >= max(threshold, 1.7 * self.previous_rms):
            onset = start_time + first / self.rate
            if high_energy > 0.30 * level_energy and onset - self.last_attack >= self.MIN_INTERVAL:
                self.pending = self.last_attack = onset
                self.ready = False
                self.peak = rms

        if self.pending is None:
            # After sustain or room echoes, require the level to fall before rearming.
            if rms < max(threshold, self.peak * 0.42):
                self.ready = True
            self.noise_rms += 0.02 * (min(rms, self.noise_rms * 2 + 100) - self.noise_rms)
        self.previous_rms = rms
        return clap


class MicrophoneClaps:
    """Open a mono input device and deliver onset times on the monotonic trial clock."""

    def __init__(self, device=None):
        try:
            import sounddevice as sd
        except (ImportError, OSError) as error:
            raise RuntimeError("Microphone clapping needs sounddevice and PortAudio. "
                               "Install sounddevice with 'python -m pip install sounddevice'.") from error

        self.events = queue.SimpleQueue()
        self._device_error = sd.PortAudioError
        self.stream = None
        try:
            rate = sd.query_devices(device, "input")["default_samplerate"]
            self.detector = ClapDetector(rate)
            self.stream = sd.RawInputStream(device=device, samplerate=rate, channels=1,
                                            dtype="int16", blocksize=round(rate * ClapDetector.BLOCK_SECONDS),
                                            latency="low", callback=self._receive)
            self.latency = self.stream.latency
            self.settle_seconds = self.latency + ClapDetector.MAX_DECAY_SECONDS + 0.04
            self.stream.start()
        except (sd.PortAudioError, ValueError, OSError) as error:
            self.close()
            raise RuntimeError(f"Could not open the microphone ({error}). Select an available "
                               "input device and allow Python to use it.") from error

    def _receive(self, data, frames, timing, status):
        if status.input_overflow:
            # The missing samples could contain either an onset or its decay.
            self.detector = ClapDetector(self.detector.rate)
            return
        if not frames:
            return
        # PortAudio timestamps share a device clock. Subtract the input age to
        # translate the ADC time of the first sample onto the trial clock.
        age = timing.currentTime - timing.inputBufferAdcTime
        if timing.inputBufferAdcTime <= 0 or not 0 <= age <= 2:
            age = max(self.latency, frames / self.detector.rate)
        at = time.monotonic() - age
        onset = self.detector.feed(memoryview(data).cast("h"), at)
        if onset is not None:
            self.events.put(onset)

    def poll(self):
        try:
            active = self.stream.active
        except self._device_error as error:
            raise RuntimeError(f"Microphone input failed ({error}). Check the input device.") from error
        if not active:
            raise RuntimeError("Microphone input stopped. Check the device connection and restart the controller.")
        onsets = []
        while True:
            try:
                onsets.append(self.events.get_nowait())
            except queue.Empty:
                return onsets

    def close(self):
        if self.stream is not None:
            self.stream.close()
            self.stream = None
