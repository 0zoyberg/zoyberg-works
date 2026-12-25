"""flicker between two neighbouring frames in calm areas: mean abs difference of 8-bit luma after a 9 px blur, camera moves a little, so only smooth areas count"""
import numpy as np,OpenImageIO as oiio
def L(p): I=oiio.ImageInput.open(p); a=I.read_image('float')[...,:3]*255@np.array((.2126,.7152,.0722)); h,w=a.shape; return a[:h//12*12,:w//12*12].reshape(h//12,12,w//12,12).mean((1,3))
a,b=L('tests/film_230_44.png'),L('tests/film_231_44.png'); g=np.hypot(*np.gradient(a)); k=g<np.percentile(g,40); d=np.abs(a-b); print('FLICK calm blocks',k.sum(),'mean',d[k].mean().round(2),'p95',np.percentile(d[k],95).round(2),'of 255')
