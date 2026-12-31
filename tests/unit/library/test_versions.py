"""python -m unittest - which files may be the same track, and which ones belong together."""
import unittest

from library.versions import alike, together


def file(name, seconds=200, path='x.mp3'):
    return dict(search=name, path=path, seconds=seconds)


class Versions(unittest.TestCase):
    def alike(self, *rows):
        return alike(dict(zip('abcd', rows)))

    def test_the_same_name(self):
        for one, two in (('Oru - Wire', 'oru - wire'), ('Oru - Wire', 'Oru - Wire (Original Mix)'), ('Oru - Wire (Extended Mix)', 'Wire - Oru'), ("Beyoncé - Don't", 'Beyonce - Dont'), ('Oru feat. Kolm - Wire', 'Oru ft Kolm - Wire')):
            self.assertEqual(self.alike(file(one), file(two)), [('a', 'b')], (one, two))

    def test_another_name(self):
        for one, two in (('Oru - Wire', 'Oru - Wires'), ('Oru - Wire', 'Oru - Wire (Clean)'), ('Oru - Wire', 'Oru - Wire (Kolm Remix)'), ('Original Mix', 'Extended Mix')):
            self.assertEqual(self.alike(file(one), file(two)), [], (one, two))

    def test_without_tags_the_file_name_counts(self):
        self.assertEqual(self.alike(file('', path=r'D:\Oru - Wire.mp3'), file('Oru - Wire')), [('a', 'b')])

    def test_the_length(self):
        for seconds, same in ((203, [('a', 'b')]), (204, []), (0, [])):
            self.assertEqual(self.alike(file('Oru'), file('Oru', seconds)), same, seconds)
        self.assertEqual(self.alike(file('Oru', 0), file('Oru', 0)), [], 'nobody knows how long they are')

    def test_every_two_of_them(self):
        self.assertEqual(self.alike(file('Oru', 200), file('Oru', 202), file('Oru', 204)), [('a', 'b'), ('b', 'c')])

    def together(self, same, other=()):
        return {''.join(sorted(t)) for t in together(same, set(map(frozenset, other))).values()}

    def test_one_leads_to_the_next(self):
        self.assertEqual(self.together(['ab', 'cd', 'bc']), {'abcd'})
        self.assertEqual(self.together(['ab', 'cd']), {'ab', 'cd'})

    def test_one_that_is_another_track_than_any_of_them_stays_out(self):
        self.assertEqual(self.together(['ab', 'cd', 'bc'], ['ad']), {'ab', 'cd'})
        self.assertEqual(self.together(['ab', 'bc'], ['ac']), {'ab', 'c'})


if __name__ == '__main__':
    unittest.main()
