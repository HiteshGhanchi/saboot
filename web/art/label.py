"""Draws the shipping label and the printed signs for the parcel: python web/art/label.py <folder>"""
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

out = Path(sys.argv[1]); random.seed(4)
def font(size, bold=True):
    for n in (("arialbd.ttf", "DejaVuSans-Bold.ttf") if bold else ("arial.ttf", "DejaVuSans.ttf")):
        try: return ImageFont.truetype(n, size)
        except OSError: pass
    return ImageFont.load_default(size)

im = Image.new("RGB", (1200, 840), (244, 240, 232)); d = ImageDraw.Draw(im); ink = (24, 16, 34)
k = 4.4; P = lambda x, y: (60 + x * k, 46 + y * k)
d.rounded_rectangle([*P(2, 1), *P(30, 24)], 16, fill=(229, 23, 143)); d.polygon([P(*q) for q in ((2, 18), (30, 18), (30, 28), (26.5, 24), (23, 28), (19.5, 24), (16, 28), (12.5, 24), (2, 34))], fill=(229, 23, 143)); d.rectangle([*P(8, 7.3), *P(24, 10.7)], fill="white"); d.rectangle([*P(8, 14.8), *P(17, 18.2)], fill="white")
d.text((220, 62), "SABOOT DEMO SHOP", font=font(66), fill=ink); d.text((222, 142), "Order SB-10482", font=font(48, False), fill=ink)
d.line([60, 226, 1140, 226], fill=ink, width=7); d.text((60, 254), "1 x KETTLE", font=font(104), fill=ink); d.text((62, 380), "Delivered 2 Jan", font=font(54, False), fill=ink); d.line([60, 468, 1140, 468], fill=ink, width=7)
x = 60
while x < 1120: w = random.choice((5, 5, 9, 14)); d.rectangle([x, 506, x + w, 730], fill=ink); x += w + random.choice((5, 8, 13))
d.text((330, 744), "SB 10482 0102 27", font=font(52, False), fill=ink); im.save(out / "label.png")

im = Image.new("RGBA", (900, 420), (0, 0, 0, 0)); d = ImageDraw.Draw(im); c = (20, 8, 14, 235)
for x in (60, 250): d.polygon([(x, 190), (x + 80, 60), (x + 160, 190), (x + 110, 190), (x + 110, 330), (x + 50, 330), (x + 50, 190)], fill=c)
d.rectangle([60, 350, 410, 374], fill=c); d.polygon([(560, 60), (780, 60), (760, 190), (690, 236), (690, 340), (750, 352), (750, 374), (590, 374), (590, 352), (650, 340), (650, 236), (580, 190)], fill=c); d.line([(690, 60), (655, 110), (694, 142), (662, 190)], fill=(0, 0, 0, 0), width=12); im.save(out / "signs.png")
