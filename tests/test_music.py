import hashlib
import json
from pathlib import Path
import struct
import subprocess
import unittest
import wave

ROOT=Path(__file__).resolve().parents[1]


class AdaptiveMusicTests(unittest.TestCase):
    def test_music_playback_lifecycle_and_crossfade_regressions(self):
        run=subprocess.run(['node','--test','tests/music.test.mjs'],cwd=ROOT,
                           capture_output=True,text=True,timeout=20)
        self.assertEqual(run.returncode,0,run.stdout+run.stderr)

    def test_actual_arrangements_share_frame_count_and_have_closed_loop_seams(self):
        folder=ROOT/'web/assets/music/baglore-groove'
        manifest=json.loads((folder/'manifest.json').read_text())
        self.assertEqual(set(manifest['files']),{'full','light','sparse'})
        self.assertAlmostEqual(manifest['duration'],8*4*60/104,places=4)
        digests=[]
        for name,file in manifest['files'].items():
            path=folder/file
            with wave.open(str(path)) as audio:
                self.assertEqual((audio.getframerate(),audio.getnchannels(),audio.getsampwidth()),(44100,2,2))
                self.assertEqual(audio.getnframes(),manifest['frames'])
                first=struct.unpack('<hh',audio.readframes(1))
                audio.setpos(audio.getnframes()-1)
                self.assertEqual(struct.unpack('<hh',audio.readframes(1)),first)
            digest=hashlib.sha256(path.read_bytes()).hexdigest();digests.append(digest)
            self.assertEqual(digest,manifest['arrangements'][name]['sha256'])
        self.assertEqual(len(set(digests)),3)
        self.assertGreater(manifest['arrangements']['full']['rmsDbfs'],manifest['arrangements']['light']['rmsDbfs'])
        self.assertGreater(manifest['arrangements']['light']['rmsDbfs'],manifest['arrangements']['sparse']['rmsDbfs'])


if __name__=='__main__':
    unittest.main()
