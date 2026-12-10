"""VeriClaim: deterministic, auditable demo baseline for synthetic auto claims.

Not a trained fraud model or computer-vision damage detector. Decisions require
human review whenever inputs are insufficient, ambiguous, or contradictory.
"""
from __future__ import annotations

from datetime import date
from pathlib import Path
from statistics import mean
from typing import Any
import hashlib
import json
import re
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
CONTRACT = DATA / 'synthetic-dataset' / 'contracts' / 'auto-policy-synthetic.md'
CLAIMS = DATA / 'synthetic-dataset' / 'claims.json'
POLICIES = DATA / 'synthetic-dataset' / 'policies.json'
MAX_FILE_BYTES = 6 * 1024 * 1024
SUPPORTED = {'.txt', '.pdf', '.svg', '.png', '.jpg', '.jpeg', '.webp'}


class ClaimError(ValueError):
    pass


def safe_file(ref: str, base: Path, allowed_root: Path) -> Path:
    if not isinstance(ref, str) or not ref.strip() or '\\' in ref:
        raise ClaimError('invalid attachment path')
    path = (base / ref).resolve()
    if not path.is_relative_to(allowed_root.resolve()):
        raise ClaimError('attachment outside authorized dataset')
    if path.suffix.lower() not in SUPPORTED:
        raise ClaimError('unsupported attachment extension')
    if not path.is_file():
        raise FileNotFoundError(ref)
    if path.stat().st_size > MAX_FILE_BYTES:
        raise ClaimError('attachment exceeds 6 MB limit')
    return path


def ev(evidence_id: str, source_type: str, source_ref: str, statement: str,
       attributes: dict[str, Any], confidence: float = 1.0) -> dict[str, Any]:
    return {'evidence_id': evidence_id, 'source_type': source_type,
            'source_ref': source_ref, 'claim': statement,
            'confidence': round(confidence, 3), 'attributes': attributes}


def parse_contract(text: str) -> dict[str, str]:
    sections: dict[str, str] = {}
    current: str | None = None
    for line in text.splitlines():
        match = re.match(r'^##\s+Clause\s+(C-\d\d)\s*[-–]', line.strip(), re.I)
        if match:
            current = match.group(1).upper()
            sections[current] = ''
        elif current and line.strip():
            sections[current] += line.strip() + ' '
    return {k:v.strip() for k,v in sections.items() if v.strip()}


def parse_estimate(path: Path) -> tuple[float | None, date | None, str]:
    if path.suffix.lower() == '.txt':
        content = path.read_text(encoding='utf-8', errors='replace')
    elif path.suffix.lower() == '.pdf':
        try:
            import fitz
            doc = fitz.open(path)
            try:
                content = '\n'.join(page.get_text() for page in doc[:15])
            finally:
                doc.close()
        except Exception as exc:
            raise ClaimError(f'PDF extraction failed: {type(exc).__name__}') from exc
    else:
        raise ClaimError('not a text/PDF estimate')
    # Restrict to explicit monetary mentions and never invent amounts.
    patterns = [r'Montant\s+total(?:\s+TTC)?\s*[:=]\s*([\d\s.,]+)\s*(?:EUR|€)',
                r'(?:TOTAL|Amount)\s*(?:TTC)?\s*[:=]\s*([\d\s.,]+)\s*(?:EUR|€)']
    value = None
    for pattern in patterns:
        m = re.search(pattern, content, re.I)
        if m:
            raw = m.group(1).strip().replace(' ', '')
            # Examples: 1,850.00 | 1.850,00 | 1850
            if ',' in raw and '.' in raw:
                raw = raw.replace(',', '') if raw.rfind('.') > raw.rfind(',') else raw.replace('.', '').replace(',', '.')
            elif ',' in raw:
                raw = raw.replace(',', '.') if len(raw.split(',')[-1]) != 3 else raw.replace(',', '')
            try:
                value = float(raw)
            except ValueError:
                pass
            break
    mdate = re.search(r'(?:Date\s+du\s+devis|Estimate\s+date)\s*[:=]\s*(\d{4}-\d{2}-\d{2})', content, re.I)
    parsed_date = None
    if mdate:
        try:
            parsed_date = date.fromisoformat(mdate.group(1))
        except ValueError:
            pass
    return value, parsed_date, content


