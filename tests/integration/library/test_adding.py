"""python -m unittest - new tracks on their way into a playlist, from the button to rekordbox and back, with a pretend finder."""
import json
import os
import threading
import time
from unittest import mock

import files
import settings
import soulseek
from api import Api
from library import adding, replace
from tests.pretend.gig import Case, write
from tests.sounds import content


class Adding(Case):
    """Friday (1) has Good.wav, Song.wav and gone.mp3. Kolm and Naktis are versions that somebody has."""

    def setUp(self):
        super().setUp()
        for target, name, value in ((adding, 'LOOK', .01), (adding, 'ASK', .02)):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.versions = [dict(path=name, name=name, state='', text='', new='') for name in ('Kolm', 'Naktis')]
        self.downloaded = []
        self.finder.status.side_effect = lambda: dict(state='done', text='', better=False, done=0, total=0, tracks=[],
                                                      new=[dict(text='x', versions=[dict(v) for v in self.versions])])
        self.finder.download.side_effect = self.download
        self.finder.follow.side_effect = self.follow
        self.api._soulseek()
        self.addCleanup(self.api._adding.stop)

    def download(self, paths, *_):
        self.downloaded += paths
        for path in paths:
            self.version(path).update(state='waiting', new='')

    def follow(self, before, now):
        for v in self.versions:
            if v['new'] == before:
                v['new'] = now

    def version(self, name):
        return next(v for v in self.versions if v['path'] == name)

    def arrives(self, name):
        path = write(os.path.join(self.home, name + '.wav'), 16, seconds=2, seed=len(name))
        self.version(name).update(state='found', new=path)
        return path

    def add(self, name='Kolm', playlist='1', have=''):
        self.assertEqual(self.api.add(name, playlist, have), '')

    def until(self, what):
        end = time.monotonic() + 10
        while not what():
            self.assertLess(time.monotonic(), end, f'still {self.states()}')
            time.sleep(.005)

    def states(self):
        return {path: a['state'] for path, a in self.api._adding.status().items()}

    def over(self):
        """Nothing is left to do."""
        self.until(lambda: self.api._adding._thread is None)

    def looks(self):
        """It has looked at everything once more."""
        seen, real = [0], self.api._adding._goes_on
        with mock.patch.object(self.api._adding, '_goes_on', lambda e: (seen.__setitem__(0, seen[0] + 1), real(e))[1]):
            self.until(lambda: seen[0] > 2)

    def put_in(self, name='Kolm', playlist='1'):
        """-> its row in the list"""
        if not self.version(name)['new']:
            self.arrives(name)
        self.add(name, playlist)
        self.over()
        self.assertEqual(self.states(), {})
        return self.row(name)

    def row(self, name='Kolm'):
        return next((r for r in self.api._list.results if r['name'] == name + '.wav'), None)


