"""FastAPI demo. Launch with: uvicorn app.main:app --reload"""
from __future__ import annotations

import base64
import binascii
import json
from pathlib import Path
import tempfile
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.pipeline import (ClaimError, MAX_FILE_BYTES, SUPPORTED,
                          load_cases, process_claim, run_case, run_demo)

app = FastAPI(title='VeriClaim / HackShield', version='1.0',
              description='Explainable synthetic claims assessment (deterministic baseline)')
BASE = Path(__file__).resolve().parent


class Attachment(BaseModel):
    name: str
    content_base64: str


class AnalyzeRequest(BaseModel):
    claim: dict[str, Any]
    policy: dict[str, Any]
    attachments: list[Attachment] = Field(default_factory=list, max_length=8)


@app.get('/')
def dashboard():
    return FileResponse(BASE / 'web' / 'index.html',media_type='text/html')


@app.get('/api/health')
def health():
    return {'status':'ok','mode':'synthetic_demo','llm_api_required':False}


@app.get('/api/cases')
def cases():
    return [{'claim_id':c['claim_id'],'type':c['incident']['type'],
             'estimated_amount_eur':c['estimated_amount_eur']} for c in load_cases()]


@app.get('/api/analyze/{claim_id}')
def analyze_case(claim_id: str):
    try:
        return run_demo() if claim_id == 'CLM-DEMO-001' else run_case(claim_id)
    except ClaimError as e:
        raise HTTPException(status_code=422,detail=str(e)) from e


@app.post('/api/analyze')
def analyze_custom(body: AnalyzeRequest):
    with tempfile.TemporaryDirectory(prefix='vericlaim-') as folder:
        root=Path(folder).resolve()
        claim=dict(body.claim)
        uploaded=[]
        for attachment in body.attachments:
            name=attachment.name
            if name != Path(name).name or name in ('','.','..') or Path(name).suffix.lower() not in SUPPORTED:
                raise HTTPException(status_code=422,detail='invalid upload filename or type')
            try:
                content=base64.b64decode(attachment.content_base64,validate=True)
            except (binascii.Error,ValueError) as e:
                raise HTTPException(status_code=422,detail='invalid base64 data') from e
            if len(content)>MAX_FILE_BYTES:
                raise HTTPException(status_code=413,detail='file exceeds 6 MB')
            if (root/name).exists():
                raise HTTPException(status_code=422,detail='duplicate filename')
            (root/name).write_bytes(content)
            uploaded.append(name)
        claim['attachments']=uploaded
        try:
            return process_claim(claim,body.policy,root,allowed_root=root)
        except (ClaimError,ValueError) as e:
            raise HTTPException(status_code=422,detail=str(e)) from e
