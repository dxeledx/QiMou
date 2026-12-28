import { advance, inCheck, keyOf, moves, legal, parseMove } from './position.js'
import { pathTo, stateOf } from './notation.js'

// 只读取当前变着的连续实盘记录。编辑、断流后接回、缺少中间局面都不能提供连续将军的依据。
function trail(doc) {
  const ids = pathTo(doc).slice(-121)
  const states = [stateOf(doc, ids.at(-1))]
  for (let i = ids.length - 1; i > 0; i--) {
    const node = doc.nodes[ids[i]]
    if (!node.move || node.pair || !/^[a-i]\d[a-i]\d$/.test(node.move)) break
    const prev = stateOf(doc, ids[i - 1])
    const [from, to] = parseMove(node.move)
    if (
      prev.cells[to] !== '.' ||
      !legal(prev, from, to) ||
      keyOf(advance(prev, node.move)) !== keyOf(states[0])
    )
      break
    states.unshift(prev)
  }
  return states
}

// 只在存在替代着法时过滤单方长将。双方互将、一般重复和连续但不循环的将军均不在此列。
// 若后台已假设对手应着，将该着临时接到路径上，不写入真实棋谱。
export function checkPolicy(doc, reply = '') {
  const none = { blocked: [], only: undefined }
  if (doc.variant !== 'xiangqi' || doc.cursor === 0) return none
  const states = trail(doc)
  if (reply) {
    const p = states.at(-1)
    if (!legal(p, ...parseMove(reply))) return none
    states.push(advance(p, reply))
  }
  const p = states.at(-1)
  if (states.length < 4 || !inCheck(states.at(-2))) return none
  const seen = new Set()
  let opponentAlways = true
  for (let i = states.length - 1; i >= 0; i--) {
    const entry = states[i]
    if (entry.turn === p.turn) {
      if (!inCheck(entry)) opponentAlways = false
    } else {
      if (!inCheck(entry)) break
      if (!opponentAlways && states.length - i >= 4) seen.add(keyOf(entry))
    }
  }
  if (!seen.size) return none
  const all = moves(p),
    blocked = all.filter((m) => seen.has(keyOf(advance(p, m))))
  if (!blocked.length || blocked.length === all.length) return none
  return { blocked, only: all.filter((m) => !blocked.includes(m)) }
}
