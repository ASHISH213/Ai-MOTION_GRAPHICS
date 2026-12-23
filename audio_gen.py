"""
Procedural 120 BPM Stereo Showreel Soundtrack & SFX Generator
Produces:
  - output/soundtrack.wav  (48 kHz, 16-bit PCM stereo, exact 20.000s)
  - output/beat_data.json  (per-frame envelopes at 60 FPS for exact audio-visual sync)
"""
import json
import math
import os
import wave
import numpy as np

SR = 48000
DURATION = 20.0
FPS = 60
N_SAMPLES = int(SR * DURATION)
N_FRAMES = int(FPS * DURATION)
BPM = 120.0
BEAT = 60.0 / BPM  # 0.500s

rng = np.random.default_rng(2026)
t_full = np.arange(N_SAMPLES, dtype=np.float64) / SR

# Stereo master buses
left = np.zeros(N_SAMPLES, dtype=np.float64)
right = np.zeros(N_SAMPLES, dtype=np.float64)

# Per-instrument mono energy buses for visual reactivity
kick_bus = np.zeros(N_SAMPLES, dtype=np.float64)
snare_bus = np.zeros(N_SAMPLES, dtype=np.float64)
bass_bus = np.zeros(N_SAMPLES, dtype=np.float64)
lead_bus = np.zeros(N_SAMPLES, dtype=np.float64)
drop_bus = np.zeros(N_SAMPLES, dtype=np.float64)

def midi_to_hz(m):
    return 440.0 * (2.0 ** ((m - 69.0) / 12.0))

def add_stereo(sig_l, sig_r, start_sec, gain=1.0):
    i0 = int(round(start_sec * SR))
    if i0 >= N_SAMPLES:
        return
    n = min(len(sig_l), N_SAMPLES - i0)
    if n <= 0:
        return
    left[i0:i0+n] += sig_l[:n] * gain
    right[i0:i0+n] += sig_r[:n] * gain

def add_pan(sig, start_sec, pan=0.0, gain=1.0, bus=None):
    # equal-power panning, pan in [-1, 1]
    theta = (pan + 1.0) * (math.pi / 4.0)
    gl = math.cos(theta) * gain
    gr = math.sin(theta) * gain
    i0 = int(round(start_sec * SR))
    if i0 >= N_SAMPLES:
        return
    n = min(len(sig), N_SAMPLES - i0)
    if n <= 0:
        return
    left[i0:i0+n] += sig[:n] * gl
    right[i0:i0+n] += sig[:n] * gr
    if bus is not None:
        bus[i0:i0+n] += np.abs(sig[:n]) * gain

def lowpass_onepole(x, cutoff_hz):
    if np.ndim(cutoff_hz) == 0:
        dt = 1.0 / SR
        rc = 1.0 / (2.0 * math.pi * max(20.0, cutoff_hz))
        a = dt / (rc + dt)
        y = np.empty_like(x)
        s = 0.0
        for i in range(len(x)):
            s += a * (x[i] - s)
            y[i] = s
        return y
    else:
        dt = 1.0 / SR
        y = np.empty_like(x)
        s = 0.0
        for i in range(len(x)):
            rc = 1.0 / (2.0 * math.pi * max(20.0, cutoff_hz[i]))
            a = dt / (rc + dt)
            s += a * (x[i] - s)
            y[i] = s
        return y

def highpass_onepole(x, cutoff_hz):
    return x - lowpass_onepole(x, cutoff_hz)

def fft_bandpass(x, f_lo, f_hi):
    spec = np.fft.rfft(x)
    freqs = np.fft.rfftfreq(len(x), 1.0 / SR)
    mask = np.clip((freqs - f_lo * 0.7) / max(1.0, f_lo * 0.3), 0.0, 1.0)
    mask *= np.clip((f_hi * 1.3 - freqs) / max(1.0, f_hi * 0.3), 0.0, 1.0)
    return np.fft.irfft(spec * mask, n=len(x))

