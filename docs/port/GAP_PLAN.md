# PORT-PA: Arbeits- und Abnahmeplan für Phase B

**Zielprodukt: Revision-v4.0, Version 4.0**, aus `publ_pipeline_v4x_port_wt`, Branch `port-v4x`, Basis `fbf2edb`. Phase A ändert ausschließlich Dokumente. Die Arbeitskopie enthält zu diesem Zeitpunkt weiterhin v3.5-Laufcode; die Revisionsfunktionen sind noch nicht portiert. Beleg: Git-Basis und [FILE_INVENTORY.tsv](FILE_INVENTORY.tsv), insbesondere 3.606 nur im Quellrevisionsstand vorhandene Dateien.

**Fachliche Sperre:** Eine technisch vollständige Pipeline mit verbindlichem Kontrollvergleich ist erreichbar. Eine als allgemein geeigneter Filter bzw. als EPI2ME überlegen freigegebene NC4_MIN3-Pipeline ist durch P3 nicht gedeckt. Der feste Filter lässt ≥200 bp in allen Armen keine c5-Detektion übrig (`revision/port/P3/P3_RESULTS.md`, Kerntabellen/Moduleffekt). Phase B muss das reproduzieren und sichtbar berichten. Sie darf die Regel nicht heimlich ändern oder einen sekundären Siegerpunkt wählen. Ein neuer Kontrollansatz braucht ein eigenes Konzept/Lock/Validierung vor echter Berechnung.

## Architektur und unterstützte Betriebsarten

Ein gemeinsamer konfigurierter Controller besitzt zwei explizite Eingangswege:

```mermaid
flowchart TD
  F[Neue FASTQs und Librarymanifest] --> Q[QC und Hostfilter; Post-host-Manifest]
  Q --> L[Expliziter Längenpool]
  L --> K[Kraken2-Arm]
  L --> B[BLASTn-Arm: alle eigenen eligible Reads]
  S[Bestehende gebundene Outputs] --> I[Read-only Import und Migrationsreceipt]
  I --> E[Vollständiges kanonisches Read-Ledger]
  K --> E
  B --> E
  E --> A[Drei eigene Projektionen und Featureverträge]
  A --> M[Kraken-, BLAST- und Dual-Modellentscheidung]
  C[c0-Counts, Rollen, Donor, Flowcell, Nenner] --> N[Pflichtvergleich NC4_MIN3]
  M --> N
  N --> O[Baseline, Gate, NC4-Call, Gründe und Kontrollbericht]
  O --> V[Getrennte Common-/Native-Vergleiche und Endpunkturteile]
```

Die Zeichnung zeigt alle optional verfügbaren Komponenten; in einem echten Kraken-only-Lauf wird BLAST weder aufgerufen noch benötigt. In BLAST-only werden Kraken-Tool und -Index nicht benötigt; die unabhängige Taxonomie bleibt erforderlich. Dual aktiviert beide. Der Importweg startet **keine** Tools, erzeugt keinen neuen Readpool und kann vollständig aus gespeicherten Tabellen arbeiten. Eigene Artefakt-Namespaces: `arms/kraken`, `arms/blast`, `arms/dual`, jeweils Baseline und `controls/NC4_MIN3`. Kein gemeinsames Modell, keine Übernahme fremder Armcounts, kein OR finaler Calls.

Vier Betriebsarten müssen getrennt dokumentiert und geprüft werden:

1. Konfigurationsprüfung/Plan: Schema, Pfade, Version, Ressourcen und explizite Policies prüfen; keine FASTQ-Inhalte, Ausgabeverzeichnisse, Locks oder Toolstarts.
2. Reuse/Evaluation: historische Such-/Feature-/OOF-/Comparatorquellen lesen, Identitäten prüfen, neue Portableitungen in neuem Ziel schreiben. Keine Fits oder Klassifikation bei unveränderter Semantik.
3. Neue Inferenz: ein geprüftes Deploymentmodell je Arm, identischer vereinbarter Vorverarbeitungsvertrag und geeignete gematchte c0; Akquisition nur nach gesonderter Ausführungsfreigabe. OOF- und All-data-Deploymentpakete strikt unterscheiden.
4. Entwicklung/Training: eigener expliziter Modus, designgebundene nested LOFO-Validierung, inneres Training/Skalierung/Schwellen; keine automatische Modellreparatur oder Modellsuche im Inferenzpfad.

