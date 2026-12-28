"""Neon Last Call: original late-night noir groove for the PC Engine PSG.

Song: 16 bars in D Dorian, 112.5 BPM, subtly swung sixteenths at 60 Hz.
Channels: 0 lead, 1 bass, 2 harmonic countervoice (PSG channels 0-2, wavetable), 3 drums (PSG channel 4, noise).

Event stream per channel: note, frames ... and $ff = back to the start of that channel.
note 0 = rest; tone channels: note = MIDI - 26 (index into `periods`); drums: 1 kick, 2 snare, 3 hat.

usage: python music.py            -> out/musica.wav (from the assembled player; no SD dump needed)
"""
import os, struct, math

STEP = 8                         # frames per sixteenth
PSG_CLOCK = 3579545
NOTE_BASE = 26                   # table index 1 = MIDI 27 (D#1); 64 notes


def midi(name):
    """'A4' / 'G#5' -> MIDI number."""
    n = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}[name[0]]
    rest = name[1:]
    if rest[0] == '#': n += 1; rest = rest[1:]
    return n + 12 * (int(rest) + 1)


def period(m):
    return round(PSG_CLOCK / (32 * 440 * 2 ** ((m - 69) / 12)))


# Dorian/extended-chord colours: city lights and movement, not a sad theme.
# Bass root, then inner voices drawn from the harmony.
CHORDS = [
    ('D2', ['F3','C4','E4']),   # Dm9
    ('G1', ['B3','E4','F4']),   # G13
    ('D2', ['F3','A3','E4']),   # Dm9
    ('G1', ['F3','B3','E4']),   # G13
    ('F1', ['A3','E4','B3']),   # Fmaj7#11
    ('E1', ['G3','D4','B3']),   # Em7
    ('D2', ['F3','C4','E4']),   # Dm9
    ('A1', ['G3','D4','E4']),   # A7sus4
    ('D2', ['F3','C4','E4']),   # Dm9
    ('G1', ['B3','E4','F4']),   # G13
    ('C2', ['E3','B3','D4']),   # Cmaj9
    ('F1', ['A3','E4','B3']),   # Fmaj7#11
    ('E1', ['G3','D4','B3']),   # Em7
    ('A1', ['G3','C#4','F#4']), # A13
    ('D2', ['F3','A3','E4']),   # Dm9
    ('G1', ['F3','C4','E4']),   # G13sus
]

# Relaxed, purposeful noir phrases. Syncopation gives a jazzy, smoky quality.
LEAD = [
    [(None,3),('A3',3),('C4',2),('E4',4),('D4',2),(None,2)],
    [('B3',4),(None,3),('D4',1),('E4',4),('B3',2),(None,2)],
    [(None,2),('F4',3),('E4',1),('C4',4),('A3',4),(None,2)],
    [(None,4),('B3',3),('D4',1),('F4',4),('E4',2),(None,2)],
    [('E4',5),('G4',2),('E4',3),('B3',4),(None,2)],
    [(None,3),('B3',3),('D4',2),('F#4',4),('E4',2),(None,2)],
    [('A3',3),(None,1),('C4',3),('E4',1),('F4',4),('E4',2),(None,2)],
    [('G4',4),('E4',3),('D4',1),('E4',5),(None,3)],
    [(None,3),('A3',3),('C4',2),('E4',3),('F4',3),(None,2)],
    [('A4',4),('G4',2),('E4',3),(None,1),('B3',4),(None,2)],
    [(None,2),('E4',4),('D4',2),('B3',4),('G3',2),(None,2)],
    [(None,4),('A3',2),('C4',2),('E4',4),('B3',2),(None,2)],
    [('G3',4),('B3',2),('D4',2),('F#4',4),(None,4)],
    [(None,2),('E4',3),('F#4',1),('G4',4),('C#4',4),(None,2)],
    [('D4',6),(None,1),('E4',1),('F4',4),('C4',2),(None,2)],
    [(None,3),('D4',3),('C4',2),('A3',4),('B3',2),(None,2)],
]

# Gentle offbeat bass rolls; each bar has 16 subdivisions.
# NEXT anticipates the next bar with a chromatic approach from above.
BASS = [
    [(0,3),(None,1),(7,2),(0,2),(12,3),(None,1),(7,2),(0,2)],
    [(0,4),(None,2),(12,2),(7,3),(None,1),(0,2),('NEXT',2)],
    [(0,3),(None,1),(0,2),(7,2),(12,2),(7,2),(0,2),(None,2)],
    [(0,4),(7,2),(None,2),(0,3),(None,1),(7,2),('NEXT',2)],
]

# Mild swing: 9 + 7 frames per two sixteenths (straight is 8 + 8).
def subdivision_frame(step):
    return STEP * step + (1 if step%2 else 0)


