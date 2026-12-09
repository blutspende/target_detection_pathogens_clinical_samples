# Revision-v4.1 — PORT-B41 Baubericht

**Historical build report.** For the later C6/C7 evaluation outcomes accompanying FIGV11, see [current scoring status](../READ_SCORING_STATUS.md). Both extensions remain `EVALUATED_NOT_INTEGRATED`; the build evidence below describes its original snapshot.

**BUILD_COMPLETE nach Fix-Runde 1.** Branch `revision-v4.1`, Version 4.1. Fix-Runde 1: 78 Tests und Smoke bestanden; aktueller Dokumentationsstand PORT-A2: 83 Tests bestanden (Nachweise unten); die unabhängig geprüfte 48er-Reuse-Regression des ursprünglichen Builds bleibt erhalten. REVIEW1 war wegen R1 (MAJOR) BLOCKED; die Behebung mit neuen Nachweisen ist unten dokumentiert, eine erneute unabhängige Abnahme ist damit nicht vorweggenommen. Dieser Status ist keine wissenschaftliche Überlegenheits- oder allgemeine Filterfreigabe.

Projektwurzel P = `/home/tdinse/publications_timo/publication1_tdpcs`; alle folgenden `revision/...`-Pfade sind relativ zu P. Implementierung im Worktree `publ_pipeline_v4x_port_wt`. Ausgangscommit `18cdb4c4c5b47e92ea1bf72266991df86c0eb5f3`, Freigabe Timo t142u / Vorgaben t139u–t141u.

## Umsetzung je Anforderung

