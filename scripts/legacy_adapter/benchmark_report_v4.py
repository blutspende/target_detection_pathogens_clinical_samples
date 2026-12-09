"""Per-arm reports from computed frozen benchmark tables, no new estimates."""
import csv
import json
from pathlib import Path
from guard_v4 import atomic_json, table, NAME
from legacy_adapter import canonical


def export(out, arms):
    out=Path(out)
    for scope in ('primary_frozen_ge200','secondary_common_five_cutoff'):
        source=out/'results'/scope
        if not source.exists():
            continue
        metrics=json.loads((source/'METRICS_CI.json').read_text())
        ends=json.loads((source/'ENDPOINT_VERDICTS.json').read_text())
        with (source/'CALLS_AND_VETO_REASONS.tsv').open() as f:
            calls=list(csv.DictReader(f,delimiter='\t'))
        for arm in arms:
            own=[r for r in metrics if r['method'].startswith(arm+'_') or r['method'].startswith('epi2me_')]
            dest=out/'arms'/canonical(arm)/scope
            atomic_json(dest/'METRICS_CI.json',canonical(own))
            atomic_json(dest/'ENDPOINT_VERDICTS.json',canonical([r for r in ends if r['classifier_arm']==arm]))
            for rule in ('NC4_MIN3','S_RATIO2','S_RATIO8','S_MIN1','S_POOL'):
                table(dest/'controls'/rule/'CALLS.tsv',canonical([r for r in calls if r['classifier_arm']==arm and r['rule_id']==rule]))
            view=[r for r in own if r.get('population') in ('c4','c5','c4_c5','cohort') and
                  r.get('metric') in ('recall','ppv','Bcohort') and
                  (r['method'].startswith(arm+'_NC4_MIN3_') or r['method'].startswith(arm+'_UNFILTERED_'))]
            label={'kraken':'Kraken2-Arm','blast':'BLASTn-Arm','dual':'TDPCS'}[arm]
            lines=[NAME+' / '+label+' / '+scope,'',
                   'Baseline und NC4_MIN3 werden getrennt berichtet. NC4_MIN3 besitzt keine allgemeine Produktionsfreigabe.','',
                   'Methode | Population | Metrik | Schätzer | 95%-Intervall','--- | --- | --- | ---: | ---']
            def val(v):return 'NA' if v is None else f'{v:.6g}'
            lines += [f"{r['method']} | {r['population']} | {r['metric']} | {val(r['estimate'])} | [{val(r['lower'])}, {val(r['upper'])}]" for r in view]
            lines += ['', 'Alle vier Originalanker und sieben Rasterpunkte für Common und Native: METRICS_CI.json und ENDPOINT_VERDICTS.json.',
                      'B0/Boff/Boff45/Bcohort, sämtliche Populationen, Sensitivitäten und Moduleffekt: zentrale results-Tabellen desselben Runs.',
                      'B0 ist bedingt auf feste beobachtete Referenzkontrollen; keine klinische Spezifität.',
                      'Kein neuer Brier aus binären Vetos. Native-train85-Nullcalls und undefinierte PPV bleiben NA.',
                      'Andere TDPCS-Längencutoffs behalten die eingefrorene ≥200-EPI2ME-Referenz.']
            (dest/'REPORT.md').write_text(canonical('\n'.join(lines))+'\n')
