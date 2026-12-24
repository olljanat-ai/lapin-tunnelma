# 9 s test: mother walks in, stops and eats; the calf follows, catches up, looks, then eats
import numpy as np,sys
fps,N=30,270;t=np.arange(N)/fps
ss=lambda a,b,x:(lambda u:u*u*(3-2*u))(np.clip((x-a)/(b-a),0,1))
def walk(v,t0,t1,begin=0):
    s=v*(1-ss(t0,t1,t))*(1+.05*np.sin(1.7*t+begin));return begin+np.concatenate([[0],np.cumsum(s)[:-1]])/fps
md=walk(1.15,3.3,4.5);cd=walk(1.22,3.9,4.9,.21)
A={0:(md,1-ss(4.0,4.7,t),ss(4.7,6.0,t)*(1+.05*np.sin(5*t)*ss(6,6.6,t))*(1-.0*t)),1:(cd,1-ss(4.4,5.1,t),ss(6.6,7.6,t)*.97)}
def lines(c):
    d,w,h=A[c];return ''.join(f'{c} {t[i]+(.37 if c else 0):.4f} {d[i]:.4f} {w[i]:.4f} {np.clip(h[i],0,1):.4f}\n' for i in range(N))
