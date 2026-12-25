"""mean 8-bit colour, luma and R/B of boxes: lum.py file x0,y0,x1,y1 ..."""
import sys,numpy as np,OpenImageIO as oiio
a=sys.argv[sys.argv.index('--')+1:]; I=oiio.ImageInput.open(a[0]); p=I.read_image('float')[...,:3]*255
for b in a[1:]:
    x0,y0,x1,y1=map(int,b.split(',')); q=p[y0:y1,x0:x1].reshape(-1,3); m=q.mean(0); l=q@np.array((.2126,.7152,.0722)); print(b,'RGB',m.round(0),'L',l.mean().round(1),'min',l.min().round(0),'max',l.max().round(0),'R/B',round(m[0]/m[2],2))
