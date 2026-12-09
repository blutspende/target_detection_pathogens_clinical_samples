# PORT-PA: Negativkontrollen in Revision-v4.0

**Entscheidung:** Der Vergleich jeder Probe mit dokumentierten c0-Kontrollen wird eine verpflichtende Stufe. Die unveränderte geprüfte Regel heißt **NC4_MIN3**; Basiscall und gefilterter Call bleiben nebeneinander erhalten. P3 zeigt, dass dieser harte Filter die Low-concentration-Detektion massiv beeinträchtigt. Er wird deshalb als geprüfte Vergleichsausgabe integriert und **nicht als allgemein geeigneter Produktionsstandard freigegeben**. Eine andere Regel verlangt neues Konzept, Lock und Validierung; in PA wird keine gewählt.

Pfade/Commitabkürzungen wie in [PORT_COMPARISON.md](PORT_COMPARISON.md). Maßgeblich: `revision/port/P2/P2_NEGCTRL_CONCEPT.md`, `P2_NEGCTRL_LOCK_DRAFT.json:primary_rule,controls,phase_B`, `P2_REVIEW2.md` (PASS) und `revision/port/P3/P3_LOCK_FINAL.json`, `P3_RESULTS.md`, `results/STATUS.json`.

## Alte v3.5-Logik: optionaler Countvergleich nach Readreduktion

`V35/shell/base:28,45,78,240–241` reicht optional `-n NEGSAMPLE` weiter. `shell/run_tdcs_dev.sh:715–809` kopiert/dekomprimiert eine FASTQ oder verkettet Dateien eines Verzeichnisses und startet die separate negative Shellpipeline. Die Referenz-/Thread-/Auswahlparameter werden teilweise weitergereicht; die Skripte besitzen dennoch eigene Hardcodes, z. B. Kraken-DB und R/BWA-Pfade (`run_tdcs_dev.sh:111–118,201,275,773`; `run_tdcs_dev_negative.sh:46–53,132,195`). Aus diesem Code folgt keine belegte identische historische Ausführung.

Nach Kombination/Reduktion vergleicht `expected_noise_calculation` die beiden `reduced_c_k_b.csv` (`shell/run_tdcs_dev.sh:813–848,1127–1135`). `R/calculate_expected_noise.R:60–82,91–124` zählt reduzierte Readzeilen je `final_taxon_name`, ergänzt fehlende Taxonnamen mit Count 0 und berechnet:

```text
alte_taxon_ratio = negative_count / (negative_count + normal_count)
```

Das ist weder eine Expositionsnormalisierung auf alle Post-host-Reads noch eine Kontaminationswahrscheinlichkeit. Die globale Ratio wird analog aus Zeilenzahlen berechnet. In `R/results_summary.R:112–125` muss zusätzlich zum GLMM-`trusted` die Ratio **streng kleiner als 0,25** sein. Eine nicht gefundene Taxonratio wird dort zu 0; ohne Noise-Datei lässt die Zusammenfassung trusted-Reads durch (`:132–137`). Der Shellrunner warnt bei Fehler der negativen Verarbeitung bzw. Noiseberechnung und läuft weiter (`:1087–1096,1127–1135`); die Zusammenfassung unterstützt ausdrücklich GLMM-only (`:908–918`).

Diese Beobachtungen beschreiben den vorliegenden Quelltext. **Ob frühere v3.5-Echtläufe den optionalen Kontrollpfad erfolgreich ausgeführt haben, ist UNKLAR.** Das alte `pipeline_runs.log` belegt ihn nicht; P1 `P1_AUXILIARY_AUDIT.json:pipeline_runs_log` und `P1_NEGCTRL_USAGE.md`, Belegtabelle, begrenzen den Nachweis.

## Was im großen Revisionsrun tatsächlich genutzt wurde

