"""Ашық веб-беттің (мысалы, GitHub Actions іске қосуының) скриншоты — Edge headless."""
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


def shot(url: str, out: Path, width=1400, height=1100, crop_top=0):
    tmp = Path(tempfile.mkdtemp()) / "s.png"
    subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--virtual-time-budget=15000",
                    f"--window-size={width},{height}", f"--screenshot={tmp}", url], capture_output=True, check=False)
    im = Image.open(tmp).convert("RGB")
    im = im.crop((0, crop_top, im.width, im.height))
    box = ImageChops.difference(im, Image.new("RGB", im.size, (255, 255, 255))).getbbox()
    im.crop((0, 0, im.width, min(im.height, box[3] + 20))).save(out)


if __name__ == "__main__":
    shot(sys.argv[1], Path(sys.argv[2]), crop_top=int(sys.argv[3]) if len(sys.argv) > 3 else 0)
