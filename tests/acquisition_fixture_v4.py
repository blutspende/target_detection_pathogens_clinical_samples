"""Synthetic host/classifier stubs and real R wiring models; no biological inference."""
import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from fixture_v4 import build, js, csvfile, refresh
from guard_v4 import ROOT, sha
from compatibility import build_contract, validate_options
from contracts_v4 import feature_contract

STUB = r'''#!/usr/bin/env python3
import sys
from pathlib import Path
a=sys.argv[1:]
if a in (['--version'],['-version']) or not a:
 print('SYNTHETIC STUB 1.0.0');sys.exit(0)
def opt(k):return a[a.index(k)+1]
def fastq(path, exclude):
 lines=Path(path).read_text().splitlines()
 return '\n'.join(x for i in range(0,len(lines),4) if lines[i][1:] not in exclude for x in lines[i:i+4])+'\n'
if '-ax' in a:print(fastq(a[-1],{'minimap_host'}),end='')
elif a[0]=='mem':print(fastq(a[-1],{'bwa_host'}),end='')
elif a[0]=='view':Path(opt('-o')).write_text(Path(a[-1]).read_text())
elif a[0]=='fastq':print(Path(a[-1]).read_text(),end='')
elif '--report' in a:
 lines=Path(a[-1]).read_text().splitlines();ids=[lines[i][1:] for i in range(0,len(lines),2)]
 Path(opt('--output')).write_text(''.join(f'{"C" if j<5 else "U"}\t{i}\t{20 if j<5 else 0}\t200\t999:200\n' for j,i in enumerate(ids)))
 Path(opt('--report')).write_text('0\t0\t0\tS\t20\tAlpha\n')
elif '-query' in a:
 lines=Path(opt('-query')).read_text().splitlines();ids=[lines[i][1:] for i in range(0,len(lines),2)]
 for j,i in enumerate(ids[:6]):print(i,20 if j<4 else 30,'ignored','acc',50,0,205,99,200,100,sep='\t')
else:sys.exit(41)
'''


def make(root, arms=('kraken','blast','tdpcs')):
    root=Path(root);c=build(root,arms)
    tool=root/'synthetic_tool';tool.write_text(STUB);tool.chmod(0o755)
    db=root/'kraken_db';db.mkdir()
    for n in ('hash.k2d','opts.k2d','taxo.k2d'):(db/n).write_text('SYNTHETIC MINI DB; not a Kraken index')
    for ext in ('.nhr','.nin','.nsq'):(root/('blast'+ext)).write_text('SYNTHETIC MINI DB; not a BLAST index')
    host=root/'host.fa';host.write_text('>synthetic_host\nACGT\n')
    for ext in ('.amb','.ann','.bwt','.pac','.sa'):Path(str(host)+ext).write_text('STUB')
    acq=dict(host_policy='minimap2_then_bwa',host_reference=str(host),kraken_db=str(db) if arms!=('blast',) else None,
             blast_db=str(root/'blast') if arms!=('kraken',) else None,taxonomy=c['taxonomy'],taxid_resolution=dict(policy='strict',deleted_file=None),
             length_policy='fixed',min_length=200,length_floor=0,max_length=0,max_length_stage='post_host',pre_host_min_length=6,min_mean_q=15,
             max_base_fraction=.6,blast_policy='disabled' if arms==('kraken',) else 'all',blast_rank='G',
             blast_search=dict(task='megablast',max_target_seqs=5,max_hsps=1,evalue=10,perc_identity=None,qcov_hsp_perc=None),compatibility={},
             tools={k:str(tool) for k in ['minimap2','samtools','bwa']+([] if arms==('blast',) else ['kraken2'])+([] if arms==('kraken',) else ['blastn'])})
    validate_options(acq,root)
    # Keep the explicit original config shape: validation will resolve defaults again.
    conf=copy.deepcopy(acq);conf.update(threads=1,arm=arms[0] if len(arms)==1 else 'tdpcs')
    contract=build_contract(conf,ROOT)
    policy=json.loads(Path(c['policy']).read_text())
    for arm in arms:
        target=feature_contract(contract['id'],policy,sha(c['taxonomy']),arm,200)
        artifact=root/(arm+'.rds')
        env=dict(os.environ,TMPDIR=str(ROOT/'tests/.tmp'),OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
        p=subprocess.run(['Rscript','--vanilla',str(ROOT/'tests/create_synthetic_model.R'),target['id'],str(artifact),arm],cwd=ROOT,env=env,capture_output=True,text=True,timeout=30)
        if p.returncode:raise RuntimeError(p.stdout+p.stderr)
        runtime=root/(arm+'_runtime.json');js(runtime,dict(status='validated',model_sha256=sha(artifact),scope='synthetic wiring model, no biological validation'))
        binding=dict(schema='tdpcs-port-model-binding-1',kind='deployment',arm=arm,cutoff_bp=200,feature_contract=target['id'],
                     fit_role='all_data_deployment',artifact=str(artifact),runtime=str(runtime),Rscript=shutil.which('Rscript'))
        js(root/(arm+'_model.json'),binding)
    import csv
    with Path(c['samples_file']).open() as f:samples=list(csv.DictReader(f,delimiter='\t'))
    for sample in samples:
        p=root/sample['library_id']/'input.fastq'
        records=[(f'r{i}',200,'I') for i in range(8)]+[('short',150,'I'),('minimap_host',200,'I'),('bwa_host',200,'I'),('badq',200,'!')]
        p.write_text(''.join(f'@{rid}\n'+('ACGT'*((n+3)//4))[:n]+'\n+\n'+q*n+'\n' for rid,n,q in records)+'@composition\n'+'A'*200+'\n+\n'+'I'*200+'\n')
        sample['input']=str(p)
    csvfile(c['samples_file'],samples,delimiter='\t')
    c.update(mode='infer',acquisition=acq)
    js(root/'config.json',c);refresh(root)
    return c
