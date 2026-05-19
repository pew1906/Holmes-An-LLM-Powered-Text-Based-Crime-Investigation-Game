"""
Run this script once to generate placeholder sound files using Python.
Place the output .wav files in static/sounds/.
For better quality, replace them with real audio files.

pip install numpy scipy
python generate_sounds.py
"""

import struct
import math
import wave
import os

os.makedirs("static/sounds", exist_ok=True)


def write_wav(filename, samples, sample_rate=44100):
    with wave.open(filename, 'w') as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(sample_rate)
        f.writeframes(b''.join(struct.pack('<h', max(-32768, min(32767, int(s)))) for s in samples))
    print(f"✅ {filename}")


sr = 44100


def sine(freq, duration, volume=0.5, sr=44100):
    return [volume * 32767 * math.sin(2 * math.pi * freq * t / sr)
            for t in range(int(sr * duration))]


def fade(samples, fade_samples=2000):
    result = list(samples)
    for i in range(min(fade_samples, len(result))):
        result[i] *= i / fade_samples
        result[-(i+1)] *= i / fade_samples
    return result


# Click — short tap
click = fade(sine(800, 0.05) + sine(600, 0.03), 500)
write_wav("static/sounds/click.wav", click)

# Type — soft tick
type_s = fade(sine(1200, 0.015, 0.2) + sine(900, 0.01, 0.1), 200)
write_wav("static/sounds/type.wav", type_s)

# Reveal — rising chime
reveal = []
for freq in [440, 554, 659, 880]:
    reveal += fade(sine(freq, 0.12, 0.3), 500)
write_wav("static/sounds/reveal.wav", reveal)

# Win — triumphant chord sweep
win = []
for freq, dur in [(523, 0.15), (659, 0.15), (784, 0.15), (1047, 0.4)]:
    win += fade(sine(freq, dur, 0.4), 800)
write_wav("static/sounds/win.wav", win)

# Lose — descending
lose = []
for freq in [440, 392, 349, 294, 261]:
    lose += fade(sine(freq, 0.18, 0.35), 600)
write_wav("static/sounds/lose.wav", lose)

# Ambient — low drone (short loop, browser will loop it)
t = int(sr * 4)
ambient = [
    0.12 * 32767 * (
        math.sin(2 * math.pi * 55 * i / sr) * 0.5 +
        math.sin(2 * math.pi * 82.5 * i / sr) * 0.3 +
        math.sin(2 * math.pi * 110 * i / sr) * 0.2
    )
    for i in range(t)
]
# Fade in and out for seamless loop
ambient = fade(ambient, 8000)
write_wav("static/sounds/ambient.wav", ambient)

print("\n🎵 All sounds generated! Copy static/sounds/*.wav to your Flask app.")
print("   Note: Flask serves .mp3 references in the HTML.")
print("   Either rename .wav to .mp3 (browsers accept WAV served as .mp3 from Flask)")
print("   OR update the <audio> src tags in index.html to .wav")