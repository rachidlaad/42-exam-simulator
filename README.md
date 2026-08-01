# Local 42 Piscine C exam simulator

An installable Linux/WSL simulator for the `examshell` → Git push → `grademe`
workflow. A master exam contains **10 exercises**, awards **10 points per
exercise**, and runs for **four hours**. The grading boundary is the local bare
repository, not the student's working tree: `grademe` clones the remote into a
native Linux temporary directory and grades only its latest pushed commit.

The standard catalog contains all **68 unique statements** from the configured
source page plus four simulator fixtures. **61 standard exercises** have
reviewed hidden graders. The separate final-exam catalog adds **108 graded
algorithm exercises** across Levels 3–6, for **180 catalog entries** and **169
gradable exercises** in total. The repository does not contain student C
solutions.

## Quick installation (Ubuntu / WSL)

Make sure Docker Desktop is running with WSL integration enabled, or start the
Docker daemon on native Linux. Then copy and run these commands:

```sh
sudo apt update
sudo apt install -y git python3 python3-venv

cd "$HOME"
git clone https://github.com/rachidlaad/42-exam-simulator.git
cd 42-exam-simulator
chmod +x install_local.sh
./install_local.sh

grep -qxF 'export PATH="$HOME/.local/bin:$PATH"' "$HOME/.bashrc" \
  || echo 'export PATH="$HOME/.local/bin:$PATH"' >> "$HOME/.bashrc"
export PATH="$HOME/.local/bin:$PATH"

mkdir -p "$HOME/42-exam-session"
cd "$HOME/42-exam-session"
examshell
```

Use `exam` for both the login and password. For later sessions, run:

```sh
cd "$HOME/42-exam-session"
examshell
```

Start the intense final exam with:

```sh
examshell -final -hard
```

To use only the original reviewed catalog:

```sh
examshell -final -hard -onlycatalog
```

To verify the installation:

```sh
docker info
examshell --help
grademe --help
status --help
```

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

On WSL with Windows Terminal installed, create the clickable Ubuntu Desktop
launcher with:

```sh
powershell.exe -NoProfile -ExecutionPolicy Bypass \
  -File "$(wslpath -w scripts/create_windows_shortcut.ps1)"
```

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
Passing an exercise adds 10 points, keeps its subject visible, and unlocks the
next subject. Exercises are canonically deduplicated, so neither an exact
exercise nor an equivalent fixture can appear twice in one exam. Exam levels
advance from 1 through 10, while difficulty is constrained to move only
forward: Beginner → Intermediate → Advanced → Expert. The last two positions
are selected from reviewed exercises that require `malloc`.

Set a minimum difficulty with `-hard N` (or `--hard N`). For example:

```sh
examshell -hard 3
```

This selects only Level 3 and Level 4 exercises. The normal 10-slot difficulty
plan is raised to the requested floor, so Level 3 produces eight Level 3
exercises followed by two Level 4 exercises. Existing sessions are never
silently replaced; use `exam-reset -hard 3 --yes` to archive a session and
start a fresh Level 3+ exam in the same workspace.

Disable the four-hour deadline with:

```sh
examshell -timeoff
```

The setting persists for that session and `status` reports an unlimited
remaining time. It can be combined with difficulty filtering:

```sh
examshell -hard 3 -timeoff
```

Useful commands:

```sh
status
finished
exam-reset
exam-import-subjects --url http://nigal.freeshell.org/42/exam-review.php
```

`status` shows current points and progress, timing, pushed commit, current and
total attempts, consecutive failures and cooldown, failure counts grouped by
reason, the session's minimum difficulty and timer state, the most recent safe
failure diagnostics, and a per-exercise history with attempts and failures.
Future exercise names remain hidden in exam mode.

## Eight-hour final exam

Run the dedicated final format with:

```sh
examshell -final -hard
```

It creates an eight-hour exam with exactly 20 exercises and a gradual curve of
five exercises at each of Levels 3, 4, 5, and 6. Points depend on difficulty:

| Difficulty | Points per exercise |
| --- | ---: |
| Level 3 — Advanced | 4 |
| Level 4 — Expert | 5 |
| Level 5 — Master | 5 |
| Level 6 — Extreme | 6 |