Die acht c0-Libraries wurden wie die 40 Positivlibraries klassifiziert; sie gingen innerhalb der jeweiligen Trainingsblöcke als nominal negative Beispiele in Modelle/innere Schwellenwahl ein und wurden separat/deskriptiv ausgewertet. Das adaptive alte Modul lief dort **nicht**: 48/48 `controls=[]`, `noise_filter=disabled_unvalidated`, `controls_status=not_configured`. Quellen: `revision/port/P1/P1_NEGCTRL_USAGE.md`, Belegtabelle und Abschnitt „Wie c0 tatsächlich …“; `P1_OUTPUT_AUDIT.json`, `P1_AUXILIARY_AUDIT.json:dual_training_input_control_rows`; V31 `scripts/tdpcs_revision.py:394–396,416–429`. „Keine Negativproben verwendet“ wäre falsch.

c0 bedeutet hier **ungespiktes Vollblut**, nicht nachgewiesene Extraktionsblanks oder NTCs. Acht Donoren liegen in sechs physischen Flowcell-Blöcken. Identität und Paarung kommen aus `revision/decisions/WP4_S07M/DESIGN_v6.csv`, gegengeprüft gegen `revision/wp5/controls_s09/LIBRARY_DENOMINATORS.tsv`. Die Design-Datei hat keine `paired_control`-Spalte; diese wird aus Kontrollrolle/Donor/Flowcell hergeleitet und gegen die S09-Tabelle geprüft (P2_REVIEW2, Kriterium e).

| Donor | c0-Library | Flowcell | Post-host-Nenner N (P1) |
|---|---|---|---:|
| tdv1 | tdv1_barcode17 | FBB16496 | 8.814 |
| tdv3 | tdv3_barcode23 | FAZ82149 | 5.237 |
| tdv4 | tdv4_barcode20 | FBB15071 | 6.742 |
| tdv5 | tdv5_barcode20 | FBB15071 | 5.280 |
| tdv6 | tdv6_barcode21 | FBB14579 | 24.713 |
| tdv7 | tdv7_barcode21 | FBB14579 | 5.528 |
| tdv8 | tdv8_barcode21 | FBB17488 | 33.878 |
| tdv9 | tdv9_barcode21 | FBB14811 | 11.274 |

Quelle jeder Zahl: P1 `P1_NEGCTRL_USAGE.md`, Negativproben-Inventar; P3 `results/CONTROL_INVENTORY.tsv`, `CONTROL_PAIRS.tsv` enthalten den gebundenen Analysebestand. Insgesamt 7.761 ≥200-bp-Kontrollreads sind bereits klassifiziert. Weitere echte Blank-/NTC-Identitäten unter Off-design-Dateien sind **UNKLAR**; kein automatisches Hinzufügen.

## Neue unveränderte Regel NC4_MIN3

Einheit ist Library × `analysis_taxid` × Arm × Cutoff. Primär bleibt ≥200 bp; ≥100/150/300/500 sind vorab festgelegte Sekundäranalysen. Der historische Primärendpunkt ist ausschließlich Dual/NC4_MIN3/≥200 im ursprünglichen Primäruniversum. Einzelarme und andere Cutoffs ersetzen ihn nicht.

Für Probe `s`, Kontrollmenge `C`, Arm `a`, Cutoff `L`:

```text
xs = eigene unterstützende Reads für analysis_taxid, Arm a, Cutoff L
Ns = alle Post-host-Reads der Probe vor Längenfilter und Scopeausschluss
xC = Summe der entsprechenden Kontrollcounts
NC = Summe der entsprechenden Kontrollnenner

ps = (xs + 0.5) / (Ns + 1)
pC = (xC + 0.5) / (NC + 1)
E  = ps / pC

gate = xs >= 3 AND E >= 4
nc4_call = eigener gespeicherter äußerer OOF-Basiscall AND gate
```

Beide Grenzen sind inklusiv. Für die Entscheidung ohne Gleitkommatoleranz:

```text
xs >= 3 AND (2*xs+1)*(NC+1) >= 4*(2*xC+1)*(Ns+1)
```

