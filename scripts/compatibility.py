"""Versioned cheap fingerprints; no classifier execution and no full large-index hashing."""
import hashlib
import ast
import os
import stat
import json
from pathlib import Path
import platform
import re
import shlex
import subprocess

SCHEMA = 'tdpcs-evidence-contract-4'
OUTFMT = '6 qseqid staxids sscinames sacc bitscore evalue length pident qlen qcovhsp'
BLAST_DEFAULTS = dict(task='megablast', max_target_seqs=5, max_hsps=1, evalue=10.0,
                      perc_identity=None, qcov_hsp_perc=None)
POLICY_DEFAULTS = dict(small_file_hash_limit=50_000_000, expected=None,
                       expected_versions={}, extra_reference_files=[], large_file_revalidation=None)
ALIAS_FILE_KEYS = {'GILIST','TILIST','SEQIDLIST','TAXIDLIST','OIDLIST'}
ALIAS_INLINE_KEYS = {'TITLE','NSEQ','LENGTH','FIRST_OID','LAST_OID','MAXOID',
                     'MEMB_BIT','OID_MASK_TYPE','STATS_NSEQ','STATS_TOTLEN'}

def safe_path(value, _depth=0):
    # Lexical exclusion BEFORE lstat, then component-wise symlink resolution.
    raw=os.fspath(value)
    if _depth>40: raise ValueError('Symlink resolution limit')
    p=Path(os.path.abspath(os.path.expanduser(raw)));current=Path(p.anchor)
    for i,part in enumerate(p.parts[1:]):
        current=current/part
        try:mode=current.lstat().st_mode
        except FileNotFoundError:return current.joinpath(*p.parts[i+2:])
        if stat.S_ISLNK(mode):
            target=os.readlink(current)
            target=Path(target)
            if not target.is_absolute():target=current.parent/target
            return safe_path(target.joinpath(*p.parts[i+2:]),_depth+1)
    return current

def digest_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1024 * 1024), b''): h.update(b)
    return h.hexdigest()