Primärprofil wie vorhandener Run: Vorhost-Minimum 6 bp, mittlere Q≥15, maximale Einzelbasenfraktion 0,6, kein Längenmaximum, `minimap2_then_bwa`, nach Host fix ≥200 bp; BLAST alle geeigneten Reads, `megablast`, fünf Targets, ein HSP, E-value 10, keine Identity-/Coverage-Grenze. Das ist die **belegte Reuse-Referenz**, keine Behauptung optimaler Parameter. Nachweis: P1 `P1_REUSE_ASSESSMENT.md`, gemeinsame Einstellungen, `P1_OUTPUT_AUDIT.json:common_configuration`; tatsächliche Argv-Prüfung in `P1_AUXILIARY_AUDIT.json:actual_kraken_blast_command_checks`. Andere Profile ausdrücklich sekundär/neue Methoden.

## Reihenfolge und Abnahme

Dateinamen mit `v4` in dieser Tabelle sind **geplante** neue Ziele; sie existieren in PA noch nicht. Genaue Quellen/Imports/Definitionen stehen im vollständigen [MODULE_TEST_CONFIG_INDEX.tsv](MODULE_TEST_CONFIG_INDEX.tsv). Aufwand sind Entwicklungs-Schätzungen, keine Laufzeitfreigabe; insgesamt grob 5–10 fokussierte Arbeitstage, überlappende Arbeit nicht doppelt addieren.