def tone(m):
    i = m - NOTE_BASE
    assert 1 <= i <= 64, m
    return i


def channels():
    """Four streams, 16 bars, one frame-synchronised groove."""
    lead, bass, keys, drums = [], [], [], []
    def phrase(events, notes, gap):
        cursor=0
        for pitch,steps in notes:
            frames=subdivision_frame(cursor+steps)-subdivision_frame(cursor)
            cursor+=steps
            if pitch is None:
                events.append((0,frames))
            else:
                g=min(gap,frames-1)
                events.extend([(tone(pitch),frames-g),(0,g)])
        assert cursor==16
    for bar, ((root, colour), melody) in enumerate(zip(CHORDS, LEAD)):
        phrase(lead,[(midi(n) if n else None,d) for n,d in melody],2)
        r=midi(root)
        nxt=midi(CHORDS[(bar+1)%len(CHORDS)][0])+1
        phrase(bass,[(nxt if o=='NEXT' else (r+o if o is not None else None),n)
                     for o,n in BASS[bar%4]],2)
        # Velvet chord-colour stabs on the offbeats, never a treadmill arp.
        if bar%2==0:
            k=[(None,2),(midi(colour[0]),4),(None,2),(midi(colour[1]),4),(midi(colour[2]),3),(None,1)]
        else:
            k=[(midi(colour[0]),4),(None,2),(midi(colour[1]),3),(None,1),(midi(colour[2]),5),(None,1)]
        phrase(keys,k,2)
        # Low kick, soft brushed backbeat. Leave space between.
        beat=[1,0,0,0,2,0,0,0,1,0,0,0,2,0,0,0]
        if bar%4==1: beat[10]=1
        if bar%4==3: beat[14]=1
        drums.extend((d,subdivision_frame(i+1)-subdivision_frame(i)) for i,d in enumerate(beat))
    tracks=[lead,bass,keys,drums]
    assert len(LEAD)==len(CHORDS)==16
    assert all(sum(n for _,n in track)==16*16*STEP for track in tracks)
    return tracks


def merge(ev):
    """Join consecutive rests."""
    out = []
    for note, n in ev:
        if out and note == 0 and out[-1][0] == 0 and out[-1][1] + n < 256: out[-1] = (0, out[-1][1] + n)
        else: out.append((note, n))
    return out


# Rounded brass-like lead, woody bass and velvet electric-key inner voice.
def harmonic_wave(fundamental, second, third):
    return [max(0,min(31,round(15.5 + fundamental*math.sin(2*math.pi*i/32)
                       + second*math.sin(4*math.pi*i/32)
                       + third*math.sin(6*math.pi*i/32)))) for i in range(32)]

WAVES = [
    harmonic_wave(12,2.4,1.8),
    harmonic_wave(13,3.8,1.2),
    harmonic_wave(11,2.6,-1.7),
]
# A tiny bit of attack on the bass and keys, long mellow sustain on the lead.
# LOUDER raises everything equally (1.5 dB per step), so the mix stays the same.
LOUDER = 4
ENV = [(v+LOUDER,s,r,f+LOUDER) for v,s,r,f in ((25,1,5,20), (26,1,5,18), (23,2,5,12))] + [(0,3,1,0)]
DRUM = {d:(n,v+LOUDER) for d,(n,v) in {1:(3,21), 2:(15,15), 3:(23,12)}.items()}
assert max([e[0] for e in ENV]+[v for _,v in DRUM.values()]) <= 31


def tables():
    """Assembler source for the player's data (bank 12)."""
    db = lambda xs: ','.join(str(x) for x in xs)
    t = '\nperiods: .dw ' + db(period(NOTE_BASE + i) for i in range(1, 65))
    t += '\nwaves: .db ' + db(v for w in WAVES for v in w)
    t += '\nwave_off: .db 0,32,64'
    t += '\npsg_ch: .db 0,1,2,4'
    t += '\nvol_start: .db ' + db(e[0] for e in ENV)
    t += '\nenv_step: .db ' + db(e[1] for e in ENV)
    t += '\nenv_rate: .db ' + db(e[2] for e in ENV)
    t += '\nenv_floor: .db ' + db(e[3] for e in ENV)
    t += '\ndrum_nz: .db ' + db(0x80 | DRUM[d][0] for d in (1, 2, 3))
    t += '\ndrum_vol: .db ' + db(DRUM[d][1] for d in (1, 2, 3))
    t += '\nsong_lo: .db lo(song0),lo(song1),lo(song2),lo(song3)'
    t += '\nsong_hi: .db hi(song0),hi(song1),hi(song2),hi(song3)'
    for c, ev in enumerate(channels()):
        ev = merge(ev)
        assert all(0 < n < 256 for _, n in ev)
        t += '\nsong%d: .db %s,255' % (c, db(x for e in ev for x in e))
    return t


