"""Reproducible evaluation of 4 organizer-provided development cases + perturbations."""
from __future__ import annotations
import json
from pathlib import Path
from statistics import mean
import sys
import time
import copy
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.pipeline import (CLAIMS,POLICIES,DATA,run_case,run_demo,process_claim,ClaimError,
                          validate_decision)

expected=json.loads((DATA/'synthetic-dataset'/'expected-results.json').read_text())
results=[]
for case in expected:
    tic=time.perf_counter()
    output=run_case(case['claim_id'])
    elapsed_ms=(time.perf_counter()-tic)*1000
    d=output['decision']
    matched=(d['decision']==case['coverage_decision'] and d['route']==case['route'])
    valid=bool(d['citations'])
    try:validate_decision(d,output['evidence_store'],output['contract_clauses'])
    except ClaimError:valid=False
    results.append({'claim_id':case['claim_id'],'expected_decision':case['coverage_decision'],
                    'predicted_decision':d['decision'],'expected_route':case['route'],
                    'predicted_route':d['route'],'fraud_score':d['fraud_score'],
                    'citations_valid':valid,'expected_clauses_present':set(case['required_citations'])<=set(d['citations']),
                    'match':matched,'runtime_ms':round(elapsed_ms,3)})

claims=json.loads(CLAIMS.read_text())
policies={p['policy_id']:p for p in json.loads(POLICIES.read_text())}
perturb=[]
def check(label,claim,policy,expect,base=CLAIMS.parent):
    try:
        r=process_claim(claim,policy,base)
        observed=r['decision']['route']
        success=(observed==expect)
    except ClaimError:
        observed='invalid_input'; success=(observed==expect)
    perturb.append({'test':label,'expected':expect,'observed':observed,'pass':success})
c=copy.deepcopy(claims[0]); c['attachments']=['../sample-claim/damage-left-side.svg'];check('missing estimate',c,policies[c['policy_id']],'human_review')
c=copy.deepcopy(claims[0]); c['estimated_amount_eur']=9900;check('inflated declaration',c,policies[c['policy_id']],'fraud_review')
c=copy.deepcopy(claims[0]); c['incident']['date']='broken-date';check('invalid date',c,policies[c['policy_id']],'invalid_input')
c=copy.deepcopy(claims[0]); c['attachments']=['../../../../etc/passwd','../sample-claim/repair-estimate.txt','../sample-claim/damage-left-side.svg'];check('unsafe attachment path ignored',c,policies[c['policy_id']],'automatic')
latencies=sorted(r['runtime_ms'] for r in results)
report={'dataset':'four public synthetic development examples, NOT blind evaluation',
        'engine':'deterministic baseline; no trained fraud ML or computer vision',
        'evaluated_at':'run locally', 'cases':results,
        'metrics':{'case_count':len(results),
                   'decision_and_route_accuracy':round(mean(x['match'] for x in results),3),
                   'citation_validation_rate':round(mean(x['citations_valid'] for x in results),3),
                   'required_clause_recall':round(mean(x['expected_clauses_present'] for x in results),3),
                   'human_or_fraud_review_rate':round(mean(x['predicted_route']!='automatic' for x in results),3),
                   'mean_runtime_ms':round(mean(latencies),3),
                   'p95_runtime_ms_nearest_rank':latencies[max(0,int((len(latencies)*.95 +.999999))-1)]},
        'perturbations':perturb,
        'cautions':['Development cases are visible and cannot estimate out-of-sample accuracy.',
                    'Four cases cannot yield reliable fraud precision/recall/F1.',
                    'SVG caption extraction is not visual damage detection.',
                    'Monetary cost estimate excludes host CPU and human review.']}
out=ROOT/'results'/'evaluation.json'
out.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
ex=run_case('CLM-SYN-001')['decision']
(ROOT/'results'/'example-decision.json').write_text(json.dumps(ex,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
print(json.dumps(report['metrics'],indent=2));print('perturbations:',sum(x['pass'] for x in perturb),'/',len(perturb))
