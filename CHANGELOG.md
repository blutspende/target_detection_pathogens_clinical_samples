# Changelog

## Unreleased

* Pin the tested Python/R dependencies, add explicit installation and environment checks, and document model/reference availability.
* Add offline demos with checked outputs, including actual classifiers on small artificial references.
* Allow explicit input, address-space and time budgets while preserving defaults, input checks and inherited process limits; record the effective memory cap.
* Keep runtime scratch files and cooperative locks inside the checkout; fix the main shell wrapper's executable permission.
* Remove historical root logs/work notes; retain provenance under `docs/port/` and add MIT licensing and citation metadata.

## 4.1 — Revision-v4.1

* Portable configured controller, hash/ID/fold gates, guarded output roots and bounded resource accounting.
* TDPCS unfiltered sample-taxon decision by default; independent Kraken2-Arm and BLASTn-Arm.
* Mandatory matched-c0 annotation; optional frozen NC4_MIN3 and P4_NESTED_NC decisions, preserving the original baseline and all reasons/scores.
* Read-only historical import through an explicit naming adapter; no new classification or fitting in benchmark reuse.
* Separate paired six-flowcell FN/FP intervals and explicit c4/c5 trade-off reporting.
* Unit/integration suite, synthetic acquisition smoke and 48-library baseline regression documented in the build report.

Phase-A documents under `docs/port/` describe the historical 4.0 plan and remain provenance. This release's implementation and acceptance are described by `V41_BUILD_REPORT.md`.
