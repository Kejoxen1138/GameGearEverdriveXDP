"""Plays the menu's converted data through a model of the sound chip. usage: render_song.py SONG.vgm OUT.raw LOOPS"""
import sys, numpy as np, song
steps,back,_=song.convert(sys.argv[1]); seq=steps+steps[back:]*(int(sys.argv[3])-1)
R=3579545/16; per=[1]*3; vol=[15]*4; cnt=[0.]*3; out=[1]*3; nz=0; ncnt=0.; nff=1; lfsr=0x8000; latch=0
A=[10**(-v/10) if v<15 else 0 for v in range(16)]; parts=[]; t=0.; pos=0; peak=[]
for data,w in seq:
    for x in data:
        if x&0x80:
            latch=x>>4&7; c=latch>>1
            if latch&1: vol[c]=x&15
            elif c==3: nz=x&7; lfsr=0x8000
            else: per[c]=per[c]&0x3F0|x&15
        elif not latch&1 and latch<6: per[latch>>1]=per[latch>>1]&15|(x&63)<<4
    t+=w*R/60; n=int(t)-pos; pos+=n; mix=np.zeros(n,np.float32)
    if not n: continue
    for c in range(3):
        i=0; k=int(cnt[c]); a=np.empty(n,np.float32)
        while i<n:
            if k<=0: out[c]^=1; k=max(per[c],1)
            m=min(k,n-i); a[i:i+m]=out[c]; i+=m; k-=m
        cnt[c]=k; mix+=a*A[vol[c]]
    i=0; k=int(ncnt); a=np.empty(n,np.float32); half=16<<(nz&3)
    while i<n:
        if k<=0:
            nff^=1; k=half
            if nff: fb=(lfsr^(lfsr>>3))&1 if nz&4 else lfsr&1; lfsr=lfsr>>1|fb<<15
        m=min(k,n-i); a[i:i+m]=lfsr&1; i+=m; k-=m
    ncnt=k; mix+=a*A[vol[3]]; parts.append(mix/4)
np.concatenate(parts).astype('<f4').tofile(sys.argv[2])
