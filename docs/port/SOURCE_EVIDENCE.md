# PORT-PA: nummerierte Belegauszüge

Exakte Quellstände wie PORT_COMPARISON.md. Diese Auswahl ergänzt die vollständigen Inventare und SOURCE_MANIFEST.json; sie ist keine Neuberechnung oder vollständige Codeprüfung. Nummern im Block sind Originalzeilen; nachgestellte Leerzeichen der Darstellung sind entfernt, die Quellhashes beziehen sich auf die unveränderten Originalbytes.

## E01: publ_pipeline_v4x_port_wt@fbf2edbdf6b1f7b0c7a8d1f4279fb72193aaf2d5:shell/run_tdcs_dev.sh

SHA256 `6a261777fc99fa06efb279fb5b5bccab98acffb1a5befaab9a8bb365e8cc0683`.

```text
4: VERSION="3.5_minor_chocolate_marshmallow"
1087: # Process adaptive negative control if provided
1088: if [ -n "$NEGSAMPLE" ]; then
1089: 	echo "$(datetime.task) Verarbeite Adaptive Negative Control" | tee -a "$G_LOG_FILE"
1090: 	adaptive_negative_control "$NEGSAMPLE"
1091: 	if [ $? -ne 0 ]; then
1092: 		echo "$(datetime.warning) Fehler bei Negative Control Verarbeitung, fahre mit Hauptpipeline fort" | tee -a "$G_LOG_FILE"
1093: 	fi
1094: else
1095: 	echo "$(datetime.skip) Keine Negative Control angegeben, überspringe" | tee -a "$G_LOG_FILE"
1096: fi
1127: 	# Calculate expected noise if negative control was provided
1128: 	if [ -n "$NEGSAMPLE" ]; then
1129: 		echo "$(datetime.task) Berechne Expected Noise aus Negative Control" | tee -a "$G_LOG_FILE"
1130: 		expected_noise_calculation
1131: 		if [ $? -ne 0 ]; then
1132: 			echo "$(datetime.warning) Fehler bei Expected Noise Berechnung" | tee -a "$G_LOG_FILE"
1133: 		fi
1134: 	else
1135: 		echo "$(datetime.skip) Keine Negative Control vorhanden, überspringe Expected Noise Berechnung" | tee -a "$G_LOG_FILE"
```

## E02: publ_pipeline_v4x_port_wt@fbf2edbdf6b1f7b0c7a8d1f4279fb72193aaf2d5:R/calculate_expected_noise.R

SHA256 `e5f9d78b44624ce48d4c288d2e30cdccb6acf6d740c9c016469703c57efa59ef`.

```text
91: # Count occurrences of each taxon in negative control
92: negative_taxa_counts <- negative_data %>%
93:   filter(!is.na(final_taxon_name)) %>%
94:   count(final_taxon_name, name = "negative_count") %>%
95:   arrange(desc(negative_count))
96:
97: # Count occurrences of each taxon in normal sample
98: normal_taxa_counts <- normal_data %>%
99:   filter(!is.na(final_taxon_name)) %>%
100:   count(final_taxon_name, name = "normal_count") %>%
101:   arrange(desc(normal_count))
102:
103: # Combine taxa counts
104: taxa_comparison <- full_join(
105:   negative_taxa_counts,
106:   normal_taxa_counts,
107:   by = "final_taxon_name"
108: ) %>%
109:   replace_na(list(negative_count = 0, normal_count = 0)) %>%
110:   mutate(
111:     total_count = negative_count + normal_count,
112:     noise_rate = if_else(total_count > 0, negative_count / total_count, 0),
113:     expected_noise_pct = noise_rate * 100,
114:     found_in = case_when(
115:       negative_count > 0 & normal_count > 0 ~ "both",
116:       negative_count > 0 ~ "negative_only",
117:       normal_count > 0 ~ "normal_only",
118:       TRUE ~ "none"
119:     )
120:   ) %>%
121:   arrange(desc(total_count))
122:
123: # Write taxa comparison
124: write_csv(taxa_comparison, noise_by_taxa)
```

## E03: publ_pipeline_v4x_port_wt@fbf2edbdf6b1f7b0c7a8d1f4279fb72193aaf2d5:R/results_summary.R