def stereo_delay(sig_l, sig_r, delay_s=0.375, feedback=0.38, wet=0.28):
    d = int(round(delay_s * SR))
    out_l = sig_l.copy()
    out_r = sig_r.copy()
    dl = np.zeros_like(sig_l)
    dr = np.zeros_like(sig_r)
    for tap in range(1, 5):
        offset = tap * d
        if offset >= len(sig_l):
            break
        g = wet * (feedback ** (tap - 1))
        if tap % 2 == 1:
            dl[offset:] += sig_r[:-offset] * g
            dr[offset:] += sig_l[:-offset] * g
        else:
            dl[offset:] += sig_l[:-offset] * g
            dr[offset:] += sig_r[:-offset] * g
    return out_l + dl, out_r + dr

# --- Instrument Synthesizers ---

def synth_kick(dur=0.45, punch=1.0, sub_hz=46.0):
    n = int(SR * dur)
    t = np.arange(n) / SR
    # Exponential pitch envelope 165 Hz -> sub_hz
    freq = sub_hz + 125.0 * np.exp(-t * 28.0) + 280.0 * np.exp(-t * 140.0)
    phase = 2.0 * math.pi * np.cumsum(freq) / SR
    body = np.sin(phase) * np.exp(-t * (6.2 - 1.2 * punch))
    click = np.exp(-t * 220.0) * rng.normal(0, 0.35, n)
    click = fft_bandpass(click, 900, 6000)
    sig = np.tanh((body * 1.45 + click * 0.55) * (1.0 + 0.3 * punch))
    sig *= np.minimum(1.0, t / 0.002)
    return sig

def synth_snare(dur=0.28, bright=1.0):
    n = int(SR * dur)
    t = np.arange(n) / SR
    # Tonal snap
    f = 185.0 + 95.0 * np.exp(-t * 45.0)
    tone = np.sin(2.0 * math.pi * np.cumsum(f) / SR) * np.exp(-t * 22.0) * 0.65
    # Noise clap layers
    noise = rng.normal(0, 1.0, n)
    noise = fft_bandpass(noise, 1100, 8500 * bright)
    clap_env = (
        np.exp(-t * 26.0) * 0.65
        + np.exp(-np.maximum(0, t - 0.008) * 35.0) * (t >= 0.008) * 0.35
        + np.exp(-np.maximum(0, t - 0.017) * 18.0) * (t >= 0.017) * 0.45
    )
    sig = np.tanh((tone + noise * clap_env * 0.9) * 1.25)
    sig *= np.minimum(1.0, t / 0.001)
    return sig

def synth_hat(dur=0.07, open_hat=False):
    if open_hat:
        dur = 0.24
    n = int(SR * dur)
    t = np.arange(n) / SR
    noise = rng.normal(0, 1.0, n)
    # Metallic shimmer
    metal = sum(np.sign(np.sin(2 * math.pi * f * t)) for f in [3120, 4680, 6240, 8450]) * 0.08
    raw = fft_bandpass(noise + metal, 6500, 16500)
    env = np.exp(-t * (14.0 if open_hat else 62.0))
    return raw * env * np.minimum(1.0, t / 0.001)

def synth_bass_note(midi, dur=0.25, cutoff=600.0, grit=1.2):
    n = int(SR * dur)
    t = np.arange(n) / SR
    f = midi_to_hz(midi)
    # Layered detuned saw + sub sine
    saw1 = 2.0 * ((f * t) % 1.0) - 1.0
    saw2 = 2.0 * ((f * 1.005 * t) % 1.0) - 1.0
    sub = np.sin(2.0 * math.pi * f * 0.5 * t)
    env = np.exp(-t * (4.0 if dur > 0.3 else 8.0))
    env *= np.minimum(1.0, t / 0.005)
    # Fade tail to avoid clicks
    tail = int(min(n, SR * 0.02))
    env[-tail:] *= np.linspace(1.0, 0.0, tail)
    raw = (0.35 * saw1 + 0.35 * saw2 + 0.65 * sub)
    # Dynamic filter envelope
    fc = cutoff + cutoff * 1.8 * np.exp(-t * 14.0)
    filt = lowpass_onepole(raw, fc)
    return np.tanh(filt * grit) * env

