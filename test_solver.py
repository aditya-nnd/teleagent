import unittest
from unittest.mock import patch
from solver import solve, parse
class SolverTests(unittest.TestCase):
    def test_verify(self):
        with patch('solver.call_model',side_effect=['{"action":"reply","answer":"5"}','{"action":"reply","answer":"4"}']) as m:
            self.assertEqual(solve('2+2?'),'4'); self.assertEqual(m.call_count,2)
    def test_ignore(self):
        with patch('solver.call_model',return_value='{"action":"ignore"}') as m:
            self.assertIsNone(solve('Thanks')); self.assertEqual(m.call_count,1)
    def test_invalid(self):
        self.assertIsNone(parse('{"action":"reply","answer":""}'))
if __name__=='__main__': unittest.main()
