"""Parsing tests use synthetic labels."""
from dataclasses import FrozenInstanceError
import unittest

import lyrics_text


class ParserTests(unittest.TestCase):
    def test_metadata_multiple_stamps_and_fraction_precision(self):
        doc = lyrics_text.parse('\ufeff[ar:Test]\r\n[ti:Sample][by:Fixture]\r\n'
                          '[01:02.12] [00:03.9] Label B\n'
                          '[0:01.045]Label A\n[00:04,0087]Label C')
        self.assertEqual(doc.lines, ('Label A', 'Label B', 'Label C', 'Label B'))
        self.assertEqual(doc.times, (1045, 3900, 4008, 62120))
        with self.assertRaises(FrozenInstanceError):
            doc.lines = ()

    def test_offset_applies_to_all_lines_and_seeking(self):
        doc = lyrics_text.parse('[00:01.00]A\n[00:03.000]B\n[offset:+250]')
        self.assertEqual(doc.times, (750, 2750))
        for pos, expected in [(749999,-1), (750000,0), (2750000,1), (99999999,1), (800000,0)]:
            self.assertEqual(doc.index(pos), expected)
        self.assertEqual(doc.index(700000, shift_ms=50), 0)
        self.assertEqual(doc.index(750000, shift_ms=-1), -1)
        self.assertEqual(lyrics_text.parse('[OFFSET: -300]\n[00:00]A').times, (300,))
        self.assertEqual(lyrics_text.parse('[offset:100]\n[00:00]A').index(0), 0)

    def test_time_gaps_word_tags_and_unknown_position(self):
        doc = lyrics_text.parse('[00:00]<00:00.0>A <00:00.2>B\n[00:01]\n[00:02]C\n[00:03]')
        self.assertEqual(doc.lines, ('A B', '', 'C', ''))
        self.assertEqual(doc.lines[doc.index(1500000)], '')
        self.assertEqual(doc.lines[doc.index(5000000)], '')
        for missing in (None, -1, float('nan'), float('inf')):
            self.assertEqual(doc.index(missing), -1)

    def test_plain_text_and_headers(self):
        doc = lyrics_text.parse(' [al:Session] \n  Item 1\n\nItem 2\n')
        self.assertEqual(doc.lines, ('Item 1', 'Item 2'))
        self.assertEqual(doc.times, ())
        self.assertEqual(doc.index(None), 0)
        self.assertEqual(doc.index(12000000), 0)

    def test_invalid_or_excessive_input(self):
        for text in (None, b'not text', ' \n', '[ar:Test]', '[00:00]\n[00:02]',
                     'A\x00B', '[00:61.1]Bad', '[offset:no]\nItem',
                     'a' * (lyrics_text.MAX_LINE+1), 'A\n' * (lyrics_text.MAX_LINES+1),
                     'a' * (lyrics_text.MAX_BYTES+1)):
            with self.assertRaises(ValueError):
                lyrics_text.parse(text)
