# Near silence of falling snow, 30 s seamless loop (48 kHz stereo).
# Everything is filtered with a circular FFT, so the end joins the start without a click.
# Keep energy below about 150 Hz very low: narrow low-frequency noise sounds like a hum on TV speakers.
import numpy as np
from scipy.io import wavfile
sr = 48000; N = sr * 30; r = np.random.default_rng(31); f = np.fft.rfftfreq(N, 1 / sr)
norm = lambda x: x / np.sqrt((x ** 2).mean())
def noise(shape): return norm(np.fft.irfft(np.fft.rfft(r.normal(size=N)) * shape(f), N))
def slow(hz): return norm(np.fft.irfft(np.fft.rfft(r.normal(size=N)) * ((f > .02) * np.exp(-(f / hz) ** 2)), N))
hp = lambda f, c: (f / c) ** 2 / (1 + (f / c) ** 2)
gust = np.clip(1 + .25 * slow(.12), .4, 1.7); bright = np.clip(1 + .5 * slow(.22), .1, 2.4)
out = []
for ch in range(2):
    own = np.clip(1 + .18 * slow(.4), .5, 1.6)
    low = noise(lambda f: hp(f, 260) / (1 + (f / 520) ** 1.6))
    mid = noise(lambda f: hp(f, 600) / (1 + (f / 1500) ** 2.2))
    air = noise(lambda f: hp(f, 2200) / (1 + (f / 6500) ** 4))
    out.append((.62 * low * gust + .40 * mid * gust * bright + .07 * air * bright) * own)
y = np.array(out); y *= .020 / np.sqrt((y ** 2).mean()); y = np.tanh(y * 1.5) / 1.5
print('peak %.2f, share below 150 Hz %.4f' % (np.abs(y).max(), (np.abs(np.fft.rfft(y[0])) ** 2)[f < 150].sum() / (np.abs(np.fft.rfft(y[0])) ** 2).sum()))
wavfile.write('snow_hush.wav', sr, (y.T * 32767).astype(np.int16))
