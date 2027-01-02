"""python -m unittest - deleting a copy of a playlist: what may go, and what stays whatever happens."""
import _winapi
import json
import os
import shutil
import threading
from unittest import mock

import mutagen

from gig import convert, copies
from tests.pretend import library
from tests.sounds import Case, content, mark


class Originals(Case):
    def test_they_are_never_changed(self):
        paths = [self.encoded('a.flac', 'flac'), self.wav('b.wav'), self.encoded('c.mp3', 'libmp3lame')]
        t = mutagen.File(paths[0])
        t['title'] = 'x'
        t.save()

        def look():
            return [(content(p), os.stat(p).st_mtime_ns) for p in paths]
        before = look()
        for kind in (copies.SMALL, 'CDJ-2000'):
            self.make(*paths, kind=kind, player='CDJ-2000')
            self.assertEqual(self.copies.delete(f'Friday ({kind})'), {})
        self.assertEqual((look(), sorted(os.listdir(self.music))), (before, ['a.flac', 'b.wav', 'c.mp3']))


class Deleting(Case):
    """Only what DJ Helper converted itself, whatever the memory says."""

    def setUp(self):
        super().setUp()
        self.make(self.wav('a.wav'), self.wav('b.wav'))
        self.other = library.sound(self.path('other.mp3'))
        self.others = self.path('others')
        shutil.copytree(self.folder(), self.others)

    def delete(self):
        """-> what stays, after making sure that nothing else is gone"""
        stay = self.copies.delete('Friday (MP3 320)')
        self.assertEqual(sorted(os.listdir(self.music)), ['a.wav', 'b.wav', 'other.mp3', 'others'])
        self.assertEqual(len(os.listdir(self.others)), 3)
        return stay and {why: sorted(names) for why, names in stay.items()}

    def test_all_of_it(self):
        self.assertEqual((self.delete(), self.there(), self.copies.rows()), ({}, None, []))
        self.assertIsNone(self.copies.delete('Friday (MP3 320)'), 'it is gone already')

    def test_what_the_owner_put_into_the_folder_stays(self):
        library.sound(self.folder('mine.mp3'))
        library.sound(self.folder('inside', 'a.mp3'))
        self.assertEqual((self.delete(), self.there()), ({}, ['inside', 'mine.mp3']))
        self.assertEqual(self.copies.rows(), [])

    def test_a_file_whose_original_is_gone_stays(self):
        os.rename(self.path('a.wav'), self.path('others/a.wav'))
        self.assertEqual(self.copies.delete('Friday (MP3 320)'), dict(original=['a.mp3']))
        self.assertEqual((self.there(), [r['tracks'] for r in self.copies.rows()]), (['Friday (MP3 320).m3u8', 'a.mp3'], [1]))
        os.rename(self.path('others/a.wav'), self.path('a.wav'))
        self.assertEqual((self.delete(), self.there()), ({}, None), 'once it is back')

    def test_an_empty_original_is_as_good_as_gone(self):
        open(self.path('a.wav'), 'w').close()
        self.assertEqual(self.delete(), dict(original=['a.mp3']))

    def test_a_file_in_use_stays(self):
        with open(self.folder('a.mp3'), 'rb'):
            self.assertEqual(self.delete(), dict(used=['a.mp3']))
        self.assertEqual((self.delete(), self.there()), ({}, None))

    def test_names_that_lead_out_of_the_folder(self):
        was = [self.path('a.wav'), 1, 1]
        for name in (self.other, self.other.replace('\\', '/'), r'..\..\..\Music\other.mp3', '../../../Music/other.mp3', r'\Music\other.mp3',
                     rf'\\?\{self.other}', self.other[:2] + 'other.mp3', r'.\a.mp3', '..', '', 'a.mp3:x.mp3', 'a.mp3 ', None):
            self.remember(files={name: was})
            self.assertEqual(self.delete(), {}, name)
            self.assertEqual(self.there(), ['a.mp3', 'b.mp3'], name)
            self.remember(files={}, deleted=False)

    def test_folders_that_are_somewhere_else(self):
        files = self.remembered()[0]['files']
        for folder in (self.others, r'..\..\Music\others', '../../Music/others', '..', '.', '', 'C:', None, 5):
            self.remember(folder=folder, files=files, deleted=False)
            self.assertIsNone(self.copies.delete(folder), folder)
            self.delete()
            self.assertEqual(self.copies.rows(), [])
            self.assertEqual(len(self.there()), 3)
            with open(self.memory, 'w', encoding='utf-8') as f:
                json.dump(dict(copies=[dict(folder=folder, files=files)]), f)

    def test_a_folder_that_is_a_link(self):
        shutil.rmtree(self.folder())
        _winapi.CreateJunction(self.others, self.folder())
        self.assertEqual(self.copies.rows(), [])
        self.assertEqual(self.delete(), dict(odd=['a.mp3', 'b.mp3']))
        os.rmdir(self.folder())

    def test_a_file_that_is_the_original(self):
        """Then it's the only one there is."""
        for original in (self.folder('a.mp3'), self.folder('b.mp3'), self.folder().upper() + r'\.\A.MP3', self.tmp + r'\Music\..\Downloads\DJ Helper\Friday (MP3 320)\a.mp3'):
            self.remember(files={'a.mp3': [original, 1, 1]})
            self.assertEqual(self.delete(), dict(original=['a.mp3']), original)

    def test_a_hard_link_to_the_original(self):
        os.remove(self.folder('a.mp3'))
        os.link(self.path('a.wav'), self.folder('a.mp3'))
        self.assertEqual(self.delete(), dict(original=['a.mp3']))

    def test_originals_that_are_nothing(self):
        for original in ('', 'a.wav', self.music, r'\\nobody\there.wav:x'):
            self.remember(files={'a.mp3': [original, 1, 1]})
            self.assertEqual(self.delete(), dict(original=['a.mp3']), original)

    def test_a_folder_called_like_a_track(self):
        os.remove(self.folder('a.mp3'))
        library.sound(self.folder('a.mp3', 'mine.wav'))
        self.assertEqual(self.delete(), dict(odd=['a.mp3']))
        self.assertTrue(os.path.exists(self.folder('a.mp3', 'mine.wav')))

    def test_files_of_another_type(self):
        """A copy as MP3 never has a WAV or an AIFF in it."""
        for name in ('mine.wav', 'mine.aiff'):
            library.sound(self.folder(name))
            self.remember(files={name: [self.path('a.wav'), 1, 1]}, deleted=False)
            self.assertEqual(self.delete(), {})
            self.assertIn(name, self.there())

    def test_the_memory_of_an_older_version(self):
        old = self.remembered()[0]
        del old['asks']
        with open(self.memory, 'w', encoding='utf-8') as f:
            json.dump(dict(copies=[old]), f)
        self.assertEqual([c['state'] for c in self.copies.rows()], [''])

    def test_a_damaged_memory(self):
        for text in ('', '{', '[]', '5', '{"copies": 5}', '{"copies": [5, null, {}]}', '{"copies": [{"folder": "Friday (MP3 320)", "files": {"a.mp3": 5, "b.mp3": [1, 2, 3]}}]}'):
            with open(self.memory, 'w') as f:
                f.write(text)
            self.copies.rows()
            self.copies.without({}, [])
            self.delete()
            self.assertEqual(self.there()[-2:], ['a.mp3', 'b.mp3'], text)

    def test_an_edited_plan(self):
        """What is taken back after the PC went off goes by the same rules."""
        library.sound(self.path('other.mp3.part'))
        self.remember(plan={r'..\..\..\Music\other.mp3': [self.path('a.wav'), 1, 1], 'a.mp3': [self.path('a.wav'), 1, 1]})
        self.copies.rows()
        os.remove(self.path('other.mp3.part'))      # fails when it was deleted
        self.assertEqual(len(self.there()), 3)


