# Two halves (chat | terminal) + synthesised storm sound. 11 s, 24 fps, 1080x1350.
import numpy as np, subprocess, wave, os
from scipy.signal import butter, sosfilt
from PIL import Image, ImageDraw, ImageFont
SR=48000; D=11.0; n=int(SR*D); t=np.arange(n)/SR; rng=np.random.default_rng(7)
W=os.path.dirname(os.path.abspath(__file__)); P=os.path.dirname(W)
def bp(x,lo,hi,o=2):
    if lo: x=sosfilt(butter(o,lo,'high',fs=SR,output='sos'),x)
    if hi: x=sosfilt(butter(o,hi,'low',fs=SR,output='sos'),x)
    return x
def noise(lo,hi):
    a=[]
    for _ in range(2):
        x=bp(rng.standard_normal(n+SR),lo,hi)[SR:]; a.append(x/x.std())
    return np.array(a)
def env(*p): return np.interp(t,[a for a,_ in p],[b for _,b in p])
def hit(at,rise,dec): 
    u=t-at; return np.where(u<0,0,np.where(u<rise,u/rise,np.exp(-(u-rise)/dec)))
gust=1+.35*np.sin(2*np.pi*.31*t+.5)+.2*np.sin(2*np.pi*.73*t)
s =noise(180,900)*.045*gust*env((0,1),(6,1.3),(6.7,.5),(6.9,1),(9.8,.6),(10.3,0))          # wind
s+=noise(2500,9000)*.018*env((0,1),(6.3,1),(6.7,.4),(9.8,.7),(10.1,0),(11,0))              # rain
for a,g in ((-.2,.7),(1.5,.9),(3.1,.7)): s+=noise(350,5000)*.07*g*hit(a,.35,.7)               # surf on rock
s+=noise(25,110)*.16*env((0,.1),(3,.25),(6.3,1.25),(6.7,.45),(6.85,1),(10,.8),(11,0))      # wave rumble
s+=noise(110,600)*.07*env((0,0),(3.5,.1),(6.4,1.1),(6.72,.25),(6.9,.6),(9,.6),(10.2,0))    # wave face
s+=noise(30,220)*.22*hit(6.05,.05,.55)                                                      # thunder
u=np.clip(t-6.8,0,None); f=np.cumsum(32+45*np.exp(-u*7))/SR
s+=np.sin(2*np.pi*f)*.55*hit(6.8,.008,.55)                                                  # boom
s+=noise(60,2500)*.20*hit(6.8,.03,.8)+noise(1500,11000)*.10*hit(6.85,.06,.9)                # crash
s+=noise(120,4500)*.17*env((0,0),(7.6,0),(9.0,.6),(9.95,1.25),(10.12,.1),(11,0))           # foam at camera
s+=noise(30,260)*.24*env((0,0),(9.9,0),(10.08,1),(10.6,.6),(10.98,0),(11,0))               # under water
s=np.tanh(s*1.25); s*=10**(-1.5/20)/abs(s).max(); fd=int(.02*SR); s[:,:fd]*=np.linspace(0,1,fd); s[:,-fd:]*=np.linspace(1,0,fd)
with wave.open(W+'/sound.wav','wb') as w: w.setnchannels(2);w.setsampwidth(2);w.setframerate(SR);w.writeframes((s.T*32767).astype('<i2').tobytes())
im=Image.new('RGBA',(1080,1350)); d=ImageDraw.Draw(im)
F=lambda z,i:ImageFont.truetype('/System/Library/Fonts/HelveticaNeue.ttc',z,index=i)
sh=Image.new('RGBA',im.size); ds=ImageDraw.Draw(sh)
from PIL import ImageFilter
for cx,b in ((270,'Claude chat'),(810,'Terminal')):
    for dd,c in ((ds,(0,0,0,190)),(d,(255,255,255,255))):
        dd.text((cx,66),'Opus 5.6',font=F(30,0),fill=c,anchor='mm'); dd.text((cx,112),b,font=F(46,1),fill=c,anchor='mm')
sh=sh.filter(ImageFilter.GaussianBlur(7)); sh=Image.alpha_composite(sh,sh); d.rectangle((539,0,540,1349),fill=(0,0,0,255))
Image.alpha_composite(sh,im).save(W+'/labels.png')
subprocess.run(['ffmpeg','-v','error','-y','-framerate','24','-i',W+'/chat/frames/%04d.png','-framerate','24','-i',W+'/terminal/frames/%04d.png','-i',W+'/labels.png','-i',W+'/sound.wav',
 '-filter_complex','[0][1]hstack[a];[a][2]overlay,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p[v]','-map','[v]','-map','3:a','-c:v','libx264','-preset','slow','-crf','14','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',
 '-c:a','aac','-b:a','320k','-map_metadata','-1','-movflags','+faststart','-t','11',W+'/2026-12-31-lighthouse-chat-vs-terminal.mp4'],check=True)