class Coming(Adding):
    def test_into_the_playlist(self):
        self.add()
        self.assertEqual((self.downloaded, self.api._adding.status()), (['Kolm'], dict(Kolm=dict(playlist='1', state='coming', text=''))))
        self.looks()
        self.assertEqual((self.states(), self.order('1')), (dict(Kolm='coming'), ['Good.wav', 'Song.wav', 'gone.mp3']))
        seen = len(self.api._list.news)
        self.arrives('Kolm')
        self.over()
        new = os.path.join(self.music, 'Kolm.wav')
        self.assertEqual((self.order('1'), os.path.isfile(new), self.states()), (['Good.wav', 'Song.wav', 'gone.mp3', 'Kolm.wav'], True, {}))
        change, = self.api.changed(seen)
        self.assertEqual((change['old'], [(r['path'], r['lists'], r['became'], r['was'], r['undo']) for r in change['rows']]),
                         ('', [(new, ['1'], 'Added', None, [['1']])]))
        self.assertEqual(self.api.finding()['new'][0]['versions'][0], dict(path='Kolm', name='Kolm', state='found', text='', new=new, into='', adds=None))
        self.right()

    def test_one_after_another(self):
        self.add('Kolm')
        self.add('Naktis')
        self.arrives('Naktis')
        self.until(lambda: self.row('Naktis') and 'Naktis' not in self.states())
        self.assertEqual(self.states(), dict(Kolm='coming'))
        self.arrives('Kolm')
        self.over()
        self.assertEqual(self.order('1')[3:], ['Naktis.wav', 'Kolm.wav'])
        self.right()

    def test_nobody_has_a_good_one(self):
        self.add('Kolm')
        self.add('Naktis')
        self.version('Kolm').update(state='only fakes', text='2 not good enough')
        self.version('Naktis').update(state='', text='')        # it was stopped, or there is no connection
        self.over()
        self.assertEqual((self.states(), len(self.order('1'))), ({}, 3))

    def test_while_it_is_on_its_way(self):
        self.add()
        for state in ('waiting', 'looking', 'downloading', 'checking', 'converting'):
            self.version('Kolm')['state'] = state
            self.looks()
            self.assertEqual(self.states(), dict(Kolm='coming'), state)

    def test_login_first(self):
        with mock.patch.object(soulseek, 'load_login', lambda: None):
            self.assertEqual(self.api.add('Kolm', '1'), 'login')
            self.assertEqual((self.downloaded, self.states()), ([], {}))
            self.arrives('Kolm')
            self.put_in()
        self.assertEqual((self.downloaded, self.order('1')[3:]), ([], ['Kolm.wav']), 'what is there needs no login')

    def test_only_what_the_page_can_ask_for(self):
        for path, playlist, have in (('nobody', '1', ''), ('Kolm', '9', ''), ('Kolm', '8', ''), ('Kolm', '1', os.path.join(self.tmp, 'mine.wav'))):
            self.add(path, playlist, have)
        self.api.scan(self.music)
        self.add()
        self.assertEqual((self.downloaded, self.states()), ([], {}))

    def test_two_playlists_at_once(self):
        self.add()
        self.add('Kolm', '2')
        self.add('Kolm', '2')
        self.arrives('Kolm')
        self.over()
        self.assertEqual((self.states(), self.order('1')[3:], self.order('2')), ({}, ['Kolm.wav'], ['Song.wav', 'Kolm.wav']))
        self.right()

    def test_the_same_one_into_a_second_playlist(self):
        path = self.put_in()['path']
        self.assertEqual(self.put_in('Kolm', '2')['lists'], ['1', '2'])
        self.assertEqual((self.downloaded, self.version('Kolm')['new'], self.order('2')), ([], path, ['Song.wav', 'Kolm.wav']))
        self.right()

    def test_after_the_app_was_opened_again(self):
        self.put_in()
        self.api = Api()
        self.api.library()
        self.api._soulseek()
        self.put_in('Kolm', '3')
        self.assertEqual((self.downloaded, self.order('3')[2:]), ([], ['Kolm.wav']))
        self.right()


