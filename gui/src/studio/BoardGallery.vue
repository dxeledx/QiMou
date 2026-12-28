<script setup>
import { boards } from './boards.js'
import BoardGround from './BoardGround.vue'
const selection = defineModel()
</script>
<template>
  <section class="board-gallery" aria-label="棋盘主题">
    <button
      v-for="(t, id) in boards"
      :key="id"
      :aria-pressed="id === selection"
      :data-board="id"
      @click="selection = id"
    >
      <svg viewBox="0 294 952 470" aria-hidden="true">
        <BoardGround :kind="id" :uid="'sample-' + id" />
        <path
          d="M0 374H952M0 475H952M0 576H952M0 676H952M76 274V780M876 274V780M276 274V475M676 274V475M276 576V780M676 576V780"
          :stroke="t.ink"
          stroke-width="7"
          opacity=".75"
        />
        <g
          v-for="i in [0, 1]"
          :key="i"
          :transform="i ? 'translate(675 434)' : 'translate(276 624)'"
          :color="i ? t.black || '#222' : t.red || '#ac281c'"
        >
          <circle cy="10" r="105" fill="#321d17" opacity=".34" />
          <circle
            r="104"
            stroke="#fceacb"
            stroke-width="5"
            :fill="
              i && id === 'night'
                ? '#1b2735'
                : t.disc === 'amber' || id === 'maple'
                  ? '#ffe4b4'
                  : '#fffaf0'
            "
          />
          <circle r="89" stroke="currentColor" fill="none" stroke-width="6" />
          <text
            fill="currentColor"
            text-anchor="middle"
            y="49"
            font-weight="bold"
            font-size="139"
            font-family="Kaiti SC,KaiTi,serif"
          >
            {{ i ? '將' : '帥' }}
          </text>
        </g>
      </svg>
      <span>{{ t.name }}</span>
      <i v-if="id === selection" class="mdi mdi-check-circle" />
    </button>
  </section>
</template>
<style scoped>
.board-gallery {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 9px;
  margin: 14px 0 18px;
}
.board-gallery button {
  position: relative;
  display: grid;
  gap: 5px;
  padding: 3px 3px 6px;
  border-radius: 9px;
  border: 1px solid var(--line);
  font-size: 12px;
  height: auto;
  min-width: 0;
  color: var(--ink);
  background: var(--surface);
  line-height: 1.34;
}
.board-gallery button:hover {
  border-color: var(--muted);
}
.board-gallery button[aria-pressed='true'] {
  border-color: var(--brand, #108066);
  box-shadow: 0 0 0 1px var(--brand, #108066);
  font-weight: 650;
}
.board-gallery svg {
  display: block;
  border-radius: 6px;
  width: 100%;
}
.board-gallery .mdi {
  position: absolute;
  top: 6px;
  right: 6px;
  border-radius: 50%;
  font-size: 16px;
  background: white;
  color: #087960;
  width: 16px;
  line-height: 16px;
}
</style>
