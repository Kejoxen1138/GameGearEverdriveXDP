"""Self-contained tests for the card tools, with made-up ROMs and pictures. Nothing is downloaded."""
import contextlib, hashlib, io, json, struct, sys, tempfile, unittest, zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_lists as imp, copy_card, gamegenie as gg, make_card as card, play_on_pc, ramhook
from make_card import cartao


def encode(address, value, expected=None):
    """The inverse of gamegenie.decode, written separately from it."""
    s = '%02X%03X%X' % (value, address & 0xFFF, 0xF - (address >> 12))
    if expected is None: return s[:3] + '-' + s[3:]
    x = expected ^ 0xBA; x = (x << 2 & 0xFF) | x >> 6
    return '%s-%s-%X0%X' % (s[:3], s[3:], x >> 4, x & 15)


def rom(banks=4, **at):
    r = bytearray(banks * gg.BANK)
    for k, v in at.items(): r[int(k[1:], 16)] = v
    return bytes(r)


class Codes(unittest.TestCase):
    def test_known_code(self):           # LD (nn),A becomes LD A,(nn): the usual shape of an "infinite lives" code
        self.assertEqual(gg.decode('3A4-D1F-2A2'), (0x04D1, 0x3A, 0x32))

    def test_round_trip(self):
        for a in (0, 0x1234, 0x3FFF, 0x4000, 0xBFFF):
            for e in (None, 0, 0x32, 0xBA, 0xFF): self.assertEqual(gg.decode(encode(a, 0x5A, e)), (a, 0x5A, e))

    def test_rejects(self):
        for bad in ('', '3A4D1F', '00C-0A9-09', '3A4-D1F-2A', '3A4-D1G', '00C0:A909', '00C0-A9XX', '00DF-FC01', '00BF-FF01', encode(0xC123, 1)):
            with self.assertRaises(ValueError): gg.decode(bad)

    def test_first_bank(self):
        r = rom(x04D1=0x32)
        self.assertEqual(gg.edits(['3A4-D1F-2A2'], r), ({0x4D1: (0x32, 0x3A)}, {}))
        with self.assertRaisesRegex(ValueError, 'expects 32'): gg.edits(['3A4-D1F-2A2'], rom())

    def test_paged_area_changes_every_matching_bank(self):
        r = rom(x5000=7, xD000=7)
        self.assertEqual(sorted(gg.edits([encode(0x5000, 9, 7)], r)[0]), [0x5000, 0xD000])
        self.assertEqual(sorted(gg.edits([encode(0x9000, 9, 7)], r)[0]), [0x5000, 0xD000])
        with self.assertRaisesRegex(ValueError, 'no bank'): gg.edits([encode(0x5000, 9, 8)], r)
        with self.assertRaisesRegex(ValueError, 'bank is unknown'): gg.edits([encode(0x5000, 9)], r)

    def test_ram_codes(self):
        self.assertEqual(gg.decode('00C9-07FF'), (0xC907, 0xFF, None)); self.assertEqual(gg.decode('00E907FF'), (0xC907, 0xFF, None))
        self.assertEqual(gg.edits(['00C1-0009', '00C1-0163'], rom()), ({}, {0xC100: 9, 0xC101: 0x63}))
        with self.assertRaisesRegex(ValueError, 'different values'): gg.edits(['00C1-0009', '00C1-0008'], rom())

    def test_conflict_and_no_change(self):
        for codes, why in (([encode(5, 1), encode(5, 2)], 'same byte'), ([encode(5, 0)], 'nothing')):
            with self.assertRaisesRegex(ValueError, why): gg.edits(codes, rom())


