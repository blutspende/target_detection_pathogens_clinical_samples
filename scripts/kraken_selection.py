"""Assigned-taxid selection; the Kraken k-mer evidence string never supplies rank."""
import csv
import re

RANKS = ["D", "P", "C", "O", "F", "G", "S"]


def read_fasta(path):
    records = {}
    current = None
    with open(path) as handle:
        for line in handle:
            line = line.strip()
            if not line: continue
            if line.startswith(">"):
                parts = line[1:].split()
                if not parts or parts[0] in records: raise ValueError("Missing/duplicate FASTA ID")
                current = parts[0]; records[current] = ""
            else:
                if current is None or any(c.isspace() for c in line): raise ValueError("Malformed FASTA")
                records[current] += line
    if any(not seq for seq in records.values()): raise ValueError("Empty FASTA sequence")
    return records


def parse_kraken_records(path):
    records = {}
    with open(path) as handle:
        for fields in csv.reader(handle, delimiter="\t"):
            if len(fields) != 5: raise ValueError("Kraken output requires exactly five columns")
            status, read_id, taxid, length, evidence = fields
            if status not in ("C", "U") or not read_id or not re.fullmatch(r"\d+", taxid):
                raise ValueError("Invalid Kraken status/read ID/assigned taxid")
            if not length.isdigit() or int(length) < 1: raise ValueError("Invalid Kraken read length")
            if (status == "U") != (taxid == "0"): raise ValueError("Kraken status/taxid contradiction")
            if read_id in records: raise ValueError("Duplicate Kraken read ID")
            records[read_id] = dict(status=status, assigned_taxid=taxid, read_length=int(length), kmer_evidence=evidence)
    return records


class Taxonomy:
    """Report ranks + optional frozen taxid,parent_taxid,rank,name[,merged_into] CSV.

    Without ancestry an unresolved assignment remains unresolved, never invented.
    """
    def __init__(self, report=None, taxonomy=None, resolution=None):
        self.resolution = resolution or {"policy": "strict", "deleted_file": None}
        if self.resolution["policy"] not in ("strict", "unresolved-v1"): raise ValueError("Unknown taxid policy")
        self.deleted = set()
        if self.resolution["policy"] == "unresolved-v1":
            if not taxonomy or not self.resolution.get("deleted_file"): raise ValueError("Unresolved policy requires frozen taxonomy and deletion set")
            with open(self.resolution["deleted_file"]) as handle:
                for line in handle:
                    taxid = line.split("|", 1)[0].strip()
                    if not taxid.isdigit() or taxid == "0" or taxid in self.deleted: raise ValueError("Invalid/duplicate deleted taxid")
                    self.deleted.add(taxid)
        self.nodes = {}
        self.reference_nodes = {}
        self.reference_supplied = taxonomy is not None
        if report:
            with open(report) as handle:
                for row in csv.reader(handle, delimiter="\t"):
                    if len(row) != 6: raise ValueError("Kraken report requires six columns")
                    taxid, rank, name = row[4].strip(), row[3].strip(), row[5].strip()
                    if taxid in self.nodes or not taxid.isdigit(): raise ValueError("Invalid/duplicate report taxid")
                    self.nodes[taxid] = dict(rank=rank, name=name, parent_taxid=None, merged_into=None)
        if taxonomy:
            seen = set()
            with open(taxonomy) as handle:
                reader = csv.DictReader(handle)
                if not {"taxid", "parent_taxid", "rank", "name"} <= set(reader.fieldnames or []):
                    raise ValueError("Taxonomy CSV requires taxid,parent_taxid,rank,name")
                for row in reader:
                    taxid = row["taxid"]
                    if not taxid.isdigit() or taxid in seen: raise ValueError("Invalid/duplicate taxonomy taxid")
                    seen.add(taxid)
                    rank = row.get("rank") or None
                    if rank and rank != "no rank" and not re.fullmatch(r"[URDKPCOFGS]\d*", rank):
                        raise ValueError("Taxonomy rank requires Kraken codes or 'no rank': " + rank)
                    self.nodes[taxid] = {key: row.get(key) or None for key in ("parent_taxid", "rank", "name", "merged_into")}
                    self.reference_nodes[taxid] = self.nodes[taxid].copy()
            if self.deleted & seen: raise ValueError("Deleted/current-or-merged taxonomy overlap")
            for taxid in seen:
                # Validate all supplied traversals, not only the requested read's path.
                self.lineage(taxid)

    def lineage(self, taxid):
        result, seen = [], set()
        while taxid and taxid in self.nodes:
            if taxid in seen: raise ValueError("Taxonomy cycle")
            seen.add(taxid)
            node = self.nodes[taxid]
            if node["merged_into"]:
                taxid = node["merged_into"]
                continue
            result.append((taxid, node))
            parent = node["parent_taxid"]
            if parent == taxid: break  # NCBI root convention
            taxid = parent
        return result

    def assignment_rank(self, taxid):
        if self.resolution["policy"] == "unresolved-v1" and taxid not in self.reference_nodes: return None
        for _, node in self.lineage(taxid):
            rank = node["rank"] or ""
            if rank in RANKS: return rank
            if re.fullmatch(r"[DPCOFGS]\d+", rank): return rank[0]
        return None

    def species(self, taxid):
        if self.reference_supplied:
            return self.reference_species(taxid)
        for canonical, node in self.lineage(taxid):
            if node["rank"] == "S": return canonical, node["name"]
        return None, None

    def reference_species(self, taxid):
        """Resolve BLAST independently of this sample's Kraken report.

        Missing nodes/ancestors are configuration failures, not no-evidence calls.
        A verified higher-rank assignment or taxid 0 remains unresolved explicitly.
        """
        if taxid == "0": return None, None
        if taxid not in self.reference_nodes and self.resolution["policy"] == "unresolved-v1":
            return None, None
        seen = set()
        while True:
            if taxid not in self.reference_nodes:
                raise ValueError("Incomplete frozen taxonomy: missing taxid " + str(taxid))
            if taxid in seen: raise ValueError("Taxonomy cycle")
            seen.add(taxid)
            node = self.reference_nodes[taxid]
            if node["merged_into"]:
                taxid = node["merged_into"]
                continue
            rank = node["rank"] or ""
            if rank == "S": return taxid, node["name"]
            # A known rank above species cannot have a species ancestor.
            if re.fullmatch(r"[RDKPCOFG]\d*", rank): return None, None
            parent = node["parent_taxid"]
            if not parent or parent == taxid:
                raise ValueError("Incomplete species ancestry for taxid " + taxid)
            taxid = parent


    def mapping_status(self, taxid):
        """Audit the submitted ID; never fill a name from report/title text."""
        if taxid == "0": return "unclassified"
        if taxid not in self.reference_nodes:
            if self.resolution["policy"] == "unresolved-v1":
                return "unresolved_deleted" if taxid in self.deleted else "unresolved_missing"
            self.reference_species(taxid)  # strict failure
        species, _ = self.reference_species(taxid)
        if species:
            return "merged_species" if self.reference_nodes[taxid]["merged_into"] else "species"
        return "known_higher_or_unresolved"