| Anforderung | Status | Umsetzung und Beleg |
| --- | --- | --- |
| 1 | PASS | VERSION=4.1; CLI Revision-v4.1; README/CHANGELOG/Installerhinweise und R-Pakete konsistent. Historische Phase-A-4.0-Dokumente sind gekennzeichnete Herkunft, keine aktuellen Nutzungshinweise. |
| 2 | PASS | Aktive Kennung tdpcs/TDPCS, Einzelarme Kraken2-Arm und BLASTn-Arm. Historische Kennungen ausschließlich durch scripts/legacy_adapter und dokumentierte Provenienzpfade; docs/LEGACY_MAPPING.md. |
| 3 | PASS | Ungefilterte Read-ID-Union pro Sample/Taxon, unabhängige Armfeatures/-modelle/-reports. Vorhandener Read-Konkordanzterm unverändert gemäß K41_STATUS.json/K41_CONCORDANCE_FINDING.md; Features nach kanonischer Speziesauflösung und vorab festgelegter Analyseprojektion (851/76859 → Analysegruppe 851, nur vollständig gruppenfähige BLAST-Ties, danach Agreement neu berechnet). Definition/Quellen: docs/ANALYSIS_PROJECTION.md; K41-Amendment PORT-A2-R1. Kein zusätzliches AND-Gate/Bonus, kein neuer Fit. |
| 4 | PASS | Pflicht-NC-Annotation und optionale NC4_MIN3/P4_NESTED_NC-Entscheidung mit Basiscall, Kontroll-IDs/Expositionen, Enrichment, Gate/Grund/P4-Scores; fehlend=nicht auswertbar. NC4/P4-Locks unverändert. docs/NEGATIVE_CONTROL.md berichtet adverse P3/P4-Werte. P4 ist eine separate gesperrte Scoreentscheidung und kann Calls ergänzen; keine erfundene Baseline-AND-P4-Regel. OOF-P4 nicht für unbekannte Deploymentproben freigegeben. |
| 5 | PASS | Alle 5 übernehmen/448 anpassen einzeln in V41_PHASE_A_DISPOSITION.tsv zugeordnet. I01–I08 umgesetzt; I09 (C7), I10 (C6) in Bearbeitung/Prüfung, ohne vorweggenommenes Ergebnis; I11 (A3) als Teilergebnis akzeptiert (Timo 03.12. 22:16), beide Hostpässe bleiben v4.1-Default. I12: verworfen (Entscheidung Timo t146u); nur als Limitation im Paper. Statusquelle: revision/port/A2/AUTHORIZATION.md und V41_IMPROVEMENTS.md. Historischer Read-GLMM-Befund FEATURE_GAP_NOT_RUN; B5 bereitet den Weg durch die BLAST-Ergänzungssuche vor, docs/P4_READ_GLMM_ASSESSMENT.md. |
| 6 | PASS nach R1-Fix | Explizite Config/Tools/Modelle, relative Configpfade, keine aktiven /home/diablo-Hardcodes. Output-/Symlink-/Hash-/Modell-/Runtimeguards; vorherige Modellprüfung vor FASTQ/Klassifikation. Interner Temp-Pfad samt Eltern vor mkdir/Kindverzeichnisanlage und Kindverzeichnis vor Prozessstart geprüft; Cleanup umfasst frühe Setupfehler. scripts/runtime_log.py:63; tests/test_runtime_log.py; revision/port/B41/fix1/RUNTIME_GUARD_PROBE.json. Stufenressourcen in timing.jsonl. |
| 7 | PASS | Read-only Retained-/Studienadapter; 1.255 manifestgebundene Quelldateien, SHA256/Größe, volle Read-ID-/S15-/OOF-/Fold-/Scopegates. Neue Portverträge bei unveränderten Quellverträgen. INPUT_AND_FOLD_GATES.json und SOURCE_SNAPSHOT.json im Regressionsbaum. |
| 8 | PASS | Generator scripts/reuse_regression_v41.py:tradeoff/render_tradeoff plus erzeugter TRADEOFF_REPORT.md; FN/FP getrennt, c4/c5 und Einzelarme, gepaarte 10.000 sechs-Block-Ziehungen. Keine gematchte Überlegenheitsbehauptung. Gemessene Richtungen unten. |
| 9 | PASS | PORT-A2: 83 Python-unittest-Methoden, 0 Fehler, 0 Skips (revision/port/A2/tests/tests_complete.json); Fix-Runde 1 historisch: 78 Methoden, 0 Fehler, 0 Skips; darin vier echte synthetische R-Suiten und neun neue Temp-Regressionstests. Keine Inflation durch zusätzliche R-Assertions/P2-Fixtures. revision/port/B41/fix1/tests_complete.json und suite.stderr.log/.stdout.log. |
| 10 | PASS | Smoke nach Fix erneut bestanden: revision/port/B41/smoke/fix1/SMOKE_RESULT.json. Reuse-Adapter und gemockte synthetische Klassifikationsevidenz; 200 echte retained Reads, keine echte Klassifikation/Fits. Mini-DB-Komponenten/Host-/Klassifikator-Stubs und echte R-Inferenz zusätzlich in Integrationstests. |
| 11 | PASS | 48 Libraries, alle drei Arme, ungefiltert/NC4-Sensitivitäten/P4, exakte TP/FP/FN/TN je Library/Arm, primäre NC4-Gates/Calls und P4-Scores/Calls. Voller P3-Replay inklusive 15.120 benannter/3.780 voller Rastertests; gepaarte Intervalle zusätzlich gegen P3/P4/K41 geprüft. Keine neue Suche/Fits auf äußeren Blöcken. |

## PB-Teilstand: Prüfung und Disposition

73 initial geänderte/unversionierte PB-Pfade wurden vor Bearbeitung mit Status/SHA256/Größe erfasst (`revision/port/B41/PB_INPUT_INVENTORY.json`, `PB_TRACKED_START.diff`). Die vom Auftrag genannte t137u-Sicherung blieb unverändert. Der vollständige Datei-für-Datei-Nachweis steht in `V41_PB_REVIEW.tsv` und `revision/port/B41/PB_DISPOSITIONS.json`: 72 Dateien nach Prüfung/Test verwendet, die alte VERSION-Datei verworfen und durch 4.1 ersetzt. Verwendet bedeutet mit den dokumentierten Anpassungen, keine ungeprüfte Übernahme. 28 Quellenbindungen des PB-Source-Maps wurden vollständig nachgehasht, 28/28 gleich (`PB_SOURCE_MAP_VERIFICATION.json`).

Geprüfte Komponenten: Evidence/Taxonomie/Scope/Union über unabhängige synthetische Fachoracles; R-Modelle über volle Fitmatrix, Fixed-effect-Algebra, train-only Scaler/Schwellen und Leakage-/Artefaktmutationen; Guards/Controller über Pfad-/Hash-/Fehler-/E2E-Tests; eingefrorener P3-Rechner durch vollständigen Tabellenreplay. Die PB-Berichts-/Preflightdateien wurden in den dokumentierten historischen Adapter verschoben.