class Import(unittest.TestCase):
    def test_release_matching(self):
        for source, release, want in (
                ('Hook (USA) (Game Genie)', 'Hook (USA)', 'exact'),
                ('A _ B (USA, Europe)', 'A & B (USA, Europe, Brazil) (En)', 'exact'),
                ('Out Run, The (USA)', 'The OutRun (USA)', 'exact'), ('Ristar - The Shooting Star (World)', 'Ristar (World)', 'exact'),
                ('Long Name _ Short (World)', 'Short (World)', None), ('Sonic & Tails 2 (Japan)', 'Sonic & Tails (Japan)', None),
                ('Hook (World)', 'Hook (Japan) (En)', 'title'), ('Hook (USA)', 'Hook (Japan)', 'title'),
                ('Hook (USA)', 'Hook (USA) (Rev A)', 'title'),
                ('Hook (USA)', 'Hook (USA) (Beta)', None), ('Hook (J) [T+Eng]', 'Hook (Japan)', None),
                ('Hook (diff) (USA)', 'Hook (USA)', 'title'), ('Hook 2 (USA)', 'Hook (USA)', None)):
            self.assertEqual(imp.match(source, release), want, (source, release))

    def test_two_titles_in_one_name(self):
        self.assertEqual(imp.match('Long Name _ Short (World) (Rev 1)', 'Short (World) (Rev A)', True), 'exact')

    def test_reading(self):
        got, other = imp.read_cheats('cheat0_desc = "A  b"\ncheat0_code = "3a4-d1f-2a2+3A4-D1F"\ncheat1_desc = "R"\n'
                                     'cheat1_code = "00C0-A909"\ncheat2_desc = "S"\ncheat2_code = "00C0-A9XX"\ncheat3_desc = "rumble"\ncheat3_code = ""\n')
        self.assertEqual((got, other), ([('A b', ['3A4-D1F-2A2', '3A4-D1F']), ('R', ['00C0-A909'])], 1))

    def test_pictures(self):
        lst = "".join("100644 blob 0\t%s\n" % x for x in ("Named_Boxarts/Hook (USA).png", "Named_Snaps/Hook (USA) (Beta).png", "Named_Snaps/Hook (Europe).png",
                      '"Named_Titles/Pok\\303\\251 (USA).png"', "Named_Logos/Hook (USA).png", "Named_Boxarts/A _ B (USA).png"))
        have = imp.picture_names(lst); idx = {k: imp.picture_index(v) for k, v in have.items()}
        self.assertEqual(have["title"], {"Pok\u00e9 (USA)"})
        self.assertEqual(imp.pictures("Hook (USA)", have, idx), {"box": "Hook (USA)", "snap": "~Hook (Europe)"})
        self.assertEqual(imp.pictures("A & B (USA)", have, idx), {"box": "A _ B (USA)"})

    def test_shipped_lists(self):
        games, cheats = [json.loads((card.LISTS / f).read_text(encoding="utf-8"))["games"] for f in ("games.json", "cheats.json")]
        known = {(g["system"], g["sha1"]) for g in games}
        self.assertEqual(len({(g["system"], g["sha1"]) for g in cheats}), len(cheats))
        for g in cheats:
            self.assertIn((g["system"], g["sha1"]), known); self.assertTrue(g["cheats"])
            for c in g["cheats"]:
                codes = [gg.decode(x) for x in c["codes"]]
                self.assertTrue(c["match"] == "exact" or all(gg.is_ram(x) or x.expected is not None for x in codes), c)


class Parcodes(unittest.TestCase):
    def test_reading(self):
        rows = dict(imp.read_parcodes((card.LISTS / 'parcodes.txt').read_text(encoding='ascii')))
        self.assertEqual(rows['Woody Pop'], [('Infinite lives', ['00C1-1103']), ('Morphing ball', ['00C8-4503'])])      # not the one with xx
        self.assertEqual(rows['World Class Leader Board Golf'], [('Always finish under par', ['00D3-6800'])])


