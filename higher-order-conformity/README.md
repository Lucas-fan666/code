# Higher-order conformity: simulation and diagnostics

This directory contains simulation and analysis code, result tables, a diagnostic source snapshot, network/task aggregate blocks, and the simulated per-task result table split into two parts.

## Diagnostic analysis

```bash
python3 diagnostics/restore_tasks.py
python3 -m pip install -r diagnostics/requirements.txt
python3 diagnostics/code/analyze_diagnostics.py --source-root diagnostics/source_snapshot
python3 diagnostics/code/plot_revision.py
```

The script reconstructs the task table and verifies its SHA-256. See diagnostics/README.md for methods and parameters. Re-running the simulations requires the original contact inputs in diagnostics/source_snapshot/data. They are not included here: consult simulation/data/sources.json and the data providers, and obtain them subject to the providers' terms. Source attribution is provided in simulation/DATA_LICENSE.md.

## Remaining gaps

The historical 692 MB simulation/data/analysis.sqlite, raw school/hospital contact records, historical observed-contact trajectories, and human-judgment raw and prediction tables are not included in this repository. The historical pipeline and human-judgment analysis therefore cannot be fully reproduced from this snapshot alone. Establish a rights-checked, publicly accessible data archive and update this README before submission. Human-judgment records assess density-based reference prediction; they do not directly estimate the joint-support parameter.
