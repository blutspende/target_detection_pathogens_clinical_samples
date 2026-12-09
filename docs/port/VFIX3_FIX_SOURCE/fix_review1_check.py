"""Read-back of FIX1 delivery, including the original source-cell/Writer checks."""
from common import *
from lxml import etree as E
import io, subprocess, types, unittest, zipfile

FIX=OUT/'fix1_final'
CHECK=FIX/'checks'
def put(path,data):
    p=Path(path); assert p.resolve().is_relative_to(OUT)
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(data.encode() if isinstance(data,str) else data)
def dump(path,value):put(path,json.dumps(value,ensure_ascii=False,indent=2)+'\n')

# Execute the unchanged auditor's definitions; only its explicit delivery
# inventory, document arguments and output directory are replaced in memory.
source=OUT/'code/audit.py'
prefix=source.read_text().split('\naudit_archive()\nexpected=')[0]
assert len(prefix)<len(source.read_text())
ns=dict(__name__='vfix3_fix1_readback',__file__=str(source))
exec(compile(prefix,str(source),'exec'),ns)
ns['CHECK']=CHECK
ns['INV']=load(FIX/'DATA_INVENTORY.json')
ns['audit_archive']()
expected=ns['expected_source_blocks']()
documents=[];structures=[]
for r in load(FIX/'BUILD_RECEIPT.json')['documents']:
    structures.append(ns['structure'](ROOT/r['document']['path']))
    documents.append(ns['audit_document'](r,expected))
for p in [DOC/'RESPONSE_VFIX3_FIX1_COMPLETE_DRAFT.docx',DOC/'MANUSCRIPT_CLEAN_DRAFT.docx',DOC/'MANUSCRIPT_REDMARKUP_DRAFT.docx']:
    structures.append(ns['structure'](p))
dump(CHECK/'DOCUMENT_CHECKS.json',dict(documents=documents,status='PASS',auditor=binding(source),
    method='Original audit definitions, immutable source/summary rules; FIX1 inventory/document paths/output root supplied in memory.'))
dump(CHECK/'DOCX_STRUCTURE.json',dict(documents=structures,status='PASS'))

regression=OUT/'code/test_docx_writer_scoped.py'
testsource=regression.read_text().replace("TESTROOT=ROOT/'revision/port/VFIX3/writer_tests'",
    "TESTROOT=ROOT/'revision/port/VFIX3/fix1_final/writer_tests'")
testmodule=types.ModuleType('fix1_actual_writer_regression');testmodule.__file__=str(regression)
sys.modules['docx_writer']=writer
exec(compile(testsource,str(regression),'exec'),testmodule.__dict__)
suite=unittest.defaultTestLoader.loadTestsFromModule(testmodule)
assert suite.countTestCases()==2
stream=io.StringIO();result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
put(CHECK/'WRITER_REGRESSION.log',stream.getvalue());assert result.wasSuccessful()
dump(CHECK/'WRITER_REGRESSION.json',dict(status='PASS',tests=result.testsRun,writer=binding(ROOT/'revision/wp7/manuscript_v41/code/docx_writer.py'),
    regression_source=binding(regression),only_change='Temporary output directory supplied in memory under VFIX3/fix1/writer_tests; two tests explicitly discovered.'))
helpertest=ROOT/'publ_pipeline_v4x_port_wt/tests/test_supplement_delivery_v41.py'
run=subprocess.run([sys.executable,'-B',str(helpertest)],capture_output=True,text=True,env=dict(os.environ,TMPDIR=str(FIX/'writer_tests')))
put(CHECK/'PACKAGING_REGRESSION.log',run.stdout+run.stderr);assert run.returncode==0
dump(CHECK/'PACKAGING_REGRESSION.json',dict(status='PASS',returncode=run.returncode,test=binding(helpertest),
    implementation=binding(ROOT/'publ_pipeline_v4x_port_wt/scripts/supplement_delivery_v41.py')))