def fingerprint_file(path, limit):
    p = safe_path(path); s = p.stat()
    if not p.is_file(): raise ValueError('Reference component is not a regular file: ' + str(p))
    result = dict(path=str(p), size_bytes=s.st_size, mtime_ns=s.st_mtime_ns)
    if s.st_size < limit: result['sha256'] = digest_file(p)
    else: result['sha256_status'] = 'not_hashed_size_at_or_above_limit'
    after = p.stat()
    if (s.st_size, s.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise ValueError('Reference changed during fingerprint: ' + str(p))
    return result

def validate_options(conf, base):
    options = conf.get('blast_search', {})
    if not isinstance(options, dict) or set(options) - BLAST_DEFAULTS.keys(): raise ValueError('Unknown blast_search option')
    conf['blast_search'] = dict(BLAST_DEFAULTS, **options)
    b = conf['blast_search']
    if b['task'] not in ('megablast','blastn','dc-megablast'): raise ValueError('Unsupported explicit BLAST task')
    for key in ('max_target_seqs','max_hsps'):
        if type(b[key]) is not int or b[key] < 1: raise ValueError('Positive BLAST ' + key + ' required')
    for key in ('evalue','perc_identity','qcov_hsp_perc'):
        x = b[key]
        if x is None and key != 'evalue': continue
        import math
        if type(x) not in (int,float) or not math.isfinite(x) or x < 0 or (key != 'evalue' and x > 100):
            raise ValueError('Invalid BLAST ' + key)
    policy = conf.get('compatibility', {})
    if not isinstance(policy, dict) or set(policy) - POLICY_DEFAULTS.keys(): raise ValueError('Unknown compatibility option')
    c = dict(POLICY_DEFAULTS, **policy)
    if type(c['small_file_hash_limit']) is not int or not 1 <= c['small_file_hash_limit'] <= 50_000_000:
        raise ValueError('small_file_hash_limit must be 1..50000000 bytes; strict < limit hashing')
    if not isinstance(c['expected_versions'],dict) or not all(isinstance(k,str) and isinstance(v,str) and v for k,v in c['expected_versions'].items()):
        raise ValueError('expected_versions must map executable names to semantic version strings')
    def path(value): return str(safe_path(base/value if not Path(value).is_absolute() else value))
    if c['expected'] is not None:
        c['expected'] = path(c['expected'])
        if not Path(c['expected']).is_file(): raise ValueError('Missing expected compatibility contract')
    if not isinstance(c['extra_reference_files'],list): raise ValueError('extra_reference_files must be a list')
    c['extra_reference_files'] = [path(v) for v in c['extra_reference_files']]
    if c['large_file_revalidation'] is not None:
        c['large_file_revalidation']=path(c['large_file_revalidation'])
        if not Path(c['large_file_revalidation']).is_file():raise ValueError('Missing revalidation manifest')
    conf['compatibility'] = c

def blast_argv(conf, query):
    b = conf['blast_search']
    argv = [conf['tools']['blastn'], '-task', b['task'], '-db', conf['blast_db'], '-query', str(query),
            '-num_threads', str(conf['threads']), '-max_target_seqs', str(b['max_target_seqs']),
            '-max_hsps', str(b['max_hsps']), '-evalue', str(b['evalue']), '-outfmt', OUTFMT]
    for name in ('perc_identity','qcov_hsp_perc'):
        if b[name] is not None: argv += ['-' + name,str(b[name])]
    return argv

def semantic_tool(name, path, limit):
    args = [] if name == 'bwa' else ['-version' if name == 'blastn' else '--version']
    p = subprocess.run([path,*args],capture_output=True,text=True,errors="replace",timeout=15)
    output = (p.stdout + '\n' + p.stderr).strip()
    version = re.search(r'(?<!\d)(\d+(?:\.\d+)+(?:[-+._a-zA-Z0-9]*)?)',output)
    if p.returncode not in ((0,1) if name == 'bwa' else (0,)) or not version:
        raise ValueError('Cannot establish semantic version for ' + name)
    return dict(semantic_version=version.group(1), executable=fingerprint_file(path,limit))

def blast_components(prefix, visited=None):
    prefix = safe_path(prefix); visited = set() if visited is None else visited
    if str(prefix) in visited: raise ValueError('BLAST alias cycle')
    visited.add(str(prefix)); found = set()
    for p in prefix.parent.iterdir():
        if 'v3.5' in p.name.lower(): continue
        suffix = p.name[len(prefix.name):] if p.name.startswith(prefix.name) else ''
        if re.fullmatch(r'(?:\.\d+)?\.[np][a-z]{2}',suffix) :
            p=safe_path(p)
            if p.is_file(): found.add(p)
    if not found: raise ValueError('No BLAST components for ' + str(prefix))
    for p in list(found):
        if p.suffix in ('.nal','.pal'):
            if p.stat().st_size >= 50_000_000: raise ValueError('BLAST alias too large for safe metadata parsing')
            lists = []; seen = set()
            for line in p.read_text().splitlines():
                parts = line.split(None,1)
                if not parts or parts[0].startswith('#'): continue
                key = parts[0]; value = parts[1] if len(parts)==2 else ''
                if key != 'TITLE':
                    if key in seen: raise ValueError('Duplicate BLAST alias directive: '+key)
                    seen.add(key)
                if key in ALIAS_INLINE_KEYS:
                    # TITLE is free text. All other accepted inline fields can
                    # affect search space/statistics or subset interpretation.
                    if key != 'TITLE':
                        values = shlex.split(value,comments=True)
                        if len(values)!=1 or not re.fullmatch(r'[+-]?\d+',values[0]):
                            raise ValueError('Expected integer BLAST alias control: '+key)
                    continue
                values = shlex.split(value,comments=True)
                if key == 'DBLIST':
                    if not values: raise ValueError('Empty BLAST alias DBLIST')
                    lists.append(values)
                elif key in ALIAS_FILE_KEYS:
                    if len(values)!=1: raise ValueError('BLAST alias filter requires one local file: '+key)
                    target = Path(values[0])
                    target = safe_path(p.parent/target if not target.is_absolute() else target)
                    if not target.is_file(): raise ValueError('Missing BLAST alias filter file: '+key)
                    found.add(target)
                else:
                    raise ValueError('Unsupported BLAST alias directive: '+key)
            if len(lists)!=1: raise ValueError('BLAST alias requires one explicit DBLIST')
            for value in lists[0]:
                target = Path(value)
                target = safe_path(p.parent/target if not target.is_absolute() else target)
                # NCBI permits a same-name alias over a physical database.
                # Only that direct self-reference with a real header is a
                # terminal volume; indirect alias cycles must still fail.
                if target == prefix and any(q in found for q in (Path(str(prefix)+'.nin'),Path(str(prefix)+'.pin'))):
                    continue
                found.update(blast_components(target,visited.copy()))
    return found

def build_contract(conf, root):
    limit = conf['compatibility']['small_file_hash_limit']; files = set()
    if conf['host_policy'] != 'none':
        host = safe_path(conf['host_reference']); files.add(host)
        for suffix in ('.fai','.mmi'):
            p = Path(str(host)+suffix)
            p=safe_path(p)
            if p.is_file(): files.add(p)
        if conf['host_policy'] == 'minimap2_then_bwa':
            files.update(Path(str(host)+s) for s in ('.amb','.ann','.bwt','.pac','.sa'))
    if conf['arm'] != 'blast':
        db = safe_path(conf['kraken_db'])
        for p in db.iterdir():
            if p.suffix=='.k2d' or p.name=='seqid2taxid.map':
                p=safe_path(p)
                if p.is_file(): files.add(p)
    if conf['arm'] != 'kraken': files.update(blast_components(conf['blast_db']))
    if conf['taxonomy']: files.add(safe_path(conf['taxonomy']))
    deleted=conf.get('taxid_resolution',{}).get('deleted_file')
    if deleted: files.add(safe_path(deleted))
    files.update(safe_path(p) for p in conf['compatibility']['extra_reference_files'])
    producers = set(conf['tools']) - {'Rscript'}
    if conf['length_policy'].endswith('dynamic'): producers.add('Rscript')
    tools = {name: semantic_tool(name,conf['tools'][name],limit) for name in sorted(producers)}
    for name,expected in conf['compatibility']['expected_versions'].items():
        observed=tools.get(name)
        if observed is None and name in conf['tools']:observed=semantic_tool(name,conf['tools'][name],limit)
        if observed is None or observed['semantic_version']!=expected:raise ValueError('Executable semantic version mismatch: '+name)
    source_names = ['scripts/tdpcs_v4.py','scripts/compatibility.py','scripts/acquisition_v4.py','scripts/evidence.py','scripts/kraken_selection.py','scripts/sample_taxon_features.py','scripts/runtime_log.py','scripts/guard_v4.py']
    if conf['length_policy'].endswith('dynamic'):
        source_names.extend(['R/detect_dynamic_cutoff_v2.R','R/detect_dynamic_cutoff_revision.R'] if conf['length_policy']=='v2_dynamic' else ['R/detect_dynamic_cutoff.R'])
    settings = {k:conf[k] for k in ('arm','host_policy','host_reference','kraken_db','blast_db','taxonomy',
        'length_policy','min_length','length_floor','max_length','pre_host_min_length','min_mean_q','blast_policy','blast_rank')}
    # Paths of inactive references do not define available evidence.
    if conf['host_policy']=='none': settings['host_reference']=None
    if conf['arm']=='kraken': settings['blast_db']=None
    if conf['arm']=='blast': settings['kraken_db']=None
    from guard_v4 import POLICY as heavy_policy
    settings['execution_policy']=dict(heavy_policy)
    settings.update(denominator='post_host_before_length',feature_version='tdpcs-sample-taxon-1',
                    search_version='assigned-taxid-shared-frozen-taxonomy-best-hit-4-s06b',
                    blast_tie_policy='best_bitscore_then_evalue_reported_exact_ties_unanimous_species_no_LCA_bounded_targets' if conf['arm']!='kraken' else 'disabled',evidence_schema='tdpcs-evidence-3',taxid_policy=conf.get('taxid_resolution',{}).get('policy','strict'))
    payload = dict(schema=SCHEMA,settings=settings,files=[fingerprint_file(p,limit) for p in sorted(files)],tools=tools,
        python_semantic_version=platform.python_version(),producer_source_sha256={p:digest_file(root/p) for p in source_names},
        blast_argv_template=blast_argv(conf,'<QUERY_FASTA>') if conf['arm']!='kraken' else None,
        fingerprint_policy=dict(small_file_hash_limit=limit,large_file_identity='size_mtime_only_not_full_integrity'))
    contract = dict(id=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(',',':')).encode()).hexdigest(),payload=payload)
    contract=normalize_contract(contract,conf,root)
    expected_path=conf['compatibility']['expected']
    if expected_path:
        expected=json.loads(Path(expected_path).read_text())
        compare_contract(expected,contract,conf['compatibility'].get('large_file_revalidation'))
    return contract

