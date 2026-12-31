"""python tests\\run.py [unit | integration | integration 1/2 | ui] [name ...] - all tests, or only some, in several parts side by side. Shows only what failed.

The unit tests run first, and the others only when those pass. tests/__init__.py says which test is what. integration 1/2 is the first half
of them, for GitHub, where each part has a computer of its own.

A name can be a folder, or the beginning of a file: gig runs everything about gigs, gig/run runs every test_run*.py in a gig folder, and
api runs every test_api*.py. ui/gig only runs the UI tests of the gig, and unit gig only the unit tests.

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
KINDS = 'unit', 'integration', 'ui'
sys.path.insert(0, MAIN)


def files_of(name):
    """-> the test files that a name means"""
    kind, _, rest = name.partition('/')
    kind, name = (kind, rest) if kind in KINDS else ('*', name)
    folder, _, start = name.rpartition('/')
    return sorted({f for path in (f'{name}/test_*.py', f'{name}/**/test_*.py', f'{folder}/test_{start}*.py') for f in map(os.path.normpath, glob.glob(f'tests/{kind}/{path}', recursive=True))}) \
        or sys.exit(f'No file in tests starts with test_{name}')


def module(file):
    return '.'.join(os.path.splitext(os.path.normpath(file))[0].split(os.sep))


def classes(tests):
    """-> how many tests each class has, by its kind"""
    found = {}
    for t in tests:
        if isinstance(t, unittest.TestSuite):
            some = classes(t)
        else:
            some = {type(t).__module__.split('.')[1]: {f'{type(t).__module__}.{type(t).__name__}': 1}}
        for kind, names in some.items():
            there = found.setdefault(kind, {})
            for name, n in names.items():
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


def main(names):
    only = names.pop(0) if names and names[0] in KINDS else ''
    part, of = map(int, names.pop(0).split('/')) if only and names and re.fullmatch(r'[1-9]/[1-9]', names[0]) else (1, 1)
    files = {f for n in names for f in files_of(f'{only}/{n}' if only else n)}
    load = unittest.defaultTestLoader
    found = classes(load.loadTestsFromNames(map(module, files)) if files else load.discover(f'tests/{only}' if only else 'tests', top_level_dir=MAIN))
    if load.errors:
        sys.exit('\n'.join(load.errors))        # a file with tests that can't be opened
    if found.get('unit') and not together(found.pop('unit'), 'unit', ATONCE):
        return True
    rest = {name: n for some in found.values() for name, n in some.items()}
    rest = {name: rest[name] for name in sorted(rest, key=lambda name: (-rest[name], name))[part - 1::of]}
    return bool(rest) and not together(rest, ' and '.join(k for k in KINDS if k in found), ATONCE * 4)


if __name__ == '__main__':
    os.chdir(MAIN)
    sys.stdout.reconfigure(encoding='utf-8')       # a failed test may show any letters
    sys.exit(main(sys.argv[1:]))
