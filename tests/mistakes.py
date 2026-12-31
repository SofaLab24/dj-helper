"""python tests\\mistakes.py check/names [120-180] [--tests check/names gig/run_copy] - which mistakes in src/check/names.py do the tests not notice?

A file without a folder is api.

It makes one small mistake at a time in a copy of the code, runs the tests, and lists the mistakes that got through.
Without --tests it runs the test files named after it first, then the others in the folder of the same name, then the others that import it.

The broken code can do anything, so it runs in a temporary folder that is also its home, and a guard stops Python from writing,
deleting or connecting anywhere else. The guard can't see what FFmpeg, sqlcipher3 and calls through ctypes do: only the changed
home, Music folder and name of the Soulseek login keep those away from the real things."""
import argparse
import ast
import collections
import copy
import glob
import os
import queue
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor, wait

from run import KINDS, MAIN, files_of, module

# Runs at the start of every Python in there, also in the processes that the tests start
GUARD = r'''
import asyncio.windows_events, os, sys

def real(path):
    return os.path.normcase(os.path.realpath(os.fsdecode(path))).removeprefix('\\\\?\\')

HERE = os.path.dirname(os.path.abspath(__file__))
HOME, LOG = real(os.environ.get('MISTAKES_HOME', HERE)), real(os.path.join(HERE, 'stopped.txt'))
PATHS = {'open': [0], 'os.remove': [0], 'os.rename': [0, 1], 'os.rmdir': [0], 'os.mkdir': [0], 'os.truncate': [0], 'os.link': [0, 1],
         'os.symlink': [1], 'os.chmod': [0], 'os.utime': [0], 'sqlite3.connect': [0], '_winapi.CopyFile2': [1], '_winapi.CreateJunction': [1],
         'shutil.copyfile': [1], 'shutil.copymode': [1], 'shutil.copystat': [1], 'shutil.copytree': [1], 'shutil.move': [0, 1],
         'shutil.rmtree': [0], 'shutil.chown': [0], 'shutil.make_archive': [0], 'shutil.unpack_archive': [1]}
HOSTS = {'socket.connect': 1, 'socket.sendto': 1, 'socket.sendmsg': 1, 'socket.getaddrinfo': 0, 'socket.gethostbyname': 0,
         'socket.gethostbyaddr': 0, 'socket.getnameinfo': 0}
THIS_PC = '127.0.0.1', '::1', 'localhost', '0.0.0.0', '', None
FOLDERS = 'My Music', '{374DE290-123F-4565-9164-39C4925E467B}'      # without these, settings.py takes the ones in the changed home
WRITES = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND

def outside(path):
    if isinstance(path, int) or path == ':memory:':
        return False
    path = real(path or '.')
    return not (path + os.sep).startswith(HOME + os.sep) and path not in (LOG, r'\\.\nul') and not path.startswith('\\\\.\\pipe\\')

def guard(event, args):
    bad = []
    if event in PATHS and (event != 'open' or args[2] & WRITES):
        bad = [args[i] for i in PATHS[event] if outside(args[i])]
    elif event in HOSTS:
        host = args[HOSTS[event]]
        host = host[0] if isinstance(host, tuple) else host
        host = host.decode() if isinstance(host, bytes) else host
        bad = [] if host in THIS_PC else [host]
    elif event == 'os.startfile' or event == 'winreg.QueryValue' and args[2] in FOLDERS:
        raise PermissionError(f'{event} stopped')
    if bad:
        with open(LOG, 'a', encoding='utf-8') as f:
            f.write(f'{event} {bad[0]}\n')
        raise PermissionError(f'{event} stopped: {bad[0]}')

def watched(name, address):      # asyncio connects without telling the guard
    do = getattr(asyncio.windows_events.IocpProactor, name)
    def first(self, conn, *args, **more):
        if len(args) > address and args[address] is not None:
            guard('socket.connect', (conn, args[address]))
        return do(self, conn, *args, **more)
    setattr(asyncio.windows_events.IocpProactor, name, first)

watched('connect', 0)
watched('sendto', 2)
sys.addaudithook(guard)
'''
PARTNERS = {ast.Lt: ast.LtE, ast.Gt: ast.GtE, ast.Eq: ast.NotEq, ast.In: ast.NotIn, ast.Is: ast.IsNot, ast.And: ast.Or, ast.Add: ast.Sub, ast.Mult: ast.Div}
PARTNERS |= {b: a for a, b in PARTNERS.items()}
stop = threading.Event()


