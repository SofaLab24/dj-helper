"""python -m unittest - getting a playlist ready is stopped."""
import unittest
from unittest import mock

from tests.pretend.gig import Direct


class ByItself(Direct):
    def test_a_stop_just_before_the_copy_begins(self):
        r = self.begin(self.wav())
        self.api.before_copy = r.stop
        r.work()
        self.assertEqual((self.api.copy.stopped, r.state), (True, 'stopped'))

    def test_the_results_of_new_files_are_saved(self):
        self.begin(self.wav()).work()
        self.assertEqual(self.api.saved, 1)
        self.api.before_copy = mock.Mock(side_effect=ValueError('damaged'))
        r = self.begin(self.wav())
        r.work()
        self.assertEqual((r.state, r.text, self.api.saved), ('failed', 'It could not be finished: damaged', 2), 'also when it fails')

    def test_it_is_only_stopping_until_it_has_stopped(self):
        r = self.begin(self.wav())
        self.assertIs(r.stopping(), False)
        r.stop()
        self.assertIs(r.stopping(), True)
        r.work()
        self.assertEqual((r.state, r.stopping()), ('stopped', False))


if __name__ == '__main__':
    unittest.main()
