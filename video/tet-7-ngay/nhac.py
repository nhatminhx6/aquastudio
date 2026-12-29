"""Nhạc nền tự tổng hợp + ghép giọng: python nhac.py voice.npy ra.wav  (không dùng nhạc có bản quyền)"""
import json,sys,wave,numpy as np
R=44100;J=json.load(open('thoi-gian.json'));D=J['dai'];N=int(D*R);m=np.zeros(N+4*R);x=np.zeros(N+4*R);r=np.random.default_rng(5)
hz=lambda n:440*2**((n-69)/12)
def not_(b,t,n,a,d=1.6,c=(1,.45,.22,.1)):
    k=int(t*R);q=np.arange(int(d*R))/R;s=sum(v*np.sin(2*np.pi*hz(n)*(i+1)*q)*np.exp(-q*(3+2.2*i)) for i,v in enumerate(c));s*=np.minimum(1,q/.004)*a
    if k<len(b): e=min(len(b),k+len(s));b[k:e]+=s[:e-k]
P=60/100/2;HA=[(48,[60,64,67]),(45,[57,60,64]),(53,[60,65,69]),(55,[62,67,71])];G=[72,74,76,79,81,84]
i=0;p=2
while i*P<D-1:
    b,h=HA[i//16%4];t=i*P
    if i%8==0:not_(m,t,b,.5,2.4,(1,.3,.1));[not_(m,t+.02*j,n,.13,2.6) for j,n in enumerate(h)]
    if i%8==4:not_(m,t,b+7,.3,1.6,(1,.3))
    if i%2==0 or r.random()<.35:
        p=int(np.clip(p+r.integers(-2,3),0,5));not_(m,t,G[p],.26 if i%2==0 else .16)
    i+=1
d=int(.3*R);m[d:]+=.28*m[:-d]
L=J['loi'];moc=[L[k]['a'] for k in(0,2,4,6,8,10,12,14)]
for t in moc:not_(x,max(0,t-.2),84,.25,.8);not_(x,max(0,t-.1),91,.22,.9)
def lam(b):
    y=np.cumsum(b);k=60;return np.r_[b[:k],(y[k:]-y[:-k])/k]
v=np.load(sys.argv[1]);v=v/np.abs(v).max()*.86
e=np.convolve((np.abs(v[::441])>.02).astype(float),np.ones(35)/35,'same');g=1-.55*np.interp(np.arange(N),np.arange(len(e))*441,np.minimum(1,e*1.6))
m=lam(m)[:N];m=m/np.abs(m).max()*.27*g;f=np.minimum(1,(D-np.arange(N)/R)/1.5)
o=np.tanh((v[:N]+m*f+x[:N]*.35)*1.0);o=o/np.abs(o).max()*.9
w=wave.open(sys.argv[2],'wb');w.setnchannels(2);w.setsampwidth(2);w.setframerate(R);w.writeframes(np.repeat((o*32767).astype('<i2'),2).tobytes());w.close()
