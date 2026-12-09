"""Revision-v4.1 acquisition; all tools explicitly configured, shared sample/control path."""
import csv, gzip, math
from pathlib import Path
from collections import Counter
from guard_v4 import atomic_json, ROOT
from runtime_log import run_measured as run_command, measure_python

def fail(message): raise ValueError(message)


def fastq_records(path):
    opener = gzip.open if str(path).endswith(".gz") else open
    seen = set()
    with opener(path, "rt") as handle:
        while True:
            header = handle.readline()
            if not header: break
            seq, plus, quality = (handle.readline().rstrip("\r\n") for _ in range(3))
            if not header.startswith("@") or not plus.startswith("+") or not seq or len(seq) != len(quality):
                fail("Malformed four-line FASTQ")
            read_id = header[1:].split()[0]
            if read_id in seen: fail("Duplicate FASTQ read ID: " + read_id)
            if any(ord(q) < 33 or ord(q) > 126 for q in quality): fail("Invalid Phred33 quality")
            seen.add(read_id)
            yield read_id, seq, quality

def _prepare_reads(conf, outdir):
    cleaned = outdir / "pre_host.fastq"
    n_input = n_qc = 0
    rejected = dict(min_length=0,max_length=0,quality=0,composition=0)
    with measure_python(outdir,'pre_host_qc'):
        with cleaned.open("w") as target:
            for read_id, seq, quality in fastq_records(conf["input"]):
                n_input += 1
                if len(seq) < conf["pre_host_min_length"]:
                    rejected['min_length']+=1; continue
                if conf.get('max_length_stage','post_host')=='pre_host' and conf['max_length'] and len(seq)>conf['max_length']:
                    rejected['max_length']+=1; continue
                if sum(ord(q) - 33 for q in quality) / len(quality) < conf["min_mean_q"]:
                    rejected['quality']+=1; continue
                if max(Counter(seq.upper()).values())/len(seq)>conf.get('max_base_fraction',1.0):
                    rejected['composition']+=1; continue
                n_qc += 1
                target.write(f"@{read_id}\n{seq}\n+\n{quality}\n")
    current = cleaned
    t = conf["tools"]
    if conf["host_policy"] != "none" and n_qc:
        sam = outdir / "minimap.sam"
        run_command([t["minimap2"], "-ax", "map-ont", "-t", conf["threads"], conf["host_reference"], current], outdir, "minimap2", sam)
        bam = outdir / "minimap_unmapped.bam"
        run_command([t["samtools"], "view", "-b", "-f", "4", "-F", "2304", "-o", bam, sam], outdir, "minimap_unmapped")
        current = outdir / "minimap_unmapped.fastq"
        run_command([t["samtools"], "fastq", bam], outdir, "minimap_fastq", current)
        if conf["host_policy"] == "minimap2_then_bwa" and current.stat().st_size:
            sam = outdir / "bwa.sam"
            run_command([t["bwa"], "mem", "-t", conf["threads"], conf["host_reference"], current], outdir, "bwa", sam)
            bam = outdir / "bwa_unmapped.bam"
            run_command([t["samtools"], "view", "-b", "-f", "4", "-F", "2304", "-o", bam, sam], outdir, "bwa_unmapped")
            current = outdir / "bwa_unmapped.fastq"
            run_command([t["samtools"], "fastq", bam], outdir, "bwa_fastq", current)
    fasta = outdir / "post_host.fa"
    n_host = 0
    with measure_python(outdir,'post_host_export'):
        with fasta.open("w") as target:
            for read_id, seq, quality in fastq_records(current):
                n_host += 1
                target.write(f">{read_id}\n{seq}\n")
    cutoff = conf["min_length"] if conf["length_policy"] == "fixed" else 0
    if conf["length_policy"].endswith("dynamic") and n_host:
        script = "detect_dynamic_cutoff_revision.R" if conf["length_policy"] == "v2_dynamic" else "detect_dynamic_cutoff.R"
        cutoff_file = outdir / "dynamic_cutoff.txt"
        run_command([t["Rscript"], "--vanilla", ROOT / "R" / script, fasta, cutoff_file], outdir, "dynamic_length")
        value = float(cutoff_file.read_text().strip())
        if not math.isfinite(value) or value < 0: fail("Invalid dynamic cutoff")
        cutoff = math.ceil(value)
    cutoff = max(cutoff, conf["length_floor"])
    eligible = outdir / "eligible.fa"
    import csv
    with measure_python(outdir,'post_host_length_filter'):
        with eligible.open("w") as target, (outdir / "read_manifest.csv").open("w") as manifest:
            writer = csv.DictWriter(manifest, fieldnames=["read_id", "read_length", "eligible"])
            writer.writeheader()
            for read_id, seq, quality in fastq_records(current):
                keep = len(seq) >= cutoff and (conf.get('max_length_stage','post_host')=='pre_host' or not conf["max_length"] or len(seq) <= conf["max_length"])
                writer.writerow({"read_id": read_id, "read_length": len(seq), "eligible": int(keep)})
                if keep: target.write(f">{read_id}\n{seq}\n")
    atomic_json(outdir / "preprocessing.json", {"input_reads": n_input, "pre_host_reads": n_qc,
        "post_host_reads": n_host, "abundance_denominator": n_host, "denominator_policy": "post_host_before_length",
        "qc_rejections": rejected, "max_length_stage": conf.get('max_length_stage','post_host'),
        "max_base_fraction": conf.get('max_base_fraction',1.0),
        "cutoff": cutoff, "length_policy": conf["length_policy"]})
    return eligible
