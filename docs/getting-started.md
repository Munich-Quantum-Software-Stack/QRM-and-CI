# Getting Started - Deploying QRM&CI

This guide is for deploying the shipped QRM&CI daemons. It takes you from choosing a deployment mode
to starting the process, configuring it, and checking that tasks flow through it.

If you need to change the pipeline itself, see
[Build custom QRM&CI workflow](using-the-library.md). If you need to work on QRM&CI as a contributor,
see [Development Guide](development-guide.md).

## Choose your deployment

| Deployment           | Source                      | Use it when...                                                                  |
| -------------------- | --------------------------- | ------------------------------------------------------------------------------- |
| Standalone           | `apps/standalone`           | one process should run the full pipeline                                        |
| Distributed selector | `apps/distributed/selector` | backend selection should run separately from device access                      |
| Distributed worker   | `apps/distributed/worker`   | compilation, scheduling, and submission should run in the device-owning process |

In distributed mode, one selector is paired with one or more workers. Each worker publishes its own
backend status, and the selector chooses among the backends it has heard from.

To run more than one worker against the same selector, give each worker a distinct
`qdmiDeviceId`/`QRMCI_SUBMITTER_QDMI_DEVICE_ID` and a distinct `compiler.queue`/`QRMCI_COMPILER_QUEUE`
(see `apps/distributed/docker-compose.yaml`'s commented-out second-worker example). A worker publishes
its own dispatch queue alongside its status, and the selector forwards each task to that queue, so two
workers sharing one queue would race to consume each other's tasks; two workers sharing one device ID
with different queues is instead rejected outright as an identity collision, and the first worker's
entry is kept.

## Prerequisites

### Runtime prerequisites

- A RabbitMQ broker that is reachable from every process you start.
- For the standalone daemon and the distributed worker, access to a QDMI driver and device at
  runtime.
- A writable log directory, or an override for `QRMCI_LOG_DIR`.
- A configuration source: a TOML file, environment variables, or both.

### Build prerequisites

- CMake 3.25 or newer
- A C++23-capable compiler
- `MQSS Integration and Deployment Framework`, `MQSS Quantum Compilation Suite`, `MQSS Scheduler`, and
  `MQSS Submitter`
- The system packages listed in the two Dockerfiles, `apps/standalone/Dockerfile` and
  `apps/distributed/Dockerfile`

You do not install the MQSS components yourself: the `cmake/Find*.cmake` modules fetch them from
GitHub at configure time, at the revisions pinned in `cmake/DependenciesVersion.cmake`. Both build
paths therefore need network access, and `git` must be able to reach the MQSS repositories from the
build environment. The first configure is correspondingly long.

There are two ways to build:

1. **Path A** - build the standalone image using the Makefile or distributed
   component images using the Python build CLI.
2. **Path B** - build from source in a local environment that provides the toolchain and the system
   packages.

## Path A: run the container images

Build the required images from the repository root.

The standalone daemon uses the Makefile. Distributed components use the
Python build CLI and have independently versioned images.

```bash
# Standalone
make docker-build-standalone

# List available distributed components
python3 scripts/build.py list

# Build the selector and PLANQC worker
python3 scripts/build.py build selector
python3 scripts/build.py build worker-planqc

# Alternatively, build all available distributed components
python3 scripts/build.py build --all
```

Choose either individual component builds or the build-all operation.
The build CLI refuses to overwrite existing versioned artifacts.

For authentication, versioning, and artifact metadata, see the
[Development Guide](development-guide.md).

### Run the daemons

The containers need a reachable RabbitMQ broker and appropriate runtime
configuration.

#### Standalone

```bash
make docker-run-standalone
```

This convenience target starts the standalone image without mounting a
configuration file or supplying runtime environment overrides.

For a configured local standalone deployment:

```bash
cd apps/standalone
cp .env.example .env
# Edit .env for the intended runtime environment.
docker compose up --build
```

#### Distributed

Distributed components are built separately from their runtime
configuration. The local Compose example consumes previously built
images rather than building them.

Inspect the build metadata under `dist/artifacts/` to obtain the exact
image references from the corresponding `image-info.json` files.

```bash
cd apps/distributed
cp .env.example .env
```

Edit `.env` to provide:

- `SELECTOR_IMAGE`: the complete versioned selector image reference.
- `WORKER_IMAGE`: the complete versioned device-specific worker image
  reference.
- RabbitMQ connection settings and queue names.
- The worker's QDMI device display name and client-facing device ID.
- The credentials required to access the device.

Available worker components are `worker-planqc`, `worker-lrz`, and
`worker-aws`.

Device-specific worker images include their QDMI driver, device library,
additional shared libraries, and generated `qdmi.conf`. These files do
not normally require external mounts or configuration.

Device identity, MQSS connectivity, routing, and device access settings
are supplied at runtime. Override the driver path or `QDMI_CONF` only
when intentionally supplying an alternative configuration.

Prepare the log directories and start the containers:

```bash
mkdir -p ./logs/selector ./logs/worker
sudo chown -R 1001:1001 ./logs

docker compose config --images
docker compose up --no-build
```

The local Compose example does not bundle a RabbitMQ broker.
Set `QRMCI_AMQP_HOST` to a broker reachable from both containers.

To run additional workers, extend the Compose configuration with
separate image references, device identities, dispatch queues, and
device-specific runtime settings.

## Path B: build from source

From the repository root, configure and build into a disposable `build/` directory:

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel
```

For a deploy-focused source build, you can keep the application targets enabled and disable the test
targets:

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release \
  -DQRMCI_BUILD_UNIT_TESTS=OFF \
  -DQRMCI_BUILD_INTEGRATION_TESTS=OFF
cmake --build build --parallel
```

This skips building and running the tests; GTest must still be discoverable at configure time,
because the top-level `CMakeLists.txt` requires it unconditionally.

The shipped binaries are:

- `build/apps/standalone/qrmcid-standalone`
- `build/apps/distributed/qrmcid-distributed-selector`
- `build/apps/distributed/qrmcid-distributed-worker`

Relevant build options for a deployer:

- `QRMCI_BUILD_APPS` (default `ON`) controls whether the daemon binaries are built
- `QRMCI_BUILD_UNIT_TESTS` (default `ON`) controls the unit test targets
- `QRMCI_BUILD_INTEGRATION_TESTS` (default `ON`) controls the integration test targets

### Run the daemons

The commands below require a RabbitMQ and QDMI environment that matches your configuration.

#### Standalone

```bash
QRMCI_CONFIG_FILE=path/to/qrmci.toml build/apps/standalone/qrmcid-standalone
```

#### Distributed

Start the selector and worker in separate terminals:

```bash
QRMCI_CONFIG_FILE=path/to/qrmci-distributed-selector.toml \
  build/apps/distributed/qrmcid-distributed-selector
```

```bash
QRMCI_CONFIG_FILE=path/to/qrmci-distributed-worker.toml \
  build/apps/distributed/qrmcid-distributed-worker
```

## Stopping a daemon

All three shipped daemons install handlers for `SIGINT` and `SIGTERM`: the signal sets a termination
flag, the current loop turn finishes, and the process exits with status 0. This applies to both
paths. It is also why the containers stop cleanly — `docker stop` sends `SIGTERM`, and `Ctrl+C` in a
`docker run --rm -it` session sends `SIGINT`.

## Runtime configuration

QRM&CI assembles configuration in three layers, from lowest to highest precedence:

1. compiled-in defaults from `include/qrmci/ConfigDefaults.h.in` and the in-class defaults in
   `include/qrmci/Config.h`
2. an optional TOML file. QRM&CI reads the path in `QRMCI_CONFIG_FILE` if that variable is set;
   otherwise it looks for `config/qrmci.toml` **relative to the process's working directory**.
   Because that path is relative, a daemon started by systemd or inside a container will not find a
   config file unless you set `QRMCI_CONFIG_FILE` or control the working directory. A missing file is
   not an error — the daemon runs on defaults plus environment. A file that exists but does not parse
   is a startup error.
3. environment variables

Once assembled, the configuration is validated as a whole; a present-but-invalid value is always a
startup error naming the exact dotted key, regardless of which layer supplied it:

- an unknown top-level table or an unknown key inside `[common]`, `[common.connection]`,
  `[selector]`, `[selector.backendRegistry]`, `[compiler]`, `[submitter]`, or
  `[submitter.backendRegistry]`
- a value of the wrong type for a documented field (e.g. a string where an integer is expected)
- a malformed or partially-numeric `QRMCI_AMQP_PORT`, or a port outside `1..65535`
- an empty `host`, `qrmciQueue`, `backendStatusQueue`, `compiler.queue`, `qdmiDriver`,
  `qdmiDeviceName`, or `qdmiDeviceId`
- `stagePollInterval`, `selector.backendRegistry.entryTimeToLive`,
  `submitter.backendRegistry.entryTimeToLive`, or `backendStatusPublishInterval` that is not greater
  than zero
- a negative `taskReceiveTimeout` or `jobWaitTimeout`
- `submitter.backendRegistry.entryTimeToLive` not greater than
  `submitter.backendStatusPublishInterval` (a registry entry must outlive the interval between the
  publications that refresh it)
- a `selector.selectionPolicy` other than exactly `"lowest-name"` or `"smallest-sufficient"`

### TOML files

Copy the matching example file, edit it for your environment, and point `QRMCI_CONFIG_FILE` at the
copy you want to use.

| Binary                        | Example file                                                      | What the process reads                                                                                                                                                                                                                                            |
| ----------------------------- | ----------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `qrmcid-standalone`           | `apps/standalone/config/qrmci-standalone.example.toml`            | `[common]` for RabbitMQ, logs, task/result/scheduler queues, and poll interval; `[selector].selectionPolicy` for its own backend selection; `[submitter]` for QDMI settings, job wait timeout, and backend registry timing                                        |
| `qrmcid-distributed-selector` | `apps/distributed/config/qrmci-distributed-selector.example.toml` | `[common]`; `[selector]` for backend status queue, selector logging, selection policy, and registry timing. The forwarding queue for a selected task comes from the dispatch queue each worker published in its own status, not from a local `[compiler]` setting |
| `qrmcid-distributed-worker`   | `apps/distributed/config/qrmci-distributed-worker.example.toml`   | `[common]`; `[selector].backendStatusQueue` as the publish target; `[compiler]` as the inbound task queue; `[submitter]` for QDMI settings, job wait timeout, and backend registry timing                                                                         |

For a single file documenting every `Config` field (including the
poll-interval/timeout/registry-TTL/logger-name fields above that have no
`QRMCI_*` override), see `apps/qrmci.full-reference.example.toml` — it is a
reference, not a deployable template, since no one binary reads every
section in it.

Keep credentials out of the TOML file when you can. Supply deployment-specific secrets through
environment variables at runtime instead.

### Environment variables

The documented runtime overrides in `src/Config.cpp` are:

- `QRMCI_CONFIG_FILE`
- `QRMCI_AMQP_HOST`
- `QRMCI_AMQP_PORT`
- `QRMCI_AMQP_USER`
- `QRMCI_AMQP_PASSWORD`
- `QRMCI_AMQP_VHOST`
- `QRMCI_QRMCI_QUEUE`
- `QRMCI_SCHEDULER_QUEUE`
- `QRMCI_COMPILER_QUEUE`
- `QRMCI_RESULTS_QUEUE`
- `QRMCI_SUBMITTER_QUEUE`
- `QRMCI_BACKEND_STATUS_QUEUE`
- `QRMCI_LOG_DIR`
- `QRMCI_SUBMITTER_QDMI_DRIVER`
- `QRMCI_SUBMITTER_QDMI_DEVICE_NAME`
- `QRMCI_SUBMITTER_QDMI_DEVICE_ID`
- `QRMCI_SUBMITTER_QDMI_CLIENT_TOKEN`

Receive timeouts, `common.stagePollInterval`, `submitter.jobWaitTimeout`, and backend-registry
timing are file-only; they have no environment override. Nothing declares a QDMI version: the
driver's version is detected from the driver itself.

### Device-specific worker configuration

Each worker requires its own device display name
(`QRMCI_SUBMITTER_QDMI_DEVICE_NAME`), client-facing device ID
(`QRMCI_SUBMITTER_QDMI_DEVICE_ID`), and dispatch queue
(`QRMCI_COMPILER_QUEUE`). Device IDs and dispatch queues must be unique
among workers sharing a selector.

Workers and their selector must use the same RabbitMQ broker, virtual
host, and backend status queue.

The current device integrations use the following runtime settings in
addition to the common QRM&CI configuration:

| Worker | Device access settings                                                                         |
| ------ | ---------------------------------------------------------------------------------------------- |
| PLANQC | `QRMCI_SUBMITTER_QDMI_CLIENT_TOKEN`                                                            |
| LRZ    | `QRMCI_SUBMITTER_QDMI_CLIENT_TOKEN`, `LRZ_QDMI_DEVICE_BASEURL`, `LRZ_QDMI_DEVICE_QPU`          |
| AWS    | `AMAZON_BRAKET_DEVICE_ARN`, `AWS_DEFAULT_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` |

Supply device credentials at runtime, not during the image build.
The same worker image can be used for different device instances or
deployment environments by changing its external configuration.

Mount an optional TOML configuration file and a persistent log directory
as needed.

### Selected defaults

The compiled-in defaults are development values, not deployment values. If you do not override them:

- RabbitMQ host `127.0.0.1`, port `5672`, vhost `/` (the container runtime definitions set
  `QRMCI_AMQP_HOST=localhost` explicitly as their compiled-in image default; `localhost` always
  means the current container's own loopback address, on every Docker installation, not just
  Docker Desktop — it only works if a broker runs inside that same container.
- RabbitMQ credentials `guest` / `guest`
- log directory `/var/log/qrmci`
- task queue `qrmci.tasks.queue`
- compiler queue `compiler.tasks.queue`
- scheduler queue `scheduler.tasks.queue`
- submitter queue `submitter.tasks.queue`
- backend status queue `backend.status.queue`
- results queue `test.results.queue`
- QDMI driver `/usr/local/lib/qrmci/libqdmi_example_driver.so` (a filesystem path, not a library
  stem, matching where the runtime container images install it — see
  [the device boundary section](using-the-library.md)), device `C++ Device with 5 qubits`, client
  token `token`

These compiled-in defaults are intended for development. In particular,
the default device name and client token refer to the example-device
configuration.

Device-specific distributed worker images instead provide their own QDMI
driver and device library. Their driver path may retain the historical
`libqdmi_example_driver.so` name for compatibility, but this does not imply
that the example driver or CXX device is installed.

Configure the actual device display name, device ID, credentials,
RabbitMQ connection, and queue names before starting a distributed
worker. An unconfigured worker is not expected to open a real device
successfully.

## Confirm the daemon started

Each daemon logs to the console and, when the log directory is writable, to `daemon.log` under
`QRMCI_LOG_DIR` (default `/var/log/qrmci`). Watch for, in order:

1. no configuration error — a malformed TOML file makes the process log
   `Failed to load configuration: ...` and exit with status 1
2. the device opening cleanly — a driver that cannot be loaded, a device name the driver does not
   report, or a QDMI version this build cannot speak all make the standalone daemon and the worker
   log `Could not open the QDMI device: ...` and exit non-zero. A device that opens but cannot be
   read logs `Could not read the QDMI device: [<kind>] ...` and also exits non-zero: a daemon with
   no backend to offer does not start.
3. the backends the process knows about. The standalone daemon and the worker log
   `Available backends:` followed by one `Backend: <name>, Qubits: <n>, Status: <n>` line per entry,
   taken from their live QDMI connection. The selector starts with an empty registry and fills it
   from the worker status messages that arrive on `[selector].backendStatusQueue`.
4. the start banner — `Starting MQSS QRM&CI Daemon.`,
   `Starting MQSS QRM&CI Distributed Backend Selector.`, or
   `Starting MQSS QRM&CI Distributed Worker.`
5. a quiet poll loop. With no work on the intake queue, a healthy daemon logs nothing further; it
   wakes every `common.stagePollInterval`, refreshes its backend registry entry, and polls the queue
   again.

A device that fails _later_, once the daemon is running, does not stop it: the refresh logs
`Could not refresh the backend status: [<kind>] ...` and skips that turn, so the registry entry's own
time-to-live governs how long the last good snapshot stands and a device that recovers is picked up
on the next slot. The worker additionally publishes nothing in that turn, rather than telling the
selector it is healthy.

If the broker is unreachable, the daemon does not exit. Each turn logs a warning of the form
`Could not read from queue '<queue>': ...` and the loop retries, so the daemon connects on its own
once RabbitMQ becomes available. A steady stream of those warnings means the broker, credentials, or
queue names are wrong — not that the daemon has died.

## Verify it works

The `tests/integration/` checks are self-contained: each one spawns and tears down its own
`qrmcid-standalone` (or, for `TestSubmitTaskDistributed`, both distributed daemons) rather than
talking to a deployment you started yourself, so they verify this build's own pipeline end to end
rather than a daemon you have already deployed elsewhere. For the baseline submission path, build
the integration targets (`-DQRMCI_RUN_INTEGRATION_TESTS=ON`, see
[Development Guide](development-guide.md)) and run:

```bash
ctest --test-dir build/tests --output-on-failure -R '^TestSubmitTask$'
```

A successful run means the spawned daemon selected a backend, compiled the submitted task, and
executed it, and a result rather than a cancellation came back on the result queue. To check an
already-deployed daemon instead of this build's own, send a `mqss.QuantumTask` to its configured
input queue with any RabbitMQ client and read the result back from the queue you set as
`result_destination` — `tests/integration/TestSubmitTask.cpp` shows the message shape.

## Where to go next

- To compose the pipeline differently instead of running a shipped daemon, see
  [Build custom QRM&CI workflow](using-the-library.md).
- To change QRM&CI itself, see [Development Guide](development-guide.md).
