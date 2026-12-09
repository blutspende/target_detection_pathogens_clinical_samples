# Revision-v4.1 entry points

Use `python3 -B scripts/tdpcs_v4.py --config <file>`, or `shell/base`, `shell/launch_tdpcs.sh`, `shell/run_tdcs_main.sh`, `shell/run_tdcs_dev.sh`. They forward arguments to the same controller. `--version` reads the central VERSION file. The historical negative wrapper forwards the same explicit configuration to the shared controller; it implies no negative-only selection. Control roles come from the samples manifest. Desktop/GUI/installer entries are unsupported and exit without installation.
