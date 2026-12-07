"""Derive three phase-aligned arrangements of the approved Baglore recording.

Run after Demucs separation using its temporary Python environment (numpy and
soundfile). No new song is generated. All mixes share the same eight-bar loop,
sample count, seam treatment, master gain and timing.
"""
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT/'web/prototypes/scored-wrap/composition/assets/smooth-groove-source.mp3'
STEMS = ROOT/'outputs/baglore-adaptive-music-2026-12-07/stems/htdemucs/smooth-groove-source'
DEST = ROOT/'web/assets/music/baglore-groove'
SR, BPM, BARS = 44100, 104, 8
START = 4.655  # Measured beat 8 in the approved source, before any head trim.
FRAMES = round(BARS*4*60/BPM*SR)


def decode(path):
    raw = subprocess.check_output(['ffmpeg','-v','error','-i',str(path),
        '-ar',str(SR),'-ac','2','-f','f32le','-'])
    return np.frombuffer(raw,dtype='<f4').reshape(-1,2).copy()


def loop(audio):
    start = round(START*SR)
    result = audio[start:start+FRAMES].copy()
    if len(result)!=FRAMES:
        raise ValueError('Source cannot cover the complete loop')
    # Blend a short region across the musical boundary, preserving the bar length.
    # At the join both sides approach the same average of head and tail waveform.
    seam = round(.04*SR)
    w = np.linspace(0,.5,seam,endpoint=False,dtype=np.float32)[:,None]
    result[-seam:] = result[-seam:]*(1-w)+audio[start-seam:start]*w
    w = np.linspace(.5,1,seam,endpoint=False,dtype=np.float32)[:,None]
    result[:seam] = audio[start:start+seam]*w+audio[start+FRAMES:start+FRAMES+seam]*(1-w)
    # Close the discrete endpoint too: a sub-millisecond cosine correction keeps
    # PCM quantization from leaving a discontinuity at the loop boundary.
    correction=(1-np.cos(np.linspace(0,np.pi,32,dtype=np.float32)))/2
    result[-32:] -= correction[:,None]*(result[-1]-result[0])
    return result


def main():
    source = decode(SOURCE)
    drums, bass = decode(STEMS/'drums.wav'), decode(STEMS/'bass.wav')
    n = min(len(source),len(drums),len(bass))
    source,drums,bass = source[:n],drums[:n],bass[:n]
    # Retain accompaniment and separation residual. Unity stem gains reconstruct
    # the original mix, instead of replacing it with an approximate re-synthesis.
    music = source-drums-bass
    weights = {'full':{'music':1,'bass':1,'drums':1},
               'light':{'music':1,'bass':.82,'drums':.24},
               'sparse':{'music':1,'bass':.28,'drums':0}}
    versions = {name:loop(music*w['music']+bass*w['bass']+drums*w['drums'])
                for name,w in weights.items()}
    gain = min(1,.88/max(float(np.max(np.abs(v))) for v in versions.values()))
    DEST.mkdir(parents=True,exist_ok=True)
    manifest = {'version':1,'name':'Baglore groove','bpm':BPM,'bars':BARS,
                'sampleRate':SR,'channels':2,'frames':FRAMES,'duration':FRAMES/SR,
                'crossfadeSeconds':2*60/BPM,'files':{},'arrangements':{}}
    for name, audio in versions.items():
        audio *= gain
        path = DEST/f'{name}.wav'
        sf.write(path,audio,SR,subtype='PCM_16')
        reread,rate = sf.read(path,dtype='float32',always_2d=True)
        assert rate==SR and reread.shape==(FRAMES,2)
        manifest['files'][name] = path.name
        manifest['arrangements'][name] = {
            'weights':weights[name], 'peak':float(np.max(np.abs(reread))),
            'rmsDbfs':float(20*np.log10(np.sqrt(np.mean(reread**2))+1e-12)),
            'seamJump':float(np.max(np.abs(reread[0]-reread[-1]))),
            'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'bytes':path.stat().st_size}
    (DEST/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    receipt = {'source':str(SOURCE.relative_to(ROOT)),
        'sourceSha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        'generationTaskId':'82ebe100-4ca0-40fb-92da-67faec09f30d',
        'separation':'Demucs 4.0.1 htdemucs; CPU; shifts=0; segment=7; float32',
        'sourceStartSeconds':START,'loopSeamBlendSeconds':.04,'commonMasterGain':gain,
        'manifest':manifest,'limitation':'Separated stems can retain some bleed; these are derived arrangements of the approved mix.'}
    (STEMS.parents[1]/'arrangements.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps({'duration':manifest['duration'],'frames':FRAMES,
        'arrangements':manifest['arrangements']},indent=2))


if __name__=='__main__':
    main()