SHA256 `5a78d496e9b596506ee366c418bd9c2307548ed1cf0bfdfff2b882499ec2cb81`.

```text
112:   # Join with noise data
113:   glmm_data <- glmm_data %>%
114:     left_join(
115:       noise_data %>% select(final_taxon_name, noise_rate_taxa = noise_rate,
116:                            negative_count, normal_count, found_in),
117:       by = "final_taxon_name"
118:     ) %>%
119:     mutate(
120:       noise_rate = coalesce(noise_rate_taxa, 0),  # Use 0 if not found in noise data
121:       noise_pass = noise_rate < 0.25,
122:       filter_reason = case_when(
123:         filter_reason != "pending" ~ filter_reason,
124:         noise_rate >= 0.25 ~ "high_noise",
125:         TRUE ~ "passed"
126:       )
127:     )
128:
129:   n_low_noise <- sum(glmm_data$noise_pass & glmm_data$glmm_pass)
130:   cat("Low noise (noise_rate < 0.25):", n_low_noise, "/", n_glmm_trusted,
131:       sprintf("(%.1f%% of trusted)\n", 100 * n_low_noise / n_glmm_trusted))
132: } else {
133:   # No noise data available, all trusted results pass
134:   glmm_data <- glmm_data %>%
135:     mutate(
136:       filter_reason = if_else(filter_reason == "pending", "passed", filter_reason)
137:     )
```

## E04: publ_pipeline_v3.1_TDPCS_revision@48f0b61e2367723ce16b67a1298d2fdde6cd21af:scripts/sample_taxon_features.py

SHA256 `f6a07ecf0745885e7a45717cfe8560fc0b40ee860708f22c878b27d916cd4752`.

```text
13: def build_features(ledger, metadata, arm, denominator, evidence_contract="UNVERIFIED"):
14:     validate_ledger(ledger); validate_metadata(metadata)
15:     if arm not in ("dual", "kraken", "blast"): raise ValueError("Unknown arm")
16:     if type(denominator) is not int or denominator < len(ledger): raise ValueError("Invalid common read denominator")
17:     taxa = {}
18:     for row in ledger:
19:         kt = row["kraken_species_taxid"] if arm != "blast" else None
20:         bt = row["blast_species_taxid"] if arm != "kraken" else None
21:         for taxid in {kt, bt} - {None}:
22:             name = row["kraken_species_name"] if taxid == kt else row["blast_species_name"]
23:             entry = taxa.setdefault(taxid, dict(name=name, k=set(), b=set(), union=set(), agreement=set()))
24:             if entry["name"] and name and entry["name"] != name: raise ValueError("Conflicting canonical taxon names")
25:             if taxid == kt: entry["k"].add(row["read_id"])
26:             if taxid == bt: entry["b"].add(row["read_id"])
27:             entry["union"].add(row["read_id"])
28:             if kt == bt: entry["agreement"].add(row["read_id"])
29:     result = []
30:     for taxid in sorted(taxa):
31:         t = taxa[taxid]; k, b, union, agree = (len(t[key]) for key in ("k", "b", "union", "agreement"))
32:         result.append(dict(schema="tdpcs-features-1", unit="sample_taxon", **metadata, taxid=taxid, taxon_name=t["name"],
33:             arm=arm, evidence_contract=evidence_contract, count_1=k, count_2=b, combined_count=k + b,
34:             union_count=union, concordant_count=agree, richness_count=len(taxa), eligible_reads=len(ledger),
35:             denominator=denominator, abundance_fraction=union / denominator, abundance_percent=100 * union / denominator,
36:             log1p_kraken_per_million=math.log1p(k / denominator * 1e6),
37:             log1p_blast_per_million=math.log1p(b / denominator * 1e6), concordant_fraction=agree / union))
```

## E05: publ_pipeline_v3.1_TDPCS_revision@48f0b61e2367723ce16b67a1298d2fdde6cd21af:scripts/evidence.py

SHA256 `d4751262c7ecd19de06e0fa7c913515e27fd77791fff289e3b9e83404a8bbe8e`.

