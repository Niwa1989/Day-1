#pragma once
#include <cstdint>

#ifdef _WIN32
#define TYPING_API __declspec(dllexport)
#else
#define TYPING_API __attribute__((visibility("default")))
#endif

// Fixed-width fields keep the ABI identical for C++ and Python ctypes.
struct TypingMetrics {
    std::uint32_t typed;
    std::uint32_t correct;
    std::uint32_t mistakes;
    double accuracy;
    double cpm;
    double wpm;
};

extern "C" {
TYPING_API int typing_engine_version();
TYPING_API int typing_analyze(const std::uint32_t* expected,
                             std::uint32_t expected_length,
                             const std::uint32_t* typed,
                             std::uint32_t typed_length,
                             double elapsed_seconds,
                             TypingMetrics* result);
}
