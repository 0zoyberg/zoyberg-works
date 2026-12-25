import sys,numpy as np,OpenImageIO as oiio
a=sys.argv[sys.argv.index('--')+1:]; I=oiio.ImageInput.open(a[0]); p=I.read_image('float')[...,:3]*255@np.array((.2126,.7152,.0722))
for b in a[1:]:
    x0,y0,x1,y1=map(int,b.split(',')); q=p[y0:y1,x0:x1]; h,w=q.shape; s=q[:h//8*8,:w//8*8].reshape(h//8,8,w//8,8).mean((1,3)); print(b,'RGB mean',q.mean().round(1),'std of 8px blocks',s.std().round(1),'range',s.min().round(0),s.max().round(0))
