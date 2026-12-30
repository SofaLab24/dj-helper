"""python -m unittest - what the app remembers, which rekordbox library it uses, what is in a saved list
and which tracks it replaces."""
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import app
import replace
import soulseek
from tests import library


class Remembered(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patch = mock.patch.object(app, 'SETTINGS', os.path.join(tmp.name, 'settings.json'))
        patch.start()
        self.addCleanup(patch.stop)

    def test_nothing_at_first(self):
        self.assertEqual(app.Api().settings(), {})

    def test_choice_is_still_there_next_time(self):
        app.Api().remember('below', 320)
        self.assertEqual(app.Api().settings(), dict(below=320))

    def test_player_is_still_there_next_time(self):
        app.Api().remember('player', 'CDJ-2000NXS')
        self.assertEqual(app.Api().settings(), dict(player='CDJ-2000NXS'))

    def test_other_names_are_refused(self):
        app.Api().remember('library', 'C:/other.db')
        self.assertEqual(app.load_settings(), {})

    def test_other_settings_are_kept_and_not_shown_to_the_page(self):
        app.save_settings(library='C:/other.db')
        app.Api().remember('below', 192)
        self.assertEqual(app.load_settings(), dict(library='C:/other.db', below=192))
        self.assertEqual(app.Api().settings(), dict(below=192))


class SavedListName(unittest.TestCase):
    def test_names_windows_accepts(self):
        for name, file in (('Friday below 320k', 'Friday below 320k.txt'),
                           ('Gigs / Friday fake', 'Gigs - Friday fake.txt'),
                           ('What? 10:30 <b>"AC\\DC"</b>|* fake', 'What- 10-30 -b--AC-DC---b--- fake.txt'),
                           ('Two\nlines\tfake', 'Two-lines-fake.txt'),
                           (' ..Later... ', 'Later.txt'),
                           ('Šokiai 夜 fake', 'Šokiai 夜 fake.txt')):
            self.assertEqual(app.file_name(name), file)

    def test_long_name_keeps_the_quality(self):
        name = app.file_name('Gigs / ' * 50 + 'Friday below 320k')
        self.assertLess(len(name), 110)
        self.assertTrue(name.endswith('Friday below 320k.txt'))

    def test_is_suggested_when_saving(self):
        api = app.Api()
        api._window = mock.Mock()
        api._window.create_file_dialog.return_value = None
        self.assertIsNone(api.export('Gigs / Friday below 320k', []))
        self.assertEqual(api._window.create_file_dialog.call_args.kwargs['save_filename'], 'Gigs - Friday below 320k.txt')


class SavedList(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = os.path.join(tmp.name, 'list.txt')
        patch = mock.patch.object(app.os, 'startfile')
        self.opened = patch.start()
        self.addCleanup(patch.stop)
        self.api = app.Api()
        self.api._results = [app.q.result(f'C:/{n}.mp3', app.q.OK) for n in ('b', 'Žąsis', 'a', 'B', 'c')]

    def save(self, *names, path=None):
        self.api._window = mock.Mock()
        self.api._window.create_file_dialog.return_value = (path or self.path,)
        return self.api.export('Friday', [f'C:/{n}.mp3' for n in names])

    def saved(self):
        with open(self.path, 'rb') as f:
            return f.read().decode('utf-8')

    def test_a_line_per_track_in_the_order_on_screen(self):
        self.assertEqual(self.save('Žąsis', 'b', 'a'), f'3 tracks saved to {self.path}')
        self.assertEqual(self.saved(), 'Žąsis\r\nb\r\na\r\n')

    def test_each_name_once(self):
        self.assertEqual(self.save('b', 'B'), f'1 track saved to {self.path}')
        self.assertEqual(self.saved(), 'b\r\n')

    def test_only_tracks_from_the_scan(self):
        self.save('a', 'something else')
        self.assertEqual(self.saved(), 'a\r\n')

    def test_opens_by_itself(self):
        self.save('a')
        self.opened.assert_called_once_with(self.path)

    def test_saved_even_when_it_does_not_open(self):
        self.opened.side_effect = OSError('no app for this')
        self.assertEqual(self.save('a'), f'1 track saved to {self.path}')

    def test_always_a_text_file(self):
        self.save('a', path=self.path[:-4])
        self.assertEqual(self.saved(), 'a\r\n')
        self.opened.assert_called_once_with(self.path)

    def test_cannot_save(self):
        self.assertIn('Could not save', self.save('a', path=os.path.join(self.path, 'no such folder', 'x.txt')))
        self.opened.assert_not_called()


class StoppedEarly(unittest.TestCase):
    def test_playlists_are_known_even_when_stopped_while_reading_the_library(self):
        api = app.Api()
        lists = [dict(id='1', name='Friday', full='Friday', depth=0, folder=False, holds=['1'])]

        def read(path):
            api.cancel()
            return {'C:/gone.mp3': ['1']}, lists
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(app, 'SETTINGS', os.path.join(tmp, 'settings.json')), \
                mock.patch.object(app.rekordbox, 'read', read), mock.patch.object(app.rekordbox, 'find', lambda: 'x'), \
                mock.patch.object(app.threading, 'Thread', lambda target, daemon: mock.Mock(start=target)):
            api.library()
        self.assertEqual(api.status(0)['playlists'], lists)


class ChosenLibrary(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.usual, self.other = (os.path.join(tmp.name, n) for n in ('master.db', 'other.db'))
        for path in (self.usual, self.other):
            open(path, 'w').close()
        for target, name, value in ((app, 'SETTINGS', os.path.join(tmp.name, 'new folder', 'settings.json')),
                                    (app.rekordbox, 'find', lambda: self.usual), (app.rekordbox, 'read', lambda path: ({}, []))):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.api = app.Api()
        self.api._window = mock.Mock()

    def choose(self, path):
        self.api._window.create_file_dialog.return_value = path and (path,)
        return self.api.choose_library()

    def used(self):
        return app.Api().which_library()        # a new one, as after opening the app again

    def test_found_by_itself(self):
        self.assertEqual(self.used(), dict(path=self.usual, chosen=False))

    def test_choice_is_remembered(self):
        self.assertEqual(self.choose(self.other), '')
        self.assertEqual(self.used(), dict(path=self.other, chosen=True))

    def test_choosing_the_usual_one_goes_back_to_automatic(self):
        self.choose(self.other)
        self.choose(self.usual)
        self.assertEqual(self.used(), dict(path=self.usual, chosen=False))

    def test_chosen_file_that_is_gone_is_ignored(self):
        self.choose(self.other)
        os.remove(self.other)
        self.assertEqual(self.used(), dict(path=self.usual, chosen=False))

    def test_other_settings_are_kept(self):
        app.save_settings(something=1)
        self.choose(self.other)
        self.assertEqual(app.load_settings(), dict(something=1, library=self.other))

    def test_cancel_and_unreadable_files_change_nothing(self):
        self.assertIsNone(self.choose(None))
        with mock.patch.object(app.rekordbox, 'read', side_effect=RuntimeError("can't read")):
            self.assertEqual(self.choose(self.other), "can't read")
        self.assertEqual(self.used(), dict(path=self.usual, chosen=False))


class BetterVersions(unittest.TestCase):
    """The buttons for Soulseek, without a network and without the real login."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp, self.login = tmp.name, ('me', 'secret pass')
        self.finder = mock.Mock()
        self.finder.status.return_value = dict(state='working', found=1, new=[], tracks=[
            dict(path='C:/fake.mp3', search='fake', state='found', text='MP3 320', new='C:/new/good.mp3'),
            dict(path='C:/gone.mp3', search='gone', state='waiting', text='', new='')])
        for target, name, value in ((app, 'SETTINGS', os.path.join(tmp.name, 'settings.json')),
                                    (soulseek, 'Finder', mock.Mock(return_value=self.finder)),
                                    (soulseek, 'load_login', lambda: self.login),
                                    (soulseek, 'save_login', mock.Mock()), (soulseek, 'forget_login', mock.Mock()),
                                    (app.os, 'startfile', mock.Mock()), (app, 'subprocess', mock.Mock())):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.api = app.Api()
        self.api._window = mock.Mock()
        flac = app.players.problems('FLAC', 'flac', 44100, 16)
        maybe = app.players.problems('WAV', 'wav', 44100, 16, True)
        self.add('fake', app.q.FAKE, 128)
        self.add('unsure', app.q.CHECK, 320)
        self.add('small', app.q.OK, 192)
        self.add('good', app.q.OK, 320)
        self.add('flac', app.q.OK, 320, flac)
        self.add('maybe', app.q.OK, 320, maybe)
        self.add('gone', app.q.MISSING, 0)
        self.add('broken', app.q.ERROR, 0)

    def add(self, name, verdict, level, problems=()):
        r = app.q.result(f'C:/{name}.mp3', verdict)
        r.update(level=level, problems=list(problems), seconds=200)
        self.api._results.append(r)
        self.api._paths.add(r['path'])

    def wanted(self, below=0, player=''):
        """The names of the tracks that it looks for."""
        self.finder.start.reset_mock()
        self.assertEqual(self.api.find([r['path'] for r in self.api._results], below, player), '')
        return [r['search'] for r in self.finder.start.call_args.args[0]]

    def test_leaves_out_tracks_that_are_fine(self):
        self.assertEqual(self.wanted(player='CDJ-3000'), ['fake', 'unsure', 'maybe', 'gone', 'broken'])
        self.assertEqual(self.finder.start.call_args.args[1], 320)
        self.assertIn('small', self.wanted(below=256))

    def test_the_chosen_quality_is_the_limit(self):
        self.assertEqual(self.wanted(below=192, player='CDJ-3000'), ['fake', 'maybe', 'gone', 'broken'])
        self.assertEqual(self.finder.start.call_args.args[1], 192)

    def test_a_fine_track_that_the_player_refuses_is_looked_for(self):
        self.assertIn('flac', self.wanted(player='CDJ-2000NXS'))
        self.assertIn('flac', self.wanted(), 'without a player it has to play on all of them')
        self.assertNotIn('flac', self.wanted(player='CDJ-3000'))

    def test_a_cut_off_track_is_looked_for_with_its_full_length(self):
        self.add('cut', app.q.OK, 320)
        self.api._results[-1]['stops'] = 100
        for below in (0, 128, 320):
            self.assertIn('cut', self.wanted(below, 'CDJ-3000'), below)
        self.assertEqual(self.finder.start.call_args.args[0][-1]['seconds'], 200)

    def test_nothing_to_look_for(self):
        self.assertEqual(self.api.find(['C:/good.mp3'], 0, ''), 'nothing')
        self.finder.start.assert_not_called()

    def test_only_tracks_from_the_scan(self):
        self.assertEqual(self.api.find(['C:/other.mp3'], 0, ''), 'nothing')

    def test_nothing_starts_without_a_login(self):
        self.login = None
        self.assertEqual(self.api.find(['C:/fake.mp3'], 0, ''), 'login')
        soulseek.Finder.assert_not_called()

    def test_flac_only_for_a_player_that_plays_it(self):
        for player, plays in (('', False), ('CDJ-2000NXS', False), ('CDJ-3000', True), ('XDJ-XZ', True)):
            self.wanted(player=player)
            self.assertEqual('.flac' in self.finder.start.call_args.args[3], plays, player)

    def test_new_files_have_to_play(self):
        flac = dict(problems=app.players.problems('FLAC', 'flac', 44100, 16))
        maybe = dict(problems=app.players.problems('WAV', 'wav', 44100, 16, True))
        for player, no in (('', True), ('CDJ-2000NXS', True), ('CDJ-3000', False)):
            self.wanted(player=player)
            refuse = self.finder.start.call_args.args[5]
            self.assertEqual((refuse(flac), refuse(maybe), refuse(dict(problems=[]))), (no, False, False), player)

    def test_the_length_goes_along(self):
        self.wanted()
        self.assertEqual(self.finder.start.call_args.args[0][0]['seconds'], 200)

    def test_play_and_show_only_known_files(self):
        self.api.play('C:/new/good.mp3')                # nothing was looked for yet
        self.wanted()
        for path in ('C:/new/other.mp3', '', 'C:/Windows/notepad.exe'):
            self.api.play(path)
            self.api.reveal(path)
        app.os.startfile.assert_not_called()
        app.subprocess.Popen.assert_not_called()
        self.api.play('C:/new/good.mp3')
        self.api.reveal('C:/new/good.mp3')
        self.api.play('C:/good.mp3')
        self.assertEqual([c.args[0] for c in app.os.startfile.call_args_list], ['C:/new/good.mp3', 'C:/good.mp3'])
        app.subprocess.Popen.assert_called_once()

    def test_progress(self):
        self.wanted()
        s = self.api.finding()
        self.assertEqual((s['found'], len(s['tracks'])), (1, 2))

    def test_shares_nothing_until_a_folder_is_chosen(self):
        self.wanted()
        self.assertEqual(self.finder.start.call_args.args[4], '')
        self.api._window.create_file_dialog.return_value = None
        self.api.choose_share()
        self.assertEqual(self.api.account(), dict(name='me', share=''))
        self.api._window.create_file_dialog.return_value = (self.tmp,)
        self.api.choose_share()
        self.wanted()
        self.assertEqual(self.finder.start.call_args.args[4], self.tmp)
        self.api.share_nothing()
        self.assertEqual(self.api.account()['share'], '')

    def test_password_goes_nowhere_else(self):
        self.api.remember('below', 320)
        self.assertEqual(self.api.log_in(' me ', 'secret pass'), '')
        soulseek.save_login.assert_called_once_with('me', 'secret pass')
        with open(app.SETTINGS) as f:
            self.assertNotIn('secret', f.read())
        self.assertNotIn('secret pass', self.api.account().values())
        soulseek.save_login.side_effect = OSError('secret pass')
        self.assertNotIn('secret', self.api.log_in('me', 'secret pass'))

    def test_empty_name_or_password(self):
        for name, password in (('', 'x'), ('  ', 'x'), ('me', '')):
            self.assertTrue(self.api.log_in(name, password))
        soulseek.save_login.assert_not_called()

    def test_log_out_stops_first_and_forgets_the_login_and_the_folder(self):
        app.save_settings(share=self.tmp, below=320)
        self.wanted()
        order = mock.Mock()
        order.attach_mock(self.finder.stop, 'stop')
        order.attach_mock(soulseek.forget_login, 'forget')
        self.api.log_out()
        self.assertEqual([c[0] for c in order.mock_calls], ['stop', 'forget'])
        self.assertEqual(app.load_settings(), dict(share='', below=320))

    def test_the_real_downloads_folder(self):
        with mock.patch.object(app.winreg, 'QueryValueEx', return_value=(self.tmp, 1)):
            self.assertEqual(app.new_files(), os.path.join(self.tmp, 'DJ Helper'))
        with mock.patch.object(app.winreg, 'QueryValueEx', side_effect=FileNotFoundError):
            self.assertEqual(app.new_files(), os.path.join(os.path.expanduser('~'), 'Downloads', 'DJ Helper'))

    def test_opening_the_app_does_not_load_soulseek(self):
        code = "import sys, app; app.Api(); sys.exit('soulseek' in sys.modules or 'aioslsk' in sys.modules)"
        subprocess.run([sys.executable, '-c', code], cwd=os.path.dirname(app.__file__), check=True)


class Replacing(unittest.TestCase):
    """The buttons that put a found track into the playlists of an old one. Only the comparing and the check are pretend."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp, self.music, self.new = tmp.name, os.path.join(tmp.name, 'Music'), os.path.join(tmp.name, 'DJ Helper')
        self.library = os.path.join(tmp.name, 'master.db')
        self.shift, self.tracks, self.running, self.compared = 0.0, [], {'explorer.exe'}, []
        for target, name, value in ((app, 'new_files', lambda: self.new), (app, 'apart', self.compare), (app.q, 'scan', self.check),
                                    (app, 'SETTINGS', os.path.join(tmp.name, 'app', 'settings.json')),
                                    (app.rekordbox, 'find', lambda: self.library), (app.rekordbox, 'KEY', library.QUICK), (replace, 'KEY', library.QUICK),
                                    (replace, '_programs', lambda: self.running), (replace, '_covered', {})):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        db = library.make(self.library)
        library.add(db, 'djmdPlaylist', ID='1', Name='Friday', ParentID='root', Attribute=0, Seq=1)
        db.commit()
        db.close()
        self.api = app.Api()
        self.api._finder = mock.Mock(status=lambda: dict(state='done', new=[], tracks=[dict(t) for t in self.tracks]))
        self.api._playlists = [dict(id='1', name='Friday', tracks=[])]
        self.path, self.better = self.found('Song')

    def compare(self, work, old, new):
        self.assertIs(work, replace.compare)
        self.compared.append(old)
        if isinstance(self.shift, Exception):
            raise self.shift
        return self.shift

    def check(self, paths, stop=None):
        """A better file is fine, an old one is a fake."""
        for p in paths:
            good = 'better' in p
            yield {**app.q.result(p, app.q.OK if good else app.q.FAKE), 'level': 320 if good else 128}

    def found(self, name, old='.mp3', new='.wav', state='found', cues=0, known=True):
        """A track with a bad file, and a better one for it. -> both paths"""
        path, better = library.sound(os.path.join(self.music, name + old)), library.sound(os.path.join(self.new, f'{name} better{new}'))
        db = library.connect(self.library)
        if known:
            library.track(db, name, path.replace('\\', '/'), '1')
        for n in range(cues):
            library.add(db, 'djmdCue', ID=f'{name}{n}', ContentID=name)
        db.commit()
        db.close()
        self.api._results.append({**list(self.check([path]))[0], 'lists': ['1'], 'name': name, 'date': 5, 'size': os.path.getsize(path)})
        self.api._playlists[0]['tracks'].append(path)
        self.api._paths.add(path)
        self.tracks.append(dict(path=path, search=name, state=state, text='WAV lossless', new=better if state == 'found' else ''))
        return path, better

    def put(self, path, anyway):
        """-> the new track, or whatever else the app says"""
        fresh = self.api.replace(path, anyway, 320, '', None)
        return fresh[-1] if isinstance(fresh, list) else fresh

    def undo(self):
        fresh = self.api.undo(os.path.join(self.music, 'Song better.wav'), None)
        return fresh[-1] if isinstance(fresh, list) else fresh

    def row(self, path=None):
        return next(t for t in self.api.finding()['tracks'] if t['path'] == (path or self.path))

    def friday(self):
        """The tracks in the playlist."""
        return {os.path.basename(p) for p, ids in app.rekordbox.read(self.library)[0].items() if ids}

    def stays(self, path, text, offer):
        """It wasn't replaced, and the row says why."""
        self.assertIn(os.path.basename(path), self.friday())
        row = self.row(path)
        self.assertIn(text, row['note'])
        self.assertEqual((row['state'], row['offer']), ('found', offer))

    def checked(self):
        """The tracks after another check of the library."""
        with mock.patch.object(app.threading, 'Thread', lambda target, daemon: mock.Mock(start=target)):
            self.api.library()
        return {os.path.basename(r['path']) for r in self.api.status(0)['results']}

    def test_replace(self):
        self.assertEqual(self.row()['offer'], 'replace')
        fresh, there = self.put(self.path, False), os.path.join(self.music, 'Song better.wav')
        self.assertEqual((fresh['path'], fresh['verdict'], fresh['level'], fresh['became']), (there, app.q.OK, 320, 'Replaced'))
        self.assertEqual((self.friday(), os.path.isfile(self.path), os.path.isfile(there)), ({'Song better.wav'}, True, True))
        self.assertEqual({k: self.row(there)[k] for k in ('state', 'new', 'offer', 'text')},
                         dict(state='replaced', new=there, offer='', text='WAV lossless'))
        r, = self.api._results
        self.assertEqual((r['path'], r['lists'], r['name'], r['undo']), (there, ['1'], 'Song better.wav', [['1']]))
        self.assertEqual(len(os.listdir(os.path.join(self.tmp, 'app', 'Library copies'))), 1)

    def test_undo(self):
        self.put(self.path, False)
        fresh = self.undo()
        self.assertEqual((fresh['verdict'], fresh['level'], fresh['path']), (app.q.FAKE, 128, self.path))
        self.assertEqual((self.friday(), os.path.isfile(self.better)), ({'Song.mp3'}, True))
        self.assertEqual([r['verdict'] for r in self.api._results], [app.q.FAKE])
        self.assertEqual((self.row()['state'], self.row()['offer']), ('found', 'anyway'), 'not again with the button at the bottom')
        self.assertTrue(self.put(self.path, True))
        self.assertEqual(self.friday(), {'Song better.wav'})

    def test_the_size_goes_along(self):
        library.sound(self.better, 5)
        there = self.put(self.path, False)
        self.assertEqual((there['size'], self.api._results[0]['size']), (os.path.getsize(there['path']),) * 2)
        old = os.path.getsize(self.path)
        self.assertNotEqual(there['size'], old)
        self.assertEqual((self.undo()['size'], self.api._results[0]['size']), (old, old))

    def test_undo_after_rekordbox_analyzed_it(self):
        there = self.put(self.path, False)['path']
        db = library.connect(self.library)
        db.execute("UPDATE djmdContent SET Analysed = 105 WHERE FileNameL = 'Song better.wav'")
        db.commit()
        db.close()
        self.undo()
        self.assertEqual((self.friday(), self.row()['new'], self.row()['offer']), ({'Song.mp3'}, there, 'anyway'))
        self.assertTrue(self.put(self.path, True))
        self.assertEqual(self.friday(), {'Song better.wav'})

    def test_twice_is_the_same_as_once(self):
        self.put(self.path, False)
        self.assertIsNone(self.put(self.path, True))
        self.undo()
        self.assertIsNone(self.undo())
        self.assertEqual(self.friday(), {'Song.mp3'})

    def test_only_what_was_found(self):
        other, _ = self.found('Other', state='not found')
        for path in (other, self.better, 'C:/Windows/notepad.exe', '', None):
            self.assertIsNone(self.put(path, True))
            self.assertIsNone(self.api.undo(path, None))
        self.assertEqual((self.friday(), self.row(other)['offer']), ({'Song.mp3', 'Other.mp3'}, ''))
        self.assertIsNone(app.Api().replace(self.path, True, 320, '', None), 'nothing was looked for')

    def test_another_start_is_fine(self):
        self.shift = -1200.0
        self.assertTrue(self.put(self.path, False))

    def test_another_version_or_unreadable_has_to_be_wanted(self):
        for self.shift in (None, ValueError('damaged')):
            self.assertIsNone(self.put(self.path, False))
            self.stays(self.path, 'May be another version', 'anyway')
        self.assertNotIn('note', self.put(self.path, True))

    def test_cues_have_to_be_wanted(self):
        for name, cues, text in (('One', 1, 'Has 1 cue, and it stays with the old track'), ('Three', 3, 'Has 3 cues, and they stay with the old track')):
            path, _ = self.found(name, cues=cues)
            self.assertIsNone(self.put(path, False))
            self.stays(path, text, 'anyway')
            self.assertNotIn('another version', self.row(path)['note'])
            self.assertTrue(self.put(path, True))

    def test_cues_and_another_version(self):
        self.shift = None
        path, _ = self.found('Both', cues=2)
        self.put(path, False)
        self.stays(path, 'Has 2 cues, and they stay with the old track. May be another version', 'anyway')

    def test_the_old_file_is_gone(self):
        os.remove(self.path)
        self.stays(self.path, 'Your old file is gone, so there is nothing to compare', 'anyway')
        self.assertTrue(self.put(self.path, True))
        self.assertEqual((self.friday(), self.compared), ({'Song better.wav'}, []))
        self.assertTrue(self.undo())
        self.assertEqual(self.friday(), {'Song.mp3'})

    def test_the_new_file_is_gone(self):
        os.remove(self.better)
        self.assertIsNone(self.put(self.path, True))
        self.stays(self.path, 'The new file is gone', '')

    def test_not_in_the_library(self):
        path, _ = self.found('Loose', known=False)
        self.assertIsNone(self.put(path, False))
        self.assertEqual((self.row(path)['note'], self.row(path)['offer']), ("It isn't in your rekordbox library", ''))
        with mock.patch.object(app.rekordbox, 'find', lambda: None):
            self.assertIsNone(self.put(self.path, False))
        self.assertIn("isn't in your rekordbox library", self.row()['note'])

    def test_rekordbox_is_open(self):
        self.running.add('rekordbox.exe')
        self.assertEqual(self.put(self.path, False), 'Close rekordbox first, then try again')
        self.assertEqual(self.put(self.path, True), 'Close rekordbox first, then try again')
        self.assertEqual((self.row()['note'], self.row()['offer'], self.compared), ('', 'replace', []))
        self.running.remove('rekordbox.exe')
        self.assertTrue(self.put(self.path, False))
        self.running.add('rekordbox.exe')
        self.assertEqual(self.undo(), 'Close rekordbox first, then try again')
        self.assertEqual((self.friday(), self.api._results[0]['undo']), ({'Song better.wav'}, [['1']]))

    def test_new_file_is_open_in_another_program(self):
        with open(self.better):
            self.assertIsNone(self.put(self.path, False))
        self.stays(self.path, 'Another program uses it', 'replace')
        self.assertTrue(self.put(self.path, False), 'it can be tried again')

    def test_the_old_one_does_not_come_back(self):
        self.found('Other')
        self.put(self.path, False)
        self.assertEqual(self.checked(), {'Song better.wav', 'Other.mp3'})
        db = library.connect(self.library)
        library.add(db, 'djmdSongPlaylist', ID='again', PlaylistID='1', ContentID='Song', TrackNo=9)
        db.commit()
        self.assertEqual(self.checked(), {'Song better.wav', 'Song.mp3', 'Other.mp3'}, 'it is in a playlist again')
        db.execute("DELETE FROM djmdSongPlaylist WHERE ID = 'again'")
        db.execute("DELETE FROM djmdContent WHERE FileNameL = 'Song better.wav'")
        db.commit()
        db.close()
        self.assertEqual(self.checked(), {'Song.mp3', 'Other.mp3'}, 'the new one was deleted')

    def test_after_undo_the_old_one_is_there(self):
        self.put(self.path, False)
        self.undo()
        self.assertEqual(self.checked(), {'Song.mp3'})
        self.assertEqual(app.load(app.beside('replaced.json')), {})

    def test_play_and_show_the_new_file(self):
        there = self.put(self.path, False)['path']
        self.assertTrue(self.api._known(there))
        self.assertIn(there, self.api._paths, 'for the picture')
        self.assertFalse(self.api._known(self.better))

    def test_a_new_search_is_about_the_new_track(self):
        there = self.put(self.path, False)['path']
        with mock.patch.object(soulseek, 'load_login', lambda: ('me', 'x')):
            self.api._results[0].update(level=192)
            self.assertEqual(self.api.find([there], 320, ''), '')
        self.assertEqual(self.api._finder.start.call_args.args[0][0]['path'], there)
        self.assertEqual(self.api._replaced, {})
        self.assertTrue(self.undo(), 'and Undo is still there')

    def test_what_the_screen_says(self):
        for e, text in ((OSError(28, 'No space left on device'), 'The disk is full'), (OSError(0, '', 'x', 5), 'into this folder'),
                        (OSError(0, '', 'C:/x.mp3', 2), 'gone: C:/x.mp3'), (OSError(5, 'Strange'), 'Nothing was changed: Strange')):
            self.assertIn(text, app.went_wrong(e))
