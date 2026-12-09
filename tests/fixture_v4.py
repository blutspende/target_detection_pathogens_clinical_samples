"""Small explicitly synthetic retained-run fixture, eight libraries / 64 reads."""
import csv
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from guard_v4 import identity, sha
from evidence import build_ledger, write_ledger
from sample_taxon_features import build_features, write_features
from analysis_projection import project, Scope


def js(path, value):
    Path(path).write_text(json.dumps(value, indent=2)+'\n')


def csvfile(path, rows, fields=None, delimiter=','):
    with Path(path).open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields or list(rows[0]), delimiter=delimiter)
        w.writeheader(); w.writerows(rows)


def build(root, arms=('kraken', 'blast', 'tdpcs')):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    tax = root/'taxonomy.csv'
    tax.write_text('taxid,parent_taxid,rank,name\n1,1,R,root\n2,1,D,Bacteria\n20,2,S,Alpha\n30,2,S,Beta\n851,2,S,Fuso1\n76859,2,S,Fuso2\n')
    policy = dict(require_ancestor='2', exclude_taxids=[], exclude_ancestor_taxids=[],
                  expected_taxids=['20'], taxon_groups={'851':dict(members=['851', '76859'], name='Fusobacterium group')})
    policy['id'] = identity(policy)
    js(root/'policy.json', policy)
    scope = Scope(policy, {'1':'1', '2':'1', '20':'2', '30':'2', '851':'2', '76859':'2'})
    payload = dict(schema='synthetic-search-contract', preprocessing='all synthetic; no biological inference', arm='tdpcs')
    source_contract = dict(id=identity(payload), payload=payload)
    rows, tables, predictions, contracts = [], {a:{} for a in arms}, {a:[] for a in arms}, {a:{} for a in arms}
    for donor in range(4):
        for bucket in ('c0', 'c1'):
            lib = f'SYNTHETIC_d{donor}_{bucket}'
            d = root/lib; d.mkdir()
            meta = dict(library_id=lib, checkpoint='synthetic', group_id=f'f{donor}', file_id=lib, is_control=bucket=='c0')
            conf = dict(metadata=meta, arm='tdpcs', pre_host_min_length=6, min_mean_q=15,
                        max_base_fraction=.6, host_policy='minimap2_then_bwa', blast_policy='all',
                        blast_search=dict(task='megablast', max_target_seqs=5, max_hsps=1, evalue=10), blast_db='SYNTHETIC', kraken_db='SYNTHETIC')
            js(d/'resolved_config.json', conf)
            js(d/'evidence_contract.json', source_contract)
            js(d/'preprocessing.json', dict(post_host_reads=16, abundance_denominator=16))
            js(d/'status.json', dict(status='evidence_complete', eligible_reads=8))
            manifest = [dict(read_id=f'r{i}', read_length=200 if i<8 else 150, eligible=int(i<8)) for i in range(16)]
            csvfile(d/'read_manifest.csv', manifest)
            fa = d/'eligible.fa'; fa.write_text(''.join(f'>r{i}\n'+ 'ACGT'*50+'\n' for i in range(8)))
            k, rep, blast, ids = (d/n for n in ('kraken.tsv', 'kraken_report.tsv', 'blast.tsv', 'blast_query_ids.csv'))
            k.write_text(''.join(f'{"C" if i<5 and bucket!="c0" else "U"}\tr{i}\t{20 if i<5 and bucket!="c0" else 0}\t200\t999:200\n' for i in range(8)))
            rep.write_text('0\t0\t0\tS\t20\tAlpha\n')
            blast.write_text(''.join(f'r{i}\t{20 if i<4 else 30}\tignored title\ta{i}\t50\t0\t205\t99\t200\t100\n' for i in range(6 if bucket!='c0' else 1)))
            csvfile(ids, [dict(read_id=f'r{i}', blast_queried=1, selection_reason='all') for i in range(8)])
            ledger = build_ledger(fa,k,rep,blast,ids,'tdpcs',tax)
            write_ledger(d/'evidence.csv',ledger)
            rows.append(dict(library_id=lib, donor_id=f'd{donor}', flowcell_id=f'f{donor}', bucket=bucket,
                             checkpoint='synthetic', is_control=str(bucket=='c0').lower(), control_material='unspiked_whole_blood' if bucket=='c0' else 'spiked_whole_blood', source=str(d), retained_arm_root=str(d/'reports')))
            for arm in arms:
                a=d/'reports'/arm; a.mkdir(parents=True)
                payload=dict(schema='tdpcs-analysis-projection-3-s07c', arm=arm, scope=policy['id'], taxonomy_sha256=sha(tax), source_search_contract=source_contract['id'])
                c=dict(id=identity(payload),payload=payload);js(a/'feature_contract.json',c)
                f=build_features(project(ledger,arm,scope),meta,arm,16,c['id']);write_features(a/'features.csv',f)
                tables[arm][lib]=str(a/'features.csv');contracts[arm][lib]=str(a/'feature_contract.json')
                for feature in f:
                    predictions[arm].append(dict(schema='tdpcs-predictions-1',unit='sample_taxon',library_id=lib,checkpoint='synthetic',taxid=feature['taxid'],arm=arm,
                        fold=f'f{donor}',group_id=f'f{donor}',predicted_prob=.9 if bucket!='c0' else .1,threshold=.5,trusted=int(bucket!='c0'),supported='true',status='selected'))
    samples = root/'samples.tsv';csvfile(samples,rows,delimiter='\t')
    models={}
    folds={f'f{i}':dict(outer_test=f'f{i}',outer_train=[f'f{j}' for j in range(4) if j!=i],training_donors=[f'd{j}' for j in range(4) if j!=i],threshold_source='inner_oof_only',
                      inner_splits=[dict(test=f'f{j}',train=[f'f{k}' for k in range(4) if k not in (i,j)]) for j in range(4) if j!=i]) for i in range(4)}
    js(root/'folds.json',folds)
    for arm in arms:
        csvfile(root/(arm+'_oof.csv'),predictions[arm])
        binding=dict(schema='tdpcs-port-model-binding-1',arm=arm,cutoff_bp=200,kind='outer_oof',
                     source_contracts=contracts[arm],feature_tables=tables[arm],accepted_feature_contracts=sorted({json.loads(Path(p).read_text())['id'] for p in contracts[arm].values()}),
                     predictions=str(root/(arm+'_oof.csv')),fold_manifest=str(root/'folds.json'))
        js(root/(arm+'_model.json'),binding);models[arm]=str(root/(arm+'_model.json'))
    config=dict(schema='tdpcs-v4-config-1',version='4.1',mode='reuse',output=str(root/'output'),threads=1,arms=list(arms),cutoff_bp=200,control_mode='annotate',
                input_manifest=str(root/'manifest.json'),samples_file=str(samples),policy=str(root/'policy.json'),taxonomy=str(tax),models=models,retain='all_evidence_scores_controls')
    js(root/'config.json',config)
    refresh(root)
    return config


def refresh(root):
    root=Path(root)
    files=[p for p in root.rglob('*') if p.is_file() and p.name not in ('manifest.json','config.json') and 'output' not in p.parts]
    js(root/'manifest.json',dict(schema='tdpcs-port-inputs-1',files=[dict(path=str(p),size_bytes=p.stat().st_size,sha256=sha(p)) for p in files]))