class Hook(unittest.TestCase):
    def game(self, code=b"\xF5\xDB\xBF\xC9", free=0x3000):
        r = bytearray(b"\x01" * 0x8000); r[0x38:0x38 + len(code)] = code; r[free:free + 200] = b"\xFF" * 200
        return bytes(r)

    def test_moves_the_replaced_code(self):
        for code, want, back in ((b"\xF5\xDB\xBF", b"\xF5\xDB\xBF", 0x3B), (b"\xDB\xBF\x3A\x00\xC0", b"\xDB\xBF\x3A\x00\xC0", 0x3D),
                                 (b"\xC3\x00\x01", b"\xC3\x00\x01", 0), (b"\x18\x10", b"\xC3\x4A\x00", 0), (b"\xFB\xED\x4D", b"\xFB\xED\x4D", 0),
                                 (b"\xF5\x20\x10", b"\xF5\xC2\x4B\x00", 0x3B), (b"\xFB\xC9", b"\xFB\xC9", 0), (b"\xDD\xE5\xDD\x7E\x05", b"\xDD\xE5\xDD\x7E\x05", 0x3D)):
            h = ramhook.find(self.game(code)); self.assertEqual((h.replaced, h.back), (want, back), code.hex())

    def test_refuses(self):
        for r, why in ((self.game(b"\xFF"), "no interrupt"), (self.game(b"\x10\xFE"), "loop"), (self.game(b"\x18\xFF"), "moved"),
                       (b"\x01" * 0x8000, "no unused"), (self.game(free=0x5000) + b"\x01\x32\xFE\xFF" * 0x2000, "no unused"),
                       (self.game(free=0x5000)[:0x5020] + b"\1" * 0xAFE0, "no unused")):
            with self.assertRaisesRegex(ValueError, why): ramhook.find(r)

    def test_second_bank(self):
        for extra in (b"\1\1\1\1", b"\x3E\x01\x32\xFE\xFF"):
            r = self.game(free=0x5000) + extra.ljust(0x8000, b"\1"); h = ramhook.find(r)
            self.assertTrue(h.second and 0x5000 < h.offset and h.offset + h.room < 0x5000 + 200)
        good, _, _ = card.fit([{"name": "n", "codes": ["00C1-0009"], "match": "exact"}], r); self.assertEqual(card.menu_name(good[0]), "n ?")
        r = bytearray(r); r[0x7FE6:0x7FF0] = b"\x34\x12\xCC\xED" + bytes(6); self.assertTrue(ramhook.find(bytes(r)).second)
        r[0x9000:0x9003] = b"\x32\0\x40"; self.assertRaisesRegex(ValueError, "no unused", ramhook.find, bytes(r))

    def test_stays_inside_unused_space(self):
        r = self.game(); h = ramhook.find(r)
        self.assertTrue(set(r[h.offset:h.offset + h.room]) == {0xFF} and h.offset > 0x3000 and h.offset + h.room < 0x3000 + 200)
        self.assertEqual(len(ramhook.record(h)), 15)
        self.assertEqual(ramhook.routine(h, {0xC100: 9}), bytes.fromhex("F53E093200C1F1F5DBBFC33B00"))


def png(colour):
    f = io.BytesIO(); cartao.Image.new("RGB", (160, 144), colour).save(f, "PNG"); return f.getvalue()


