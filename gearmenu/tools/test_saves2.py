# usage: test_saves2.py ROM WORKDIR
# both names in one pass: every kind of name as the last game and as the next one, in both orders, next without save, same game
import sys,os,subprocess,shutil
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE); import sim, cartao
from pathlib import Path
rom=open(sys.argv[1],'rb').read()
N=['ABCDEFGH','abc','a.b','1234567890123','12345678901234','Pokémon Café','x'*86,'Jang (Korea) [!]']
from multiprocessing import Pool
def one(a):
    k,(prev,nxt,havep,haven,*mark)=a
    r=os.path.join(sys.argv[2],'p%d'%k); shutil.rmtree(r,ignore_errors=True); os.makedirs(r+'/c/SAVE'); c=r+'/c'
    open(c+'/'+nxt+'.gg','wb').write(os.urandom(32768))
    for n in {prev,nxt}:
        for m,v in ((n+'1',1),(n[:-1],2),('0'+n,3)): open(c+'/SAVE/'+m+'.srm','wb').write(bytes([v])*16384)
    if havep: open(c+'/SAVE/'+prev+'.srm','wb').write(b'\x08'*16384)
    if haven: open(c+'/SAVE/'+nxt+'.srm','wb').write(b'\x07'*16384)
    if mark:                                            # the card tool's mark for games that surely have no saves
        (Path(c)/'GEARMENU').mkdir(); cartao.write_packs(Path(c)/'GEARMENU',{},{},{cartao.name_hash(n+'.gg'):cartao.info_record({},'',nosave=n in mark[0]) for n in (prev,nxt)})
    subprocess.run([sys.executable,'-I',HERE+'/fatimg.py',c,r+'/i.img'],check=True,stdout=subprocess.DEVNULL)
    s=sim.Sim(rom,r+'/i.img'); s.sram[1][0x201:0x203]=b'\x55\xaa'; rec=(prev+'.gg').encode('latin-1'); rec=bytes(63 if x>126 else x for x in rec); s.sram[1][0:len(rec)+1]=rec+b'\0'
    s.sram[0][0:16384]=b'\x55'*16384
    w=[]
    for f in range(330): s.frame()
    def t(b,n):
        s.buttons(b); [s.frame() for _ in range(4)]; s.buttons(''); [s.frame() for _ in range(n)]
    t('D',20); t('1',120); t('1',5)
    for f in range(1500):
        s.frame()
        if s.programmed and not s.regs_on: break
    s.fr=f; s.scr=' '.join(s.text()); d=getattr(s.sd,'written',None) or getattr(s.sd,'writes',None) or {}
    got=s.sram[0][0]; n=len(d); shutil.rmtree(r)
    if mark:                                            # marked: its file is neither read nor written
        want=7 if haven and nxt not in mark[0] else 0; good=got==want and n==(32 if havep and prev not in mark[0] else 0)
        return (f,prev[:14],nxt[:14],havep,haven,mark,hex(got),n,'ok' if good else 'CHECK')
    want=0x55 if prev==nxt and havep else 7 if haven else None
    return (f,s.regs_on,s.scr[-60:] if s.regs_on else '',prev[:14],nxt[:14],havep,haven,hex(got),n,'ok' if (want is None or got==want) and (n>0)==bool(havep or (prev==nxt and haven)) else 'CHECK')
if __name__=='__main__':
    L=[(a,b,1,1) for i,a in enumerate(N) for b in (N[(i+1)%8],N[(i+3)%8])]+[(a,a,1,1) for a in N[:3]]+[(N[0],N[4],1,0),(N[4],N[0],0,1),(N[3],N[7],0,0)]+[(N[0],N[3],1,1,m) for m in ([],[N[0]],[N[3]],[N[0],N[3]])]
    with Pool(4) as p:
        r=p.map(one,list(enumerate(L)))
    for x in r: print(*x)
    bad=any(x[-1]!='ok' for x in r); print('RESULT:','FAILED' if bad else 'OK'); sys.exit(bad)
