import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile,access} from 'node:fs/promises';
import {createHash} from 'node:crypto';

const sourceCss=await readFile(new URL('../src/original-source-effects.css',import.meta.url),'utf8');
const baseCss=await readFile(new URL('../src/style.css',import.meta.url),'utf8');
const pieceCss=await readFile(new URL('../src/original-piece-visuals.css',import.meta.url),'utf8');
const editorCss=await readFile(new URL('../src/simple-editor-reference.css',import.meta.url),'utf8');
const html=await readFile(new URL('../index.html',import.meta.url),'utf8');

 test('captured source effect stylesheet is loaded last without replacing local global layout',()=>{
  const base=html.indexOf('./src/style.css');
  const piece=html.indexOf('./src/original-piece-visuals.css');
  const editor=html.indexOf('./src/simple-editor-local.css');
  const source=html.indexOf('./src/original-source-effects.css');
  assert.ok(base>=0&&piece>base&&editor>piece&&source>editor);
  assert.doesNotMatch(sourceCss, /^:root\s*\{/mu);
  assert.doesNotMatch(sourceCss, /^\.board\s*\{/mu);
  assert.doesNotMatch(html,/source-effect-parity\.css/u);
});

test('captured source contains exact board-level effect layers and original cascade values',()=>{
  assert.match(sourceCss,/\.conveyor-marker\s*\{[^}]*z-index:\s*0/u);
  assert.match(sourceCss,/\.conveyor-marker::after\s*\{[^}]*content:\s*"➜"/u);
  assert.match(sourceCss,/\.paladin-aura-area\s*\{[^}]*border:\s*4px solid rgba\(255,255,255,\.98\)/u);
  assert.match(sourceCss,/\.chain-bond-layer\s*\{[^}]*z-index:\s*8/u);
  assert.match(sourceCss,/\.chain-bond\.chain-owner-black\s*\{[^}]*--chain-outline:\s*#151719/u);
  assert.match(sourceCss,/\.chain-bond-link-outline,\s*\.chain-bond-shackle-outline\s*\{[^}]*stroke-width:\s*9/u);
  assert.match(sourceCss,/\.chain-bond-link-metal,\s*\.chain-bond-shackle-metal\s*\{[^}]*stroke-width:\s*4/u);
  assert.match(sourceCss,/\.wanted-target-effect\s*\{[^}]*inset:\s*-11%/u);
  assert.match(sourceCss,/\.grappler-binding-effect\s*\{[^}]*inset:\s*-4%/u);
  assert.match(sourceCss,/\.highway-network:has\(\.north,\.south\):has\(\.east,\.west\)/u);
  assert.match(sourceCss,/\.simple-editor-square\.highway\.highway-connected/u);
  assert.match(sourceCss,/\.square\.king-threat-check::after/u);
});

test('local hand-reconstructed blockers, road geometry and expansion visuals no longer override the captured source',()=>{
  assert.doesNotMatch(baseCss,/\.square\s*>\s*\.blocker\s*\{/u);
  assert.doesNotMatch(baseCss,/\.highway-network\s*\{/u);
  assert.doesNotMatch(baseCss,/\.highway-arm\s*\{/u);
  assert.doesNotMatch(baseCss,/\.expansion-(?:square-effect|friendly|forbidden|destination|synchronized|taboo)\s*\{/u);
  assert.doesNotMatch(baseCss,/\.conveyor-marker\.revolving-door-marker\s*\{/u);
  assert.doesNotMatch(baseCss,/\.paladin-aura-area\s*\{/u);
  assert.doesNotMatch(baseCss,/\.chain-bond-layer\s*\{/u);
});

test('every original artwork URL referenced by extracted source CSS exists and is hash-stable in the asset manifest',async()=>{
  const manifest=JSON.parse(await readFile(new URL('../src/asset-manifest.json',import.meta.url),'utf8'));
  const urls=[...new Set(sourceCss.match(/\/assets\/[A-Za-z0-9._/-]+/gu)??[])].sort();
  assert.ok(urls.length>=8);
  for(const url of urls){
    const bytes=await readFile(new URL(`..${url}`,import.meta.url));
    const digest=createHash('sha256').update(bytes).digest('hex');
    assert.ok(manifest.assets.some(item=>item.sha256===digest),`no manifest asset hash matches ${url}`);
    await access(new URL(`..${url}`,import.meta.url));
  }
});

test('editor and game renderer share the source-equivalent board effect calculations',async()=>{
  const editor=await readFile(new URL('../src/board-editor.js',import.meta.url),'utf8');
  const renderer=await readFile(new URL('../src/board-renderer.js',import.meta.url),'utf8');
  const visuals=await readFile(new URL('../src/board-visuals.js',import.meta.url),'utf8');
  assert.match(editor,/resolveHighwayVisualConnections\(terrainState,r,c,8,8,boardFlipped\)/u);
  assert.match(editor,/resolveRevolvingDoorMarkersAt\(setup\.board,r,c,boardFlipped\)/u);
  assert.match(editor,/resolveSimpleEditorAuraOverlays\(setup\.board,boardFlipped\)/u);
  assert.match(editor,/highway-center/u);
  assert.match(renderer,/const center=doc\.createElement\('i'\);center\.className='highway-center'/u);
  assert.match(visuals,/function resolveRevolvingDoorMarkersAt|export function resolveRevolvingDoorMarkersAt/u);
  assert.match(visuals,/function resolveHighwayVisualConnections|export function resolveHighwayVisualConnections/u);
  assert.match(visuals,/function resolveSimpleEditorAuraOverlays|export function resolveSimpleEditorAuraOverlays/u);
  assert.match(renderer,/renderBoardAuraOverlays\(doc,boardEl,game,visibleColor\)/u);
  assert.match(renderer,/renderChainBondOverlay\(doc,boardEl,game,visibleColor\)/u);
});

test('source piece stylesheet preserves direct-child effect DOM and exact original SVG URL references',async()=>{
  assert.match(pieceCss,/\.piece-status-effect\s*\{[^}]*position:\s*absolute/u);
  assert.match(pieceCss,/\.piece > \.piece-shield-effect/u);
  assert.match(pieceCss,/\.piece > \.piece-protection-effect/u);
  assert.match(pieceCss,/\.piece > \.piece-barrier-effect/u);
  assert.match(pieceCss,/\.piece\.shielded\.protected > \.piece-shield-effect/u);
  const renderer=await readFile(new URL('../src/board-renderer.js',import.meta.url),'utf8');
  assert.match(renderer,/renderOriginalPieceEffects\(doc,square,piece\.effects,piece,game,pieceNode\)/u);
  assert.doesNotMatch(renderer,/pieceEffectLayer|original-piece-effect-layer|colossus-effect-layer/u);
});

test('piece status DOM follows source state classes and exact SVG markup for wanted and grappler-bound',async()=>{
  const renderer=await readFile(new URL('../src/board-renderer.js',import.meta.url),'utf8');
  assert.doesNotMatch(renderer,/piece-effect-\$\{effectClass\}/u);
  assert.match(renderer,/case 'explosive':case 'ghost':case 'stealth':case 'chimera':[\s\S]*?does not append separate nodes\./u);
  assert.match(renderer,/const ORIGINAL_GRAPPLER_BINDING_SVG='<svg aria-hidden="true" xmlns="http:\/\/www\.w3\.org\/2000\/svg" viewBox="0 0 100 100"[\s\S]*?stroke-width="3\.6"[\s\S]*?<\/svg>';/u);
  assert.match(renderer,/node\.innerHTML=ORIGINAL_GRAPPLER_BINDING_SVG/u);
  assert.ok(renderer.includes('stroke-width="2.3"'));
});

test('editor piece previews reproduce original chain, spy, Trojan horse and feudal contract markers',async()=>{
  const renderer=await readFile(new URL('../src/board-renderer.js',import.meta.url),'utf8');
  const editor=await readFile(new URL('../src/board-editor.js',import.meta.url),'utf8');
  assert.match(renderer,/simple-editor-chain-preview-effect/u);
  assert.match(renderer,/simple-editor-spy-preview-effect/u);
  assert.match(renderer,/simple-editor-trojan-preview-effect/u);
  assert.match(renderer,/getPieceImageUrl\('black','knight'\)/u);
  assert.match(renderer,/simple-editor-feudal-link-check/u);
  assert.match(renderer,/badge\.className='feudal-badge'/u);
  assert.match(editor,/editorBoard:setup\.board,row:r,col:c,board:true/u);
  assert.match(editor,/editorBoard:setup\.board,row,col,board:true/u);
  assert.match(editor,/palette:true/u);
  assert.match(editorCss,/\.simple-editor-chain-preview-effect\s*\{/u);
  assert.match(editorCss,/\.simple-editor-feudal-link-check\s*\{/u);
});


test('grudge-loss badges use the original collision-aware placement and become visible after layout',async()=>{
  const renderer=await readFile(new URL('../src/board-renderer.js',import.meta.url),'utf8');
  assert.match(renderer,/function planGrudgeBadges\(count,occupied=\[\]\)/u);
  assert.match(renderer,/GRUDGE_OCCUPIED_SELECTOR='\[class\*="-badge"\],\[class\*="-count"\],\.hp-bar,\.chaos-piece-info-button'/u);
  assert.match(renderer,/function layoutGrudgeBadges\(wrap\)/u);
  assert.match(renderer,/badge\.style\.visibility='visible'/u);
  assert.match(renderer,/registerGrudgeLayout\(pieceNode\)/u);
  assert.match(sourceCss,/\.grudge-loss-badge\s*\{[^}]*visibility:\s*hidden/u);
});

test('status-specific DOM markup matches the original staked, metalized and crown-bearing branches',async()=>{
  const renderer=await readFile(new URL('../src/board-renderer.js',import.meta.url),'utf8');
  assert.match(renderer,/case 'staked':[\s\S]*?badge\.textContent=String\(Math\.min\(9,remaining\)\)/u);
  assert.doesNotMatch(renderer,/staked-count-badge/u);
  assert.match(renderer,/createElementNS\('http:\/\/www\.w3\.org\/2000\/svg','svg'\)/u);
  assert.match(renderer,/crownCountCornerFor\(pieceNode\)/u);
  assert.match(renderer,/case 'basic-training':\s*case 'trojan-horse':[\s\S]*?break;/u);
  assert.match(renderer,/case 'basic-training':\s*\{\s*const badge=appendOverlay\(doc,overlayTarget,'basic-training-badge'/u);
  assert.doesNotMatch(renderer,/case 'trojan-horse':[\s\S]{0,220}simple-editor-trojan-preview-effect/u);
});
