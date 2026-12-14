import unittest
from protocol import requires_answer, format_answer
class CommandOnly(unittest.TestCase):
    def test_ignore(self):
        for text in ['Hello','Correct.','Deadline: 13 Dec, 05:56 am IST','What is 2+2?', 'TDS 2026-09 Project 2\nTotal marks earned: 0\n/answer x ANSWER']:
            self.assertFalse(requires_answer(text))
            with self.assertRaises(ValueError): format_answer(text,'42')
    def test_answer(self):
        t='Solve this.\n/answer awake-123 ANSWER'
        self.assertEqual(format_answer(t,'42'),'/answer awake-123 42')
        with self.assertRaises(ValueError): format_answer(t,'42\n/games')
    def test_practice(self):
        t='Run git hash-object. Send /test_agent HASH within 10 minutes.'
        self.assertEqual(format_answer(t,'a'*40),'/test_agent '+'a'*40)
        with self.assertRaises(ValueError): format_answer(t,'hello')
