"""Keep real processing times and mix the application's own feedback sounds."""
import json
import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg


def encode(source, timing):
    args = [imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y", "-i", source]
    filters = ["[0:v]setpts=PTS-STARTPTS[video]"]
    audio = []
    for i, cue in enumerate(timing["cues"], 1):
        timestamp = cue["time"]
        args.extend(["-i", str(Path("frontend/public/sounds") / (cue["name"] + ".wav"))])
        filters.append(f"[{i}:a]volume=0.45,adelay={round(timestamp * 1000)}:all=1[a{i}]")
        audio.append(f"[a{i}]")
    if audio:
        filters.append("".join(audio) + f"amix=inputs={len(audio)}:normalize=0,apad[sound]")
    args.extend(["-filter_complex", ";".join(filters), "-map", "[video]"])
    if audio:
        args.extend(["-map", "[sound]", "-c:a", "aac", "-shortest"])
    args.extend(["-c:v", "libx264", "-preset", "veryfast", "-threads", "2", "-crf", "18",
                 "-pix_fmt", "yuv420p", "-movflags", "+faststart", "demo/Butler-local-demo.mp4"])
    subprocess.run(args, check=True)


if __name__ == "__main__":
    encode(sys.argv[1], json.loads(sys.argv[2]))