class Card(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.t = t = Path(t.name)
        g = bytearray(Hook().game(b"\xF5\xDB\xBF\xC9")); g[0x4D1] = 0x32; g[0x20:0x23] = b"\x32\xFC\xFF"; self.a = bytes(g); self.b = rom(2)
        self.files = {"Game Gear/any name \u00e9.gg": self.a, "Game Gear/sub/copier.GG": bytes(512) + self.a, "Game Gear/Made Up (Japan) [b1].gg": rom(3),
                      "Master System/other.sms": self.b, "Game Gear/big.gg": bytes(card.MAX_ROM + 1024), "Game Gear/x.zip": b"PK", "SAVE/copier.srm": b"\7" * 16384,
                      "Game Gear/._any name.gg": b"mac", "GEARMENU/old.gg": self.a}
        for n, b in self.files.items(): p = t / "sd" / n; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(b)
        cheats = [{"name": n, "codes": c, "source": "s", "match": m} for n, c, m in
                  (("Fits", ["3A4-D1F-2A2"], "title"), ("Wrong byte", [encode(0x10, 9, 9)], "exact"), ("Lives held for ever and ever", ["00C1-0009"], "title"), ("Energy", ["00C1-0105"], "exact"))]
        pictures = {"box": "Made Up (World)", "title": "Link (USA)", "snap": "~Gone (USA)"}
        (t / "lists").mkdir(); sha = hashlib.sha1(self.a).hexdigest()
        (t / "lists/games.json").write_text(json.dumps({"games": [{"system": "gg", "name": "Made Up (World)", "sha1": sha, "meta": {"releaseyear": "1993", "genre": "Puzzle"}, "pictures": pictures}]}))
        (t / "lists/cheats.json").write_text(json.dumps({"games": [{"system": "gg", "name": "Made Up (World)", "sha1": sha, "cheats": cheats}]}))
        (t / "my.txt").write_text("[any name \u00e9]\nMine = 00C1-0201\nBad = 12\n[nobody]\nx = 00C1-0201\n", encoding="utf-8")
        (t / "menu.gg").write_bytes(b"MENU"); saved = card.LISTS; card.LISTS = t / "lists"; self.addCleanup(setattr, card, "LISTS", saved)
        self.asked = []

    def web(self, url):
        self.asked.append(url)
        if self.down: raise OSError("no network")
        name = url.rsplit("/", 1)[1]
        return {"Made%20Up%20%28World%29.png": png((255, 0, 0)), "Link%20%28USA%29.png": b"Target (USA).png", "Target%20%28USA%29.png": png((0, 0, 255))}.get(name)

    def make(self, out, *more, down=False):
        self.down = down; log = io.StringIO()
        with contextlib.redirect_stdout(log): self.assertEqual(card.main([str(self.t / "sd"), "--out", str(self.t / out), "--cache", str(self.t / "cache"), "--my-cheats", str(self.t / "my.txt"), *more], self.web, self.t / "menu.gg"), 0)
        return log.getvalue()

    def untouched(self): self.assertEqual({p.relative_to(self.t / "sd").as_posix(): p.read_bytes() for p in (self.t / "sd").rglob("*") if p.is_file()}, self.files)

    def test_whole_run(self):
        self.make("out"); out = self.t / "out"; self.untouched()
        d = json.loads((out / "details.json").read_text(encoding="utf-8")); games = {g["file"]: g for g in d["games"]}
        self.assertEqual(set(games), {"Game Gear/any name \u00e9.gg", "Game Gear/sub/copier.GG", "Game Gear/Made Up (Japan) [b1].gg", "Master System/other.sms"})
        g = games["Game Gear/any name \u00e9.gg"]
        self.assertEqual([c["name"] for c in g["cheats"]], ["Mine", "Energy", "Fits", "Lives held for ever and ever"])
        self.assertEqual(g["cheats"][2]["rom"], [[0x4D1, 0x32, 0x3A]]); self.assertEqual([b[0] for b in g["left_out"]], ["Wrong byte"])
        self.assertEqual(g["got"], {"box": True, "title": True}); self.assertTrue(g["saves"]); self.assertFalse(games["Master System/other.sms"]["saves"])
        guess = games["Game Gear/Made Up (Japan) [b1].gg"]; self.assertEqual((guess["guess"], guess["cheats"], guess["got"]["box"]), (True, [], "other"))
        pack = (out / "card files/GEARMENU/cheats.gmc").read_bytes(); self.assertEqual((pack[:5], pack[8:10], len(pack)), (b"GMCH\3", b"\2\0", 512 * 10))
        i = struct.unpack_from("<2I", pack, 512).index(cartao.name_hash("any name \u00e9.gg")); rec = pack[1024 + 2048 * i:][:2048]
        self.assertEqual(rec[0], 4); self.assertEqual(rec[1 + 62 * 3:][:27], b"Lives held for eve ?\0\1" + bytes([0, 0xC1, 9, 0, 0]))
        self.assertEqual(rec[497:512], ramhook.record(ramhook.find(self.a)))
        self.assertEqual((out / "card files/ggedxdp.gg").read_bytes(), b"MENU")
        covers = (out / "card files/GEARMENU/covers.gmc").read_bytes(); self.assertEqual(struct.unpack_from("<H", covers, 8)[0], 3)
        self.assertIn(b"IDAT", card.untile(covers[1024:3072], cartao.W, cartao.H))
        text = (out / "report.txt").read_text(encoding="utf-8-sig")
        for x in ("big.gg: larger than 1 MB", "x.zip: could not be opened", "Bad: not a cheat code", "no game called [nobody]", "Wrong byte: left out, the ROM holds", "RAM code, cannot be checked"): self.assertIn(x, text)
        self.assertIn("any name \u00e9.gg", (out / "report.html").read_text(encoding="utf-8"))
        n = len(self.asked); self.assertEqual(n, 4)                                   # one of each; a link takes two; the missing one is asked once
        self.make("again"); self.assertEqual(len(self.asked), n)
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()): self.make("again")      # never overwrites
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()): self.make("sd/inside")

    def test_no_network_then_again(self):
        log = self.make("out", down=True); self.assertIn("3 pictures could not be downloaded", log)
        self.assertIn("Pictures not downloaded", (self.t / "out/report.txt").read_text(encoding="utf-8-sig"))
        self.make("later"); self.assertTrue((self.t / "later/card files/GEARMENU/covers.gmc").stat().st_size > 1024)

    def copy(self, answer="y", made="out"):
        log = io.StringIO()
        with contextlib.redirect_stdout(log): r = copy_card.main([str(self.t / "sd"), "--from", str(self.t / made), "--backups", str(self.t / "backups")], lambda q: answer)
        return r, log.getvalue()

    def test_copy(self):
        self.make("out"); sd = self.t / "sd"
        self.assertEqual(self.copy("")[0], 1); self.untouched()
        (sd / "ggedxdp.gg").write_bytes(b"OLD MENU"); (sd / "GEARMENU/saves.gmc").write_bytes(b"MY COPIES")
        r, log = self.copy(); self.assertEqual(r, 0, log)
        self.assertEqual((sd / "ggedxdp.gg").read_bytes(), b"MENU"); self.assertEqual([p.read_bytes() for p in (self.t / "backups").rglob("ggedxdp.gg")], [b"OLD MENU"])
        self.assertEqual((sd / "GEARMENU/saves.gmc").read_bytes(), b"MY COPIES"); self.assertEqual((sd / "SAVE/copier.srm").read_bytes(), b"\7" * 16384)
        self.assertEqual((sd / "SAVE/any name \u00e9.srm").read_bytes(), bytes(16384)); self.assertEqual(len(list((sd / "SAVE").iterdir())), 2)
        self.assertFalse(list(sd.rglob("*.new")))
        for n, b in self.files.items(): self.assertEqual((sd / n).read_bytes(), b, n)
        self.assertIn("already has all", self.copy()[1])

    def test_copy_refuses_another_card(self):
        self.make("out"); (self.t / "sd/Game Gear").rename(self.t / "sd/Games"); r, log = self.copy()
        self.assertEqual(r, 1); self.assertIn("not made for it", log); self.assertFalse((self.t / "sd/ggedxdp.gg").exists())

    def zip(self, name, **files):
        with zipfile.ZipFile(self.t / "sd" / name, "w", zipfile.ZIP_DEFLATED) as z:
            for n, b in files.items(): z.writestr(n, b)
        self.files[name] = (self.t / "sd" / name).read_bytes()

    def test_zip(self):
        (self.t / "sd/Game Gear/new").mkdir(); self.zip("Game Gear/new/One.zip", **{"One (World).gg": self.a, "read me.txt": b"x", "__MACOSX/._One.gg": b"mac"})
        self.zip("Master System/two.zip", **{"../../out.sms": rom(5), "in/B:ad?.sms": rom(3), "huge.sms": bytes(card.MAX_ROM + 1024), "other.sms": self.a, "odd.sms/": b""})
        self.make("out"); self.untouched(); files = self.t / "out/card files"
        d = {g["file"]: g for g in json.loads((self.t / "out/details.json").read_text(encoding="utf-8"))["games"]}
        self.assertEqual({n for n in d if d[n]["unpacked"]}, {"Game Gear/new/One (World).gg", "Master System/out.sms", "Master System/B_ad_.sms", "Master System/Made Up (World).sms"})
        self.assertEqual({p.relative_to(files).as_posix(): p.read_bytes() for p in files.rglob("*") if p.is_file() and p.suffix != ".gmc" and p.name != "ggedxdp.gg"},
                         {"Game Gear/new/One (World).gg": self.a, "Master System/out.sms": rom(5), "Master System/B_ad_.sms": rom(3), "Master System/Made Up (World).sms": self.a})
        self.assertEqual(d["Game Gear/new/One (World).gg"]["name"], "Made Up (World)"); self.assertTrue(d["Game Gear/new/One (World).gg"]["cheats"])
        text = (self.t / "out/report.txt").read_text(encoding="utf-8-sig")
        for x in ("4 games were inside .zip", "huge.sms in Master System/two.zip: larger"): self.assertIn(x, text)
        r, log = self.copy(); self.assertEqual(r, 0, log); self.assertEqual((self.t / "sd/Game Gear/new/One (World).gg").read_bytes(), self.a)

    def test_zips_on_the_card(self):
        x = self.a[:-1] + bytes([5]); self.zip("n1.zip", **{"rom.gg": self.a}); self.zip("n2.zip", **{"rom.gg": x}); self.make("out")
        r, log = self.copy(); self.assertEqual(r, 0, log); self.assertIn("(2 of the new files are games from .zip", log); sd = self.t / "sd"
        self.assertEqual(((sd / "Made Up (World).gg").read_bytes(), (sd / "n2.gg").read_bytes()), (self.a, x)); self.assertTrue((sd / "n1.zip").exists())
        before = {p.relative_to(sd): p.read_bytes() for p in sd.rglob("*") if p.is_file()}
        self.make("again"); d = json.loads((self.t / "again/details.json").read_text(encoding="utf-8"))["games"]          # the unpacked games are not unpacked twice
        self.assertFalse(any(g["unpacked"] for g in d)); self.assertEqual(sum("/" not in g["file"] for g in d), 2)
        self.assertEqual([p.name for p in (self.t / "again/card files").rglob("*.gg")], ["ggedxdp.gg"])
        (sd / "n2.gg").write_bytes(b"other"); r, log = self.copy(); self.assertIn("Left alone: 1 games", log); self.assertEqual((sd / "n2.gg").read_bytes(), b"other")

    def test_numbered_copies(self):
        z = self.a[:-1] + bytes([9]); (self.t / "sd/8.gg").write_bytes(self.a); self.files["8.gg"] = self.a
        self.zip("a.zip", **{"1.gg": self.a}); self.zip("b.zip", **{"2.gg": self.a + self.a}); self.zip("c.zip", **{"3.gg": self.a + bytes(0x8000)})
        self.zip("d.zip", **{"4.gg": z}); self.zip("e.zip", **{"5.gg": z}); self.zip("f/g.zip" if (self.t / "sd/f").mkdir() is None else "", **{"Copy.gg": self.a})
        self.make("out"); self.untouched(); d = json.loads((self.t / "out/details.json").read_text(encoding="utf-8"))["games"]
        self.assertEqual({g["file"] for g in d if g["unpacked"]}, {"4.gg", "5.gg", "f/Copy.gg"}); self.assertIn("8.gg", {g["file"] for g in d})     # no other game: kept
        self.assertIn("Numbered copies of other games, not unpacked: 2.", (self.t / "out/report.txt").read_text(encoding="utf-8-sig"))

    def test_play_on_pc(self):
        self.make("out"); pc = self.t / "pc"; saved = play_on_pc.MENU_ROM; play_on_pc.MENU_ROM = [self.t / "menu.gg"]; self.addCleanup(setattr, play_on_pc, "MENU_ROM", saved)
        def go(*a):
            with contextlib.redirect_stdout(io.StringIO()): return play_on_pc.main([*map(str, a), "--from", str(self.t / "out"), "--pc", str(pc), "--no-start"])
        self.assertEqual(go(self.t / "sd"), 0); self.untouched()
        have = {p.relative_to(pc).as_posix() for p in pc.rglob("*") if p.is_file()}
        self.assertEqual(have, {"ggedxdp.gg", "ggedxdp.card", "games folder.txt", "changes/GEARMENU/saves.gmc", "changes/SAVE/any name \u00e9.srm"})      # copier.srm is on the card
        lines = (pc / "ggedxdp.card").read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines[2:], ["folder=%s" % (self.t / "out/card files").resolve(), "folder=%s" % (self.t / "sd").resolve()])
        (pc / "changes/SAVE/any name \u00e9.srm").write_bytes(b"\5" * 16384); self.assertEqual(go(), 0)                          # remembers the folder, keeps the save
        self.assertEqual((pc / "changes/SAVE/any name \u00e9.srm").read_bytes(), b"\5" * 16384)
        self.assertEqual(go(self.t), 1)

    def test_other_extension(self):
        (self.t / "sd/Game Gear/any name \u00e9.gg").rename(self.t / "sd/Game Gear/any.sms"); self.make("out")
        g = {g["file"]: g for g in json.loads((self.t / "out/details.json").read_text(encoding="utf-8"))["games"]}["Game Gear/any.sms"]
        self.assertEqual((g["name"], g["guess"], len(g["cheats"]), g["got"].get("box")), ("Made Up (World)", False, 3, True)); self.assertIn("/Sega_-_Game_Gear/", self.asked[0])

    def test_master_system_mode(self):
        saved = card.SMS_MODE; card.SMS_MODE = {card.zlib.crc32(self.a)}; self.addCleanup(setattr, card, "SMS_MODE", saved)
        self.zip("p.zip", **{"P.gg": self.a}); self.make("out"); text = (self.t / "out/report.txt").read_text(encoding="utf-8-sig")
        self.assertTrue((self.t / "out/card files/P.sms").exists()); self.assertIn("run in Master System mode and will look wrong as .gg files: 2.", text)

    def test_unpacked_names(self):
        x, y, z = (self.a[:-1] + bytes([i]) for i in (5, 6, 7))
        self.zip("n1.zip", **{"rom.gg": self.a}); self.zip("n2.zip", **{"rom.gg": x}); self.zip("n3.zip", **{"rom.gg": y})
        self.zip("Title.zip", **{"Title.gg": x, "Title.sms": y}); self.zip("Game Gear/again.zip", **{"copier.gg": z}); self.make("out")
        d = {g["file"]: g for g in json.loads((self.t / "out/details.json").read_text(encoding="utf-8"))["games"] if g["unpacked"]}
        self.assertEqual(set(d), {"Made Up (World).gg", "n2.gg", "n3.gg", "Title.gg", "Title (Master System).sms", "Game Gear/again.gg"})
        self.assertEqual(len(d["Made Up (World).gg"]["cheats"]), 3); self.assertEqual((self.t / "out/card files/n3.gg").read_bytes(), y)
        text = (self.t / "out/report.txt").read_text(encoding="utf-8-sig"); self.assertIn("because another game had the same one: 5", text); self.assertIn("rom.gg is now n2.gg", text)
        self.assertNotIn("would share", text); self.assertNotIn("File names used", text)

    def test_same_file_name(self):
        for d, b in (("p", self.a), ("q", self.a[:-1] + b"\2")): (self.t / d / "x").mkdir(parents=True)
        sd = self.t / "p"; (sd / "x/A.gg").write_bytes(self.a); (sd / "A.gg").write_bytes(self.b); (sd / "A.sms").write_bytes(self.a[:-1] + b"\3")
        lists = [json.loads((self.t / "lists" / f).read_text())["games"] for f in ("games.json", "cheats.json")]
        games, notes = card.scan(sd, *lists, {}, lambda *_: None); self.assertEqual([len(g["cheats"]) for g in games], [0, 0, 0])
        self.assertTrue(any("used by different games" in n for n in notes)); self.assertTrue(any("share one saved game" in n for n in notes))

    def test_big_folder_and_no_room(self):
        with tempfile.TemporaryDirectory() as t:
            for i in range(513): (Path(t) / ("%d.gg" % i)).write_bytes(b"\1" * 1024)
            games, notes = card.scan(Path(t), [], [], {}, lambda *_: None); self.assertEqual(len(games), 513); self.assertIn("lists only 512", notes[0])
        good, bad, hook = card.fit([{"name": "n", "codes": ["00C1-0009"], "match": "exact"}, {"name": "m", "codes": ["3A4-D1F-2A2"] * 9, "match": "exact"}], b"\1" * 0x8000)
        self.assertEqual((good, hook), ([], None)); self.assertIn("RAM code: no unused", bad[0][1]); self.assertIn("more than 8", bad[1][1])

    def test_own_rom_code_never_breaks_the_hook(self):
        g = Hook().game(); h = ramhook.find(g)
        good, bad, _ = card.fit([{"name": "n", "codes": [encode(a, 9)], "match": "exact"} for a in (0x38, h.offset + 1, 0x100)], g)
        self.assertEqual((len(good), len(bad)), (1, 2))


