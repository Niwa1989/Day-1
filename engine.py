"""C++ engine binding. Text is passed as Unicode code points, not UTF-8 bytes."""
import ctypes
from dataclasses import dataclass
from pathlib import Path
import math
import sys


class EngineError(RuntimeError):
    pass


class _NativeMetrics(ctypes.Structure):
    _fields_ = [
        ("typed", ctypes.c_uint32),
        ("correct", ctypes.c_uint32),
        ("mistakes", ctypes.c_uint32),
        ("accuracy", ctypes.c_double),
        ("cpm", ctypes.c_double),
        ("wpm", ctypes.c_double),
    ]


@dataclass(frozen=True)
class Metrics:
    typed: int
    correct: int
    mistakes: int
    accuracy: float
    cpm: float
    wpm: float


class TypingEngine:
    def __init__(self, library_path=None):
        suffix = ".dll" if sys.platform == "win32" else ".dylib" if sys.platform == "darwin" else ".so"
        path = Path(library_path) if library_path else Path(__file__).parent / "bin" / ("typing_engine" + suffix)
        try:
            self._library = ctypes.CDLL(str(path.resolve()))
            self._library.typing_engine_version.argtypes = []
            self._library.typing_engine_version.restype = ctypes.c_int
            if self._library.typing_engine_version() != 1:
                raise EngineError("Несовместимая версия модуля расчётов.")
            self._analyze = self._library.typing_analyze
            self._analyze.argtypes = [
                ctypes.POINTER(ctypes.c_uint32), ctypes.c_uint32,
                ctypes.POINTER(ctypes.c_uint32), ctypes.c_uint32,
                ctypes.c_double, ctypes.POINTER(_NativeMetrics),
            ]
            self._analyze.restype = ctypes.c_int
        except (OSError, AttributeError) as error:
            raise EngineError("Модуль расчётов недоступен. Выполните python build.py в папке проекта.") from error

    def analyze(self, expected, typed, elapsed):
        if not isinstance(expected, str) or not isinstance(typed, str):
            raise TypeError("Ожидаются строки")
        if not math.isfinite(elapsed) or elapsed < 0:
            raise ValueError("Некорректное время")
        if len(expected) > 0xFFFFFFFF or len(typed) > 0xFFFFFFFF:
            raise ValueError("Текст слишком длинный")
        expected_buffer = (ctypes.c_uint32 * len(expected))(*(ord(c) for c in expected))
        typed_buffer = (ctypes.c_uint32 * len(typed))(*(ord(c) for c in typed))
        result = _NativeMetrics()
        code = self._analyze(expected_buffer, len(expected), typed_buffer, len(typed), elapsed, ctypes.byref(result))
        if code != 0:
            raise EngineError("Ошибка расчёта статистики")
        return Metrics(*(getattr(result, field) for field, _ in _NativeMetrics._fields_))
