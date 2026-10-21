#!/usr/bin/env python3
"""Create reviewable candidate records from downloaded JS without executing it.

This deliberately emits *candidates*, not a supposedly complete cards.json: minified
JavaScript field names and nested literals require source-specific semantic validation.
"""
from __future__ import annotations
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

FIELD_RE=re.compile(r'''(?:["']?)(id|cardId|name|title|description|effect|type|category|rarity|passive|active|cooldown|uses|limit|image|icon|asset)(?:["']?)\s*:\s*("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`|true|false|null|-?\d+(?:\.\d+)?)''')
ASSET_RE=re.compile(r'''["'`]([^"'`\s]+\.webp(?:\?[^"'`]*)?)["'`]''',re.I)

def brace_objects(text: str):
    """Yield balanced {...} spans while skipping strings and comments."""
    stack=[]; i=0; n=len(text); quote=None; line_comment=False; block_comment=False; template_expr=[]
    while i<n:
        ch=text[i]; nxt=text[i+1] if i+1<n else ''
        if line_comment:
            if ch=='\n': line_comment=False
            i+=1; continue
        if block_comment:
            if ch=='*' and nxt=='/': block_comment=False; i+=2; continue
            i+=1; continue
        if quote:
            if ch=='\\': i+=2; continue
            if ch==quote: quote=None
            i+=1; continue
        if ch=='/' and nxt=='/': line_comment=True; i+=2; continue
        if ch=='/' and nxt=='*': block_comment=True; i+=2; continue
        if ch in ('"',"'",'`'):
            quote=ch; i+=1; continue
        if ch=='{': stack.append(i)
        elif ch=='}' and stack:
            start=stack.pop()
            if len(text[start:i+1])<=12000:
                yield start,i+1,text[start:i+1]
        i+=1

def simple_value(raw):
    raw=raw.strip()
    if raw in ('true','false','null'):
        return {'true':True,'false':False,'null':None}[raw]
    if raw.startswith(('"',"'",'`')):
        # Preserve source value when JSON-style unescaping is not possible.
        if raw[0]=='"':
            try:return json.loads(raw)
            except Exception: pass
        return raw[1:-1]
    try:return json.loads(raw)
    except Exception:return raw

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--input',default='data/official_bundle_snapshot')
    ap.add_argument('--output',default='data/card_extraction_candidates.json')
    args=ap.parse_args()
    root=Path(args.input); files=sorted([*root.rglob('*.js'),*root.rglob('*.mjs'),*root.rglob('*.map')])
    seen=set(); candidates=[]; assets=set(); scanned=0
    sources=[]
    for fp in files:
        try:raw=fp.read_text(encoding='utf-8',errors='ignore')
        except OSError:continue
        if fp.suffix == '.map':
            try: sm=json.loads(raw)
            except Exception: continue
            contents=sm.get('sourcesContent') or []
            names=sm.get('sources') or []
            for idx, content in enumerate(contents):
                if not isinstance(content,str): continue
                name=names[idx] if idx<len(names) else f'source[{idx}]'
                sources.append((f'{fp}::{name}',content))
        else:
            sources.append((str(fp),raw))
    for source_name,text in sources:
        scanned+=1
        assets.update(ASSET_RE.findall(text))
        for start,end,chunk in brace_objects(text):
            matches=list(FIELD_RE.finditer(chunk))
            keys={m.group(1) for m in matches}
            if len(keys & {'name','title','description','effect','cardId','id'})<1:
                continue
            values={}
            for m in matches:
                values[m.group(1)]=simple_value(m.group(2))
            # Require at least two signals to exclude most UI literals.
            signals=sum(k in values for k in ('name','title','description','effect','cardId','id','category','rarity','passive','active','cooldown'))
            if signals<2:continue
            digest=sha256(chunk.encode()).hexdigest()
            if digest in seen:continue
            seen.add(digest)
            candidates.append({"candidate_id":digest[:16],"source_file":source_name,"byte_start":start,"byte_end":end,
                               "fields_detected":values,"asset_refs":ASSET_RE.findall(chunk),
                               "raw_excerpt":chunk[:1800],"review_status":"UNVERIFIED_CANDIDATE"})
    out={"generated_from":str(root),"scanned_js_and_map_sources":scanned,"candidate_object_count":len(candidates),
         "unique_webp_asset_refs":len(assets),"webp_asset_refs":sorted(assets),
         "is_complete_card_database":False,
         "warning":"Candidates are extracted statically but are not confirmed card records. Do not use this file as executable card definitions without mapping each source object to official behavior and differential tests.",
         "candidates":candidates}
    dest=Path(args.output);dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f"Scanned {scanned} JS/source-map sources; wrote {len(candidates)} unverified candidates to {dest}")
    return 0 if scanned else 2
if __name__=='__main__':raise SystemExit(main())
