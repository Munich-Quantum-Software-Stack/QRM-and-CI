# Opt-in QIR Pulse compilation for GTC 2027
<!-- Author: Jorge Echavarria -->

`mqss::qrmci::compilePulseSource` is a native in-process library entry
point into the Compilation Suite. It takes source MLIR, an explicit
`PulseReadoutContract`, and an optional corrected drive frequency, and
returns verified draft QIR Pulse LLVM text or failure. It does not
reinterpret a gate-level QIR format or alter the QRM&CI task wire protocol.

For concurrent review of the Compilation Suite and this PR, configure the
full QRM&CI tree with:

```sh
cmake -S . -B build -DMQSS_ENABLE_PULSE=ON \
  -DFETCHCONTENT_SOURCE_DIR_MQSSCI=/absolute/path/to/compiler-pr \
  -DMQSS_CUDAQ_PULSE_SOURCE_DIR=/absolute/path/to/cudaq-pulse-v0.1.0 \
  -DBUILD_INTERFACES_TESTS=ON -DQRMCI_BUILD_UNIT_TESTS=ON \
  -DQRMCI_BUILD_REAL_BACKEND_TESTS=OFF
cmake --build build --target mqss-opt mqss-translate mqss-pulse-api-test TestPulseCompilation qrmci-pulse-rehearsal --parallel 2
ctest --test-dir build -L pulse --output-on-failure
```

The rehearsal executable is a test target, not a production submission API.
Use it with the synthetic fixture in `tests/fixtures/circuits/single-pulse.mlir`
or with one of the additional `pulse-*.mlir` captures. The optional
`--benchmark 20` mode warms up once, invokes the actual compile-only API
20 more times in-process, checks byte-identical output, and emits raw
steady-clock nanoseconds as JSON. It excludes process startup and file I/O.
The regular invocation still returns only QIR Pulse LLVM text.
The coordinated GTC27-demo integration CI verifies the compiler, QRM&CI,
and IQM Pulse QDMI ABI at the same set of PR heads. A later PR must add
the reviewed format/routing policy if the demonstration uses real MQSS
task dispatch. Update the compiler dependency pin only after review/merge.
