"""python -m unittest - what a playlist needs: what happens to each track, and how large it gets."""
import os
import threading
import unittest
from unittest import mock

import settings
import soulseek
from check import players
from check import realquality as q
from gig import plan
from tests.gig.test_one_playlist import CDJ, RATE
from tests.gig.world import NEW, Gig, goal, track


class Results(unittest.TestCase):
    def result(self, kind='WAV', verdict=q.OK, level=320, bits=16, rate=RATE, **more):
        lossless = kind in ('WAV', 'AIFF', 'FLAC')
        problems = players.problems(kind, dict(OGG='ogg', AIFF='aiff').get(kind, kind.lower()), rate, bits if lossless else 0)
        return {**q.result('x', verdict), 'claims': f'{kind} lossless' if lossless else f'{kind} 320', 'level': level, 'problems': problems, **more}


class Rules(Results):
    """What happens to a track."""

    def test_the_table(self):
        small, good, old = goal('MP3 320'), goal(player=NEW), goal()
        for name, r, *wanted in (
                #                                                     MP3 320  CDJ-3000  CDJ-2000
                ('MP3', self.result('MP3'), '', '', ''),
                ('WAV', self.result(), 'mp3', '', ''),
                ('FLAC', self.result('FLAC'), 'mp3', '', 'aiff'),
                ('32-bit WAV', self.result(bits=32), 'mp3', 'aiff', 'aiff'),
                ('OGG', self.result('OGG'), 'find', 'find', 'find'),
                ('fake', self.result(verdict=q.FAKE, level=128), 'find', 'find', 'find'),
                ('fake FLAC', self.result('FLAC', q.FAKE, 128), 'find', 'find', 'find'),
                ('honest 192k', self.result('MP3', level=192), 'find', 'find', 'find'),
                ('cut off', self.result(stops=100), 'find', 'find', 'find'),
                ('gone', self.result(verdict=q.MISSING), 'find', 'find', 'find'),
                ('unreadable', self.result(verdict=q.ERROR), 'find', 'find', 'find'),
                ('fake WAV worth 320', self.result(verdict=q.FAKE), 'mp3', '', ''),
                ('fake FLAC worth 320', self.result('FLAC', q.FAKE), 'mp3', '', 'aiff'),
                ('fake that nobody knows', self.result(verdict=q.FAKE, level=0), 'find', 'find', 'find'),
                ('not sure', self.result('MP3', q.CHECK, 160), 'ask', 'ask', 'ask'),
                ('not sure, but worth 320', self.result('MP3', q.CHECK), '', '', ''),
                ('not sure, but worth 320', self.result('FLAC', q.CHECK), 'mp3', '', 'aiff'),
                ('not sure, and refused', self.result('FLAC', q.CHECK, 0), 'ask', 'ask', 'ask'),
                ('not sure, and cut off', self.result(verdict=q.CHECK, stops=100), 'find', 'find', 'find'),
                ('could not be converted', self.result('FLAC', broken=True), 'find', '', 'find')):
            self.assertEqual([plan.what(r, g) for g in (small, good, old)], wanted, name)

    def test_an_upgrade(self):
        """Bad tracks get a better one, and a good MP3 a lossless one. What was found or has no better one is finished."""
        up, mp3, fake = goal(plan.UPGRADE), self.result('MP3'), self.result(verdict=q.FAKE, level=128)
        for name, r, wanted, more in (
                ('good MP3', mp3, 'find', {}),
                ('good MP3 that was found', mp3, '', dict(found=True)),
                ('good MP3 that nobody has lossless', mp3, '', dict(none=True)),
                ('good WAV', self.result(), '', {}),
                ('good FLAC that the player refuses', self.result('FLAC'), '', {}),
                ('not sure', self.result('MP3', q.CHECK), '', {}),
                ('fake', fake, 'find', {}),
                ('fake that was found', fake, 'find', dict(found=True)),
                ('fake that nobody has better', fake, '', dict(none=True)),
                ('honest 192k', self.result('MP3', level=192), 'find', {})):
            self.assertEqual(plan.what(r, up, **more), wanted, name)

    def test_the_mark_and_the_gig(self):
        """Two questions: a WAV that sounds like a 320 is a fake, and good enough."""
        for kind in ('WAV', 'FLAC', 'MP3'):
            for verdict, mark, bad in ((q.FAKE, 'fake', 'find'), (q.CHECK, 'unsure', 'ask')):
                for level, wanted in ((320, ''), (192, bad), (0, bad)):
                    r = self.result(kind, verdict, level)
                    self.assertEqual((q.state(r), plan.what(r, goal(player=NEW))), (mark, wanted), (kind, verdict, level))
                self.assertEqual(plan.what(self.result(kind, verdict, 320, said='fake'), goal(player=NEW)), 'find', 'the owner heard it')

    def test_an_upgrade(self):
        up = plan.upgrade(dict(player=CDJ), True)
        self.assertEqual((up['into'], up['player'], plan.upgrade({}, False)['into']), ('here', CDJ, 'loose'))
        for wanted, r in (('find', self.result(verdict=q.FAKE)), ('find', self.result('MP3', level=192)), ('find', self.result(stops=9)), ('find', self.result(verdict=q.MISSING)),
                          ('', self.result(verdict=q.CHECK, level=128)), ('', self.result()), ('', self.result(bits=32)), ('', self.result('FLAC'))):
            self.assertEqual(plan.what(r, up), wanted, 'and nothing is converted')
        self.assertEqual(plan.what(self.result(verdict=q.FAKE), up, none=True), '')

    def test_it_might_not_play(self):
        r = {**self.result(), 'problems': players.problems('WAV', 'wav', RATE, 16, True)}
        self.assertEqual([plan.what(r, goal(sound)) for sound in ('320+', 'MP3 320')], ['aiff', 'mp3'])

    def test_every_player(self):
        self.assertEqual(plan.what(self.result('FLAC'), goal(player='')), 'aiff')

    def test_what_the_owner_said(self):
        for verdict in (q.CHECK, q.FAKE):
            r = self.result('FLAC', verdict, 160)
            good, fake = {**r, 'said': 'good'}, {**r, 'said': 'fake'}
            self.assertEqual([plan.what(good, g) for g in (goal('MP3 320'), goal(player=NEW), goal())], ['mp3', '', 'aiff'], verdict)
            self.assertEqual(plan.what(fake, goal()), 'find', verdict)
            self.assertEqual(plan.what({**good, 'stops': 9}, goal()), 'find', verdict)
            self.assertEqual([plan.what(x, plan.upgrade({}, True)) for x in (good, fake)], ['', 'find'], verdict)

    def test_nobody_has_a_better_one(self):
        for name, r, *wanted in (('fake FLAC', self.result('FLAC', q.FAKE, 128), '', 'mp3', 'aiff'),
                                 ('fake WAV', self.result(verdict=q.FAKE, level=128), '', 'mp3', ''),
                                 ('fake MP3', self.result('MP3', q.FAKE, 128), '', '', ''),
                                 ('OGG', self.result('OGG'), 'mp3', 'mp3', 'mp3'),
                                 ('gone', self.result(verdict=q.MISSING), '', '', ''),
                                 ('can not be converted', self.result('FLAC', q.FAKE, broken=True), '', '', '')):
            self.assertEqual([plan.what(r, g, none=True) for g in (goal(player=NEW), goal('MP3 320'), goal())], wanted, name)


