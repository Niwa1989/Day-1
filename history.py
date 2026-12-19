"""Bounded history, atomic JSON replacement and CSV export."""
import csv
from dataclasses import asdict, dataclass
import json
import math
import os
from pathlib import Path
import tempfile


class HistoryError(ValueError):
    pass


@dataclass(frozen=True)
class Result:
    timestamp: str
    language: str
    duration: int
    elapsed: float
    typed: int
    correct: int
    mistakes: int
    accuracy: float
    cpm: float
    wpm: float


class HistoryStore:
    LIMIT = 500

    def __init__(self, path):
        self.path = Path(path)

    def load(self):
        if not self.path.exists():
            return []
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(payload, dict) or payload.get("version") != 1:
                raise ValueError("Неверная версия истории")
            rows = payload["results"]
            if not isinstance(rows, list) or len(rows) > self.LIMIT:
                raise ValueError("Некорректный список результатов")
            results = [Result(**row) for row in rows]
            for r in results:
                numeric = (r.elapsed, r.accuracy, r.cpm, r.wpm)
                if (not isinstance(r.timestamp, str) or r.language not in ("RU", "EN") or
                    r.duration not in (15, 30, 60) or
                    any(type(v) is not int or v < 0 for v in (r.typed, r.correct, r.mistakes)) or
                    any(type(v) not in (float, int) or not math.isfinite(v) for v in numeric) or
                    not 0 <= r.elapsed <= r.duration or not 0 <= r.accuracy <= 100 or
                    r.cpm < 0 or r.wpm < 0 or r.correct + r.mistakes != r.typed):
                    raise ValueError("Некорректная запись")
            return results
        except (KeyError, TypeError, ValueError) as error:
            raise HistoryError("Файл истории повреждён; исходный файл сохранён без изменений.") from error

    def append(self, result):
        results = self.load()
        results.append(result)
        results = results[-self.LIMIT:]
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(dir=self.path.parent, prefix="history-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump({"version": 1, "results": [asdict(row) for row in results]}, stream,
                          ensure_ascii=False, indent=2, allow_nan=False)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        return results

    @staticmethod
    def export_csv(results, path):
        with Path(path).open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(Result.__dataclass_fields__))
            writer.writeheader()
            writer.writerows(asdict(row) for row in results)