def synth_stab(midis, dur=0.22, grit=1.5):
    n = int(SR * dur)
    t = np.arange(n) / SR
    acc = np.zeros(n)
    for m in midis:
        f = midi_to_hz(m)
        for det in (-0.007, 0.0, 0.007):
            ph = 2.0 * math.pi * (f * (1 + det)) * t
            # Bandlimited-ish saw
            acc += sum(((-1)**(k+1)) * np.sin(k * ph) / k for k in range(1, 7))
    acc /= max(1, len(midis) * 2.5)
    fc = 420.0 + 3800.0 * np.exp(-t * 16.0)
    filt = lowpass_onepole(acc, fc)
    env = np.exp(-t * 9.5) * np.minimum(1.0, t / 0.003)
    tail = int(min(n, SR * 0.015))
    env[-tail:] *= np.linspace(1.0, 0.0, tail)
    return np.tanh(filt * grit) * env

def synth_pluck(midi, dur=0.35):
    n = int(SR * dur)
    t = np.arange(n) / SR
    f = midi_to_hz(midi)
    # Crisp FM glass pluck
    mod = np.sin(2.0 * math.pi * f * 2.0 * t) * np.exp(-t * 18.0) * 1.6
    sig = np.sin(2.0 * math.pi * f * t + mod)
    sig += 0.28 * np.sin(2.0 * math.pi * f * 3.0 * t) * np.exp(-t * 24.0)
    env = np.exp(-t * 8.5) * np.minimum(1.0, t / 0.002)
    return sig * env * 0.6

def synth_pad_chord(midis, dur=2.0, bright=1100.0):
    n = int(SR * dur)
    t = np.arange(n) / SR
    l = np.zeros(n)
    r = np.zeros(n)
    for idx, m in enumerate(midis):
        f = midi_to_hz(m)
        for j, det in enumerate((-0.006, 0.0, 0.006)):
            ph = 2.0 * math.pi * f * (1.0 + det) * t + idx * 0.7 + j * 1.3
            # Warm analog waveform
            w = np.sin(ph) * 0.6 + np.sin(2 * ph) * 0.25 + np.sin(3 * ph) * 0.12
            pan = -0.6 + 1.2 * ((idx * 3 + j) / max(1, len(midis) * 3 - 1))
            l += w * (0.5 - 0.35 * pan)
            r += w * (0.5 + 0.35 * pan)
    norm = 1.0 / (len(midis) * 2.2)
    l = lowpass_onepole(l * norm, bright)
    r = lowpass_onepole(r * norm, bright)
    att = np.minimum(1.0, t / 0.18)
    rel = np.minimum(1.0, (dur - t) / 0.35)
    env = att * rel
    return l * env, r * env

def synth_whoosh(dur=0.45, f0=250.0, f1=4800.0, reverse=False):
    n = int(SR * dur)
    t = np.arange(n) / SR
    noise_l = rng.normal(0, 1.0, n)
    noise_r = rng.normal(0, 1.0, n)
    # Time-varying sweep via lowpass difference
    u = t / dur
    if reverse:
        u = 1.0 - u
    fc = f0 * ((f1 / f0) ** u)
    sig_l = lowpass_onepole(noise_l, fc) - lowpass_onepole(noise_l, fc * 0.35)
    sig_r = lowpass_onepole(noise_r, fc) - lowpass_onepole(noise_r, fc * 0.35)
    env = np.sin(math.pi * (t / dur)) ** (1.4 if not reverse else 0.7)
    if reverse:
        env = (t / dur) ** 2.2 * np.minimum(1.0, (dur - t) / 0.01)
    return sig_l * env * 1.4, sig_r * env * 1.4

def synth_impact(dur=2.4):
    n = int(SR * dur)
    t = np.arange(n) / SR
    # Cinema sub boom
    f = 34.0 + 78.0 * np.exp(-t * 9.0)
    sub = np.sin(2.0 * math.pi * np.cumsum(f) / SR) * np.exp(-t * 1.55)
    # Air burst
    air = fft_bandpass(rng.normal(0, 1.0, n), 120, 4200) * np.exp(-t * 3.8)
    # Metallic shimmer tail
    shim = (
        np.sin(2 * math.pi * 293.66 * t) * 0.14
        + np.sin(2 * math.pi * 440.0 * t) * 0.11
        + np.sin(2 * math.pi * 659.25 * t) * 0.07
    ) * np.exp(-t * 1.7)
    sig = np.tanh((sub * 1.3 + air * 0.45 + shim) * 1.1)
    sig *= np.minimum(1.0, t / 0.004)
    return sig

