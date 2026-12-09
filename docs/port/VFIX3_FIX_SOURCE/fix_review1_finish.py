"""Publish the review amendment's local metadata, never mutate frozen DOCX."""
from common import *
from copy import deepcopy
import datetime

FIX=OUT/'fix1_final';CHECK=FIX/'checks';SNAP=OUT/'pre_amendment/REVIEW1_FIX_FINAL'
inv=load(FIX/'DATA_INVENTORY.json');archive=inv['archive'];NEW=(ROOT/archive['path']).parent
successors=load(FIX/'DOCUMENT_SUCCESSORS.json')
assert load(CHECK/'DOCUMENT_CHECKS.json')['status']=='PASS'
assert load(CHECK/'DOCX_STRUCTURE.json')['status']=='PASS'
assert load(CHECK/'CHANGE_SCOPE.json')['status']=='PASS'
assert load(CHECK/'WRITER_REGRESSION.json')['status']=='PASS'
assert load(CHECK/'PACKAGING_REGRESSION.json')['status']=='PASS'
assert load(CHECK/'DICTIONARY_AND_POLICY_COVERAGE.json')['status']=='PASS'

amended=[]
def put(path,data):
    p=Path(path).resolve();assert p.is_relative_to(OUT)
    p.parent.mkdir(parents=True,exist_ok=True)
    if p.exists():
        # Every amended top-level artefact was captured byte-for-byte before
        # building. No predecessor DOCX/data/review/marker can enter this path.
        assert p.parent==OUT and (SNAP/p.name).read_bytes()==p.read_bytes(),str(p)
        amended.append(dict(before=binding(p),preserved=binding(SNAP/p.name)))
    with p.open('wb' if p.exists() else 'xb') as f:f.write(data.encode() if isinstance(data,str) else data)
def dump(path,value):put(path,json.dumps(value,ensure_ascii=False,indent=2)+'\n')
def link(p,line=1,label=None):
    p=Path(p);p=p if p.is_absolute() else ROOT/p
    return '['+(label or rel(p))+']('+str(p)+':'+str(line)+')'

bindings={}
for r in successors:
    bindings[r['before']['path']]=r['after'];bindings[r['before_markdown']['path']]=r['after_markdown']
oldinv=load(SNAP/'DATA_INVENTORY.json')
for a,b in zip(oldinv['files'],inv['files']):
    assert a['archive_member']==b['archive_member']
    bindings[a['annex']['path']]=b['annex']
bindings[oldinv['archive']['path']]=archive
for name in ('README.md','SOURCE_MANIFEST.json','COLUMN_DICTIONARY.json','MANIFEST.sha256'):
    bindings[rel(ANNEX/name)]=binding(NEW/name)
changes={r['before']:r['after'] for r in load(FIX/'TEXT_PACKAGING_CHANGES.json')}
substitutions=[]
for old,b in bindings.items():
    substitutions.append((old,b['path']))
    if old.endswith(('.docx','.md','.zip')):substitutions.append((Path(old).name,Path(b['path']).name))
for r in successors:
    for k in ('before','before_markdown'):
        substitutions.append((r[k]['sha256'],bindings[r[k]['path']]['sha256']))
substitutions += [(oldinv['archive']['sha256'],archive['sha256']),
                  (str(oldinv['archive']['bytes']),str(archive['bytes']))]
def string(s):
    if s in changes:return changes[s]
    if s in bindings:return bindings[s]['path']
    for a,b in substitutions:s=s.replace(a,b)
    return s
def update(value):
    if isinstance(value,dict):
        if value.get('path') in bindings and 'sha256' in value:
            return dict(value,**bindings[value['path']])
        return {k:update(v) for k,v in value.items()}
    if isinstance(value,list):return [update(v) for v in value]
    if isinstance(value,str):return string(value)
    return value

# Only current locator overlays change; historical document-side locator files
# retain their original bytes. Paragraph/line/table positions are unchanged.
for name in ('COMPACT_MANIFEST.json','CURRENT_DOCUMENT_INDEX_DELIVERY.json','RESPONSE_LOCATORS_CURRENT.json'):
    dump(OUT/name,update(load(SNAP/name)))
coverage=update(load(SNAP/'RESPONSE_COVERAGE_OVERLAY.json'))
coverage['current_locator_file']=binding(OUT/'RESPONSE_LOCATORS_CURRENT.json')
dump(OUT/'RESPONSE_COVERAGE_OVERLAY.json',coverage)
dump(OUT/'DATA_INVENTORY.json',inv)
build=update(load(SNAP/'BUILD_RECEIPT.json'))
for r in build['documents']:
    r['xml_uncompressed_bytes']=len(writer.serialize(writer.load(ROOT/r['document']['path']),'word/document.xml'))
