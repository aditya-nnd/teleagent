import unittest
from datetime import datetime,timezone
from protocol import *
from solver import solve,decode
class Tests(unittest.TestCase):
    def test_format(self):
        t='/answer awake-123 ANSWER\nReply to this message. 40-character Git blob hash'
        self.assertEqual(format_answer(t,'a'*40+'\npoem'),'/answer awake-123 '+'a'*40)
        with self.assertRaises(ValueError): format_answer(t,'/notifications off')
    def test_deadline(self):
        d=datetime(2026,12,12,20,tzinfo=timezone.utc)
        self.assertEqual(deadline('Deadline: 13 Dec, 05:56 am IST',d).astimezone(timezone.utc),datetime(2026,12,13,0,26,tzinfo=timezone.utc))
    def test_git(self):
        t='Write awake.txt containing exactly the following line (no trailing newline):\n\nThe robots demand a vacation. 371DA177295C\n\nCommit it.\n/answer awake-995b75d7df ANSWER'
        self.assertEqual(solve(t),'b89ee522e51e3bcd17fc1660712de865ef773697')
    def test_feedback(self):
        self.assertEqual(feedback('Incorrect. Try again'), 'rejected'); self.assertIsNone(feedback('Your answer might be correct'))
    def test_json(self): self.assertEqual(decode('```json\n{"action":"reply","answer":"42"}\n```')['answer'],'42')
if __name__=='__main__': unittest.main()
