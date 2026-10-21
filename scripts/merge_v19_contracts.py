#!/usr/bin/env python3
"""Attach dynamic V19 authority/selection contracts from the pinned bundle to cards.json."""
import argparse, json
from pathlib import Path

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--cards',type=Path,required=True)
    ap.add_argument('--contracts',type=Path,required=True)
    args=ap.parse_args()
    data=json.loads(args.cards.read_text(encoding='utf-8'))
    report=json.loads(args.contracts.read_text(encoding='utf-8'))
    by={r['id']:r for r in report['cards']}
    if report['source_sha256'] != data.get('source',{}).get('sha256') and report['source_sha256'] != data.get('source_sha256'):
        # The card catalog keeps the source hash in its extraction provenance. Fail
        # closed if the contract file is for a different bundle.
        source_hash=data.get('source',{}).get('sha256') or data.get('source_sha256')
        if source_hash and source_hash != report['source_sha256']:
            raise SystemExit('Card data and V19 contract source SHA-256 differ')
    if len(data['cards']) != 275 or set(c['id'] for c in data['cards']) != set(by):
        raise SystemExit('Card catalog IDs do not match V19 contract record')
    for card in data['cards']:
        row=by[card['id']]
        definition=row['authority_definition']
        card['v19_authority'] = {
            'tier': definition.get('authority',{}).get('tier'),
            'wave': definition.get('authority',{}).get('wave'),
            'phase': definition.get('phase'),
            'target': definition.get('target'),
            'command': definition.get('command'),
            'state_primitives': definition.get('statePrimitives',[]),
            'risks': definition.get('risks',{}),
            'evidence': definition.get('evidence',{}),
        }
        card['v19_selection_contract'] = row['v19_selection_contract']
    data['v19_authority_contract_source_sha256'] = report['source_sha256']
    data['v19_authoritative_tier_count'] = report['authority_tiers'].get('authoritative',0)
    data['v19_pilot_tier_count'] = report['authority_tiers'].get('pilot',0)
    data['v19_contract_extraction_complete'] = not report['missing_authority_definitions'] and not report['missing_selection_contracts'] and len(by)==275
    args.cards.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'cards':len(data['cards']),'authoritative_tier':data['v19_authoritative_tier_count'],'pilot_tier':data['v19_pilot_tier_count'],'contracts_missing':len(report['missing_selection_contracts'])},indent=2))
if __name__=='__main__': main()