def analyze_synthetic_svg(path: Path) -> tuple[str, float] | None:
    """Read explicitly authored SVG captions, NOT pixels or an AI vision model."""
    try:
        tree = ET.parse(path)
        ns = '{http://www.w3.org/2000/svg}'
        title = tree.findtext(f'.//{ns}title') or ''
        desc = tree.findtext(f'.//{ns}desc') or ''
        statement = f'{title.strip()}. {desc.strip()}'.strip()
        if not statement:
            return None
        return statement, 0.75
    except (ET.ParseError, UnicodeError):
        return None


def validate_evidence_store(store: dict[str, Any]) -> None:
    if set(('claim_id','domain','evidences','fraud','consistency')) - store.keys():
        raise ClaimError('missing EvidenceStore fields')
    if store['domain'] != 'auto':
        raise ClaimError('unsupported domain')
    if not isinstance(store['evidences'], list):
        raise ClaimError('invalid evidence list')
    ids: set[str] = set()
    for e in store['evidences']:
        if not re.fullmatch(r'ev-[a-z0-9-]+', e.get('evidence_id', '')):
            raise ClaimError('invalid evidence id')
        if e['evidence_id'] in ids:
            raise ClaimError('duplicate evidence id')
        ids.add(e['evidence_id'])
        if e.get('source_type') not in ('form','image','pdf','audio','contract'):
            raise ClaimError('invalid evidence type')
        if not isinstance(e.get('claim'), str) or not e['claim']:
            raise ClaimError('empty evidence claim')
        if not isinstance(e.get('confidence'), (float, int)) or not 0 <= e['confidence'] <= 1:
            raise ClaimError('invalid evidence confidence')
    if not 0 <= store['fraud']['score'] <= 1:
        raise ClaimError('fraud score out of bounds')
    if store['consistency']['status'] not in ('consistent','ambiguous','inconsistent'):
        raise ClaimError('invalid consistency state')


def validate_decision(decision: dict[str, Any], store: dict[str, Any], clauses: dict[str, str]) -> None:
    available = {item['evidence_id'] for item in store['evidences']} | set(clauses)
    citations = decision.get('citations')
    if not isinstance(citations, list) or not citations or len(set(citations)) != len(citations):
        raise ClaimError('empty, invalid or duplicated citations')
    invalid = set(citations) - available
    if invalid:
        raise ClaimError(f'citation_invalid: {sorted(invalid)}')
    if not any(c.startswith('ev-') for c in citations):
        raise ClaimError('missing referenced evidence')
    if not any(c.startswith('C-') for c in citations):
        raise ClaimError('missing contractual clause')
    if decision['decision'] not in ('covered', 'not_covered', 'undetermined'):
        raise ClaimError('invalid decision')
    if decision['route'] not in ('automatic', 'human_review', 'fraud_review'):
        raise ClaimError('invalid route')
    if decision['decision'] == 'undetermined' and decision['route'] == 'automatic':
        raise ClaimError('unsafe automatic abstention')


