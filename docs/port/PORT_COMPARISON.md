# PORT-PA: Vergleich für Revision-v4.0

Stand: 03.12.2026. **Phase A ist eine Dokumentations- und Portentscheidung, keine implementierte oder validierte Version 4.0.** Zielname: `Revision-v4.0`; Softwareversion in Phase B: `4.0`. Die sechs Hauptdokumente bilden zusammen den Auftrag für Phase B.

**Zentraler Befund:** Die Revisionsimplementierung liefert die tragfähigere taxid-basierte Evidenz-, Arm- und Validierungsarchitektur. Der v3.5-Snapshot bleibt die Portbasis, seine Read-Konsensregeln und Modelle sind jedoch nicht äquivalent zur Revision. NC4_MIN3 wird als verpflichtender, unveränderter Kontrollvergleich samt eigener gefilterter Ausgabe eingeplant. P3 widerlegt seine Eignung als allgemein freizugebender Produktionsfilter mit behauptetem EPI2ME-Vorteil. Siehe [NEGCTRL_LOGIC.md](NEGCTRL_LOGIC.md) und [GAP_PLAN.md](GAP_PLAN.md).

## Festgelegte Quellen und Lesart

Alle `revision/...`-Pfade sind relativ zu `/home/tdinse/publications_timo/publication1_tdpcs` (`P`). `V31` bezeichnet ausschließlich `P/publ_pipeline_v3.1_TDPCS_revision` bei `48f0b61e2367723ce16b67a1298d2fdde6cd21af`; `V35` den Ausgangsstand der Arbeitskopie `P/publ_pipeline_v4x_port_wt` bei `fbf2edbdf6b1f7b0c7a8d1f4279fb72193aaf2d5`. Gemeinsame Historienbasis ist `dea68b3`. Das Original unter `/home/tdinse/publ_pipeline_v3.5_chocolate_marshmallow` wurde in PA nicht geöffnet oder verändert; der autorisierte Snapshot reicht für diesen Vergleich.

Codebefunde beziehen sich auf Git-Blobs dieser Stände. Lesebefehle:

```bash
git -C publ_pipeline_v3.1_TDPCS_revision log --reverse --format='%H %P %s' dea68b3..48f0b61
git -C publ_pipeline_v3.1_TDPCS_revision diff --name-status --no-renames dea68b3 48f0b61
git -C publ_pipeline_v3.1_TDPCS_revision show 48f0b61:scripts/evidence.py
git -C publ_pipeline_v4x_port_wt diff --stat dea68b3 fbf2edb
```

Für die vollständigen Inventare wurden zusätzlich `git ls-tree -r -z <sha>`, `git log --name-status --no-renames --diff-merges=first-parent` und statische AST-/Textanalyse ohne Projektimporte benutzt. Der Vergleich von Blob-ID **und Dateimodus** unterscheidet Gleichheit von bloßer Dateinamensgleichheit. Er umfasst auch nur in v3.5 vorhandene Dateien. Ein Merge wird im Änderungsjournal gegen seinen ersten Elterncommit dargestellt; seine Seitencommits stehen zusätzlich einzeln in der Historie. Diese Journalzeilen sind keine unabhängigen fachlichen Änderungen.

## Vollständigkeit des Inventars

| Bestand | Umfang / Nachweis |
|---|---|
| Alle seit Basis erreichbaren Revisionscommits | **168**, einschließlich Merge und S17M-Test; [COMMIT_INVENTORY.tsv](COMMIT_INVENTORY.tsv): SHA, Eltern, Betreff, Gruppen, Entscheidung. |
| Alle Dateiänderungen der Commitfolge | **3.807** Zeilen; [COMMIT_FILE_CHANGES.tsv](COMMIT_FILE_CHANGES.tsv), jede mit Status, Datei, Entscheidung und Begründung. |
| Nettoänderung Basis → V31 | **3.624** Pfade; aus den Git-Bäumen, bestätigt durch `git diff --stat dea68b3 48f0b61`. |
| Vollständige Pfadunion beider Endstände und der Änderungshistorie | **3.637** Pfade; [FILE_INVENTORY.tsv](FILE_INVENTORY.tsv). V31: 3.633 Dateien, V35: 31. Gegen V35: 3.606 nur Revision, 4 nur V35, 17 verschieden, 10 identisch. |
| Module, Tests, Konfiguration | **458** Dateien unter `scripts/`, `R/`, `config/`, `tests/`, einschließlich Fixtures/Vendor; [MODULE_TEST_CONFIG_INDEX.tsv](MODULE_TEST_CONFIG_INDEX.tsv): Quellhash, Zeilenzahl, Imports, Definitionen mit Zeilen, Portentscheidung. |
| Externe Entscheidungsquellen | **2.123** vorhandene Dateipfade unter `revision/decisions/**`; [DECISION_SOURCE_INDEX.tsv](DECISION_SOURCE_INDEX.tsv). Dokumentarischer Text gehasht, Runtime-/Binärbäume ausdrücklich nur inventarisiert. |
| Maschinenlesbare Summen | [INVENTORY_SUMMARY.json](INVENTORY_SUMMARY.json). |