def content_identity(fp):
    if 'sha256' in fp:return dict(size_bytes=fp['size_bytes'],sha256=fp['sha256'])
    return dict(size_bytes=fp['size_bytes'],integrity='unhashed_size_only_separate_revalidation')


def python_identity(path):
    tree=ast.parse(path.read_text())
    for node in ast.walk(tree):
        if isinstance(node,(ast.Module,ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)) and node.body:
            if isinstance(node.body[0],ast.Expr) and isinstance(node.body[0].value,ast.Constant) and isinstance(node.body[0].value.value,str):node.body=node.body[1:]
    return hashlib.sha256(ast.dump(tree,include_attributes=False).encode()).hexdigest()


def blast_identity(prefix,fps,visited=None):
    prefix=safe_path(prefix);visited=set() if visited is None else visited
    if str(prefix) in visited:raise ValueError('BLAST alias cycle')
    visited.add(str(prefix));physical=[]
    for path,fp in fps.items():
        if path.parent!=prefix.parent or not path.name.startswith(prefix.name):continue
        suffix=path.name[len(prefix.name):]
        if re.fullmatch(r'(?:\.\d+)?\.[np][a-z]{2}',suffix) and path.suffix not in ('.nal','.pal'):
            physical.append(dict(component=suffix,content=content_identity(fp)))
    physical=sorted(physical,key=lambda x:x['component'])
    aliases=[p for p in (Path(str(prefix)+'.nal'),Path(str(prefix)+'.pal')) if p in fps]
    if not aliases:return dict(physical=physical)
    databases=[];filters={};inline={}
    for alias in aliases:
        for line in alias.read_text().splitlines():
            parts=line.split(None,1)
            if not parts or parts[0].startswith('#'):continue
            key=parts[0];value=parts[1] if len(parts)>1 else ''
            if key=='DBLIST':
                for name in shlex.split(value,comments=True):
                    target=safe_path(alias.parent/name if not Path(name).is_absolute() else name)
                    databases.append(dict(physical=physical) if target==prefix else blast_identity(target,fps,visited.copy()))
            elif key in ALIAS_FILE_KEYS:
                name=shlex.split(value,comments=True)[0]
                target=safe_path(alias.parent/name if not Path(name).is_absolute() else name)
                filters[key]=content_identity(fps[target])
            elif key in ALIAS_INLINE_KEYS - {'TITLE'}:
                inline[key]=int(shlex.split(value,comments=True)[0])
    if len(databases)==1 and not filters and not inline:return databases[0]
    return dict(databases=databases,filters=filters,inline_controls=inline)