class Overwritten(Case):
    """The owner or another program changed a converted file. same says whether it still sounds like its original."""
    name = 'Friday (MP3 320)'

    def setUp(self):
        super().setUp()
        self.a, self.b = self.wav('a.wav'), self.wav('b.wav')
        self.make(self.a, self.b)
        self.asked, self.sounds = [], False

    def change(self, name='a.mp3'):
        """-> what is in it now"""
        return mark(library.sound(self.folder(name), seconds=3))

    def same(self, original, new):
        self.asked.append((original, new))
        return self.sounds

    def begin(self, *paths):
        return self.copies.start('1', 'Friday', copies.SMALL, self.tracks(*paths), lambda r: '.mp3', same=self.same)

    def test_another_recording_stays_and_the_rest_goes(self):
        mine = self.change()
        self.assertEqual(self.copies.delete(self.name, self.same), dict(changed=['a.mp3']))
        self.assertEqual((self.there(), mark(self.folder('a.mp3')), self.copies.rows()), (['a.mp3'], mine, []))
        self.assertEqual(self.asked, [(self.a, self.folder('a.mp3'))], 'the unchanged one needs no comparing')
        self.assertEqual((self.copies.delete(self.name, self.same), self.there()), (None, ['a.mp3']))

    def test_with_other_tags_it_goes(self):
        self.change()
        self.sounds = True
        self.assertEqual((self.copies.delete(self.name, self.same), self.there()), ({}, None))

    def test_nobody_compared_it(self):
        self.change()
        self.assertEqual(self.copies.delete(self.name), dict(changed=['a.mp3']))

    def test_changed_right_after_comparing(self):
        """What was compared has to be the file that goes, and its original too."""
        for path in (self.folder('a.mp3'), self.a):
            self.make(self.a, self.b)
            self.change()

            def same(original, new):
                library.sound(path, seconds=4)
                return True
            self.assertEqual(self.copies.delete(self.name, same), dict(changed=['a.mp3']), path)
            os.remove(self.folder('a.mp3'))

    def test_changed_by_the_program_that_has_it_open(self):
        """Deleting tries again for a moment while it's in use."""
        real, tries = os.remove, []

        def remove(path):
            if path.endswith('a.mp3') and not tries:
                tries.append(path)
                self.change()
                raise PermissionError
            real(path)
        with mock.patch.object(copies.os, 'remove', remove):
            self.assertEqual(self.copies.delete(self.name, self.same), dict(changed=['a.mp3']))

    def test_the_window_goes_on_while_it_compares(self):
        self.change()
        seen = []

        def same(original, new):
            other = threading.Thread(target=lambda: seen.append(len(self.copies.rows())), daemon=True)
            other.start()
            other.join(10)
            return True
        self.copies.delete(self.name, same)
        self.assertEqual(seen, [1])

    def test_while_a_copy_is_made(self):
        """Also when nothing in it has to be converted, and in another window. Nothing is deleted, and the copy is complete after that."""
        for paths, text in (((self.b, self.a), 'DJ Helper is making a copy. '), ((self.a, self.b, self.wav('c.wav')), 'DJ Helper is making this copy. ')):
            run = self.begin(*paths)
            before = mark(self.memory), self.there()
            for window in (self.copies, copies.Copies(self.memory, self.home)):
                self.assertRaisesRegex(copies.Problem, text, window.delete, self.name, self.same)
            self.assertEqual((mark(self.memory), self.there()), before)
            run.work()
            self.assertEqual((run.state, [os.path.basename(p) for p in self.listed()]), ('done', [os.path.basename(p)[0] + '.mp3' for p in paths]))
        run = self.copies.start('2', 'Saturday', copies.SMALL, self.tracks(self.a), lambda r: '.mp3')
        self.assertRaisesRegex(copies.Problem, 'making a copy', self.copies.delete, self.name, self.same)
        run.work()
        self.assertEqual((self.copies.delete(self.name), self.there()), ({}, None))

    def test_updated_while_it_compares(self):
        """Start was pressed later than Delete, so it counts."""
        self.change()

        def same(original, new):
            self.sounds = True
            self.begin(self.a, self.b).work()
            return True
        self.assertRaisesRegex(copies.Problem, 'updated just now', self.copies.delete, self.name, same)
        self.assertEqual(([c['folder'] for c in self.copies.rows()], self.there()), ([self.name], ['Friday (MP3 320).m3u8', 'a.mp3', 'b.mp3']))

    def test_overwritten_by_the_program_that_has_it_open(self):
        """While the new file waits to take its place."""
        self.wav('a.wav', seconds=4)
        run, real, mine = self.begin(self.a, self.b), os.replace, []

        def replace(old, new):
            if new.endswith('a.mp3') and not mine:
                mine.append(self.change())
                raise PermissionError
            real(old, new)
        with mock.patch.object(copies.os, 'replace', replace):
            run.work()
        self.assertEqual((run.state, run.why, mark(self.folder('a.mp3'))), ('done', {self.a: 'used'}, mine[0]))

    def test_a_copy_from_an_older_version(self):
        """Only a date after the copy was made tells that a file changed."""
        self.remember(made=None)
        mine = self.change()
        os.utime(self.folder('a.mp3'), ns=(4 * 10 ** 18, 4 * 10 ** 18))
        self.assertEqual(self.copies.delete(self.name, self.same), dict(changed=['a.mp3']))
        self.assertEqual((mark(self.folder('a.mp3')), self.there()), (mine, ['a.mp3']))

    def test_its_track_left_the_playlist(self):
        for sounds, there in ((True, ['Friday (MP3 320).m3u8', 'a.mp3']), (False, ['Friday (MP3 320).m3u8', 'a.mp3', 'b.mp3'])):
            self.make(self.a, self.b)
            self.sounds, run = sounds, self.begin(self.a)
            self.change('b.mp3')
            run.work()
            self.assertEqual((run.state, self.there(), run.stays), ('done', there, [] if sounds else ['b.mp3']))
            self.assertEqual(list(self.remembered()[0]['files']), ['a.mp3'])

    def test_overwritten_while_a_new_one_should_take_its_place(self):
        self.wav('a.wav', seconds=4)
        run = self.begin(self.a, self.b)
        mine = self.change()
        run.work()
        self.assertEqual((run.why, run.stays, mark(self.folder('a.mp3'))), ({self.a: 'changed'}, ['a.mp3'], mine))
        self.assertEqual([os.path.basename(p) for p in self.listed()], ['a.wav', 'b.mp3'], 'its own file goes along')
        self.assertEqual(self.there(), ['Friday (MP3 320).m3u8', 'a.mp3', 'b.mp3'], 'the half file is gone')
        self.begin(self.a, self.b).work()
        self.assertEqual(([os.path.basename(p) for p in self.listed()], mark(self.folder('a.mp3'))), (['a (2).mp3', 'b.mp3'], mine))

    def test_overwritten_just_before_the_new_one_gets_its_name(self):
        self.wav('a.wav', seconds=4)
        run, keep, mine = self.begin(self.a, self.b), self.copies._keep, []

        def change(copy):
            keep(copy)
            if not mine:
                mine.append(self.change())
        with mock.patch.object(self.copies, '_keep', change):
            run.work()
        self.assertEqual((mark(self.folder('a.mp3')), run.why), (mine[0], {self.a: 'used'}))
        self.begin(self.a, self.b).work()
        self.assertEqual((mark(self.folder('a.mp3')), self.there()), (mine[0], ['Friday (MP3 320).m3u8', 'a (2).mp3', 'a.mp3', 'b.mp3']))

    def test_stopped_before_it_converts(self):
        run = self.begin(self.a, self.wav('c.wav'))
        run.stop()
        with mock.patch.object(convert, 'several', side_effect=AssertionError('it still converts')):
            run.work()
        self.assertEqual(run.state, 'stopped')


