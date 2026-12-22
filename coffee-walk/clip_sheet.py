"""Contact sheets of the real clip frames with frame numbers (Pillow), for counting heel strikes by eye.
usage: clip_sheet.py first last step cols out.jpg [crop x0 y0 x1 y1 in 960-wide frame coords] [tile_w]"""
import sys
from PIL import Image, ImageDraw, ImageFont
a = sys.argv
first, last, step, cols, out = int(a[1]), int(a[2]), int(a[3]), int(a[4]), a[5]
crop = tuple(int(v) for v in a[6:10]) if len(a) >= 10 else None
tw = int(a[10]) if len(a) >= 11 else 320
font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 20)
frames = list(range(first, last + 1, step))
tiles = []
for f in frames:
    im = Image.open(f"work/clip/f_{f:04d}.jpg")
    if crop: im = im.crop(crop)
    th = round(im.height * tw / im.width)
    im = im.resize((tw, th), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 62, 24], fill=(255, 255, 255))
    d.text((4, 2), str(f), fill=(0, 0, 0), font=font)
    tiles.append(im)
rows = (len(tiles) + cols - 1) // cols
th = tiles[0].height
sheet = Image.new("RGB", (cols * tw, rows * th), (40, 40, 40))
for i, t in enumerate(tiles):
    sheet.paste(t, ((i % cols) * tw, (i // cols) * th))
sheet.save(out, quality=88)
print(out, sheet.size, len(tiles), "frames")
