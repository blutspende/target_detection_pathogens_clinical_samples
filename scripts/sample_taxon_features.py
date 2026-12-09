"""Sample-taxon evidence summaries, with a unique-read abundance denominator."""
import csv
import math
from evidence import validate_ledger
from contracts_v4 import validate_metadata

FIELDS = ["schema", "unit", "library_id", "checkpoint", "group_id", "file_id", "is_control", "taxid", "taxon_name",
    "arm", "evidence_contract", "count_1", "count_2", "combined_count", "union_count", "concordant_count",
    "richness_count", "eligible_reads", "denominator", "abundance_fraction", "abundance_percent",
    "log1p_kraken_per_million", "log1p_blast_per_million", "concordant_fraction"]


def build_features(ledger, metadata, arm, denominator, evidence_contract="UNVERIFIED"):
    validate_ledger(ledger); validate_metadata(metadata)
    if arm not in ("tdpcs", "kraken", "blast"): raise ValueError("Unknown arm")
    if type(denominator) is not int or denominator < len(ledger): raise ValueError("Invalid common read denominator")
    taxa = {}
    for row in ledger:
        kt = row["kraken_species_taxid"] if arm != "blast" else None
        bt = row["blast_species_taxid"] if arm != "kraken" else None
        for taxid in {kt, bt} - {None}:
            name = row["kraken_species_name"] if taxid == kt else row["blast_species_name"]
            entry = taxa.setdefault(taxid, dict(name=name, k=set(), b=set(), union=set(), agreement=set()))
            if entry["name"] and name and entry["name"] != name: raise ValueError("Conflicting canonical taxon names")
            if taxid == kt: entry["k"].add(row["read_id"])
            if taxid == bt: entry["b"].add(row["read_id"])
            entry["union"].add(row["read_id"])
            if kt == bt: entry["agreement"].add(row["read_id"])
    result = []
    for taxid in sorted(taxa):
        t = taxa[taxid]; k, b, union, agree = (len(t[key]) for key in ("k", "b", "union", "agreement"))
        result.append(dict(schema="tdpcs-features-1", unit="sample_taxon", **metadata, taxid=taxid, taxon_name=t["name"],
            arm=arm, evidence_contract=evidence_contract, count_1=k, count_2=b, combined_count=k + b,
            union_count=union, concordant_count=agree, richness_count=len(taxa), eligible_reads=len(ledger),
            denominator=denominator, abundance_fraction=union / denominator, abundance_percent=100 * union / denominator,
            log1p_kraken_per_million=math.log1p(k / denominator * 1e6),
            log1p_blast_per_million=math.log1p(b / denominator * 1e6), concordant_fraction=agree / union))
    return result


def write_features(path, rows):
    from guard_v4 import check_write
    check_write(path)

    with open(path, "w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader(); writer.writerows(rows)