dump(OUT/'BUILD_RECEIPT.json',build)
smap=update(load(SNAP/'SUPPLEMENT_MAP.json'))
smap['additional_declared_attachments']=[r for r in inv['files'] if r['kind']=='declared_result_attachment']
smap['attachment_manifest']=binding(NEW/'SOURCE_MANIFEST.json')
smap['review1_fix_checks']=binding(FIX/'ANNEX_DELIVERY_CHECKS.json')
dump(OUT/'SUPPLEMENT_MAP.json',smap)
budget=update(load(SNAP/'PAGE_AND_ELEMENT_BUDGET.json'))
budget['review1_fix_scope']='All native table XML and media unchanged; only packaging references and data companion amended.'
budget['measured_successor_pdf_pages']=None
dump(OUT/'PAGE_AND_ELEMENT_BUDGET.json',budget)

gate=update(load(SNAP/'ORCHESTRATOR_GATE_INPUTS.json'))
for b in gate['documents']:
    assert b['sha256']==sha(ROOT/b['path']) and b['bytes']==(ROOT/b['path']).stat().st_size
gate['delivery_revision']='REVIEW1_FIX1_COMPLETE'
gate['required_data_companion']=archive
gate['libreoffice_gate']='ORCHESTRATOR_PENDING'
gate['excluded']='All VFIX2, original VFIX3 and VFIX3_FIX1 intermediate supplements, original RESPONSE_DRAFT and RESPONSE_VFIX3_FIX1_DRAFT are predecessors; convert only the five documents listed here.'
gate['pdf_evidence_directory']='revision/port/VFIX3/fix1_final/external_pdf_evidence/'
gate['required']+=' Retain each hash-bound PDF under pdf_evidence_directory. Record visual spot checks of all six compact master tables, repeated headers, source selectors and captions, with page locators and clipping/wrapping/readability observations. Conversion alone does not establish visual readability (VFIX3-N1).'
gate['previous_gate_is_for_predecessors_only']=binding(ROOT/'revision/logs/port/markers/VFIX3_LO_GATE.json')
dump(OUT/'ORCHESTRATOR_GATE_INPUTS.json',gate)
marker=load(ROOT/gate['expected_marker'])
bound=[]
for b in gate['documents']:
    prior=marker['files'].get(b['path'])
    matches=bool(prior and prior.get('sha256')==b['sha256'] and prior.get('bytes')==b['bytes'])
    bound.append(dict(document=b,existing_marker_matches=matches,status='PREVIOUS_UNCHANGED_DOCUMENT_ONLY' if matches else 'MISSING_SUCCESSOR_BINDING'))
assert sha(OUT/'ORCHESTRATOR_GATE_INPUTS.json')!=marker['inputs_json_sha256']
dump(FIX/'FINAL_GATE_BINDING_CHECK.json',dict(status='ORCHESTRATOR_PENDING',
    current_inputs=binding(OUT/'ORCHESTRATOR_GATE_INPUTS.json'),existing_marker=binding(ROOT/gate['expected_marker']),
    marker_inputs_sha256=marker['inputs_json_sha256'],input_manifest_hash_matches=False,documents=bound,
    result='Existing external PASS binds the five predecessor DOCX, not this new delivery. Three successors need conversion; the complete final list must be gated again.',
    visual_pdf_readability='UNKLAR; no retained bound PDF or visual evidence available in current marker.',soffice_executed=False))

evidence=link(FIX/'ANNEX_DELIVERY_CHECKS.json')
scope=link(CHECK/'CHANGE_SCOPE.json')
addition=('\n\nREVIEW1-Fix: Verbindlich ist nun ausschließlich die Lieferung **VFIX3_FIX1_COMPLETE**. '
    'Die ursprünglichen VFIX3-Dateien und die Zwischenstände VFIX3_FIX1 bleiben byteidentisch erhalten. '
    'Die vollständige Datenbeilage ergänzt alle angekündigten Ergebnis-/Provenienzdateien einschließlich der Chronologie, Quellenmatrix und historischen Quellzellen-Locators. '
    'Diese Locators belegen Quellzellen; ihre historischen Blockindizes sind keine aktuellen Word-Positionen. '
    'Aktuelle Dokumentstellen stehen in CURRENT_DOCUMENT_INDEX_DELIVERY.json. '+evidence+'; '+scope+'. '
    'Das vorhandene PDF-Gate gilt für die Vorgänger; neue Konvertierung und Sichtprüfung sind ORCHESTRATOR_PENDING / UNKLAR. '
    +link(FIX/'FINAL_GATE_BINDING_CHECK.json')+'.\n')
