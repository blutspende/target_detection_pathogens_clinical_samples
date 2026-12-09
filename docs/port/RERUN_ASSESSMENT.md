# PORT-PA: Braucht Revision-v4.0 einen neuen Gesamtlauf?

**Für die hier festgelegte taxid-basierte Armtrennung, NC4_MIN3 und die Vergleichslogik: nein. Die vorhandenen Klassifikations-, Feature-, OOF- und EPI2ME-Outputs reichen.** P3 hat genau diese Machbarkeit praktisch belegt. Ein vollständiger neuer identischer Klassifikationslauf würde den Verlust durch das nachgeschaltete Veto nicht beheben.

Diese Entscheidung ist eine Aufwandseinschätzung für Phase B. PA startet weder Reanalyse noch Pipeline/Klassifikatoren. **Ein technischer E2E-Nachweis der portierten Software bleibt nötig**: zunächst synthetisch, danach in einem gesondert autorisierten Reuse-Lauf auf vorhandenen Outputs. Das ist von erneuter Akquisition ab FASTQ und von einer unabhängigen wissenschaftlichen Validierung zu unterscheiden.

## Wiederverwendbarer Bestand und Nachweiskette

`A = revision/wp4/s07k_v4`, `M = revision/wp4/analysis_s07p`, relativ zur Projektwurzel; vollständige Pfade je Library in `revision/port/P1/P1_LIBRARY_INVENTORY.tsv`.

| Bestand | Beleg / Reichweite |
|---|---|
| 48 primäre Kraken-Tabellen, 2.164.235 Readzeilen | P1 `P1_REUSE_ASSESSMENT.md`, Bestand; `P1_OUTPUT_AUDIT.json:checks`; `A/tdpcs/<library>/kraken.tsv`. Keine doppelten IDs im geprüften Bestand. |
| 48 BLAST-Tabellen, 10.410.835 Hitzeilen / 2.156.615 unterschiedliche Reads | P1-Reuse/Inventar; `A/tdpcs/<library>/blast.tsv`, effektiver Zehnspaltenvertrag in `commands.jsonl`. Alle eligible IDs abgefragt, einschließlich Reads ohne Hit dokumentiert. |
| Eligible FASTA, Abfragelisten, vollständige Ledger, Post-host-Manifeste | Je Library `eligible.fa`, `blast_query_ids.csv`, `evidence.csv`, `read_manifest.csv`, `preprocessing.json`; P1 ID-/Nennerchecks. Neuer strengerer Subsetfilter benötigt keine neue Suchantwort. |
| Alle acht c0 bereits enthalten | P1 `P1_NEGCTRL_USAGE.md`, Inventar; zusammen 7.761 ≥200-bp-Reads. Keine fehlende c0-Klassifikation zu ergänzen. |
| Eigene Features/Modelle/OOF für Kraken, BLAST, Dual | `A/reports/<library>/<arm>/`, `M/inputs/<arm>.csv`, `M/models/<arm>/outer_predictions.csv`; `M/PLAN_BINDING.json` bindet tatsächlichen S07R-Producer. Nicht nur Ordnernamen vertrauen. |
| ≥300/500 | `revision/wp4/analysis_c01_s07s/cutoff_{300,500}/`, Inputs, eigene Modelle/OOF und Subsetreceipts. Bereits bestehende Ausgaben; nicht einfach ≥200-Modell auf andere Features anwenden. |
| 100–199 und kumulativ ≥100/150 | `revision/wp8/short_100_199_s15/evidence/<library>/`; P1 meldet aus gespeicherten Receipts 634.554 Kurzreads. Kumulative Ledger, Modelle/OOF unter `revision/wp8/merge_s15/cutoff_{100,150}/`. P3 hat die vorher in P1 offene vollständige ID-/Receiptprüfung nachgeholt. |
| EPI2ME-common/-native | Je Library `A/reports/<library>/epi2me/` mit Import-/Nenner-/Rastersichten; vorhandene primäre Calls und feste Trainingsschwellen. Die native Berichtssemantik ist kein Nachweis eines Rohinput-E2E-Comparators. |
| NC4-Ergebnisse samt Unsicherheit und Gründen | `revision/port/P3/results/{primary_frozen_ge200,secondary_common_five_cutoff}/`, vollständig samt Baselines, vier Sensitivitäten, Kontrollaudits, Kontrasten, Raster-/Endpunkturteilen. |