```text
16: def parse_blast(path, sequences, queried, taxonomy):
17:     hits = {}
18:     with open(path) as handle:
19:         for row in csv.reader(handle, delimiter="\t"):
20:             if len(row) != 10: raise ValueError("BLAST revision schema requires 10 fields incl. staxids/sscinames")
21:             read_id, taxids, names, acc, bits, ev, length, ident, qlen, coverage = row
22:             if read_id not in sequences or not queried.get(read_id): raise ValueError("BLAST hit for unqueried/unknown read")
23:             taxids = taxids.split(";")
24:             if not all(t.isdigit() for t in taxids): raise ValueError("Invalid BLAST staxids")
25:             bits, ev, length, ident, qlen, coverage = map(float, [bits, ev, length, ident, qlen, coverage])
26:             if not all(math.isfinite(x) for x in (bits, ev, length, ident, qlen, coverage)):
27:                 raise ValueError("Nonfinite BLAST measurement")
28:             # BLAST length counts alignment columns, including query gaps; it may
29:             # exceed qlen. qcovhsp, not length/qlen, measures query coverage.
30:             if bits < 0 or ev < 0 or length < 1 or not length.is_integer() or qlen != len(sequences[read_id]) or not 0 <= ident <= 100 or not 0 <= coverage <= 100:
31:                 raise ValueError("Invalid BLAST measurement")
32:             hits.setdefault(read_id, []).append(dict(taxids=taxids, names=names, acc=acc, bits=bits, ev=ev,
33:                 length=length, ident=ident, qlen=qlen, coverage=coverage))
34:     result = {}
35:     for read_id, rows in hits.items():
36:         rows.sort(key=lambda r: (-r["bits"], r["ev"], r["acc"], ";".join(r["taxids"])))
37:         best = rows[0]
38:         tied = [r for r in rows if (r["bits"], r["ev"]) == (best["bits"], best["ev"])]
39:         raw_taxids = sorted({t for r in tied for t in r["taxids"]})
40:         mapped = [taxonomy.reference_species(t) for t in raw_taxids]
41:         statuses = sorted({taxonomy.mapping_status(t) for t in raw_taxids}) if taxonomy.resolution["policy"] == "unresolved-v1" else []
42:         unresolved = [t for t in raw_taxids if t not in taxonomy.reference_nodes and t != "0"]
43:         unique = {taxid for taxid, _ in mapped}
44:         taxid, name = mapped[0] if len(unique) == 1 and None not in unique else (None, None)
45:         result[read_id] = {"blast_raw_taxids": ";".join(raw_taxids), "blast_species_taxid": taxid,
46:             "blast_species_name": name, "blast_resolution": "species" if taxid else "ambiguous_or_unresolved",
47:             "blast_taxonomy_status": ";".join(statuses) or ("species" if taxid else "ambiguous_or_unresolved"),
48:             "blast_unresolved_taxids": ";".join(unresolved),
49:             "blast_bitscore": best["bits"], "blast_evalue": best["ev"], "blast_pident": best["ident"],
50:             "blast_aln_fraction": best["coverage"] / 100, "blast_hit_count": len(rows)}
51:     return result
78:     for read_id, seq in sequences.items():
79:         row = dict.fromkeys(FIELDS)
80:         row.update(schema=SCHEMA, read_id=read_id, read_length=len(seq), blast_queried=queries[read_id], blast_hit_count=0)
81:         k = kraken.get(read_id)
82:         row.update(kraken_status=k["status"] if k else "disabled", kraken_assigned_taxid=k["assigned_taxid"] if k else None)
83:         kt, kn = taxonomy.species(k["assigned_taxid"]) if k and k["status"] == "C" else (None, None)
84:         row["kraken_taxonomy_status"] = taxonomy.mapping_status(k["assigned_taxid"]) if k and k["status"] == "C" and taxonomy.resolution["policy"] == "unresolved-v1" else ("species" if kt else ("higher_or_unresolved" if k and k["status"] == "C" else ("unclassified" if k else "disabled")))
85:         row.update(kraken_species_taxid=kt, kraken_species_name=kn,
86:             kraken_resolution="species" if kt else ("higher_or_unresolved" if k and k["status"] == "C" else ("unclassified" if k else "disabled")))
87:         status = "disabled" if arm == "kraken" else ("not_queried" if not queries[read_id] else ("hit" if read_id in blast else "no_hit"))
88:         row.update(blast_search_status=status, blast_resolution=status, blast_taxonomy_status=status, blast_unresolved_taxids="")
89:         row.update(blast.get(read_id, {}))
90:         for arm_name in ("kraken", "blast"):
91:             state = row[arm_name + "_taxonomy_status"]
92:             if "unresolved_deleted" in state: row[arm_name + "_resolution"] = "unresolved_deleted"
93:             elif "unresolved_missing" in state: row[arm_name + "_resolution"] = "unresolved_missing"
94:         bt = row["blast_species_taxid"]
95:         row["evidence_state"] = ("both_agree" if kt == bt else "both_disagree") if kt and bt else (
96:             "kraken_only" if kt else ("blast_only" if bt else "neither"))
97:         ledger.append(row)
98:     validate_ledger(ledger)
99:     return ledger
```

