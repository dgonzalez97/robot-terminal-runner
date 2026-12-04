# Test descriptions

Robot Framework tests in this project can carry a YAML description. The
description is the source for a test's documentation and for extra tags,
and it can be checked against the suite files when names drift.

One file may describe a single suite or a whole catalog. Both shapes
hold the same test entries.

## File shape

A catalog is a mapping with one key, `tests`:

```yaml
tests:
  - id: tmux.schedule-command
    suite: Tmux Robot Test
    test: Schedule Command Execution in Tmux
    purpose: Attaches to a tmux session, waits, runs an echo, and checks the pane.
    tags: [tmux, smoke]
    requirements: []
    hardware: ["none"]
    duration_s: 10
    destructive: false
    preconditions:
      - tmux is installed
    evidence:
      - tests/tmux_output.log
```

A file may instead be a bare list of those same entries. Use that for
one suite. Do not add other top-level keys.

## Fields

Every entry has these keys and no others.

| Field | Type | Meaning |
| --- | --- | --- |
| `id` | string | Stable id, unique in the file. |
| `suite` | string | Robot Framework suite name. |
| `test` | string | Exact test name. |
| `purpose` | string | One or two sentences. |
| `tags` | list of strings | Tags to add to the test. |
| `requirements` | list of strings | Requirement ids. Empty when none are known. |
| `hardware` | list of strings | Hardware the test needs. |
| `duration_s` | number or null | Estimated seconds. Null when unknown. |
| `destructive` | bool | True when the test resets, erases, or reflashes a board. |
| `preconditions` | list of strings | What must already be true. |
| `evidence` | list of strings | What the test produces: logs, captures, counters. |

`hardware` is not a closed list. Examples are `none` (no board),
`nucleo`, `pico`, `can-adapter`, and `radio`. Quote `none` so it stays a
string. `duration_s` is a number or `null`, not `yes` or `no`.

The suite name is the name Robot Framework gives the file. Take the file
name without `.robot`, turn underscores into spaces, and use title case
when that name is all lowercase. `tmux_robot_test.robot` is
`Tmux Robot Test`. `csp-iperf.robot` is `Csp-Iperf`. The test name is
the heading in `*** Test Cases ***`, unchanged.

Leading and trailing whitespace on strings is ignored. An empty string
is rejected.

## Validation

The loader rejects a catalog that has any of these:

- an unknown key, at the top level or on a test
- a missing required key
- a value of the wrong type, including a string where a list is required
- an empty `id`, `suite`, `test`, or `purpose`
- a negative `duration_s`, or a bool used as a duration
- the same `id` twice
- two entries for the same suite and test
- a duplicate key inside one mapping
- YAML that does not parse
- a file that is not a list and not a `tests` catalog

The error names the file. When the problem is a test, it also names that
test's `id`, or its test name, or the item number if neither is set.

## Pre-run modifier

```bash
robot --prerunmodifier src/test_descriptions.py:examples/tmux_robot_test.yaml tests/tmux_robot_test.robot
```

The path points at this module. Robot Framework instantiates the class
whose name matches the file. The catalog path is the argument after the
colon. It is opened from the current working directory when it is relative.

For each test whose suite name and test name match an entry, the modifier:

- replaces the test documentation with the id, the purpose, and the other fields
- adds the entry's tags, and keeps tags already on the test
- adds the tag `destructive` when `destructive` is true

Other tests are left as they are. The modifier does not remove tags.

The documentation block looks like this:

```text
tmux.schedule-command

Attaches to a tmux session, waits, runs an echo, and checks the pane.

Requirements: none
Hardware: none
Duration: 10s
Destructive: no
Preconditions:
- tmux is installed
Evidence:
- tests/tmux_output.log
```

`Duration: unknown` is used when `duration_s` is null. An empty list is
shown as `none`.

## Check

```bash
python -m src.test_descriptions check <catalog> <robot files or directories...>
```

The command reads the catalog and the given robot files or directories.
It prints two lists when something does not line up:

- tests that have no description
- descriptions whose suite and test are not in those files

The exit status is 1 when either list is non-empty, and when the catalog
or a robot path cannot be read. The exit status is 0 when they match, and
the command prints `ok`.

A description matches a test only when both the suite name and the test
name are the same. A directory is walked into its files. The suite name
used for a test is the name of the file suite, not the folder.

## K-FSW draft

`examples/kfsw-hil.yaml` is a draft catalog for the suites in K-FSW
tests/hil. Requirement ids are not written in those suites, so
`requirements` is empty. Durations are not measured there, so
`duration_s` is null. Lines marked `TODO(owner)` are those gaps. Do not
invent requirement ids to fill them.