class Lossless(Results):
    """What happens to a track when all of them should be lossless."""
    OLD, NEW_ONE = goal('Lossless'), goal('Lossless', NEW)

    def test_the_table(self):
        for name, r, *wanted in (
                #                                                                  CDJ-2000  CDJ-3000, and the same when nobody has it
                ('MP3 320', self.result('MP3'), 'find', 'find', '', ''),
                ('MP3 192', self.result('MP3', level=192), 'find', 'find', '', ''),
                ('OGG', self.result('OGG'), 'find', 'find', 'mp3', 'mp3'),
                ('fake WAV worth 320', self.result(verdict=q.FAKE), 'find', 'find', '', ''),
                ('WAV', self.result(), '', '', '', ''),
                ('AIFF', self.result('AIFF'), '', '', '', ''),
                ('FLAC', self.result('FLAC'), 'aiff', '', 'aiff', ''),
                ('32-bit WAV', self.result(bits=32), 'aiff', 'aiff', 'aiff', 'aiff'),
                ('not sure, FLAC', self.result('FLAC', q.CHECK), 'ask', 'ask', 'aiff', ''),
                ('not sure, MP3', self.result('MP3', q.CHECK, 160), 'find', 'find', '', ''),
                ('said good, FLAC', self.result('FLAC', q.CHECK, 160, said='good'), 'aiff', '', 'aiff', ''),
                ('said good, MP3', self.result('MP3', q.CHECK, 160, said='good'), 'find', 'find', '', ''),
                ('said fake, FLAC', self.result('FLAC', said='fake'), 'find', 'find', 'aiff', ''),
                ('cut off', self.result(stops=100), 'find', 'find', '', ''),
                ('not sure, and cut off', self.result(verdict=q.CHECK, stops=100), 'find', 'find', '', ''),
                ('gone', self.result(verdict=q.MISSING), 'find', 'find', '', ''),
                ('unreadable', self.result(verdict=q.ERROR), 'find', 'find', '', ''),
                ('could not be converted', self.result('FLAC', broken=True), 'find', '', '', '')):
            self.assertEqual([plan.what(r, g, none) for none in (False, True) for g in (self.OLD, self.NEW_ONE)], wanted, name)

    def test_what_was_found_always_becomes_an_aiff(self):
        for name, r, wanted in (('FLAC', self.result('FLAC'), 'aiff'), ('24-bit FLAC', self.result('FLAC', bits=24), 'aiff'), ('WAV', self.result(), 'aiff'),
                                ('AIFF', self.result('AIFF'), ''), ('MP3 320', self.result('MP3'), ''), ('MP3 192', self.result('MP3', level=192), 'find'), ('fake MP3', self.result('MP3', q.FAKE, 320, said='fake'), 'find'),
                                ('not sure, MP3', self.result('MP3', q.CHECK), 'find'), ('OGG', self.result('OGG'), 'find'), ('cut off', self.result('MP3', stops=9), 'find'), ('fake FLAC', self.result('FLAC', q.FAKE), 'find'),
                                ('not sure', self.result('FLAC', q.CHECK), 'find'), ('could not be converted', self.result('FLAC', broken=True), 'find')):
            self.assertEqual([plan.what(r, g, found=True) for g in (self.OLD, self.NEW_ONE)], [wanted] * 2, name)
        self.assertEqual(plan.what(self.result('FLAC'), goal(player=NEW), found=True), '', 'only for lossless')

    def test_what_ends_the_search(self):
        for name, r, *wanted in (('FLAC', self.result('FLAC'), True, True), ('MP3 320', self.result('MP3'), False, True), ('fake FLAC', self.result('FLAC', q.FAKE, 128), False, False)):
            self.assertEqual([plan.settles(r, g) for g in (self.OLD, goal())], wanted, name)

    def test_what_the_copy_is_called(self):
        self.assertEqual([plan.kind(goal(sound, player)) for sound in ('Lossless', '320+') for player in (CDJ, '')],
                         ['CDJ-2000 lossless', 'lossless', 'CDJ-2000', 'every CDJ and XDJ'])

    def test_it_is_remembered(self):
        self.assertEqual(plan.goal(dict(goals={'1': self.OLD}), '1'), self.OLD)


