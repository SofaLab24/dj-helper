"""python -m unittest - which files may be the same track, and which ones belong together."""
import unittest

from library.versions import alike, near, together, unsure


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

    def test_nearly_the_same_name(self):
        near_ = lambda *rows: near(dict(zip('abcd', rows)))
        for one, two, seconds, found in (('Oru - Wire', 'Oru - Wire (Clean)', 201, True), ('Oru - Wire (Clean)', 'Oru - Wire', 199, True), ('Oru - Wire', 'Oru - Wire (Clean)', 201.1, False), ('Oru - Wire', 'Kolm - Wire', 200, False),
                                         ('Oru - Red Wire Two', 'Kolm - Red Wire Two', 200, True), ('Oru - Wire', 'Oru - Wire (Original Mix)', 200, False), ('Original Mix', 'Oru', 200, False)):
            self.assertEqual(bool(near_(file(one), file(two, seconds))), found, (one, two, seconds))
        self.assertEqual(near_(file('Oru', 0), file('Oru - Wire', 0)), [], 'nobody knows how long they are')

    def together(self, same, other=(), yes=(), no=()):
        return {''.join(sorted(t)) for t in together(same, set(map(frozenset, other)), yes, set(map(frozenset, no))).values()}

    def test_one_leads_to_the_next(self):
        self.assertEqual(self.together(['ab', 'cd', 'bc']), {'abcd'})
        self.assertEqual(self.together(['ab', 'cd']), {'ab', 'cd'})

    def test_one_that_is_another_track_than_any_of_them_stays_out(self):
        self.assertEqual(self.together(['ab', 'cd', 'bc'], ['ad']), {'ab', 'cd'})
        self.assertEqual(self.together(['ab', 'bc'], ['ac']), {'ab', 'c'})

    def test_the_owner_counts_more_than_the_sound(self):
        self.assertEqual(self.together(['ab'], ['ac'], yes=['ac']), {'abc'})
        self.assertEqual(self.together(['ab'], ['ac', 'bc'], yes=['ac']), {'abc'}, 'also when it sounds different from another file of the track')
        self.assertEqual(self.together(['ab', 'bc'], no=['ac']), {'ab', 'c'})
        self.assertEqual(self.together(['ab'], yes=['bc'], no=['ac']), {'ab', 'c'}, 'the owner said both')

    def asks(self, pairs, same=(), no=(), listed='abcd'):
        return [''.join(two) + ' ' + ''.join(shows) for two, shows in unsure(together(same, set()), map(frozenset, pairs), set(map(frozenset, no)), set(listed))]

    def test_it_asks_once_for_every_two_tracks(self):
        self.assertEqual(self.asks(['ac', 'bc', 'ad']), ['ac ac', 'bc bc', 'ad ad'])
        self.assertEqual(self.asks(['ac', 'bc', 'ad'], ['ab']), ['ac ac', 'ad ad'])
        self.assertEqual(self.asks(['ac', 'bc'], ['ab'], no=['bc']), [], 'c is another track than the one with a and b')
        self.assertEqual(self.asks(['ab'], ['ab']), [])

    def test_it_only_asks_about_what_is_in_the_list(self):
        self.assertEqual(self.asks(['ac'], ['ab'], listed='bc'), ['ac bc'], 'a stands for the track of b')
        self.assertEqual(self.asks(['ac'], ['ab'], listed='ab'), [])


if __name__ == '__main__':
    unittest.main()
