"""One REVIEW1 packaging amendment; immutable predecessors, no new analysis."""
from common import *
from copy import deepcopy
from lxml import etree as E
import io, shutil, zipfile

helper = module('delivery_fix1', ROOT/'publ_pipeline_v4x_port_wt/scripts/supplement_delivery_v41.py')
FIX = OUT/'fix1_final'
SNAP = OUT/'pre_amendment/REVIEW1_FIX_FINAL'
NEW = ANNEX.parent/'VFIX3_FIX1_COMPLETE'
NEWZIP = 'TDPCS_SUPPLEMENT_DATA_VFIX3_FIX1_COMPLETE.zip'

def put(path, data):
    path = Path(path).resolve()
    assert path.is_relative_to(OUT) or path.is_relative_to(NEW) or (path.parent == DOC and 'VFIX3_FIX1' in path.name)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as f: f.write(data.encode() if isinstance(data, str) else data)

def dump(path, value): put(path, json.dumps(value, ensure_ascii=False, indent=2)+'\n')

# Baseline is finite and explicit. No claim of historical OS-level surveillance.
assert not FIX.exists() and not SNAP.exists() and not NEW.exists()
baseline = sorted({p for base in (DOC, ANNEX, OUT) for p in base.rglob('*') if p.is_file()} |
    {ROOT/p for p in ('revision/port/P2/P2_LOCK_FROZEN.sha256', 'revision/port/P3/P3_LOCK_FINAL.json',
                     'revision/port/P4/P4_METHOD_LOCK.json', 'revision/logs/port/markers/VFIX3_LO_GATE.json')})
dump(FIX/'INPUT_BASELINE.json', [binding(p) for p in baseline])
for path in sorted(OUT.iterdir()):
    if path.is_file(): put(SNAP/path.name, path.read_bytes())
oldgate = load(OUT/'ORCHESTRATOR_GATE_INPUTS.json')
marker = load(ROOT/'revision/logs/port/markers/VFIX3_LO_GATE.json')
assert sha(OUT/'ORCHESTRATOR_GATE_INPUTS.json') == marker['inputs_json_sha256']
gatecheck = []
for b in oldgate['documents']:
    actual = binding(ROOT/b['path']); g = marker['files'][b['path']]
    assert all(actual[k] == b[k] for k in ('sha256','bytes'))
    assert actual['sha256'] == g['sha256'] == g['expected_sha256'] and actual['bytes'] == g['bytes']
    assert g['ok'] and g['hash_bound']
    gatecheck.append(dict(document=actual, status='PASS_FOR_PREDECESSOR_ONLY', pdf_pages=g['pdf_pages'],
        duration_s=g['duration_s'], pdf_sha256=g['pdf_sha256']))
dump(FIX/'PREDECESSOR_GATE_CHECK.json', dict(marker=binding(ROOT/'revision/logs/port/markers/VFIX3_LO_GATE.json'),
    inputs=binding(OUT/'ORCHESTRATOR_GATE_INPUTS.json'), documents=gatecheck, status='PASS',
    successor_gate='ORCHESTRATOR_PENDING', visual_pdf_readability='UNKLAR'))

# Copy every old archive member except the regenerated manifests/dictionary/README.
inv = load(OUT/'DATA_INVENTORY.json')
inventory = deepcopy(inv['files'])
required = {}
for record in inventory:
    src = ROOT/record['source']['path']; dst = NEW/record['archive_member']
    assert sha(src) == record['source']['sha256']
    put(dst, src.read_bytes()); record['annex'] = binding(dst)
    required[record['archive_member']] = src

# Preserve literal published directory names and every supplied attachment,
# including JSON table aliases already present as data/S189...S196.json.
extras = [(p, 'documents/'+str(p.relative_to(DOC))) for base in (DOC/'tables', DOC/'provenance')
          for p in sorted(base.rglob('*')) if p.is_file()]
