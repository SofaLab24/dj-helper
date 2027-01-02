"""python -m unittest - Same file everywhere: putting the best file of a track into every playlist, cues, Undo, and imported copies."""
import os
import unittest

from gig import convert, plan, run
from library import replace
from tests.pretend.gig import NEW, NOISE, Gig, goal
from tests.sounds import write


class SameEverywhere(Gig):
    def setUp(self):
        super().setUp()
        self.flac = self.add('Selma - Undertow.flac', 'flac', '1', '2')
        self.mp3 = self.add('Selma - Undertow.mp3', 'libmp3lame', '3', kbps=320)
        self.api.library()

    def run_same(self, tracks, place=None):
        self.assertEqual(self.api.same_everywhere(tracks, place), '')

    def test_flac_becomes_aiff_and_one_undo_takes_it_all_back(self):
        """FLAC in 1 and 2, MP3 in 3 -> AIFF in 1, 2 and 3. One Undo (also after reopening) puts both back."""
        self.run_same([[self.flac, [self.mp3]]])
        aiff = os.path.join(self.music, 'Selma - Undertow.aiff')
        self.assertTrue(os.path.isfile(aiff))
        self.assertEqual(self.order('1')[-1], 'Selma - Undertow.aiff')
        self.assertEqual(self.order('2')[-1], 'Selma - Undertow.aiff')
        self.assertEqual(self.order('3')[-1], 'Selma - Undertow.aiff')
        self.assertEqual([(e['what'], e['was'], e['now'], e['path']) for e in self.api.activity()], [('same', '2', '3', aiff)])
        self.assertTrue(self.api._list.rows[aiff]['many'])
        self.right()
        self.reopened()
        self.assertTrue(self.api._list.rows[aiff]['many'])
        self.api.undo(aiff, None)
        self.assertEqual(self.order('1')[-1], 'Selma - Undertow.flac')
        self.assertEqual(self.order('2')[-1], 'Selma - Undertow.flac')
        self.assertEqual(self.order('3')[-1], 'Selma - Undertow.mp3')
        self.assertEqual(self.api.activity(), [])
        self.assertFalse(os.path.isfile(aiff), 'AIFF moved back to Music\\DJ Helper')
        self.assertEqual(self.api._memory().tried(self.mp3), run.KEPT_BOTH)
        self.assertEqual(self.api._memory().tried(self.flac), '', 'converted winner is not marked You kept both')
        self.right()

    def test_grouped_undo_after_removing_new_file_from_one_playlist_in_rekordbox(self):
        """Finding 1: if the new file was removed from some playlists in rekordbox, Undo still finishes all changes in the group."""
        self.run_same([[self.flac, [self.mp3]]])
        aiff = os.path.join(self.music, 'Selma - Undertow.aiff')
        self.change("DELETE FROM djmdSongPlaylist WHERE PlaylistID IN ('1', '2') AND ContentID IN (SELECT ID FROM djmdContent WHERE FileNameL = 'Selma - Undertow.aiff')")
        self.reopened()
        rows = self.api.undo(aiff, None)
        self.assertIsInstance(rows, list)
        self.assertEqual(self.order('3')[-1], 'Selma - Undertow.mp3')
        self.assertEqual(self.api._list.changes.get(aiff, []), [])
        self.assertEqual(self.api.activity(), [])
        self.assertFalse(os.path.isfile(aiff))

    def test_existing_aiff_moves_nothing_and_closes_gap_when_playlist_has_both(self):
        """Winner is already AIFF in 1 and 2; MP3 is in 2 and 3 -> 2 has AIFF once, 3 has AIFF, Undo restores both."""
        aiff = self.add('Oru - Ferry.aiff', 'pcm_s16be', '1', '2')
        mp3 = self.add('Oru - Ferry.mp3', 'libmp3lame', '2', '3', kbps=320)
        self.api.library()
        before = self.orders()
        self.run_same([[aiff, [mp3]]])
        self.assertTrue(os.path.isfile(aiff))
        self.assertEqual(self.order('2').count('Oru - Ferry.aiff'), 1)
        self.assertNotIn('Oru - Ferry.mp3', self.order('2'))
        self.assertEqual(self.order('3')[-1], 'Oru - Ferry.aiff')
        self.assertFalse(self.api._list.rows[aiff]['many'])
        self.right()
        self.api.undo(aiff, ['2'])
        self.assertEqual((self.orders(), self.api.activity()), (before, []))
        self.assertTrue(os.path.isfile(aiff), 'existing AIFF stays in place')
        self.right()

    def test_imported_copy_for_a_gig_stays_as_it_is(self):
        """An imported copy playlist is hidden from the list and untouched by Same file everywhere."""
        aiff = self.add('Oru - Ferry.aiff', 'pcm_s16be', '1')
        mp3 = self.add('Oru - Ferry.mp3', 'libmp3lame', '3', kbps=320)
        folder = os.path.join(self.home, 'Sunday (CDJ-2000)')
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, 'Sunday (CDJ-2000).m3u8'), 'w', encoding='utf-8') as f:
            f.write(f'#EXTM3U\n{mp3}\n')
        self.change("INSERT INTO djmdPlaylist (ID, Name, Attribute, ParentID, Seq, rb_local_deleted, created_at, updated_at) SELECT 'copy1', 'Sunday (CDJ-2000)', 0, 'root', 9, 0, created_at, updated_at FROM djmdPlaylist WHERE ID = '3'",
                    "INSERT INTO djmdSongPlaylist (ID, PlaylistID, ContentID, TrackNo, rb_local_deleted, created_at, updated_at) SELECT 'cp1', 'copy1', 'Oru - Ferry.mp3', 1, 0, created_at, updated_at FROM djmdSongPlaylist LIMIT 1")
        self.api._copies()._save([dict(playlist='3', name='Sunday', kind='CDJ-2000', folder='Sunday (CDJ-2000)', when=1, deleted=False, asks=False, music=True, of=[mp3], files={}, plan={})])
        self.api.library()
        self.run_same([[aiff, [mp3]]])
        self.assertEqual(self.order('3')[-1], 'Oru - Ferry.aiff')
        self.assertEqual(self.order('copy1'), ['Oru - Ferry.mp3'])

    def test_cues_asks_and_other_tracks_go_on(self):
        """When a file leaving a playlist has more cues than the winner, it asks; Keep both remembers it and other tracks still finish."""
        aiff = self.add('Oru - Ferry.aiff', 'pcm_s16be', '1')
        mp3 = self.add('Oru - Ferry.mp3', 'libmp3lame', '3', kbps=320)
        self.cues('Oru - Ferry.mp3', 3)
        self.api.library()
        self.run_same([[aiff, [mp3]], [self.flac, [self.mp3]]])
        self.assertEqual(self.order('3')[-2:], ['Selma - Undertow.aiff', 'Oru - Ferry.mp3'])
        self.assertEqual(self.waits(), {'Oru - Ferry.aiff': 'same'})
        self.assertEqual(self.row(aiff)['text'], 'The MP3 has 3 cues')
        self.api.answer(mp3, 'keep')
        self.assertEqual(self.order('3')[-1], 'Oru - Ferry.mp3')
        self.assertEqual(self.api._memory().tried(mp3), run.SET)
        # On the last page of a gig, Run.__init__ shows "You kept both" and not "You kept the old one"
        with self.subTest('gig shows You kept both'):
            self.api._list.rows[mp3].update(verdict='FAKE', level=128)
            g = run.Run(self.api, dict(id='3', name='Sunday'), [self.api._list.rows[mp3]], goal())
            self.assertEqual(g.status()['tracks'][0]['text'], run.SET)

    def test_cues_answer_use_proceeds(self):
        aiff = self.add('Oru - Ferry.aiff', 'pcm_s16be', '1')
        mp3 = self.add('Oru - Ferry.mp3', 'libmp3lame', '3', kbps=320)
        self.cues('Oru - Ferry.mp3', 3)
        self.cues('Oru - Ferry.aiff', 1)
        self.api.library()
        self.run_same([[aiff, [mp3]]])
        self.assertEqual(self.waits(), {'Oru - Ferry.aiff': 'same'})
        self.api.answer(aiff, 'use')
        self.assertEqual(self.order('3')[-1], 'Oru - Ferry.aiff')

    def test_winner_with_at_least_as_many_cues_does_not_ask(self):
        aiff = self.add('Oru - Ferry.aiff', 'pcm_s16be', '1')
        mp3 = self.add('Oru - Ferry.mp3', 'libmp3lame', '3', kbps=320)
        self.cues('Oru - Ferry.aiff', 3)
        self.cues('Oru - Ferry.mp3', 3)
        self.api.library()
        self.run_same([[aiff, [mp3]]])
        self.assertEqual((self.waits(), self.order('3')[-1]), ({}, 'Oru - Ferry.aiff'))

    def test_missing_file_in_leaving_still_checks_cues_of_earlier_files(self):
        """Finding 2: a later file missing from rekordbox doesn't skip cues checks for earlier files."""
        aiff = self.add('Oru - Ferry.aiff', 'pcm_s16be', '1')
        mp3 = self.add('Oru - Ferry.mp3', 'libmp3lame', '2', kbps=320)
        wav = self.add('Oru - Ferry.wav', 'pcm_s16le', '3')
        self.cues('Oru - Ferry.mp3', 3)
        self.api.library()
        self.change("DELETE FROM djmdContent WHERE ID = 'Oru - Ferry.wav'")
        self.run_same([[aiff, [mp3, wav]]])
        self.assertEqual(self.waits(), {'Oru - Ferry.aiff': 'same'})
        self.assertEqual(self.row(aiff)['text'], 'The MP3 has 3 cues')

    def test_found_for_while_same_file_everywhere_asks(self):
        """Finding 3: Find new tracks says it waits for Same file everywhere, not an empty gig name."""
        aiff = self.add('Oru - Ferry.aiff', 'pcm_s16be', '1')
        mp3 = self.add('Oru - Ferry.mp3', 'libmp3lame', '3', kbps=320)
        self.cues('Oru - Ferry.mp3', 3)
        self.api.library()
        self.run_same([[aiff, [mp3]]])
        self.assertEqual(self.api._found_for(self.fake, aiff), 'Waits until Same file everywhere is finished')

    def test_cues_qualifies_leaving_file_when_format_matches_winner(self):
        """Finding 5: when winner and loser are both MP3, prompt says 'The fake MP3' or 'The old MP3', and status includes was."""
        good = self.add('Oru - Ferry.mp3', 'libmp3lame', '1', kbps=320)
        bad = self.add('Oru - Ferry (Old).mp3', 'libmp3lame', '2', kbps=128)
        self.cues('Oru - Ferry (Old).mp3', 3)
        self.api.library()
        self.api._list.rows[bad].update(verdict='FAKE', level=128, state='fake', bars='1')
        self.run_same([[good, [bad]]])
        self.assertEqual(self.row(good)['text'], 'The fake MP3 has 3 cues')
        self.assertEqual(self.row(good)['was'], '1')
        self.api.answer(good, 'keep')
        self.api.keep_both([bad])           # otherwise it doesn't ask again
        self.api._list.rows[bad].update(verdict='OK', level=320, state='good', bars='2')
        self.run_same([[good, [bad]]])
        self.assertEqual(self.row(good)['text'], 'The old MP3 has 3 cues')

    def test_undo_of_converted_passes_you_kept_both_to_original(self):
        """#130: when the converted track was marked 'You kept both', Undo passes that exact text to the original."""
        self.convert('1')
        aiff = os.path.join(self.music, 'Song.aiff')
        self.api._rest(aiff, run.KEPT_BOTH)
        self.api.undo(aiff, None)
        self.assertEqual(self.api._memory().tried(self.song), run.KEPT_BOTH)

    def test_rekordbox_open_waits_and_stop_keeps_finished(self):
        aiff = self.add('Oru - Ferry.aiff', 'pcm_s16be', '1')
        mp3 = self.add('Oru - Ferry.mp3', 'libmp3lame', '3', kbps=320)
        self.api.library()
        states = []

        def closed():
            if not states:
                states.append(self.api.getting_ready()['state'])
                self.running.discard('rekordbox.exe')
                return False
            return True

        self.running.add('rekordbox.exe')
        from unittest import mock
        with mock.patch.object(run, 'LOOK', .01), mock.patch.object(replace, 'is_closed', closed):
            self.run_same([[aiff, [mp3]]])
        self.assertEqual(self.order('3')[-1], 'Oru - Ferry.aiff')
        self.assertTrue(states)

    def test_same_track_answer_is_in_versions_said_and_can_be_taken_back(self):
        import time
        a = self.add('Twin - A.mp3', 'libmp3lame', '1', kbps=320)
        b = self.add('Twin - A (Original Mix).mp3', 'libmp3lame', '2', kbps=320)
        self.other = True
        self.api.library()
        while (v := self.api.versions())['working']:
            time.sleep(.02)
        pair = v['asks'][0]['pair']
        self.assertEqual(self.api.same_track(pair, 'same'), '')
        v = self.api.versions()
        self.assertEqual([(s['pair'], s['what']) for s in v['said']], [(pair, 'same')])
        self.assertEqual(self.api.same_track(pair, ''), '')
        v = self.api.versions()
        self.assertEqual(v['said'], [])
        self.assertIn(pair, [a['pair'] for a in v['asks']])


if __name__ == '__main__':
    unittest.main()
