# Candle room: near silence with rare tiny crackles, 30 s seamless loop (48 kHz stereo). Filtering is circular, so the loop has no click.
import numpy as np
from scipy.io import wavfile
sr=48000;N=sr*30;r=np.random.default_rng(44);f=np.fft.rfftfreq(N,1/sr)
def nz(shape): return np.fft.irfft(np.fft.rfft(r.normal(size=N))*shape(f),N)
n=lambda x:x/np.sqrt((x**2).mean())
def env(lo): # slow circular modulation
    e=n(nz(lambda f:(f>0.02)*np.exp(-(f/lo)**2)));return np.clip(1+.38*e,.15,2.2)
slow=env(.35);out=[]
for ch in range(2):
    # airy broadband bed: no energy piled up in any low band
    bed=n(nz(lambda f:(f/260)**2/(1+(f/260)**2)/(1+f/900)**1.1/(1+(f/7000)**4)))
    out.append(.0042*bed*(.75+.25*slow))
y=np.array(out)
def put(sig,t,pan):
    i=(int(t*sr)+np.arange(len(sig)))%N
    y[0,i]+=sig*np.cos(pan*np.pi/2)*1.3;y[1,i]+=sig*np.sin(pan*np.pi/2)*1.3
def crack(fc,d,a,L=.05):
    t=np.arange(int(sr*L))/sr
    x=r.normal(size=len(t))*np.exp(-t/d)
    X=np.fft.rfft(x,2*len(t));F=np.fft.rfftfreq(2*len(t),1/sr)
    X*=1/(1+((F-fc)/(fc*.55))**2);x=np.fft.irfft(X)[:len(t)]
    return a*x/np.abs(x).max()*np.linspace(1,0,len(t))**.5
# fine crackle in bursts
t=0
while t<30:
    t+=r.exponential(2.6)
    c=r.uniform(.2,.8)
    for k in range(r.geometric(.22)):
        put(crack(r.uniform(1800,7000),r.uniform(.0006,.003),.0085*r.lognormal(0,.6)),t+r.exponential(.09)*k**.7,np.clip(c+r.normal()*.08,0,1))
# pops
for i in range(0):
    tt=r.uniform(0,30);c=r.uniform(.25,.75);a=r.uniform(.10,.26)
    put(crack(r.uniform(900,2200),r.uniform(.003,.008),a,.09),tt,c)
    put(crack(r.uniform(500,900),.005,a*.35,.08),tt,c)
    for k in range(r.integers(1,6)): put(crack(r.uniform(2500,6000),.0015,a*.35*r.random()),tt+r.exponential(.07),c)
# small room, circular convolution
L=int(.35*sr);tt=np.arange(L)/sr
for ch in range(2):
    h=np.zeros(N);h[:L]=r.normal(size=L)*np.exp(-tt/.06);h[:200]=0;H=np.fft.rfft(h)/(1+(f/3000)**2)
    y[ch]+=.035*np.fft.irfft(np.fft.rfft(y[ch])*H,N)
S=np.fft.rfft(y[0]);y=np.fft.irfft(np.fft.rfft(y)*(f/110)**2/(1+(f/110)**2),N);y=np.tanh(y*3.2)*.9
print(np.abs(y).max(),np.sqrt((y**2).mean()))
wavfile.write('candle_room.wav',sr,(y.T*32767).astype(np.int16))

