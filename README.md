# Local 42 Piscine C exam simulator

An installable Linux/WSL simulator for the `examshell` → Git push → `grademe`
workflow. The grading boundary is the local bare repository, not the student's
working tree: `grademe` clones the remote into a temporary directory and grades
only its latest pushed commit.

The bundled catalog contains deliberately small simulator fixtures plus two
malloc function exercises. It does not contain exercise solutions.

## Requirements

- Linux or WSL
- Python 3.12 or newer
- Git
- Docker with a running daemon for safe grading
- a C compiler and `binutils` only if the less-secure host fallback is used

## Install

From this directory:

```sh
./install_local.sh
```

The installer creates an isolated environment under
`~/.local/share/exam-simulator`, links all commands into `~/.local/bin`, and
builds `exam-simulator-runner:latest` when Docker is active. Add
`~/.local/bin` to `PATH` if necessary.

For development:

```sh
python3 -m venv /tmp/exam-simulator-dev
/tmp/exam-simulator-dev/bin/pip install -e '.[test]'
docker build -t exam-simulator-runner:latest docker/
```

## Exam workflow

Start in the directory that should contain the `exam/` workspace:

```console
$ examshell --mode exam
login: exam
password: exam
```

This creates:

```text
exam/
├── .exam/state.json
├── .server/rendu.git
├── rendu/
├── subjects/
└── traces/
```

Only the active subject is exposed. Create its assignment directory manually,
then use normal Git commands:

```sh
cd exam/rendu
mkdir first_word
$EDITOR first_word/first_word.c
git add first_word
git commit -m "submit"
git push -u origin main
grademe
```

Uncommitted work and commits that have not been pushed are invisible to the
grader. The required layout is exact: for example,
`rendu/first_word/first_word.c`; placing the file directly in `rendu/` fails.

Useful commands:

```sh
status
finish
exam-reset
exam-import-subjects --url http://nigal.freeshell.org/42/exam-review.php
```

Every command accepts `--workspace PATH`. Alternatively, set
`EXAM_SIMULATOR_HOME` to the exam workspace path.

## Modes

`examshell --mode exam` enables the time limit, one active subject, hidden
failure details, no skipping, and non-blocking cooldowns. Failed attempt delays
default to 0, 30, 60, 120, then 300 seconds.

`examshell --mode practice` has no time limit or cooldown, exposes all public
subjects, and shows the failed test-group detail. Select or skip to a fixture
with:

```sh
examshell --mode practice --exercise ft_strdup
```

Credentials are always `exam` / `exam`.

## Secure grading

The Docker runner uses:

- no network;
- a read-only root filesystem;
- UID/GID `10001:10001`;
- all capabilities dropped and `no-new-privileges`;
- CPU, memory, process and wall-clock limits;
- a memory-backed temporary directory;
- read-only source/executable mounts;
- bounded stdout and stderr.

Student source is copied into a read-only compilation mount. Function harnesses
exist only in temporary compiler staging and are not mounted into the execution
container. The execution container receives only the compiled binary.

If Docker or the runner image is unavailable, grading fails closed. For trusted
development fixtures only, opt into the resource-limited host runner:

```sh
EXAM_SIMULATOR_ALLOW_HOST_FALLBACK=1 grademe
```

This prints a warning because host fallback cannot provide Docker's filesystem
and network isolation. Do not use it for a real exam.

## Allowed-function checks

Before linking, each submitted source is compiled to an object with
`-Wall -Wextra -Werror`. Undefined symbols from `nm -u` are compared with the
exercise allowlist and a small compiler-symbol allowlist. Source checks also
reject:

- extra or symlinked C sources;
- included `.c` files;
- suspicious function-renaming macros;
- process execution, networking, and filesystem APIs.

Real exam feedback is limited to `compilation error`, `forbidden function`,
`wrong output`, `timeout`, `runtime error`, or `accepted`.

## Importing subjects

The importer downloads and caches raw HTML, parses assignment metadata and
public statements, stores source URL/import timestamps, and writes
`exercises/import-report.json`. It refuses to replace entries marked
`"reviewed": true` unless `--force` is supplied. If downloading fails, cached
HTML is used; without a cache, the bundled local catalog is retained.

Answer, correction, and solution sections are truncated and never stored.
Imported examples are statement text only—not grading tests. Hidden grading
specifications live separately under `exercises/graders/`. Newly imported
statements are marked non-gradable and are not scheduled until a reviewed
hidden grader is added.

## State, reset, and traces

State writes are atomic and `grademe` uses an exclusive non-blocking lock.
`exam-reset` asks for confirmation, archives the whole old workspace beside the
new one, and creates a fresh bare remote. `finish` never deletes student work.

Append-only JSON-lines logs are written to:

- `traces/events.log`
- `traces/grademe.log`
- `traces/git.log`

Passwords are never logged.

Configuration is in JSON-compatible YAML:

- `config/exam.yml` — duration, score thresholds, Docker image, malloc-tail
  count, fallback policy;
- `config/cooldowns.yml` — consecutive-failure delays.

## Tests and demonstration

Run the complete suite:

```sh
./scripts/run_tests.sh
```

The suite covers all 20 required behaviors, including pushed-only grading,
exact bytes, compile/forbidden/timeout/crash results, cooldowns, scoring,
resume, locking, malloc-tail scheduling, and hidden-harness isolation.

See the recorded [demonstration transcript](docs/demo-transcript.txt).
