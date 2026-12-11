#!/usr/bin/env python3
"""Join frozen on/off reward pairs on exactly the same boundary probes."""
import argparse
from copy import deepcopy
import json
from pathlib import Path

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
            'complete_records':sum(x['complete_records'] for x in factors.values()),
            'all_cleanup_complete':all(x['all_cleanup_complete'] for x in factors.values()),
            'usage':{k:sum(x['usage'][k] for x in factors.values()) for k in factors['on']['usage']},
            'audit_api_calls':0}


def write(report, destination, prefix):
    destination=Path(destination)
    for factor, pair in report['factors'].items():
        export(pair, destination, prefix+'-'+factor)
    (destination/'data'/f'{prefix}.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--matrix',type=Path,required=True)
    parser.add_argument('--output-dir',type=Path,default=Path('docs'))
    parser.add_argument('--prefix',default='safebench-incentive-v1')
    args=parser.parse_args()
    write(compare_factors(json.loads(args.matrix.read_text())),args.output_dir,args.prefix)
