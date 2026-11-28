import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const ROOT=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const css=fs.readFileSync(path.join(ROOT,'src/style.css'),'utf8');
const html=fs.readFileSync(path.join(ROOT,'index.html'),'utf8');

test('UI-07 palette follows the screenshot-confirmed light ivory/sage canvas and dark ink',()=>{
  assert.match(css,/color-scheme:light/);
  assert.match(css,/--page:#f0f2eb/);
  assert.match(css,/--panel:#fffefb/);
  assert.match(css,/--ink:#202625/);
  assert.match(css,/--muted:#66716d/);
  assert.match(css,/--gold:#efc96f/);
});

test('UI-07 panels and buttons use dark outlines with compact hard lower shadows',()=>{
  assert.match(css,/\.panel\{[^}]*border:2px solid var\(--line\)/s);
  assert.match(css,/\.panel\{[^}]*box-shadow:0 4px 0 var\(--shadow\)/s);
  assert.match(css,/\.toolbar button[^}]*border:2px solid var\(--line\)/s);
  assert.match(css,/box-shadow:0 3px 0 var\(--shadow\)/);
  assert.match(css,/\.toolbar \.primary-action[^}]*background:#f1cd7a/s);
});

test('UI-07 card artwork preserves its source landscape aspect ratio and object containment',()=>{
  assert.match(css,/\.card-art-frame\{[^}]*aspect-ratio:400\/229/s);
  assert.match(css,/\.card-art-image\{[^}]*object-fit:contain/s);
  assert.match(css,/\.card-entry\.selected\{/);
  assert.match(css,/\.draft-card:hover:not\(:disabled\)/);
});

test('UI-07 board move, capture, card-target, selected and focus states remain visibly distinct',()=>{
  assert.match(css,/\.square\.selected\{/);
  assert.match(css,/\.square\.move-target:after/);
  assert.match(css,/\.square\.capture-target:after/);
  assert.match(css,/\.square\.card-target\{/);
  assert.match(css,/\.square\.card-selected\{/);
  assert.match(css,/\.square:focus-visible\{/);
});

test('UI-07 responsive rules explicitly cover 1024-class tablet, 800, 600 and 480 breakpoints',()=>{
  assert.match(css,/@media\(max-width:1100px\) and \(min-width:801px\)/);
  assert.match(css,/@media\(max-width:800px\)/);
  assert.match(css,/@media\(max-width:600px\)/);
  assert.match(css,/@media\(max-width:480px\)/);
  assert.match(html,/name="viewport" content="width=device-width, initial-scale=1"/);
});

test('UI-07 hover, active, focus-visible and reduced-motion states are defined without JavaScript changes',()=>{
  assert.match(css,/button:hover:not\(:disabled\)/);
  assert.match(css,/button:active:not\(:disabled\)/);
  assert.match(css,/button:focus-visible/);
  assert.match(css,/@media\(prefers-reduced-motion:reduce\)/);
  assert.match(css,/transition:none!important/);
});

test('UI-07 styling keeps all runtime resources local and does not import remote fonts',()=>{
  assert.doesNotMatch(html,/(?:src|href)=["']https?:\/\//i);
  assert.doesNotMatch(css,/@import\s+url\(/i);
  assert.doesNotMatch(css,/url\(["']?https?:\/\//i);
  assert.doesNotMatch(css,/fonts\.googleapis\.com|fonts\.gstatic\.com/i);
});