Verworfen wurden die PB-Komponenteneinstellungen Version 4.0, historischer kombinierter Arm als neue öffentliche Kennung, Ausgabewurzel PB und der Default ohne privilegierten finalen Basiscall. Sie sind ersetzt durch 4.1, TDPCS, B41 und `annotate` mit `final_call=base_call`. P4, explizite Zielkonflikt-CIs und Quellstabilitätsprüfung wurden ergänzt. Der PB-Inferenzpfad hatte zwei Integrationstestfehler durch weitergereichte alte Reuse-Referenztabellen; diese wurden entfernt. Ein späterer Zwischenlauf wurde durch meine parallele Produceränderung ungültig und stoppte am Contractguard. Der Abschlussreview ergänzte außerdem eine abfangbare Wall-Deadline, damit aktive Kindprozess-/Lock-Kontexte aufräumen. Der anschließende unveränderte Schlussstand besteht 69/69 Tests. Frühere Ergebnisse bleiben als Entwicklerhistorie erhalten.

## Commits und Validierung

Implementierung: `43b2561aa0307939057f6b77cbbee06b04027f0e` — `V41: build portable TDPCS pipeline with mandatory NC annotation and frozen reuse regression`. Deadline-Cleanup-Korrektur: `7ea4949632960c2808096a531fc8acc822e3090f` — `V41: clean up running children when the invocation deadline expires`. Der zusätzliche Test beendet einen laufenden Kindprozess durch die Eltern-Deadline und prüft das Exit-/Ressourcenprotokoll. Bericht und Ergebnisdokumentation liegen im Dokumentationscommit (Hash über den folgenden Git-Befehl). Vollständige finale Commitliste: `revision/port/B41/B41_STATUS.json`; Dokumentationscommit zusätzlich über `git log -1 -- docs/port/V41_BUILD_REPORT.md`. Keine Pushes/Tags/Veröffentlichung.

Ursprüngliche Bauabnahme vor REVIEW1: alle folgenden Befehle aus dem Worktree; exakte Befehle/Logpfade in `revision/port/B41/COMMANDS.json`. Aktuelle Fixnachweise folgen im nächsten Abschnitt.

```bash
nice -n 10 python3 -B scripts/run_tests_v4.py --result ../revision/port/B41/tests_complete.json
nice -n 10 python3 -B scripts/smoke_v4.py --output ../revision/port/B41/smoke/release --retained-source ../revision/wp4/s07k_v4/tdpcs/tdv1_barcode17
nice -n 10 python3 -B scripts/tdpcs_v4.py --config ../revision/port/B41/reuse_release_config.json
```

Tests: **69 bestanden, 0 fehlgeschlagen, 0 übersprungen**, 89.172 s. Vier Methoden starten die synthetischen R-Suiten; deren Assertions und die 43 P2-Fixtures werden nicht nochmals als Python-Tests gezählt. Reale Host-/Klassifikatorprogramme wurden dabei durch Stubs ersetzt, R-Sample-Taxon-Fits betreffen ausschließlich synthetische Testdaten.

Smoke: **PASS**, 4.800 s, 0.439 GiB Peak-RSS; acht synthetische Libraries/64 eligible Reads, 2.520 benannte/630 volle synthetische Rastertests und 10.000 gepaarte Ziehungen. Zusätzlich 200 vorhandene Reads aus `revision/wp4/s07k_v4/tdpcs/tdv1_barcode17`, Post-host-Nenner 8.814 unverändert. `smoke/release/SMOKE_RESULT.json` belegt 0 echte Klassifikationen und 0 Fits. DB-Ladezeit/RAM unter den Echttoolgrenzen sind nicht nachgewiesen; daher der ausdrücklich erlaubte Mock-/Reuse-Weg.

## Fix-Runde 1 zu REVIEW1/R1

