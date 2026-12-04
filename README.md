# Robot Terminal Runner

## Description

A Python-based automation tool using Robot Framework to attach to tmux or terminal sessions, execute scheduled commands, and provide detailed logs.

## Project Structure

- **src/**: Source code directory.
- **tests/**: Robot Framework test cases.
- **docs/**: Project documentation.

## Getting Started

### Prerequisites

- **Python 3.8 or higher**: [Download Python](https://www.python.org/downloads/)

### Installation

1. **Clone the repository:**

   ```bash
   git clone /robot-terminal-runner.git


## Usage

### Running the Robot Framework Test

1. **Activate the Virtual Environment:**

   ```bash
   source venv/bin/activate
   ```

## Test descriptions

Robot Framework tests can carry a YAML description: purpose, tags,
hardware, and related fields. The format is in
[docs/test-descriptions.md](docs/test-descriptions.md).

Apply a catalog when running tests:

```bash
robot --prerunmodifier src/test_descriptions.py:examples/tmux_robot_test.yaml tests/tmux_robot_test.robot
```

Check that the catalog still matches the suites:

```bash
python -m src.test_descriptions check examples/tmux_robot_test.yaml tests/tmux_robot_test.robot
```

`examples/kfsw-hil.yaml` is a draft catalog for the K-FSW tests/hil
suites.