## E06: publ_pipeline_v3.1_TDPCS_revision@48f0b61e2367723ce16b67a1298d2fdde6cd21af:scripts/tdpcs_revision.py

SHA256 `6c7aeff0901c2f6ae491dccbc53511930071d048c9f22bf52df286574870cec4`.

```text
69: def validate_output(path):
70:     p = Path(path).resolve()
71:     permitted = (ROOT, PROJECT / "revision")
72:     if not any(parent in p.parents for parent in permitted):
73:         fail("Output must be a new subdirectory inside the revision copy or revision/")
74:     protected = [ROOT / x for x in (".git", "R", "shell", "scripts", "config", "tests")]
75:     protected += [PROJECT / "revision" / x for x in ("audit", "manifests", "decisions", "patches", "logs")]
76:     if any(p == q or q in p.parents for q in protected):
77:         fail("Output overlaps source, tests, metadata or documentary evidence")
78:     if p.exists():
79:         fail("Existing output rejected: resume is not validated")
389:         final_status = "evidence_complete"
390:         if conf["analysis_mode"] == "predict":
391:             run_command([conf["tools"]["Rscript"], "--vanilla", ROOT / "R/run_glmm.R", outdir / "features.csv",
392:                 conf["model"], outdir / "predictions.csv"], outdir, "predict")
393:             final_status = "prediction_complete"
394:         atomic_json(outdir / "status.json", {"status": final_status, "eligible_reads": len(ledger),
395:             "candidate_taxa": len(features), "noise_filter": "disabled_unvalidated",
396:             "controls_status": "pending" if conf["controls"] else "not_configured"})
416:         # No implicit control pooling; every supplied control gets the same worker/settings.
417:         execute_sample(conf)
418:         for index, control in enumerate(conf["controls"]):
419:             cc = copy.deepcopy(conf); cc.update(control); cc["controls"] = []
420:             cc["output"] = str(Path(conf["output"]) / ("control_" + str(index + 1)))
421:             try: execute_sample(cc)
422:             except Exception:
423:                 atomic_json(Path(conf["output"]) / "status.json", {"status": "failed", "error": "paired control failed"})
424:                 raise
425:         if conf["controls"]:
426:             status_path = Path(conf["output"]) / "status.json"
427:             status = json.loads(status_path.read_text())
428:             status.update(controls_status="complete", controls_completed=len(conf["controls"]))
429:             atomic_json(status_path, status)
```

## E07: publ_pipeline_v3.1_TDPCS_revision@48f0b61e2367723ce16b67a1298d2fdde6cd21af:scripts/heavy_job.py

SHA256 `7b42f08c5cfc58315f7f2243c0943247064cac7a6913b31b40c0e4734c17404a`.

