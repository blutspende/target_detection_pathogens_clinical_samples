# Models, tools and reference data

The source checkout includes runnable artificial demos. It does **not** distribute a study-trained deployment model, raw study reads, or the publication's frozen production reference databases. No downloadable study-model release or DOI is declared here. The repository contact is [tidi42](https://github.com/tidi42); use the [repository issues](https://github.com/blutspende/target_detection_pathogens_clinical_samples/issues) to discuss access to a compatible study package.

## Tools and source references

| Resource | Source | Tested executable version for the small real-tool demo |
| --- | --- | --- |
| minimap2 | [Official repository](https://github.com/lh3/minimap2) | 2.26-r1175 |
| BWA | [Official repository](https://github.com/lh3/bwa) | 0.7.17-r1188 |
| samtools | [Official project](https://www.htslib.org/) | 1.19.2, htslib 1.19 |
| Kraken2 | [Official repository and manual](https://github.com/DerrickWood/kraken2) | 2.1.3 |
| BLAST+ | [NCBI manual](https://www.ncbi.nlm.nih.gov/books/NBK279690/) | 2.12.0+ |
| Human host reference | [NCBI human genome assemblies](https://www.ncbi.nlm.nih.gov/datasets/genome/?taxon=9606) | Explicit FASTA assembly and corresponding indexes required |
| Microbial sequences | [NCBI RefSeq](https://www.ncbi.nlm.nih.gov/refseq/) | Choose and record the precise release and included taxa |
| Taxonomy | [NCBI taxonomy dump](https://ftp.ncbi.nlm.nih.gov/pub/taxonomy/) | Freeze a snapshot; export the required CSV and explicit deleted/merged-ID policy |

These are acquisition sources, not a claim that today's downloads reproduce the paper. Keep release dates, assembly/accession inventories, build commands, file checksums and tool identities with each reference package. Build Kraken2 and BLAST databases following their official manuals. For the `minimap2_then_bwa` host policy, supply the host FASTA and its `.amb`, `.ann`, `.bwt`, `.pac`, `.sa` BWA indexes. The pipeline does not build production references automatically.

The independent taxonomy CSV requires `taxid,parent_taxid,rank,name`; taxid 1 must anchor the root. Raw NCBI `taxdump` files are not directly accepted as that CSV. The taxonomy, scope policy and taxid-resolution policy must agree with the model's feature contract. See a minimal complete example under a generated demo's `inputs/`, and [configuration](CONFIGURATION.md) for required fields.

## What a model package must contain

New-read inference requires one deployment binding per active arm (`tdpcs`, `kraken`, `blast`). Each JSON binding declares:

```json
{
  "schema": "tdpcs-port-model-binding-1",
  "kind": "deployment",
  "fit_role": "all_data_deployment",
  "arm": "tdpcs",
  "cutoff_bp": 200,
  "feature_contract": "HASH_OF_VALIDATED_FEATURE_CONTRACT",
  "artifact": "deployment.rds",
  "runtime": "runtime.json",
  "Rscript": "/absolute/path/to/Rscript"
}
```

The accompanying RDS must include the supported model schema, specification, fitted model, operating threshold and exact statistical runtime lock. The runtime receipt binds `model_sha256` to the artifact and has `status: validated` only after the relevant environment and contract checks. The JSON input manifest binds every opened data/model file by size and SHA-256. A model JSON alone cannot replace the actual RDS and validated evidence contract.

The `train` mode creates development models from explicit feature, truth, grouping and model-specification inputs; its outputs are not automatically a validated deployment release. Source-code identities, preprocessing, taxonomy, cutoff, arm and runtime remain bound. Changes to the producer, budgets or environment require explicit contract/model validation; old out-of-fold predictions are not a substitute for deployment predictions.

The [real-tool demo](DEMO.md) generates complete **synthetic** bindings and a synthetic RDS in the active environment. They demonstrate the file format and execution path only. Never reuse them to interpret biological samples.

## Reproducing the publication

The frozen benchmark requires the separately archived study evidence, source/model contracts, manifests, fold/decision locks and expected results named in [configuration](CONFIGURATION.md). A source-code release alone is insufficient to reproduce the cohort. The code release, data archive and model/reference package should each be cited with their exact version or DOI when those deposits are made. Historical provenance under [port](port/README.md) records the FIGV11-associated implementation history without supplying those external artifacts.
