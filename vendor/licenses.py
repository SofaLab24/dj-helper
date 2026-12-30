"""Writes the licenses of everything inside the .exe into one text file. Every release comes with it.
Usage: licenses.py <file>"""
import importlib.metadata
import os
import re
import ssl
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MSYS = 'https://repo.msys2.org/mingw/sources/mingw-w64-'
PYTHON = sys.version.split()[0]
OPENSSL = ssl.OPENSSL_VERSION.split()[1]
START = '''DJ Helper is free software under the GNU General Public License, version 3. You may use, change and share it. If you share
a changed version, it has to be under the same license. There is no warranty. Its source code is at
https://github.com/SofaLab24/dj-helper

These are the parts inside it, with their licenses and where their source code is. The full texts follow below.
The FFmpeg in it has only the audio parts, and vendor/ffmpeg.sh in the source code of DJ Helper is how it was built.
'''
# What comes along with the Python packages. The last one is the text in licenses/, if we have to bring it
OTHERS = [
    ('Python ' + PYTHON, 'PSF-2.0', f'https://www.python.org/downloads/source/ and https://docs.python.org/{PYTHON.rpartition(".")[0]}/license.html', ''),
    ('OpenSSL ' + OPENSSL, 'Apache-2.0', f'https://github.com/openssl/openssl/releases/tag/openssl-{OPENSSL}', 'apache-2.0'),
    ('FFmpeg 9.1', 'LGPL-2.1-or-later', 'https://ffmpeg.org/releases/ffmpeg-9.1.tar.xz', 'lgpl-2.1'),
    ('LAME 4.1', 'LGPL-2.0-or-later', MSYS + 'lame-4.1-1.src.tar.zst', 'lgpl-2.0'),
    ('mpg123 1.34.1', 'LGPL-2.1-or-later', MSYS + 'mpg123-1.34.1-1.src.tar.zst', 'lgpl-2.1'),
    ('Opus 1.6.1', 'BSD-3-Clause', MSYS + 'opus-1.6.1-2.src.tar.zst', 'opus'),
    ('zlib 1.4', 'Zlib', MSYS + 'zlib-1.4-4.src.tar.zst', 'zlib'),
    ('winpthreads 14.0.0.r861', 'MIT AND BSD-3-Clause', MSYS + 'winpthreads-14.0.0.r861.g1ab7bf398-1.src.tar.zst', 'winpthreads'),
    ('SQLCipher 4.12.0', 'BSD-3-Clause', 'https://github.com/sqlcipher/sqlcipher/releases/tag/v4.12.0', 'sqlcipher'),
    ('OpenSSL 3.6.0, in SQLCipher', 'Apache-2.0', 'https://github.com/openssl/openssl/releases/tag/openssl-3.6.0', 'apache-2.0'),
    ('Microsoft WebView2', 'BSD-3-Clause', 'https://www.nuget.org/packages/Microsoft.Web.WebView2', 'webview2'),
    ('Microsoft Visual C++ runtime', "Microsoft's own, may be passed on with a program", 'https://visualstudio.microsoft.com/license-terms/', None),
]
FORGOTTEN = {'proxy_tools': 'proxy_tools', 'python-didl-lite': 'apache-2.0'}    # packages that don't bring their text


def read(path):
    with open(path, 'rb') as f:
        data = f.read()
    try:
        text = data.decode('utf-8-sig')
    except UnicodeDecodeError:
        text = data.decode('latin-1')
    return '\n'.join(line.rstrip() for line in text.splitlines()).strip('\n')


def ours(name):
    return read(os.path.join(HERE, 'licenses', name + '.txt'))


def parts():
    """-> name with version, license, where the source is, and the texts"""
    for name, kind, source, text in OTHERS:
        yield name, kind, source, [] if text is None else [ours(text) if text else read(os.path.join(sys.base_prefix, 'LICENSE.txt'))]
    for d in sorted(importlib.metadata.distributions(), key=lambda d: d.metadata['Name'].lower()):
        name, about = d.metadata['Name'], d.metadata
        if name == 'pip':
            continue
        texts = [read(d.locate_file(f)) for f in d.files or [] if re.search(r'(licen[sc]e|copying|notice)[^/]*$', str(f).replace('\\', '/'), re.I)
                 and not str(f).endswith(('.py', '.pyc'))] or [ours(FORGOTTEN[name])]
        kind = about.get('License-Expression') or about.get('License') or texts[0]
        yield f'{name} {d.version}', kind.strip().splitlines()[0], f"https://pypi.org/project/{name}/{d.version.split('+')[0]}/", texts


def main(path):
    found, texts = [], {}
    for name, kind, source, own in parts():
        found.append(f'{name}\n    {kind}\n    {source}\n')
        for text in own:
            texts.setdefault(text, []).append(name)
    texts = {read(os.path.join(HERE, '..', 'LICENSE')): ['DJ Helper'], **texts}
    line = '=' * 100
    with open(path, 'w', encoding='utf-8', newline='\r\n') as f:
        f.write('\n'.join([START, *found]))
        for text, names in texts.items():
            f.write(f"\n{line}\n{', '.join(dict.fromkeys(names))}\n{line}\n\n{text}\n")
    return found


if __name__ == '__main__':
    print(len(main(sys.argv[1])), 'parts')
