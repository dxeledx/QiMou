import test from 'node:test'
import assert from 'node:assert/strict'
import { advance, readFen, inCheck, moves } from '../src/studio/position.js'
import {
  documentFor,
  recordMoves,
  append,
  stateOf,
} from '../src/studio/notation.js'
import { checkPolicy } from '../src/studio/perpetual.js'

const red = '3k5/3R5/9/9/4P4/9/9/9/9/4K4 b - - 0 1'
const black = '4k4/9/9/9/9/4p4/9/9/3r5/3K5 w - - 0 1'
function board(fen, line) {
  const doc = documentFor(readFen(fen, 'xiangqi'))
  for (const uci of line.split(' '))
    recordMoves(doc, [{ uci, after: advance(stateOf(doc), uci) }])
  return doc
}
for (const [side, root, line, repeat] of [
  ['红', red, 'd9e9 d8e8 e9d9', 'e8d8'],
  ['黑', black, 'd0e0 d1e1 e0d0', 'e1d1'],
]) {
  test(
    side + '方单方长将只排除重复将军，仍可选择新的将军和其他合法着法',
    () => {
      const doc = board(root, line),
        p = stateOf(doc),
        res = checkPolicy(doc)
      assert.deepEqual(res.blocked, [repeat])
      assert.deepEqual(
        res.only,
        moves(p).filter((x) => x !== repeat),
      )
      assert(res.only.length > 0)
      assert(inCheck(advance(p, repeat)))
      doc.cursor--
      assert.deepEqual(checkPolicy(doc, line.split(' ').at(-1)).blocked, [
        repeat,
      ])
      assert(!checkPolicy(doc).only)
    },
  )
}
test('断流、编辑、旁支、未形成循环或揭棋均不能误判长将', () => {
  const d = board(red, 'd9e9 d8e8 e9d9')
  const f = d.nodes[d.cursor].fen
  append(d, { fen: f, source: 'gap' })
  assert(!checkPolicy(d).only)
  d.cursor = 1
  assert(!checkPolicy(d).only)
  d.cursor = 3
  d.variant = 'jieqi'
  assert(!checkPolicy(d).only)
})
test('往返而没有将军不触发长将', () => {
  const d = board('3k5/9/9/9/4P4/9/9/9/8R/4K4 w - - 0 1', 'i1i2 d9e9 i2i1')
  assert(!checkPolicy(d).only)
})