successors=load(FIX/'DOCUMENT_SUCCESSORS.json');scope=[]
for r in successors:
    before=ROOT/r['before']['path'];after=ROOT/r['after']['path']
    old=writer.load(before);new=writer.load(after)
    assert len(old.findall('.//{'+W+'}tc'))==len(new.findall('.//{'+W+'}tc'))
    oldtables=[E.tostring(t) for t in old.findall('.//{'+W+'}tbl')]
    assert oldtables==[E.tostring(t) for t in new.findall('.//{'+W+'}tbl')]
    with zipfile.ZipFile(before) as a,zipfile.ZipFile(after) as b:
        assert a.namelist()==b.namelist()
        assert all(a.read(n)==b.read(n) for n in a.namelist() if n!='word/document.xml')
    newmd=after.with_suffix('.md').read_text();oldmd=before.with_suffix('.md').read_text()
    oldlines=oldmd.splitlines();newlines=newmd.splitlines();assert len(oldlines)==len(newlines)
    changed=[i for i,(a,b) in enumerate(zip(oldlines,newlines),1) if a!=b]
    assert 'TDPCS_SUPPLEMENT_DATA_VFIX3.zip' not in newmd
    assert 'a424e1109c61a73ccbecb6a99a83540a4a39a2db511622b704f1ef62c5c4fd00' not in newmd
    if after.name.startswith('SUPPLEMENT_'):
        # No new historical label exception: same exact source selector hits.
        assert re.findall(r'(?i)\bdual\b',oldmd)==re.findall(r'(?i)\bdual\b',newmd)
    else:
        for loc in load(OUT/'RESPONSE_LOCATORS_CURRENT.json'):
            if loc['id'] in ('B04','C01','C02'):
                start=int(loc['response_markdown'].rsplit(':',1)[1])-1;end=loc['response_end_line']
                assert oldlines[start:end]==newlines[start:end],loc['id']
    scope.append(dict(before=r['before'],after=r['after'],all_native_table_xml_identical=True,
        all_other_opc_parts_byte_identical=True,markdown_changed_lines=changed,unchanged_line_count=True,
        reviewer_B04_C01_C02_unchanged=True if after.name.startswith('RESPONSE') else None,status='PASS'))
dump(CHECK/'CHANGE_SCOPE.json',dict(documents=scope,status='PASS'))

# Verify literal on-disk definitions, including the required secondary policy
# variants/cutoffs, without calculating any performance statistics.
inventory=load(FIX/'DATA_INVENTORY.json')
annex=ROOT/inventory['archive']['path'];annex=annex.parent
dictionary=load(annex/'COLUMN_DICTIONARY.json')
defined={d.get('file'):d for d in dictionary}
for r in inventory['files']:
    if r['kind']=='declared_result_attachment':
        assert r['archive_member'] in defined
        if 'headers_in_source_order' in r:
            assert defined[r['archive_member']]['headers_in_source_order']==r['headers_in_source_order']
        for name in defined[r['archive_member']]['semantic_definition_sources']:assert (annex/name).exists()
p=annex/'documents/tables/P3__secondary_METRICS_CI.tsv'
with p.open() as f:
    rr=list(csv.DictReader(f,delimiter='\t'))
rules=sorted({r['rule_id'] for r in rr});cutoffs=sorted({r['length_cutoff_bp'] for r in rr})
assert {'NC4_MIN3','S_MIN1','S_POOL','S_RATIO2','S_RATIO8'} <= set(rules)
assert {'100','150','200','300','500'} <= set(cutoffs)
dump(CHECK/'DICTIONARY_AND_POLICY_COVERAGE.json',dict(status='PASS',added_attachment_schemas=sum(r['kind']=='declared_result_attachment' for r in inventory['files']),
    all_definition_source_members_present=True,secondary_source=binding(p),rows=len(rr),headers=list(rr[0]),
    distinct_rule_id_values=rules,distinct_cutoff_values=cutoffs,
    scope='Literal field inventory only; no new metrics, classification, filtering, policy choice or statistical calculation.'))

# Before any metadata amendments, every pre-fix file still has its exact hash.
preserved=[]
for b in load(FIX/'INPUT_BASELINE.json'):
    assert binding(ROOT/b['path'])==b,('predecessor changed',b['path'])
    preserved.append(dict(**b,status='BYTE_IDENTICAL'))
dump(CHECK/'PREDECESSOR_PRESERVATION.json',dict(status='PASS',files=preserved,
    scope='Finite pre-fix baseline, checked before explicitly documented report/status/manifest amendments.'))
print('FIX1 source/archive, document-cell parity, Writer, scope, dictionary and preservation checks: PASS')