```text
16: VERSION='tdpcs-heavy-admission-3-s07l'
17: GIB=1024**3
18: POLICY=dict(version=VERSION,max_threads=16,min_nice=10,blast_reserve_gib=320,
19:             epi2me_reserve_gib=64,system_margin_gib=16,locking='nonblocking flock global then canonical DB; inherited fds',
20:             scope='cooperating host processes sharing project revision/locks; entire EPI2ME workflow',
21:             memory_rule='min(host MemAvailable, each finite ancestor max-current+conservative clean unmapped inactive_file); no dirty/shmem/mapped/active-file credit; missing stats=zero credit')
22: LOCK_ROOT=Path(__file__).absolute().parents[2]/'revision/locks'
74: def epi2me_api(plan):
75:     schema=json.loads(safe_path(plan).read_text()).get('payload',{}).get('schema')
76:     if schema=='tdpcs-epi2me-supervised-plan-6-s07e':
77:         import epi2me_supervised_v6 as api
78:     elif schema=='tdpcs-epi2me-supervised-plan-5-s07d':
79:         import epi2me_supervised_v5 as api
80:     elif schema=='tdpcs-epi2me-supervised-plan-4-s07c':
81:         # Historical synthetic fixtures only: real PLAN_v4 fails its bound
82:         # producer hashes after this explicit successor, preventing reuse.
83:         import epi2me_supervised_v4 as api
84:     else:raise ValueError('Unsupported pinned EPI2ME plan schema')
85:     return api
191: def active_jobs():
192:     # Central process gate also covers non-cooperating, already-running tools.
193:     from epi2me_supervised import active_jobs as scan
194:     return scan()
```

## E08: revision/port/P3/P3_RESULTS.md

SHA256 `28acecaed56d636b584bb5c6d10956720f08bb766a841a127d55f3b24a2f70c4`.

