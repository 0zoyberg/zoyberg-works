# Dust: a fluid simulation on the GPU (Metal compute shaders through Blender's gpu module), then its light, then one VDB file per frame.
import bpy, gpu, os, sys, time, math
import numpy as np
from common import *
M = int(os.environ.get('DUST_M', 16))              # grid = 16M x 15M x 14M cells
N = (16*M, 15*M, 14*M); H = 153.6/N[0]; ORG = np.array([-26., -80., 0.])
F0, F1 = 121, 360; SUB = 2; DT = 1/FPS/SUB
VDBDIR = os.path.join(CACHE, 'dust')
KEYDIR = np.array([-.52, -.62, .59]); KEYDIR /= np.linalg.norm(KEYDIR)   # towards the key light, the same as in scene.py

COMMON = '''
float h31(vec3 p){p=fract(p*vec3(.1031,.1030,.0973));p+=dot(p,p.yxz+33.33);return fract((p.x+p.y)*p.z);}
float vn(vec3 p){vec3 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);
 return mix(mix(mix(h31(i),h31(i+vec3(1,0,0)),f.x),mix(h31(i+vec3(0,1,0)),h31(i+vec3(1,1,0)),f.x),f.y),mix(mix(h31(i+vec3(0,0,1)),h31(i+vec3(1,0,1)),f.x),mix(h31(i+vec3(0,1,1)),h31(i+vec3(1,1,1)),f.x),f.y),f.z);}
float fbm(vec3 p){return .5*vn(p)+.27*vn(p*2.13+7.1)+.15*vn(p*4.31+3.7)+.08*vn(p*8.7+1.3);}
'''
def S(src, samplers, images, push, common=False, defs=''):
    i = gpu.types.GPUShaderCreateInfo(); i.local_group_size(8, 8, 4)
    for k, (n, t) in enumerate(samplers): i.sampler(k, t, n)
    for k, (n, f, t) in enumerate(images): i.image(k, f, t, n, qualifiers={'WRITE'})
    for n, t in push: i.push_constant(t, n)
    i.compute_source((COMMON if common else '')+defs+src); return gpu.shader.create_from_info(i)
T3 = 'FLOAT_3D'
HEAD = 'ivec3 p=ivec3(gl_GlobalInvocationID);ivec3 s=textureSize(%s,0);if(any(greaterThanEqual(p,s)))return;vec3 c=vec3(p)+.5;'

