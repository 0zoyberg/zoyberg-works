"""Readout + video.  assemble.py frames_dir out.mp4 crf [first last]"""
import sys, os, subprocess
sys.path.insert(0, 'src')
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from motion import lean, tof
src, out, crf = sys.argv[1:4]
F = 'System/Library/Fonts/Helvetica.ttc'


def text(f):
    v = f'{lean(tof(f)):.2f}'
    v = '0.00' if v == '-0.00' else v
    return 'LEAN ' + v.replace('-', '\u2212') + '\u00b0'


def draw(im, f):
    """Small white Helvetica, bottom left, soft shadow; digits sit on a fixed grid so they do not jitter."""
    s = im.width / 1080
    fo = ImageFont.truetype('/' + F, round(30 * s))
    sh, tx = Image.new('L', im.size, 0), Image.new('L', im.size, 0)
    a, b = ImageDraw.Draw(sh), ImageDraw.Draw(tx)
    x, y = 48 * s, im.height - 74 * s
    w = fo.getlength('0')
    t = text(f)
    for c in t:
        cw = w if c.isdigit() else fo.getlength(c)
        for dr in (a, b):
            dr.text((x + (cw - fo.getlength(c)) / 2, y), c, font=fo, fill=255)
        x += cw
    sh = sh.filter(ImageFilter.GaussianBlur(4 * s)).point(lambda v: min(255, int(v * 1.5)))
    im = Image.composite(Image.new('RGB', im.size, (0, 0, 0)), im, sh.point(lambda v: int(v * .55)))
    return Image.composite(Image.new('RGB', im.size, (255, 255, 255)), im, tx)


if __name__ == '__main__':
    n = Image.open(f'{src}/0001.png').width
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{n}x{n}', '-r', '24', '-i', '-', '-i', 'out/sound.wav',
                          '-map', '0:v', '-map', '1:a', '-vf', 'scale=out_color_matrix=bt709:out_range=tv', '-c:v', 'libx264', '-preset', 'slow', '-crf', crf, '-x264-params', 'keyint=360:scenecut=0:zones=0,0,q=8', '-pix_fmt', 'yuv420p',
                          '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-c:a', 'aac', '-aac_coder', 'fast', '-b:a', '192k', '-t', '15',
                          '-map_metadata', '-1', '-fflags', '+bitexact', '-flags:v', '+bitexact', '-flags:a', '+bitexact', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
    for f in range(1, 361):
        p.stdin.write(draw(Image.open(f'{src}/{f:04d}.png').convert('RGB'), f).tobytes())
    p.stdin.close(); assert p.wait() == 0
    print('wrote', out)