R1 (MAJOR) ist behoben: `scripts/runtime_log.py:63` prüft `PB/runtime_tmp` einschließlich aller Eltern vor `mkdir()` und erneut vor `TemporaryDirectory()`. Das angelegte private Kindverzeichnis wird vor Log-/Umgebungsübergabe und Prozessstart geprüft. Ein äußerer Kontext räumt es auch bei Guard-, Log-, stdout-, Prozess- und Ressourcenprotokollfehlern auf. `TMPDIR`, `TMP`, `TEMP` werden nach der übrigen Umgebung auf den geprüften Pfad gesetzt; explizite gleichnamige env-Einträge verursachen dabei keine doppelten Schlüssel mehr.

Neun neue Methoden in `tests/test_runtime_log.py` prüfen direkte und übergeordnete Symlinks, einen Symlink auf ein sonst erlaubtes Ziel, eine gesperrte Wurzel ohne Symlink, die Kindverzeichnisprüfung, frühe Fehler, gültige Temp-Umgebung und Cleanup nach Kindprozessfehler. Der Guard wird auf rein synthetische Testwurzeln begrenzt; das gemeinsame B41-Temp-Verzeichnis wird dafür nicht umverlinkt. Vor Fix: neun Tests, sieben Failures/ein Error; nach Fix neun bestanden (`fix1/runtime_before_final.stderr.log`, `runtime_after.stderr.log`). Der Error betraf die alte env-Zusammenführung mit explizitem TMPDIR. Die unveränderte vollständige Suite besteht **78/78**, 0 Fehler/0 Skips, **87.399 s** (`fix1/tests_complete.json`, `suite.*.log`); darin weiterhin vier synthetische R-Suiten.

Zusätzlich besteht ein Probeversuch ohne gemockte Guards/Prozesse mit bytegleichen Kopien von VERSION, Guard und Runtimecode: Beide Symlinkvarianten werden vor Kindprozessstart und ohne Änderung des synthetischen gesperrten Ziels abgewiesen. Ein gültiger Prozess erhält identische private TMPDIR/TMP/TEMP-Pfade, die danach entfernt sind (`fix1/RUNTIME_GUARD_PROBE.json`).

Erneuter Smoke: **PASS**, **4.679 s**, Peak-RSS **461.196 KiB**; acht synthetische Libraries/64 eligible Reads, zusätzlich 200 vorhandene retained Reads bei unverändertem Nenner 8.814; 0 echte Klassifikatorstarts/0 Fits (`smoke/fix1/SMOKE_RESULT.json`). Exakte Prüfaufrufe aus P; der Wrapper setzt CWD auf den Worktree, einen numerischen Thread, 15 GB Adressraum und eine 1.740-s-Grenze. Aufruf mit nice 10, effektiver geerbter Nice-Wert 19 laut Command-Receipts:

```bash
nice -n 10 python3 -B revision/port/B41/fix1/run_check.py suite python3 -B scripts/run_tests_v4.py --result ../revision/port/B41/fix1/tests_complete.json
nice -n 10 python3 -B revision/port/B41/fix1/run_check.py smoke python3 -B scripts/smoke_v4.py --output ../revision/port/B41/smoke/fix1 --retained-source ../revision/wp4/s07k_v4/tdpcs/tdv1_barcode17
nice -n 10 python3 -B revision/port/B41/fix1/probe_runtime_guard.py
```

Quell-/Abnahmebelege: `fix1/BASELINE.json`, `fix1/SOURCE_AND_SCOPE_VERIFICATION.json`, aktualisiertes `RELEASE_SOURCE_MANIFEST.json` (76 Einträge), `B41_DELIVERABLES.sha256`, `B41_FIX_SUMMARY.md` und `B41_STATUS.json`. Die ursprünglichen Manifeste/Statusbelege sind unter `fix1/pre_fix_*` erhalten. Alle genannten B41-Pfade liegen unter `revision/port/B41/`. Fachliche Regeln, NC4-/P4-Locks und die überprüften ursprünglichen Regressionstabellen bleiben unverändert; dafür ist kein STOP_REQUIRED nötig. Lokaler Fixcommit mit Präfix `V41:` gemäß dem konkreten Segmentauftrag; Hash in Statusdatei und Fix-Bericht.

## Reuse-Regression und Ressourcen