def make():
    P = {}
    back = 'vec3 bt(vec3 c,vec3 s,float k){vec3 a=texture(V,c/s).xyz;vec3 b=texture(V,(c-.5*k*a)/s).xyz;return b;}\n'
    P['adv'] = S(back+'void main(){'+HEAD % 'Q'+'vec3 S=vec3(s);vec3 v=bt(c,S,k);imageStore(O,p,texture(Q,(c-k*v)/S));}', [('V', T3), ('Q', T3)], [('O', 'RGBA16F', T3)], [('k', 'FLOAT')])
    P['mac'] = S(back+'void main(){'+HEAD % 'Q'+'''vec3 S=vec3(s);vec3 v=bt(c,S,k);vec3 q=c-k*v;vec4 f=texelFetch(A,p,0);vec4 b=texture(A,(c+k*v)/S);
      vec4 r=f+.5*(texelFetch(Q,p,0)-b);ivec3 i=ivec3(floor(q-.5));vec4 lo=vec4(1e9),hi=vec4(-1e9);
      for(int n=0;n<8;n++){vec4 w=texelFetch(Q,clamp(i+ivec3(n&1,(n>>1)&1,n>>2),ivec3(0),s-1),0);lo=min(lo,w);hi=max(hi,w);}
      if(any(lessThan(r,lo))||any(greaterThan(r,hi)))r=mix(f,clamp(r,lo,hi),.6);imageStore(O,p,r);}''', [('V', T3), ('Q', T3), ('A', T3)], [('O', 'RGBA16F', T3)], [('k', 'FLOAT')])
    P['curl'] = S('vec3 g(ivec3 q,ivec3 s){return texelFetch(V,clamp(q,ivec3(0),s-1),0).xyz;}\nvoid main(){'+HEAD % 'V'+'''ivec3 X=ivec3(1,0,0),Y=ivec3(0,1,0),Z=ivec3(0,0,1);
      vec3 a=g(p+X,s)-g(p-X,s),b=g(p+Y,s)-g(p-Y,s),d=g(p+Z,s)-g(p-Z,s);vec3 w=.5*vec3(b.z-d.y,d.x-a.z,a.y-b.x)/hh;imageStore(O,p,vec4(w,length(w)));}''', [('V', T3)], [('O', 'RGBA16F', T3)], [('hh', 'FLOAT')])
    # forces and sources
    P['src'] = S('''
    float bump(float a,float b,float x){return smoothstep(a,b,x);}
    void main(){'''+HEAD % 'V'+'''vec3 S=vec3(s);vec3 w=vec3(-26.,-80.,0.)+c*hh;vec4 v=texelFetch(V,p,0);vec4 q=texelFetch(D,p,0);
     vec4 ch=texture(K,(w-vec3(-26.,-80.,0.))/vec3(153.6,144.,134.4));float solid=texelFetch(B,p,0).r;
     // small eddies: vorticity confinement
     ivec3 X=ivec3(1,0,0),Y=ivec3(0,1,0),Z=ivec3(0,0,1);
     #define CW(o) texelFetch(W,clamp(p+(o),ivec3(0),s-1),0).a
     vec3 gr=vec3(CW(X)-CW(-X),CW(Y)-CW(-Y),CW(Z)-CW(-Z));vec4 om=texelFetch(W,p,0);gr/=max(length(gr),1e-4);
     float den=q.r;float wet=smoothstep(.004,.08,den);
     v.xyz+=dt*wet*min(conf*hh*cross(gr,om.xyz),vec3(60.));
     // turbulence at three sizes (divergence is removed by the pressure step)
     vec3 a=w+vec3(0,0,-t*3.);
     vec3 nz=vec3(vn(a*.11)-.5,vn(a*.11+31.)-.5,vn(a*.11+67.)-.5)*1.+vec3(vn(a*.27+5.)-.5,vn(a*.27+41.)-.5,vn(a*.27+77.)-.5)*.9+vec3(vn(a*.62+9.)-.5,vn(a*.62+51.)-.5,vn(a*.62+87.)-.5)*.7;
     float act=1.-.25*smoothstep(8.8,10.,t);
     v.xyz+=dt*wet*nz*30.*act;
     // the falling building drags the air down with it
     v.xyz=mix(v.xyz,ch.xyz/max(ch.w,1e-3),clamp(ch.w,0.,1.)*.12);
     // footprint of the 6
     vec2 e=abs(w.xy-vec2(69.,0.))-vec2(18.,6.);float d=length(max(e,0.))+min(max(e.x,e.y),0.);vec2 out2=normalize((w.xy-vec2(69.,0.))*vec2(.75,1.)+vec2(1e-3,0));
     float dl=.30*clamp((w.x-51.)/36.,0.,1.);float add=0.,heat=0.,fire=0.;
     float n1=fbm(w*vec3(.13,.13,.16)+vec3(0.,0.,-t*1.6)),n2=fbm(w*.33+vec3(t*.7,3.,-t*2.1)+11.);float cl=smoothstep(.42,.66,.6*n1+.4*n2);
     // 1. the surge at the base
     float A=bump(5.10,5.55,t-dl)*(1.-bump(7.6,8.7,t));
     float rb=A*smoothstep(6.5,1.,d+3.*(n1-.5))*smoothstep(-7.,-1.,d)*smoothstep(9.,2.,w.z);
     add+=rb*(1.2+5.*cl);heat+=rb*3.;
     v.xy+=dt*rb*out2*(150.*(.35+1.3*cl))*(1.-.6*bump(6.6,7.8,t));v.z+=dt*rb*26.;
     // the climbing cloud: an oval, wider near the ground, with large lobes
     float nL=fbm(w*vec3(.062,.062,.055)+vec3(3.,0.,-t*.75)),nM=fbm(w*.14+vec3(9.,2.,-t*1.3));
     float de=(length((w.xy-vec2(69.,-1.))*vec2(1./21.,1./10.))-1.)*10.-13.*exp(-w.z/22.)*bump(5.6,7.4,t)+26.*(nL-.5)+13.*(nM-.5);
     // 2. dust shed along the falling building, climbing around it
     float zf=t<6.?mix(2.,31.,clamp((t-5.25)/.75,0.,1.)):t<7.1?mix(31.,75.,(t-6.)/1.1):mix(75.,112.,clamp((t-7.1)/1.3,0.,1.));
     float G=bump(5.3,5.7,t-dl)*(1.-bump(8.85,9.2,t));float wd=bump(6.4,8.2,t);zf+=(nL-.5)*52.+(nM-.5)*22.;
     float rc=G*smoothstep(7.+4.*wd,1.+1.*wd,de)*smoothstep(3.,-9.,w.z-zf);
     add+=rc*(.25+.5*wd+2.6*cl)*(1.+2.*bump(7.2,8.2,t));heat+=rc*1.6;
     v.z+=dt*rc*(55.*cl+10.)*(1.-bump(8.2,8.8,t));v.xy+=dt*rc*out2*(16.+22.*wd)*(cl+.2);
     float core=bump(7.3,8.3,t)*(1.-bump(8.95,9.25,t))*smoothstep(3.5,.5,d)*smoothstep(97.,91.,w.z-6.*(n1-.5));add+=core*3.2;
     // 3. thin dust from every breaking piece, also above the cloud
     float sp=length(ch.xyz)/max(ch.w,1e-3);float rs=clamp(ch.w,0.,1.)*smoothstep(1.5,14.,sp)*(1.-bump(8.6,9.,t));add+=rs*(.03+.75*cl*cl);
     // 4. the charges
     for(int i=0;i<21;i++){vec4 L=texelFetch(CH,ivec2(i,0),0);vec4 L2=texelFetch(CH,ivec2(i,1),0);float u=t-L.w;if(u<0.||u>.5)continue;
       vec3 r=w-L.xyz-vec3((h31(vec3(float(i),2.,5.))-.5)*14.*u,-9.*u,(h31(vec3(float(i),7.,1.))-.4)*12.*u);vec3 wb=vec3(vn(w*.75+float(i)*9.)-.5,vn(w*.75+float(i)*9.+40.)-.5,vn(w*.75+float(i)*9.+80.)-.5);r+=wb*(3.2+9.*u);float R=(1.25+6.*u)*L2.x;float g=exp(-dot(r,r)/(R*R));float on=exp(-u/.12);
       float bl=.4+1.2*smoothstep(.35,.7,fbm(w*.55+float(i)*3.7+vec3(0.,t*6.,0.)));
       add+=g*on*16.*bl;heat+=g*on*9.;fire+=g*exp(-u/.05)*40.*bl;v.xyz+=dt*g*on*normalize(r+vec3((h31(vec3(float(i),3.,3.))-.5)*2.,-1.2,(h31(vec3(float(i),9.,4.))-.35)*1.8))*460.*L2.x*(.5+bl);}
     q.r=min(q.r+dt*add,mix(.62,.72,cl));q.g=min(q.g+dt*heat,1.);q.b=min(q.b+dt*fire,2.2);
     // buoyancy, then sinking
     float bu=mix(15.,-7.,bump(8.3,9.2,t));v.z+=dt*(bu*(bu>0.?q.g:1.)*smoothstep(.0,.25,q.r));
     q.g*=exp(-dt/2.6);q.b*=exp(-dt/.09);
     // the cloud thins from the top down
     float zc=t<10.25?mix(132.,66.,clamp((t-9.3)/.95,0.,1.)):t<11.1?mix(66.,34.,(t-10.25)/.85):t<12.?mix(34.,8.,(t-11.1)/.9):mix(8.,2.5,clamp((t-12.)/.9,0.,1.));
     float up=w.z-zc+(nL-.5)*88.*smoothstep(6.,34.,zc)+(n1-.5)*40.+(n2-.5)*18.;float kk=(9.*smoothstep(-4.,16.,up)+1.1*smoothstep(-26.,2.,up))*bump(9.25,9.6,t);
     kk+=1.05*bump(9.9,10.9,t)*(.35+1.3*nM)+1.3*bump(11.5,12.5,t)*smoothstep(1.,7.,w.z);
     q.r=max(q.r*exp(-dt*kk*.55)-dt*kk*.055*(.4+1.2*n2),0.);if(q.r<.0015)q.r*=exp(-dt*8.);
     if(solid>.5){v=vec4(0.);q=vec4(0.);}
     // sponge at the sides so nothing bounces back
     vec3 ed=min(c,S-c);float m=min(ed.x,min(ed.y,S.z-c.z));v.xyz*=mix(.9,1.,smoothstep(0.,6.,m));q.r*=mix(.8,1.,smoothstep(0.,5.,m));
     float sv=length(v.xyz);if(sv>70.)v.xyz*=70./sv;
     imageStore(OV,p,v);imageStore(OD,p,q);}''',
     [('V', T3), ('D', T3), ('W', T3), ('K', T3), ('B', T3), ('CH', 'FLOAT_2D')], [('OV', 'RGBA16F', T3), ('OD', 'RGBA16F', T3)], [('hh', 'FLOAT'), ('dt', 'FLOAT'), ('t', 'FLOAT'), ('conf', 'FLOAT')], True)
    P['div'] = S('vec3 g(ivec3 q,ivec3 s){if(q.z<0)return vec3(0.);q=clamp(q,ivec3(0),s-1);return texelFetch(V,q,0).xyz*(1.-texelFetch(B,q,0).r);}\nvoid main(){'+HEAD % 'V'+'''
      ivec3 X=ivec3(1,0,0),Y=ivec3(0,1,0),Z=ivec3(0,0,1);vec3 w=vec3(-26.,-80.,0.)+c*hh;
      float d=.5*(g(p+X,s).x-g(p-X,s).x+g(p+Y,s).y-g(p-Y,s).y+g(p+Z,s).z-g(p-Z,s).z);
      vec2 e=abs(w.xy-vec2(69.,0.))-vec2(18.,6.);float f=max(e.x,e.y);   // air pressed out of the falling floors
      float ex=ga*smoothstep(1.5,-1.,f)*smoothstep(11.,3.,w.z);
      imageStore(O,p,vec4((d-ex*hh)*hh));}''', [('V', T3), ('B', T3)], [('O', 'R32F', T3)], [('hh', 'FLOAT'), ('ga', 'FLOAT')])
    P['down'] = S('void main(){ivec3 p=ivec3(gl_GlobalInvocationID);ivec3 s=textureSize(Q,0)/2;if(any(greaterThanEqual(p,s)))return;float a=0.;for(int n=0;n<8;n++)a+=texelFetch(Q,p*2+ivec3(n&1,(n>>1)&1,n>>2),0).r;imageStore(O,p,vec4(a*k));}', [('Q', T3)], [('O', 'R32F', T3)], [('k', 'FLOAT')])
    P['up'] = S('void main(){ivec3 p=ivec3(gl_GlobalInvocationID);ivec3 s=textureSize(Q,0)*2;if(any(greaterThanEqual(p,s)))return;imageStore(O,p,vec4(texture(Q,(vec3(p)+.5)/vec3(s)).r));}', [('Q', T3)], [('O', 'R32F', T3)], [])
    P['jac'] = S('''float g(ivec3 q,ivec3 s,float me){if(q.z<0)return me;if(any(lessThan(q,ivec3(0)))||any(greaterThanEqual(q,s)))return 0.;if(texelFetch(B,q,0).r>.5)return me;return texelFetch(Q,q,0).r;}
      void main(){'''+HEAD % 'Q'+'''ivec3 X=ivec3(1,0,0),Y=ivec3(0,1,0),Z=ivec3(0,0,1);float me=texelFetch(Q,p,0).r;
      float a=g(p+X,s,me)+g(p-X,s,me)+g(p+Y,s,me)+g(p-Y,s,me)+g(p+Z,s,me)+g(p-Z,s,me);imageStore(O,p,vec4(mix(me,(a-texelFetch(R,p,0).r)/6.,om)));}''', [('Q', T3), ('R', T3), ('B', T3)], [('O', 'R32F', T3)], [('om', 'FLOAT')])
    P['proj'] = S('''float g(ivec3 q,ivec3 s,float me){if(q.z<0)return me;if(any(lessThan(q,ivec3(0)))||any(greaterThanEqual(q,s)))return 0.;if(texelFetch(B,q,0).r>.5)return me;return texelFetch(Q,q,0).r;}
      void main(){'''+HEAD % 'V'+'''ivec3 X=ivec3(1,0,0),Y=ivec3(0,1,0),Z=ivec3(0,0,1);float me=texelFetch(Q,p,0).r;vec4 v=texelFetch(V,p,0);
      v.xyz-=.5/hh*vec3(g(p+X,s,me)-g(p-X,s,me),g(p+Y,s,me)-g(p-Y,s,me),g(p+Z,s,me)-g(p-Z,s,me));if(p.z==0)v.z=max(v.z,0.);imageStore(O,p,v*(1.-texelFetch(B,p,0).r));}''', [('V', T3), ('Q', T3), ('B', T3)], [('O', 'RGBA16F', T3)], [('hh', 'FLOAT')])
    # light inside the dust: sky from eight sides, the key light, and a list of lamps (flashes, windows, fireworks)
    P['light'] = S('''
    float tau(vec3 a,vec3 dir,float len,int n){float s=0.,l=0.,st=len/(float(n)*(float(n)+1.)*.5);for(int i=0;i<n;i++){float d=st*float(i+1);l+=d*.5;s+=texture(D,(a+dir*l-vec3(-26.,-80.,0.))/vec3(153.6,144.,134.4)).r*d;l+=d*.5;}return s;}
    float soft(float t){return .60*exp(-.85*t)+.29*exp(-.24*t)+.11*exp(-.06*t);}
    void main(){ivec3 p=ivec3(gl_GlobalInvocationID);if(any(greaterThanEqual(p,sz)))return;vec3 u=(vec3(p)+.5)/vec3(sz);vec4 q=textureLod(D,u,0.);
     float near=q.r+textureLod(D,u+vec3(1.5/vec3(sz).x,0,0),0.).r+textureLod(D,u-vec3(1.5/vec3(sz).x,0,0),0.).r+textureLod(D,u+vec3(0,0,1.5/vec3(sz).z),0.).r+textureLod(D,u-vec3(0,0,1.5/vec3(sz).z),0.).r+textureLod(D,u-vec3(0,1.5/vec3(sz).y,0),0.).r;
     if(near<.0008){imageStore(O,p,vec4(0.));return;}
     vec3 w=vec3(-26.,-80.,0.)+u*vec3(153.6,144.,134.4);vec3 L=vec3(0.);
     for(int i=0;i<8;i++){float an=.4+float(i)*2.399;float z=i<5?.22+.17*float(i):-.12-.1*float(i-5);vec3 dir=vec3(sqrt(1.-z*z)*cos(an),sqrt(1.-z*z)*sin(an),z);
       float T=soft(tau(w,dir,34.,9));vec3 col=z>0.?mix(vec3(.034,.040,.060),vec3(.020,.028,.052),z):vec3(.022,.019,.018)*smoothstep(60.,0.,w.z);L+=col*T/8.*1.15;}
     L+=vec3(.275,.254,.233)*soft(tau(w,vec3(-.5193,-.6192,.5892),60.,16));
     int n=textureSize(LT,0).x;
     for(int i=0;i<n;i++){vec4 a=texelFetch(LT,ivec2(i,0),0),b=texelFetch(LT,ivec2(i,1),0);if(b.r+b.g<=0.)continue;vec3 r=a.xyz-w;float d2=dot(r,r),d=sqrt(d2);
       float T=soft(tau(w,r/max(d,.01),min(d,70.),11));L+=b.rgb*T/(d2+a.w*a.w);}
     vec3 alb=mix(vec3(.60,.555,.50),vec3(.63,.60,.565),smoothstep(0.,55.,w.z));
     vec3 fire=vec3(1.,.42,.11)*q.b*q.b*7.+vec3(1.,.75,.45)*smoothstep(.9,2.,q.b)*14.;
     imageStore(O,p,vec4(L*alb+fire,1.));}''', [('D', T3), ('LT', 'FLOAT_2D')], [('O', 'RGBA16F', T3)], [('sz', 'IVEC3')])
    # quick look from the film camera, and the optical depth used by the swap check
    P['view'] = S('''
    void main(){ivec2 p=ivec2(gl_GlobalInvocationID.xy);ivec2 s=ivec2(432,540);if(p.x>=s.x||p.y>=s.y||gl_GlobalInvocationID.z>0u)return;
     vec3 fw=normalize(vec3(0.,0.,76.)-cam);vec3 rt=normalize(cross(fw,vec3(0,0,1)));vec3 uu=cross(rt,fw);
     vec2 q=(vec2(p)+.5)/vec2(s)*2.-1.;vec3 rd=normalize(fw+uu*q.y*(12./27.)+rt*q.x*(12./27.)*.8);
     vec3 org=vec3(-26.,-80.,0.),ext=vec3(153.6,144.,134.4);vec3 i0=(org-cam)/rd,i1=(org+ext-cam)/rd;vec3 a=min(i0,i1),b=max(i0,i1);float t0=max(max(a.x,a.y),a.z),t1=min(min(b.x,b.y),b.z);
     vec3 C=vec3(0.);float T=1.;float st=.45,ta=0.;vec3 bg=vec3(.006,.012,.032);float t=t0+st*fract(sin(dot(vec2(p),vec2(12.9,78.2)))*43758.5);
     for(int i=0;i<520;i++){if(t>t1||t1<t0)break;vec3 u=(cam+rd*t-org)/ext;float d=textureLod(D,u,0.).r;ta+=d*st;float al=1.-exp(-d*st);C+=T*al*textureLod(Cd,u,0.).rgb;T*=1.-al;
       if(texture(B,u).r>.5){bg=vec3(.03);break;}vec4 k=texture(K,u);if(k.w>.45){bg=vec3(.045,.042,.04);break;}if(T<.002)break;t+=st;}
     imageStore(O,p,vec4(C+T*bg,ta));}''', [('D', T3), ('Cd', T3), ('B', T3), ('K', T3)], [('O', 'RGBA32F', 'FLOAT_2D')], [('cam', 'VEC3')])
    return P