def arbitrate(store: dict[str, Any], clauses: dict[str, str]) -> dict[str, Any]:
    """The only inputs to the arbiter are validated evidence and policy clauses.

    No claim, attachment paths, raw PDF/image content, or original policy dictionaries.
    """
    validate_evidence_store(store)
    index = {e['evidence_id']: e for e in store['evidences']}
    attrs = {k:e['attributes'] for k,e in index.items()}
    d = attrs.get('ev-form-date', {}).get('date')
    typ = attrs.get('ev-form-type', {}).get('type')
    form_amount = attrs.get('ev-form-amount', {}).get('amount_eur')
    doc_amount = attrs.get('ev-doc-amount', {}).get('amount_eur')
    coverage = attrs.get('ev-policy-coverage', {}).get('coverages', [])
    dates = attrs.get('ev-policy-dates', {})
    deductible = attrs.get('ev-policy-deductible', {}).get('deductible_eur')
    issues = list(store['consistency']['issues'])
    signals = store['fraud']['signals']
    base = {
        'claim_id': store['claim_id'], 'decision': 'undetermined',
        'route': 'human_review', 'fraud_score': store['fraud']['score'],
        'fraud_signals': signals, 'eligible_amount_eur': None,
        'citations': [], 'confidence': 0.60, 'needs_human_review': True,
        'explanation': '', 'status': 'needs_human_review',
    }
    # Explicit exclusion before weak data anomalies; avoid calling exclusions fraud.
    if typ == 'mechanical_failure' and 'C-02' in clauses:
        base.update(decision='not_covered', route='automatic', needs_human_review=False,
                    citations=['ev-form-type','ev-policy-coverage','C-02'],
                    confidence=0.96, status='completed',
                    explanation='Panne mecanique sans collision : exclusion C-02. Aucun soupcon de fraude ne decoule de cette exclusion.')
    elif typ != 'collision':
        base.update(citations=['ev-form-type','C-03'] if 'ev-form-type' in index else ['ev-form-date','C-03'],
                    explanation='Type de sinistre inconnu : verification manuelle requise.')
    elif not d or 'ev-policy-dates' not in index or 'ev-policy-coverage' not in index:
        base.update(citations=['ev-form-type','C-03'], explanation='Date ou garanties non verifiables : revue humaine.')
    elif d < dates.get('from', '') or d > dates.get('to', ''):
        base.update(decision='not_covered',route='automatic',needs_human_review=False,
                    citations=['ev-form-date','ev-policy-dates','C-01'],
                    explanation='Sinistre en dehors des dates de validite : clause C-01.',confidence=0.96,status='completed')
    elif 'collision_damage' not in coverage:
        base.update(decision='not_covered',route='automatic',needs_human_review=False,
                    citations=['ev-form-type','ev-policy-coverage','C-01'],
                    explanation='La garantie collision n\'est pas souscrite : clause C-01.',confidence=0.95,status='completed')
    elif store['fraud']['score'] >= 0.65 or store['consistency']['status'] == 'inconsistent':
        cite = ['ev-form-date','ev-form-amount','ev-policy-coverage','C-01','C-04']
        if 'ev-doc-amount' in index: cite.append('ev-doc-amount')
        if 'ev-doc-date' in index: cite.append('ev-doc-date')
        base.update(route='fraud_review',citations=cite,confidence=0.38,
                    explanation='Incoherences materielles detectees. Une revue antifraude est requise; ces indicateurs ne prouvent pas une fraude.',
                    status='needs_human_review')
    elif doc_amount is None or not any(e['source_type'] == 'image' and e.get('attributes',{}).get('usable') for e in store['evidences']):
        base.update(citations=['ev-form-type','ev-policy-coverage','C-03'],
                    explanation='Preuve de dommage ou devis manquant/non analyse : revue humaine (C-03).',
                    confidence=0.58)
    elif not isinstance(deductible,(int,float)) or doc_amount < 0:
        base.update(citations=['ev-form-type','ev-policy-coverage','C-03'],
                    explanation='Franchise ou montant du devis indisponible : revue humaine.')
    else:
        base.update(decision='covered',route='automatic',needs_human_review=False,
                    eligible_amount_eur=round(max(0,doc_amount-deductible),2),
                    citations=['ev-form-date','ev-form-type','ev-doc-amount','ev-policy-coverage',
                               'ev-policy-dates','ev-policy-deductible','C-01','C-05'],
                    confidence=0.93,status='completed',
                    explanation=f'Collision couverte (C-01). Devis {doc_amount:.2f} EUR, franchise {deductible:.2f} EUR (C-05).')
    if issues and base['route'] == 'human_review':
        base['explanation'] += ' Anomalies : ' + '; '.join(issues[:3])
    validate_decision(base,store,clauses)
    return base


def make_letter(decision: dict[str, Any]) -> str:
    cid = decision['claim_id']
    if decision['decision'] == 'covered':
        body = f'Votre dossier est eligible a une prise en charge estimee a {decision["eligible_amount_eur"]:.2f} EUR, sous reserve de validation finale.'
    elif decision['decision'] == 'not_covered':
        body = 'Sur la base des clauses contractuelles citees, le dossier ne releve pas des garanties examinees. Une verification humaine reste possible.'
    else:
        body = 'Votre dossier necessite des informations complementaires ou un examen par un gestionnaire. Aucune conclusion definitive ni accusation de fraude n\'est formulee.'
    return f'Objet : Etat du dossier {cid}\n\nMadame, Monsieur,\n\n{body}\n\nReference(s) : {", ".join(decision["citations"])}.\n\nCordialement,\nVeriClaim - projet de lettre synthetique non opposable.'


