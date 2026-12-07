"""Original, deterministic 104 BPM instrumental sketch for the personal wrap.

No samples, generative services or third-party recordings. The authored beat grid
is shared with the picture edit. Writes stereo PCM; FFmpeg handles mastering.
"""
from array import array
import json
import math
from pathlib import Path
import random
import wave

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'web/prototypes/scored-wrap/composition/assets'
SR, BPM = 44100, 104
BEAT = 60 / BPM
DURATION = 48 * BEAT
N = round(DURATION * SR)
TAU = math.tau


def compose():
    left, right = array('f', [0]) * N, array('f', [0]) * N
    rng = random.Random(104)

    def add(at, seconds, signal, gain=1, pan=0, echo=False):
        start = round(at * SR)
        count = min(round(seconds * SR), N - start)
        l, r = math.sqrt((1 - pan) / 2), math.sqrt((1 + pan) / 2)
        delays = ((0, 1, l, r),)
        if echo:
            delays += ((round(BEAT * .75 * SR), .20, r, l),
                       (round(BEAT * 1.5 * SR), .08, l, r))
        for i in range(count):
            t = i / SR
            value = signal(t) * gain
            for offset, level, lp, rp in delays:
                j = start + i + offset
                if j < N:
                    left[j] += value * level * lp
                    right[j] += value * level * rp

    def note(midi, at, seconds, gain=.09, pan=0, soft=False):
        f = 440 * 2 ** ((midi - 69) / 12)

        def signal(t):
            attack = 1 - math.exp(-t / (.075 if soft else .008))
            release = min(1, max(0, (seconds - t) / .24))
            env = attack * math.exp(-t / (1.3 if soft else .42)) * release
            # Bell-like electric keys with a soft harmonic tail.
            return env * (math.sin(TAU * f * t + .65 * math.sin(TAU * f * 2 * t) * math.exp(-t * 8))
                          + .13 * math.sin(TAU * f * 3 * t) * math.exp(-t * 6))
        add(at, seconds, signal, gain, pan, echo=True)

    chords = ([49,52,56,59,63], [45,52,56,59,61],
              [52,56,59,63,66], [47,54,57,61,64])
    progression = [0,0,1,1,2,2,3,3,1,1,0,0]
    events = []
    # Warm, spread voicings under every section, with room between notes.
    for bar, chord_id in enumerate(progression):
        at = bar * 4 * BEAT
        intensity = .048 if bar in (8,9) else .063
        for j, pitch in enumerate(chords[chord_id]):
            note(pitch, at + j * .026, 3.8 * BEAT, intensity,
                 pan=(j - 2) * .27, soft=True)
        events.append({'time':round(at, 6),'event':'bar','bar':bar + 1})

    # A small three-note signature introduces the deck and returns at the end.
    for offset, pitch in ((.25,73),(.75,75),(1.5,80)):
        note(pitch, offset * BEAT, 1.3, .12, pan=-.2 + offset * .25)
        note(pitch, (40 + offset) * BEAT, 1.45, .12, pan=.2 - offset * .25)

    for beat in range(48):
        bar, step = divmod(beat, 4)
        # X7's first two beats hold tension; the metric and kick land together.
        full = bar in (2,3,10,11) and beat >= 10
        light = bar in (1,4,5,6,7)
        if full or light:
            for off in (0, .52):
                noise = [rng.uniform(-1, 1) for _ in range(round(.075 * SR))]
                def hat(t, noise=noise):
                    i = min(len(noise) - 1, int(t * SR))
                    return (noise[i] - (noise[i-1] if i else 0)) * math.exp(-t * 65)
                add((beat + off) * BEAT, .075, hat,
                    .027 if full else .013, pan=.38 if off else -.2)
        if (full and step in (0,2)) or (light and step == 0):
            def kick(t):
                phase = TAU * (47 * t + 80 * .022 * (1 - math.exp(-t / .022)))
                return math.sin(phase) * math.exp(-t * 12) * min(1, t / .003)
            add(beat * BEAT, .45, kick, .55 if full else .31)
        if full and step in (1,3):
            noise = [rng.uniform(-1, 1) for _ in range(round(.16 * SR))]
            def clap(t, noise=noise):
                i = min(len(noise) - 1, int(t * SR))
                env = math.exp(-t * 28) * (1 - math.exp(-t * 900))
                return env * (.6 * noise[i] + .2 * math.sin(TAU * 190 * t))
            add(beat * BEAT, .16, clap, .17, pan=.08)
        if full or light or bar in (8,9):
            if step in (0,2) or (full and step == 3):
                root = chords[progression[bar]][0] - 12
                f = 440 * 2 ** ((root - 69) / 12)
                seconds = BEAT * (.72 if full else 1.4)
                def bass(t, f=f, seconds=seconds):
                    env = min(1, t / .018) * min(1, max(0,(seconds-t)/.08)) * math.exp(-t * 1.8)
                    return env * (math.sin(TAU*f*t) + .22 * math.sin(TAU*f*2*t))
                add(beat * BEAT, seconds, bass, .25 if full else .16)
        # A few offbeat plucks provide a groove without filling the quote.
        if full and step in (0,2):
            chord = chords[progression[bar]]
            note(chord[2] + 12, (beat + .75) * BEAT, .8, .095, pan=-.4)
            note(chord[3] + 12, (beat + 1.5) * BEAT, .8, .065, pan=.45)

    # A soft reverse breath before the main reveal, then a harmonic accent.
    reveal = 10 * BEAT
    noise = [rng.uniform(-1,1) for _ in range(round(.45 * SR))]
    add(reveal - .45, .45, lambda t: noise[min(len(noise)-1,int(t*SR))] * (t/.45)**3,
        .025, pan=.2)
    for pitch in (73,80,87):
        note(pitch,reveal,1.4,.10,pan=(pitch-80)/16)
    events.append({'time':reveal,'event':'X7 metric + bass/drum drop'})
    events += [{'time':16*BEAT,'event':'thesis: lighter drums'},
               {'time':32*BEAT,'event':'loss: drums drop out'},
               {'time':40*BEAT,'event':'recap: full arrangement returns'}]

    # Gentle master saturation and a musical final tail.
    peak = max(max(map(abs,left)),max(map(abs,right)))
    gain = .86 / max(peak, .01)
    pcm = array('h')
    for i in range(N):
        fade = min(1,i/(SR*.015),max(0,(N-i)/(SR*.65)))
        pcm.append(round(math.tanh(left[i]*gain)*fade*32760))
        pcm.append(round(math.tanh(right[i]*gain)*fade*32760))
    OUT.mkdir(parents=True,exist_ok=True)
    with wave.open(str(OUT/'score-raw.wav'),'wb') as f:
        f.setnchannels(2);f.setsampwidth(2);f.setframerate(SR);f.writeframes(pcm.tobytes())
    (OUT/'score-cues.json').write_text(json.dumps({'bpm':BPM,'beatSeconds':BEAT,
        'duration':DURATION,'bars':12,'events':events,'provenance':
        'Original deterministic synthesized score; no external samples or recordings.'},indent=2)+'\n')
    print(f'Composed {DURATION:.6f}s stereo score at {BPM} BPM.')


if __name__=='__main__':
    compose()