class Goals(unittest.TestCase):
    def test_each_playlist_has_its_own(self):
        settings = dict(player=CDJ, goal=goal('MP3 320'), goals={'1': goal(player=NEW)})
        self.assertEqual(plan.goal(settings, '1'), goal(player=NEW))
        self.assertEqual(plan.goal(settings, '2'), goal('MP3 320'), 'the last one that was used')
        self.assertEqual(plan.goal(settings, '1', dict(into='here')), goal(player=NEW, into='here'))
        self.assertEqual(plan.goal(dict(player=CDJ), '1'), goal())

    def test_lossless_is_chosen_for_each_playlist(self):
        settings = dict(goal=goal('Lossless', NEW, 'here'), goals={'1': goal('Lossless')})
        self.assertEqual(plan.goal(settings, '1'), goal('Lossless'))
        self.assertEqual(plan.goal(settings, '2'), goal('320+', NEW, 'here'), 'the rest of the last choice stays')
        self.assertEqual(plan.goal(settings, '2', dict(sound='Lossless')), goal('Lossless', NEW, 'here'))

    def test_damaged_settings(self):
        self.assertEqual(plan.goal(dict(goal=5, goals=[], player='x'), '1', dict(sound='x', player=[], into=None)), goal(player=''))


class SizeAndTime(unittest.TestCase):
    """With 8 workers, and half of them count: a track is not converted at full speed."""

    def setUp(self):
        workers = mock.patch.object(q, 'WORKERS', 8)
        workers.start()
        self.addCleanup(workers.stop)
        self.mp3 = track('MP3 320', 300, size=12_345_678, path='good.mp3')
        self.wav = track('WAV lossless', 2400, bits=16, size=1, path='a.wav')
        self.fake = track('MP3 320', 100, q.FAKE, 128, size=1, path='fake.mp3')
        self.old = track('MP3 320', 100, q.FAKE, 128, size=1, path='old.mp3')

    def plan(self, *tracks, sound='MP3 320', **found):
        """found: the better version of old.mp3"""
        p = plan.playlist(tracks, goal(sound), {'old.mp3': found.get('better')}.get)
        return [t['do'] for t in p['tracks']], p['size'], p['seconds']

    def test_one_of_each_as_mp3(self):
        flac = track('FLAC lossless', 4000, bits=16, size=1)
        # an MP3 320 has 40,000 bytes a second. 20 s for the search, 60 for the login, and .015 s of work for each of 6400 s, by 4 at a time
        self.assertEqual(self.plan(self.mp3, self.wav, self.fake, self.old, better=flac),
                         (['', 'mp3', 'find', 'find'], 12_345_678 + 96_000_000 + 4_000_000 + 160_000_000, 20 + 60 + 24))

    def test_one_of_each_as_aiff(self):
        wav = track('WAV lossless', 6000, rate=96000, bits=24, size=1, path='b.wav', problems=players.problems('WAV', 'wav', 96000, 24))
        flac = track('FLAC lossless', 10000, bits=16, size=1, problems=players.problems('FLAC', 'flac', RATE, 16))
        # 48,000 x 3 bytes x 2 channels, then 44,100 x 2 x 2 for the others. .002 s of work for each of 16,000 s, by 4 at a time
        self.assertEqual(self.plan(self.mp3, wav, self.fake, self.old, sound='320+', better=flac),
                         (['', 'aiff', 'find', 'find'], 12_345_678 + 6000 * 288_000 + 100 * 176_400 + 10_000 * 176_400, 20 + 60 + 8))

    def test_only_converting_needs_no_login(self):
        self.assertEqual(self.plan(self.wav), (['mp3'], 96_000_000, 9))

    def test_only_one_search(self):
        self.assertEqual(self.plan(self.fake), (['find'], 4_000_000, 80))

    def test_a_better_one_that_goes_along_as_it_is(self):
        self.assertEqual(self.plan(self.old, better=track('MP3 320', 100, size=777)), (['find'], 777, 0))

    def test_what_was_found_is_no_use_for_this_goal(self):
        self.assertEqual(self.plan(self.old, better=track('MP3 320', 500, q.FAKE, 128, size=777)), (['find'], 4_000_000, 80))

    def test_as_lossless(self):
        flac = track('FLAC lossless', 10000, bits=16, size=1)
        self.assertEqual(self.plan(self.mp3, self.old, sound='Lossless', better=flac),
                         (['find', 'find'], 300 * 176_400 + 10_000 * 176_400, 20 + 60 + 5), 'the one that was found is only converted')
        for no in (track('MP3 320', 100, size=777), track('FLAC lossless', 100, q.CHECK, size=777)):
            self.assertEqual(self.plan(self.old, sound='Lossless', better=no), (['find'], 17_640_000, 80), 'it has to be searched again')

    def test_a_track_of_unknown_length_counts_as_six_minutes(self):
        self.assertEqual(self.plan({**self.fake, 'seconds': 0})[1], 14_400_000)

    def test_a_pc_with_one_worker(self):
        with mock.patch.object(q, 'WORKERS', 1):
            self.assertEqual(self.plan(self.wav)[2], 36, 'it is not faster than one, and not slower')


