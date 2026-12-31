#!/usr/bin/env python3
"""Writes small recordings of every kind for src/pulse/sound_tests.blood, with ffmpeg.

usage: python3 -I pulse/tools/gen_sound_tests.py FOLDER
       python3 -I pulse/tools/embed_assets.py FOLDER pulse.internal.sound_tests pulse/src/pulse/internal/sound_tests_assets.blood

Each has a tenth of a second of a tone of 880 Hz at half the loudness there is. If it has two channels, the right one is silent. The
name tells the kind, the channels and the rate.
"""
import subprocess
import sys
from pathlib import Path

FILES = {
    'pcm16-2-44100.wav': ['-c:a', 'pcm_s16le'],
    'pcm24-1-48000.wav': ['-c:a', 'pcm_s24le'],
    'float-1-22050.wav': ['-c:a', 'pcm_f32le'],
    'flac-2-44100.flac': ['-c:a', 'flac'],
    'constant-2-44100.mp3': ['-c:a', 'libmp3lame', '-b:a', '64k'],
    'variable-1-44100.mp3': ['-c:a', 'libmp3lame', '-q:a', '6', '-metadata', 'title=A tone'],
    'old-1-22050.mp3': ['-c:a', 'libmp3lame', '-b:a', '32k', '-write_xing', '0', '-id3v2_version', '0'],
}


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    for name, options in FILES.items():
        channels, rate = name.split('.')[0].split('-')[1:]
        tone = '0.5*sin(2*PI*880*t)' + ('|0' if channels == '2' else '')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f"aevalsrc='{tone}':s={rate}:d=0.1", '-bitexact', *options, folder / name], check=True)
    print(f'{folder}: {len(FILES)} recordings')


main()