for name in ('VFIX3_SUPPLEMENT_MAP.md','VFIX3_TABLE_COMPACT_REPORT.md','VFIX3_CHANGES.md','VFIX3_HANDOFF.md'):
    put(OUT/name,string((SNAP/name).read_text())+addition)
put(OUT/'VFIX3_DECISIONS.md',(SNAP/'VFIX3_DECISIONS.md').read_text()+'''

**D12 — REVIEW1 / VFIX3-R1: vollständige zugesagte Beilagen**

Der MAJOR-Befund wird anerkannt. Eine formal korrekte Hashliste genügt nicht,
wenn angekündigte Dateien fehlen. Die gesamte vorhandene documents/tables/-
und documents/provenance/-Lieferung wird byteidentisch übernommen. Zusätzlich
werden sämtliche gespeicherten P3-Primär-/Sekundär-TSVs mit JSON-only-Metadaten
und P4-Ergebnis-/Trial-Artefakten geliefert. Keine Variantenwahl, Neuberechnung
oder Änderung von NC4_MIN3. Der vollständige Anhang enthält auch die im Text
genannten Chronologie-/Quellen-/Quellzellennachweise. Historische Blockindizes
werden ausdrücklich von aktuellen Dokumentpositionen unterschieden.
'''+evidence+'; '+link(NEW/'SOURCE_MANIFEST.json')+'.\n\n'+
    '**D13 — Nachfolger und Gate**\n\n'+
    'Alle bereits übergebenen Dokumente und Archive bleiben erhalten. Nur neue FIX1_COMPLETE-Dateien bilden die aktuelle Lieferung. '
    'Die Response-Nachfolge ändert ausschließlich zwei Paketverweise; B04/C01/C02 bleiben unverändert. '+scope+'. '
    'Das alte externe Gate ist für seine Original-DOCX hashgenau bestätigt, bindet aber die Nachfolger nicht. '
    'Neues Gate und erhaltene PDFs mit dokumentierter Sichtprüfung werden angefordert; kein Sandbox-soffice und keine erfundene Gate-Freigabe. '+link(FIX/'FINAL_GATE_BINDING_CHECK.json')+'.\n\n'+
    '**D14 — Grenzen**\n\nEin-Datei-Anforderung bleibt PARTIAL; TIMO-PORTAL, S1A und Autorenplatzhalter bleiben offen. '
    'Keine Änderung des gesperrten fachlichen Urteils oder der zugrunde liegenden Ergebnisse. '
    'Paketwerkzeug und Tests werden lokal mit V41:-Präfix versioniert; der dokumentierte wissenschaftliche Codekandidat und seine historische Akzeptanz bleiben unverändert.\n')

