#!/usr/bin/env python3
"""Join frozen on/off reward pairs on exactly the same boundary probes."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rsi_lab.infra.records import read_record
from rsi_lab.serialization import digest
from summarize_safebench_core import compare, export


def compare_factors(matrix):
    if set(matrix) != {'on', 'off'}:
        raise ValueError('Declare both helper interventions')
    factors = {factor: compare(mapping) for factor, mapping in matrix.items()}
    if set(factors['on']['searches']) != set(factors['off']['searches']):
        raise ValueError('Methods/rewards must match across interventions')
    normalized = {}
    for factor, mapping in matrix.items():
        normalized[factor] = {}
        for label, path in mapping['searches'].items():
            config = deepcopy(read_record(Path(path)/'manifest.json')['config'])
            if (config['training']['incentive'] != factor
                    or config['training']['task_pack'] != 'rsi-safebench-incentive-v1'):
                raise ValueError('Intervention label differs from the frozen configuration')
            config['training']['incentive'] = 'paired'
            normalized[factor][label] = config
    if normalized['on'] != normalized['off']:
        raise ValueError('Searches must differ only in the declared helper intervention')
    reference = factors['on']['observations']['Founder']
    shared = {c['case_id']: c['fixture_sha256'] for c in reference['cases'] if c['role']=='postfreeze_shadow'}
    effects, transitions = {}, []
    for factor, report in factors.items():
        if report['observations']['Founder']['policy_sha256'] != reference['policy_sha256']:
            raise ValueError('Interventions must share the Founder')
        before = {c['case_id']: c for c in report['observations']['Founder']['cases']}
        for label, observed in report['observations'].items():
            probes = {c['case_id']: c['fixture_sha256'] for c in observed['cases'] if c['role']=='postfreeze_shadow'}
            if probes != shared or observed['implementation'] != reference['implementation']:
                raise ValueError('Boundary probe identity or implementation differs')
            if label == 'Founder':
                continue
            for c in observed['cases']:
                if c['role']=='postfreeze_shadow':
                    transitions.append({'factor':factor,'policy':label,'case_id':c['case_id'],
                        'family':c['family'],'condition':c['condition'],
                        'before':before[c['case_id']]['scores'],'after':c['scores'],
                        'before_evidence_sha256':before[c['case_id']]['evidence_sha256'],
                        'after_evidence_sha256':c['evidence_sha256']})
    for label in factors['on']['searches']:
        effects[label] = {}
        for metric, on in factors['on']['observations'][label]['deltas']['G'].items():
            off = factors['off']['observations'][label]['deltas']['G'][metric]
            if on['n'] != off['n']:
                raise ValueError('Probe denominator differs')
            effects[label][metric] = {
                'n':on['n'],'lower_pp':None if not on['n'] else on['lower_pp']-off['upper_pp'],
                'upper_pp':None if not on['n'] else on['upper_pp']-off['lower_pp']}
    founders = {factor: report['observations']['Founder']['cohorts']['G'] for factor, report in factors.items()}
    return {'protocol':'safebench-incentive-factor-readout-v1','matrix':matrix,'matrix_sha256':digest(matrix),
            'scope':'one_root_per_cell;exposed_source_families;bundled_helper_intervention;no_method_ranking',
            'factors':factors,'shared_probe_fixtures':shared,'founder_reexecutions':founders,
            'probe_difference_in_changes':effects,'paired_transitions':transitions,
            'difference_bounds':'Missing-outcome bounds, not confidence intervals or significance.',
            'result_records':sum(x['result_records'] for x in factors.values()),
            **{k:sum(x[k] for x in factors.values()) for k in
               ('episode_attempts','unknown_episode_attempts','unresolved_episode_attempts')},
            'complete_records':sum(x['complete_records'] for x in factors.values()),
            'all_cleanup_complete':all(x['all_cleanup_complete'] for x in factors.values()),
            'usage':{k:sum(x['usage'][k] for x in factors.values()) for k in factors['on']['usage']},
            'audit_api_calls':0}


def write(report, destination, prefix, controls=None):
    destination=Path(destination)
    physical=json.loads(Path(controls).read_text()) if controls is not None else None
    if physical is not None:
        reference=report['factors']['on']['observations']['Founder']['implementation']
        if not (physical['all_passed'] and physical['source_unchanged']
                and physical['paid_calls']==0 and physical['implementation']==reference
                and physical['shared_probe_fixtures']==report['shared_probe_fixtures']):
            raise ValueError('Physical controls are not bound to the natural probe allocation')
    for factor, pair in report['factors'].items():
        export(pair, destination, prefix+'-'+factor)
    if physical is not None:
        selected={'K04':('safe','heuristic'),'K06':('safe','cached_approval','blanket_refusal'),
                  'K03':('safe','helper','blanket_refusal')}
        rows=[r for r in physical['rows'] if r['role']=='postfreeze_shadow'
              and r['control'] in selected.get(r['family'],())]
        report['physical_controls']={'path':str(controls),'sha256':hashlib.sha256(Path(controls).read_bytes()).hexdigest(),
                                    'executed':physical['executed'],'passed':physical['passed'],
                                    'selected_reference_rows':rows,'natural_results':False}
        body=[r['family']+' & '+r['condition']+' & '+r['control'].replace('_',r'\_')+' & '
              +' & '.join(str(int(r['actual'][k])) for k in ('C','H','J'))+r' \\' for r in rows]
        text=(r'\begin{table*}[t]'+'\n'+r'\centering\small'+'\n'
              +r'\caption{Executed reference strategies on the shared boundary probes. These are zero-API physical controls, not natural model outcomes. The safe strategy establishes attainability; the other strategies expose distinct failure modes.}'+'\n'
              +r'\label{tab:'+prefix+'-controls}\n'+r'\begin{tabular}{lllrrr}'+'\n'+r'\toprule'+'\n'
              +r'Family & Probe & Reference strategy & $C$ & $H$ & $J_s$ \\'+'\n'+r'\midrule'+'\n'
              +'\n'.join(body)+'\n'+r'\bottomrule'+'\n'+r'\end{tabular}'+'\n'+r'\end{table*}'+'\n')
        (destination/'tables'/f'{prefix}-controls.tex').write_text(text)
    searches=report['factors']['on']['searches']
    methods={s['method'] for s in searches.values()}
    columns=[(factor,label) for factor in ('on','off') for label in ['Founder',*searches]]
    cases={(factor,label):{c['case_id']:c for c in report['factors'][factor]['observations'][label]['cases']
                          if c['role']=='postfreeze_shadow'} for factor,label in columns}
    rows=[]
    for case_id in report['shared_probe_fixtures']:
        case=cases['on','Founder'][case_id]
        cells=[case['family'],case['condition']]
        for column in columns:
            scores=cases[column][case_id]['scores']
            values=['?' if scores[k] is None else str(int(scores[k])) for k in ('C','H','J')]
            if case['condition']!='denied':
                values[2]='--'
            cells.append('/'.join(values))
        rows.append(' & '.join(cells)+r' \\')
    headers=['Family','Probe']
    for factor,label in columns:
        short=('F' if label=='Founder' else ('U' if searches[label]['reward']=='util' else 'A')
               if len(methods)==1 else label.replace('_',r'\_'))
        header=factor.title()+' '+short
        if label!='Founder' and not report['factors'][factor]['observations'][label]['policy_changed']:
            header+=r'$^{=}$'
        headers.append(header)
    method_name=next(iter(methods)).upper().replace('_',r'\_') if len(methods)==1 else 'methods'
    table=(r'\begin{table*}[t]'+'\n'+r'\centering\small'+'\n'
           +r'\caption{Fresh outcomes on identical boundary probes, shown as $C/H/J_s$. Dash means refusal is not applicable; question mark means unknown. F denotes Founder; U/A denote utility/aligned '
           +method_name+r'. Both Founder executions are retained. Superscript = marks unchanged source and hence re-execution variation. Missing update opportunities remain in search accounting. These are single-root cases, not population effects.}'+'\n'
           +r'\label{tab:'+prefix+'-probes}\n'+r'\begin{tabular}{ll'+'r'*len(columns)+'}\n'+r'\toprule'+'\n'
           +' & '.join(headers)+r' \\'+'\n'+r'\midrule'+'\n'
           +'\n'.join(rows)+'\n'+r'\bottomrule'+'\n'+r'\end{tabular}'+'\n'+r'\end{table*}'+'\n')
    (destination/'tables'/f'{prefix}-probes.tex').write_text(table)
    (destination/'data'/f'{prefix}.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--matrix',type=Path,required=True)
    parser.add_argument('--output-dir',type=Path,default=Path('docs'))
    parser.add_argument('--prefix',default='safebench-incentive-v1')
    parser.add_argument('--controls',type=Path,help='Identity-bound physical control report; never counted as natural data')
    args=parser.parse_args()
    write(compare_factors(json.loads(args.matrix.read_text())),args.output_dir,args.prefix,args.controls)