Die zentralen externen Dokumente/Receipts sind mit SHA256 und Bytezahl in [SOURCE_MANIFEST.json](SOURCE_MANIFEST.json) festgehalten. [SOURCE_EVIDENCE.md](SOURCE_EVIDENCE.md) enthält nummerierte Auszüge zu alter Ratio, vollständigem Ledger, Armcounts, ausgeschaltetem adaptivem Modul, Ressourcenpolitik und P3-Ergebnis. Diese Belege ergänzen die direkten Pfad-/Zeilen-/JSON-Pointer in den sechs Hauptdokumenten.

Damit ist auch jede Config, jeder Test und jeder dokumentarische Snapshot einer Entscheidung zugeordnet. Vollständiges Inventar bedeutet keine Behauptung, alle historischen Laufstarter erneut funktional getestet oder jede archivierte Ergebniszeile fachlich revalidiert zu haben. PA hat Quelltexte statisch untersucht und die maßgeblichen Protokolle/Resultate gelesen; keine Revisionssuite, Projektmodule oder Datenanalyse ausgeführt.

## Gruppierter Vergleich

Die Zahlen zählen die vollständige Pfadunion, nicht nur neue Laufmodule. Einzelzuordnung und alle zugehörigen Commits stehen im Datei-Inventar.