Dieser Abschnitt dokumentiert die ursprüngliche vollständige Regression vor R1. Sie wurde in der Fix-Runde nicht wiederholt; R1 ändert ausschließlich die Temp-Pfadverwaltung. Ihre Ergebnisdateien und die fachlichen Quellen sind gemäß `revision/port/B41/fix1/SOURCE_AND_SCOPE_VERIFICATION.json` unverändert.

**PASS**, 213.523 s Kernlauf (213.708 s Controller), Peak-RSS 4,011,632 KiB = 3.826 GiB. Präflight-Schätzanker und vorab festgelegte Toleranzen: `V41_ACCEPTANCE_PLAN.md`. Lauf deutlich unter sechs Stunden und je Invocation unter 30 Minuten. nice 10, ein Rechenthread/BLAS-Thread, maximal vier Toolthreads, 15-GB-Adressraumlimit; keine echten großen Tooljobs.

`revision/port/B41/reuse_regression/release/REGRESSION_RESULT.json`: 1.728 primäre und 5.184 sekundäre Library/Methoden-Schlüssel gegen P3, weitere 144 gegen P4 exakt. 15.276 primäre Sample-Taxon-Arm-Annotationen; jeder ursprüngliche NC4-Basiscall/Gate/Call und jeder P4-Support/Call stimmen überein. P4-Score-Maximalfehler `1.7763568394002505e-15` bei vorab festgelegter Grenze `<1e-10`. 0 neue Klassifikationen, 0 neue Fits, keine Auswahl/Anpassung auf äußeren Blöcken.

P3-Intervalle/Moduleffekte und K41-Kontraste stimmen mit maximaler absoluter Abweichung 0 überein; P4-FN-/FP-Intervalle weichen höchstens `8.881784197001252e-16` ab (vorab 1e-12). Quelle/Producer sind vor/nach unverändert, nachgewiesen in `SOURCE_SNAPSHOT.json`, `INPUT_AND_FOLD_GATES.json`, `REGRESSION_RESULT.json`. Historische Adaptertabellen liegen isoliert unter `adapter_raw/`, öffentliche Tabellen mit aktuellen Kennungen unter `results/`.

| CI-Abgleich | Zeilen | Max. absolute Abweichung |
| --- | ---: | ---: |
| primary_frozen_ge200/METRICS_CI | 4680 | 0 |
| primary_frozen_ge200/PAIRED_CONTRASTS_CI | 38610 | 0 |
| primary_frozen_ge200/MODULE_EFFECT_CI | 675 | 0 |
| secondary_common_five_cutoff/METRICS_CI | 14040 | 0 |
| secondary_common_five_cutoff/PAIRED_CONTRASTS_CI | 216450 | 0 |
| secondary_common_five_cutoff/MODULE_EFFECT_CI | 3375 | 0 |
| K41 separate FN/FP contrasts | 72 | 0 |
| P4 FN/FP marginal intervals | 54 | 8.88e-16 |

Ressourcenstufen, gemessen in `reuse_regression/release/timing.jsonl` (RSS ist der ausdrücklich bezeichnete Lifetime-Höchststand des Elternprozesses, nicht additiv):

| Stufe | Wall s | CPU user s | CPU system s |
| --- | ---: | ---: | ---: |
| hash_ID_fold_gates | 56.430 | 50.742 | 5.671 |
| P3_full_frozen_replay | 120.736 | 119.592 | 1.060 |
| NC_annotation_and_P4_locked_prediction | 0.789 | 0.736 | 0.013 |
| paired_FN_FP_report | 0.749 | 0.745 | 0.002 |
| final_input_hashes | 0.951 | 0.748 | 0.202 |

Nicht separat gemessene I/O-/Exportanteile sind in der Gesamtlaufzeit enthalten. Kontroll-Akquisition wird im Controller einmal je c0-Library gemessen, nicht je Positivprobe erneut berechnet. Reuse-Kosten sind kein EPI2ME-Inferenzzeitvergleich. Umgebung und Source-Hashes: `ENVIRONMENT.json`, `R_ENVIRONMENT.json`, `RELEASE_SOURCE_MANIFEST.json`, `IMPORT_CLOSURE.json`.

## Zielkonflikt: FN und FP getrennt