| Schritt / Aufwand | Arbeit und konkrete Quellen | Abnahmekriterien |
|---|---|---|
| B00 Quellenfreeze / 0,5 Tag | PA-Commit, P1/P2/P3, Quell-HEAD/Bloblisten und Referenzmanifest in neuem `revision/port/PB/...` binden. Keine historischen Dokumente ändern. | Branch `port-v4x`, saubere Ausgangslage; Hash-/Pfad-/Libraryinventar vollständig; PA-Scope und P3-Adversität maschinenlesbar; erlaubte Schreibwurzeln geprüft. |
| B01 CLI, Version, Konfiguration / 0,5–1 Tag | Revisionsrunner/`revision_cli.py`/Shellwrapper portieren; zentraler Versionswert `4.0`, Anzeigename `Revision-v4.0`. Neues `config/v4.example.json`, versioniertes Schema, Reuse-/Inference-/Trainingprofile. | `--version` konsistent in CLI, Ergebnissen und Doku; erforderliche Eingaben fehlen → klarer Fehler vor Output/Toolstart. CLI > explizite freigegebene Envwerte > JSON, Pfade relativ zur jeweiligen Config, keine impliziten `/home/diablo`-Fallbacks. Legacy MAIN/GUI/Installer umgehen Kernpfad nicht, melden unsupported; kein Systemschreiben. |
| B02 Schreib-/Ressourcenschutz / 0,5–1 Tag | `validate_output`, `safe_path`, `heavy_job`, Runtime-/Locklogik anpassen. Historisch `PROJECT/revision` und `revision/locks` sind zu weit. | Aufgelöste Ziele nur neu unter Arbeitskopie oder `revision/port/**`; kein Schreiben in `.git`, Sources/Configs/Docs als Runziel, andere Worktrees, bestehende Revision, Manuskript, Rohdaten/DBs. Symlink-/`..`-Umgehung und bestehendes Ziel scheitern. Locks/Temp/Logs nur PORT-Wurzeln, keine HOME-/System-/Installationsschreibzugriffe. Synthetische Abbruch-/Kindprozess-/Atomic-write-Tests. |
| B03 Evidenzkern und Importabhängigkeiten / 1–2 Tage | `evidence.py`, `kraken_selection.py`, `sample_taxon_features.py`, `analysis_projection.py`, `compatibility.py`, `environment_lock.py`, `search_cache.py`, `output_retention.py`; transitive Truth-/EPI-/Admissionhelper extrahieren. | Jedes geeignete ID genau einmal im Ledger; raw taxids, no-hit/not-queried/disabled/unresolved getrennt; gapped HSP korrekt; Ties nicht willkürlich; Konflikt/Union korrekt. Standalone Kraken ohne BLAST, BLAST ohne Kraken, Dual; keine historische Pilot-/Supervisorausführung durch Import. |
| B04 Reuse und Vertragsmigration / 0,5–1 Tag | Neuer `scripts/import_v4_evidence.py`-Adapter (geplant), P3 `analysis/preflight.py` als Referenz, P1/P3-Manifeste/Receipts. Historische Quellpfade werden Daten, keine Codekonstanten. | Read-only Quellen; alle Hash-/Status-/Schema-/ID-/Fold-/Scopegates. Herkunftsvertrag bleibt unverändert erhalten, neuer Portvertrag nennt Source-ID, Target-Semantik und Gleichheitsbelege. Kein Ignorieren einer ID-Abweichung/kein bloßes Umlabeln. Bei semantischer Änderung gezielte Regeneration/Refit erst separat spezifizieren. |
| B05 Getrennte Modelle und Entscheidung / 0,5–1 Tag | `R/lib/model_validation.R`, `train_glmm.R`, `run_glmm.R`, Modellspecs, S07R-OOF-/S15-Artefaktadapter. | Falscher Arm/Cutoff/Feature-/Umgebungsvertrag wird abgelehnt; Scores/Scaler/Schwellen getrennt; rank-deficient/nonconverged Fits fail; unerreichtes Ziel `Inf`/Status/Nullcalls, PPV NA. Kein All-data-Score in äußerer Evaluation; Deploymentmodell separat. |
| B06 Pflichtkontrollen / 0,5–1 Tag | Reine Gate-/Pairing-/Berichtsfunktionen aus P3 in neuen `scripts/negctrl_v4.py` und Adapter (geplant); P2-Regel unverändert. | Exakte Integergrenzen, Poolung vor Glättung, eigene Armcounts, Post-host-Nenner, Blockausschluss. Positive Paarung genau einmal, fehlende Kontrolle → `not_evaluable`/Stopp. Baseline, Gate, Enrichment, NC4-Call und Gründe persistiert. P3-Nullresultat ist erwartetes wissenschaftliches Resultat. |
| B07 Vergleich und Berichte / 0,5–1 Tag | EPI2ME-Importer/Accounting-/Label-/Mergehilfen, S09R/S10/S11/S16c-Statistikfunktionen; neuer report-only Export statt WP7-Manuskriptgenerator. | Common/native exakt getrennt, volle native Totals/Originalrounding, Gruppen-OR nach Memberfilter. Alle Originalanker/Raster, c4/c5 einzeln/kombiniert, B0/Boff/Boff45/Bcohort, PPV/NA/Unsicherheit. Pflichtbaseline/Moduleffekt/S_POOL. Kein neuer Brier aus binären Vetos und kein Sieg aus Nullcalls. |
| B08 Längenprofile und Retention / 0,5 Tag | S07S-Subsets, S15r-Inputs/Evaluate-/Mergelogik, `R/detect_dynamic_cutoff*.R` als explizite optionale Politiken. | ≥200 primär; ≥100/150/300/500 getrennt sekundär. Disjunkte ID-Bins vor Aggregation; konstante Post-host-Nenner; passende eigene Fits/OOF. EPI bleibt ≥200-Referenz, keine neue Gleichinputbehauptung. Retention aller Kandidaten/Counts/Schwellen/Quellen. |
| B09 Synthetische technische E2E-Abnahme / 0,5–1 Tag | Portierte fachliche Tests/Oracles plus neue integrierte v4-Fixtures; alte Patch-/Plan-/Branchprüfungen durch aktuelle ersetzen. | Siehe Testmatrix unten. Kein echter Datensatz, kein Klassifikations-/Heavyjob und kein Netzwerk. Standardprüfungen aus beliebigem CWD/Configpfad; Artefakte nur in neuen autorisierten Testzielen. |
| B10 Autorisierte Reuse-Regression / Rechenzeit siehe Rerun-Dokument | Erst nach technischem PASS und separatem Auftrag: bestehende 48er-Outputs erneut binden, importieren, alle vorgesehenen Tabellen/NC4-Vergleiche erzeugen. | Gegen P3 alle Schlüssel, Counts, Calls, Gates, Null-/NA-/Endpunkturteile reproduzieren; numerische CI-Toleranzen nur aus unveränderter Rechenmethode vorab begründet. Keine neue Suche/Fits. Vollständigkeit 15.120 benannte/3.780 volle Rasterprüfungen beim vollständigen P3-Profil. Wissenschaftliche Adversität bleibt sichtbar. |
| B11 Releasekandidat und Freigabeprüfung / 0,5 Tag | Offline-Nutzungsanleitung, Abhängigkeiten, konfigurierbare Beispielpfade, Änderungs-/Migrationshinweise, Lizenz-/Fixturebelege, Quellen-/Test-/Runmanifest. | CLI von Prüfung über Reuse bis Report durchgängig; neue FASTQ-Akquisition synthetisch verkabelt, realer Tool-/Ressourcennachweis gesondert bezeichnet. Version 4.0 konsistent. Keine EPI2ME-Überlegenheits-/Produktionsfreigabe durch bloßen technischen PASS. Kein Push/Tag/Publishing in PORT. |

