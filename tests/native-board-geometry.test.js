import test from 'node:test';
import assert from 'node:assert/strict';
import { findNativeLargePieceAt, nativeLargePieceDescriptor, parseNativeSquare } from '../src/native-board-geometry.js';
import { largeBodyClipPath } from '../src/large-piece-geometry.js';

test('Native 2x2 large-piece descriptor keeps a complete footprint when missing-cell metadata is empty', () => {
  const piece = {
    type: 'big-rook',
    attributes: { largeAnchor: 'c6', missing: '', footprint: 'c6,d6,c5,d5,' },
  };
  const descriptor = nativeLargePieceDescriptor(piece, 'c6');
  assert.equal(descriptor.span, 2);
  assert.deepEqual(descriptor.missing, []);
  assert.equal(descriptor.footprint.length, 4);
  assert.equal(largeBodyClipPath({ attributes: { largeMissingCells: descriptor.missing } }), '');
});

test('Native 2x2 fractured pieces retain shifted anchor, storage square and missing-cell clipping', () => {
  const piece = {
    type: 'big-rook',
    attributes: { largeAnchor: 'b6', missing: '0,', footprint: 'c6,b5,c5,' },
  };
  const descriptor = nativeLargePieceDescriptor(piece, 'c6');
  assert.deepEqual(descriptor.missing, [0]);
  assert.equal(descriptor.anchorSquare, 'b6');
  assert.equal(descriptor.storageSquare, 'c6');
  assert.ok(largeBodyClipPath({ attributes: { largeMissingCells: descriptor.missing } }));
  const snapshot = { board: Array.from({ length: 8 }, () => Array(8).fill(null)) };
  snapshot.board[2][2] = piece;
  assert.equal(findNativeLargePieceAt(snapshot, 'b5').storageSquare, 'c6');
  assert.equal(findNativeLargePieceAt(snapshot, 'b6'), null); // The missing top-left cell is not occupied.
});

test('Native Omega Chesstron uses a 3x3 footprint and board flipping preserves square parsing', () => {
  const piece = {
    type: 'omega-chesstron',
    attributes: { largeAnchor: 'c6', missing: '', footprint: 'c6,d6,e6,c5,d5,e5,c4,d4,e4,' },
  };
  const descriptor = nativeLargePieceDescriptor(piece, 'c6');
  assert.equal(descriptor.span, 3);
  assert.equal(descriptor.footprint.length, 9);
  assert.deepEqual(parseNativeSquare('c6'), { row: 2, col: 2 });
  assert.equal(parseNativeSquare('z9'), null);
});
