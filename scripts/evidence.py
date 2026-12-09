"""Lossless eligible-read ledger. Canonical species require taxids, never title words."""
import csv
import math
from collections import Counter
from kraken_selection import Taxonomy, parse_kraken_records, read_fasta

SCHEMA = "tdpcs-evidence-3"
LEGACY_SCHEMA = "tdpcs-evidence-2"
FIELDS = ["schema", "read_id", "read_length", "kraken_status", "kraken_assigned_taxid", "kraken_species_taxid",
    "kraken_species_name", "kraken_resolution", "blast_queried", "blast_search_status", "blast_raw_taxids",
    "blast_species_taxid", "blast_species_name", "blast_resolution", "blast_bitscore", "blast_evalue",
    "blast_pident", "blast_aln_fraction", "blast_hit_count", "evidence_state"]
FLOAT_FIELDS = ["blast_bitscore", "blast_evalue", "blast_pident", "blast_aln_fraction"]


def parse_blast(path, sequences, queried, taxonomy):
    hits = {}
    with open(path) as handle:
        for row in csv.reader(handle, delimiter="\t"):
            if len(row) != 10: raise ValueError("BLAST revision schema requires 10 fields incl. staxids/sscinames")
            read_id, taxids, names, acc, bits, ev, length, ident, qlen, coverage = row
            if read_id not in sequences or not queried.get(read_id): raise ValueError("BLAST hit for unqueried/unknown read")
            taxids = taxids.split(";")
            if not all(t.isdigit() for t in taxids): raise ValueError("Invalid BLAST staxids")
            bits, ev, length, ident, qlen, coverage = map(float, [bits, ev, length, ident, qlen, coverage])
            if not all(math.isfinite(x) for x in (bits, ev, length, ident, qlen, coverage)):
                raise ValueError("Nonfinite BLAST measurement")
            # BLAST length counts alignment columns, including query gaps; it may
            # exceed qlen. qcovhsp, not length/qlen, measures query coverage.
            if bits < 0 or ev < 0 or length < 1 or not length.is_integer() or qlen != len(sequences[read_id]) or not 0 <= ident <= 100 or not 0 <= coverage <= 100:
                raise ValueError("Invalid BLAST measurement")
            hits.setdefault(read_id, []).append(dict(taxids=taxids, names=names, acc=acc, bits=bits, ev=ev,
                length=length, ident=ident, qlen=qlen, coverage=coverage))
    result = {}
    for read_id, rows in hits.items():
        rows.sort(key=lambda r: (-r["bits"], r["ev"], r["acc"], ";".join(r["taxids"])))
        best = rows[0]
        tied = [r for r in rows if (r["bits"], r["ev"]) == (best["bits"], best["ev"])]
        raw_taxids = sorted({t for r in tied for t in r["taxids"]})
        mapped = [taxonomy.reference_species(t) for t in raw_taxids]
        statuses = sorted({taxonomy.mapping_status(t) for t in raw_taxids}) if taxonomy.resolution["policy"] == "unresolved-v1" else []
        unresolved = [t for t in raw_taxids if t not in taxonomy.reference_nodes and t != "0"]
        unique = {taxid for taxid, _ in mapped}
        taxid, name = mapped[0] if len(unique) == 1 and None not in unique else (None, None)
        result[read_id] = {"blast_raw_taxids": ";".join(raw_taxids), "blast_species_taxid": taxid,
            "blast_species_name": name, "blast_resolution": "species" if taxid else "ambiguous_or_unresolved",
            "blast_taxonomy_status": ";".join(statuses) or ("species" if taxid else "ambiguous_or_unresolved"),
            "blast_unresolved_taxids": ";".join(unresolved),
            "blast_bitscore": best["bits"], "blast_evalue": best["ev"], "blast_pident": best["ident"],
            "blast_aln_fraction": best["coverage"] / 100, "blast_hit_count": len(rows)}
    return result


