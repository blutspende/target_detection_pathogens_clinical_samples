# VFIX3 REVIEW1 packaging fix

VFIX3-R1 identified saved result/provenance attachments promised by the compact
supplement but absent from its declared ZIP. The successor delivery copies
those files without changing data, scientific locks or results. The packaging
utility checks the complete declared member set independently of the ZIP's
internal hash manifest. Its regression test rejects a valid, internally
consistent ZIP that omits an announced attachment.

Canonical build evidence and final delivery list are in the project directory:

- `revision/port/VFIX3/VFIX3_FIX_SUMMARY.md`
- `revision/port/VFIX3/ORCHESTRATOR_GATE_INPUTS.json`
- `revision/port/VFIX3/fix1_final/checks/`

`VFIX3_FIX_SOURCE/` preserves byte-identical copies of the three segment
orchestration scripts. Run their canonical copies under
`revision/port/VFIX3/code/`, where the established `common.py` and source
auditor resolve the project paths. These are one-time, no-clobber build scripts;
the copies here preserve the implementation, not a second output location.

Validation: three packaging regressions, two tests of the actual DOCX writer,
source/archive read-back, retained source-cell checks, DOCX/Markdown parity,
OPC structure and immutable-lock verification passed. Reports bind each result
to its exact sources. Existing external conversion evidence applies to the
predecessors; the final COMPLETE successor list requires a new external gate.
Visual PDF readability remains UNKLAR. Strict single-file compliance remains
PARTIAL pending TIMO-PORTAL. No publication or deployment is authorised by this
packaging commit.
