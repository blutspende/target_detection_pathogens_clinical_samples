# Umsetzung I01–I12 in Revision-v4.1

**Status update accompanying FIGV11, 9 December 2026:** C6/I10 and C7/I09 have completed their separate evaluations with `EVALUATED_NOT_INTEGRATED`. They did not change the v4.1 pipeline. See [current scoring status](../READ_SCORING_STATUS.md); the dated implementation records below retain their original scope.

Die Phase-A-Entscheidungen bleiben als Herkunftsdokumente erhalten. `V41_PHASE_A_DISPOSITION.tsv` ordnet alle fünf Übernahmen und alle 448 Anpassungen einzeln den neuen Komponenten und Nachweisen zu. Eine Anpassung bedeutet fachliche Extraktion/Vertragsmigration, nicht Kopieren von 448 historischen Workern oder einmaligen Supervisorrechten. Archivierte Artefakt-/Patch-/Branchprüfungen werden durch die aktuelle Suite und gebundene Regression ersetzt. Bestehende Manuskript-/Parallelstränge werden nicht ausgeführt.

| ID | Umsetzung / Status | Konkreter Beleg |
| --- | --- | --- |
| I01 | Pflicht-Kontrollbündel mit Basiscall, Counts/Nennern, Paarung, Enrichment, Gate und optionaler Entscheidung | `scripts/negctrl_v4.py:compare`, `scripts/tdpcs_v4.py:run_samples`, Regressionsdatei `NC_ANNOTATIONS.tsv` |
| I02 | Low-support, Poolgröße, Referenzexposition, Pseudocountanteile als Annotation | `scripts/negctrl_v4.py:compare`; keine weitere Schwelle |
| I03 | Drei eigenständige Armketten mit eigenen Modellen/Reports | `scripts/contracts_v4.py:ARMS`, `tests/test_acquisition_v4.py`, `tests/test_v4.py:test_single_arms_no_other_tool_needed` |
| I04 | Versionierter read-only Import, SHA256-/ID-/Feature-/Fold-Gates, neue Migrationsreceipts | `scripts/import_v4_evidence.py`, `scripts/models_v4.py`, `scripts/legacy_adapter/benchmark_preflight_v4.py`, `SOURCE_SNAPSHOT.json` und `REGRESSION_RESULT.json` |
| I05 | Geschützte neue Outputs, Symlink-/Overlap-/Existing-Target-Abweisung, Hashbindung, kein Modellfallback; Vertragsprüfung vor Akquisition. REVIEW1/R1: auch internen Temp-Pfad vor jeder Anlage und Kindverzeichnis vor Prozessstart prüfen; Cleanup ab Kontextanlage | `scripts/guard_v4.py`, `scripts/runtime_log.py:63`, `scripts/tdpcs_v4.py:acquire_sample`, `tests/test_v4.py`, `tests/test_runtime_log.py`, `revision/port/B41/fix1/RUNTIME_GUARD_PROBE.json` |
| I06 | Headless Kern ohne Supervisor-/Manuskript-/EPI2ME-Workflowimporte, explizite Tools | `scripts/` Importclosure; `docs/CONFIGURATION.md` |
| I07 | FN-/FP-Zielkonfliktbericht, c4/c5 separat, getrennte Common-/Native-Anker, gepaarte CIs und vollständiger historischer P3-Vergleich | `scripts/reuse_regression_v41.py:tradeoff,render_tradeoff`, `TRADEOFF_REPORT.md`, historische Tabellen unter `adapter_raw/` |
| I08 | Stufenweise Ressourcenbilanz; Kontrollen einmal je Library gemessen; Lifetime-RSS ausdrücklich bezeichnet | `scripts/runtime_log.py`, `timing.jsonl`, `STATUS.json`; reale Comparator-Laufzeit nicht erfunden |
| I09 | In Bearbeitung/Prüfung (Segment C7): neue kontrollinformierte Regel mit unabhängiger Bestätigung. P4 bleibt als exploratives gesperrtes Vergleichsverfahren integriert, ohne Erfolgsfreigabe | Auftragsstatus Timo t146u, `revision/port/A2/AUTHORIZATION.md`; bisherige Evidenz: `docs/NEGATIVE_CONTROL.md`, `revision/port/P4/P4_STATUS.json` |
| I10 | In Bearbeitung/Prüfung (Segment C6): neue Konflikt-/Alignmentmerkmale und vorab festgelegte Validierung; kein Ergebnis vorweggenommen | Auftragsstatus Timo t146u, `revision/port/A2/AUTHORIZATION.md`; fachliche Herkunft: Phase A `IMPROVEMENT_PROPOSALS.md:I10` |
| I11 | PORT-A3: Hostaccounting vollständig geprüft; Genauigkeitsablation `STOP_NEEDS_RECLASSIFICATION` mit Teilergebnis, akzeptiert als Teilergebnis (Timo 03.12. 22:16). Beide Hostpässe bleiben v4.1-Default; FN-/FP-Wirkung und mikrobieller Verlust UNKLAR | `docs/port/V41_HOST_ABLATION_FEASIBILITY.md`; Projektpfad `revision/port/A3/A3_FEASIBILITY.md`, `A3_RESULTS.md`, `A3_STATUS.json`; Annahmevermerk `revision/port/A3/A3_ACCEPTANCE.md` (Ergebnisse unverändert) |
| I12 | verworfen (Entscheidung Timo t146u); nur als Limitation im Paper | Freigabe/Entscheidung im PORT-A2-Auftrag: `revision/port/A2/AUTHORIZATION.md`; fehlende externe Validierung bleibt eine Limitation |

Read-GLMM: Der historische Befund `FEATURE_GAP_NOT_RUN` bleibt gemäß `docs/P4_READ_GLMM_ASSESSMENT.md` dokumentiert. Die BLAST-Ergänzungssuche (Segment B5) bereitet den Read-GLMM-Weg vor (Auftragsstatus Timo t146u, `revision/port/A2/AUTHORIZATION.md`). Ein Suchresultat, vollständige Merkmale, Readfits oder ein Leistungsgewinn werden damit nicht behauptet. Keine Rekonstruktion fehlender Mismatch-/Gap-/qcovs-Merkmale aus gerundeten Ersatzgrößen.

Statusfortschreibung PORT-A2, 03.12.2026: Die Angaben zu A3/C6/C7/B5 sind laufende Arbeiten gemäß Auftrag, keine Ergebnisabnahme. Deren Ergebnisse bleiben hier UNKLAR. I12 ist keine offene Bauanforderung mehr.

Statusfortschreibung 03.12.2026, 22:16 Europe/Berlin: A3/I11 akzeptiert als Teilergebnis (Timo, Widget). Beide Host-Abzugsschritte bleiben v4.1-Default. Die A3-Ergebnisdateien wurden nicht umgeschrieben. I09 ist Segment C7 (nicht A3). C6 und C7 starten nach erfolgreichem Abschluss von B5.
