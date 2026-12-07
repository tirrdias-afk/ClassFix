"""Терминал шығысын (мәтін файлын) есепке арналған PNG суретке айналдыру (Edge headless)."""
import html
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


def render(src: Path, out: Path, title: str, width=1500):
    text = src.read_text(encoding="utf-8", errors="replace")
    body = html.escape(text)
    for word, color in (("PASSED", "#4ade80"), ("passed", "#4ade80"), ("FAILED", "#f87171"),
                        ("failed", "#f87171"), ("No issues identified.", "#4ade80")):
        body = body.replace(word, f'<b style="color:{color}">{word}</b>')
    page = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
body{{margin:0;background:#0f172a}} .bar{{background:#1e293b;color:#cbd5e1;font:14px Segoe UI;padding:8px 14px}}
pre{{margin:0;padding:12px 16px;color:#e2e8f0;font:13px/1.45 Consolas,monospace;white-space:pre-wrap}}
</style></head><body><div class="bar">● ● ●&nbsp;&nbsp; {html.escape(title)}</div><pre>{body}</pre></body></html>"""
    tmp = Path(tempfile.mkdtemp())
    (tmp / "t.html").write_text(page, encoding="utf-8")
    lines = text.count("\n") + 4
    shot = tmp / "t.png"
    subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--window-size={width},{lines * 19 + 80}",
                    f"--screenshot={shot}", (tmp / "t.html").as_uri()], capture_output=True, check=False)
    im = Image.open(shot).convert("RGB")
    bg = Image.new("RGB", im.size, (15, 23, 42))
    box = ImageChops.difference(im, bg).getbbox()
    im.crop((0, 0, im.width, min(im.height, box[3] + 14))).save(out)


if __name__ == "__main__":
    render(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
