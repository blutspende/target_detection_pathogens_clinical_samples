#!/usr/bin/env bash
# Source this file in Bash after following INSTALLATION.md.
if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
    printf '%s\n' 'Use: source shell/activate.sh' >&2
    exit 2
fi
tdpcs_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ ! -f "$tdpcs_root/.venv/bin/activate" || ! -d "$tdpcs_root/.r-library" ]]; then
    printf '%s\n' 'Install the Python and R environments first; see INSTALLATION.md.' >&2
    unset tdpcs_root
    return 2
fi
source "$tdpcs_root/.venv/bin/activate"
export R_LIBS_USER="$tdpcs_root/.r-library"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
unset tdpcs_root
