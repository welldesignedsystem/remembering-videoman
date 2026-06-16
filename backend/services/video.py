import subprocess
import tempfile
from pathlib import Path

FRAME_INTERVAL = 2


def extract_frames(video_bytes: bytes) -> list[bytes]:
    frames: list[bytes] = []
    with tempfile.TemporaryDirectory() as tmpdir:
        video_path = Path(tmpdir) / "input.mp4"
        video_path.write_bytes(video_bytes)

        subprocess.run(
            [
                "ffmpeg",
                "-i", str(video_path),
                "-vf", f"fps=1/{FRAME_INTERVAL}",
                "-q:v", "2",
                f"{tmpdir}/frame_%04d.jpg",
            ],
            capture_output=True,
            check=True,
        )

        for f in sorted(Path(tmpdir).glob("frame_*.jpg")):
            frames.append(f.read_bytes())

    return frames