extras.append((DOC/'TABLE_PROVENANCE.json', 'documents/TABLE_PROVENANCE.json'))
for name in ('ANALYSIS_CHRONOLOGY.json','SOURCE_MATRIX.json','ROW_PROVENANCE.json'):
    extras.append((DOC/name, 'documents/'+name))
extras.append((ROOT/'revision/port/VFIX/audit_final/TABLE_CELL_LOCATORS.json', 'documents/TABLE_CELL_LOCATORS.json'))
# Complete primary/secondary P3 TSV result sets, plus JSON-only metadata. JSON
# duplicate serialisations of existing TSVs are unnecessary for losslessness.
for scope in ('primary_frozen_ge200','secondary_common_five_cutoff'):
    base = ROOT/'revision/port/P3/results'/scope
    extras += [(p, 'results/P3/'+scope+'/'+p.name) for p in sorted(base.iterdir())
               if p.suffix == '.tsv' or (p.suffix == '.json' and not p.with_suffix('.tsv').exists())]
base = ROOT/'revision/port/P4/results/outer'
extras += [(p, 'results/P4/outer/'+p.name) for p in sorted(base.iterdir()) if p.suffix in ('.tsv','.json')]
for name in ('TRIALS.json','FIT_LOG.json','RECEIPT.json','CHOICES.json','FINAL_FITS.json',
             'THRESHOLD_AUDIT.json','VARIANT_SPACE.json','CONTROL_POOLS.json'):
    extras.append((ROOT/'revision/port/P4/results/inner'/name, 'results/P4/inner/'+name))
for label, path in {
    'P3_RESULTS.md':'revision/port/P3/P3_RESULTS.md',
    'P3_LOCK_FINAL.json':'revision/port/P3/P3_LOCK_FINAL.json',
    'P3_ANALYSIS.py.txt':'revision/port/P3/analysis/p3_negctrl_analysis.py',
    'P4_RESULTS.md':'revision/port/P4/P4_RESULTS.md',
    'P4_METHOD_LOCK.json':'revision/port/P4/P4_METHOD_LOCK.json',
    'P4_ANALYSIS.py.txt':'revision/port/P4/analysis/p4_analysis.py',
    'A1_RESULTS.md':'revision/port/A1/A1_RESULTS.md',
    'C6_RESULTS.md':'revision/port/C6/C6_RESULTS.md',
    'C7_RESULTS.md':'revision/port/C7/C7_RESULTS.md',
}.items(): extras.append((ROOT/path, 'metadata/attachment_sources/'+label))

definitions = []
for src, member in extras:
    assert member not in required, member
    put(NEW/member, src.read_bytes())
    schema = helper.file_schema(src)
    record = dict(id=member, kind='declared_result_attachment', source=binding(src), annex=binding(NEW/member),
                  archive_member=member, **schema)
    # Existing auditor expects canonical parsed-cell digests for tabular sources.
    if src.suffix == '.tsv':
        record['source_cell_digest'] = digest(iter(csv.reader(src.open(newline=''), delimiter='\t')))
        record['data_cells'] = record['rows'] * record['columns']
    inventory.append(record); required[member] = src
    definitions.append(dict(file=member, source=binding(src), **schema,
        interpretation='Literal source headers/JSON field paths. Empty strings, null, NA and zero remain distinct; no type coercion or precision change.',
        semantic_definition_sources=['metadata/attachment_sources/P3_RESULTS.md', 'metadata/attachment_sources/P3_LOCK_FINAL.json',
            'metadata/attachment_sources/P3_ANALYSIS.py.txt'] if '/P3/' in member or '/P3_' in member else
            ['documents/TABLE_PROVENANCE.json','documents/provenance/RAW_SOURCE_INDEX.json',
             'metadata/attachment_sources/P4_RESULTS.md','metadata/attachment_sources/P4_METHOD_LOCK.json',
             'metadata/attachment_sources/P4_ANALYSIS.py.txt','metadata/attachment_sources/A1_RESULTS.md',
             'metadata/attachment_sources/C6_RESULTS.md','metadata/attachment_sources/C7_RESULTS.md'],
        unprovided_semantics='UNKLAR wherever the bound source documentation supplies no definition. No invented units or denominator definitions.'))