class Saves(unittest.TestCase):
    def test_save_use(self):
        pad = bytes(300)
        for code, want in (('3e0832fcff', 'yes'), ('3e0032fcff', 'no'), ('af3200c032fcff', 'no'), ('21fcff3608', 'yes'), ('21fcff3600', 'no'), ('3a00c032fcff', 'unclear'),
                           ('21000011fcff010400edb0', 'no'), ('21080022fcff', 'yes'), ('', 'no'), ('3afcff', 'no'), ('3afcffe6df32fcff', 'no'), ('3afcfff60832fcff', 'yes'),
                           ('21fcff39', 'no'), ('11fcff19', 'no'), ('21fcffcbde', 'yes'), ('01fcff00', 'no'), ('01fcff02', 'unclear')):
            self.assertEqual(card.save_use(pad + bytes.fromhex(code) + pad), want, code)
        code = bytearray(0x8000); code[0x7FE6:0x7FEA] = b'\x34\x12\xCC\xED'; self.assertEqual(card.save_use(bytes(code)), 'unclear')      # Codemasters

    def test_known_battery_games_always_get_a_file(self):
        for n in ('Crystal Warriors (USA)', 'Sylvan Tale (Japan) [T-En]', 'Ys (J) [!]'): self.assertTrue(card.saves_something(bytes(99), n, None), n)
        for n in ('Sonic Chaos (USA)', 'Toys (Europe)'): self.assertFalse(card.saves_something(bytes(99), n, None), n)

if __name__ == '__main__':
    unittest.main()
