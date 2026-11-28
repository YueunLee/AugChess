from __future__ import annotations
import ctypes, json, glob, sys, math
from pathlib import Path
import pyspiel
ROOT=Path('/mnt/data/native_rework')
PROJECT=ROOT/'src/AugmentChess_Local'
PLUGIN=PROJECT/'ai/openspiel/native_cpp/libaugment_chess_v19_native_large_effects_dev.so'
ctypes.CDLL(str(PLUGIN), mode=ctypes.RTLD_GLOBAL)

def load_pos(pos):
    g=pyspiel.load_game('augment_chess_v19_native_large_effects_dev', {
        'fen':pos['fen'],
        'piece_specs':'[]',
        'authority_state_json':json.dumps(pos['authority'],separators=(',',':')),
    })
    return g.new_initial_state()

def acts(s):
    if s.is_terminal(): return []
    if s.is_chance_node():
        return [s.action_to_string(a) for a,_ in s.chance_outcomes()]
    return sorted(s.action_to_string(a) for a in s.legal_actions())

def source_move_key(action_text):
    # Native action strings carry an explicit resolved special-move suffix
    # (e.g. a1a3:locust-grasshopper), while V19's source action is endpoint UCI.
    return action_text.split(":", 1)[0]

def tensor(s, p):
    if s.is_terminal(): return None
    try: return list(s.information_state_tensor(p))
    except Exception: return None

def compare_one(cid, x):
    if not x.get('ok'): return {'id':cid,'result':'FIXTURE_FAILED','error':x.get('error')}
    before=load_pos(x['before'])
    legal_by_source={}
    ambiguous=[]
    for a in before.legal_actions():
        native_text=before.action_to_string(a)
        key=source_move_key(native_text)
        if key in legal_by_source: ambiguous.append(key)
        else: legal_by_source[key]=a
    if x['move'] not in legal_by_source or x['move'] in ambiguous:
        return {'id':cid,'result':'SOURCE_MOVE_NOT_LEGAL_NATIVE','move':x['move'],'native_legal':len(legal_by_source),'ambiguous':sorted(set(ambiguous))[:20]}
    before.apply_action(legal_by_source[x['move']])
    expected=x['after']
    actual_fen=before.to_string()
    fen_ok=(actual_fen==expected['fen'])
    if before.is_chance_node():
        return {'id':cid,'result':'PENDING_CHANCE_AFTER_MOVE','fen_match':fen_ok,'actual_fen':actual_fen,'expected_fen':expected['fen'], 'chance_outcomes':acts(before)}
    expected_state=load_pos(expected)
    ap=before.current_player()
    ep=expected_state.current_player()
    a_acts=acts(before); e_acts=acts(expected_state)
    info_match=None; tensor_match=None
    if not before.is_terminal() and not expected_state.is_terminal():
        info_match=(before.information_state_string(ap)==expected_state.information_state_string(ep))
        at=tensor(before,ap); et=tensor(expected_state,ep)
        if at is not None and et is not None and len(at)==len(et):
            tensor_match=all((math.isclose(float(a),float(b),rel_tol=0,abs_tol=1e-7) for a,b in zip(at,et)))
        else: tensor_match=False
    terminal_match=(before.is_terminal()==expected_state.is_terminal())
    return {
      'id':cid,'result':'PASS' if fen_ok and terminal_match and a_acts==e_acts and info_match is not False and tensor_match is not False else 'DIFF',
      'move':x['move'],'fen_match':fen_ok,'terminal_match':terminal_match,
      'turn_match':ap==ep,'legal_actions_match':a_acts==e_acts,
      'actual_action_count':len(a_acts),'expected_action_count':len(e_acts),
      'missing_actions':sorted(set(e_acts)-set(a_acts))[:30],
      'extra_actions':sorted(set(a_acts)-set(e_acts))[:30],
      'information_state_match':info_match,'tensor_match':tensor_match,
      'actual_fen':actual_fen if not fen_ok else None,
      'expected_fen':expected['fen'] if not fen_ok else None,
    }

ids=sys.argv[1:]
fixtures={}
for p in glob.glob(str(ROOT/'passive_transition_v2_*.json')):
  try: fixtures.update(json.load(open(p)))
  except Exception: pass
out=[]
for cid in ids:
  try:
    r=compare_one(cid,fixtures[cid]); out.append(r)
    print(cid,r['result'], 'fen',r.get('fen_match'), 'moves',r.get('actual_action_count'),r.get('expected_action_count'), 'info',r.get('information_state_match'), 'tensor',r.get('tensor_match'), flush=True)
  except Exception as e:
    out.append({'id':cid,'result':'ERROR','error':repr(e)})
    print(cid,'ERROR',repr(e),flush=True)
path=ROOT / ('passive_transition_compare_' + ('all' if len(sys.argv) > 6 else '_'.join(sys.argv[1:]) or 'all') + '.json')
json.dump(out,open(path,'w'),indent=2)
print('WROTE',path,'PASS',sum(x['result']=='PASS' for x in out),'TOTAL',len(out))