def process_claim(claim: dict[str, Any], policy: dict[str, Any], base_dir: Path,
                  allowed_root: Path | None = None,
                  contract_text: str | None = None) -> dict[str, Any]:
    """Process synthetic claim. Attachment errors become reviewable states."""
    allowed_root = allowed_root or DATA
    text = contract_text if contract_text is not None else CONTRACT.read_text(encoding='utf-8')
    clauses = parse_contract(text)
    if not {'C-01','C-02','C-03','C-04','C-05'} <= set(clauses):
        raise ClaimError('contract clauses C-01...C-05 missing')
    cid = str(claim.get('claim_id') or '').strip()
    if not cid or len(cid) > 80:
        raise ClaimError('invalid claim_id')
    incident = claim.get('incident') or {}
    if not isinstance(incident, dict):
        raise ClaimError('invalid incident')
    evidences = []
    warnings: list[str] = []
    issues: list[str] = []
    signals: list[str] = []
    if claim.get('policy_id') and policy.get('policy_id') and claim['policy_id'] != policy['policy_id']:
        issues.append('Policy ID mismatch between form and policy')
        signals.append('Different policy identifiers')
    date_value = incident.get('date')
    if not date_value:
        raise ClaimError('incident.date required')
    try:
        incident_date = date.fromisoformat(date_value)
    except (ValueError,TypeError) as exc:
        raise ClaimError('incident.date must be YYYY-MM-DD') from exc
    evidences.append(ev('ev-form-date','form','claim.json#/incident/date',
                        f'Date d\'incident declaree : {incident_date.isoformat()}',{'date':incident_date.isoformat()}))
    incident_type = str(incident.get('type') or 'unknown').strip().lower()
    evidences.append(ev('ev-form-type','form','claim.json#/incident/type',
                        f'Type d\'incident declare : {incident_type}',{'type':incident_type},
                        1.0 if incident_type != 'unknown' else 0.25))
    amount = claim.get('estimated_amount_eur', incident.get('estimated_amount_eur'))
    if not isinstance(amount,(int,float)) or isinstance(amount,bool) or amount < 0 or amount > 10000000:
        raise ClaimError('invalid estimated amount')
    evidences.append(ev('ev-form-amount','form','claim.json#/estimated_amount_eur',
                        f'Montant declare : {amount:.2f} EUR',{'amount_eur':float(amount)}))
    evidences.append(ev('ev-policy-coverage','contract',f'policies.json#{policy.get("policy_id", "unknown")}',
                        f'Garanties de la police : {", ".join(policy.get("coverage", []))}',
                        {'coverages':policy.get('coverage',[])}))
    start, end = str(policy.get('effective_from','')), str(policy.get('effective_to',''))
    evidences.append(ev('ev-policy-dates','contract',f'policies.json#{policy.get("policy_id", "unknown")}',
                        f'Validite de la police : {start} au {end}',{'from':start,'to':end}))
    deductible = policy.get('deductible_eur')
    evidences.append(ev('ev-policy-deductible','contract',f'policies.json#{policy.get("policy_id", "unknown")}',
                        f'Franchise : {deductible} EUR',{'deductible_eur':deductible}))
    for cl, section in clauses.items():
        evidences.append(ev('ev-contract-'+cl.lower().replace('-',''), 'contract',
                            f'auto-policy-synthetic.md#{cl}', f'{cl} : {section}',{'clause_id':cl}))
    documents = []
    seen_paths = set()
    for i, raw_ref in enumerate(claim.get('attachments') or []):
        ref = raw_ref.get('path') if isinstance(raw_ref,dict) else raw_ref
        if not isinstance(ref,str):
            warnings.append(f'Attachment #{i+1}: invalid reference')
            continue
        try:
            path = safe_file(ref,base_dir,allowed_root)
            if path in seen_paths:
                warnings.append(f'Attachment #{i+1}: duplicate ignored')
                continue
            seen_paths.add(path)
            if path.suffix.lower() in ('.txt','.pdf'):
                doc_amount, doc_date, content = parse_estimate(path)
                documents.append((path,doc_amount,doc_date))
                if doc_amount is not None and not any(e['evidence_id']=='ev-doc-amount' for e in evidences):
                    evidences.append(ev('ev-doc-amount','pdf',path.name+'#amount',
                                        f'Devis analyse : {doc_amount:.2f} EUR',
                                        {'amount_eur':doc_amount},0.98))
                if doc_date is not None and not any(e['evidence_id']=='ev-doc-date' for e in evidences):
                    evidences.append(ev('ev-doc-date','pdf',path.name+'#date',
                                        f'Date du devis : {doc_date.isoformat()}',
                                        {'date':doc_date.isoformat()},0.98))
                if doc_amount is None:
                    warnings.append(f'Amount not extracted from {path.name}')
            elif path.suffix.lower()=='.svg':
                semantic = analyze_synthetic_svg(path)
                if semantic:
                    desc, confidence = semantic
                    usable = 'dommage' in desc.lower() and ('intact' not in desc.lower() or 'zone rouge' in desc.lower())
                    if 'sans dommage' in desc.lower() or 'aucun dommage' in desc.lower():
                        usable = False
                    evidences.append(ev(f'ev-image-{i+1}','image',path.name+'#svg-caption',
                                        'Legende fournie dans illustration SVG synthetique : '+desc,
                                        {'usable':usable,'method':'SVG author-provided caption (not computer vision)'},confidence))
                else:
                    warnings.append(f'SVG caption unusable: {path.name}')
            else:
                # Bytes are verified to exist, but there is no real CV model in baseline.
                evidences.append(ev(f'ev-image-{i+1}','image',path.name,
                                    'Image chargee mais dommage non classifie par le prototype de base.',
                                    {'usable':False,'method':'no computer-vision inference'},0.1))
                warnings.append(f'Image not visually analyzed: {path.name}')
        except (ClaimError,FileNotFoundError,OSError) as exc:
            warnings.append(f'Attachment {Path(ref).name}: {str(exc)}')
    score = 0.06
    if incident_type == 'collision':
        ddoc = next(((a,b) for _,a,b in documents if a is not None), (None,None))
        actual_amount, estimate_date = ddoc
        if actual_amount is not None and abs(amount-actual_amount) > max(500, 0.35*max(actual_amount,1)):
            signals.append(f'Montant declare {amount:.2f} EUR vs devis {actual_amount:.2f} EUR')
            issues.append('Montants declares et devis materiellement divergents')
            score += 0.58
        if estimate_date and estimate_date < incident_date:
            signals.append('Devis date avant le sinistre declare')
            issues.append('Chronologie du devis incompatible avec la date declaree')
            score += 0.26
    if claim.get('policy_id') and policy.get('policy_id') and claim['policy_id']!=policy['policy_id']:
        score+=0.35
    score = round(min(score,0.99),2)
    consistency = 'inconsistent' if signals else ('ambiguous' if warnings else 'consistent')
    store={'claim_id':cid, 'domain':'auto','evidences':evidences,
           'fraud':{'score':score,'signals':signals},
           'consistency':{'status':consistency,'issues':issues}}
    decision=arbitrate(store,clauses)
    return {'decision':decision,'evidence_store':store,'letter':make_letter(decision),
            'warnings':warnings,'contract_clauses':clauses,
            'engine':'deterministic_baseline_v1',
            'disclaimer':'Synthetic demo; not a trained AI fraud model or vision model. Human authorization required for production.'}