def synth_riser(dur=2.0, f0=180.0, f1=7200.0):
    n = int(SR * dur)
    t = np.arange(n) / SR
    u = t / dur
    noise = rng.normal(0, 1.0, n)
    fc = f0 * ((f1 / f0) ** (u ** 1.35))
    wn = lowpass_onepole(noise, fc) - lowpass_onepole(noise, fc * 0.5)
    # Pitch-rising synth tone
    f_tone = 146.83 * (4.0 ** (u ** 1.5))
    ph = 2.0 * math.pi * np.cumsum(f_tone) / SR
    tone = (np.sin(ph) * 0.5 + np.sin(2 * ph) * 0.25) * 0.35
    env = (u ** 2.3) * np.minimum(1.0, (dur - t) / 0.015)
    return (wn * 0.9 + tone) * env

def synth_glitch_burst(dur=0.14, rate=42.0):
    n = int(SR * dur)
    t = np.arange(n) / SR
    gate = (np.sin(2 * math.pi * rate * t) > 0).astype(np.float64)
    tone = np.sign(np.sin(2 * math.pi * (820 + 600 * np.sin(2 * math.pi * 17 * t)) * t))
    noise = rng.normal(0, 0.5, n)
    sig = fft_bandpass(tone * 0.4 + noise, 600, 9000) * gate
    return sig * np.exp(-t * 8.0)

def synth_click(freq=1850.0, dur=0.032):
    n = int(SR * dur)
    t = np.arange(n) / SR
    return np.sin(2 * math.pi * freq * t * np.exp(-t * 15.0)) * np.exp(-t * 110.0)

def synth_bell_chord(midis, dur=3.2):
    n = int(SR * dur)
    t = np.arange(n) / SR
    l = np.zeros(n)
    r = np.zeros(n)
    for i, m in enumerate(midis):
        f = midi_to_hz(m)
        delay = i * 0.045
        ti = np.maximum(0.0, t - delay)
        active = (t >= delay).astype(np.float64)
        mod = np.sin(2 * math.pi * f * 2.0 * ti) * np.exp(-ti * 3.8) * 0.9
        w = (
            np.sin(2 * math.pi * f * ti + mod)
            + 0.25 * np.sin(2 * math.pi * f * 3.0 * ti) * np.exp(-ti * 5.0)
        ) * np.exp(-ti * 1.15) * np.minimum(1.0, ti / 0.008) * active
        pan = -0.65 + 1.3 * (i / max(1, len(midis) - 1))
        l += w * (0.5 - 0.35 * pan)
        r += w * (0.5 + 0.35 * pan)
    norm = 0.28
    return l * norm, r * norm


# ============================================================
# ARRANGE THE 20.00-SECOND (40-BEAT, 10-BAR) SHOWREEL SCORE
# ============================================================

# 0.0 - 2.0s : HOOK IGNITION
add_pan(synth_impact(1.6), 0.0, 0.0, 0.62, kick_bus)
# Precision laser sweep at 0.08s
w_l, w_r = synth_whoosh(0.55, 400, 6200)
add_stereo(w_l, w_r, 0.08, 0.32)
# Registration ticks on 8th notes
for k in range(6):
    tt = 0.25 + k * 0.25
    add_pan(synth_click(1400 + k * 210, 0.025), tt, -0.4 + 0.16 * k, 0.22, lead_bus)
# Intro hits matching "MOTION" (0.50, 1.00) and "REEL '26" (1.50)
add_pan(synth_kick(0.38, 0.9), 0.50, 0.0, 0.72, kick_bus)
add_pan(synth_kick(0.40, 1.0), 1.00, 0.0, 0.78, kick_bus)
add_pan(synth_snare(0.24, 1.1), 1.50, 0.0, 0.72, snare_bus)
# Sub drone
pl, pr = synth_pad_chord([38, 45, 50, 57, 64], 2.0, bright=520.0)
add_stereo(pl, pr, 0.0, 0.48)
# Whip whoosh into Scene 2 at 2.0s
wl, wr = synth_whoosh(0.38, 300, 5500, reverse=True)
add_stereo(wl, wr, 1.62, 0.48)