class Turned(unittest.TestCase):
    """The result for a converted file, without reading it."""

    def check(self, r, path, **wanted):
        made = plan.turned(r, path)
        self.assertEqual({k: made[k] for k in wanted}, wanted)
        self.assertEqual((made['path'], made['problems'], made['seconds']), (path, [], 100), 'it plays everywhere, and is as long as before')

    def test_as_aiff(self):
        high = track('WAV lossless', 100, rate=96000, bits=24, problems=players.problems('WAV', 'wav', 96000, 24))
        self.check(high, 'a.aiff', claims='AIFF lossless', bits=24, rate=48000, channels=2, kbps=2304)
        self.check(track('WAV lossless', 100, bits=16), 'a.aiff', bits=16, rate=44100, channels=2, kbps=1411)
        self.check(track('WAV lossless', 100, bits=16, channels=1), 'a.aiff', channels=1, kbps=706)
        self.check(track('WAV lossless', 100, rate=48000, bits=24, channels=6), 'a.aiff', channels=2, kbps=2304)

    def test_as_mp3(self):
        good, fake = track('WAV lossless', 100, q.FAKE, 320, bits=16), track('WAV lossless', 100, q.FAKE, 128, bits=16)
        self.check(good, 'a.MP3', claims='MP3 320', kbps=320, bits=0, verdict=q.OK, level=320)
        self.check(fake, 'a.mp3', claims='MP3 320', kbps=320, bits=0, verdict=q.FAKE, level=128)

    def test_a_fake_stays_one_as_aiff(self):
        self.check(track('WAV lossless', 100, q.FAKE, 320, bits=16), 'a.aiff', verdict=q.FAKE, level=320)