Differenzen = eigener ungefilterter Arm minus Referenz. Einheit: nominale Fehler je Library, gleiche Donorgewichte und gleiche Librarygewichte innerhalb Donor/Stratum. Negative Δ bedeuten weniger Fehler. Eckige Klammern sind gepaarte punktweise 95%-Bootstrap-CIs aus denselben 10.000 sechs-Flowcell-Ziehungen (Seed 20261129). Kein Refitting/Retuning oder Neupaaren der Kontrollen pro Ziehung.

| Arm | Referenz | Population | Δ FN [95%-CI] | Δ FP [95%-CI] |
| --- | --- | --- | ---: | ---: |
| TDPCS | epi2me_common_train85 | c4 | -1.3750 [-2.0000; -0.6667] | 0.3750 [0.0000; 0.7778] |
| TDPCS | epi2me_common_train85 | c5 | -1.8750 [-2.5455; -1.0000] | 0.5000 [0.1111; 0.8889] |
| TDPCS | epi2me_common_train85 | cohort | -1.0208 [-1.4167; -0.5952] | 0.5833 [0.1667; 0.9444] |
| TDPCS | epi2me_native_fixed0p5 | c4 | 4.3750 [2.8889; 5.6667] | -1.1250 [-2.0000; -0.2857] |
| TDPCS | epi2me_native_fixed0p5 | c5 | 3.8750 [3.1111; 4.8333] | -1.3750 [-2.2857; -0.5000] |
| TDPCS | epi2me_native_fixed0p5 | cohort | 1.7708 [1.2778; 2.4167] | -1.4167 [-1.9167; -0.9444] |
| Kraken2-Arm | epi2me_common_train85 | c4 | -1.2500 [-1.7500; -0.6667] | 0.5000 [0.1111; 0.8889] |
| Kraken2-Arm | epi2me_common_train85 | c5 | -1.6250 [-2.2000; -0.8571] | 0.5000 [0.1111; 0.8889] |
| Kraken2-Arm | epi2me_common_train85 | cohort | -0.9583 [-1.3333; -0.5833] | 0.5833 [0.2381; 0.9074] |
| Kraken2-Arm | epi2me_native_fixed0p5 | c4 | 4.5000 [3.2000; 5.6667] | -1.0000 [-1.9091; -0.1250] |
| Kraken2-Arm | epi2me_native_fixed0p5 | c5 | 4.1250 [3.5000; 4.8333] | -1.3750 [-2.2857; -0.5000] |
| Kraken2-Arm | epi2me_native_fixed0p5 | cohort | 1.8333 [1.3889; 2.3611] | -1.4167 [-1.9048; -0.9667] |
| BLASTn-Arm | epi2me_common_train85 | c4 | -1.8750 [-2.8571; -1.0000] | 0.5000 [0.1111; 0.8889] |
| BLASTn-Arm | epi2me_common_train85 | c5 | -2.3750 [-3.2222; -1.1667] | 0.6250 [0.2857; 0.8889] |
| BLASTn-Arm | epi2me_common_train85 | cohort | -1.3958 [-1.8095; -0.9792] | 0.6458 [0.2500; 1.0185] |
| BLASTn-Arm | epi2me_native_fixed0p5 | c4 | 3.8750 [2.5000; 5.1429] | -1.0000 [-1.9091; -0.1250] |
| BLASTn-Arm | epi2me_native_fixed0p5 | c5 | 3.3750 [2.5000; 4.5000] | -1.2500 [-2.1667; -0.4545] |
| BLASTn-Arm | epi2me_native_fixed0p5 | cohort | 1.3958 [0.9394; 2.0000] | -1.3542 [-1.8889; -0.8704] |

Die Daten stützen das vorgegebene Framing an den ursprünglichen Ankern für alle drei Arme: weniger FN in c4 und c5 als EPI2ME-common, aber mehr Kohorten-FP; weniger FP als EPI2ME-native, gleichzeitig mehr FN als native. Vollständige eigene/reference Schätzer und CIs, c4/c5/c4_c5, c0 und Off-panel-Stratum: `TRADEOFF_CI.json/.tsv`; erzeugter Zielbericht: `TRADEOFF_REPORT.md`. **Keine Behauptung einer Überlegenheit bei gematchtem Hintergrund.** P3/P4 bleiben gemäß `docs/NEGATIVE_CONTROL.md` ungünstige Befunde; niedrigere Hintergrundlast allein ist kein Erfolg.

