# Tests Directory

This directory contains the Robot Framework test scripts and related files for the `robot-terminal-runner` project.
This folder is to check that your tmux and python enviroment is working correctly.

## Contents

- `tmux_robot_test.robot`: The main Robot Framework test script that automates tmux session interaction.
- `tmux_output.log`: The log file where the output from the tmux session is saved. This file is generated when the test is run.
- `output.xml`, `log.html`, `report.html`: Robot Framework output files generated after running the test.
- `run_test.sh`: Script to run the test.
- `clean_up.sh`: Script to clean up after testing.

## How to Run the Test

From `tests/`, run `./run_test.sh`. It uses `../venv/bin/robot` when available
and falls back to `robot` on your PATH. Reports and the pane log go to `tests/`.
Each run creates a private tmux socket and closes its own session on success
or failure. The cleanup script removes only the generated files.

### Steps:

1. **Set up a virtual environment if needed**

   - The virtual environment should be located in the project root directory (`../venv`).
   - If you haven't set it up yet, navigate to the project root and create it:

     ```bash
     python3 -m venv venv
     source venv/bin/activate
     pip install -r requirements.txt
     deactivate
     ```

2. **Run the Test Script:**

   ```bash
   ./run_test.sh
   # After reviewing the results
   ./clean_up.sh
   ```

Run the offline tests from the project root with `python -m unittest discover -s tests`.
They use a stub tmux executable.
