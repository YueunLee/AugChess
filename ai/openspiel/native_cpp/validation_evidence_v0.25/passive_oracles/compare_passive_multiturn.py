from __future__ import annotations
import ctypes,glob,json,math,sys
from collections import deque
from pathlib import Path
import pyspiel
ROOT=Path('/mnt/data/native_rework'); PROJECT=ROOT/'src/AugmentChess_Local'
PLUGIN=PROJECT/'ai/openspiel/native_cpp/libaugment_chess_v19_native_large_effects_dev.so'
ctypes.CDLL(str(PLUGIN),mode=ctypes.RTLD_GLOBAL)

def load_pos(pos):
 g=pyspiel.load_game('augment_chess_v19_native_large_effects_dev',{'fen':pos['fen'],'piece_specs':'[]','authority_state_json':json.dumps(pos['authority'],separators=(',',':'))})
 return g.new_initial_state()
def key(a): return a.split(':',1)[0]
def actions(s):
 if s.is_terminal(): return []
 if s.is_chance_node(): return [s.action_to_string(a) for a,_ in s.chance_outcomes()]
 return sorted(s.action_to_string(a) for a in s.legal_actions())
def normal_actions(s): return sorted(key(x) for x in actions(s))
def tensor(s,p):
 if s.is_terminal():return None
 try:return list(s.information_state_tensor(p))
 except Exception:return None
def info_match(s,expected):
 if s.is_terminal() or expected.is_terminal(): return s.is_terminal()==expected.is_terminal()
 return s.information_state_string(s.current_player())==expected.information_state_string(expected.current_player())
def tensor_match(s,expected):
 if s.is_terminal() or expected.is_terminal():return s.is_terminal()==expected.is_terminal()
 a=tensor(s,s.current_player());b=tensor(expected,expected.current_player())
 return a is not None and b is not None and len(a)==len(b) and all(math.isclose(float(x),float(y),rel_tol=0,abs_tol=1e-7) for x,y in zip(a,b))
def resolve_chance_to_expected(state,expected,max_nodes=2048):
 if not state.is_chance_node(): return state,0
 q=deque([(state,0)]);seen=0
 while q and seen<max_nodes:
  cur,depth=q.popleft();seen+=1
  if not cur.is_chance_node():
   if cur.to_string()==expected['fen']:
    exp=load_pos(expected)
    if info_match(cur,exp) and tensor_match(cur,exp) and normal_actions(cur)==normal_actions(exp): return cur,seen
   continue
  for a,_ in cur.chance_outcomes():
   try:q.append((cur.child(a),depth+1))
   except Exception: pass
 return None,seen

def compare_card(cid,x):
 if not x.get('ok'):return {'id':cid,'result':'FIXTURE_FAILED','error':x.get('error')}
 s=load_pos(x['before']); step_rows=[]; chance_nodes=0
 for i,step in enumerate(x['steps']):
  if s.is_terminal():return {'id':cid,'result':'EARLY_TERMINAL','failed_step':i,'steps':step_rows}
  if s.is_chance_node():
   return {'id':cid,'result':'UNRESOLVED_PENDING_CHANCE_BEFORE_MOVE','failed_step':i,'chance':actions(s),'steps':step_rows}
  legal={};dups=set()
  for a in s.legal_actions():
   t=s.action_to_string(a);k=key(t)
   if k in legal:dups.add(k)
   else:legal[k]=a
  if step['uci'] not in legal or step['uci'] in dups:
   return {'id':cid,'result':'SOURCE_MOVE_NOT_LEGAL_NATIVE','failed_step':i,'move':step['uci'],'native_legal_count':len(legal),'ambiguous':sorted(dups)[:20],'steps':step_rows}
  s.apply_action(legal[step['uci']])
  expected=step['after']
  if s.is_chance_node():
   s2,n=resolve_chance_to_expected(s,expected);chance_nodes+=1
   if s2 is None:
    return {'id':cid,'result':'CHANCE_OUTCOME_MISMATCH','failed_step':i,'move':step['uci'],'native_chance_actions':actions(s)[:64],'chance_branch_nodes':n,'expected_fen':expected['fen'],'steps':step_rows}
   s=s2
  fen_ok=s.to_string()==expected['fen']
  exp=load_pos(expected)
  terminal_ok=s.is_terminal()==exp.is_terminal()
  turn_ok=s.is_terminal() and exp.is_terminal() or s.current_player()==exp.current_player()
  acts_ok=normal_actions(s)==normal_actions(exp)
  info_ok=info_match(s,exp)
  tensor_ok=tensor_match(s,exp)
  row={'ply':i+1,'move':step['uci'],'capture':step['capture'],'fen':fen_ok,'terminal':terminal_ok,'turn':turn_ok,'actions':acts_ok,'info':info_ok,'tensor':tensor_ok}
  step_rows.append(row)
  if not all([fen_ok,terminal_ok,turn_ok,acts_ok,info_ok,tensor_ok]):
   row.update({'actual_fen':s.to_string() if not fen_ok else None,'expected_fen':expected['fen'] if not fen_ok else None,'missing_actions':sorted(set(normal_actions(exp))-set(normal_actions(s)))[:20],'extra_actions':sorted(set(normal_actions(s))-set(normal_actions(exp)))[:20]})
   return {'id':cid,'result':'DIFF','failed_step':i+1,'chance_nodes':chance_nodes,'steps':step_rows}
  if expected.get('terminal'): break
 return {'id':cid,'result':'PASS','chance_nodes':chance_nodes,'steps':step_rows}

fixtures={}
for p in glob.glob(str(ROOT/'passive_multiturn_v1_*.json')):fixtures.update(json.load(open(p)))
ids=sys.argv[1:] or sorted(fixtures)
out=[]
for cid in ids:
 try:
  r=compare_card(cid,fixtures[cid]);out.append(r)
  print(cid,r['result'],'steps',len(r.get('steps',[])),'failed',r.get('failed_step'),'chance',r.get('chance_nodes',0),flush=True)
 except Exception as e:
  out.append({'id':cid,'result':'ERROR','error':repr(e)});print(cid,'ERROR',repr(e),flush=True)
name='passive_multiturn_compare_'+('all' if len(ids)>5 else '_'.join(ids))
path=ROOT/(name+'.json');json.dump(out,open(path,'w'),indent=2)
from collections import Counter
print('WROTE',path,Counter(x['result'] for x in out),'TOTAL',len(out))
