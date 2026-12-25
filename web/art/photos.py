"""Prepares the pictures for the page: python web/art/photos.py <folder with city.png, kettle.png, agent.jpg, customer.jpg>"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

IN, OUT = Path(sys.argv[1]), Path(__file__).resolve().parents[2] / "saboot/api/static"


def night(im, keep=.22):
    """Light from the same city: dark violet shadows, pink middle, warm highlights."""
    a = np.asarray(im.convert("RGB")).astype(float) / 255; l = (a @ [.3, .59, .11]); l = np.clip((l - .04) / .9, 0, 1) ** 1.15
    stops = [0, .22, .5, .78, 1]; c = np.array([[14, 6, 34], [62, 14, 96], [196, 34, 128], [255, 126, 120], [255, 226, 205]]) / 255
    g = np.stack([np.interp(l, stops, c[:, i]) for i in range(3)], -1); return Image.fromarray((np.clip(g * (1 - keep) + a * keep * .8, 0, 1) * 255).astype("uint8"))


def save(im, name, width, **k):
    if im.width > width: im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    im.save(OUT / name, **k); print(name, im.size, (OUT / name).stat().st_size // 1024, "KB")


if (IN / "agent.jpg").exists():
    save(night(Image.open(IN / "agent.jpg")), "agent.webp", 1024, quality=82); save(night(Image.open(IN / "customer.jpg").crop((130, 90, 1024, 683))), "customer.webp", 1024, quality=82)
if (IN / "kettle.png").exists():
    save(Image.open(IN / "city.png").convert("RGB"), "city.webp", 2400, quality=80); save(Image.open(IN / "kettle.png"), "kettle.webp", 2400, quality=84, alpha_quality=90, method=6)
