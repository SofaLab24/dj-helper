"""python -m unittest - better versions of tracks, from the search to the new file."""
import json
import os
import shutil
from unittest import mock

from soulseek import downloads, memory
from tests.pretend.soulseek import Finding, file


class Tracks(Finding):
    def test_only_the_first_artist_when_nobody_has_the_whole_name(self):
        self.has('a', line='ann song', name='Ann, Bob - Song.mp3')
        self.assertEqual(self.run_all('Ann & Bob - Song (feat. Carl)')['tracks'][0]['state'], 'found')
        self.assertEqual(self.world.what('search'), ['ann bob song feat carl', 'ann bob song', 'ann song'])

    def test_not_only_the_first_artist_without_a_length(self):
        """It could be another track, and nobody would notice."""
        self.has('a', line='ann song', name='Ann - Song.mp3')
        self.finder.start([dict(path='C:/x.mp3', search='Ann & Bob - Song', seconds=0)], 320, self.folder)
        self.assertTrue(self.finder._ended.wait(20))
        self.assertEqual((self.finder.status()['tracks'][0]['state'], self.world.what('search')), ('not found', ['ann bob song']))

    def test_nothing_happens_before_start(self):
        self.assertEqual(self.finder.status(), dict(state='idle', text='', until=0, total=0, searched=0, done=0, found=0,
                                                     downloading=0, tracks=[], better=False, new=[]))
        self.assertEqual(self.world.log, [])

    def test_found(self):
        self.has('anna')
        s = self.run_all('Artist - Song')
        new = os.path.join(self.folder, 'Artist - Song.mp3')
        self.assertEqual(s, dict(state='done', text='', until=0, total=1, searched=1, done=1, found=1, downloading=0, better=False, new=[], tracks=[
            dict(path='C:/Artist - Song.mp3', search='Artist - Song', state='found', text='MP3 320', new=new)]))
        self.assertEqual(self.files(), ['Artist - Song.mp3'])
        self.assertFalse(os.path.exists(os.path.join(self.folder, downloads.UNFINISHED)))

    def test_the_best_version_goes_first(self):
        self.world.answers['artist song'] = [file('Artist - Song.mp3', 'quick', speed=99), file('Artist - Song.wav', 'lossless', free=False)]
        self.run_all('Artist - Song')
        self.assertEqual(self.world.what('download'), ['lossless'])

    def test_mp3_first_for_a_small_playlist(self):
        self.has('mp3', 'other mp3')
        self.world.answers['artist song'] += self.lossless('wav')
        self.world.bad = {u: ('FAKE', 128) for u in ('mp3', 'other mp3')}
        self.run_all('Artist - Song', small=True)
        self.assertEqual(self.world.what('download'), ['mp3', 'other mp3', 'wav'])

    def test_lossless_files_become_an_aiff(self):
        for ending in ('flac', 'wav'):
            self.world.answers[f'artist {ending}'] = [file(f'Artist - {ending}.{ending}', ending)]
            t = self.run_all(f'Artist - {ending}')['tracks'][0]
            self.assertEqual((t['state'], t['text'], t['new']), ('found', 'AIFF lossless', os.path.join(self.folder, f'Artist - {ending}.aiff')))
        self.assertEqual(self.world.what('convert'), [('flac', '.aiff'), ('wav', '.aiff')])
        self.assertEqual(self.files(), ['Artist - flac.aiff', 'Artist - wav.aiff'])

    def test_an_aiff_stays_as_it_is(self):
        for ending in ('aif', 'aiff'):
            self.world.answers[f'artist {ending}'] = [file(f'Artist - {ending}.{ending}')]
            self.assertEqual(self.run_all(f'Artist - {ending}')['tracks'][0]['text'], 'AIFF lossless')
        self.assertEqual((self.world.what('convert'), self.files()), ([], ['Artist - aif.aif', 'Artist - aiff.aiff']))

    def test_a_small_playlist_gets_an_mp3_from_a_lossless_file(self):
        self.world.answers['artist song'] = [file('Artist - Song.aiff', 'aiff')]
        self.assertEqual(self.run_all('Artist - Song', small=True)['tracks'][0]['text'], 'MP3 320')
        self.assertEqual((self.world.what('convert'), self.files()), ([('aiff', '.mp3')], ['Artist - Song.mp3']))

    def test_the_next_one_when_a_file_can_not_be_converted(self):
        self.world.answers['artist song'] = self.lossless('broken', 'good')
        self.world.convert_fails = dict(broken='broken')
        self.assertEqual(self.run_all('Artist - Song')['tracks'][0]['state'], 'found')
        self.assertEqual((self.world.what('download'), self.files()), (['broken', 'good'], ['Artist - Song.aiff']))

    def test_the_disk_is_full_while_it_converts(self):
        self.world.answers['artist song'] = self.lossless('wav', 'other')
        self.world.convert_fails = dict(wav='full')
        s = self.run_all('Artist - Song')
        self.assertEqual((s['state'], s['text'], self.files()), ('problem', 'The disk is almost full.', []))

    def test_a_flac_from_before_is_not_taken_as_it_is(self):
        """An older version of the app kept it."""
        self.has('mp3')
        self.run_all('Artist - Song')
        old = self.saved()
        flac = os.path.join(self.folder, 'Old.flac')
        shutil.copyfile(os.path.join(self.folder, 'Artist - Song.mp3'), flac)
        old['tracks']['C:/Artist - Song.mp3']['new'] = flac
        with open(self.state, 'w', encoding='utf-8') as f:
            json.dump(old, f)
        self.world.time += memory.DAY
        self.assertNotEqual(self.run_all('Artist - Song', finder=self.opened())['tracks'][0]['new'], flac)
        self.assertTrue(os.path.exists(flac))

    def lossless(self, *users):
        return [file('Artist - Song.wav', u, size=200 + i, speed=100 - i) for i, u in enumerate(users)]

    def test_fake_lossless_files_leave_two_tries_for_mp3(self):
        self.has('mp3', 'other mp3', 'third mp3')
        self.world.answers['artist song'] += self.lossless(*'abcde')
        self.world.bad = {u: ('FAKE', 128) for u in [*'abcde', 'mp3', 'other mp3']}
        self.assertEqual(self.run_all('Artist - Song')['tracks'][0]['state'], 'only fakes')
        self.assertEqual(self.world.what('download'), ['a', 'b', 'c', 'mp3', 'other mp3'])

    def test_an_mp3_gets_its_turn_when_nobody_sends_a_lossless_file(self):
        self.has('mp3')
        self.world.answers['artist song'] += self.lossless(*'abcdefghijkl')
        self.world.nobody_sends = set('abcdefghijkl')
        self.assertEqual(self.run_all('Artist - Song')['tracks'][0]['state'], 'found')
        self.assertEqual(self.world.what('download'), [*'abcde', 'mp3'])

    def test_without_an_mp3_all_tries_are_for_lossless(self):
        self.has('mp3')
        self.world.answers['artist song'] += self.lossless(*'abcdef')
        self.world.bad = {u: ('FAKE', 128) for u in [*'abcdef', 'mp3']}
        self.run_all('Artist - Song')
        self.assertEqual(self.world.what('download'), ['a', 'b', 'c', 'mp3', 'd'])

    def test_fake_leads_to_the_next_one_without_a_new_search(self):
        self.has('fake', 'unsure', 'low', 'good')
        self.world.bad = dict(fake=('FAKE', 128), unsure=('CHECK', 320), low=('OK', 256))
        self.assertEqual(self.run_all('Artist - Song')['tracks'][0]['state'], 'found')
        self.assertEqual(self.world.what('download'), ['fake', 'unsure', 'low', 'good'])
        self.assertEqual(len(self.world.what('search')), 1)
        self.assertEqual([len(there) for there in self.world.what('check')], [1, 1, 1, 1], 'fakes are deleted right away')
        self.assertEqual(self.files(), ['Artist - Song.mp3'])

    def test_same_size_as_a_fake_goes_last_but_is_not_skipped(self):
        self.has('fake', 'same size', 'other')
        answers = self.world.answers['artist song']
        answers[1] = answers[1]._replace(size=answers[0].size)
        self.world.bad = dict(fake=('FAKE', 128), other=('FAKE', 128))
        self.assertEqual(self.run_all('Artist - Song')['tracks'][0]['state'], 'found')
        self.assertEqual(self.world.what('download'), ['fake', 'other', 'same size'])

    def test_gives_up_after_five(self):
        self.has(*'abcdefg')
        self.world.bad = {u: ('FAKE', 128) for u in 'abcdefg'}
        t = self.run_all('Artist - Song')['tracks'][0]
        self.assertEqual((t['state'], t['text']), ('only fakes', '5 not good enough'))
        self.assertEqual(self.world.what('download'), list('abcde'))
        self.assertEqual(self.files(), [])

    def test_a_cut_off_file_is_thrown_away(self):
        self.has('cut', 'whole')
        self.world.bad = dict(cut=('OK', 320, 201.6))
        self.assertEqual(self.run_all('Artist - Song')['tracks'][0]['state'], 'found')
        self.assertEqual((self.world.what('download'), self.files()), (['cut', 'whole'], ['Artist - Song.mp3']))

    def test_only_cut_off_files(self):
        self.has('a', 'b')
        self.world.bad = {u: ('OK', 320, 201.6) for u in 'ab'}
        t = self.run_all('Artist - Song')['tracks'][0]
        self.assertEqual((t['state'], t['text'], self.files()), ('only fakes', '2 not good enough', []))

    def test_player_can_refuse(self):
        self.has('a')
        t = self.run_all('Artist - Song', refuse=lambda r: 'too modern')['tracks'][0]
        self.assertEqual((t['state'], t['text']), ('not found', "1 won't play on your player"))

    def test_only_a_lossless_one_is_better_than_a_320(self):
        self.has('mp3')
        self.assertEqual(self.run_all('Artist - Song', lossless=True)['tracks'][0]['state'], 'not found')
        self.world.answers['other song'] = [f._replace(path=f.path.replace('Artist', 'Other')) for f in self.world.answers['artist song'] + self.lossless('fake', 'real')]
        self.world.bad = dict(fake=('FAKE', 320))
        self.assertEqual(self.run_all('Other - Song', lossless=True)['tracks'][0]['state'], 'found')
        self.assertEqual(self.world.what('download'), ['fake', 'real'])

    def test_an_mp3_with_the_name_of_a_wav_is_no_better_than_a_320(self):
        self.world.answers['artist song'] = self.lossless('mp3 inside', 'real')
        self.world.claims = {'mp3 inside': 'MP3 320'}
        self.assertEqual(self.run_all('Artist - Song', lossless=True)['tracks'][0]['text'], 'AIFF lossless')
        self.assertEqual(self.world.what('download'), ['mp3 inside', 'real'])

    def test_an_mp3_that_was_found_before_is_no_better_than_a_320(self):
        self.has('mp3')
        self.world.answers['artist song'] += self.lossless('real')
        self.run_all('Artist - Song', small=True)
        self.assertEqual(self.files(), ['Artist - Song.mp3'])
        self.assertEqual(self.run_all('Artist - Song', lossless=True)['tracks'][0]['text'], 'AIFF lossless')

    def test_a_lossless_one_that_the_player_refuses_is_no_better_than_a_320(self):
        self.world.answers['artist song'] = self.lossless('too modern', 'good')
        t = self.run_all('Artist - Song', lossless=True, refuse=lambda r: len(self.world.what('check')) == 1)['tracks'][0]
        self.assertEqual((t['state'], self.world.what('download')), ('found', ['too modern', 'good']))

    def test_a_long_folder_gets_short_names(self):
        self.folder = os.path.join(self.folder, 'x' * (188 - len(self.folder)))
        name = 'Artist - Song ' + 'very ' * 40
        for i in range(2):
            line = f'{name}{i}'
            self.world.answers[line.lower().replace(' - ', ' ')] = [file(f'{line}.mp3', f'u{i}')]
            self.assertLess(len(self.run_all(line)['tracks'][0]['new']), 260)
        self.assertEqual(len(self.files()), 2)

    def test_never_replaces_a_file(self):
        self.has('a')
        os.makedirs(self.folder)
        for name in ('Artist - Song.mp3', 'Artist - Song (2).mp3'):
            with open(os.path.join(self.folder, name), 'w') as f:
                f.write('mine')
        self.assertTrue(self.run_all('Artist - Song')['tracks'][0]['new'].endswith('Artist - Song (3).mp3'))
        with open(os.path.join(self.folder, 'Artist - Song.mp3')) as f:
            self.assertEqual(f.read(), 'mine')

    def test_second_search_only_when_nothing_fits(self):
        self.has('a')
        s = self.run_all('Artist - Song (Original Mix)', 'Artist - Other')
        self.assertEqual([t['state'] for t in s['tracks']], ['found', 'not found'])
        self.assertEqual(self.world.what('search'), ['artist song original mix', 'artist song', 'artist other'])

    def test_apostrophe(self):
        self.world.answers['artist don t'] = [file("Artist - Don't.mp3")]
        self.assertEqual(self.run_all("Artist - Don't")['tracks'][0]['state'], 'found')

    def test_full_disk(self):
        self.has('a')
        with mock.patch.object(shutil, 'disk_usage', return_value=mock.Mock(free=1000)):
            s = self.run_all('Artist - Song')
        self.assertEqual((s['state'], s['text']), ('problem', 'The disk is almost full.'))
