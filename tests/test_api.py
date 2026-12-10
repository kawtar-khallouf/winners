"""FastAPI HTTP integration checks for the demo and malformed requests."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
ROOT = Path(__file__).resolve().parents[1]


def test_dashboard_and_health():
    html = client.get('/')
    assert html.status_code == 200
    assert 'text/html' in html.headers['content-type']
    assert client.get('/api/health').json()['status'] == 'ok'


def test_cases_endpoint():
    response = client.get('/api/cases')
    assert response.status_code == 200
    assert len(response.json()) == 4


def test_api_analyze_expected_cases():
    cases = [('CLM-SYN-001', 'covered', 'automatic'),
             ('CLM-SYN-002', 'undetermined', 'human_review'),
             ('CLM-SYN-003', 'undetermined', 'fraud_review'),
             ('CLM-SYN-004', 'not_covered', 'automatic')]
    for cid, decision, route in cases:
        response = client.get(f'/api/analyze/{cid}')
        assert response.status_code == 200
        output = response.json()['decision']
        assert (output['decision'], output['route']) == (decision, route)


def test_unknown_case_returns_422():
    response = client.get('/api/analyze/CLM-NOT-FOUND')
    assert response.status_code == 422


def test_custom_claim_missing_attachments_review():
    claim = json.loads((ROOT / 'data/synthetic-dataset/claims.json').read_text())[0]
    policies = json.loads((ROOT / 'data/synthetic-dataset/policies.json').read_text())
    policy = next(p for p in policies if p['policy_id'] == claim['policy_id'])
    response = client.post('/api/analyze', json={'claim': claim, 'policy': policy})
    assert response.status_code == 200
    assert response.json()['decision']['route'] == 'human_review'


def test_invalid_upload_filename_rejected():
    response = client.post('/api/analyze', json={
        'claim': {}, 'policy': {},
        'attachments': [{'name': '../private.txt', 'content_base64': 'dGVzdA=='}]})
    assert response.status_code == 422