class Waiting(Adding):
    def test_rekordbox_is_open_for_a_while(self):
        self.running.add('rekordbox.exe')
        self.arrives('Kolm')
        self.add()
        self.until(lambda: self.states() == dict(Kolm='rekordbox'))
        s = self.api.finding()
        self.assertEqual((s['state'], s['text'], s['new'][0]['versions'][0]['adds']['text']), ('rekordbox', replace.OPEN, replace.OPEN))
        self.assertEqual(len(self.order('1')), 3)
        self.running.discard('rekordbox.exe')
        self.over()
        self.assertEqual(self.order('1')[3:], ['Kolm.wav'])

    def test_rekordbox_is_not_asked_for_all_the_time(self):
        asked = []
        self.arrives('Kolm')
        with mock.patch.object(adding, 'ASK', 100), mock.patch.object(replace, 'is_closed', lambda: asked.append(1)):
            self.add()
            self.looks()
        self.assertEqual((asked, self.states()), ([1], dict(Kolm='rekordbox')))

    def test_rekordbox_is_opened_in_the_middle(self):
        answers = [{'x'}, {'x'}, {'rekordbox.exe'}, {'rekordbox.exe'}]      # before it, at the start, at the end, and why it went wrong
        self.arrives('Kolm')
        with mock.patch.object(replace, '_programs', lambda: answers.pop(0) if answers else self.running):
            self.add()
            self.over()
        self.assertEqual((answers, self.states(), self.order('1')[3:]), ([], {}, ['Kolm.wav']))

    def test_stop_one_and_stop_all(self):
        self.running.add('rekordbox.exe')
        paths = [self.arrives('Kolm'), self.arrives('Naktis')]
        self.add('Kolm')
        self.add('Naktis')
        self.api.stop_finding(['Kolm'])
        self.until(lambda: self.states() == dict(Naktis='rekordbox'))
        self.api.stop_finding()
        self.assertEqual(self.states(), {})
        self.running.discard('rekordbox.exe')
        self.over()
        self.assertEqual((len(self.order('1')), [os.path.isfile(p) for p in paths]), (3, [True, True]))

    def meanwhile(self, act):
        """Just before it goes in."""
        self.arrives('Kolm')
        acted, real = threading.Event(), self.api._checked.result

        def result(path):
            if not acted.is_set():
                act()
                acted.set()
            return real(path)
        with mock.patch.object(self.api._checked, 'result', result):
            self.add()
            self.assertTrue(acted.wait(10))

    def test_stop_at_the_last_moment(self):
        self.meanwhile(self.api._adding.stop)
        self.over()
        self.assertEqual(len(self.order('1')), 3)

    def test_a_check_starts_in_between(self):
        self.meanwhile(lambda: setattr(self.api._list, 'state', 'scanning'))
        self.looks()
        self.assertEqual((self.states(), len(self.order('1'))), (dict(Kolm='waiting'), 3))
        self.api._list.state = 'done'
        self.over()
        self.assertEqual(self.order('1')[3:], ['Kolm.wav'])

    def test_another_library_at_the_last_moment(self):
        self.meanwhile(lambda: setattr(self.api._list, 'library', os.path.join(self.tmp, 'other.db')))
        self.over()
        self.assertEqual((self.states(), len(self.order('1'))), ({}, 3))

    def test_another_library_while_it_waits(self):
        self.running.add('rekordbox.exe')
        self.arrives('Kolm')
        self.add()
        self.until(lambda: self.states() == dict(Kolm='rekordbox'))
        self.api._list.library = os.path.join(self.tmp, 'other.db')
        self.over()
        self.assertEqual(self.states(), {})

    def test_a_folder_is_opened_in_the_meantime(self):
        self.add()
        self.api.scan(self.home)
        self.arrives('Kolm')
        self.over()
        self.assertEqual((self.order('1')[3:], self.api._list.news, self.row()), (['Kolm.wav'], [], None))
        self.api.library()
        self.assertEqual((self.row()['became'], self.row()['undo'], self.row()['path']), ('Added', [['1']], os.path.join(self.music, 'Kolm.wav')))
        self.assertEqual(self.api.undo(self.row()['path'], ['1'])[0]['away'], True)

    def test_stop_waits_for_the_one_that_is_being_put_in(self):
        begun, go_on, real = threading.Event(), threading.Event(), replace.add

        def slow(*args):
            begun.set()
            go_on.wait(10)
            return real(*args)
        self.arrives('Kolm')
        with mock.patch.object(replace, 'add', slow):
            self.add()
            self.assertTrue(begun.wait(10))
            stop = threading.Thread(target=self.api.stop_finding)
            stop.start()
            stop.join(.1)
            self.assertTrue(stop.is_alive())
            go_on.set()
            stop.join(10)
        self.assertEqual(self.order('1')[3:], ['Kolm.wav'])


class Failing(Adding):
    def test_a_failed_one_next_to_a_good_one(self):
        path = self.arrives('Kolm')
        with open(path, 'rb'):
            self.add('Kolm')
            self.until(lambda: self.states() == dict(Kolm='failed'))
            self.arrives('Naktis')
            self.version('Naktis').update(state='checking')
            self.over()
            s = self.api.finding()
            self.assertEqual((s['state'], s['text']), ('problem', 'Another program uses it. Close the track there and try again'))
        self.put_in('Naktis')                       # the reason goes away with the next one
        self.assertEqual((self.order('1')[3:], os.path.isfile(path)), (['Naktis.wav'], True))

    def test_the_others_still_go_in(self):
        self.running.add('rekordbox.exe')
        with open(self.arrives('Kolm'), 'rb'):
            self.arrives('Naktis')
            self.add('Kolm')
            self.add('Naktis')
            self.running.discard('rekordbox.exe')
            self.over()
        self.assertEqual((self.states(), self.order('1')[3:]), (dict(Kolm='failed'), ['Naktis.wav']))

    def fails(self, **more):
        """-> why"""
        if not more:
            self.arrives('Kolm')
        self.add(**more)
        self.over()
        self.assertEqual(self.states(), dict(Kolm='failed'))
        return self.api._adding.status()['Kolm']['text']

    def test_the_playlist_was_deleted(self):
        self.change("DELETE FROM djmdPlaylist WHERE ID = '1'")
        self.assertIn('playlist is not in your rekordbox library anymore', self.fails())

    def test_the_library_is_used_by_another_program(self):
        with mock.patch.object(replace, 'add', side_effect=replace.Stop('Another program uses your rekordbox library')):
            self.assertIn('Another program uses', self.fails())

    def test_a_file_that_can_not_be_read(self):
        with mock.patch.object(replace, 'add', side_effect=ValueError('Invalid data')):
            self.assertEqual(self.fails(), 'Nothing was changed: Invalid data')

    def test_a_track_of_the_owner_that_left_rekordbox(self):
        """It is not ours, so it never moves, and it doesn't come back by itself."""
        self.change("DELETE FROM djmdContent WHERE ID = '10'")
        before = content(self.good)
        self.assertIn("isn't in your rekordbox library", self.fails(playlist='2', have=self.good))
        self.assertEqual((content(self.good), self.order('2')), (before, ['Song.wav']))


