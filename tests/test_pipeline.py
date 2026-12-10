import copy
from pathlib import Path
import json
import pytest
from app.pipeline import (ClaimError, CLAIMS, DATA, POLICIES, CONTRACT, parse_contract,
                          process_claim, run_case, run_demo, validate_decision, validate_evidence_store)

@pytest.mark.parametrize('cid,decision,route,clause',[
    ('CLM-SYN-001','covered','automatic','C-01'),
    ('CLM-SYN-002','undetermined','human_review','C-03'),
    ('CLM-SYN-003','undetermined','fraud_review','C-04'),
    ('CLM-SYN-004','not_covered','automatic','C-02')])
def test_expected_cases(cid,decision,route,clause):
    res=run_case(cid)
    assert res['decision']['decision']==decision
    assert res['decision']['route']==route
    assert clause in res['decision']['citations']
    validate_evidence_store(res['evidence_store'])
    validate_decision(res['decision'],res['evidence_store'],res['contract_clauses'])


def test_deductible():
    assert run_case('CLM-SYN-001')['decision']['eligible_amount_eur']==1550


def test_demo_adapter():
    assert run_demo()['decision']['decision']=='covered'


def test_invalid_date():
    c=copy.deepcopy(json.loads(CLAIMS.read_text())[0])
    p=json.loads(POLICIES.read_text())[0]
    c['incident']['date']='2026-99-99'
    with pytest.raises(ClaimError,match='date'):
        process_claim(c,p,CLAIMS.parent)


def test_missing_attachment_abstains():
    c=copy.deepcopy(json.loads(CLAIMS.read_text())[0])
    p=json.loads(POLICIES.read_text())[0]
    c['attachments']=['unavailable.pdf','../sample-claim/damage-left-side.svg']
    d=process_claim(c,p,CLAIMS.parent)
    assert d['decision']['route']=='human_review'
    assert d['warnings']


def test_corrupt_document_abstains(tmp_path):
    c=copy.deepcopy(json.loads(CLAIMS.read_text())[0])
    p=json.loads(POLICIES.read_text())[0]
    (tmp_path/'bad.pdf').write_bytes(b'%PDF-garbage')
    c['attachments']=['bad.pdf']
    d=process_claim(c,p,tmp_path,allowed_root=tmp_path)
    assert d['decision']['route']=='human_review'
    assert d['warnings']


def test_perturbed_amount_causes_review():
    c=copy.deepcopy(json.loads(CLAIMS.read_text())[0])
    p=json.loads(POLICIES.read_text())[0]
    c['estimated_amount_eur']=9900
    result=process_claim(c,p,CLAIMS.parent)
    assert result['decision']['route']=='fraud_review'


def test_reject_fabricated_citation():
    result=run_case('CLM-SYN-001')
    decision=copy.deepcopy(result['decision'])
    decision['citations'].append('ev-invented-proof')
    with pytest.raises(ClaimError,match='citation_invalid'):
        validate_decision(decision,result['evidence_store'],result['contract_clauses'])


def test_reject_duplicate_evidence():
    result=run_case('CLM-SYN-001')
    store=copy.deepcopy(result['evidence_store'])
    store['evidences'].append(store['evidences'][0])
    with pytest.raises(ClaimError,match='duplicate'):
        validate_evidence_store(store)


def test_reject_traversal():
    c=copy.deepcopy(json.loads(CLAIMS.read_text())[0])
    p=json.loads(POLICIES.read_text())[0]
    c['attachments']=['../../../../etc/passwd','../sample-claim/damage-left-side.svg','../sample-claim/repair-estimate.txt']
    result=process_claim(c,p,CLAIMS.parent)
    assert any('not authorized' in w or 'unsupported attachment' in w or 'outside' in w for w in result['warnings'])


def test_uncovered_outside_dates():
    c=copy.deepcopy(json.loads(CLAIMS.read_text())[0])
    p=copy.deepcopy(json.loads(POLICIES.read_text())[0])
    c['incident']['date']='2027-01-05'
    result=process_claim(c,p,CLAIMS.parent)
    # Date rule wins over other inconsistency; policy not in force.
    assert result['decision']['decision']=='not_covered'
    assert 'C-01' in result['decision']['citations']
