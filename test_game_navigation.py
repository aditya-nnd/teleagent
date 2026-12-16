import unittest
from protocol import open_game_titles, requires_answer

class GameNavigationTests(unittest.TestCase):
    def test_summary(self):
        text='''TDS 2026-09 Project 2
Total marks earned: 1.099
Participation Guess · 1 mark
Graded · 0.384 / 1
Attendance · 0 marks
Completed · Submissions are closed.
Form a Group · 0 marks
Completed · Your group: TDS GROUP · Registered
Participation Guess 3 · 1 mark
Attempted · Prediction 660
New puzzle · 1 mark
Open · Submit before deadline
Future puzzle · 1 mark
Not yet open
'''
        self.assertEqual(open_game_titles(text),['New puzzle'])
        self.assertFalse(requires_answer(text))
    def test_push(self):
        self.assertTrue(requires_answer('New puzzle\n/answer puzzle-123 ANSWER'))
        self.assertEqual(open_game_titles('New puzzle\n/answer puzzle-123 ANSWER'),[])
    def test_unattempted(self):
        self.assertEqual(open_game_titles('TDS P2\nTotal marks earned: 0\nPuzzle · 1 mark\nNot attempted'),['Puzzle'])
if __name__=='__main__': unittest.main()
