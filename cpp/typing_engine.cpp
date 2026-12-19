#include "typing_engine.h"
#include <cmath>

extern "C" int typing_engine_version() { return 1; }

extern "C" int typing_analyze(const std::uint32_t* expected,
                              std::uint32_t expected_length,
                              const std::uint32_t* typed,
                              std::uint32_t typed_length,
                              double elapsed_seconds,
                              TypingMetrics* result) {
    if (result == nullptr || (expected_length && expected == nullptr) ||
        (typed_length && typed == nullptr) ||
        !std::isfinite(elapsed_seconds) || elapsed_seconds < 0.0) {
        return -1;
    }

    TypingMetrics metrics{};
    metrics.typed = typed_length;
    for (std::uint32_t i = 0; i < typed_length; ++i) {
        if (i < expected_length && typed[i] == expected[i]) ++metrics.correct;
    }
    metrics.mistakes = metrics.typed - metrics.correct;
    metrics.accuracy = metrics.typed
        ? 100.0 * metrics.correct / metrics.typed : 100.0;
    if (elapsed_seconds > 0.0) {
        metrics.cpm = 60.0 * metrics.correct / elapsed_seconds;
        metrics.wpm = metrics.cpm / 5.0;
    }
    *result = metrics;
    return 0;
}
