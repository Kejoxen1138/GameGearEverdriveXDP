"""Run the tests that need nothing but this repository, each file in its own process.

usage: python tools/run_tests.py [--jobs N] [name ...]     e.g. python tools/run_tests.py menu folders
Builds out/TOS.PCE first if it is missing. With one job it takes about 15 minutes; --jobs 3 is
faster but keeps the processor busy. The old upstream scripts (test_v*.py, test_mod.py) need an SD card
image called sdcard_dump that is not distributed; they are skipped unless that file exists.
"""
import argparse, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def run(path):
    t = time.time()
    unit = 'unittest' in path.read_text(encoding='utf-8')
    cmd = [sys.executable, '-B'] + (['-m', 'unittest', path.stem] if unit else [str(path)])
    r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=HERE,
                       env=dict(os.environ, PYTHONIOENCODING='utf-8'))
    return path.stem, r.returncode, r.stdout + r.stderr, time.time() - t


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--jobs', type=int, default=1); ap.add_argument('name', nargs='*')
    a = ap.parse_args()
    if not (ROOT / 'out' / 'TOS.PCE').exists():
        (ROOT / 'out').mkdir(exist_ok=True)
        subprocess.run([sys.executable, '-B', str(HERE / 'build.py')], check=True)
    tests, skipped = [], []
    for p in sorted(HERE.glob('test_*.py')):
        if a.name and not any(n in p.stem for n in a.name): continue
        needs = 'sdcard_dump' in p.read_text(encoding='utf-8') and not (ROOT / 'sdcard_dump').exists()
        (skipped if needs else tests).append(p)
    failed, t0 = 0, time.time()
    with ThreadPoolExecutor(max(1, a.jobs)) as ex:
        for f in as_completed([ex.submit(run, p) for p in tests]):
            name, code, out, dt = f.result(); failed += code != 0
            print('%-6s %s  %.0fs' % ('ok' if code == 0 else 'FAILED', name, dt), flush=True)
            if code: print(out.rstrip())
    if skipped: print('skipped (no sdcard_dump):', ', '.join(p.stem for p in skipped))
    print('%d files, %d failed, %.0fs' % (len(tests), failed, time.time() - t0))
    sys.exit(1 if failed or not tests else 0)


if __name__ == '__main__':
    main()