# 2.0 - 14.5s : MAIN DRIVING GROOVE (120 BPM)
# Chord schedule: (start, dur, pad_notes, bass_root, stab_notes)
chords = [
    (2.0,  2.5, [50, 53, 57, 60, 64], 38, [50, 57, 60, 64]),   # Dm9
    (4.5,  2.5, [46, 50, 53, 57, 62], 34, [46, 53, 57, 62]),   # Bbmaj7
    (7.0,  2.5, [43, 50, 53, 58, 62], 31, [43, 50, 58, 62]),   # Gm9
    (9.5,  2.5, [45, 52, 55, 59, 64], 33, [45, 52, 55, 64]),   # A7sus/Em
    (12.0, 1.5, [50, 53, 57, 60, 64], 38, [50, 57, 62, 65]),   # Dm9
    (13.5, 1.0, [45, 52, 55, 61, 64], 33, [45, 55, 61, 64]),   # A7 lift
]
for st, du, pnotes, broot, _ in chords:
    pl, pr = synth_pad_chord(pnotes, du + 0.15, bright=1150.0 if st < 7.0 else 1550.0)
    add_stereo(pl, pr, st, 0.34 if st < 12.0 else 0.42)

# Kicks on every beat from 2.0 to 14.0 (skipping 14.0 slightly for drop breath!)
for b in np.arange(2.0, 14.0, 0.5):
    gain = 0.86 if b < 12.0 else 0.90
    if 13.0 <= b < 14.0:
        gain = 0.55  # open up for riser
    add_pan(synth_kick(0.42, 1.0), b, 0.0, gain, kick_bus)

# Snares / claps on beats 2 & 4 (2.5, 3.5, 4.5, ...)
for b in np.arange(2.5, 13.5, 1.0):
    add_pan(synth_snare(0.28, 1.05), b, 0.0, 0.62, snare_bus)

# Snare roll build 13.0 -> 14.42
roll_t = 13.0
roll_step = 0.25
while roll_t < 14.38:
    prog = (roll_t - 13.0) / 1.4
    add_pan(synth_snare(0.14, 1.0 + 0.6 * prog), roll_t, rng.uniform(-0.2, 0.2), 0.26 + 0.48 * prog, snare_bus)
    roll_step = 0.25 if roll_t < 13.5 else (0.125 if roll_t < 14.0 else 0.0625)
    roll_t += roll_step

# Crisp hi-hat groove (8th & 16th syncopation)
for step in np.arange(2.0, 14.25, 0.125):
    idx = int(round((step - 2.0) / 0.125))
    is_off = (idx % 4 == 2)
    is_16 = (idx % 2 == 1)
    if step < 4.5 and is_16:
        continue
    if is_off:
        add_pan(synth_hat(open_hat=(step >= 7.0 and (idx % 8 == 6))), step, 0.22 if idx % 8 < 4 else -0.22, 0.26, lead_bus)
    elif is_16 and rng.random() > 0.25:
        add_pan(synth_hat(open_hat=False), step, -0.32 if idx % 4 == 1 else 0.32, 0.12, lead_bus)
    else:
        add_pan(synth_hat(open_hat=False), step, 0.14, 0.13, lead_bus)

# Driving octave bassline (8th notes)
for b in np.arange(2.0, 13.5, 0.25):
    # Find active chord root
    root = 38
    for st, du, _, br, _ in chords:
        if st <= b < st + du:
            root = br
            break
    is_off = (int(round(b / 0.25)) % 2 == 1)
    note = root + (12 if is_off else 0)
    cutoff = 620.0 if b < 7.0 else (980.0 if b < 12.0 else 1380.0)
    add_pan(synth_bass_note(note, 0.22, cutoff=cutoff, grit=1.25), b, 0.0, 0.48 if is_off else 0.56, bass_bus)

# Editorial Swiss hits (2.0 - 4.5s) — crisp click + stab accent per word
for wt in [2.0, 2.5, 3.0, 3.5, 4.0]:
    add_pan(synth_stab([50, 57, 62, 69], 0.18, 1.3), wt, -0.15 if wt % 1 == 0 else 0.15, 0.25, lead_bus)
    add_pan(synth_click(2200, 0.02), wt, 0.0, 0.18, lead_bus)

