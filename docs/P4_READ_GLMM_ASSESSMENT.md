# Read-GLM/GLMM — Pflichtprüfung t138u

**Historical assessment.** The later C6 analysis implemented and evaluated Read-GLM and Read-GLM + I10, but neither was integrated into v4.1. See the [current FIGV11 scoring status](READ_SCORING_STATUS.md). The original P4 assessment below retains its historical scope.

**Befund vor äußerer Auswertung: FEATURE_GAP_NOT_RUN.** Kein Training, keine Inferenz und keine neue Klassifikation auf Read-Ebene. Die Prüfung umfasst das ursprüngliche Modell, die benötigte Featurebildung, mögliche Kombinationen und den Rechenaufwand. Der Ausschluss ist eine Machbarkeits-/Methodenentscheidung vor der inneren Auswahl; er ist kein äußerer negativer Leistungstest.

## Konkrete Quellen

Die aktuellen Dateien `publ_pipeline_v4x_port_wt/R/train_glmm.R:1–27` und `run_glmm.R:1–13` sind im angehaltenen PB-Teilstand Sample-Taxon-Wrapper. Sie wurden nur gelesen. Für die ursprüngliche Readmethode wurden mit `git -C publ_pipeline_v4x_port_wt show fbf2edb:R/<Datei>` unveränderte Quellkopien ausschließlich nach `P4/evidence/v35_*.R` geschrieben. Es wird keine dieser historischen Dateien ausgeführt.

| Prüfpunkt | Beleg und Folgerung |
|---|---|
| Einheit und Merkmale | `evidence/v35_reduce_parameters.R:57–135`: read_id, Alignment-/Krakenmerkmale und abgeleitete Fehlermaße. `train_glmm.R:63–97,111–124`: explizite Merkmalliste oder automatische Auswahl; Taxonnamen/-IDs sollen keine Prädiktoren sein. |
| Fehlende Pflichtmerkmale | `v35_reduce_parameters.R:91–106` verlangt `nident,mismatch,mismatch_rate,gapopen,gaps,gap_rate,qcovs`; `:126–127` zusätzlich error_rate aus mismatch und gaps. `v35_combine_kraken2_blastn.R:43–48,120–121,347–353` verwendet entsprechende Rohfelder und Qualitätsentscheidungen. |
| Tatsächlich gespeicherte Evidenz | `revision/wp4/s07k_v4/tdpcs/tdv1_barcode17/commands.jsonl:8`: `6 qseqid staxids sscinames sacc bitscore evalue length pident qlen qcovhsp`. Der Ledgerheader `.../evidence.csv:1` enthält ebenfalls keine Mismatch-/Gapcounts oder qcovs. Gleicher Bestandsbefund bereits `P1/P1_REUSE_ASSESSMENT.md:117–124`. Gerundetes pident und Alignmentlänge erlauben keine exakte Trennung von Mismatches/Gaps; qcovhsp ersetzt qcovs nicht allgemein. |
| GLM oder GLMM | `v35_train_glmm.R:142–159,195–207`: nur bei vorhandenem mehrstufigem `flag` Zufallsintercept `(1|flag)`, sonst logistische GLM. Der Reducer selektiert `flag` nicht in die reduzierte Tabelle und behält nur flag=C-Reads (`:57–63`). Somit ist eine allgemeine Behauptung, dieser Code habe stets einen Read-GLMM trainiert, nicht belegt; welcher historische Aufruf tatsächlich stattfand, bleibt UNKLAR. Das Flagmodell ist außerdem kein Flowcell-Zufallseffekt. |
| Validierung nicht unverändert übernehmen | `v35_train_glmm.R:127–138,167–180` gruppiert optional nach Datei, sonst zufällige Readfolds; keine vorgeschriebene nested physische Flowcell-Trennung. `:239–264` wählt die dem PPV-Ziel nächste Schwelle. Diese Methode wäre für P4 unabhängig von fehlenden Merkmalen auf die gesperrte Nested-CV-/Budgetregel umzubauen. |
| Inferenz | `v35_run_glmm.R:165–166` füllt fehlende Merkmale mit NA, `:177–184` erzeugt Readentscheidungen; NA kann fehlende wissenschaftliche Information nicht ersetzen. Die hier notwendige Interpretation ist FEATURE_GAP, kein stilles NA-Fallback. |

## Kombinationsmöglichkeiten und Entscheidung

Ein innerhalb jedes inneren Folds trainierter Readscore könnte pro Arm und Taxon zu erwarteten vertrauenswürdigen Counts aggregiert werden. Diese Counts müssten für Probe und c0 identisch erzeugt, danach durch NC-/Hintergrundmerkmale ergänzt und in einem separat trainierten Sample-Taxon-Modell bewertet werden. Dafür wären zusätzliche Crossfit-Stufen bzw. sauber getrennte Trainingsvorhersagen nötig: Dasselbe innere Validierungslabel darf nicht zugleich Readmodell, Aggregatmodell und Scoregrenze anpassen. Read-Label „nominales Paneltaxon in gespikter Probe“ wäre keine geprüfte taxonomische Readkorrektheit; vorhandene Revisionswahrheit ist Sample-Taxon-Wahrheit.