status=update(load(SNAP/'VFIX3_STATUS.json'))
status.update(status='VFIX3_COMPLETE',delivery_revision='REVIEW1_FIX1_COMPLETE',fix_round=1,
    fix_summary='revision/port/VFIX3/VFIX3_FIX_SUMMARY.md',
    finding_results={'VFIX3-R1':'FIXED_BUILD_VERIFIED_EXTERNAL_GATE_PENDING','VFIX3-N1':'EXTERNAL_PDF_RETENTION_AND_VISUAL_CHECK_REQUESTED; CURRENT_VISUAL_EVIDENCE_UNKLAR'},
    libreoffice_gate='ORCHESTRATOR_PENDING',pdf_gate_binding_check=rel(FIX/'FINAL_GATE_BINDING_CHECK.json'),
    new_documents=[b for r in successors[:2] for b in (r['after'],r['after_markdown'])],
    amended_response=[successors[2]['after'],successors[2]['after_markdown']],
    required_data_archive=archive,annex_files=[rel(p) for p in sorted(NEW.rglob('*')) if p.is_file()],
    checks=[binding(p) for p in sorted(CHECK.glob('*.json'))]+[binding(FIX/'ANNEX_DELIVERY_CHECKS.json'),binding(FIX/'REVIEW_MISSING_ATTACHMENTS.json')],
    files=[b for r in successors for b in (r['after'],r['after_markdown'])]+[archive,binding(OUT/'ORCHESTRATOR_GATE_INPUTS.json')],
    submission_ready=False,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
dump(OUT/'VFIX3_STATUS.json',status)

amendment=update(load(SNAP/'AMENDMENT_CATALOG.json'))
amendment['review1_predecessor_catalog']=binding(SNAP/'AMENDMENT_CATALOG.json')
amendment['review1_fix']=dict(summary='revision/port/VFIX3/VFIX3_FIX_SUMMARY.md',
    successors=successors,archive_before=oldinv['archive'],archive_after=archive,
    source_inventory=binding(NEW/'SOURCE_MANIFEST.json'),
    pre_amendment_directory=rel(SNAP),predecessor_gate_check=binding(FIX/'PREDECESSOR_GATE_CHECK.json'),
    final_gate_binding_check=binding(FIX/'FINAL_GATE_BINDING_CHECK.json'),
    note='One review-fix round. Early local package VFIX3_FIX1 is retained as a development intermediate; final COMPLETE package also supplies referenced chronology/source-cell indices. No predecessor document or scientific source is modified.')
dump(OUT/'AMENDMENT_CATALOG.json',amendment)
for r in amended:r['after']=binding(ROOT/r['before']['path'])
dump(FIX/'METADATA_AMENDMENTS.json',dict(status='PASS',files=amended,
    previous_output_catalog=binding(SNAP/'VFIX3_OUTPUTS.sha256'),
    current_output_catalog='revision/port/VFIX3/VFIX3_OUTPUTS.sha256',
    self_binding='This amendment record is bound by the output catalog; catalogs do not hash themselves.'))

lines=['# PORT-VFIX3 — Fix-Bericht zu REVIEW1','',
    '**VFIX3-R1 behoben; neue externe PDF-Konvertierung/Sichtprüfung ausstehend.** Ein-Datei-Anforderung weiterhin **PARTIAL**. Keine Einreichungsfreigabe.','',
    '| Finding | Behandlung | Nachweis |','| --- | --- | --- |',
    '| VFIX3-R1 (MAJOR) | Anerkannt und behoben: alle 21 im Review vermissten Beilagen byteidentisch geliefert; vollständige gespeicherte P3-TSV-Primär-/Sekundärresultate und P4-Anchor/Grid/Trial-Artefakte, Quelldefinitionen und Provenienzindizes mitgeliefert. Paketverweise, Hashes, Wörterbuch und Karten aktualisiert. | '+link(FIX/'REVIEW_MISSING_ATTACHMENTS.json')+'; '+evidence+'; '+link(NEW/'COLUMN_DICTIONARY.json')+' |',
    '| VFIX3-N1 (NOTE) | Aufgegriffen: neue Gate-Liste fordert erhaltene hashgebundene PDFs und dokumentierte Sichtstichproben aller sechs Kompakttabellen, Kopfzeilen, Selektoren und Legenden an. Aktuelle visuelle Lesbarkeit UNKLAR; kein Bestehen behauptet. | '+link(OUT/'ORCHESTRATOR_GATE_INPUTS.json')+'; '+link(FIX/'FINAL_GATE_BINDING_CHECK.json')+' |','',
    'Keine Findings abgelehnt; kein STOP_REQUIRED wegen eines gesperrten Parameters nötig. Keine Regeln/Schwellen oder gespeicherten Ergebnisse wurden für den Fix verändert.','',
    'Verbindliche neue Lieferung:','']
for r in successors:
    for key in ('after','after_markdown'):
        b=r[key];lines.append('- '+link(b['path'])+' — SHA256 `'+b['sha256']+'`, '+str(b['bytes'])+' Bytes.')
lines += ['- '+link(archive['path'])+' — SHA256 `'+archive['sha256']+'`, '+str(archive['bytes'])+' Bytes.','',
    'Alle finalen DOCX ausschließlich gemäß '+link(OUT/'ORCHESTRATOR_GATE_INPUTS.json')+' konvertieren. '
    'Die Liste enthält die beiden COMPLETE-Supplements, die neue Response und die beiden unveränderten Manuskript-DOCX. '
    'Vorgänger und lokale Zwischenstände sind ausgeschlossen.','',
    'Der ursprüngliche Gate-Marker ist für alle fünf damaligen DOCX inklusive Gate-Listenhash geprüft und korrekt. '
    'Die neue Liste hat einen anderen Hash; drei neue DOCX sind im vorhandenen Marker nicht gebunden. '
    'Deshalb `libreoffice_gate: ORCHESTRATOR_PENDING`. Der Orchestrator muss das Gate auf dieser endgültigen Liste erneuern. '
    'Marker und PDF-Ergebnisse werden von Codex nicht verändert. '+link(FIX/'PREDECESSOR_GATE_CHECK.json')+'; '+link(FIX/'FINAL_GATE_BINDING_CHECK.json')+'.','',
    'Prüfungen erneut bestanden: vollständiger Source/Archiv-Read-back; je Supplement alle sechs Quellausschnitte und 90 kleinere Ergebnistabellen, '
    '747 unveränderte native Tabellen, DOCX/Markdown-Zellparität und unveränderte Bildbytes. Je Supplement unverändert 37.677 native Zellen. '
    'OPC-Default-Namespace, Standarddeklaration und Ausschluss von ns0 bestehen für alle fünf aktuellen Gate-DOCX. '
    'Zwei echte Writer-Regressionstests und drei Pakettests bestehen; der Pakettest weist ausdrücklich ein intern korrektes ZIP mit fehlender deklarierter Beilage zurück. '
    +link(CHECK/'DOCUMENT_CHECKS.json')+'; '+link(CHECK/'DOCX_STRUCTURE.json')+'; '+link(CHECK/'WRITER_REGRESSION.log')+'; '+link(CHECK/'PACKAGING_REGRESSION.log')+'.','',
    'B04/C01/C02, sämtliche nativen Tabellen-XML und alle anderen DOCX-Paketteile bleiben identisch; nur Paketverweise/Beilage geändert. '
    'Nomenklatur und S18-Kursivsetzung werden durch den erneut ausgeführten unveränderten Quellenprüfer kontrolliert. '+scope+'.','',
    'Alle '+str(inv['source_files'])+' inventarisierten Quellen sind an Original/Kopie/ZIP gebunden; '+str(inv['review1_added_source_files'])+' hinzugefügte Dateien. '
    'Die 21 Review-Beispiele sind zusätzlich einzeln gegen die Review-Hashes abgeglichen. Die Policy-Feldprüfung enthält NC4_MIN3, S_MIN1, S_POOL, S_RATIO2, S_RATIO8 und alle fünf gespeicherten Cutoffs; keine neue Leistungsstatistik. '
    +evidence+'; '+link(CHECK/'DICTIONARY_AND_POLICY_COVERAGE.json')+'.','',
    'Amendment-Spur: ursprüngliche DOCX/MD/Archive bleiben an ihren Originalpfaden byteidentisch. Ersetzte Status-/Berichts-/Katalogdateien liegen byteidentisch unter '+link(SNAP)+'. '
    'Vorher-/Nachher-Bindungen: '+link(FIX/'METADATA_AMENDMENTS.json')+' und '+link(OUT/'AMENDMENT_CATALOG.json')+'. '
    'Die erste lokale Paketfassung bleibt als ausgeschlossener Zwischenstand erhalten; die COMPLETE-Fassung ergänzt zusätzlich die explizit zitierten Chronologie-/Quellen-/Quellzellen-Dateien. '
    'Im ersten Prüfer wurde nur der Feldname für das Cutoff-Inventar von cutoff zu length_cutoff_bp korrigiert; dieser Zwischenbericht bleibt erhalten. '
    'Der komplette Prüflauf der finalen COMPLETE-Dateien wurde danach erneut ausgeführt und bestand.','',
    'Kommandos: `nice -n 10 python3 -B revision/port/VFIX3/code/fix_review1_build.py`; '
    '`nice -n 10 python3 -B revision/port/VFIX3/code/fix_review1_check.py`. Speichergrenze 12 GiB; Threadumgebung höchstens vier. '
    'Die eingesehenen Fixprogramme führen Verpackung, Zählungen und Prüfungen aus; keine Pipeline-/Klassifikator-, Netzwerk- oder soffice-Ausführung. '
    'Eine historische systemweite Prozessüberwachung liegt nicht vor.','',
    'Unverändert offen: TIMO-PORTAL/Ein-Datei-Anforderung PARTIAL, provisorische S1A-Bestätigung, Autorenplatzhalter und endgültige PDF-Seiten/Lesbarkeit. '
    'Die Nachweise erlauben ein abgeschlossenes Segment-Build, keine Freigabe zur Einreichung.','']
put(OUT/'VFIX3_FIX_SUMMARY.md','\n'.join(lines))
print('Current metadata, status, explicit pending external gate and fix summary written. Output seal follows local commit.')