B02/B03 sind vor allen ausführbaren v4-Prüfungen abzuschließen: `analysis_projection.py:29–35` bindet historische Truth-/EPI-Producer transitiv; `heavy_job.py:74–85,191–193` lädt alte Supervisorhelper. Ein scheinbar kleiner Kopierport ohne Abhängigkeitsabschluss wäre unvollständig. Der Importindex dokumentiert diese Kanten; Phase B muss die tatsächliche Importclosure prüfen und die benötigten reinen Funktionen lösen, statt alle 233 historischen Skripte startfähig zu kopieren.

## Daten, Referenzen, Umgebung und Ressourcen

| Vertrag | Belegter Bestand | Lücke / Abnahme |
|---|---|---|
| Library-/Kontroll-/Foldmanifest | `revision/decisions/WP4_S07M/DESIGN_v6.csv`; `revision/inputs/INPUT_FASTQS.tsv`; S09-Nenner-/Paarungstabelle; P2-Controls | Neues `samples.tsv`/Schema: eindeutige Library-ID, Donor, physische Flowcell, c0–c5, Controlmaterial/-rolle, Inputpfad/-hash, Checkpoint und Basecalling-Provenienz. Keine Pairingableitung aus Dateinamen oder zusätzlicher Blankidentität. |
| Such-/Evidenzoutputs | P1 Libraryinventar; P3 Eingabemanifest und ID-/OOF-/Receiptgates | Config nennt alle Quellwurzeln, keine festen `/home/tdinse`-Pfade im ausführbaren allgemeinen Code. Beispiele dürfen ausdrücklich lokale Profilwerte enthalten. Quelle unverändert lesen; neue Run-/Migrations-ID und eigener Output. |
| Host | `/home/tdinse/new_hg38/hg38.fa`, vorhandene minimap2/BWA-Indizes; P1 gemeinsamer Vertrag | Assembly-/Build-/Indexidentität und vorhandene Revalidierung prüfen, benötigte Indexkomponenten listen. Reuse verlangt keine Hostsuche; neue Akquisition scheitert vor Start bei fehlendem Index/Beleg. |
| Kraken | Standard-8 `/home/tdinse/epi2melabs/data/Standard-8/k2_standard_08gb_20241228_db`; Kraken2 2.1.3 | Referenz-/Buildreceipt, Header/opts/hash-Komponenten, Inhaltsdatum und Version binden. Kein neuer DB-Build/Download. Byteidentität großer Komponenten bleibt ohne vertrauenswürdigen Vollhash UNKLAR. |
| BLAST | `/home/tdinse/core_nt_20260912/core_nt`; BLASTn 2.17.0+; oben genannte Parameter | Vollständige Alias-/Volume-/Statistikabhängigkeiten, kleine Hashanker und großer Revalidierungsbeleg. Zehn gespeicherte Felder genügen für gewählte Methode; fünf berichtete Targets sind keine vollständige Tieexhaustivität. |
| Taxonomie/Scope | `revision/references/taxonomy/ncbi_20260915.csv` plus Meta-/delnodes-/merged-Regel; `revision/inputs/ANALYSIS_POLICY_S07.json`, `TRUTH_PRIMARY_S07.csv` | Unabhängig von Krakenreport und BLAST-Titeln. Kanonische Abstammung/gelöschte IDs, bakterielle Grenze, Ausschlüsse und 851/76859-Gruppe exakt binden. Keine klinische Abwesenheit aus nominalen Labels. |
| Werkzeuge Python/R | Gespeichertes `V31/config/environment_s04.lock.json`: CPython 3.12.3, R 4.5.3, jsonlite 2.0.0, lme4 2.0.6/Matrix 1.7.4 samt transitiven Paketen; Modelle haben eigene Runtimebelege | Exakte ausgeführte lokale Umgebung lesen/prüfen, keine Installation. Diese historische Config allein beweist weder aktuelle Verfügbarkeit noch Identität späterer S07J-Modelle; tatsächliche Modell-/Runlocks maßgeblich. R-Library über freigegebenes Profil statt `/home/diablo/.../4.4`. |
| Akquisitionswerkzeuge | P1: minimap2 2.26-r1175, BWA 0.7.17-r1188, samtools 1.19.2, Kraken2 2.1.3, BLASTn 2.17.0+ | Toolpfade/Versionen/Content-Identitäten pro Profil, nur benötigte Armtools verlangen. Fehlendes Tool blockiert nur die entsprechende Akquisition, nicht reines Tabellen-Reuse. |
| Tabellen/Statistik/Plots | P3-Adapter verwendet numpy; Revisionskern überwiegend Python-Standardbibliothek; R-Modelle jsonlite/lme4; optionale alte Plotter ggplot2/patchwork | Minimale Runtimeabhängigkeiten aus tatsächlicher Importclosure festlegen; numpy-Version für portierten vektorisierten CI-Pfad binden. Keine Shiny-/GUI-/Plotpakete als Voraussetzung für headless Inferenz. Verfügbarkeit/Offlinebestand in Phase B prüfen, fehlend → dokumentierter Stopp, keine Installation. |
| EPI2ME | Gepinnter wf-metagenomics v2.13.0 / Commit `c315435d43f5164ac210225e2f87c0233613860b`, historische Nextflow-/Image-/Bracken-/Quellreceipts; bestehende Imports | Vollständige vorhandene Workflow-/Engine-/Image-/Input-/Outputkette separat revalidieren. Reuse-Importer benötigt keine gestartete Engine. „Native“ bleibt native Berichtssemantik. Kein Beschreiben von Original-DBs durch Bracken-Marker; spätere Stagingrechte separat planen. |
| Ressourcen | P3: 115,04 s Auswertung, max RSS ≈2,508 GiB; Präflight 53,55 s. Historische BLAST-Admission verlangt ganz andere Ressourcen | Dokument-/Reuse-/Synthetikstufen `nice -n 10`, max 4 Threads, RAM <16 GB, je Einheit <30 min. OMP/BLAS explizit deckeln, keine verschachtelte Überbuchung. Neue BLAST-/EPI2ME-/Hostjobs brauchen gesonderte Segmentfreigabe und realistischen Ressourcenplan; historischer 320-GiB-Admissionbedarf passt nicht in diese Hülle. |

