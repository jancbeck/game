"""Stack results next to each other: sidebyside.py <out.mp4> <still.png|-> <a.mp4> [<b.mp4> ...]   (all the same size and rate).
A leading still image becomes a still video, so the first panel is the unmoving painting."""
import subprocess, sys
out, still, *clips = sys.argv[1:]
cmd = ["/opt/homebrew/bin/ffmpeg", "-y", "-v", "error"]
n = 0
if still != "-":
    cmd += ["-loop", "1", "-framerate", "24", "-i", still]; n += 1
for c in clips:
    cmd += ["-i", c]; n += 1
cmd += ["-filter_complex", f"hstack=inputs={n}:shortest=1", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out]
subprocess.run(cmd, check=True); print(out)