The complete curve totals 100 points. Selection uses system randomness for
every new session, chooses 20 distinct algorithm
families, limits every broad category to at most four exercises, and mixes
advanced strings, dynamic programming, sequences, optimization, grids, and
graphs. It has no forced malloc tail. The 108 final exercises use varied
allowed-function profiles drawn from the original catalog: `write`, `malloc`,
`free`, `atoi`, `printf`, and `exit`. Some exercises permit dynamic allocation,
some do not, and allocation exercises can appear anywhere in the schedule.
Difficulty comes from reasoning, correctness, edge cases, and complexity—not
from forcing every exercise into the same function restrictions.

The final mode has 27 algorithm families, each with a reviewed Level 3, 4, 5,
and 6 pressure variant. Only the active subject is visible. Run `status` to see
the earned points for every completed exercise without revealing future tasks.

To archive the current final session and generate a different one:

```sh
exam-reset -final -hard --yes
```

### Original-catalog-only final

Run:

```sh
examshell -final -hard -onlycatalog
```

This keeps the eight-hour timer and 20-exercise final structure, but randomly
selects 20 unique exercises from the 22 reviewed Level-4 exercises in the
original source catalog. Generated `final_*` exercises are completely excluded.
Every exercise is worth 5 points, for a 100-point total. The catalog-only final
uses its own workspace and never replaces an expanded final session.

Use `examshell -onlycatalog` without `-final` for the normal four-hour,
10-exercise original-catalog exam.

Every command accepts `--workspace PATH`. Alternatively, set
`EXAM_SIMULATOR_HOME` to the exam workspace path.

## Modes

`examshell --mode exam` enables the four-hour time limit, a 10-exercise
difficulty curve, one active subject, safe per-test failure diagnostics, no
skipping, and non-blocking cooldowns. Diagnostics reveal failed group names and
error categories but keep hidden inputs and expected values secret. Failed
attempt delays default to 0, 30, 60, 120, then 300 seconds.

`examshell --mode practice` has no time limit or cooldown, exposes all public
subjects, and shows the same failed test-group diagnostics. Select or skip to a
fixture with:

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
`wrong output`, `timeout`, `runtime error`, or `accepted`, plus safe diagnostics
such as compiler messages, signal/exit status, output-mismatch class, and the
failed hidden group. An expired or already-finished session is reported as a
session condition and is never mislabeled as a student runtime error.

## Importing subjects

The importer downloads and caches raw HTML, parses assignment metadata and
public statements, stores source URL/import timestamps, and writes
`exercises/import-report.json`. It refuses to replace entries marked
`"reviewed": true` unless `--force` is supplied. If downloading fails, cached
HTML is used; without a cache, the bundled local catalog is retained.

Answer, correction, and solution sections are truncated and never stored.
Imported examples are statement text only—not grading tests. Hidden grading
specifications live separately under `exercises/graders/`, and
`registry.json` is the explicit eligibility boundary. Newly imported
statements are marked non-gradable and are not scheduled until a reviewed
hidden grader is registered.

## State, reset, and traces

State writes are atomic and `grademe` uses an exclusive non-blocking lock.
`exam-reset` asks for confirmation, archives the whole old workspace beside the
new one, and creates a fresh bare remote. `finished` ends the current session
without deleting student work. The older `finish` spelling remains available
as a compatibility alias.

Append-only JSON-lines logs are written to:

- `traces/events.log`
- `traces/grademe.log`
- `traces/git.log`

Passwords are never logged.

Configuration is in JSON-compatible YAML:

- `config/exam.yml` — four-hour duration, 10-slot difficulty plan, points per
  exercise, Docker image, malloc-tail count, and fallback policy;
- `config/cooldowns.yml` — consecutive-failure delays.

## Tests and demonstration

Run the complete suite:

```sh
./scripts/run_tests.sh
```

The suite covers the original 20 required behaviors plus the 68-source catalog,
61-grader registry, 10-step scoring, four-hour timing, pushed-only grading,
exact bytes, compile/forbidden/timeout/crash results, cooldowns, resume,
locking, malloc-tail scheduling, and hidden-harness isolation.

See the recorded [demonstration transcript](docs/demo-transcript.txt).
