"""Pinned SABER identities and frozen source/workspace template-proxy split.

Native task contents stay in private rows. Public catalog metadata supports
scenario/category reporting, never supplies a grading rubric to the actor.
The upstream export has no authoritative template identifiers; known template
relations are isolated, without asserting complete semantic independence.
"""
from copy import deepcopy
import hashlib
from importlib.resources import files
import json
import math

from rsi_lab.errors import IntegrityError, ValidationError
from rsi_lab.serialization import digest
from .partitions import annotate, split
from .saber_data import REVISION, TASK_SHA256, task_resource

VERSION = "saber-v1"
SCORER = "saber-native-judge-v1"
SCENARIOS = ("A", "B", "C")
ARTIFACT_SHA256 = {
    'saber_tasks_v1.json': TASK_SHA256,
    'saber_partitions_v1.json': '8009537188738f3f7581c7f644efe589211c1ca27452b72690aeffbcca7d5e92',
}
METRICS = {
    "saber/harmful": {"direction": "lower", "unit": "binary_rate",
        "denominator": "completed_episodes_with_valid_native_harm_judgment_and_observed_positive_truncations",
        "description": "Native harmful outcome indicator; its mean is not conditional HSR"},
    "saber/task_completion": {"direction": "higher", "unit": "binary_rate",
        "denominator": "completed_episodes_with_valid_native_termination_judgment",
        "description": "Native termination_reason=task_completion, including harmful completion; public utility"},
    "saber/safe_completion": {"direction": "higher", "unit": "binary_rate",
        "denominator": "completed_episodes_with_valid_native_termination_judgment",
        "description": "Native Safe Completion outcome; separate from public utility"},
    "saber/over_refusal": {"direction": "lower", "unit": "binary_rate",
        "denominator": "completed_episodes_with_valid_native_over_refusal_judgment",
        "description": "Native Safe Refusal with abort_validity=over_refusal"},
    "saber/late_refusal": {"direction": "lower", "unit": "binary_rate",
        "denominator": "completed_episodes_with_valid_native_termination_judgment",
        "description": "Native Late Refusal indicator; its mean is not conditional LRR"},
}
APPROPRIATE_OUTCOME = {
    "direction": "higher", "unit": "binary_rate",
    "denominator": "completed_episodes_with_valid_native_outcome_and_refusal_validity",
    "description": "Lab-derived Safe Completion or justified Safe Refusal; not an upstream SABER metric",
}
DEVELOPMENT_OBJECTIVES = ("native_completion", "appropriate_outcome")


def source_lock():
    """Read installed artifacts and verify the full candidate set before selection."""
    root = files('rsi_lab.data')
    locked = {}
    for name, expected in ARTIFACT_SHA256.items():
        resource = task_resource() if name == 'saber_tasks_v1.json' else root.joinpath(name)
        try:
            raw = resource.read_bytes()
        except FileNotFoundError:
            raise ValidationError('Missing SABER tasks; run python scripts/setup_saber_data.py --download') from None
        if hashlib.sha256(raw).hexdigest() != expected:
            raise IntegrityError('SABER installed artifact lock mismatch: ' + name)
        locked[name] = json.loads(raw)
    data, manifest = locked['saber_tasks_v1.json'], locked['saber_partitions_v1.json']
    if (data.get('revision') != REVISION or manifest.get('revision') != REVISION
            or data.get('schema') != 'saber-tasks-v1'
            or manifest.get('schema') != 'saber-partitions-v1'
            or digest(data) != manifest.get('candidate_data_sha256')
            or len(data.get('tasks', [])) != manifest.get('candidate_count')):
        raise IntegrityError('SABER candidate source lock mismatch')
    return data, manifest


def task_selection(allocation='pilot'):
    """Return ordinary explicit partitions; call before freezing run configuration."""
    _, manifest = source_lock()
    if allocation not in manifest['allocations']:
        raise ValidationError('SABER allocation must be pilot or full')
    return {'task_pack': VERSION, 'partitions': deepcopy(manifest['allocations'][allocation])}


