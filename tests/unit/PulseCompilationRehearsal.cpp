/*
 * Copyright (c) 2026 MQSS Maintainers
 * All rights reserved.
 *
 * SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
 */

// Author: Jorge Echavarria
// Test-only driver to capture QIR from the actual QRM&CI library.
// All parameters are synthetic; this executable never submits a job.
#include "qrmci/PulseCompilation.h"

#include <charconv>
#include <chrono>
#include <fstream>
#include <iostream>
#include <iterator>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

int main(int argc, char **argv) {
  if (argc < 2) {
    std::cerr << "usage: qrmci-pulse-rehearsal INPUT.mlir [--correct-drive] "
                 "[--benchmark N]\n";
    return 2;
  }
  std::optional<double> correction;
  int repetitions = 0;
  for (int i = 2; i < argc; ++i) {
    if (std::string_view(argv[i]) == "--correct-drive" && !correction) {
      correction = 5e9;
    } else if (std::string_view(argv[i]) == "--benchmark" && !repetitions &&
               i + 1 < argc) {
      const std::string_view count(argv[++i]);
      const auto end = count.data() + count.size();
      const auto parsed = std::from_chars(count.data(), end, repetitions);
      if (parsed.ec != std::errc{} || parsed.ptr != end || repetitions < 1 ||
          repetitions > 100)
        return 2;
    } else {
      return 2;
    }
  }
  std::ifstream input(argv[1]);
  if (!input)
    return 2;
  const std::string source((std::istreambuf_iterator<char>(input)),
                           std::istreambuf_iterator<char>());
  constexpr mqss::mqssci::PulseReadoutContract contract{7e9, .05, 2e-6, true,
                                                        true};
  // This invocation is also the untimed warmup in the benchmark mode.
  const auto qir =
      mqss::qrmci::compilePulseSource(source, contract, correction);
  if (!qir)
    return 1;
  if (!repetitions) {
    std::cout << *qir;
    return 0;
  }
  std::vector<long long> samples;
  for (int i = 0; i < repetitions; ++i) {
    const auto start = std::chrono::steady_clock::now();
    const auto result =
        mqss::qrmci::compilePulseSource(source, contract, correction);
    const auto elapsed = std::chrono::steady_clock::now() - start;
    if (result != qir)
      return 1;
    samples.push_back(
        std::chrono::duration_cast<std::chrono::nanoseconds>(elapsed).count());
  }
  // Emit raw samples; the integration harness computes summaries.
  std::cout << "{\"compilation_ns\":[";
  for (size_t i = 0; i < samples.size(); ++i)
    std::cout << (i ? "," : "") << samples[i];
  std::cout << "]}\n";
}
