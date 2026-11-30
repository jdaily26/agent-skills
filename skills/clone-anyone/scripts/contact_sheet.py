"""Build a review sheet from numbered PNG edits in their manifest order."""
import argparse
import math
import shutil
import subprocess
import tempfile
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    images = sorted(args.folder.glob("edit-*.png"))
    if not images or not shutil.which("ffmpeg"):
        parser.error("Supply a folder with numbered PNG edits and install ffmpeg.")
    with tempfile.TemporaryDirectory() as tmp:
        for i, img in enumerate(images):
            (Path(tmp) / f"{i:06}.png").symlink_to(img.resolve())
        columns = min(4, len(images))
        layout = f"scale=200:200:force_original_aspect_ratio=decrease,pad=200:200:(ow-iw)/2:(oh-ih)/2,tile={columns}x{math.ceil(len(images)/columns)}"
        subprocess.run(["ffmpeg","-loglevel","error","-y","-i",f"{tmp}/%06d.png","-vf",layout,
                        "-frames:v","1",str(args.folder / "contact-sheet.jpg")],check=True)


if __name__ == "__main__":
    main()