# ---------------------------------------------------------------- preview: PSG register log -> WAV
def render(log, path, seconds, cpu_hz=455 * 263 * 60, rate=32000):
    """log: [(cpu cycle, register 0-9, value)] as recorded by machine.Machine.psg_log."""
    import random
    rnd = random.Random(1)
    sel, main = 0, 0xff
    ch = [dict(per=0, ctl=0, bal=0xff, wave=[0] * 32, wi=0, pos=0.0, nz=0, nzv=0.0, nzpos=0.0) for _ in range(6)]
    t0 = log[0][0] if log else 0
    n = int(seconds * rate)
    out = bytearray()
    li = 0
    att = lambda steps15: 10 ** (-steps15 * 3 / 20)          # 3 dB per step of a 4-bit level
    for s in range(n):
        cyc = t0 + s * cpu_hz / rate
        while li < len(log) and log[li][0] <= cyc:
            _, r, v = log[li]; li += 1
            c = ch[sel]
            if r == 0: sel = v & 7 if v & 7 < 6 else sel
            elif r == 1: main = v
            elif r == 2: c['per'] = (c['per'] & 0xf00) | v
            elif r == 3: c['per'] = (c['per'] & 0xff) | (v & 15) << 8
            elif r == 4:
                if v & 0x40: c['wi'] = 0                       # DDA bit resets the wave write index
                c['ctl'] = v
            elif r == 5: c['bal'] = v
            elif r == 6:
                if not c['ctl'] & 0x80: c['wave'][c['wi']] = v & 31; c['wi'] = (c['wi'] + 1) & 31
            elif r == 7: c['nz'] = v
        acc = 0.0
        for i, c in enumerate(ch):
            vol = c['ctl'] & 31
            if not c['ctl'] & 0x80 or vol == 0: continue
            g = 10 ** (-(31 - vol) * 1.5 / 20) * att(15 - (main >> 4)) * att(15 - (c['bal'] >> 4))
            if i >= 4 and c['nz'] & 0x80:
                f = PSG_CLOCK / 64 / max(1, 32 - (c['nz'] & 31))
                c['nzpos'] += f / rate
                if c['nzpos'] >= 1: c['nzpos'] %= 1; c['nzv'] = rnd.choice((-1.0, 1.0))
                acc += c['nzv'] * g
            elif c['per']:
                c['pos'] = (c['pos'] + 32 * PSG_CLOCK / (32 * c['per']) / rate) % 32
                acc += (c['wave'][int(c['pos'])] - 15.5) / 15.5 * g
        out.append(max(0, min(255, int(128 + acc * 60))))
    with open(path, 'wb') as f:
        f.write(b'RIFF' + struct.pack('<I', 36 + len(out)) + b'WAVEfmt ' + struct.pack('<IHHIIHH', 16, 1, 1, rate, rate, 1, 8)
                + b'data' + struct.pack('<I', len(out)) + bytes(out))


def player_preview(rom_path, output_path, loops=1):
    """Call the actual assembled player once per video frame, then synthesize its PSG log."""
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from machine import Machine, CYC_LINE, LINES
    from extra_asm import ENTRY
    machine = Machine(open(rom_path, 'rb').read())
    machine.mpr[4] = 12  # player bank at $8000
    machine.cpu.irq_pending = None
    machine.psg_log = []
    frame_cycles = CYC_LINE * LINES
    def call(address):
        cpu = machine.cpu
        sentinel = 0x7ff0
        cpu.push(((sentinel-1) >> 8) & 255)
        cpu.push((sentinel-1) & 255)
        cpu.pc = address
        for _ in range(10000):
            if cpu.pc == sentinel: return
            cpu.step()
        raise RuntimeError("PSG player did not return")
    call(ENTRY["MUSIC_START"])
    frames = sum(n for _, n in channels()[0]) * loops
    for frame in range(frames):
        machine.cpu.cycles = (frame+1)*frame_cycles
        call(ENTRY["MUSIC_TICK"])
    seconds = (frames+1)/60
    render(machine.psg_log, output_path, seconds)
    print("%d actual PSG writes -> %s (%.1f s)" %
          (len(machine.psg_log), output_path, seconds))


if __name__ == '__main__':
    import sys
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    rom = sys.argv[1] if len(sys.argv)>1 else os.path.join(root, 'out', 'TOS.PCE')
    out = sys.argv[2] if len(sys.argv)>2 else os.path.join(root, 'out', 'musica.wav')
    player_preview(rom, out)
