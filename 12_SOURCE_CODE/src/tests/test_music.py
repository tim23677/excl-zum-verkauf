"""The videos get original, generated background music: check the loop and the muxed audio stream."""
import json
import shutil
import struct
import subprocess
import sys
import wave
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "assets"))
import music  # noqa: E402
import videos  # noqa: E402

FFMPEG = shutil.which("ffmpeg")


def test_loop_is_audible_quiet_and_seamless(tmp_path):
    music.write_loop(tmp_path / "a.wav")
    with wave.open(str(tmp_path / "a.wav")) as w:
        n = w.getnframes()
        data = struct.unpack(f"<{n}h", w.readframes(n))
    assert n == int(music.LOOP_SECONDS * music.RATE)
    assert 3000 < max(map(abs, data)) < 20000                       # audible, never clipping
    assert abs(data[0]) < 200 and abs(data[-1]) < 400               # loops without a click


@pytest.mark.skipif(not FFMPEG, reason="ffmpeg not installed")
def test_music_is_muxed_to_the_video_length(tmp_path):
    silent = tmp_path / "v.mp4"
    subprocess.run([FFMPEG, "-loglevel", "error", "-f", "lavfi", "-i", "color=c=navy:s=320x180:d=20", "-pix_fmt", "yuv420p", str(silent)], check=True)
    out = tmp_path / "out.mp4"
    videos.add_music(str(silent), str(out), 20.0)
    info = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(out)]))
    streams = {s["codec_type"]: s for s in info["streams"]}
    assert streams["audio"]["codec_name"] == "aac"
    assert abs(float(streams["audio"]["duration"]) - 20) < 0.3 and abs(float(streams["video"]["duration"]) - 20) < 0.3