Aktuelle Tool-/DB-Verfügbarkeit, freier Speicher/Platz und neue native Workflow-Gesamtidentität sind in PA **nicht neu vollständig geprüft**. Sie sind explizite B-Preflightgates, keine erfundenen Erfüllungsstände. Einen vollständigen Multi-TB-Referenzhash darf ein leichter Präflight nicht ungeplant starten; vorhandene vertrauenswürdige Belege suchen und die verbleibende Grenze ausweisen.

## Verbindliche Testmatrix

| Bereich | Konkreter fachlicher Test / Oracle |
|---|---|
| Portabilität/Schreibgrenzen | Config in anderem CWD, relative Pfade/Leerzeichen, zulässige Overrides, fehlende Pflichtwerte. Nicht existierendes Target prüfen; Symlink-/`..`-Ausbruch, bestehendes Ziel, geschützte Revision/Worktrees/DB-Ziele ablehnen. Dry-run erzeugt nichts und startet keine Tools. |
| Arme/Evidenz | Kraken-only ohne BLAST und umgekehrt; unabhängige Speziestaxonomie, höherer Rang, merged/deleted/missing IDs, gapped HSP, gleichgute widersprechende Hits; BLAST-only bei Kraken U bleibt erhalten. Alle eligible IDs einschließlich no-hit/neither exakt einmal. |
| Counts/Scope | Übereinstimmung zählt einmal in Union, Konflikt je anderes Taxon einmal, keine Summe als Dualunion; Ausschlüsse ändern Nenner nicht. 851/76859 nur deklarierte Mitglieder, nicht ganze Gattung; identische Einzelarmprojektionen und separat erzeugte Einzelarmledger. |
| Modelle | Direkte unabhängige Fixed-effect-Algebra gegen Predictions, trainingsinterne Skalierer/innere Scores/Foldmanifeste; Leakagemutationen scheitern. Volle feste Matrix, Nichtkonvergenz/Singularität nach explizitem Spec, falscher Arm-/Contract-/Cutoff scheitern. Empty held-out panel und erwartete Taxa ohne Kandidat bleiben korrekt. |
| Kontrollen | Alle 43 P2-Fixtures auf portierten echten Funktionen, 12 P3-Adaptertests als Ausgangspunkt; R4/min3 exakt inklusive, Poolcount/N vor einmaliger Glättung, Ns≠NC, Controlcount 0, beide geteilten Blöcke, fehlende/doppelte Paarung/OOF/Counts, supported=false. Keine stillen Fallbacks. |
| EPI2ME/Urteile | Common `>=` versus native `> round`, voller native Nenner einschließlich U, Memberfilter vor Gruppen-OR, Nulltables nur bei belegtem All-unclassified. Keine Calls → PPV NA. Benannte Achsen unabhängig von voller Dominanz; Gleichheit und NA-Gegenbeispiele aus P2 R1. |
| Längen/Retention | Disjunkte 100–149/150–199/≥200-ID-Mengen, kumulative Zeilen unverändert, keine Counts-/Callvereinigung; strengere Subsets. Fehlendes Rohartefakt/Receipt/Score muss Gate scheitern lassen. |
| Integrierte synthetische E2E | Kleine künstliche FASTQ mit Hosttool-/Klassifikator-Stubs bis drei Armoutputs, eigene Kontrollen und Report; eigener Import-E2E-Pfad bis identischen Counts/Calls. Stubs belegen Verkabelung, keine reale Toolgüte. Kein protected Repo-Testcode ausführen, der dort schreibt. |
| Spätere Reuse-Regression | Alle P3-Call-/Gate-/Count-/NA-/Urteilsschlüssel, gepaarte CIs und Baselines/Sensitivitäten im vollständigen Profil. Timestamps/Portquellpfade getrennt von wissenschaftlichen Tabellen vergleichen; kein Ändern der Expected-Werte nach Ergebnis. |