P3 `results/INPUT_AND_FOLD_GATES.json` dokumentiert PASS für alle 1.255 gebundenen Dateien/1.959.415.484 Bytes, Receiptlinks, vollständige Primär-/Kurz-/kumulative Read-ID-Mengen, unveränderte Quellzeilen und Kandidatenfolds. `ADAPTER_INPUT_GATES.json` belegt 5.092 primäre und 6.222 sekundäre Schlüssel. `P3_RUN_RECEIPT.json:new_fits,new_classifications` und `results/RUN_RESULT.json` melden jeweils 0. PA referenziert diese Prüfungen; es hat die rund 2 GB nicht erneut vollständig gehasht oder die Analyse neu gerechnet.

Vor Port-Reuse sind diese gebundenen Dateien erneut gegen den **neuen** Portvertrag zu prüfen. Erfolgreicher P3-Hashvergleich beweist keine fortdauernde Unveränderlichkeit und keine vollständige historische Rohdaten-/DB-Authentizität. Die großen Referenzen waren teilweise nur größen-/ankergebunden; die separate native Workflow-Provenienz bleibt laut P1/P3 zu revalidieren. Fehlende Belege zuerst suchen/prüfen; daraus folgt nicht automatisch ein gesamter Neulauf.

## Wann welche Neuberechnung erforderlich würde

| Gewünschte Änderung | Erforderlich / Entscheidung |
|---|---|
| Unveränderte Armprojektion + NC4_MIN3 + Berichte auf dem gebundenen Pool | Reuse, Tabellen-/Vertragsadapter und Regression; keine Suche, keine Fits. Standardweg für Phase B. |
| Neues Ausgabeformat, Hash-/Pfad-/Releaseversion | Neue Provenienz/Migrationsreceipt; alte Vertrags-IDs nicht relabeln. Semantische Übereinstimmung testen, keine automatische Klassifikation. |
| Neue Taxon-/Konflikt-/Hintergrundentscheidung mit vorhandenen Feldern | Suchantworten potenziell wiederverwendbar. Bei geänderten Features/Kandidaten neue vorab definierte Fits/Validierung; bei neuem post-model-Veto mindestens neues Konzept/Lock/Validierung. In PA keine Ersatzregel wählen. |
| Auswahl eines anderen bereits vorhandenen Cutoffs ≥100/150/300/500 | Vorhandene passende Features/Fits/OOF wiederverwenden, P3/S15-Receipts neu binden. Wissenschaftlich sekundär; kein neuer primärer Siegercutoff. |
| Strengerer Subset innerhalb klassifizierter IDs ohne vorhandenen Fit | Evidenz nach IDs untersetzen, neu aggregieren und armweise neu validieren. Keine Klassifikation allein wegen Subset. |
| Alte v3.5-Kombination/alle ML-Merkmale exakt ausführen | Aus zehn BLAST-Spalten nicht rekonstruierbar; Titel, `mismatch`, `qcovs` usw. fehlen. Mindestens ergänzende BLAST-Suche mit eingefrorenem Format für Positive **und** c0. Dieser Weg wird fachlich nicht gewählt. |
| Anderer Kraken-Index oder andere Suchparameter | Betroffenen Krakenarm neu rechnen; unveränderte andere Arme/Upstreamstufen nach Vertrag wiederverwendbar. |
| Andere BLAST-DB, andere Suchaufgabe, mehr/andere Hits oder bisher unberichtete gleichwertige Targets | Betroffenen BLAST-Arm auf demselben Pool neu suchen. Gespeicherte fünf Targets erlauben keinen Exhaustivitätsanspruch. Host/Kraken müssen deswegen nicht wiederholt werden. |
| Anderer Host/QC/gelockerter Vorfilter, der fehlende Reads zulässt | Ab erster geänderter Stufe neu rechnen; neue IDs klassifizieren, Features/Modelle/Comparators konsistent validieren. Bestehende Suchantworten allein reichen nicht. |
| Neues Basecalling/neue Kohorte/neue Rohdaten | Neue Eingangsakquisition und eigener fairer Vergleich. Keine unabhängige Bestätigung durch erneutes Rechnen derselben Donoren. |
| Faire gemeinsame Inputs mit anderer Länge/QC | Vorhandene EPI2ME-≥200-Referenz bleibt nur Referenz. Für eine Behauptung identischer neuer Inputs entsprechende Comparatorberechnung separat erforderlich; Umfang/Laufzeit derzeit UNKLAR. |

