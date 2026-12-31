"""python tests\\fast.py [quick | slow | slow 1/2] [name ...] - all tests, or only some, in several parts side by side. Shows only what failed.

The quick ones run first, and the others only when those pass. tests/__init__.py says which kinds there are. slow 1/2 is the first half of
the slow ones, for GitHub, where each part has a computer of its own.

A folder means everything in it: window runs all of tests/window, and gig all of tests/gig. In a folder or without one, a name means every
file that starts with it: window/gig runs test_gig.py in tests/window, soulseek/pace runs test_pace.py in tests/soulseek, and api runs test_api*.py.

python -m unittest runs the same ones, one after the other."""
import glob
import os
import re
import subprocess
import sys
import time
import unittest
from concurrent.futures import ThreadPoolExecutor

MAIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORES = os.cpu_count()
ATONCE = CORES + 1 if os.environ.get('CI') else max(2, CORES * 2 // 5)       # a PC keeps room for the DJ software that may be running, GitHub has nothing else to do
sys.path.insert(0, MAIN)


def files_of(name):
    """-> the test files that a name means"""
    folder, _, start = name.rpartition('/')
    return sorted(glob.glob(f'tests/{name}/test_*.py') + glob.glob(f'tests/{folder}/test_{start}*.py')) or sys.exit(f'No file in tests starts with test_{name}')


def module(file):
    return '.'.join(os.path.splitext(os.path.normpath(file))[0].split(os.sep))


def classes(tests):
    """-> how many tests each class has, by its kind"""
    found = {}
    for t in tests:
        for kind, some in classes(t).items() if isinstance(t, unittest.TestSuite) else [(getattr(t, 'kind', 'quick'), {f'{type(t).__module__}.{type(t).__name__}': 1})]:
            for name, n in some.items():
                there = found.setdefault(kind, {})
                there[name] = there.get(name, 0) + n
    return found


def run(names, kind):
    start = time.monotonic()
    p = subprocess.run([sys.executable, '-m', 'unittest', *names], cwd=MAIN, capture_output=True, encoding='utf-8', errors='replace',
                       env={**os.environ, 'PYTHONIOENCODING': 'utf-8', 'TESTS': kind})
    crashed = '' if p.returncode in (0, 1) else f'\nPython ended with {p.returncode & 0xffffffff:#x} in the middle of {" ".join(names)}\n'
    return time.monotonic() - start, p.returncode, p.stderr + crashed


def together(found, kind, parts):
    """found: name of the class -> how many tests it has. parts: each one is a Python of its own, and that takes a second to start. -> whether all pass"""
    start, names = time.monotonic(), sorted(found, key=found.get, reverse=True)
    parts = [names[i::parts] for i in range(min(len(names), parts))]
    with ThreadPoolExecutor(ATONCE) as pool:
        done = list(pool.map(lambda some: run(some, kind), parts))
    failed = [said for _, code, said in done if code]
    print(*failed, sep='=' * 70 + '\n', end='')
    print(f'{sum(found.values())} {kind} tests in {len(parts)} parts, {ATONCE} at a time. {len(failed)} parts failed. {time.monotonic() - start:.0f} s, the slowest part {max(done)[0]:.0f} s', flush=True)
    return not failed


def main(files):
    only = files.pop(0) if files[:1] in (['quick'], ['slow']) else ''
    part, of = map(int, files.pop(0).split('/')) if only == 'slow' and re.fullmatch(r'[1-9]/[1-9]', files[0] if files else '') else (1, 1)
    load, chosen = unittest.defaultTestLoader, {module(m) for f in files for m in files_of(f)}
    found = classes(load.loadTestsFromNames(chosen) if files else load.discover('tests', top_level_dir=MAIN))
    if load.errors:
        sys.exit('\n'.join(load.errors))        # a file with tests that can't be opened
    quick = found.pop('quick', {})
    if only != 'slow' and quick and not together(quick, 'quick', ATONCE):
        return True
    slow = {name: n for some in found.values() for name, n in some.items()}         # the window too
    slow = {name: slow[name] for name in sorted(slow, key=lambda name: (-slow[name], name))[part - 1::of]}
    return only != 'quick' and bool(slow) and not together(slow, 'slow', ATONCE * 4)


if __name__ == '__main__':
    os.chdir(MAIN)
    sys.stdout.reconfigure(encoding='utf-8')       # a failed test may show any letters
    sys.exit(main(sys.argv[1:]))