Vorhandene Tests sind Ausgangsmaterial mit konkretem Oracle, kein Auftrag zu sinnlosen Wrapper-/Implementierungsspiegeltests. Historische Testnamen und Funktionen sind in [MODULE_TEST_CONFIG_INDEX.tsv](MODULE_TEST_CONFIG_INDEX.tsv) vollständig aufgelöst. Nach Codeport sind zielgerichtete fachliche Tests und die integrierte Abnahme erforderlich; PA hat sie nicht ausgeführt.

## Definition „fertig“ und offene Freigabegrenzen

**Technisch fertig:** Unterstützte CLI/Configs/Version 4.0, unabhängige Arme, Pflichtkontrollvergleich, unveränderte Rohquellen, überprüfbare Migration, vollständige Outputs/Abhängigkeiten, schreibgeschützte Quellen, synthetische E2E-Abnahme und genehmigte Reuse-Regression bestehen. Ein frischer echter FASTQ→Report-Lauf wäre ein zusätzlicher Integrations-/Ressourcennachweis, falls benötigt separat mit explizitem Daten-/DB-/Toolvertrag; kein pauschaler 48er-Neulauf nur wegen Port.

**Wissenschaftlich erfolgreich gegen EPI2ME:** nicht aus technischer Fertigstellung ableiten. Unverändertes NC4_MIN3 verfehlt nach P3 die gesperrten Vorteilskriterien. S16c `revision/wp7/s16c_curve/RESULTS_SUMMARY.md:1–8` stützt ebenfalls keinen „bestes aus beiden Welten“-Vorteil. Externe Validierung/weitere Comparatoren (A05/A06), vollständig kausale DB-Kontraste und kontrollierte Inferenzzeit/RAM-Vergleiche (C05) sind durch den Softwareport nicht erledigt. Keine klinische Freigabe.

Offen für Timo ist nur der **zusätzliche Arbeitsauftrag**, nicht die Auswahl fachlicher Grenzwerte: neues Kontrollkonzept entwickeln/validieren; unabhängige Daten/zusätzliche Comparatoren beschaffen; gegebenenfalls echte Tool-/Ressourcenvalidierung beauftragen. Konkrete fachliche Empfehlungen und Laufzeitfolgen stehen in [IMPROVEMENT_PROPOSALS.md](IMPROVEMENT_PROPOSALS.md). Bestehende P2/P3-/S16c-/S15-Freigaben werden nicht auf neue Regeln oder neue Runs übertragen. Diese Phase A endet mit Dokumentationscommit und Status, ohne echte Berechnung zu starten.