Die 0,5-Pseudocounts werden **einmal nach Summierung** eines Kontrollpools angewandt. Kraken verwendet `count_1`, BLAST `count_2`, Dual `union_count`; in der jeweiligen Einzelarmprojektion stimmt der eigene Count mit `union_count` überein. Dual ist die Menge eindeutiger Read-IDs je Taxon, nicht `count_1+count_2`. Derselbe Konfliktread kann zwei verschiedene Taxa unterstützen. Quellen: P2-Lock `primary_rule`; V31 `scripts/sample_taxon_features.py:19–37`, `analysis_projection.py:83–107`; P3 `analysis/p3_negctrl_analysis.py:76–88,261` und `analysis/P3_CODE_REVIEW.md`.

Die Regel ist ein **nachgeschaltetes Veto**, keine Subtraktion, kein Modellmerkmal, kein neuer Fit und keine kalibrierte Wahrscheinlichkeit. Gespeicherte Modelle, Skalierer, Scores, innere Schwellen und äußere Calls bleiben unverändert. Nach dem Veto wird kein „neuer Brier“ berechnet; eine Score-Brier-Referenz bezeichnet nur die alten Scores, einschließlich expliziter unsupported-Placeholdergrenzen.

### Paarung und Fehlerzustände

- Positive c1–c5: genau eine c0 desselben Donors und derselben physischen Flowcell. Keine Auswahl nach Taxon oder Ergebnis.
- c0 als Ziel: alle c0 außerhalb der gesamten eigenen physischen Flowcell poolen; eigene Probe, eigener Donor und sämtliche Mitflowcell-Donoren ausgeschlossen. Bei den geteilten Blöcken FBB15071/FBB14579 sind es sechs Referenzen, sonst sieben.
- Gleicher Arm, Cutoff, Taxonomiescope und Nennervertrag für Ziel/Kontrollen. Die Zuordnung ist unabhängig vom Modelltraining; gemessene held-out Kontrollcounts gehen ausschließlich in das feste Veto ein und nicht in Fit, Skalierung oder Schwellenwahl.
- Vorhandene gültige Featuredatei ohne dieses Taxon: Count 0. Wirklich fehlender Feature- **und** OOF-Kandidat: Call 0, `supported=false`, ausdrücklich markierter Score-Placeholder 0. Vorhandenes Feature ohne passende OOF-Zeile, doppelte Schlüssel, fehlende Kontrolle/Datei/Status, `N<=0`, nichtganzzahlige Counts oder `x` außerhalb `[0,N]`: technischer Stopp/`not_evaluable`.
- Null Kontrollcount verwendet den Pseudocount und beweist keine Abwesenheit. Fehlende Kontrolle ist keine Nullkontrolle und erzeugt keinen stillen ungefilterten Call.

P2-Lock `controls`, `primary_rule.zero_and_missing`, `validation`; P3 `analysis/P3_CODE_REVIEW.md`, `results/INPUT_AND_FOLD_GATES.json`, `ADAPTER_INPUT_GATES.json`.

## P3-Ergebnisse: keine nachträgliche Auswahl

Die folgenden Werte sind **abgeschriebene gespeicherte Ergebnisse**, in PA nicht neu gerechnet. Quelle: `revision/port/P3/P3_RESULTS.md`, Kerntabellen/Moduleffekt; maschinenlesbar `results/primary_frozen_ge200/{METRICS_CI,MODULE_EFFECT_CI,ENDPOINT_VERDICTS}.tsv/json`, Schlüssel Arm/Regel/Population/Metrik. Recall/PPV in %, Hintergrund Calls je Library.

| Arm ≥200 | c4/c5-Recall ungefiltert → NC4 | c4 NC4 [95%-CI] | c5 NC4 | B0 ungefiltert → NC4 | Boff ungefiltert → NC4 | Kohorten-PPV NC4 |
|---|---:|---:|---:|---:|---:|---:|
| Kraken | 40,91 → 1,14 | 2,27 [0; 7,79] | 0 | 5,125 → 1,125 | 0,300 → 0 | 95,36 |
| BLAST | 47,16 → 1,70 | 3,41 [0; 11,69] | 0 | 5,375 → 1,125 | 0,325 → 0 | 95,57 |
| Dual | 42,61 → 1,14 | 2,27 [0; 7,79] | 0 | 5,250 → 1,125 | 0,275 → 0 | 95,36 |