def tex(n, fmt, data=None):
    if data is not None:
        data = np.ascontiguousarray(data, np.float32).ravel(); t = gpu.types.GPUTexture(n, format=fmt, data=gpu.types.Buffer('FLOAT', data.size, data))
    else: t = gpu.types.GPUTexture(n, format=fmt); t.clear(format='FLOAT', value=(0., 0., 0., 0.) if 'RGBA' in fmt else (0.,))
    t.filter_mode(True); t.extend_mode('EXTEND'); return t
def run_(sh, n, samp, img, **u):
    sh.bind()
    for k, v in samp.items(): sh.uniform_sampler(k, v)
    for k, v in img.items(): sh.image(k, v)
    for k, v in u.items():
        if isinstance(v, tuple) and isinstance(v[0], int): sh.uniform_int(k, v)
        else: sh.uniform_float(k, v)
    gpu.compute.dispatch(sh, (n[0]+7)//8, (n[1]+7)//8, (n[2]+3)//4)

def solids(digit7, n):
    """cells inside the towers that the dust has to flow around"""
    h = 153.6/n[0]; x = ORG[0]+(np.arange(n[0])+.5)*h; y = ORG[1]+(np.arange(n[1])+.5)*h; z = (np.arange(n[2])+.5)*h
    m = np.zeros((n[2], n[1], n[0]), np.float32); iy = np.abs(y) < 6
    for ch, cx in (('2', X[2]),)+((('7', X[3]),) if digit7 else ()):
        g = np.array([[on(ch, int(math.floor((a-cx)/C+COLS/2)), int(b//C)) for a in x] for b in z], np.float32)
        m[:, iy, :] = np.maximum(m[:, iy, :], g[:, None, :])
    return m
def chunkgrid(P, f):
    """presence and velocity of the falling pieces on a coarse grid"""
    n = (77, 72, 67); G = np.zeros((n[2], n[1], n[0], 4), np.float32); i = f-T0
    if f >= SWAP or i < 1: return n, G
    p = P[i, :, :3, 3]; v = (p-P[i-1, :, :3, 3])*FPS; ok = p[:, 2] > -1; p, v = p[ok], v[ok]
    q = (p-ORG)/np.array([153.6, 144, 134.4])*np.array(n)-.5; b = np.floor(q).astype(int); fr = q-b
    for k in range(8):
        o = np.array([k & 1, (k >> 1) & 1, k >> 2]); w = np.prod(np.where(o, fr, 1-fr), axis=1); j = b+o
        g = np.all((j >= 0) & (j < np.array(n)), axis=1); val = np.concatenate([v*w[:, None], w[:, None]], 1)
        np.add.at(G, (j[g, 2], j[g, 1], j[g, 0]), val[g])
    return n, G
def lamps(t):
    """point lights that shine into the dust at time t: position, softness, colour. The same sources light the scene."""
    L = []
    for (tc, x, y, z, s) in charges():
        k = flash(t-tc)*s*s
        if k > .01: L.append((x, y-3, z+.5, 3.5, np.array([1, .52, .20])*k*260))
    for (ts, x, y, z, r, col, kind) in shells():
        k = shell_light(t-ts)
        if k > .02: L.append((x, y, z, 25, np.array(col)*k*(r/38)**2*4600))
    for z in (14, 34, 54, 74, 86):                              # windows of the third tower
        L.append((38 if z != 14 else 24, -9, z, 7, np.array([1, .60, .28])*2.4))
    if t > 10.9:                                                # windows of the 7, floor by floor
        for z in (8, 22, 36, 50, 64, 78):
            k = sm((t-(10.9+.8*z/90))/.12); L.append((82.5, -9, z, 6, np.array([1, .62, .28])*30*k))
        k = sm((t-11.75)/.12); L += [(56, -9, 85.5, 6, np.array([1, .62, .28])*16*k), (68, -9, 85.5, 6, np.array([1, .62, .28])*16*k)]
    L = sorted(L, key=lambda q: -q[4].sum())[:20]; a = np.zeros((2, 20, 4), np.float32)
    for i, (x, y, z, s, c) in enumerate(L): a[0, i] = (x, y, z, s); a[1, i, :3] = c
    return tex((20, 2), 'RGBA32F', a)

def camera(t): return (0., -318+16*sm(t/15), 7.)
def png(path, a):
    im = bpy.data.images.new('v', a.shape[1], a.shape[0], float_buffer=True, alpha=False); im.colorspace_settings.name = 'Linear Rec.709'
    q = np.ones(a.shape[:2]+(4,), np.float32); q[..., :3] = a; im.pixels.foreach_set(q.ravel()); s = bpy.context.scene
    s.render.image_settings.file_format = 'PNG'; im.save_render(path, scene=s); bpy.data.images.remove(im)

def run():
    gpu.init(); import openvdb as vdb
    tm = time.time(); os.makedirs(VDBDIR, exist_ok=True); preview = os.environ.get('DUST_VIEW'); save = not os.environ.get('DUST_NOSAVE'); only = [int(q) for q in os.environ.get('DUST_ONLY', '').split(',') if q]
    SH = make(); P = np.load(CACHE+'/fall.npz')['P']; bpy.context.scene.view_settings.view_transform = 'AgX'
    ch = charges(); a = np.zeros((2, 21, 4), np.float32)
    for i, (tc, x, y, z, s) in enumerate(ch): a[0, i] = (x, y, z, tc); a[1, i, 0] = s
    CHT = tex((21, 2), 'RGBA32F', a); lv = [N]
    while all(k % 2 == 0 and k > 20 for k in lv[-1]) and len(lv) < 5: lv.append(tuple(k//2 for k in lv[-1]))
    def solidset(d7): return [tex(n, 'R32F', solids(d7, n)) for n in lv]
    B = solidset(False); V, V2, D, D2, A, W = (tex(N, 'RGBA16F') for _ in range(6)); PR = [[tex(n, 'R32F') for _ in range(2)] for n in lv]; DV = [tex(n, 'R32F') for n in lv]
    ln = tuple(k//2 for k in N) if M > 10 else N; CD = tex(ln, 'RGBA16F'); VW = tex((432, 540), 'RGBA32F'); kk = DT/H
    print(f'dust: grid {N}, cell {H:.2f} m, {len(lv)} levels', flush=True); depth = {}
    for f in range(F0, F1+1):
        if f == SWAP: B = solidset(True)
        n, G = chunkgrid(P, f); K = tex(n, 'RGBA32F', G)
        for sb in range(SUB):
            t = tsec(f)-(SUB-1-sb)*DT
            run_(SH['adv'], N, {'V': V, 'Q': V}, {'O': A}, k=kk); run_(SH['mac'], N, {'V': V, 'Q': V, 'A': A}, {'O': V2}, k=kk)
            run_(SH['adv'], N, {'V': V, 'Q': D}, {'O': A}, k=kk); run_(SH['mac'], N, {'V': V, 'Q': D, 'A': A}, {'O': D2}, k=kk)
            run_(SH['curl'], N, {'V': V2}, {'O': W}, hh=H)
            run_(SH['src'], N, {'V': V2, 'D': D2, 'W': W, 'K': K, 'B': B[0], 'CH': CHT}, {'OV': A, 'OD': D}, hh=H, dt=DT, t=t, conf=5.0)
            ga = 7.*sm((t-5.25)/.4)*(1-sm((t-7.4)/1.2))
            run_(SH['div'], N, {'V': A, 'B': B[0]}, {'O': DV[0]}, hh=H, ga=ga)
            for l in range(1, len(lv)): run_(SH['down'], lv[l], {'Q': DV[l-1]}, {'O': DV[l]}, k=.5)
            for l in range(len(lv)-1, -1, -1):
                if l == len(lv)-1: PR[l][0].clear(format='FLOAT', value=(0.,))
                else: run_(SH['up'], lv[l], {'Q': PR[l+1][0]}, {'O': PR[l][0]})
                for _ in range(20 if l == len(lv)-1 else 9):
                    for o in (0, 1): run_(SH['jac'], lv[l], {'Q': PR[l][o], 'R': DV[l], 'B': B[l]}, {'O': PR[l][1-o]}, om=.9)
            run_(SH['proj'], N, {'V': A, 'Q': PR[0][0], 'B': B[0]}, {'O': V}, hh=H)
        want = preview and (f in PV or f in (213, 214, 215, 216, 217)); 
        if (save and (not only or f in only)) or want: run_(SH['light'], ln, {'D': D, 'LT': lamps(tsec(f))}, {'O': CD}, sz=ln)
        if want or f in (213, 214, 215, 216, 217):
            run_(SH['view'], (432, 540, 1), {'D': D, 'Cd': CD, 'B': B[0], 'K': K}, {'O': VW}, cam=camera(tsec(f))); im = np.array(VW.read(), copy=False).reshape(540, 432, 4)
            if want and f in PV: png(f'{preview}/d{f:04d}.png', im[..., :3])
            if 213 <= f <= 217: depth[f] = im[..., 3].copy()
        if save and (not only or f in only): write(vdb, f, D, CD, ln)
        if f % 40 == 0 or f == F0+3:
            d = np.array(D.read(), copy=False); 
            if not np.isfinite(d).all(): raise SystemExit('BAKE FAILED: the dust simulation blew up')
            print(f'  frame {f}: max {d[...,0].max():.2f}, volume above .05 {(d[...,0]>.05).mean()*100:.0f}%, {time.time()-tm:.0f}s', flush=True)
    check(depth); print(f'dust done in {time.time()-tm:.0f}s')
PV = (123, 126, 130, 137, 145, 160, 175, 190, 214, 225, 240, 252, 268, 279, 290, 310)

def check(depth):
    """the swap must be invisible: measure how opaque the dust is in front of the 6 and the 7"""
    from mathutils import Vector
    for f, im in sorted(depth.items()):
        cam = np.array(camera(tsec(f))); fw = np.array([0, 0, 76.])-cam; fw /= np.linalg.norm(fw); rt = np.cross(fw, [0, 0, 1]); rt /= np.linalg.norm(rt); up = np.cross(rt, fw); lo = 1e9
        for r in range(ROWS):
            for c in range(COLS):
                if not (on('6', c, r) or on('7', c, r)): continue
                for dy in (-6, 6):
                    q = np.array([X[3]+(c+.5-COLS/2)*C, dy, (r+.5)*C])-cam; z = q@fw; u = (q@rt)/z/(12/27*.8); v = (q@up)/z/(12/27)
                    i, j = int((u*.5+.5)*432), int((v*.5+.5)*540)
                    if 0 <= i < 432: lo = min(lo, im[j, i])
        print(f'  swap check, frame {f}: least optical depth {lo:.1f}, light coming through {math.exp(-lo)*100:.3f}%')
        if f in (214, 215) and lo < 5.5 and not os.environ.get('DUST_LOOSE'): print('BAKE FAILED: the swap would be visible'); os._exit(1)

def write(vdb, f, D, CD, ln):
    d = np.array(D.read(), copy=False).reshape(N[2], N[1], N[0], 4)[..., 0]; c = np.array(CD.read(), copy=False).reshape(ln[2], ln[1], ln[0], 4)[..., :3]
    out = []
    for name, a, eps in (('density', d, .002), ('Cd', c, 0.)):
        k = (a if a.ndim == 3 else a.max(-1)) > eps
        if not k.any(): k[0, 0, 0] = True
        z, y, x = (np.where(k.any(ax))[0] for ax in ((1, 2), (0, 2), (0, 1))); lo = (x[0], y[0], z[0])
        s = a[z[0]:z[-1]+1, y[0]:y[-1]+1, x[0]:x[-1]+1]
        if a.ndim == 3: s = np.where(s > eps, s, 0)
        g = vdb.FloatGrid() if a.ndim == 3 else vdb.Vec3SGrid(); s = np.ascontiguousarray(s.transpose((2, 1, 0) if a.ndim == 3 else (2, 1, 0, 3)).astype(np.float32))
        g.copyFromArray(s, ijk=tuple(int(q) for q in lo), tolerance=0.0 if a.ndim == 3 else (0.0, 0.0, 0.0)); h = 153.6/a.shape[2]; o = ORG+h/2
        g.transform = vdb.createLinearTransform([[h, 0, 0, 0], [0, h, 0, 0], [0, 0, h, 0], [float(o[0]), float(o[1]), float(o[2]), 1]]); g.name = name; g.saveFloatAsHalf = True; out.append(g)
    vdb.write(f'{VDBDIR}/{f:04d}.vdb', grids=out)