def select_blast_read_ids(fasta_ids, kraken, taxonomy, policy, rank_cutoff, kraken_enabled=True):
    if policy not in ("all", "selected", "disabled"): raise ValueError("Unknown BLAST policy")
    if kraken_enabled and set(fasta_ids) != set(kraken): raise ValueError("Kraken/eligible FASTA ID sets differ")
    if not kraken_enabled and kraken: raise ValueError("Disabled Kraken has unexpected records")
    if policy == "selected":
        if not kraken_enabled: raise ValueError("Selective BLAST needs Kraken evidence")
        if isinstance(rank_cutoff, int) and not isinstance(rank_cutoff, bool) and 0 <= rank_cutoff <= 6:
            rank_cutoff = RANKS[rank_cutoff]
        if rank_cutoff not in RANKS: raise ValueError("Rank cutoff must be 0..6 or D/P/C/O/F/G/S")
    result = []
    for read_id in fasta_ids:
        if policy == "disabled": queried, reason = False, "disabled"
        elif policy == "all": queried, reason = True, "all_read_policy"
        elif kraken[read_id]["status"] == "U": queried, reason = True, "kraken_unclassified"
        else:
            rank = taxonomy.assignment_rank(kraken[read_id]["assigned_taxid"])
            queried = rank is None or RANKS.index(rank) <= RANKS.index(rank_cutoff)
            reason = "unresolved_rank_include" if rank is None else ("assigned_rank_eligible" if queried else "assigned_rank_deeper")
        result.append(dict(read_id=read_id, blast_queried=int(queried), selection_reason=reason))
    return result


def select_query(fasta, kraken_output, kraken_report, query, ids_csv, policy, rank_cutoff, taxonomy_csv=None, kraken_enabled=True, resolution=None):
    sequences = read_fasta(fasta)
    kraken = parse_kraken_records(kraken_output)
    if kraken_enabled and any(kraken[k]["read_length"] != len(sequences.get(k, "")) for k in kraken):
        raise ValueError("Kraken/FASTA read lengths differ")
    taxonomy = Taxonomy(kraken_report, taxonomy_csv, resolution)
    selected = select_blast_read_ids(sequences, kraken, taxonomy, policy, rank_cutoff, kraken_enabled)
    with open(query, "w") as handle:
        for record in selected:
            if record["blast_queried"]: handle.write(">" + record["read_id"] + "\n" + sequences[record["read_id"]] + "\n")
    with open(ids_csv, "w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["read_id", "blast_queried", "selection_reason"])
        writer.writeheader(); writer.writerows(selected)
    return selected