Ein reduzierter Kraken-only-Readscore aus K-mer-Verteilung wäre auf gespeicherten kraken.tsv prinzipiell konstruierbar; ein reduzierter BLAST-/Dualscore aus Identity/Alignmentfraktion ebenfalls. Das wäre **eine neue Methode mit anderen Merkmalen**, keine Rekonstruktion des vorgeschriebenen Ausgangsmodells. Sie wird hier vor Ergebnissen nicht als Ersatz gewählt: unvollständige Readwahrheit, mehrere neue Aggregationsentscheidungen und zusätzlicher Suchraum bei sechs Blöcken. Die vorhandenen drei Produktionsfeatures bleiben in GLM_BASE; GLM_NC/GLMM_NC prüfen die direkte Ergänzung um NC-Exposition und Countunsicherheit ohne diese zusätzliche Schicht. Die ausgeschlossene Readmethode erhält keine erfundene innere Metrik und keinen behaupteten Leistungsvergleich.

## Laufzeit und Speicher

Maschinenlesbarer numerischer Anker: `results/inner/READ_RUNTIME.json`; Befehl `nice -n 10 python3 -B revision/port/P4/analysis/read_runtime.py`. Ausschließlich synthetische 20.000 Zeilen × 24 numerische Spalten, 20 IRLS-Schritte, ein BLAS-Thread. Die naive Hochrechnung berücksichtigt 108 Fits (drei Arme × [30 innere + sechs äußere]); die aufsummierten Trainingsumfänge entsprechen 75 × 2.164.235 Zeilen. Der gezählte Primärumfang stammt aus P1; die Featurezahl/Iterationszahl sind ausdrücklich angenommene Planungskonstanten.

Das aktuelle Einthread-Mikrobenchmark benötigt rund 0,023 s, die reine dichte Rechenhochrechnung rund 183 s. Mit bewusst grobem Faktor 2–20 für Tabellen-/Transformations-/Solveraufwand ergibt sich für **einen vollständigen reduzierten GLM-Versuch etwa 6–61 Minuten Training**. Das ist keine validierte v3.5-Messung, keine Konvergenzgarantie und keine GLMM-Obergrenze. Ein echter Random-effect-GLMM kann erheblich länger dauern; dessen reale Trainingszeit bleibt **UNKLAR**. Für eine vorhandene vollständige Merkmaltabelle werden Inferenz plus I/O aller drei Arme grob auf **1–15 Minuten** geschätzt; zusätzlicher Nested-Validierungsaufwand ist separat im JSON quantifiziert. Die reine Matrixgröße ist rund 0,416 GB, grobes Arbeitsfenster 2–8 GiB; Faktor-/Sparse-/Optimizerstrukturen sind nicht real vermessen.

Die erste synthetische Messung initialisierte den Threadgrenzwert erst nach NumPy-Import; deren tatsächlich aktive BLAS-Threadzahl ist **UNKLAR**. Sie ist unverändert in `evidence/READ_RUNTIME_initial_thread_init.json` aufbewahrt und nicht Schätzgrundlage. Vor der wiederholten synthetischen Messung und allen Kohortenfits wurde die Initialisierungsreihenfolge korrigiert. Diese technische Korrektur berührt keine Modell-/Parameterwahl. Es wird keine tatsächlich gemessene reale Readtrainingszeit behauptet.

Falls die fehlenden Merkmale künftig bereitgestellt werden, braucht dieser Weg einen eigenen Lock samt geprüftem Feature-/Labelvertrag und belastbarer Pilotzeit innerhalb von Trainingsblöcken. Eine nach diesem Pilot absehbare Laufzeit >6 h führt vor Ausführung zu STOP_HEAVY_COMPUTE. Hier wurde wegen der Merkmallücke kein solcher Lauf gestartet.

## Revision-v4.1 integration

This file preserves the historical P4 assessment as evidence. Historical arm/path spellings follow `LEGACY_MAPPING.md`. B41 implements sample-taxon modeling only; its historical Read-GLMM assessment remains `FEATURE_GAP_NOT_RUN`. No read-level model training or inference was added in B41.

Status update PORT-A2, 03.12.2026 (Timo t146u; `revision/port/A2/AUTHORIZATION.md`): the supplementary BLAST search in segment B5 is preparing the Read-GLMM path. This records ongoing preparation; search results, complete features, feasibility, model fits and predictive performance remain UNKLAR here. A later model assessment still requires its own prespecified feature/label contract and lock before outer-block evaluation.