class ThereAlready(Adding):
    def test_only_goes_into_the_playlist(self):
        self.add(playlist='2', have=self.good)
        self.over()
        self.assertEqual((self.states(), self.downloaded, self.order('2'), os.path.isfile(self.good)), ({}, [], ['Song.wav', 'Good.wav'], True))
        self.right()
        r = self.api._list.rows[self.good]
        self.assertEqual((r['lists'], r['became'], r['undo']), (['1', '2', '3'], 'Added', [['2']]))
        row, = self.api.undo(self.good, ['2'])
        self.assertEqual((row['lists'], row['became'], self.order('2'), os.path.isfile(self.good)), (['1', '3'], '', ['Song.wav'], True))
        self.right()

    def test_one_whose_file_is_gone(self):
        self.add(playlist='2', have=self.gone)
        self.over()
        self.assertEqual((self.states(), self.order('2')), ({}, ['Song.wav', 'gone.mp3']))


class Activity(Adding):
    """What is written down about them."""

    def seen(self):
        return [(e['name'], e['state'], e['text']) for e in self.api.activity()]

    def test_one_that_went_in(self):
        path = self.put_in(playlist='2')['path']
        e, = self.api.activity()
        self.assertEqual({k: v for k, v in e.items() if k not in ('id', 'when')},
                         dict(what='new', state='done', name='Kolm', place='2', was='', now='q1', path=path, paths=[], text='', into=''))
        self.assertIsInstance(self.api.undo(path, None), list)
        self.assertEqual(self.api.activity(), [])

    def test_only_into_the_collection(self):
        path = self.put_in(playlist=None)['path']
        self.assertEqual([(e['place'], e['path']) for e in self.api.activity()], [(None, path)])
        self.assertIsInstance(self.api.undo(path, None), list)
        self.assertEqual(self.api.activity(), [])

    def test_nobody_has_a_good_one(self):
        for state, text, why in (('only fakes', '2 not good enough', 'Nobody has a good one. 2 not good enough'), ('not found', 'Nobody has a file that fits', 'Nobody has a good one')):
            self.add()
            self.version('Kolm').update(state=state, text=text)
            self.over()
            self.assertEqual(self.seen()[0], ('Kolm', 'failed', why))
        self.assertEqual([(e['what'], e['place'], e['path'], e['now']) for e in self.api.activity()], [('new', '1', '', '')] * 2)

    def test_it_can_not_go_in(self):
        for why, text in ((replace.Stop('Another program'), 'Another program'), (replace.NotThere(''), "It isn't in your rekordbox library"), (ValueError('x'), 'Nothing was changed: x')):
            self.arrives('Kolm')
            with mock.patch.object(replace, 'add', side_effect=why):
                self.add()
                self.over()
            self.assertEqual(self.seen()[0], ('Kolm', 'failed', text))
        self.assertEqual(len(self.seen()), 3, 'each of them once')

    def test_stopped(self):
        self.add()
        self.looks()
        self.version('Kolm').update(state='')
        self.api.stop_finding()
        self.over()
        self.assertEqual(self.seen(), [])

    def test_stopped_while_it_fails(self):
        def fails(*_):
            self.api._adding._all = {}
            raise ValueError('x')
        self.arrives('Kolm')
        with mock.patch.object(replace, 'add', fails):
            self.add()
            self.over()
        self.assertEqual(self.seen(), [])