NC4-Recall c4/c5: Kraken/Dual 1,14 [0; 3,90] %, BLAST 1,70 [0; 5,84] %. c0-Calls ungefiltert → NC4: Kraken 41→9, BLAST 43→9, Dual 42→9; jeweils acht Panel-/ein Off-panel-Call nach NC4. c5-TP: 35/41/37 ungefiltert → **0** in allen drei Armen, bei je 88 nominalen Positiven. Relative Kohortenhintergrundreduktion: 83,02/83,93/83,02 %, gleichzeitig Recallverlust c4/c5 39,77/45,45/41,48 Prozentpunkte. Ein Hintergrundgewinn allein ist kein Erfolg des Verfahrens.

| Referenz ≥200 | Recall c4/c5 [95%-CI] % | B0 | Boff | Kohorten-PPV % |
|---|---:|---:|---:|---:|
| EPI2ME-common train85 | 27,84 [16,67; 36,36] | 2,500 | 0,125 | 90,74 |
| EPI2ME-native fixed0p5 | 80,11 [74,03; 85,91] | 10,250 | 0,975 | 75,80 |
| EPI2ME-native train85 | 0 | 0 | 0 | NA |

Common fixed0p5 und train85 liefern hier identische gespeicherte Calls, keine zwei unabhängigen Belege. Native train85 verfehlt das Trainingsziel, erzeugt Nullcalls und hat undefinierte PPV; kein automatischer Sieg. Für Dual NC4 minus common train85 beträgt ΔRecall c4/c5 −26,70 [−35,91; −13,64] Prozentpunkte; gegen native fixed0p5 −78,98 [−85,35; −71,21].

P3 `results/STATUS.json:per_arm` urteilt für **alle** Arme common/native `nein`. Keine beobachtete Rasterdominanz gegen NC4 ≥200 ist keine Kurvenüberlegenheit und hebt den Recallverlust an den Originalankern nicht auf. 15.120 benannte Achsenzeilen und 3.780 separate vollständige Rasterprüfungen liegen vor; gleiche Koordinaten zählen als Gegenbeleg, NA darf einen anderen schätzbaren Gegenbeleg nicht löschen. Alle 75 sekundären Regel-/Arm-/Längenpunkte werden in `P3_RESULTS.md` berichtet; keiner wird zur neuen Primärregel befördert.

Die vier vorab festgelegten Sensitivitäten bleiben `S_RATIO2`, `S_RATIO8`, `S_MIN1`, `S_POOL`, jeweils nur eine Änderung, keine Kreuzprodukte. S_POOL nutzt auch für Positive blockfremde c0-Pools. Es bleibt ein Sensitivitätsvergleich, kein nachträglich gewählter Produktionsersatz.

## Gemeinsame Definitionen, Unsicherheit und Provenienz

EPI2ME-common: geschätzte Reads >0 und `>= fraction * post_host_pre_length`; die beiden Fusobacterium-Mitglieder vor dem Gruppentest summieren. EPI2ME-native: **je Mitglied** `count > round(fraction * full_native_total)` vor Scopefilterung, danach Gruppen-OR. Native Total behält unklassifizierte/Host-/Off-scope-Anteile. `fixed0p5=0.005`; Raster `0, 0.00001, 0.00005, 0.0001, 0.0005, 0.001, 0.005`. Bracken-Schätzcounts sind keine eindeutigen Read-IDs. Maßgeblich: S16c-v2-Lock `threshold_policies,comparisons`, P2/P3 `comparison_methods`, `revision/decisions/EPI2ME_S07E/IMPORT_DECISIONS_v1.md:5–9`. „Native“ ist hier die **native Berichts-/Nennersemantik desselben kontrollierten eligible Inputs**, kein neuer Rohinput-End-to-End-Lauf.