class Planning(Gig):
    def test_each_track_and_the_size(self):
        p = self.api.plan('1', goal())
        self.assertEqual({os.path.basename(t['path']): t['do'] for t in p['tracks']}, {'Good.wav': '', 'Song.wav': 'aiff', 'gone.mp3': 'find', 'Fake.flac': 'find'})
        rows = self.api._list.rows
        self.assertEqual(p['size'], os.path.getsize(self.good) + int(rows[self.song]['seconds'] * RATE * 3) + 360 * 176400 + int(rows[self.fake]['seconds'] * 176400))
        self.assertEqual((self.finder.asked, self.converted, os.path.exists(self.home)), ([], [], False))
        self.assertGreater(p['seconds'], 2 * soulseek.SEARCH_GAP)

    def test_mp3(self):
        p = self.api.plan('1', goal('MP3 320'))
        rows = self.api._list.rows
        self.assertEqual(p['size'], sum(int((rows[f]['seconds'] or 360) * 40000) for f in (self.good, self.song, self.gone, self.fake)))
        self.assertEqual([t['do'] for t in p['tracks']], ['mp3', 'mp3', 'find', 'find'])

    def test_twice_in_the_playlist(self):
        self.change("UPDATE djmdSongPlaylist SET ContentID = '11' WHERE ID = '1-3'")
        self.api.library()
        self.assertEqual([os.path.basename(t['path']) for t in self.api.plan('1', goal())['tracks']], ['Good.wav', 'Song.wav', 'Fake.flac'])

    def test_what_was_found_already(self):
        before = self.api.plan('1', goal())
        self.ready()
        p = self.api.plan('1', goal())
        self.assertEqual(before['seconds'] - p['seconds'], soulseek.SEARCH_GAP)
        with mock.patch.object(q, 'scan', side_effect=AssertionError('it read a file')):
            self.assertEqual(self.api.plan('1', goal()), p)

    def test_the_size_of_what_was_found_already(self):
        """It goes along as it is. When the file isn't what was checked, it has to be looked for again."""
        before = self.api.plan('1', goal(player=NEW))
        self.ready(player=NEW)
        new, checked = os.path.join(self.home, 'Better.flac'), self.api._checked.tracks()
        looked_for = int(self.api._list.rows[self.fake]['seconds'] * 176400)
        self.assertEqual(self.api.plan('1', goal(player=NEW))['size'], before['size'] - looked_for + os.path.getsize(new))
        known = checked.pop(new)
        self.assertEqual(self.api.plan('1', goal(player=NEW)), before, 'never checked')
        checked[new] = known
        os.utime(new, (1, 1))
        self.assertEqual(self.api.plan('1', goal(player=NEW)), before, 'changed since then')
        os.remove(new)
        self.assertEqual(self.api.plan('1', goal(player=NEW)), before, 'gone')

    def test_the_goal_is_remembered_when_it_starts(self):
        self.api.plan('1', goal('MP3 320'))
        self.assertEqual(self.api.plan('1')['goal'], goal(player=''), 'only looked at')
        self.ready(sound='MP3 320')
        self.ready('3', player=NEW)
        self.reopened()
        self.assertEqual([self.api.plan(p)['goal'] for p in '123'], [goal('MP3 320'), goal(player=NEW), goal(player=NEW)])

    def test_a_goal_that_can_not_be_remembered_does_not_stop_it(self):
        with mock.patch.object(settings, 'save', side_effect=OSError('in use')):
            self.assertEqual(self.ready('3')['state'], 'done')

    def test_without_a_login(self):
        self.login = None
        self.assertEqual(len(self.api.plan('1', goal())['tracks']), 4)
        self.assertEqual(self.api.get_ready('1', goal()), 'login')
        self.assertEqual(self.api.getting_ready(), dict(state='idle'))
        self.assertEqual(self.ready('3')['state'], 'done', 'nothing has to be found')

    def test_not_while_the_library_is_being_changed(self):
        said = []
        with self.api._replacing:
            asked = threading.Thread(target=lambda: said.append(self.api.get_ready('1', goal())), daemon=True)
            asked.start()
            asked.join(5)
            self.assertEqual(said, ['DJ Helper is busy with your library. Try again in a moment'], 'it says so right away')
        self.assertEqual(self.api.getting_ready(), dict(state='idle'))

    def test_skip_the_login(self):
        self.login = None
        self.assertEqual(self.api.get_ready('1', goal(), True), '')
        self.assertEqual((self.api.getting_ready()['state'], self.names(), self.finder.asked), ('done', ['Good.wav', 'Song.aiff', 'Fake.aiff'], []))
        self.assertEqual(self.row(self.fake)['text'], 'Not searched, because you pressed Skip')

    def test_a_check_that_was_stopped(self):
        del self.api._list.rows[self.good]
        for answer in (self.api.plan('1', goal()), self.api.get_ready('1', goal())):
            self.assertIn('only checked in part', answer)


if __name__ == '__main__':
    unittest.main()