def changes(node):
    """-> what could be there instead of this part of the code"""
    if isinstance(node, ast.Compare):
        for i, op in enumerate(node.ops):
            yield ast.Compare(node.left, [*node.ops[:i], PARTNERS[type(op)](), *node.ops[i + 1:]], node.comparators)
    elif isinstance(node, (ast.BoolOp, ast.BinOp)) and type(node.op) in PARTNERS:
        new = copy.copy(node)
        new.op = PARTNERS[type(node.op)]()
        yield new
    elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        yield node.operand
    elif isinstance(node, ast.Constant) and isinstance(node.value, (bool, int, float)):
        yield ast.Constant(not node.value if isinstance(node.value, bool) else node.value + 1)
    elif isinstance(node, (ast.AugAssign, ast.Break, ast.Continue, ast.Raise)) or isinstance(node, ast.Expr) and isinstance(
            node.value.value if isinstance(node.value, ast.Await) else node.value, ast.Call):
        yield ast.Pass()
    elif isinstance(node, ast.Return) and node.value and not (isinstance(node.value, ast.Constant) and node.value.value is None):
        yield ast.Return(ast.Constant(None))
    tests = node.ifs if isinstance(node, ast.comprehension) else [node.test] if isinstance(node, (ast.If, ast.While, ast.IfExp)) else []
    for test in tests:
        if not isinstance(test, (ast.Compare, ast.BoolOp, ast.Constant)) and not (isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not)):
            yield test, ast.UnaryOp(ast.Not(), test)


def mistakes(code):
    """-> line, column, before, after and the whole broken code of each"""
    lines, found = code.splitlines(keepends=True), []

    def look(node):
        if isinstance(node, ast.If) and ast.unparse(node.test) == "__name__ == '__main__'":
            return
        for new in changes(node):
            old, new = new if isinstance(new, tuple) else (node, new)
            start, end = (sum(map(len, lines[:n - 1])) + col for n, col in ((old.lineno, old.col_offset), (old.end_lineno, old.end_col_offset)))
            text = ast.unparse(new)
            broken = code[:start] + (f'({text})' if isinstance(new, ast.expr) else text).encode() + code[end:]
            try:
                compile(broken, 'broken', 'exec')
            except (SyntaxError, ValueError):
                continue
            line = lines[old.lineno - 1]
            before, after = line.decode().strip(), (line[:old.col_offset] + text.encode() + line[old.end_col_offset:]).decode().strip()
            if old.lineno != old.end_lineno or len(before) > 90:
                before, after = (t if len(t) <= 90 else t[:87] + '...' for t in (' '.join(code[start:end].decode().split()), text))
            found.append((old.lineno, old.col_offset, before, after, broken))
        for field, value in ast.iter_fields(node):
            if field not in ('annotation', 'returns'):
                for child in value if isinstance(value, list) else [value]:
                    if isinstance(child, ast.AST):
                        look(child)

    look(ast.parse(code))
    return sorted(found)


def copy_code(to):
    listed = subprocess.run(['git', 'ls-files', '-co', '--exclude-standard', '-z'], cwd=MAIN, capture_output=True, encoding='utf-8', check=True).stdout
    for f in filter(None, listed.split('\0')):
        if not f.startswith('vendor/') and not f.endswith('.exe') and os.path.isfile(os.path.join(MAIN, f)):
            os.makedirs(os.path.dirname(os.path.join(to, f)), exist_ok=True)
            shutil.copyfile(os.path.join(MAIN, f), os.path.join(to, f))
    path = os.path.join(to, 'src', 'soulseek', 'login.py')       # the Credential Manager has no other home, but the login can have another name
    with open(path, 'rb') as f:
        code = f.read()
    real = b"\nLOGIN = 'DJ Helper Soulseek'"
    if code.count(real) != 1:
        sys.exit('The name of the Soulseek login is not in src/soulseek/login.py as expected. Broken code could reach the real one, so nothing was tried')
    with open(path, 'wb') as f:
        f.write(code.replace(real, b"\nLOGIN = 'DJ Helper mistakes'"))


