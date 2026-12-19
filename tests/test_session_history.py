import csv
import json
from pathlib import Path
import tempfile
import unittest
from history import HistoryError, HistoryStore, Result
from session import Session, State


class SessionHistoryTests(unittest.TestCase):
    def test_timer_freezes_and_caps(self):
        now = [10.0]
        session = Session(15, lambda: now[0])
        self.assertEqual(session.elapsed, 0)
        session.start()
        now[0] = 12
        session.start()
        self.assertEqual(session.elapsed, 2)
        now[0] = 40
        self.assertEqual(session.remaining, 0)
        session.finish()
        now[0] = 100
        self.assertEqual(session.elapsed, 15)
        self.assertIs(session.state, State.FINISHED)

    def test_finish_before_deadline(self):
        now = [0]
        session = Session(30, lambda: now[0])
        session.start()
        now[0] = 12
        session.finish()
        now[0] = 60
        self.assertEqual(session.elapsed, 12)

    def test_history_roundtrip_export_and_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            store = HistoryStore(Path(directory) / "data" / "history.json")
            self.assertEqual(store.load(), [])
            result = Result("2026-12-19T10:00:00+10:00", "RU", 30, 30,
                            100, 95, 5, 95, 190, 38)
            store.append(result)
            self.assertEqual(store.load(), [result])
            store.LIMIT = 3
            for _ in range(5):
                store.append(result)
            self.assertEqual(len(store.load()), 3)
            path = Path(directory) / 'results.csv'
            store.export_csv(store.load(), path)
            with path.open(encoding='utf-8-sig', newline='') as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(len(rows), 3)
            self.assertEqual(rows[0]['correct'], '95')

    def test_corrupt_history_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'history.json'
            store = HistoryStore(path)
            for content in ['not json', '{"version":2,"results":[]}',
                            '{"version":1,"results":[{}]}']:
                path.write_text(content, encoding='utf-8')
                with self.assertRaises(HistoryError):
                    store.append(Result('now', 'RU', 30, 30, 1, 1, 0, 100, 2, .4))
                self.assertEqual(path.read_text(encoding='utf-8'), content)


if __name__ == '__main__':
    unittest.main()