## Aufwand und Laufzeit

Alle folgenden Planungsfenster sind **Schätzungen nach fertiger Implementierung**, keine PA-Messung und keine Startfreigabe. Datenmenge/Hardware, Cache, Filesystem und Parallelbetrieb beeinflussen die Zeiten. Historische Akquisitionsanker gelten für damalige bis zu 16 Toolthreads; **nicht** auf die aktuelle ≤4-Thread-/RAM-Grenze übertragbar.

| Weg | Gespeicherter Messanker | Planung |
|---|---|---|
| Unveränderte P3-Tabellenrechnung mit Gates | `P3/results/RUN_RESULT.json`: 115,04 s, max RSS 2.629.396 KiB ≈2,508 GiB; `INPUT_AND_FOLD_GATES.json`: 53,55 s Präflight | Reiner Port-Replay grob 5–30 min inklusive Import/Export und Prüfung, bei gleichem Bestand; konservativ 0,5–3 h für vollständige neue Reuse-Integration/Reports, in Einheiten <30 min. P3 war schneller als P2s Planungsfenster. |
| Neue Features und vorab festgelegte Refits, falls Semantik geändert würde | P1: Ledgeraufbau ca. 20,6 min; abgeschlossene Primäranalyse 111 Fits ca. 14 min 45 s | Grob 0,5–3 h nach Implementierung, Konvergenz/Formelumfang können deutlich abweichen; separater Auftrag/Lock erforderlich. Für unverändertes NC4 nicht nötig. |
| Nur c0 neu klassifizieren | P1: historische `sample_total`-Summe 2.045 s ≈34 min, BLAST darin 716 s | Historisch 0,5–1,5 h Größenordnung; **nicht erforderlich** und unter aktueller Ressourcenhülle nicht zugesagt. |
| Ergänzender BLAST für 48 Libraries, gleiche DB/Suche | P1 `P1_OUTPUT_AUDIT.json:timing_stages`: 178.418 s ≈49,6 h BLAST | Grob 2–3 Tage unter historischen Bedingungen; derzeit kein Bedarf und keine Erlaubnis. |
| Vollständige 48er-TDPCS-Akquisition | P1: `sample_total` 198.742 s ≈55,2 h, davon Prepare ca. 4,8 h und BLAST ca. 49,6 h; erfolgreiche Libraries, keine Warte-/Abbruchzeiten | Historisch grob 2–4 Tage plus Auswertung. Unter ≤4 Threads/<16 GB oder neuen DB-/Readpools **UNKLAR**, kein startfähiger Ressourcenplan. |
| Neuer EPI2ME-Lauf | Nicht Bestandteil obiger TDPCS-Anker | Gesondert planen und messen; hier keine belastbare Gesamtschätzung. |

Softwareentwicklung/Review/Fehlerbehebung ist in diesen Rechenzeiten nicht enthalten. Phasen-B-Entwicklungsplanung: grob 5–10 fokussierte Arbeitstage für Port, Migration, synthetische E2E-Tests und Reuse-Regression; unsicher wegen historischer Importketten und Output-Validatoren. Eine neue wissenschaftliche Kontrollregel oder unabhängige Kohorte hat ohne Protokoll keinen seriös begrenzbaren Zeitbedarf.

**Folge:** Kein pauschaler neuer großer Run. Zuerst portable Implementierung, synthetische Abnahme, erneute gebundene Reuse-Prüfung. Das wissenschaftliche Hindernis ist der gemessene Recallverlust und der unbelegte EPI2ME-Vorteil, kein Mangel an c0-Klassifikationen. [GAP_PLAN.md](GAP_PLAN.md) trennt deshalb technische Fertigstellung, Reuse-Abnahme und wissenschaftliche Freigabe.
