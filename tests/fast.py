"""python tests\\fast.py [name ...] - all tests, or only some, with the classes side by side. Shows only what failed.

A folder means everything in it: window runs all of tests/window, and gig all of tests/gig. In a folder or without one, a name means every
file that starts with it: window/gig runs test_gig.py in tests/window, soulseek/pace runs test_pace.py in tests/soulseek, and api runs test_api*.py.

python -m unittest runs the same ones, one after the other."""
import glob
import os
import subprocess
import sys
import time
import unittest
from concurrent.futures import ThreadPoolExecutor

MAIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, MAIN)


def files_of(name):
    """-> the test files that a name means"""
    folder, _, start = name.rpartition('/')
    return sorted(glob.glob(f'tests/{name}/test_*.py') + glob.glob(f'tests/{folder}/test_{start}*.py')) or sys.exit(f'No file in tests starts with test_{name}')


def module(file):
    return '.'.join(os.path.splitext(os.path.normpath(file))[0].split(os.sep))


def classes(tests):
    """-> how many tests each class has"""
    found = {}
    for t in tests:
        for name, n in classes(t).items() if isinstance(t, unittest.TestSuite) else [(f'{type(t).__module__}.{type(t).__name__}', 1)]:
            found[name] = found.get(name, 0) + n
    return found


def run(name):
    start = time.monotonic()
    p = subprocess.run([sys.executable, '-m', 'unittest', name], cwd=MAIN, capture_output=True, encoding='utf-8', errors='replace')
    return name, time.monotonic() - start, p.returncode, p.stderr


def main(files):
    load, chosen = unittest.defaultTestLoader, {module(m) for f in files for m in files_of(f)}
    found = classes(load.loadTestsFromNames(chosen) if files else load.discover('tests', top_level_dir=MAIN))
    start, failed = time.monotonic(), 0
    with ThreadPoolExecutor(max(2, os.cpu_count() * 2 // 5)) as pool:      # leaves room for the DJ software that may be running
        done = list(pool.map(run, sorted(found, key=found.get, reverse=True)))      # the large ones first
    for name, _, code, said in done:
        if code:
            failed += 1
            print(f'{"=" * 70}\n{name}\n{said}')
    slowest = max(done, key=lambda d: d[1])
    print(f'{sum(found.values())} tests, {failed} of {len(done)} classes failed, {time.monotonic() - start:.0f} s. The slowest: {slowest[0]}, {slowest[1]:.0f} s')
    return bool(failed)


if __name__ == '__main__':
    os.chdir(MAIN)
    sys.exit(main(sys.argv[1:]))
