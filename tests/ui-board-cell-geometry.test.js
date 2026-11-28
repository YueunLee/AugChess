import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';

const css = await readFile(new URL('../src/style.css', import.meta.url), 'utf8');
const sourceCss = await readFile(new URL('../src/original-piece-visuals.css', import.meta.url), 'utf8');
const editorCss = await readFile(new URL('../src/simple-editor-local.css', import.meta.url), 'utf8');
const editorJs = await readFile(new URL('../src/board-editor.js', import.meta.url), 'utf8');

function rulesFor(selector, source=css) {
  const escaped=selector.replace(/[.*+?^${}()|[\]\\]/gu,'\\$&');
  return [...source.matchAll(new RegExp(`${escaped}\\s*\\{([^}]*)\\}`, 'gu'))].map(match=>match[1]);
}
function declarations(rules) {
  const result=new Map();
  for(const rule of rules)for(const raw of rule.split(';')){
    const index=raw.indexOf(':');
    if(index<0)continue;
    result.set(raw.slice(0,index).trim(),raw.slice(index+1).trim().replace(/\s+/gu,''));
  }
  return result;
}

const boardDeclarations=declarations(rulesFor('.board'));
const squareDeclarations=declarations(rulesFor('.square'));

test('board defines eight equal, zero-minimum row tracks independent of piece content', () => {
  assert.equal(boardDeclarations.get('grid-template-rows'),'repeat(8,minmax(0,1fr))');
});

test('board defines eight equal columns and keeps a square outer geometry', () => {
  assert.equal(boardDeclarations.get('grid-template-columns'),'repeat(8,minmax(0,1fr))');
  assert.match(boardDeclarations.get('aspect-ratio')??'',/^1(?:\/1)?$/u);
});

test('square grid items cannot impose intrinsic minimum dimensions on board tracks', () => {
  assert.equal(squareDeclarations.get('min-width'),'0');
  assert.equal(squareDeclarations.get('min-height'),'0');
});

test('large-piece overlays span their full footprint and pass pointer events to physical squares', () => {
  assert.match(sourceCss,/\.piece-token\s*\{[^}]*background-size:\s*contain/isu);
  assert.match(css,/\.piece-large-overlay\{[^}]*width:calc\(100% \* var\(--large-piece-span,2\)\);height:calc\(100% \* var\(--large-piece-span,2\)\)/u);
  assert.match(css,/\.piece-large-overlay\{[^}]*pointer-events:none/u);
  assert.doesNotMatch(boardDeclarations.get('overflow')??'',/hidden/iu);
});


test('Simple Board Editor defines both source square-color tokens in its own scope', () => {
  const editorTokens=declarations(rulesFor('.simple-board-editor',editorCss));
  assert.equal(editorTokens.get('--light-square'),'var(--board-light,#ded7c9)');
  assert.equal(editorTokens.get('--dark-square'),'var(--board-dark,#718879)');
  assert.notEqual(editorTokens.get('--light-square'),editorTokens.get('--dark-square'));
});

test('move and capture indicators are positioned at the geometric center of each square', () => {
  const targetRule=declarations(rulesFor('.square.move-target:after,.square.capture-target:after'));
  assert.equal(targetRule.get('left'),'50%');
  assert.equal(targetRule.get('top'),'50%');
  assert.equal(targetRule.get('transform'),'translate(-50%,-50%)');
  assert.equal(targetRule.get('pointer-events'),'none');
});


test('Board Editor continues to assign alternating light and dark classes to all 64 cells', () => {
  assert.match(editorJs, /for\(let visualRow=0;visualRow<8;visualRow\+\+\)for\(let visualCol=0;visualCol<8;visualCol\+\+\)/u);
  assert.match(editorJs, /simple-editor-square '\+\(\(r\+c\)%2\?'dark':'light'\)/u);
});