Die historische common/native-Definition folgt `revision/decisions/WP7_S16C` und `revision/wp7/s16c_curve`: common positiver geschätzter Support und inklusive Fraktionsgrenze bei Post-host-Nenner; native strikte Membergrenze `count > round(fraction*full_native_total)` vor Gruppen-OR, voller native Nenner einschließlich U/Off-scope. Native ist hier die native Berichtssemantik derselben eligible Inputs, kein neuer Rohinput-Workflow. Shared-c0-Referenzen bleiben fest; deren zusätzliche Unsicherheit ist nicht vollständig propagiert. Acht Donoren/sechs technische Blöcke, nominale Spike-in-Labels, untersuchte Kohorte, keine klinische Spezifität/externe Bestätigung.

## Offene Punkte vor einem vollen Echtlauf

1. Realer FASTQ-zu-Report-Lauf mit echten Kraken2/BLASTn/Hosttools und großen Datenbanken noch nicht ausgeführt; DB-Ladezeit/RAM und Referenzbyteidentität vor einem vollen Run separat prüfen.
2. Unabhängige neue Proben benötigen armweise validierte Deploymentpakete und passende c0. Der gesperrte sechs-Fold-P4-Lock ist ein OOF-Benchmarkartefakt und darf nicht als Deploymentmodell für unbekannte Flowcells dienen.
3. Vollständige native EPI2ME-Workflow-/Container-/Referenzprovenienz und kontrolliert gemessener Zeit-/RAM-Vergleich bleiben UNKLAR; native bezeichnet hier die gespeicherte native Berichtssemantik desselben eligible Inputs.
4. I09 (C7: kontrollinformierte Regel) und I10 (C6: Konflikt-/Alignmentmerkmale) sind in Bearbeitung/Prüfung; Ergebnisse sind hier UNKLAR. I11 (A3: Hostpass-Ablation) ist als Teilergebnis akzeptiert (Timo 03.12. 22:16); beide Hostpässe bleiben v4.1-Default. I12: verworfen (Entscheidung Timo t146u); nur als Limitation im Paper. Statusquelle: `revision/port/A2/AUTHORIZATION.md`.
5. Historischer Read-GLMM-Befund: FEATURE_GAP_NOT_RUN wegen fehlender Mismatch-/Gap-/qcovs-Merkmale. B5 bereitet den Read-GLMM-Weg durch die BLAST-Ergänzungssuche vor; kein Such-, Vollständigkeits-, Fit- oder Leistungsresultat vorweggenommen.
6. Keine Überlegenheitsfreigabe bei gematchtem Hintergrund; P3/P4 bleiben ungünstige Evidenz. Die spätere A1-Termablation berichtet einen Zielkonflikt mit `term_helps = unklar`, siehe `V41_ABLATION_CONCORDANCE.md`.

Für den ursprünglichen B41-Bau und seine Fix-Runde wurden ausschließlich Worktree und `revision/port/B41/**` beschrieben. Bestehende P1–P4/K41/WP-Outputs wurden nur gelesen; Original v3.5, andere Worktrees, Manuskript, Submitted files und Plan wurden nicht bearbeitet. Der read-only Regressionsschluss verifiziert alle manifestgebundenen Quellen und erwarteten Tabellen erneut.

## PORT-A2 — K41-R1-Amendment und Statusfortschreibung

Stand 03.12.2026, Freigabe Timo t146u (20:07). K41 REVIEW1/R1 (MINOR) ist durch eine reine Dokumentationskorrektur adressiert: Konkordanz entsteht nach kanonischer Speziesauflösung und vorab festgelegter Analyseprojektion. Die Gruppe 851 vereinigt 851/76859; nur vollständig in diese Gruppe auflösbare exakte BLAST-Ties liefern Gruppenunterstützung. Danach wird Agreement neu berechnet. Deshalb kann Agreement auf Analysegruppenebene trotz verschiedener ursprünglicher Spezieszuordnungen vorliegen. Definition mit Quellzeilen: `docs/ANALYSIS_PROJECTION.md`; K41-Amendment: `revision/port/K41/amendments/PORT-A2-R1/AMENDMENT.md` und `.json`.