class Folders(Adding):
    def test_where_most_tracks_are(self):
        other = [write(os.path.join(self.tmp, 'Other', f'{n}.wav'), 16, seconds=1) for n in range(3)]
        tracks = next(p for p in self.api._list.playlists if p['id'] == '1')['tracks']
        for added, folder in ((other[:1], self.music), (other[1:], os.path.dirname(other[0])), ([os.path.join(self.tmp, 'Gone', f'{n}.wav') for n in range(9)],
                                                                                               os.path.dirname(other[0]))):
            tracks += added
            self.assertEqual(self.api._folder_of('1'), folder)
        for p in other + [self.good, self.song]:
            os.remove(p)
        self.assertEqual((self.api._folder_of('1'), self.api._folder_of(None)), ('', ''))

    def test_never_the_folder_of_a_copy(self):
        self.assertEqual(self.api.get_ready('1', dict(sound='320+', player='CDJ-2000', into='copy')), '')
        copy = os.path.join(self.home, self.api.getting_ready()['folder'])
        tracks = next(p for p in self.api._list.playlists if p['id'] == '2')['tracks']
        tracks[:] = [os.path.join(copy, n) for n in os.listdir(copy) if n.endswith('.aiff')]
        self.assertEqual((len(tracks), self.api._folder_of('2')), (1, ''))
        tracks.append(self.good)
        tracks.append(tracks[0])
        self.assertEqual(self.api._folder_of('2'), self.music)

    def test_only_the_collection(self):
        path = self.arrives('Kolm')
        r = self.put_in(playlist=None)
        self.assertEqual((r['path'], r['lists'], r['became'], r['undo'], os.path.isfile(path)), (path, [], 'Added', [[]], True))
        self.right()


class TakingBack(Adding):
    def test_undo_and_add_again(self):
        before = self.shown()
        for _ in range(2):
            path = self.put_in()['path']
            row, = self.api.undo(path, ['1'])
            home = os.path.join(self.home, 'Kolm.wav')
            self.assertEqual((row['away'], self.shown(), self.order('1'), os.path.isfile(home), os.path.exists(path), self.version('Kolm')['new']),
                             (True, before, ['Good.wav', 'Song.wav', 'gone.mp3'], True, False, home))
            self.right()
        self.assertEqual(self.downloaded, [])

    def test_undo_in_one_of_two_playlists(self):
        path = self.put_in()['path']
        self.put_in('Kolm', '2')
        self.assertEqual([r['lists'] for r in self.api.undo(path, ['1'])], [['2']])
        self.right()
        self.assertEqual((self.api.undo(path, ['2'])[0]['away'], self.orders()[:2]), (True, [['Good.wav', 'Song.wav', 'gone.mp3'], ['Song.wav']]))
        self.right()

    def test_what_was_added_to_the_collection_alone_stays_there(self):
        path = self.put_in(playlist=None)['path']
        self.put_in('Kolm', '1')
        row, = self.api.undo(path, ['1'])
        self.assertEqual((row.get('away'), row['lists'], row['undo'], os.path.isfile(path)), (None, [], [[]], True))
        self.right()
        self.assertTrue(self.api.undo(path, None)[0]['away'])
        self.right()

    def test_after_rekordbox_analyzed_it(self):
        path = self.put_in()['path']
        self.change("UPDATE djmdContent SET Analysed = 105 WHERE FileNameL = 'Kolm.wav'")
        row, = self.api.undo(path, ['1'])
        self.assertEqual((row.get('away'), row['lists'], row['undo'], os.path.isfile(path)), (None, [], [], True))
        self.right()

    def test_while_rekordbox_is_open(self):
        path = self.put_in()['path']
        self.running.add('rekordbox.exe')
        self.assertIn('Close rekordbox first', self.api.undo(path, ['1']))
        self.assertEqual(self.row()['undo'], [['1']])

    def test_converted_after_that(self):
        path = self.put_in()['path']
        with mock.patch.object(settings, 'new_files', lambda: self.home):
            better = write(os.path.join(self.home, 'Better.wav'), 16, seconds=2)
            with self.api._replacing:
                new = self.api._swap(path, self.api._checked.result(better), 'Replaced')
        self.right()
        self.assertEqual(self.order('1')[3:], ['Better.wav'])
        self.api.undo(new, ['1'])
        self.right()
        self.assertTrue(self.api.undo(path, ['1'])[0]['away'])
        self.assertEqual((self.order('1'), sorted(n for n in os.listdir(self.home) if n.endswith('.wav'))),
                         (['Good.wav', 'Song.wav', 'gone.mp3'], ['Better.wav', 'Kolm.wav']))
        self.right()

    def test_what_the_owner_said_stays(self):
        path = self.arrives('Kolm')
        self.api._checked.say(path, 'fake')
        self.assertEqual((self.put_in()['said'], self.row()['state']), ('fake', 'fake'))
        self.assertEqual(Api()._checked.said(self.row()['path']), 'fake', 'also after the app was opened again')