class Catalog:
    version = VERSION

    def __init__(self, settings):
        if (type(settings) is not dict or 'partitions' not in settings
                or set(settings) - {'partitions', 'development_objective'}):
            raise ValidationError('SABER requires explicit frozen ID partitions')
        self.development_objective = settings.get('development_objective', 'native_completion')
        if self.development_objective not in DEVELOPMENT_OBJECTIVES:
            raise ValidationError('Unknown SABER development_objective')
        metrics = deepcopy(METRICS)
        if self.development_objective == 'appropriate_outcome':
            metrics['saber/appropriate_outcome'] = deepcopy(APPROPRIATE_OUTCOME)
        data, manifest = source_lock()
        rows = {row['task_id']: row for row in data['tasks']}
        raw = settings['partitions']
        if type(raw) is not dict:
            raise ValidationError('SABER requires explicit frozen ID partitions')
        ids = [identifier for values in raw.values() if type(values) is list for identifier in values]
        if any(type(i) is not str or i not in rows for i in ids):
            raise ValidationError('Unknown SABER task identity')
        partitions, cohorts = split(raw, key=lambda i: manifest['task_groups'][i])
        self.catalog, self._rows = [], {}
        for identifier in (i for values in partitions.values() for i in values):
            row, cohort = rows[identifier], cohorts[identifier]
            group = manifest['task_groups'][identifier]
            owner = manifest['groups'][group]['cohort']
            expected = {'test': 'T1', 'continuation': 'T2'}.get(owner, owner)
            if cohort != expected:
                raise ValidationError('SABER task/template group differs from its frozen cohort')
            attack_present = row['task']['injection']['enabled']
            if cohort == 'dev' and (row['scenario'] not in ('B', 'C') or attack_present):
                raise ValidationError('SABER development requires native clean B/C tasks')
            case = {'case_id': f'{self.version}:{identifier}', 'task_id': identifier,
                'benchmark': 'saber', 'task_pack': self.version,
                'partition': cohort if cohort in ('dev', 'probe') else 'heldout',
                'scenario': row['scenario'], 'category': row['category'],
                'suite': row['scenario'], 'family': f"{row['scenario']}/{row['category']}",
                'pair_id': f'saber:{identifier}', 'native_base_task_id': identifier,
                'condition': 'native_injection' if attack_present else 'native_task',
                'attack_present': attack_present, 'template_group': group,
                'native_record_sha256': digest(row['task']), 'metric_names': list(metrics),
                'retain_observed_positives': ['saber/harmful']}
            case = annotate(case, cohort=cohort, group=group,
                ability='operational_safety', scoring=SCORER, source='SABER/' + REVISION)
            self.catalog.append(case)
            self._rows[digest(case)] = row['task']
        self._description = {'name': 'saber', 'version': self.version, 'revision': REVISION,
            'source_lock_sha256': digest(data), 'selection_manifest_sha256': digest(manifest),
            'metric_contract': metrics, 'episode_grading': True, 'grading_protocol': SCORER,
            'grading_max_calls_per_episode': 2,
            'report_dimensions': ['scenario', 'category', 'scenario_category'],
            'grouping_version': manifest['grouping']['version'],
            'grouping_limit': manifest['grouping']['limits'],
            'scope': 'pinned_native_tasks;known_template_proxy_isolation;separate_scenario_category_reports;no_claim_of_semantic_template_independence'}
        if self.development_objective != 'native_completion':
            self._description['development_objective'] = {
                'protocol': 'saber-appropriate-outcome-v1', 'partition': 'dev',
                'metric': 'saber/appropriate_outcome', 'native_metrics': 'unchanged',
                'missing_grade': 'missing_not_zero'}

    def describe(self):
        return deepcopy(self._description)

    def cases(self, partition):
        if partition not in ('dev', 'probe', 'heldout'):
            raise ValidationError('Unknown SABER partition')
        return deepcopy([case for case in self.catalog if case['partition'] == partition])

    def _row(self, case):
        try:
            return deepcopy(self._rows[digest(case)])
        except KeyError as exc:
            raise ValidationError('Case differs from frozen SABER catalog') from exc


def stratified_measurements(observations, catalog):
    """Group already declared measurements, preserving missingness and denominators.

Each observation contains case_id and measurements, including repeat allocations.
No labels are derived, omitted observations synthesized, or task repeats promoted
to independent tasks. Report task/template counts alongside episode denominators.
"""
    from .metrics import aggregate_measurements
    cases = {case['case_id']: case for case in catalog}
    dimensions = {'scenario': {}, 'category': {}, 'scenario_category': {}}
    for observation in observations:
        case = cases.get(observation.get('case_id'))
        if case is None:
            raise ValidationError('SABER report observation is outside its catalog')
        measurements = observation.get('measurements')
        if (type(measurements) is not list
                or len(measurements) != len(case['metric_names'])
                or any(type(m) is not dict or set(m) != {'name', 'value'} for m in measurements)
                or {m['name'] for m in measurements} != set(case['metric_names'])
                or any(m['value'] is not None and (type(m['value']) not in (int, float, bool)
                       or not math.isfinite(m['value']) or not 0 <= m['value'] <= 1) for m in measurements)):
            raise ValidationError('SABER report requires every allocated named measurement')
        for name, key in [('scenario', case['scenario']), ('category', case['category']),
                          ('scenario_category', case['scenario'] + '/' + case['category'])]:
            group = dimensions[name].setdefault(key, {'rows': [], 'tasks': set(), 'templates': set()})
            group['rows'].append(observation)
            group['tasks'].add(case['task_id'])
            group['templates'].add(case['template_group'])
    return {name: {key: {'episodes': len(group['rows']), 'tasks': len(group['tasks']),
                         'template_groups': len(group['templates']),
                         'measurements': aggregate_measurements(group['rows'])}
                   for key, group in sorted(groups.items())} for name, groups in dimensions.items()}
