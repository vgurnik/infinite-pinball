"""Render short mono cues offline with NumPy. Audio never uses the gameplay RNG."""
from pathlib import Path
import wave
import numpy as np

ROOT = Path(__file__).resolve().parents[1] / 'assets/audio'
RATE = 44100
TAU = np.pi * 2
rng = np.random.default_rng(42)


def time(duration):
    return np.arange(round(duration * RATE)) / RATE


def save(name, samples, peak=.55):
    fade = min(round(.012 * RATE), len(samples)//4)
    samples[-fade:] *= np.linspace(1, 0, fade)
    samples[:40] *= np.linspace(0, 1, 40)
    audio = samples / np.max(np.abs(samples)) * peak
    with wave.open(str(ROOT / (name + '.wav')), 'wb') as out:
        out.setparams((1, 2, RATE, 0, 'NONE', ''))
        out.writeframes((audio * 32767).astype('<i2').tobytes())


def guitar(note, duration):
    t = time(duration)
    frequency = 440 * 2**((note - 69) / 12)
    out = t*0
    for ratio in [1, 1.497, 2.007]:
        phase = TAU * ratio * frequency * (t + .0007*(1-np.exp(-58*t)))
        out += sum(np.sin(n*phase+.05*n) * np.exp(-n*t*1.3) / n for n in range(1,9))
    pick = rng.normal(0, .35, len(t)) * np.exp(-t*120)
    out = np.tanh(2.6*out + pick)
    out = np.convolve(out, np.hanning(15)/7, mode='same')
    return (out + np.sin(TAU*frequency*t)*.46) * np.exp(-4*t) * np.minimum(1, (duration-t)*42)


for index, notes in enumerate([(35,35,38),(35,40,35),(38,37,35),(42,38,35),(35,35,42)],1):
    signal = time(.47)*0
    for j, note in enumerate(notes):
        offset = round((0,.086,.173)[j]*RATE)
        stroke = guitar(note, .084 if j<2 else .29)
        signal[offset:offset+len(stroke)] += stroke
    save('riff_v'+str(index), signal, .43)

t = time(1.05)
whine = np.sin(TAU*(145*t-22*t*t)) + .7*np.sin(TAU*(151*t-22*t*t))
pulse = .3 + .7*(np.cos(8*np.pi*t)+1)/2
slam = np.sin(TAU*(46*t+1.9*(1-np.exp(-36*t))))*np.exp(-5*t)
save('alarm', .48*whine*pulse*np.exp(-1.3*t)+slam, .64)
t = time(.57)
dust = np.convolve(rng.normal(0,1,len(t)),np.hanning(21)/6,mode='same')
save('blast', (dust + np.sin(TAU*(37*t+2.7*(1-np.exp(-40*t)))))*np.exp(-7*t), .82)
save('gust', dust*np.sin(t*np.pi/.57)**2, .27)
save('reverse', np.sin(TAU*(1100*t-850*t*t))*(.2+.8*np.sin(26*t)**2)*np.exp(-4*t))
save('charge', np.sin(TAU*(140*t+600*t*t)) * np.exp(-5*t), .35)
t=time(.18)
save('tick', (np.sin(TAU*988*t)+np.sin(TAU*1482*t))*np.exp(-26*t), .30)
save('short', rng.normal(0,1,len(t))*np.sign(np.sin(TAU*48*t))*np.exp(-20*t), .46)