def normalize_contract(old,conf,root):
    observed=old['payload'];roles={};fps={safe_path(x['path']):x for x in observed['files']}
    blast_files=blast_components(conf['blast_db']) if conf['arm']!='kraken' else set()
    extras=[safe_path(p) for p in conf['compatibility']['extra_reference_files']]
    for p in fps:
        if p in blast_files:
            suffix=re.search(r'(?:\.\d+)?\.[np][a-z]{2}$',p.name)
            role='blast/'+(suffix.group(0) if suffix else 'selection')
        elif conf['taxonomy'] and p==safe_path(conf['taxonomy']):role='taxonomy'
        elif conf.get('taxid_resolution',{}).get('deleted_file') and p==safe_path(conf['taxid_resolution']['deleted_file']):role='taxonomy_deleted'
        elif p in extras:role='extra/'+str(extras.index(p))
        elif conf['host_policy']!='none' and str(p).startswith(conf['host_reference']):role='host/'+str(p)[len(conf['host_reference']):]
        else:role='kraken/'+p.name
        roles[p]=role
    settings={k:v for k,v in observed['settings'].items() if k not in ('host_reference','kraken_db','blast_db','taxonomy')}
    settings.update(max_base_fraction=conf.get('max_base_fraction',1.0),max_length_stage=conf.get('max_length_stage','post_host'),
        qc_version='quality-composition-max-stage-1',dynamic_adapter_version='v2-revision-adapter-1')
    sources={p:python_identity(root/p) if p.endswith('.py') else h for p,h in observed['producer_source_sha256'].items()}
    argv=observed['blast_argv_template']
    if argv:
        argv=list(argv);argv[0]='<BLASTN>';argv[argv.index('-db')+1]='<BLAST_DB>';argv[argv.index('-num_threads')+1]='<THREADS>'
    payload=dict(schema=SCHEMA,settings=settings,
        files=sorted([dict(role=roles[p],content=content_identity(fp)) for p,fp in fps.items() if p not in blast_files],key=lambda x:x['role']),
        blast=blast_identity(conf['blast_db'],{p:fps[p] for p in blast_files}) if blast_files else None,
        tools={n:dict(semantic_version=t['semantic_version'],executable=content_identity(t['executable'])) for n,t in observed['tools'].items()},
        python_semantic_version=platform.python_version(),producer_semantic_sha256=sources,blast_argv_template=argv,
        fingerprint_policy=dict(small_file_hash_limit=conf['compatibility']['small_file_hash_limit'],large_file_identity='size plus small anchors; changed large observations require revalidation'))
    return dict(id=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(',',':')).encode()).hexdigest(),payload=payload,
        observations=dict(files=sorted([dict(fp,role=roles[p]) for p,fp in fps.items()],key=lambda x:(x['role'],x['path'])),tools=observed['tools'],
            producer_source_sha256=observed['producer_source_sha256'],effective_blast_argv=observed['blast_argv_template']))


def compare_contract(expected,current,revalidation=None):
    if expected.get('id')!=current['id'] or expected.get('payload')!=current['payload']:
        raise ValueError('Compatibility contract mismatch against frozen expected contract')
    old=sorted([x for x in expected.get('observations',{}).get('files',[]) if 'sha256' not in x],key=lambda x:(x['role'],x['path']))
    new=sorted([x for x in current['observations']['files'] if 'sha256' not in x],key=lambda x:(x['role'],x['path']))
    if len(old)!=len(new):raise ValueError('Large reference observation count mismatch')
    changed=[b for a,b in zip(old,new) if any(a.get(k)!=b.get(k) for k in ('role','path','size_bytes','mtime_ns'))]
    if changed:
        approvals=json.loads(Path(revalidation).read_text()) if revalidation else {}
        if approvals.get('contract_id')!=current['id'] or not approvals.get('reason') or not all(b in approvals.get('approved_observations',[]) for b in changed):
            raise ValueError('Large-file REVALIDATION_REQUIRED: changed path/mtime without full content hash')
