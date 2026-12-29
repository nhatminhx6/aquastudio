"""Đọc loi.json bằng giọng Linh của macOS, ghi thoi-gian.json và <thư mục tạm>/voice.npy"""
import json,subprocess,sys,wave,numpy as np
tam=sys.argv[1];L=json.load(open('loi.json'));t=.35;truoc=None;R=44100;buf=[]
for l in L:
    f=f'{tam}/cau.wav'
    subprocess.run(['say','-v','Linh','-r','185','-o',f,'--file-format=WAVE','--data-format=LEI16@44100',l['t']],check=True)
    a=np.frombuffer(wave.open(f).readframes(10**9),dtype='<i2').astype(float)
    n=np.where(abs(a)>200)[0];a=a[max(0,n[0]-800):n[-1]+2500]
    if truoc is not None:t+=.5 if l['s']!=truoc else .22
    l['a']=round(t,3);l['b']=round(t+len(a)/R,3);buf.append((t,a));t=l['b'];truoc=l['s']
D=round(t+1.6,2);v=np.zeros(int(D*R)+R)
for s,a in buf:k=int(s*R);v[k:k+len(a)]+=a
np.save(f'{tam}/voice.npy',v[:int(D*R)])
json.dump({'dai':D,'loi':L},open('thoi-gian.json','w'),ensure_ascii=False,indent=1)
