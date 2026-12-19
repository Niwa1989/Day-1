import ctypes
import math
import random
import unittest
from engine import TypingEngine, _NativeMetrics


class EngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = TypingEngine()

    def test_known_metrics(self):
        result = self.engine.analyze("hello world", "hello world", 30)
        self.assertEqual((result.typed, result.correct, result.mistakes), (11, 11, 0))
        self.assertEqual(result.accuracy, 100)
        self.assertEqual(result.cpm, 22)
        self.assertAlmostEqual(result.wpm, 4.4)

    def test_unicode_and_mistakes(self):
        result = self.engine.analyze("кот 🐈", "кит 🐈!", 60)
        self.assertEqual((result.typed, result.correct, result.mistakes), (6, 4, 2))
        self.assertAlmostEqual(result.accuracy, 100 * 4 / 6)
        self.assertEqual(result.cpm, 4)

    def test_empty_and_zero_time(self):
        result = self.engine.analyze("", "", 0)
        self.assertEqual((result.accuracy, result.cpm, result.wpm), (100, 0, 0))
        result = self.engine.analyze("abc", "abc", 0)
        self.assertEqual(result.cpm, 0)

    def test_randomized_native_parity(self):
        rng = random.Random(1412)
        for _ in range(500):
            expected = ''.join(rng.choice("аб ab🙂") for _ in range(rng.randrange(100)))
            typed = ''.join(rng.choice("аб ab🙂") for _ in range(rng.randrange(100)))
            elapsed = rng.uniform(0.01, 60)
            metrics = self.engine.analyze(expected, typed, elapsed)
            correct = sum(x == y for x, y in zip(expected, typed))
            self.assertEqual(metrics.correct, correct)
            self.assertEqual(metrics.mistakes, len(typed) - correct)
            self.assertAlmostEqual(metrics.cpm, correct * 60 / elapsed)

    def test_invalid_time_and_abi_guards(self):
        for elapsed in (-1, math.inf, math.nan):
            with self.assertRaises(ValueError):
                self.engine.analyze("a", "a", elapsed)
        result = _NativeMetrics()
        self.assertEqual(self.engine._analyze(None, 1, None, 0, 1, ctypes.byref(result)), -1)
        self.assertEqual(self.engine._analyze(None, 0, None, 0, -1, ctypes.byref(result)), -1)
        self.assertEqual(self.engine._analyze(None, 0, None, 0, 1, None), -1)


if __name__ == '__main__':
    unittest.main()
