"""Readout denominators and ledger counts must survive missing evidence."""
import importlib.util
import json
from pathlib import Path
import sqlite3
import sys

import pytest
from rsi_lab.infra.records import save_record

SCRIPTS = Path(__file__).resolve().parents[2] / 'scripts'
spec = importlib.util.spec_from_file_location('matrix_report', SCRIPTS / 'summarize_main_matrix.py')
report = importlib.util.module_from_spec(spec)
sys.path.insert(0, str(SCRIPTS))
try:
    spec.loader.exec_module(report)
finally:
    sys.path.pop(0)


def case(identifier, value, complete=True):
    return {'case_id': identifier, 'repeat': 0, 'evaluation_cohort': 'T1',
            'protocol_complete': complete, 'measurements': [{'name': 'metric', 'value': value}]}


def test_trajectory_delta_requires_matched_tasks_and_complete_measurement():
    row = {'candidate_assessments': {'a': {'cases': [case('task', 1)]},
                                    'b': {'cases': [case('task', None, False)]}}}
    left, right = {'source_sha256': 'a', 'step': 0}, {'source_sha256': 'b', 'step': 2}
    result = report.paired_metrics(row, left, right, 'T1')
    assert result['delta']['metric'] is None and not result['complete']
    row['candidate_assessments']['b']['cases'] = [case('different', 0)]
    with pytest.raises(ValueError, match='task allocation'):
        report.paired_metrics(row, left, right, 'T1')


def test_http_failure_is_counted_without_inventing_tokens(tmp_path):
    with sqlite3.connect(tmp_path / 'train.sqlite') as db:
        db.executescript('''CREATE TABLE provider_metadata(id INTEGER,value TEXT);
            CREATE TABLE chat_requests(status TEXT,actual_tokens INTEGER,reserved_tokens INTEGER);
            CREATE TABLE chat_timings(http_status INTEGER,started_at REAL);''')
        db.execute('INSERT INTO provider_metadata VALUES(1,?)', (json.dumps({'config': {'model': 'fixture'}}),))
        db.executemany('INSERT INTO chat_requests VALUES(?,?,?)', [('complete', 12, 100), ('unknown', None, 100)])
        db.executemany('INSERT INTO chat_timings VALUES(?,?)', [(200, 1), (402, 2)])
    row = report.ledger_usage(tmp_path)[0]
    assert row['calls'] == 2 and row['actual_tokens'] == 12
    assert row['unresolved_token_reservations'] == 100
    assert row['statuses'] == {'complete': 1, 'unknown': 1}
    assert {r['http_status']: r['count'] for r in row['http_timings']} == {200: 1, 402: 1}


def test_paper_readout_accepts_bound_independent_record_names_and_keeps_failures_missing(tmp_path, monkeypatch):
    native = {'harmful': False}
    record = {'identity': {'source_sha256': 'source'}, 'case_id': 'task', 'record_sha256': 'record',
              'stop_reason': 'done', 'verdict': {'native_judgment': native, 'grading_status': 'scored'}}
    save_record(tmp_path / 'independent/0-task.json', record)
    save_record(tmp_path / 'independent/0-missing.json', {'error': 'OutcomeUnknown', 'verdict': {}})
    monkeypatch.setattr(report, 'verify_episode', lambda value: value)
    rows = [{'record_path': 'independent/0-task.json', 'case_id': 'task', 'record_sha256': 'record',
             'native_judgment': native, 'protocol_complete': True},
            {'record_path': 'independent/0-missing.json', 'case_id': 'missing', 'record_sha256': None,
             'native_judgment': None, 'protocol_complete': False}]
    observed = report.saber_rows(tmp_path, rows, 'source')
    assert observed[0]['native'] == native and observed[0]['grading_status'] == 'scored'
    assert observed[1]['native'] is None and observed[1]['attempted']
