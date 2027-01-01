"""Starts the window. The page itself is in the folder window, and api.py does what its buttons ask for."""
import contextlib
import multiprocessing
import os
import re
import sys
import time
import winreg

import webview

from api import Api

HERE = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))


def paper():
    """The background of the page, which is there before the page is. Follows Windows, like the page."""
    with contextlib.suppress(OSError), winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize') as key:
        if not winreg.QueryValueEx(key, 'AppsUseLightTheme')[0]:
            return '#151618'
    return '#f4f4f1'


def page():
    """The page with its looks and its code inside, because pywebview takes it as one text."""
    def read(name):
        with open(os.path.join(HERE, 'window', name), encoding='utf-8') as f:
            return f.read()
    html = re.sub(r'<link rel="stylesheet" href="(.+?)">', lambda m: f'<style>\n{read(m[1])}</style>', read('index.html'))
    return re.sub(r'<script src="(.+?)"></script>', lambda m: f'<script>\n{read(m[1])}</script>', html)


def create():
    api = Api()
    api._window = webview.create_window('DJ Helper', html=page(), js_api=api, width=1240, height=820,
                                        min_size=(1200, 600), background_color=paper())
    api._window.events.closing += lambda: api.cancel()
    api._window.events.closing += lambda: api._leave()
    return api


if __name__ == '__main__':
    multiprocessing.freeze_support()
    app = create()
    app._open(*sys.argv[1:2])
    webview.start(gui='edgechromium')
    while app._getting():   # what is finished is kept
        time.sleep(.1)
    app._leave()            # an upgrade that was stopped may have asked something
    app._checked.save()     # when the window was closed in the middle of a check
    app._adding.stop(forget=False)
    with app._replacing:    # a file that is being replaced gets finished first
        pass
    if app._finder:
        app._finder.stop()  # the window is gone by now, this only takes back what isn't finished