def build_ledger(fasta, kraken_output, kraken_report, blast_output, query_ids, arm, taxonomy_csv=None, resolution=None):
    if arm not in ("tdpcs", "kraken", "blast"): raise ValueError("Unknown evidence arm")
    if arm != "kraken" and not taxonomy_csv:
        raise ValueError("BLAST-containing arms require an independent frozen taxonomy CSV")
    sequences = read_fasta(fasta)
    kraken = parse_kraken_records(kraken_output)
    if arm != "blast" and set(kraken) != set(sequences): raise ValueError("Kraken/eligible IDs differ")
    if any(row["read_length"] != len(sequences.get(read_id, "")) for read_id, row in kraken.items()):
        raise ValueError("Kraken/FASTA lengths differ")
    if arm == "blast" and kraken: raise ValueError("BLAST-only arm cannot use Kraken evidence")
    taxonomy = Taxonomy(kraken_report, taxonomy_csv, resolution)
    with open(query_ids) as handle:
        reader = csv.DictReader(handle)
        if not {"read_id", "blast_queried", "selection_reason"} <= set(reader.fieldnames or []):
            raise ValueError("Missing BLAST search ledger fields")
        queries = {}
        for row in reader:
            if row["read_id"] in queries or row["blast_queried"] not in ("0", "1"):
                raise ValueError("Invalid/duplicate BLAST search ledger row")
            queries[row["read_id"]] = int(row["blast_queried"])
    if set(queries) != set(sequences): raise ValueError("Query/eligible ID sets differ")
    if arm == "kraken" and any(queries.values()): raise ValueError("Kraken-only arm cannot query BLAST")
    blast = parse_blast(blast_output, sequences, queries, taxonomy)
    ledger = []
    for read_id, seq in sequences.items():
        row = dict.fromkeys(FIELDS)
        row.update(schema=SCHEMA, read_id=read_id, read_length=len(seq), blast_queried=queries[read_id], blast_hit_count=0)
        k = kraken.get(read_id)
        row.update(kraken_status=k["status"] if k else "disabled", kraken_assigned_taxid=k["assigned_taxid"] if k else None)
        kt, kn = taxonomy.species(k["assigned_taxid"]) if k and k["status"] == "C" else (None, None)
        row["kraken_taxonomy_status"] = taxonomy.mapping_status(k["assigned_taxid"]) if k and k["status"] == "C" and taxonomy.resolution["policy"] == "unresolved-v1" else ("species" if kt else ("higher_or_unresolved" if k and k["status"] == "C" else ("unclassified" if k else "disabled")))
        row.update(kraken_species_taxid=kt, kraken_species_name=kn,
            kraken_resolution="species" if kt else ("higher_or_unresolved" if k and k["status"] == "C" else ("unclassified" if k else "disabled")))
        status = "disabled" if arm == "kraken" else ("not_queried" if not queries[read_id] else ("hit" if read_id in blast else "no_hit"))
        row.update(blast_search_status=status, blast_resolution=status, blast_taxonomy_status=status, blast_unresolved_taxids="")
        row.update(blast.get(read_id, {}))
        for arm_name in ("kraken", "blast"):
            state = row[arm_name + "_taxonomy_status"]
            if "unresolved_deleted" in state: row[arm_name + "_resolution"] = "unresolved_deleted"
            elif "unresolved_missing" in state: row[arm_name + "_resolution"] = "unresolved_missing"
        bt = row["blast_species_taxid"]
        row["evidence_state"] = ("both_agree" if kt == bt else "both_disagree") if kt and bt else (
            "kraken_only" if kt else ("blast_only" if bt else "neither"))
        ledger.append(row)
    validate_ledger(ledger)
    return ledger


def validate_ledger(rows):
    seen = set()
    for row in rows:
        if set(FIELDS) - row.keys() or row["schema"] not in (SCHEMA, LEGACY_SCHEMA): raise ValueError("Invalid evidence schema")
        if not row["read_id"] or row["read_id"] in seen: raise ValueError("Duplicate/empty ledger ID")
        seen.add(row["read_id"])
        if row["evidence_state"] not in ("both_agree", "both_disagree", "kraken_only", "blast_only", "neither"):
            raise ValueError("Invalid evidence state")
        if row["read_length"] < 1 or row["blast_queried"] not in (0, 1) or row["blast_hit_count"] < 0:
            raise ValueError("Invalid ledger lengths/search flag/count")
        if row["kraken_status"] not in ("C", "U", "disabled"): raise ValueError("Invalid Kraken status")
        kt, bt = row["kraken_species_taxid"], row["blast_species_taxid"]
        expected = ("both_agree" if kt == bt else "both_disagree") if kt and bt else (
            "kraken_only" if kt else ("blast_only" if bt else "neither"))
        if expected != row["evidence_state"]: raise ValueError("Evidence state contradicts canonical assignments")
        if kt and row["kraken_status"] != "C": raise ValueError("Kraken species without classified status")
        status = row["blast_search_status"]
        if status not in ("disabled", "not_queried", "no_hit", "hit"): raise ValueError("Invalid search state")
        if row["blast_queried"] != int(status in ("no_hit", "hit")): raise ValueError("Contradictory search flag")
        if (row["blast_hit_count"] > 0) != (status == "hit") or (bt and status != "hit"):
            raise ValueError("Contradictory BLAST evidence")


def write_ledger(path, rows):
    from guard_v4 import check_write
    check_write(path)

    validate_ledger(rows)
    extras = sorted(set().union(*(set(row) for row in rows)) - set(FIELDS)) if rows else []
    with open(path, "w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS + extras)
        writer.writeheader(); writer.writerows(rows)


def read_ledger(path):
    with open(path) as handle:
        reader = csv.DictReader(handle)
        if set(FIELDS) - set(reader.fieldnames or []): raise ValueError("Invalid evidence header")
        rows = list(reader)
    for row in rows:
        for key in FIELDS:
            if row[key] == "": row[key] = None
        for key in FLOAT_FIELDS:
            if row[key] is not None:
                row[key] = float(row[key])
                if not math.isfinite(row[key]): raise ValueError("Nonfinite optional feature")
        for key in ("read_length", "blast_queried", "blast_hit_count"): row[key] = int(row[key])
    validate_ledger(rows)
    return rows


def descriptive_controls(control_rows, sample_rows, control_denominator, sample_denominator):
    if control_denominator < len(control_rows) or sample_denominator < len(sample_rows):
        raise ValueError("Denominator cannot be smaller than eligible read ledger")
    def counts(rows):
        out = Counter()
        for row in rows:
            for taxid in {row["kraken_species_taxid"], row["blast_species_taxid"]} - {None}: out[taxid] += 1
        return out
    cc, ss = counts(control_rows), counts(sample_rows)
    return [dict(taxid=t, control_count=cc[t], sample_count=ss[t], control_denominator=control_denominator,
        sample_denominator=sample_denominator, control_per_million=cc[t] / control_denominator * 1e6 if control_denominator else None,
        sample_per_million=ss[t] / sample_denominator * 1e6 if sample_denominator else None)
        for t in sorted(set(cc) | set(ss))]