dump(NEW/'SOURCE_MANIFEST.json', inventory)
dump(NEW/'COLUMN_DICTIONARY.json', load(ANNEX/'COLUMN_DICTIONARY.json')+definitions)
readme = (ANNEX/'README.md').read_text().replace('— VFIX3','— VFIX3 FIX1')
readme += '''
REVIEW1 amendment: documents/tables/ contains ALL previously supplied result
attachments, documents/provenance/ contains the complete P4 trial/fit/grid and
receipt artefacts, and documents/TABLE_PROVENANCE.json retains their original
transformation/source bindings. These copies are byte-identical to the saved
document-side attachments; their historical display adapter is not repeated.
The original raw P3 primary/secondary TSV result sets and JSON-only metadata
are additionally supplied under results/P3/ (all rules, cutoffs, saved calls,
contrasts and verdicts). Duplicate JSON serialisations with an identical-stem
TSV are omitted; the complete original TSV representation is supplied.
P4 outer TSV/JSON results and selected declared inner trial/fit/selection
artefacts are under results/P4/. This is a data delivery, not a deployment
model release. Stored numerical results and locks have not been amended.

COLUMN_DICTIONARY.json lists literal TSV headers and JSON field paths for the
added attachments. Bound definitions, units and caveats are retained in the
source reports, immutable locks and analysis source quotations under
metadata/attachment_sources/ (source quotations are not executed). Undefined
semantics remain UNKLAR. B0 is conditional on fixed observed controls; c0 is
unspiked whole blood. No clinical specificity validation follows.
The document-side and raw P4 grid files differ in historical display labels;
both original byte sequences are deliberately retained, with separate hashes.
documents/ also retains ANALYSIS_CHRONOLOGY.json, SOURCE_MATRIX.json,
ROW_PROVENANCE.json and the inherited TABLE_CELL_LOCATORS.json. The latter is
source-cell evidence: its historical block indices are not current Word/MD
positions. Use VFIX3_SUPPLEMENT_MAP.md for current document positions.
All archive paths are relative to its root. Historical project paths inside
copied provenance are source locators, not claims that those entire project
trees are embedded. SOURCE_MANIFEST.json maps the actual supplied members.
'''
put(NEW/'README.md', readme)
helper.make_archive(NEW, NEW/NEWZIP)
archive = binding(NEW/NEWZIP)
dump(FIX/'ANNEX_DELIVERY_CHECKS.json', helper.verify_delivery(NEW/NEWZIP, required))
missing = load(OUT/'review_work_VFIX3/ATTACHMENT_COMPLETENESS.json')['files_missing_from_archive']
dump(FIX/'REVIEW_MISSING_ATTACHMENTS.json', [dict(source=m, member='documents/'+str((ROOT/m['path']).relative_to(DOC)),
    status='PASS' if sha(NEW/('documents/'+str((ROOT/m['path']).relative_to(DOC)))) == m['sha256'] else 'FAIL') for m in missing])
assert all(r['status']=='PASS' for r in load(FIX/'REVIEW_MISSING_ATTACHMENTS.json'))
newinv = dict(inv, files=inventory, archive=archive, source_files=len(inventory),
    review1_added_source_files=len(extras), predecessor_inventory=binding(SNAP/'DATA_INVENTORY.json'))
dump(FIX/'DATA_INVENTORY.json', newinv)

