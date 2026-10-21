#!/usr/bin/env python3
"""Synchronize derived reports after card audit/port changes."""
from __future__ import annotations
import csv, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from augment_chess.cards import coverage_report

def read(name): return json.loads((ROOT / name).read_text(encoding='utf-8'))
def write(name, obj): (ROOT / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

cards_path = ROOT / 'data/cards.json'
catalog = json.loads(cards_path.read_text(encoding='utf-8'))
smoke = read('data/source_runtime_card_smoke_audit.json')
prereq = read('data/card_prerequisite_validation.json')
contracts = read('data/v19_selection_contract_validation.json')
handlers = read('data/card_handler_audit.json')

catalog['source_runtime_smoke_audit'] = {
    'source_file': smoke['source_file'], 'source_sha256': smoke['source_sha256'],
    'test_type': 'single-card, standard-start-position runtime transition smoke test via source bundle adapter',
    'enabled_cards': smoke['enabled_count'], 'disabled_cards': smoke['disabled_count'],
    'enabled_passed': smoke['enabled_smoke_passed'], 'enabled_unresolved': smoke['enabled_smoke_unresolved'],
    'status_counts': smoke['statuses'],
    'meaning': smoke['caveat'],
}
catalog['v19_contract_validation'] = {
    'contracts_found': contracts['contracts_found'],
    'statuses': contracts['statuses'],
    'validation': 'selection/action-shape only; does not prove state-transition semantics',
}
catalog['python_implemented_count'] = handlers['python_ported_cards']
catalog['python_implementation_rate'] = handlers['python_port_rate']
catalog['source_runtime_status_counts'] = smoke['statuses']
write('data/cards.json', catalog)
(ROOT / 'augment_chess/cards_catalog.json').write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

coverage = coverage_report()
coverage['source_runtime_smoke_counts'] = smoke['statuses']
coverage['v19_selection_contracts_validated'] = contracts['contracts_found']
coverage['v19_selection_contract_statuses'] = contracts['statuses']
coverage['official_differential_test_scope_note'] = 'No card-effect official-browser/client differential tests have been run.'
write('data/card_coverage_report.json', coverage)

extraction = read('data/official_catalog_extraction_report.json')
extraction['source_runtime_smoke'] = {
    'enabled_cards': smoke['enabled_count'], 'disabled_cards': smoke['disabled_count'],
    'enabled_passed': smoke['enabled_smoke_passed'], 'enabled_unresolved': smoke['enabled_smoke_unresolved'],
    'statuses': smoke['statuses'], 'test_type': 'single-card, standard-start-position runtime transition smoke test via source bundle adapter',
    'meaning': smoke['caveat'],
}
extraction['v19_selection_contract_validation'] = {
    'contracts_found': contracts['contracts_found'], 'unique_id_count': contracts['unique_id_count'],
    'statuses': contracts['statuses'], 'failures': contracts['failures'], 'caveat': contracts['caveat'],
}
extraction['python_ported_cards'] = handlers['python_ported_cards']
extraction['python_port_rate'] = handlers['python_port_rate']
extraction['python_implemented_count'] = handlers['python_ported_cards']
extraction['python_implementation_rate'] = handlers['python_port_rate']
write('data/official_catalog_extraction_report.json', extraction)

# Keep the prerequisite report's aggregate Python coverage in sync as well.
prereq['python_implemented_cards'] = handlers['python_ported_cards']
prereq['python_unit_tested_cards'] = handlers['python_unit_tested_cards']
write('data/card_prerequisite_validation.json', prereq)

# The unimplemented list is defined as the exact complement of canonical catalog IDs.
implemented_ids = {c['id'] for c in catalog['cards'] if c.get('implementation', {}).get('python_port_status') == 'ported_with_local_unit_tests'}
missing = [c for c in catalog['cards'] if c.get('id') not in implemented_ids]
write('data/unimplemented_card_ids.json', {
    'source_catalog_version': catalog.get('source_catalog_version'),
    'total_cards': len(catalog['cards']),
    'implemented_cards': len(implemented_ids),
    'implementation_rate': len(implemented_ids) / len(catalog['cards']) if catalog['cards'] else 0.0,
    'unimplemented_count': len(missing),
    'unimplemented_cards': [{'id': c['id'], 'name': c.get('name', c['id']), 'enabled': c.get('enabled', False), 'activation': c.get('activation', 'UNKNOWN')} for c in missing],
})

# The per-card CSV is a flat, auditable join of source card data, source smoke,
# v19 shape-contract outcome, and custom Python coverage.
smoke_by = {r['id']: r for r in smoke['cards']}
pre_by = {r['id']: r for r in prereq['cards']}
contract_by = {r['id']: r for r in contracts['cards']}
fields = ['id','name','enabled','activation','category','effect','v19_authority_tier','v19_selection_kind','python_implemented','python_unit_tested','source_smoke_status','source_smoke_passed','prerequisite_classification','selection_contract_status','legal_move_differential','win_loss_condition','card_interaction','official_browser_differential']
with (ROOT/'data/card_implementation_status.csv').open('w', newline='', encoding='utf-8') as f:
    w=csv.DictWriter(f, fieldnames=fields); w.writeheader()
    for c in catalog['cards']:
        cid=c['id']; smoke_r=smoke_by.get(cid,{}); pre=pre_by.get(cid,{}); test=pre.get('test_matrix',{})
        impl=c.get('implementation',{})
        w.writerow({
            'id':cid, 'name':c.get('name',''), 'enabled':c.get('enabled',False),
            'activation':c.get('activation',''), 'category':c.get('draftCategory',''), 'effect':c.get('effect',''),
            'v19_authority_tier':(c.get('v19_authority') or {}).get('tier',''),
            'v19_selection_kind':(c.get('v19_selection_contract') or {}).get('kind',''),
            'python_implemented':impl.get('python_port_status')=='ported_with_local_unit_tests',
            'python_unit_tested':impl.get('python_unit_test_status')=='local_unit_test_exists',
            'source_smoke_status':smoke_r.get('status','missing'), 'source_smoke_passed':smoke_r.get('passed',False),
            'prerequisite_classification':pre.get('classification','missing'),
            'selection_contract_status':'validated-against-pinned-source' if contract_by.get(cid,{}).get('status','').endswith('validated') else contract_by.get(cid,{}).get('status','not-validated'),
            'legal_move_differential':test.get('legal_move_differential','not-card-specifically-differential-tested'),
            'win_loss_condition':test.get('win_loss_condition','not-card-specific-win-loss-verified'),
            'card_interaction':test.get('card_interaction','not-systematically-tested-pairwise-or-sequence'),
            'official_browser_differential':test.get('official_browser_differential','not-run'),
        })
print(json.dumps({
 'catalog_count':len(catalog['cards']), 'python_ports':handlers['python_ported_cards'],
 'python_rate':handlers['python_port_rate'], 'smoke':smoke['statuses'],
 'v19_contract_statuses':contracts['statuses'], 'csv_rows':sum(1 for _ in open(ROOT/'data/card_implementation_status.csv', encoding='utf-8'))-1
}, indent=2))
