"""Synthesise a royalty-free background loop (soft pad, plucked arpeggio, light beat) for SPASM promo videos."""
import numpy as np, wave, sys
sr = 44100; bpm = 92; beat = 60 / bpm; bars = 8; dur = bars * 4 * beat
t = np.arange(int(sr * dur)) / sr
def note(m): return 440 * 2 ** ((m - 69) / 12)
prog = [[57, 60, 64, 69], [53, 57, 60, 65], [48, 52, 55, 60], [55, 59, 62, 67]]  # Am F C G
out = np.zeros_like(t); rng = np.random.default_rng(7)
for bar in range(bars):
    ch = prog[bar % 4]; s0 = int(bar * 4 * beat * sr); n = int(4 * beat * sr); tt = np.arange(n) / sr
    env = np.minimum(1, tt / 0.6) * np.minimum(1, (4 * beat - tt) / 0.6)
    for m in ch:
        f = note(m)
        pad = sum(np.sin(2 * np.pi * f * d * tt + rng.uniform(0, 6)) for d in (0.997, 1.0, 1.003)) / 3
        out[s0:s0 + n] += 0.06 * pad * env
    bass = np.sin(2 * np.pi * note(ch[0] - 12) * tt) * np.exp(-tt * 1.2) * 0.12
    out[s0:s0 + n] += bass
    arp = ch + [ch[1] + 12, ch[2] + 12]
    for i in range(8):
        k = int(i * beat / 2 * sr); m = arp[[0, 2, 1, 3, 4, 2, 5, 3][i]] + 12; ln = int(0.5 * sr); tp = np.arange(ln) / sr
        p = (np.sin(2 * np.pi * note(m) * tp) + 0.3 * np.sin(4 * np.pi * note(m) * tp)) * np.exp(-tp * 6) * 0.05
        e = min(len(out), s0 + k + ln); out[s0 + k:e] += p[:e - s0 - k]
    for i in range(4):
        k = s0 + int(i * beat * sr); ln = int(0.25 * sr); tp = np.arange(ln) / sr
        kick = np.sin(2 * np.pi * (50 + 60 * np.exp(-tp * 30)) * tp) * np.exp(-tp * 14) * 0.18
        out[k:k + ln] += kick[:len(out[k:k + ln])]
        h = s0 + int((i + 0.5) * beat * sr); hl = int(0.05 * sr)
        hat = rng.normal(0, 1, hl) * np.exp(-np.arange(hl) / sr * 80) * 0.025
        out[h:h + hl] += hat[:len(out[h:h + hl])]
out /= np.max(np.abs(out)) * 1.1
st = np.stack([out, np.roll(out, 200)], 1)
with wave.open(sys.argv[1] if len(sys.argv) > 1 else 'music.wav', 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr); w.writeframes((st * 32767).astype(np.int16).tobytes())