class Moved(Case):
    """New copies are in the Music folder. One from before stays in the downloads until it's deleted."""

    def setUp(self):
        super().setUp()
        self.a, self.b = self.wav('a.wav'), self.encoded('b.mp3', 'libmp3lame', kbps=320)
        self.make(self.a, self.b)
        copy = self.remembered()[0]
        del copy['music']
        with open(self.memory, 'w', encoding='utf-8') as f:
            json.dump(dict(copies=[copy]), f)
        self.old, self.home = self.home, os.path.join(self.tmp, 'Music', 'DJ Helper')
        self.copies = copies.Copies(self.memory, self.home, self.old)
        self.name = 'Friday (MP3 320)'

    def in_old(self):
        folder = os.path.join(self.old, self.name)
        return sorted(os.listdir(folder)) if os.path.isdir(folder) else None

    def test_it_works_where_it_is(self):
        both = ['Friday (MP3 320).m3u8', 'a.mp3']
        self.assertEqual([(c['folder'], c['tracks'], c['state']) for c in self.copies.rows()], [(self.name, 1, '')])
        self.assertEqual(self.copies.tracks(self.name), [(os.path.join(self.old, self.name, 'a.mp3'), self.a), (self.b, '')])
        c = self.wav('c.wav')
        run = self.make(self.a, self.b, c)
        self.assertEqual((run.state, len(run.ready), self.in_old(), self.there()), ('done', 1, [*both, 'c.mp3'], None), 'rekordbox may know the old path')

    def test_the_next_one_after_deleting_it_is_in_the_music(self):
        self.assertEqual((self.copies.delete(self.name), self.in_old(), os.path.exists(self.a)), ({}, None, True))
        self.assertEqual(self.make(self.a, self.b).state, 'done')
        self.assertEqual((self.in_old(), self.there(), len(self.remembered())), (None, ['Friday (MP3 320).m3u8', 'a.mp3'], 1))
        self.assertEqual((self.copies.delete(self.name), self.there(), os.path.exists(self.a)), ({}, None, True))

    def test_somebody_removed_the_old_folder(self):
        shutil.rmtree(os.path.join(self.old, self.name))
        self.assertEqual(self.make(self.a, self.b).state, 'done')
        self.assertEqual((self.in_old(), self.there()), (None, ['Friday (MP3 320).m3u8', 'a.mp3']))

    def test_rekordbox_still_has_the_old_one(self):
        self.copies.delete(self.name)
        self.make(self.a, self.b)
        old, new = (os.path.join(home, self.name, 'a.mp3') for home in (self.old, self.home))
        tracks = {self.a: ['1'], self.b: ['1', '2', '3'], old: ['2'], new: ['3']}
        playlists = [dict(id=i, name=name, holds=[i], tracks=t) for i, name, t in
                     (('1', 'Friday', [self.a, self.b]), ('2', self.name, [old, self.b]), ('3', self.name, [new, self.b]))]
        tracks, playlists = self.copies.without(tracks, playlists)
        self.assertEqual((tracks, [p['name'] for p in playlists]), ({self.a: ['1'], self.b: ['1']}, ['Friday']))