class TakingBackLater(Adding):
    """All of that again, but the app is closed and opened after each track that goes in."""

    def put_in(self, *args, **more):
        super().put_in(*args, **more)
        self.opened()
        return self.row(*args[:1])

    def opened(self):
        self.api._adding.stop()
        self.api = Api()
        self.api._soulseek()
        self.addCleanup(self.api._adding.stop)
        self.api.library()

    def test_nothing_is_left_after_undo(self):
        path = self.put_in()['path']
        self.assertEqual([c['how'] for c in files.load(settings.beside('undo.json'))[path]], ['Added'])
        self.api.undo(path, ['1'])
        self.assertEqual(files.load(settings.beside('undo.json')), {})
        self.opened()
        self.assertIsNone(self.row())

    def test_a_track_that_was_there_already(self):
        self.add(playlist='2', have=self.good)
        self.over()
        self.opened()
        row, = self.api.undo(self.good, ['2'])
        self.assertEqual((row['lists'], row['became'], self.order('2'), os.path.isfile(self.good)), (['1', '3'], '', ['Song.wav'], True))
        self.right()

    def test_a_damaged_memory(self):
        path, memory = self.put_in()['path'], settings.beside('undo.json')
        good, = files.load(memory)[path]
        wrong = [{k: v for k, v in good.items() if k != left} for left in good] + [{**good, k: v} for k, v in (
            ('library', 5), ('old', path), ('stamp', [1, 2]), ('how', 'Else'), ('how', 'Replaced'), ('lists', [1]), ('lost', [[path, []]]), ('added', 1),
            ('places', 5), ('places', [['1']]), ('places', [['1', '4']]), ('places', [[1, 4]]), ('places', [['1', 4, 'x', True]]), ('places', [['1', 4], ['2', 1]]))]
        for w in wrong:
            with self.subTest(w):
                files.write(memory, json.dumps({path: [w]}))
                self.opened()
                self.assertEqual((self.api._list.error, self.row()['became'], self.row()['undo'], self.api.undo(path, None)), ('', '', [], []))


