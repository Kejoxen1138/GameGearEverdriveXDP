"""Original Game Gear menu song: describes it as notes, writes the looping VGM. usage: compose.py OUT.vgm"""
import re, struct, sys
CLK=3579545
N={'C':0,'C#':1,'D':2,'D#':3,'E':4,'F':5,'F#':6,'G':7,'G#':8,'A':9,'A#':10,'B':11}
def midi(n): return N[n[:-1]]+12*(int(n[-1])+1)
def per(m): return round(CLK/32/(440*2**((m-69)/12)))
def pos(s): return (s//2)*13+(s%2)*7            # sixteenths swing 7+6 frames: 138 BPM
def notes(bar,text):
    p=bar*16
    for tok in text.split():
        n,l=tok.split(':'); l=int(l)
        if n!='r': yield p,l,n
        p+=l
    assert p==(bar+1)*16,(bar,text,p-bar*16)
# bars 0-1 play once; the loop is bars 2-33
MEL=['r:16','r:8 E5:2 G5:2 A5:1 B5:1 D6:2',
# A: the hook
'A4:3 C5:3 E5:4 D5:2 C5:2 D5:2','C5:3 D5:3 B4:6 r:2 G4:2','A4:3 C5:3 E5:4 G5:2 E5:2 G5:2','A5:3 F#5:3 D5:6 E5:2 F#5:2',
'A5:3 G5:3 F5:4 C5:2 F5:2 A5:2','G5:3 D5:3 B4:4 D5:2 G5:2 B5:2','C6:3 B5:3 A5:4 E5:2 A5:2 C6:2','B5:6 G#5:6 r:4',
# B: opens out into major
'r:2 A5:2 C6:4 A5:2 G5:2 A5:4','G5:3 A5:3 B5:6 G5:4','B5:4 G5:2 E5:4 G5:2 B5:4','A5:10 r:2 E5:2 G5:2',
'A5:3 A5:1 C6:4 A5:2 G5:2 A5:4','B5:3 C6:3 D6:6 B5:4','C6:4 G5:2 E5:4 G5:2 C6:4','B5:6 D6:4 B5:2 G#5:4',
# A again, two voices
'A4:3 C5:3 E5:4 D5:2 C5:2 D5:2','C5:3 D5:3 B4:6 r:2 G4:2','A4:3 C5:3 E5:4 G5:2 E5:2 G5:2','A5:3 F#5:3 D5:6 r:4',
# C: breakdown, call and answer, then tension
'E5:1 r:1 E5:1 r:1 G5:2 E5:2 r:8','C5:1 r:1 D5:1 r:1 E5:4 r:8','A5:1 r:1 A5:1 r:1 C6:2 A5:2 r:8','B5:1 r:1 B5:1 r:1 D6:4 r:8',
'F5:6 E5:2 D5:4 A4:4','F5:4 A5:4 D6:8','D6:6 C6:2 A#5:8','B5:4 C6:2 B5:2 G#5:4 E5:4',
# climax and turnaround
'A5:3 C6:3 A5:4 F5:2 A5:2 C6:2','B5:3 D6:3 B5:4 G5:2 B5:2 D6:2','E6:6 D6:2 C6:4 A5:4','B5:3 G#5:3 E5:2 G#5:2 B5:2 D6:2 B5:2']
CH=['Am','Am','Am','F G','Am','D','F','G','Am','E','F','G','Em','Am','F','G','C','E','Am','F G','Am','D',
'Am','Am','F','G','Dm','Dm','A#','E','F','G','Am','E']
BASS={'Am':'A2 A3','F':'F3 C3','G':'G3 D3','D':'D3 A2','E':'E3 B2','Em':'E3 B2','C':'C3 G3','Dm':'D3 A2','A#':'A#2 F3'}
def triad(c):
    r=N[c.rstrip('m')]; q=3 if c.endswith('m') else 4
    v=sorted(60+(r+i)%12 for i in (0,q,7))         # close position from C4 to B4
    return v
def chord(bar,s):
    c=CH[bar].split(); return c[0] if len(c)==1 or s<6 else c[1]
BARS=len(MEL); LOOP=pos(2*16); END=pos(BARS*16)
P=[[0]*END for _ in range(3)]; V=[[15]*END for _ in range(4)]; NZ=[None]*END
def put(ch,s,l,m,env,gap=0,vib=False):
    a,b=pos(s),pos(s+l)-gap
    for f in range(a,b):
        k=f-a; p=per(m)
        if vib and l>=6 and k>=24: p+=[1,0,-1,0][(k-24)*2//13%4]*max(1,round(p/110))
        P[ch][f]=p; V[ch][f]=next(v for lim,v in env if k<lim)
MENV=[(6,1),(19,3),(999,4)]
for b,t in enumerate(MEL):
    for s,l,n in notes(b,t): put(1,s,l,midi(n),MENV,vib=True)
# harmony
def below(m,c):                                     # nearest chord note at least a minor third under the tune
    pcs={x%12 for x in triad(c)}; return next(m-i for i in range(3,12) if (m-i)%12 in pcs)
for b in range(BARS):
    sec=b-2
    if b==0:                                        # shine: a run upwards that swells
        run=[57,60,64,69,72,76,81,84,88,93]
        for i in range(16): put(0,i,1,run[i%5+ (i//5)*2] if i<15 else 93,[(99,max(3,9-i//2))],gap=0)
    elif b==1 or 0<=sec<8:                          # off-beat chord stabs
        for s in (2,6,11,14):
            c=triad(chord(b,s)); a=pos(b*16+s)
            for k in range(10):
                P[0][a+k]=per(c[min(k//3,2)]); V[0][a+k]=6 if k<6 else 8
    elif 8<=sec<16 or 20<=sec<24:                   # running broken chords
        o=[0,1,2,1]
        for i in range(8): put(0,b*16+i*2,2,triad(chord(b,i*2))[o[i%4]]+(12 if i%4==2 and sec>=20 else 0),[(5,6),(99,8)],gap=3)
        if 20<=sec<24:                              # answer to the call
            for s,m in ((8,2),(10,1),(12,2),(14,0)): put(0,b*16+s,2,triad(chord(b,s))[m]+12,[(5,4),(99,6)],gap=3)
    else:                                           # second voice under the tune
        for s,l,n in notes(b,MEL[b]): put(0,s,l,below(midi(n),chord(b,s-b*16)),[(5,5),(99,7)])
# bass: (sixteenth, length, 0 root / 1 other)
G1=[(0,2,0),(3,2,0),(6,2,1),(8,2,0),(11,2,0),(14,2,1)]; G2=[(0,2,0),(2,2,0),(4,2,1),(6,2,0),(8,2,0),(10,2,0),(12,2,1),(14,2,0)]
G3=[(0,3,0),(6,2,0),(8,3,1),(14,2,0)]
for b in range(BARS):
    sec=b-2
    pat=[(0,14,0)] if b==0 else G3 if 20<=sec<24 else G2 if 8<=sec<16 or sec>=28 else G1
    for s,l,w in pat:
        m=midi(BASS[chord(b,s)].split()[w]); put(2,b*16+s,l,m,[(9,2),(99,4)],gap=3)
# drums. white noise 0xE4 high, 0xE5 middle, 0xE6 low
D={'k':(0xE6,[2,7]),'s':(0xE5,[3,6,9,12]),'h':(0xE4,[9]),'o':(0xE4,[8,10,13])}   # a level for each half sixteenth
def drum(s,k):
    c,e=D[k]; a=pos(s); q=[a,a+3,pos(s+1),pos(s+1)+3,pos(s+2)]
    for f in range(a,END):
        V[3][f]=15; i=sum(f>=x for x in q)-1
        if i>=len(e): break
        NZ[f]=c; V[3][f]=e[i]
A='k.h.s.hk.kh.s.o.'; B='k.h.s.h.k.k.s.h.'; C='k...h...s...h.h.'; F='k.h.s.hkk.sss.ss'
for b in range(BARS):
    sec=b-2
    t='k...............' if b==0 else F if b==1 or sec in(7,15,19,27,31) else C if 20<=sec<24 else B if 8<=sec<16 else A
    for s,k in enumerate(t):
        if k!='.': drum(b*16+s,k)
# every change falls on one of two moments in a sixteenth, which keeps the data small
G=[0]*END
for s in range(BARS*16):
    for f in range(pos(s),pos(s+1)): G[f]=pos(s) if f<pos(s)+3 else pos(s)+3
P=[[x[G[f]] for f in range(END)] for x in P]; V=[[x[G[f]] for f in range(END)] for x in V]; NZ=[NZ[G[f]] for f in range(END)]
for b in range(1,BARS):                             # a one-frame knock on the bass doubles the main kicks
    for x in (0,8):
        a=pos(b*16+x); P[2][a]=per(69 if x else 71)
V=[[v if v==15 else min(14,v+1) for v in x] for x in V]
if __name__=='__main__':
    lp=[None]*3; lv=[None]*4; ln=None; body=bytearray(); wait=0; looppos=None; clipped=0
    def flush():
        global wait
        while wait:
            n=min(wait,89); body.extend(b'\x62' if wait==1 else b'\x61'+struct.pack('<H',735*n)); wait-=1 if wait==1 else n
    for f in range(END):
        if f==LOOP: flush(); looppos=len(body); lp=[None]*3; lv=[None]*4; ln=None
        w=[]
        for c in range(3):
            if V[c][f]<15 or lp[c] is None:
                p=P[c][f] or 254; assert p<1024
                if p!=lp[c]:
                    w.append(0x80|c<<5|p&15)
                    if lp[c] is None or p>>4!=lp[c]>>4: w.append(p>>4)
                    lp[c]=p
        n=NZ[f] or (0xE4 if ln is None else ln)
        if n!=ln: w.append(n); ln=n
        for c in range(4):
            if V[c][f]!=lv[c]: w.append(0x90|c<<5|V[c][f]); lv[c]=V[c][f]
        if w: flush(); body.extend(b''.join(bytes([0x50,x]) for x in w))
        wait+=1
    flush(); body.append(0x66)
    h=bytearray(0x100); h[:4]=b'Vgm '; st=lambda o,v:struct.pack_into('<I',h,o,v)
    st(4,0x100+len(body)-4); st(8,0x150); st(0xC,CLK); st(0x18,END*735); st(0x1C,0x100+looppos-0x1C); st(0x20,(END-LOOP)*735); st(0x24,60)
    struct.pack_into('<HBB',h,0x28,9,16,0); st(0x34,0x100-0x34)
    open(sys.argv[1],'wb').write(h+body)
