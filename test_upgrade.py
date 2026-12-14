import unittest, hashlib
from unittest.mock import patch
import solver, runner
class Tests(unittest.TestCase):
    def test_runner(self):
        self.assertIn('42',runner.execute({'code':'print(6*7)'})['output'])
    def test_solver(self):
        with patch.object(solver,'call_model',side_effect=['{"action":"python","code":"print(42)"}','{"action":"reply","answer":"42"}','{"action":"reply","answer":"42"}']),patch.object(solver,'run_code',return_value={'output':'42','exit':0}):
            self.assertEqual(solver.solve('Compute six times seven'),'42')
    def test_private_url(self):
        with self.assertRaises(ValueError): solver.fetch('https://127.0.0.1/')
if __name__=='__main__': unittest.main()