class SurvivesRestart(Adding):
    """A track that waited for rekordbox goes in after the app is closed and opened again."""

    def reopen(self, clean=True):
        if clean:
            self.api._adding.stop(forget=False)
        else:
            with self.api._adding._lock:
                self.api._adding._all = {}
        self.api = Api()
        self.addCleanup(self.api._adding.stop)
        self.api.library()

    def waits(self, name='Kolm', playlist='1', have=''):
        if not self.api._finder:
            self.api._soulseek()
        self.running.add('rekordbox.exe')
        path = have or self.arrives(name)
        self.add(name, playlist, have)
        self.until(lambda: self.states().get(name) == 'rekordbox')
        return path

    def test_clean_close_and_crash(self):
        for clean in (True, False):
            with self.subTest(clean=clean):
                name = 'Kolm' if clean else 'Naktis'
                path = self.waits(name)
                self.reopen(clean=clean)
                self.until(lambda: self.states().get(name) == 'rekordbox')
                s = self.api.finding()
                self.assertEqual((self.api._finder, s['state'], s['text'], [v['path'] for v in s['waiting']], self.api._known(path)),
                                 (None, 'rekordbox', replace.OPEN, [name], True))
                self.running.discard('rekordbox.exe')
                self.over()
                self.assertEqual((self.api._finder, self.order('1')[-1], files.load(settings.beside('waiting.json'))), (None, name + '.wav', {}))
                self.assertTrue(self.api.undo(os.path.join(self.music, name + '.wav'), ['1'])[0]['away'])
                self.right()

    def test_collection_only_and_existing_track(self):
        self.waits('Kolm', playlist=None)
        self.waits('Naktis', playlist='2', have=self.good)
        self.reopen()
        self.running.discard('rekordbox.exe')
        self.over()
        self.assertEqual((self.api._finder, self.row('Kolm')['lists'], self.order('2')[-1], files.load(settings.beside('waiting.json'))),
                         (None, [], 'Good.wav', {}))
        self.right()

    def test_stop_and_log_out_forget_it(self):
        self.waits('Kolm')
        self.waits('Naktis')
        self.api.stop_finding(['Kolm'])
        self.reopen()
        self.running.discard('rekordbox.exe')
        self.over()
        self.assertEqual(self.order('1')[3:], ['Naktis.wav'])

        self.waits('Kolm')
        self.api.stop_finding()
        self.reopen()
        self.running.discard('rekordbox.exe')
        self.over()
        self.assertEqual(self.order('1')[3:], ['Naktis.wav'])

        self.waits('Kolm')
        with mock.patch.object(soulseek, 'forget_login'):
            self.api.log_out()
        self.reopen()
        self.running.discard('rekordbox.exe')
        self.over()
        self.assertEqual(self.order('1')[3:], ['Naktis.wav'])

    def test_playlist_gone_or_file_gone_or_changed(self):
        for case in ('gone', 'changed', 'playlist'):
            with self.subTest(case=case):
                path = self.waits('Kolm')
                self.api._adding.stop(forget=False)
                if case == 'playlist':
                    self.change("DELETE FROM djmdPlaylist WHERE ID = '1'")
                elif case == 'gone':
                    os.remove(path)
                else:
                    write(path, 16, seconds=3, seed=99)
                self.running.discard('rekordbox.exe')
                self.reopen()
                self.over()
                failed = [e for e in self.api.activity() if e['state'] == 'failed']
                want = dict(gone="isn't there anymore", changed='changed since you added it', playlist='playlist is not in your rekordbox library')[case]
                self.assertEqual((len(failed), files.load(settings.beside('waiting.json'))), (1, {}))
                self.assertIn(want, failed[0]['text'])
                self.reopen()
                self.over()
                self.assertEqual(len([e for e in self.api.activity() if e['state'] == 'failed']), 1, 'only written down once')
                files.write(settings.beside('activity.json'), '{}')

    def test_another_library_waits_for_its_own(self):
        self.waits('Kolm')
        other = os.path.join(self.tmp, 'other.db')
        with open(self.library, 'rb') as src, open(other, 'wb') as dst:
            dst.write(src.read())
        self.running.discard('rekordbox.exe')
        self.api._adding.stop(forget=False)
        with mock.patch.object(settings, 'load', lambda: dict(library=other)):
            self.reopen(clean=False)
            self.over()
            self.assertEqual((self.states(), bool(files.load(settings.beside('waiting.json')))), ({}, True))
        self.reopen(clean=False)
        self.over()
        self.assertEqual((self.order('1')[3:], files.load(settings.beside('waiting.json'))), (['Kolm.wav'], {}))

    def test_already_in_playlist_and_second_window(self):
        self.waits('Kolm')
        saved = files.load(settings.beside('waiting.json'))
        self.running.discard('rekordbox.exe')
        self.over()
        self.assertEqual(self.order('1')[3:], ['Kolm.wav'])
        # Simulate crash after replace.add before waiting.json was cleared (file kept at same path for collection-only)
        path = self.waits('Naktis', playlist=None)
        saved = files.load(settings.beside('waiting.json'))
        self.running.discard('rekordbox.exe')
        self.over()
        files.write(settings.beside('waiting.json'), json.dumps(saved))
        self.reopen()
        self.over()
        self.assertEqual(([e for e in self.api.activity() if e['state'] == 'failed'], files.load(settings.beside('waiting.json'))), ([], {}))

        # Second window: both load the same entry while rekordbox is open, only one adds it
        self.waits('Naktis', playlist='2')
        second = Api()
        self.addCleanup(second._adding.stop)
        second.library()
        self.until(lambda: second._adding.status().get('Naktis', {}).get('state') == 'rekordbox')
        self.running.discard('rekordbox.exe')
        self.over()
        self.until(lambda: second._adding._thread is None)
        self.assertEqual((self.order('2').count('Naktis.wav'), [e for e in self.api.activity() if e['state'] == 'failed']), (1, []))

    def test_never_moves_file_outside_new_files_and_ignores_damaged(self):
        outside = write(os.path.join(self.tmp, 'Outside.wav'), 16, seconds=2, seed=7)
        self.waits('Kolm')
        saved = files.load(settings.beside('waiting.json'))
        key, entry = next(iter(saved.items()))
        entry.update(file=outside, stamp=files.stamp(outside), folder=self.music)
        saved['bad'] = dict(path='Bad', library=5)
        files.write(settings.beside('waiting.json'), json.dumps(saved))
        self.running.discard('rekordbox.exe')
        self.reopen()
        self.over()
        self.assertEqual((os.path.isfile(outside), os.path.exists(os.path.join(self.music, 'Outside.wav')), self.order('1')[-1]),
                         (True, False, 'Outside.wav'))

    def test_later_search_without_file_keeps_waiting_file(self):
        self.waits('Kolm')
        self.reopen()
        self.api._soulseek()
        self.version('Kolm').update(state='', new='')
        self.running.discard('rekordbox.exe')
        self.over()
        self.assertEqual(self.order('1')[-1], 'Kolm.wav')

    def test_stop_during_persist_does_not_leave_entry(self):
        """Finding 1: stop() racing with _persist() never leaves a stopped entry in waiting.json."""
        self.running.add('rekordbox.exe')
        self.arrives('Kolm')
        in_save, go_on, real_save = threading.Event(), threading.Event(), self.api._adding._save

        def slow_save(*entries):
            in_save.set()
            go_on.wait(10)
            return real_save(*entries)

        with mock.patch.object(self.api._adding, '_save', slow_save):
            t = threading.Thread(target=lambda: self.add('Kolm', '1'))
            t.start()
            self.assertTrue(in_save.wait(10))
            stopper = threading.Thread(target=self.api.stop_finding)
            stopper.start()
            time.sleep(.05)
            go_on.set()
            t.join(10)
            stopper.join(10)
        self.assertEqual((self.states(), files.load(settings.beside('waiting.json'))), ({}, {}))

    def test_second_window_no_false_failure_when_file_moves(self):
        """Finding 2: Window 1 moves the fresh file to the playlist folder; Window 2 must not log a failure."""
        self.waits('Kolm', playlist='1')
        second = Api()
        self.addCleanup(second._adding.stop)
        second.library()
        self.until(lambda: second._adding.status().get('Kolm', {}).get('state') == 'rekordbox')
        self.running.discard('rekordbox.exe')
        self.over()
        self.until(lambda: second._adding._thread is None)
        self.assertEqual((self.order('1').count('Kolm.wav'), [e for e in self.api.activity() if e['state'] == 'failed'],
                          [e for e in second.activity() if e['state'] == 'failed']), (1, [], []))

    def test_waits_while_scan_is_running_failed_or_stopped(self):
        """Finding 3: failed or stopped scans keep the track waiting until a clean scan finishes."""
        self.waits('Kolm')
        self.api._adding.stop(forget=False)
        self.running.discard('rekordbox.exe')
        for problem in ('error', 'stopped'):
            with self.subTest(problem=problem):
                self.reopen(clean=False)
                if problem == 'error':
                    self.api._list.error = 'Read failed'
                else:
                    self.api._list.stop.set()
                self.looks()
                self.assertEqual((self.states(), bool(files.load(settings.beside('waiting.json')))), (dict(Kolm='waiting'), True))
                self.api._adding.stop(forget=False)
        self.reopen(clean=False)
        self.over()
        self.assertEqual((self.order('1')[-1], files.load(settings.beside('waiting.json'))), ('Kolm.wav', {}))

    def test_follow_refreshes_stamp_on_cross_drive_move(self):
        """Finding 4: cross-drive move changes mtime_ns; follow() refreshes stamp so it does not fail."""
        path = self.waits('Kolm')
        moved = os.path.join(self.home, 'Kolm-moved.wav')
        with self.api._replacing:               # like the app whenever it moves a file
            os.replace(path, moved)
            st = os.stat(moved)
            os.utime(moved, ns=(st.st_atime_ns, st.st_mtime_ns + 5_000_000_000))
            time.sleep(.1)                      # it looks at the file in between, and has to wait
            self.api._follow(path, moved)
        self.running.discard('rekordbox.exe')
        self.over()
        self.assertEqual((self.order('1')[-1], [e for e in self.api.activity() if e['state'] == 'failed']), ('Kolm-moved.wav', []))