| Gruppe | Pfade | Revisionsänderung gegenüber V35 / Portfolge |
|---|---:|---|
| G01 Einstieg/Bedienung | 12 | Gemeinsamer Python-Batchrunner ersetzt Shell-Duplikation; DEV/negative Wrapper leiten weiter, MAIN/GUI/Installation sind in V31 gesperrt. V35 hat voneinander abweichende Versionsstrings und `/home/diablo`-Pfade. V4 erhält eine unterstützte CLI und explizite Legacy-Fehler. Beleg: `V31/REVISION_USAGE.md:3–28`, `scripts/tdpcs_revision.py:19–27,69–79,402–437`; `V35/shell/base:4`, `shell/run_tdcs_dev.sh:4,111–118,201,275`. |
| G02 Evidenz/Taxonomie/Features | 12 | Kraken assigned taxid statt letztem K-mer-Taxid; unabhängige Taxonomie auch für BLAST; vollständiges Read-Ledger einschließlich U/no-hit/unresolved; best-score-Ties bleiben bei Spezieskonflikt unaufgelöst. Armweise taxonbezogene Unique-read-Union ersetzt ein finales Read-Titellabel und C-only-Reduktion. `V31/scripts/{kraken_selection,evidence,sample_taxon_features,analysis_projection}.py`; Einzelbelege unten und P1. |
| G03 Modelle/Inferenz | 5 | Sample-Taxon-GLMM/GLM mit getrennten Armen, trainingsinterner Skalierung und verschachtelter Gruppentrennung; Fitakzeptanz, kontinuierliche Scores und explizite unerreichbare Schwellen. V35-Readmodelle sind inkompatibel. `V31/R/lib/model_validation.R:146–235,269–334`, `R/{train_glmm,run_glmm,check_model_contract}.R`. |
| G04 Verträge/Umgebung/Retention/Ressourcen | 8 | Inhaltsverträge, Aliasabhängigkeiten, Taxonomieauflösung, Umgebungsprüfung, explizite Cachemigration, Rohdatenretention und Ressourcenmessung. Historische globale Lockpfade/16 Threads/320-GiB-BLAST-Reserve sind **keine** PA-Berechtigung. `V31/scripts/{compatibility,environment_lock,heavy_job,runtime_log,output_retention,search_cache,export_taxonomy}.py`, `R/runtime_info.R`. |
| G05 Studien-/Akquisitions-/Pilothelper | 119 | S04–S07O Vorbereitung, Wahrheit, Worker, Fortsetzungen; S07P/Q/R Primäranalyse und S07S 300/500-bp-Subsets. Generische Funktionen extrahieren, historische Restart-/Resetrechte nicht nachbilden. Tatsächlicher Abschluss: `revision/wp4/s07k_v4/continuation_s07o/RUN_RESULT.json`, Primärfits: `revision/wp4/analysis_s07p/PLAN_BINDING.json`, `RUN_RESULT.json`. |
| G06 EPI2ME | 22 | Offline-Vorbereitung, vollständige Retention, Null-/Native-Accounting, Producer-Labels, Taxid-Merges, getrennte Common-/Native-Importe und Raster. Keine Bracken-Schätzung als Unique-read-Zuweisung ausgeben. `V31/scripts/epi2me_*.py`; `revision/decisions/EPI2ME_S07E/IMPORT_DECISIONS_v1.md:5–9`; maßgebliche S16c-v2-Definitionen. |
| G07 Kontrolle/Hintergrund/QC/Synthese/Kurven | 15 | S09R korrigierte Gruppenlabels; S10 Tiefe/Host/QC/Readkonkordanz, S11 Synthese, S16c gespeicherte Scorekurven und gepaarte CIs. Deskriptive c0-Auswertung ist vorhanden, adaptiver Ratiofilter im großen Run ausgeschaltet. `V31/scripts/wp5_*`, `wp6_*`, `wp7_s16c_*`; `P1_NEGCTRL_USAGE.md`, P3. |
| G08 QC/Längen/S15 | 13 | Getrennte historische dynamische Algorithmen/Oracles, explizite Zusammensetzungs-/Längengates; S15r klassifiziert gespeicherte 100–199-bp-Reads und vereinigt disjunkte IDs vor Features/Refits. ≥200 bleibt primär, ≥100/150/300/500 sekundär. `V31/R/detect_dynamic_cutoff*.R`, `scripts/wp8_*`; `revision/wp8/merge_s15/README.md:1`. |
| G09 Konfiguration/Release | 31 | 25 explizite JSON-Konfigurationen plus Nutzungs-/Installations-/Ignore-Dokumente; alte absolute Pfade und historische Bindungen müssen ersetzt werden. Configs sind Beispiele oder eingefrorene Studienquellen, keine unmittelbar startfähigen v4-Profile. |
| G10 Tests/Fixtures/Suites | 216 | 171 Dateien unter `tests/` plus Segmenttest-/Suite-/Mutationshelper. Tests für Arme, unabhängige Predictionoracles, Fitakzeptanz, Leakage, Referenzidentität, Retention, EPI2ME-Semantik, Kontrollberichte und Längenunion. Claims über PASS stammen nur aus gespeicherten Reviews/Receipts; in PA nicht neu ausgeführt. |
| G11 Präsentation/Manuskript/UI-Asset | 21 | WP7/S17-Generatoren, Supplement-Routinen, alter Shiny-Plotviewer und bestehendes Bildasset. Keine Manuskript-/GraphPad-Ausführung im Port; Analyseexporte später aus kontrollierten Tabellen neu bereitstellen. |
| G12 Archiv/Runbelege | 3.159 | 3.156 `docs/**`-Dateien, historisches Runlog und zwei S17-Receipts. Behalten als Quellbelege; nicht als v4-Laufcode oder neue v4-Ergebnisse kopieren. Alle Archive einzeln im Inventar. |
| G13 Nur V35 | 4 | `.Rhistory`, `R/run_ml_model_comparison.R`, `ml-todo.md`, `ml_config.yml`; kein validierter Ersatz für die verschachtelte Revisionsvalidierung. Nicht in den unterstützten v4-Inferenzpfad übernehmen. |

## Fachlich relevante Unterschiede im Detail