oldarchive = inv['archive']
replacements = [
    (oldarchive['path'],archive['path']), (oldarchive['sha256'],archive['sha256']),
    (str(oldarchive['bytes']),str(archive['bytes'])),
    ('supplement_data_annex/VFIX3 directory','supplement_data_annex/VFIX3_FIX1_COMPLETE directory'),
    ('SUPPLEMENT_COMBINED_CLEAN_VFIX3_FINAL_DRAFT','SUPPLEMENT_COMBINED_CLEAN_VFIX3_FIX1_COMPLETE_FINAL_DRAFT'),
    ('SUPPLEMENT_COMBINED_REDMARKUP_VFIX3_FINAL_DRAFT','SUPPLEMENT_COMBINED_REDMARKUP_VFIX3_FIX1_COMPLETE_FINAL_DRAFT'),
    (ZIPNAME,NEWZIP),
    ('Complete P3 primary/secondary results and P4 anchor/grid/trial artefacts accompany Table S192;',
     'Complete P3 primary/secondary results and P4 anchor/grid/trial artefacts accompany Table S192 in '+NEWZIP+
     ' (documents/tables/, documents/provenance/ and results/P3/; see SOURCE_MANIFEST.json and COLUMN_DICTIONARY.json);'),
    ('accompany them in documents/tables/; TABLE_PROVENANCE.json records transformations and hashes.',
     'accompany them in '+NEWZIP+' / documents/tables/; documents/TABLE_PROVENANCE.json in that ZIP records transformations and hashes.'),
    ('accompany this table as TSV; no favourable variant',
     'accompany this table as TSV in '+NEWZIP+' (documents/tables/ and results/P3/); no favourable variant'),
    ('exact cell locators in TABLE_CELL_LOCATORS.json',
     'source-cell locators in '+NEWZIP+' / documents/TABLE_CELL_LOCATORS.json; historical block indices are not current document positions'),
    ('Locks/reviews are recorded in ANALYSIS_CHRONOLOGY.json and SOURCE_MATRIX.json.',
     'Locks/reviews are recorded in '+NEWZIP+' / documents/ANALYSIS_CHRONOLOGY.json and documents/SOURCE_MATRIX.json.'),
]
def rewrite(t):
    for before, after in replacements: t=t.replace(before,after)
    return t

changes=[]; successor=[]
for source in [ROOT/b['path'] for b in oldgate['documents'][:3]]:
    target = source.with_name(source.name.replace('_VFIX3_FINAL_', '_VFIX3_FIX1_COMPLETE_FINAL_') if source.name.startswith('SUPPLEMENT_')
                              else 'RESPONSE_VFIX3_FIX1_COMPLETE_DRAFT.docx')
    root = writer.load(source)
    for i, p in enumerate(root.findall('.//{'+W+'}p')):
        texts = p.findall('.//{'+W+'}t')
        original = ''.join(t.text or '' for t in texts)
        updated = rewrite(original)
        if original == updated: continue
        # All packaging strings are supplied within one run; preserve every
        # other run and XML element exactly, including italic captions/markup.
        assert any(rewrite(t.text or '') != (t.text or '') for t in texts), ('split packaging text', original)
        for t in texts: t.text = rewrite(t.text or '')
        assert ''.join(t.text or '' for t in texts)==updated
        changes.append(dict(source=rel(source),target=rel(target),paragraph_zero_based=i,before=original,after=updated))
    for node in root.iter():
        for key, value in list(node.attrib.items()):
            if rewrite(value) != value: node.set(key, rewrite(value))
    writer.package(source,target,root,remove_artwork=False)
    put(target.with_suffix('.md'), rewrite(source.with_suffix('.md').read_text()))
    successor.append(dict(before=binding(source), after=binding(target),
        before_markdown=binding(source.with_suffix('.md')), after_markdown=binding(target.with_suffix('.md'))))
dump(FIX/'DOCUMENT_SUCCESSORS.json', successor)
dump(FIX/'TEXT_PACKAGING_CHANGES.json', changes)
dump(FIX/'BUILD_RECEIPT.json', dict(documents=[dict(r,document=successor[i]['after'])
    for i,r in enumerate(load(OUT/'BUILD_RECEIPT.json')['documents'])],
    predecessor_build=binding(SNAP/'BUILD_RECEIPT.json'),source_mutations=False,conversion_attempted=False))
print(json.dumps(dict(status='BUILT', archive=archive, added_sources=len(extras),
                     successors=[r['after'] for r in successor]), indent=2))
