# Command-line entry points

Use `python3 -B scripts/tdpcs_v4.py --config <file>`, or `shell/base`, `shell/launch_tdpcs.sh`, `shell/run_tdcs_main.sh`, `shell/run_tdcs_dev.sh`. They forward arguments to the same controller. `--version` reads the central VERSION file. The historical negative wrapper forwards the same explicit configuration to the shared controller; it implies no negative-only selection. Control roles come from the samples manifest. Desktop/GUI/installer entries are unsupported and exit without installation.

Activate the [project environment](INSTALLATION.md) first with `source shell/activate.sh`. Shell wrappers retain the same arguments and exit status as the Python entry point. For a first execution without study resources, use `python3 -B scripts/run_demo.py --output runs/demo --mode reuse`; see [demo outputs](docs/DEMO.md).