Befund, Generator und ursprünglicher K41-Hashkatalog sind byteidentisch unter `pre_amendment/` dieses Amendment-Verzeichnisses erhalten. Der aktuelle Katalog aktualisiert die zwei geänderten Originaleinträge und ergänzt fünf Amendment-/Sicherungsdateien; die übrigen 35 Originaleinträge bleiben unverändert. Historische Receipts, Status, Review, Trial-Logs und Ergebnisse wurden nicht umgeschrieben. A1 bindet weiterhin den ursprünglichen K41-Katalog, dessen Hash über die gesicherte Vorfassung prüfbar bleibt; gegen den aktuellen Katalog besteht der ausdrücklich dokumentierte Unterschied. Statische Prüfung ohne Generator-/Analyseausführung: `revision/port/A2/verify_docs.py`, `A2_VERIFICATION.json`. Formeln, Scores und Ergebniszahlen bleiben unverändert.

I09 (C7) und I10 (C6) sind in Bearbeitung/Prüfung; daraus folgt hier keine Ergebnisabnahme. I11 (A3) ist als Teilergebnis akzeptiert (Timo 03.12. 22:16). I12: verworfen (Entscheidung Timo t146u); nur als Limitation im Paper. Read-GLMM wird durch die BLAST-Ergänzungssuche (B5) vorbereitet; Suchresultat, Merkmalsvollständigkeit und Modellleistung bleiben hier UNKLAR. Auftragsbeleg: `revision/port/A2/AUTHORIZATION.md`; konsistenter Einzelstatus: `V41_IMPROVEMENTS.md`.

Vollständige Suite nach dem Dokumentationsfix: **83 bestanden, 0 fehlgeschlagen, 0 übersprungen**, **89,258 s** laut `tests_complete.json` (unittest-Laufzeit im Log 89,171 s); Wrapper 89,344 s. Enthalten sind die vier vorhandenen synthetischen R-Suiten sowie die fünf bereits in A1 ergänzten Tests, keine neu erfundenen Testzählungen. Keine Kohortenauswertung oder Klassifikation biologischer Daten. Die Suite wurde unter `nice -n 10`, einem numerischen Thread, 15 GB Adressraumgrenze und 1.740 s Timeout ausgeführt.

Die Runtime verwendet sonst `revision/port/B41/runtime_tmp` und `admission/` (`scripts/guard_v4.py:12–17`, `scripts/runtime_log.py:61–71`). Um die A2-Schreibgrenze einzuhalten, lief der unveränderte Runner deshalb aus einer byteidentischen Kopie aller 119 Quell-/Dokumentationsdateien innerhalb `tests/.tmp/PORT-A2-suite/snapshot/`, mit CWD im Worktree. Auch der dort relativ aufgelöste B41-Temporärpfad liegt vollständig im Worktree; es gab keine Testpatches. SHA256 vor/nach und exakter Aufruf: `revision/port/A2/tests/SOURCE_COPY.json`, `SUITE_RECEIPT.json`; Testergebnis/Logs: `tests_complete.json`, `suite.stderr.log`, `suite.stdout.log` im selben Verzeichnis. Nach dem Test wurden ausschließlich dessen Dokumentationsnachweise ergänzt, kein getesteter Code geändert. Reproduktion aus P in einem neuen, leeren Testausgabestand:

```bash
nice -n 10 python3 -B revision/port/A2/run_suite.py
nice -n 10 python3 -B revision/port/A2/verify_docs.py
```

A2 ändert sieben Worktree-Dokumentationsdateien, die zwei ausdrücklich amendierten K41-Dateien und dessen Katalog; neue Nachweise stehen nur unter `revision/port/A2/` beziehungsweise im K41-Amendment. P3-/P4-/A1-Locks und das A1-Eingangsmanifest bleiben nach Hashvergleich unverändert. Datei-/Zeilenvergleich, Vorher-/Nachher-Hashes und lokaler Commit: `revision/port/A2/A2_CHANGES.md`, `A2_STATUS.json`. Die ursprüngliche B41-Abnahme und ihre historischen Hashmanifeste bleiben als Belege ihres jeweiligen Stands erhalten; dieser spätere Dokumentationsstand behauptet keine Byteidentität der inzwischen amendierten Worktree-Dokumente zu B41.