# Scene transition whooshes / FX at exact scene cuts
for cut_t, rev_len in [(4.5, 0.36), (7.0, 0.40), (9.5, 0.38), (12.0, 0.45)]:
    wl, wr = synth_whoosh(rev_len, 280, 5400, reverse=True)
    add_stereo(wl, wr, cut_t - rev_len, 0.44)
    add_pan(synth_impact(0.65), cut_t, 0.0, 0.34, kick_bus)

# Glitch FX at 9.5s (3D -> UI glitch cut)
add_pan(synth_glitch_burst(0.16, 48.0), 9.44, -0.3, 0.36, lead_bus)
add_pan(synth_glitch_burst(0.14, 62.0), 9.50, 0.35, 0.30, lead_bus)

# Stereo glass arpeggio (7.0 - 12.0s: 3D Sculpture + UI Motion!)
arp_l = np.zeros(N_SAMPLES)
arp_r = np.zeros(N_SAMPLES)
arp_patterns = [
    [62, 65, 69, 74, 72, 69, 65, 69],  # 7.0 - 9.5
    [64, 69, 71, 76, 74, 71, 67, 71],  # 9.5 - 12.0
]
for idx, st in enumerate(np.arange(7.0, 12.0, 0.125)):
    pat = arp_patterns[0 if st < 9.5 else 1]
    note = pat[idx % len(pat)] + (12 if (idx // 8) % 2 == 1 and idx % 3 == 0 else 0)
    pl = synth_pluck(note, 0.28)
    pan = math.sin(idx * 0.7) * 0.65
    theta = (pan + 1.0) * (math.pi / 4.0)
    i0 = int(round(st * SR))
    n = min(len(pl), N_SAMPLES - i0)
    if n > 0:
        arp_l[i0:i0+n] += pl[:n] * math.cos(theta) * 0.28
        arp_r[i0:i0+n] += pl[:n] * math.sin(theta) * 0.28
        lead_bus[i0:i0+n] += np.abs(pl[:n]) * 0.25

arp_l, arp_r = stereo_delay(arp_l, arp_r, delay_s=0.375, feedback=0.40, wet=0.38)
left += arp_l
right += arp_r

# UI click ripples inside Scene 5 (10.50s, 10.95s, 11.40s)
for ct, f in [(10.35, 1950), (10.85, 2400), (11.35, 2900)]:
    add_pan(synth_click(f, 0.03), ct, 0.2, 0.30, lead_bus)

# Liquid Flow Riser into THE DROP (12.4 - 14.48s)
rl, rr = synth_riser(2.08, 220, 8200), synth_riser(2.08, 225, 8400)
add_stereo(rl, rr, 12.40, 0.68)

# Tiny breath gap before drop? Subtle mute envelope 14.38 -> 14.49
mute_i0, mute_i1 = int(14.38 * SR), int(14.49 * SR)
left[mute_i0:mute_i1] *= np.linspace(0.35, 0.05, mute_i1 - mute_i0)
right[mute_i0:mute_i1] *= np.linspace(0.35, 0.05, mute_i1 - mute_i0)

# ============================================================
# 14.5 - 17.0s : THE DROP (HYPER-CUT MONTAGE — 0.25s CUTS!)
# ============================================================
add_pan(synth_impact(1.6), 14.50, 0.0, 0.85, drop_bus)

drop_chords = [
    [38, 50, 57, 62, 65],  # Dm
    [38, 50, 57, 62, 69],  # Dm high
    [34, 46, 53, 58, 62],  # Bb
    [36, 48, 55, 60, 64],  # C
    [33, 45, 52, 57, 61],  # A
]
for k, dt in enumerate(np.arange(14.50, 17.00, 0.25)):
    # Punchy hyper-cut kick + aggressive brass stab on EVERY cut!
    add_pan(synth_kick(0.28, 1.35, 42.0), dt, 0.0, 0.96, kick_bus)
    ch = drop_chords[k % len(drop_chords)]
    st = synth_stab(ch, 0.21, grit=1.95)
    add_pan(st, dt, -0.18 if k % 2 == 0 else 0.18, 0.56, drop_bus)
    add_pan(synth_bass_note(ch[0], 0.22, cutoff=1850.0, grit=1.7), dt, 0.0, 0.62, bass_bus)
    if k % 2 == 1:
        add_pan(synth_snare(0.22, 1.3), dt, 0.0, 0.72, snare_bus)
    if k in (2, 5, 7, 9):
        add_pan(synth_glitch_burst(0.11, 55.0 + k * 5), dt + 0.12, 0.3 if k % 2 == 0 else -0.3, 0.28, lead_bus)

# Rapid trap hi-hat flurry
for k, ht in enumerate(np.arange(14.50, 16.95, 0.0625)):
    add_pan(synth_hat(open_hat=(k % 8 == 4)), ht, -0.35 + 0.7 * ((k % 4) / 3.0), 0.16 if k % 2 == 0 else 0.09, lead_bus)

# Drop impact transition riser into end card at 17.0s
wl, wr = synth_whoosh(0.28, 600, 9000, reverse=True)
add_stereo(wl, wr, 16.72, 0.45)

# ============================================================
# 17.0 - 20.0s : SIGNATURE RESOLVE (END CARD)
# ============================================================
add_pan(synth_impact(2.85), 17.00, 0.0, 0.88, kick_bus)
bl, br = synth_bell_chord([50, 57, 62, 64, 69, 74, 76], 3.0)
bl, br = stereo_delay(bl, br, delay_s=0.375, feedback=0.45, wet=0.42)
add_stereo(bl, br, 17.00, 0.92)
pl, pr = synth_pad_chord([50, 57, 62, 64, 69], 2.95, bright=1450.0)
add_stereo(pl, pr, 17.00, 0.48)

# Gentle master fade-out on final 0.55s
fade_n = int(SR * 0.55)
fade_curve = np.linspace(1.0, 0.0, fade_n) ** 1.6
left[-fade_n:] *= fade_curve
right[-fade_n:] *= fade_curve

# Subtle warm bus compression / soft-clipping + peak normalize
master = np.stack([left, right], axis=1)
master = np.tanh(master * 0.92)
peak = np.max(np.abs(master))
if peak > 0:
    master = master * (0.91 / peak)

os.makedirs("output", exist_ok=True)
wav_path = os.path.join("output", "soundtrack.wav")
pcm = np.clip(master * 32767.0, -32768, 32767).astype(np.int16)
with wave.open(wav_path, "wb") as wf:
    wf.setnchannels(2)
    wf.setsampwidth(2)
    wf.setframerate(SR)
    wf.writeframes(pcm.tobytes())

# Build per-frame envelope JSON (60 FPS -> 1200 frames)
def frame_env(bus, smooth_decay=0.82):
    hop = SR // FPS
    raw = []
    for f in range(N_FRAMES):
        chunk = bus[f * hop:(f + 1) * hop]
        val = float(np.sqrt(np.mean(chunk * chunk))) if len(chunk) else 0.0
        raw.append(val)
    mx = max(raw) if max(raw) > 1e-6 else 1.0
    out = []
    prev = 0.0
    for v in raw:
        nv = min(1.0, v / mx)
        prev = max(nv, prev * smooth_decay)
        out.append(round(prev, 4))
    return out

mono_mix = 0.5 * (master[:, 0] + master[:, 1])
beat_data = {
    "fps": FPS,
    "duration": DURATION,
    "bpm": BPM,
    "frames": N_FRAMES,
    "energy": frame_env(np.abs(mono_mix), 0.78),
    "kick": frame_env(kick_bus, 0.74),
    "snare": frame_env(snare_bus, 0.72),
    "bass": frame_env(bass_bus, 0.80),
    "lead": frame_env(lead_bus, 0.76),
    "drop": frame_env(drop_bus, 0.75),
}

json_path = os.path.join("output", "beat_data.json")
with open(json_path, "w", encoding="utf-8") as jf:
    json.dump(beat_data, jf)

print(f"Generated {wav_path} ({len(pcm)} samples, {DURATION:.2f}s, peak={peak:.3f})")
print(f"Generated {json_path} ({N_FRAMES} frames)")