def run(work, code, args, limit=float('inf')):
    """-> exit code or None if it took too long, seconds, what it said. Each run gets a new, empty home."""
    home = tempfile.mkdtemp(prefix='h', dir=work)       # short names: Windows and one of the tests have a limit for paths
    env = {**os.environ, 'PYTHONPATH': os.path.join(work, 'guard'), 'PYTHONDONTWRITEBYTECODE': '1', 'MISTAKES_HOME': home, 'HOME': home, 'USERPROFILE': home,
           'APPDATA': rf'{home}\AppData\Roaming', 'LOCALAPPDATA': rf'{home}\AppData\Local', 'TEMP': rf'{home}\T', 'TMP': rf'{home}\T', 'TMPDIR': rf'{home}\T'}
    for name in 'APPDATA', 'LOCALAPPDATA', 'TEMP':
        os.makedirs(env[name])
    start, late = time.monotonic(), False
    with open(os.path.join(home, 'said.txt'), 'w+', encoding='utf-8', errors='replace') as said:
        p = subprocess.Popen([sys.executable, *args], cwd=code, env=env, stdin=subprocess.DEVNULL, stdout=said, stderr=said,
                             creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        while p.poll() is None:
            late = time.monotonic() - start > limit
            if late or stop.is_set():
                subprocess.run(['taskkill', '/T', '/F', '/PID', str(p.pid)], capture_output=True)
                p.wait()
                break
            time.sleep(0.05)
        said.seek(0)
        text = said.read()
    shutil.rmtree(home, ignore_errors=True)
    return None if late else p.returncode, time.monotonic() - start, text


def test_files(name, chosen):
    if chosen:
        files = [f for c in chosen for f in files_of(c)]
    else:
        folder, _, file = name.rpartition('/')
        files = [f for some in (f'test_{file}*.py', 'test_*.py' if folder else '') if some for kind in KINDS for f in sorted(glob.glob(f'tests/{kind}/{folder}/{some}'))]
        imports = rf'from {folder} import [^#\n]*\b{file}\b|from {folder}\.{file} import|import {folder}\b' if folder else rf'import {file}\b|from {file} import'
        for f in sorted(glob.glob('tests/**/test_*.py', recursive=True)):
            with open(f, encoding='utf-8') as t:
                if re.search(rf'^\s*({imports})', t.read(), re.M):
                    files.append(f)
    return list(dict.fromkeys(map(module, files))) or sys.exit(f'No test imports {name}')


def main(work, name, first, last, tests):
    start, workers = time.monotonic(), max(2, os.cpu_count() * 2 // 5)      # as many as run.py
    os.mkdir(os.path.join(work, 'guard'))
    with open(os.path.join(work, 'guard', 'sitecustomize.py'), 'w', encoding='utf-8') as f:
        f.write(GUARD)
    log, probe, free = os.path.join(work, 'guard', 'stopped.txt'), os.path.join(work, 'probe'), queue.SimpleQueue()
    if 'os.mkdir stopped' not in run(work, work, ['-c', f'import os; os.mkdir({probe!r})'])[2] or os.path.exists(probe):
        sys.exit('The guard does not work, so nothing was tried')
    os.remove(log)
    copies = [os.path.join(work, f'code{i}') for i in range(workers)]
    for c in copies:
        copy_code(c)
        free.put(c)
    with open(os.path.join(copies[0], 'src', name + '.py'), 'rb') as f:
        code = f.read()
    todo = [m for m in mistakes(code) if first <= m[0] <= last]
    command = ['-m', 'unittest', '-f', *tests]
    failed, usual, said = run(work, copies[0], command)
    if failed:
        sys.exit(f'{said}\nThe tests fail without a mistake too')
    print(f'{len(todo)} mistakes, {len(tests)} test files, {usual:.0f} s each time that no test fails', flush=True)

    def attempt(mistake):
        folder = free.get()
        path = os.path.join(folder, 'src', name + '.py')
        try:
            with open(path, 'wb') as f:
                f.write(mistake[4])
            return run(work, folder, command, max(20, 5 * usual))[0]
        finally:
            with open(path, 'wb') as f:
                f.write(code)
            free.put(folder)

    with ThreadPoolExecutor(workers) as pool:
        try:
            runs, said_at = [pool.submit(attempt, m) for m in todo], time.monotonic()
            while wait(runs, timeout=1).not_done:       # in short steps, so that Ctrl+C gets through
                if time.monotonic() - said_at >= 10:
                    said_at = time.monotonic()
                    print(f'  {sum(r.done() for r in runs)} of {len(runs)}', flush=True)
        except BaseException:
            stop.set()
            pool.shutdown(wait=False, cancel_futures=True)
            raise
    codes = [r.result() for r in runs]
    for (line, _, before, after, _), c in zip(todo, codes):
        if c == 0:
            print(f'src/{name}.py:{line}   {before}   ->   {after}')
    if os.path.exists(log):
        with open(log, encoding='utf-8', errors='replace') as f:
            stopped = collections.Counter(f.read().splitlines())
        for what, n in stopped.most_common(20):
            print(f'Stopped by the guard, {n} times: {what}')
        if len(stopped) > 20:
            print(f'and {len(stopped) - 20} other things')
    print(f'{len(todo)} mistakes, {codes.count(0)} not noticed, {codes.count(None)} ran too long, {time.monotonic() - start:.0f} s')


if __name__ == '__main__':
    os.chdir(MAIN)
    sys.stdout.reconfigure(errors='replace')
    asked = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    asked.add_argument('name')
    asked.add_argument('lines', nargs='?', default='1-999999')
    asked.add_argument('--tests', nargs='+')
    a = asked.parse_args()
    if not os.path.isfile(rf'src\{a.name}.py'):
        sys.exit(f'There is no src/{a.name}.py')
    from_, _, to = a.lines.partition('-')
    work = os.path.realpath(tempfile.mkdtemp(prefix='mistakes-'))
    try:
        main(work, a.name, int(from_), int(to or from_), test_files(a.name, a.tests))
    except KeyboardInterrupt:
        sys.exit('Stopped')
    finally:
        signal.signal(signal.SIGINT, signal.SIG_IGN)        # a second Ctrl+C doesn't stop the cleaning up
        for _ in range(20):         # Windows can hold on to a file for a moment
            shutil.rmtree(work, ignore_errors=True)
            if not os.path.exists(work):
                break
            time.sleep(0.5)
        else:
            print(f'Could not delete all of {work}')