```text
1: # PORT-P3 — gesperrte Negativkontrollanalyse, Versuch 2
2:
3: **Status: RESULTS_COMPLETE. NC4_MIN3 erfüllt in keinem Arm die gesperrten Vorteilskriterien gegenüber EPI2ME-common oder EPI2ME-native. Als fester allgemeiner Vetobaustein für Revision-v4.0 ist diese Regel fachlich nicht geeignet: der Hintergrundgewinn geht mit massivem Recallverlust bei c4/c5 einher.**
4:
5: ## Kerntabellen: unverändertes primäres ≥200-bp-Universum
6:
7: Alle Werte mit 95-%-Perzentil-CI; Recall und PPV in Prozent, Hintergrundachsen in Calls je Library. c4 und c5 sind Konzentrationen. Primärer Endpunkt: **Dual / NC4_MIN3 / ≥200 bp**; Kraken2 und BLASTn sowie alle Varianten/Längencutoffs bleiben getrennte Sekundärurteile.
8:
9: | Arm / Methode | Recall c4 % | Recall c5 % | Recall c4/c5 % | B0 | Boff | Boff45 | Bcohort | Kohorten-PPV % |
10: |---|---:|---:|---:|---:|---:|---:|---:|---:|
11: | kraken_NC4_MIN3_ge200 | 2.27 [0.00; 7.79] | 0.00 [0.00; 0.00] | 1.14 [0.00; 3.90] | 1.125 [0.167; 2.111] | 0.000 [0.000; 0.000] | 0.000 [0.000; 0.000] | 0.188 [0.028; 0.352] | 95.36 [91.70; 99.25] |
12: | blast_NC4_MIN3_ge200 | 3.41 [0.00; 11.69] | 0.00 [0.00; 0.00] | 1.70 [0.00; 5.84] | 1.125 [0.167; 2.111] | 0.000 [0.000; 0.000] | 0.000 [0.000; 0.000] | 0.188 [0.028; 0.352] | 95.57 [92.04; 99.30] |
13: | dual_NC4_MIN3_ge200 | 2.27 [0.00; 7.79] | 0.00 [0.00; 0.00] | 1.14 [0.00; 3.90] | 1.125 [0.167; 2.111] | 0.000 [0.000; 0.000] | 0.000 [0.000; 0.000] | 0.188 [0.028; 0.352] | 95.36 [91.67; 99.25] |
14: | kraken_UNFILTERED_ge200 | 42.05 [28.79; 51.24] | 39.77 [25.76; 50.00] | 40.91 [27.27; 49.09] | 5.125 [3.333; 6.400] | 0.300 [0.089; 0.500] | 0.625 [0.222; 1.000] | 1.104 [0.762; 1.450] | 84.59 [81.67; 87.78] |
15: | blast_UNFILTERED_ge200 | 47.73 [34.85; 56.57] | 46.59 [28.79; 59.50] | 47.16 [31.82; 56.36] | 5.375 [3.333; 7.000] | 0.325 [0.143; 0.500] | 0.688 [0.357; 1.000] | 1.167 [0.778; 1.567] | 84.78 [81.42; 88.26] |
16: | dual_UNFILTERED_ge200 | 43.18 [28.79; 53.64] | 42.05 [25.76; 53.64] | 42.61 [27.27; 51.82] | 5.250 [3.333; 6.700] | 0.275 [0.075; 0.489] | 0.562 [0.188; 0.938] | 1.104 [0.738; 1.483] | 84.73 [81.54; 88.00] |
17: | epi2me_common_train85 | 30.68 [19.70; 37.27] | 25.00 [12.12; 36.36] | 27.84 [16.67; 36.36] | 2.500 [1.833; 2.900] | 0.125 [0.022; 0.300] | 0.125 [0.000; 0.333] | 0.521 [0.381; 0.688] | 90.74 [87.22; 92.86] |
18: | epi2me_native_fixed0p5 | 82.95 [76.77; 89.90] | 77.27 [69.70; 82.73] | 80.11 [74.03; 85.91] | 10.250 [9.143; 11.286] | 0.975 [0.850; 1.150] | 1.812 [1.278; 2.429] | 2.521 [2.312; 2.714] | 75.80 [74.03; 77.06] |
19: | epi2me_native_train85 | 0.00 [0.00; 0.00] | 0.00 [0.00; 0.00] | 0.00 [0.00; 0.00] | 0.000 [0.000; 0.000] | 0.000 [0.000; 0.000] | 0.000 [0.000; 0.000] | 0.000 [0.000; 0.000] | NA |
20:
21: Quelle: `results/primary_frozen_ge200/METRICS_CI.tsv/json`, Schlüssel `(method,population,metric)` wie in den Tabellen. Hintergrund: B0=alle nominal-negativen Calls in c0, einschließlich Paneltaxa; Boff=Off-Panel in c1–c5; Boff45=Off-Panel in c4/c5; Bcohort=alle nominalen FP über die Kohorte. PPV ist ein Quotient donor-/librarygewichteter Counts, kein Mittel einzelner PPVs.
22:
23: **B0 und alle B0-Kontraste sind bedingt auf die fest beobachteten Kontrollen: donoridentische Kontrollen für Positive versus blockfremde Pools für c0. Gemeinsame Referenzen erzeugen zusätzliche Abhängigkeit; ihre Schätzunsicherheit wird nicht vollständig propagiert. Keine klinische Spezifität. S_POOL wird vollständig mitberichtet.**
24:
25: | Arm NC4_MIN3 | Referenz | ΔRecall c4/c5 Prozentpunkte | ΔRecall c4 Prozentpunkte | ΔRecall c5 Prozentpunkte | ΔB0 | ΔBoff | ΔBoff45 | ΔBcohort | ΔKohorten-PPV Prozentpunkte | Ankerurteil | Urteil inkl. Raster |
```

## E09: revision/port/P3/results/RUN_RESULT.json

SHA256 `24bbf01133f82cf1ef6ce29503f0703c4037880463221566c562e79e1024b9b9`.

```text
1: {
2:   "status": "RESULTS_COMPLETE",
3:   "finished_at": "2026-12-03T15:18:15.567221+00:00",
4:   "seconds": 115.03792327921838,
5:   "max_rss_kib": 2629396,
6:   "total_named_grid_rows": 15120,
7:   "full_grid_tests": 3780,
8:   "new_fits": 0,
9:   "new_classifications": 0,
10:   "external_data_paths_opened": [
11:     "/home/tdinse/publications_timo/publication1_tdpcs/revision/decisions/WP4_S07M/DESIGN_v6.csv",
12:     "/home/tdinse/publications_timo/publication1_tdpcs/revision/wp4/analysis_c01_s07s/cutoff_300/evaluation/COMMON_EVALUATION.tsv",
```

## E10: revision/port/P2/P2_NEGCTRL_CONCEPT.md

SHA256 `9bfa41c5c903745708c63a2fd005fb172ddb1c4baabef956607352b6f669aa08`.

```text
```
