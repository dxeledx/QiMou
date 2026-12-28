<script setup>
import { computed, inject } from 'vue'
import { team } from './position.js'
const { link } = inject('studio')
const { ui: u, control: c, series } = link
const r = series.state
const methods = [
  [
    'window',
    '后台点击',
    '向原窗口发送点击。后台时仅给这次窗口事件带上 ⌘ 标记，不按下键盘上的按键。',
  ],
  ['direct', '窗口直送', '不带修饰键，适合自行接受后台点击的客户端。'],
  ['mouse', '前台鼠标', '使用系统鼠标，目标窗口须在前台且无遮挡。'],
  ['ax', '系统控件', '在前台按下可访问的棋格或按钮，不适用于整块画布。'],
  [
    'adb',
    '安卓触控',
    '直接触控已授权手机。游戏应保持在手机前台，Mac 可以继续做其他事。',
  ],
]
const channels = [
  { key: 'move', title: '自动走棋', field: 'route' },
  { key: 'series', title: '自动续盘', field: 'roundRoute' },
]
const phone = computed(
  () => u.route === 'adb' || u.roundRoute === 'adb' || r.chooseDevice,
)
const front = computed(
  () =>
    (c.armed.value && ['mouse', 'ax'].includes(u.route)) ||
    (r.armed && ['mouse', 'ax'].includes(u.roundRoute)),
)
function toggle(channel, event) {
  // 原生授权可能被拒绝。开关只显示宿主已经确认的状态。
  const move = channel.key === 'move'
  event.currentTarget.checked = move ? c.armed.value : r.armed
  if (move) series.manualPlay()
  else series.toggle()
}
function change(channel, event) {
  const method = event.target.value
  event.target.value = u[channel.field]
  series.chooseInput(channel.key, method)
}
function description(method) {
  return methods.find(([key]) => key === method)?.[2]
}
</script>
<template>
  <section class="group automation">
    <div v-for="channel in channels" :key="channel.key" class="operation">
      <div class="operation-main">
        <label class="switch">
          <input
            type="checkbox"
            :aria-label="channel.title"
            :checked="channel.key === 'move' ? c.armed.value : r.armed"
            :disabled="
              channel.key === 'move'
                ? c.arming.value ||
                  (!c.armed.value &&
                    (!link.actionable.value || r.changing === channel.key))
                : r.arming ||
                  (!r.armed && (u.paused || r.changing === channel.key))
            "
            @change="toggle(channel, $event)"
          /><span></span
          >{{
            channel.key === 'move' && c.once.value ? '仅本手' : channel.title
          }}
        </label>
        <select
          :value="u[channel.field]"
          :aria-label="channel.title + '点击方式'"
          :title="description(u[channel.field])"
          :disabled="
            !!r.changing ||
            (channel.key === 'move'
              ? c.arming.value || c.sending.value
              : r.arming || r.settling)
          "
          @change="change(channel, $event)"
        >
          <option
            v-for="[key, name, help] in methods"
            :key="key"
            :value="key"
            :title="help"
          >
            {{ name }}
          </option>
        </select>
      </div>
      <div v-if="channel.key === 'move'" class="operation-info" role="status">
        <b v-if="c.side.value" :class="{ red: c.side.value === 'red' }"
          >我执{{ team(c.side.value) }}</b
        >
        <span
          :class="{
            danger: c.needsPermission.value,
            good: c.armed.value && !c.waitingForChange.value,
          }"
        >
          {{ c.shortHint.value }}
        </span>
      </div>
      <div v-else class="operation-info">
        <span :class="{ good: r.armed }">
          {{
            r.armed
              ? r.triggered
                ? '等待新局'
                : !r.completed
                  ? '等待结算'
                  : '已续 ' +
                    r.completed +
                    (r.plan?.limit ? ' / ' + r.plan.limit : '') +
                    ' 局'
              : r.reason ||
                (r.plan?.steps?.length
                  ? r.plan.steps.length + ' 个目标'
                  : '尚未设定目标')
          }}
        </span>
        <button
          class="textlink"
          :disabled="u.paused || r.armed || r.arming"
          @click="series.setup"
        >
          <i class="mdi mdi-camera-outline" aria-hidden="true"></i> 截图选点
        </button>
      </div>
    </div>
    <div v-if="phone" class="row phone-row">
      <select
        v-model="u.device"
        aria-label="安卓设备"
        class="grow"
        :disabled="series.deviceBusy() || r.checking"
      >
        <option value="">选择安卓设备</option>
        <option
          v-for="device in r.phoneChoices"
          :key="device.serial"
          :value="device.serial"
        >
          {{ device.model }} · {{ device.serial.slice(-6) }}
        </option>
      </select>
      <button
        class="small"
        :disabled="r.checking || series.deviceBusy()"
        @click="series.phoneList"
      >
        {{ r.checking ? '检测中…' : '检测设备' }}
      </button>
    </div>
    <div v-if="front" class="operation-info">
      <span>前台方式需要目标窗口可见</span>
      <button class="textlink" @click="link.returnToSource">置前</button>
    </div>
    <div
      v-else-if="
        !c.armed.value &&
        !r.armed &&
        u.route === 'window' &&
        u.roundRoute === 'window'
      "
      class="muted smalltext"
    >
      后台点击不移动鼠标，请保持目标窗口打开。
    </div>
  </section>
</template>
<style scoped>
.automation {
  display: grid;
  gap: 12px;
}
.operation {
  min-width: 0;
  display: grid;
  gap: 7px;
}
.operation + .operation {
  border-top: 1px solid var(--line);
  padding-top: 12px;
}
.operation-main {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  align-items: center;
  gap: 12px;
}
.operation-main label {
  white-space: nowrap;
  font-weight: 600;
}
.operation-main select {
  min-width: 0;
  width: 100%;
  max-width: 165px;
  justify-self: end;
  font-size: 13px;
}
.operation-info {
  display: flex;
  align-items: center;
  gap: 9px;
  font-size: 13px;
  color: var(--muted);
  line-height: 1.5;
}
.operation-info b {
  white-space: nowrap;
}
.operation-info button {
  margin-left: auto;
  white-space: nowrap;
}
.phone-row select {
  min-width: 0;
}
</style>
