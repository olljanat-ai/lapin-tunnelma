"""Colour, light and glow test for the campfire, made from the finished preview video.

Needs fire_far.mp4 (1280x720) in the current folder; writes loop.mp4. For showing the look only:
the real version works from linear EXR layers. See docs/CAMPFIRE_FIX_PROMPT.md.
"""
import cv2, numpy as np, subprocess
W,H=1280,720
rd=subprocess.Popen('ffmpeg -v error -i fire_far.mp4 -f rawvideo -pix_fmt rgb24 -'.split(),stdout=subprocess.PIPE)
fr=[np.frombuffer(b,np.uint8).reshape(H,W,3) for b in iter(lambda:rd.stdout.read(W*H*3),b'')]
v=np.arange(256)/255; LUT=np.where(v<=.04045,v/12.92,((v+.055)/1.055)**2.4).astype(np.float32)
y,x=np.mgrid[0:H,0:W].astype(np.float32)
ss=lambda a,b,v:(lambda t:t*t*(3-2*t))(np.clip((v-a)/(b-a),0,1))
area=(ss(280,230,np.abs(x-640))*ss(170,230,y)*ss(585,565,y)).astype(np.float32)
d=np.hypot(x-640,(y-480)*2.1); far=.32; near=.52*np.exp(-(d/340)**2)
pos=[0,.22,.48,.78,1.1]
cols=np.array([[0,0,0],[.40,.066,.006],[1.0,.29,.034],[1.22,.64,.155],[1.32,1.02,.50]],np.float32)
en=[]
def parts(f):
    lin=LUT[f]; mx=lin.max(2); sat=1-lin.min(2)/(mx+1e-6)
    m=cv2.GaussianBlur((ss(.80,.95,sat)*ss(.10,.30,mx)*area).astype(np.float32),(0,0),1.)[...,None]
    e=(lin[...,0]*.55+lin[...,1]*.45)
    return lin,m,e
for f in fr:
    lin,m,e=parts(f); en.append(float((e*m[...,0])[:470].sum()))
en=np.array(en); en=en/en.mean(); k=np.array([.25,.5,.25]); en=np.convolve(np.r_[en[-1],en,en[0]],k,'valid'); print('light',en.min(),en.max())
wr=subprocess.Popen(f'ffmpeg -v error -y -f rawvideo -pix_fmt rgb24 -s {W}x{H} -r 30 -i - -vf scale=out_color_matrix=bt709:out_range=tv,format=yuv420p -c:v libx264 -crf 16 -preset medium -color_primaries bt709 -color_trc bt709 -colorspace bt709 -movflags +faststart loop.mp4'.split(),stdin=subprocess.PIPE)
rng=np.random.default_rng(1)
for i,f in enumerate(fr):
    lin,m,e=parts(f)
    bg=lin*(far*(0.75+.25*en[i])+near*en[i])[...,None]
    g=bg.mean(2,keepdims=True); bg=g+(bg-g)*.85
    r=np.clip(e/.85,0,1.2); fl=np.stack([np.interp(r,pos,cols[:,c]) for c in range(3)],2).astype(np.float32)
    s=fl*m; q=cv2.resize(s,(W//4,H//4),interpolation=cv2.INTER_AREA)
    big=cv2.resize(.09*cv2.GaussianBlur(q,(0,0),5.5)+.10*cv2.GaussianBlur(q,(0,0),20),(W,H),interpolation=cv2.INTER_CUBIC)
    o=bg*(1-m)+s+.10*cv2.GaussianBlur(s,(0,0),5)+np.clip(big,0,None)
    o=np.where(o<.8,o,.8+.2*(1-np.exp(-(o-.8)/.2)))
    o=np.where(o<=.0031308,o*12.92,1.055*np.clip(o,1e-9,None)**(1/2.4)-.055)*255+rng.random((H,W,1),np.float32)
    wr.stdin.write(np.clip(o,0,255).astype(np.uint8).tobytes())
wr.stdin.close(); wr.wait()
