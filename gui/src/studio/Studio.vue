<script setup>
import { provide, computed, onMounted, onUnmounted } from 'vue'
import { useStudio } from './useStudio.js'
import ContinueSetup from './ContinueSetup.vue'
import Board from './Board.vue'
import Dialogs from './Dialogs.vue'
import { team, modeTitle, darkCount, notation, side } from './position.js'
import './studio.css'
import Desktop from './Desktop.vue'
import { useLayout } from './useLayout.js'
const api = useStudio()
provide('studio', api)
const desk = useLayout(api)
provide('desk', desk)
const {
  s,
  prefs,
  scoreText,
  scoreTone,
  mySide,
  pos,
  current,
  variant,
  evalOf: score,
  link,
  e,
  result,
  check,
  line,
  step,
  jump,
  replay,
  undo,
  openDialog,
  changeMode,
  edit,
  notify,
} = api
const ui = link.ui
// 色条沿红黑座位排列，数字取我方视角。两者分别计算，避免重复翻转。
// 重算同一局时，色条保留上一次已完成的评估。数字、主线和箭头只采用本次正式结果。
const meterScore = computed(
  () =>
    score.value ||
    (current.value.score?.model === e.model ? current.value.score : null),
)
const value = computed(() =>
  meterScore.value
    ? Math.round(50 + 47 * Math.tanh(meterScore.value.cp / 620))
    : 50,
)
const desc = computed(() =>
  score.value
    ? scoreText(score.value)
    : e.phase === 'thinking'
      ? '计算中'
      : '暂无评分',
)
const suggestion = computed(() => {
  const m =
    e.fen === current.value.fen
      ? e.best || e.pv[0]?.pv[0] || e.live[0]?.pv[0]
      : score.value?.move
  return m ? notation(pos.value, m) : '—'
})
const phase = computed(
  () =>
    ({
      ready: '就绪',
      thinking: '计算中',
      off: '待命',
      error: '未连接',
      recovering: '重连中',
      booting: '加载中',
      stopping: '切换中',
    })[e.phase] || '就绪',
)
const locked = computed(
  () => !!(ui.mode || s.review || s.training || s.editing || s.autoReplay),
)
function clockText(seconds) {
  return (
    String(Math.floor(seconds / 60)).padStart(2, '0') +
    ':' +
    String(Math.floor(seconds % 60)).padStart(2, '0')
  )
}
function controlled(c) {
  return s.ai === 'both' || s.ai === c
}
function remaining(c) {
  return pos.value.cells.filter((v) => side(v) === c).length
}
function action(fn) {
  s.showTools = false
  fn()
}
function outside(event) {
  if (!event.target.closest('.dropdown')) s.showTools = false
}
onMounted(() => document.addEventListener('pointerdown', outside))
onUnmounted(() => document.removeEventListener('pointerdown', outside))
</script>
<template>
  <div
    class="studio"
    :class="{ floating: s.compact, desktop: true, contrast: prefs.contrast }"
    :style="desk?.style"
    lang="zh-CN"
    :data-theme="prefs.theme"
  >
    <div
      v-if="ui.choices?.length"
      class="win-targets"
      @click.self="ui.choices = null"
    >
      <section role="dialog" aria-label="选择窗口">
        <div class="row spread">
          <b>选择游戏或投屏窗口</b>
          <button class="small" @click="ui.choices = null">取消</button>
        </div>
        <button
          class="standard"
          v-for="item in ui.choices"
          :key="item.id"
          @click="link.follow(item.id)"
        >
          {{ item.title }}
        </button>
      </section>
    </div>
    <template v-if="s.compact">
      <div class="float-head row">
        <img src="../assets/studio-badge.png" width="27" height="27" alt="" />
        <b>{{ modeTitle(variant) }}</b
        ><span class="muted smalltext ellipsis">{{
          ui.mode ? ui.label : '本地分析'
        }}</span>
        <span class="spacer"></span>
        <button class="icon" title="翻转" @click="s.flipped = !s.flipped">
          <i aria-hidden="true" class="mdi mdi-swap-vertical"></i>
        </button>
        <button
          class="icon"
          title="恢复完整窗口 Ctrl+Shift+M"
          @click="api.compact"
        >
          <i aria-hidden="true" class="mdi mdi-arrow-expand"></i>
        </button>
      </div>
      <div class="float-body">
        <div class="float-score row">
          <b :class="pos.turn">{{
            ui.mode && !ui.known ? '轮次待定' : team(pos.turn) + '走'
          }}</b>
          <strong>{{
            result || (!ui.mode || ui.known ? suggestion : '')
          }}</strong>
          <span class="spacer"></span
          ><b :class="scoreTone(score)" title="我方得分">{{ desc }}</b>
        </div>
        <div class="game-board">
          <div class="meter" :class="{ flipped: s.flipped }">
            <div :style="{ height: value + '%' }"></div>
          </div>
          <Board />
        </div>
        <div class="float-msg row">
          <span
            class="dot"
            :class="{ idle: ui.mode && ui.phase !== 'locked' }"
          ></span>
          <span class="ellipsis" v-if="desk">{{ desk.task }}</span
          ><b class="good" v-if="desk?.time">{{ desk.time }}</b>
          <span class="ellipsis" v-else>{{
            ui.mode
              ? link.control.armed.value
                ? link.control.shortHint.value
                : link.brief.value
              : phase
          }}</span>
          <span class="spacer"></span
          ><span v-if="ui.mode">{{ desk?.signal || ui.count + ' 枚' }}</span>
        </div>
      </div>
      <div class="float-foot">
        <button
          v-if="!ui.mode"
          class="small solid"
          @click="link.action('pick')"
        >
          选择窗口
        </button>
        <template v-else>
          <template v-if="!ui.known || ui.estimated"
            ><button
              v-for="color in ['red', 'black']"
              :key="color"
              class="small"
              @click="link.selectTurn(color)"
            >
              {{ team(color) }}走
            </button></template
          >
          <button class="small" v-if="ui.mode === 'live'" @click="link.pause">
            {{ ui.paused ? '继续' : '暂停' }}
          </button>
          <button class="small danger" @click="link.stop">停止</button>
        </template>
        <button
          :class="{ pale: link.control.enabled.value }"
          class="small"
          @click="link.control.request"
        >
          {{ link.control.enabled.value ? '关自动' : '自动走棋' }}
        </button>
        <button
          class="small stop-all"
          v-if="link.control.enabled.value || link.series.state.armed"
          @click="api.emergency"
        >
          急停
        </button>
        <button class="small" @click="api.compact">展开</button>
      </div>
    </template>
    <Desktop v-else />
    <Dialogs /><ContinueSetup v-if="s.modal === 'series'" />
    <div
      class="studio-toast"
      role="status"
      v-if="s.toast"
      :class="{ error: s.toastError }"
    >
      {{ s.toast }}
    </div>
  </div>
</template>