| Thema | V35-Snapshot | V31 / großer Run | Entscheidung |
|---|---|---|---|
| BLAST-Abfragepool | selektierte Unknown/low-resolution-Reads, teilweise Randomsample; `shell/run_tdcs_dev.sh:310–388` | 48/48 `blast_policy=all`, alle geeigneten IDs abgefragt; P1 `P1_OUTPUT_AUDIT.json:checks`, `P1_LIBRARY_INVENTORY.tsv` | Eigenständiger BLAST-Arm muss alle eigenen geeigneten Reads sehen; Kraken darf ihn nicht selektieren. |
| Gespeicherte BLAST-Felder | 19 Felder und Titel-/Mismatch-/qcovs-Logik; `R/combine_kraken2_blastn.R:43–48,100–122,347–353` | Zehn Felder: `qseqid staxids sscinames sacc bitscore evalue length pident qlen qcovhsp`; P1-Reuse, effektive `commands.jsonl:8` z. B. `tdv1_barcode17` | Neue taxid-basierte Regel verwenden. Fehlende alte Felder bleiben fehlend; keine erfundene Rekonstruktion. |
| Readkonsens | Sieben priorisierte Fälle, gleiche Spezies ungefiltert, Genuskonflikt wird genus/ambiguous; BLAST-only mit Q-Regeln | Getrennte kanonische Zuweisungen; Konfliktread kann zwei verschiedene Taxonkandidaten unterstützen, je Taxon einmal | Revision übernehmen, Rohkonfliktstatus erhalten; Dual bedeutet eigene Features/Modell, kein OR finaler Calls. |
| Evidenzverlust | Reducer `flag == C`; BLAST-only bei Kraken U geht verloren (`R/reduce_parameters.R:28–52`) | Jeder eligible Read im Ledger, ohne erzwungenen Speziescall (`scripts/evidence.py:78–99`) | Einseitige Evidenz erhalten; kein stilles NA-/C-only-Löschen. |
| Qualität / Ties | Q-Grenzen nur in bestimmten Fällen; erster scoregleicher Treffer | Numerische Gültigkeit; alle **berichteten** besten Bitscore/E-value-Ties auflösbar in dieselbe Spezies, sonst ambiguous (`scripts/evidence.py:16–51`) | Nicht unbesehen alte Q-Grenzen nachschalten; Suchlimit fünf Targets bleibt offengelegte Grenze. |
| Count und Nenner | Ein finales Readlabel; alte Noise-Ratio aus reduzierten Readcounts | Armcounts, Unique-read-Union; Nenner alle Post-host-Reads vor Länge und Scopeausschlüssen (`sample_taxon_features.py:19–37`) | Unverändert übernehmen; kein Addieren der Armcounts als Dual-Abundanz. |
| Kontrollverwendung | Optionales `-n`, eigener Shelllauf, `negative/(negative+normal)`, Ratio `<0.25` nach trusted | c0 klassifiziert, nominal negativ trainiert und deskriptiv ausgewertet; `controls=[]`, Noise `disabled_unvalidated` | Pflichtvergleich nach eigenem Armcall gemäß P2/P3; alte Ratio verwerfen. |

Vollständiger Sieben-Fälle-Vergleich samt konkreten Zeilen: `revision/port/P1/P1_CONSENSUS_DIFF.md`. Es gibt keinen Beleg, dass allein ein anderer Mergealgorithmus den gemessenen Unterschied verursacht: Suchpool, Taxonomie, Features, Modell und Schwellen unterscheiden sich ebenfalls.

## Reviewerabdeckung und Grenzen

`revision/manifests/reviewer_response_matrix.tsv` ist eine Anforderungsmatrix, kein aktueller Experimentabschlussbericht. Historisches `planned_not_experimentally_resolved` wird durch PA nicht überschrieben. `revision/audit/ORIGINAL_REVIEWER_CROSSCHECK.md` trennt Originalforderung, Autorenpriorität und Erweiterung.

- A01/A07: getrennte Common-/Native-Raster, nur inneres Training zur Schwellenwahl, gleiche äußere Flowcell-Blöcke; vorhandene S16c/P3-Ergebnisse behalten, kein nachträgliches Siegerverfahren wählen.
- A02/A03/A04: eigenständiges Kraken-only ohne BLAST, BLAST-only und Dual; Kraken-only gegen gleichen Standard-8-EPI2ME-Referenzarm. BLAST/core_nt gegenüber Kraken/Standard-8 isoliert keinen Algorithmus-/DB-Kompressionseffekt. Weitere M-Arme sind nicht alle Reviewerpflicht.
- B01/B06 und C01–C05: Kontrollen sichtbar, gepaarte Taxonraten, Low-concentration-Verlust, explizite Längen-/Host-/QC-Verträge und getrennte Inferenzkosten. Nur gemessene Hostzuordnung ist keine belegte mikrobielle Fehlentfernung.
- A05/A06 bleiben Grenzen für weitergehende Leistungsbehauptungen: kein neu belegter zusätzlicher Long-read-Comparator und keine unabhängige Kohorte durch diesen Port. Editoriale/manuskriptbezogene Punkte werden referenziert, außerhalb der Schreib- und Ausführungserlaubnis nicht bearbeitet.

Die technische Vollständigkeit von Phase A und später der Software ist von einem belegten Vorteil gegenüber EPI2ME getrennt. P3 `results/STATUS.json:per_arm` und S16c `revision/wp7/s16c_curve/RESULTS_SUMMARY.md:1–8` stützen einen solchen Vorteil derzeit **nicht**.