P3 nutzt die gleichen 10.000 gepaarten Ziehungen der sechs physischen Blöcke, Seed 20261129, gleiche Donorgewichte und gleiche Librarygewichte innerhalb Donor/Stratum. Differenz-CIs stammen aus Differenzen derselben Ziehung. B0 enthält alle nominal negativen c0-Calls einschließlich Paneltaxa; Boff Off-panel in c1–c5, Boff45 in c4/c5, Bcohort nominale FP über alle Libraries. PPV ist ein Quotient gewichteter Counts, kein Mittel von Library-PPVs. Keine Calls → PPV NA; degenerierter MCC NA; c0-Recall/Fbeta/MCC nicht anwendbar.

**B0 und alle B0-Kontraste sind bedingt auf feste beobachtete Referenzkontrollen.** Donoridentische Kontrollen für Positive versus blockfremde Pools für c0 erzeugen eine Asymmetrie; gemeinsame Referenzen zusätzliche Abhängigkeit. Der Bootstrap propagiert deren Unsicherheit nicht vollständig. S_POOL stets daneben berichten; keine klinische Spezifität, unabhängige Bestätigung oder formale Überlegenheit ableiten. Die bekannte Kohorte hat acht Donoren/sechs technische Blöcke und nominale Spike-in-Labels. Explorative zusätzliche F0,5/F2-Strata sind in P3 `REPORTING_SCOPE.json` ausdrücklich aus allen Urteilen ausgeschlossen.

P2-Status/Draft bewahren historische `DRAFT_PENDING_REVIEW`-/Nichtausführungsfelder. Der tatsächlich gebundene Folgeabschluss steht in P2_REVIEW2 PASS und **P3_FINAL**: `P3_LOCK_FINAL.json:p3_implementation_binding` mit effektiven P3-Pfaden und expliziter Autorisierung, `P3_RUN_RECEIPT.json`, `results/RUN_RESULT.json`. P3 berichtet Hash-/Größengates für 1.255 Dateien/1.959.415.484 Bytes sowie Read-ID-/S15-/OOF-Gates PASS, keine neue Klassifikation/keine Fits. Seine Codeprüfung war ein separater Lesedurchgang desselben Codex, keine unabhängige Zweitbegutachtung. Große DB-Byteidentität und separate native Workflow-Provenienz sind damit nicht vollständig neu bewiesen.

`results/INPUT_HASH_GATES.json` bewahrt dagegen den Zwischenstatus `CHECKING`. Als Abschlussbelege werden deshalb `INPUT_AND_FOLD_GATES.json:status=PASS` und `COMPLETENESS_AUDIT.json:status=PASS,all_1255_bound_inputs_rehashed_after_execution=true` zusammen mit dem Runreceipt verwendet; die Zwischenstandsdatei wird nicht als finaler PASS ausgegeben oder verändert.

## Integration in Phase B

Der Kontrollschritt folgt **jeder eigenen Armmodellentscheidung**. Für Benchmark-Reuse lädt er gespeicherte arm-/cutoffspezifische OOF-Calls; für neue Proben ein separat gebundenes Deploymentmodell. P3-Benchmarkgüte wird dabei nicht auf neue Proben übertragen.

Pflichtoutputs: Kontrollinventar/-paare, Count-/Nennerherkunft, Regel-ID/Parameter, taxid/Arm/Cutoff, `base_call`, `supported`, `xs,Ns,xC,NC`, Raten/Enrichment, exaktes Gate, `nc4_call`, eindeutige Gründe und technischer Status. Bei c0 als Ziel muss auch die Referenzmenge mit Blockausschluss sichtbar sein. Rohledger, Baseline, filtered Calls und vollständiger Kontroll-/Positivvergleich werden nicht durch eine gemeinsame „trusted“-Datei ersetzt.

Abnahme gegen die gespeicherten P3-Outputs einschließlich aller negativen Urteile, Nullcalls, NA und vier Sensitivitäten. Neue eigene Port-Provenienz statt alter Hash-IDs; keine Änderung von P1/P2/P3. Die Mindesttests und Reihenfolge stehen in [GAP_PLAN.md](GAP_PLAN.md). Eine andere Hintergrundregel oder geänderte Count-/Scoredefinition ist ein neues wissenschaftliches Verfahren mit Konzept/Review/Validierung vor echter Berechnung.