def load_cases() -> list[dict[str, Any]]:
    return json.loads(CLAIMS.read_text(encoding='utf-8'))


def run_case(cid: str) -> dict[str, Any]:
    claims = load_cases()
    policies = {p['policy_id']: p for p in json.loads(POLICIES.read_text(encoding='utf-8'))}
    selected = next((c for c in claims if c['claim_id']==cid),None)
    if not selected:
        raise ClaimError('unknown claim identifier')
    return process_claim(selected,policies[selected['policy_id']],CLAIMS.parent)


def run_demo() -> dict[str, Any]:
    """A demo adapter, not used in synthetic benchmark metrics."""
    source = DATA / 'sample-claim'
    claim = json.loads((source / 'claim.json').read_text(encoding='utf-8'))
    policy_field=claim.get('policy',{})
    claim['incident']['type']='collision' if 'collision' in policy_field.get('coverage','') else 'unknown'
    claim['estimated_amount_eur']=claim['incident']['estimated_amount_eur']
    claim['policy_id']=policy_field.get('policy_id')
    policy={'policy_id':policy_field.get('policy_id'),
            'coverage':['collision_damage'] if 'collision' in policy_field.get('coverage','') else [],
            'effective_from':'2026-01-01','effective_to':'2026-12-31',
            'deductible_eur':policy_field.get('deductible_eur')}
    result=process_claim(claim,policy,source)
    result['warnings'].append('Demo adapter assumes policy effective dates; not verified in original claim file.')
    return result
