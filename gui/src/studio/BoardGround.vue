<script setup>
import { computed } from 'vue'
import { boardOf } from './boards.js'

const props = defineProps({ kind: String, uid: String })
const theme = computed(() => boardOf(props.kind))
// 缩略图、实盘和导出图可同时挂载，图案和裁切路径的引用只指向本张 SVG。
const id = (k) => props.uid + '-' + k
const paint = (k) => 'url(#' + id(k) + ')'
const blooms = [
  [0, 0, 1],
  [28, -8, 0.74],
  [54, -18, 0.93],
  [82, -11, 0.6],
  [113, -34, 0.84],
  [138, -42, 0.51],
  [41, 26, 0.8],
  [64, 29, 0.46],
  [96, 19, 0.72],
  [155, -54, 0.65],
  [196, -70, 0.46],
]
const peaks = [
  'M0 128L0 55 18 61 38 46 45 47 60 32 78 28 96 0 107 16 117 14 141 42 146 39 166 61 190 70 222 85 246 78 259 85 285 75 319 92 347 95 367 101 389 94 432 115 507 116 521 128Z',
  'M0 128V38L22 54 38 47 56 61 73 59 101 81 130 57 144 64 166 53 186 68 195 67 217 89 259 98 307 100 356 119 443 128Z',
  'M0 128V74L42 66 61 78 96 88 140 112 178 116 211 128Z',
]
</script>
<template>
  <g pointer-events="none">
    <defs>
      <clipPath :id="id('clip')"
        ><rect x="1" y="1" width="950" height="1050" rx="22"
      /></clipPath>
      <linearGradient :id="id('ground')" x2=".78" y2="1">
        <stop :stop-color="theme.base[0]" /><stop
          offset=".51"
          :stop-color="theme.base[1]"
        /><stop offset="1" :stop-color="theme.base[2]" />
      </linearGradient>
      <linearGradient :id="id('wash')" x2="0" y2="1">
        <stop :stop-color="theme.wash" /><stop
          offset=".84"
          :stop-color="theme.wash"
          stop-opacity=".15"
        /><stop offset="1" :stop-color="theme.wash" stop-opacity=".03" />
      </linearGradient>
      <linearGradient :id="id('metal')" x2=".9" y2="1">
        <stop stop-color="#ac7534" /><stop
          offset=".28"
          stop-color="#fce1a7"
        /><stop offset=".53" stop-color="#bd874b" /><stop
          offset=".72"
          stop-color="#f8d297"
        /><stop offset="1" stop-color="#936731" />
      </linearGradient>
      <pattern
        v-if="kind === 'maple' || kind === 'rose'"
        :id="id('wood')"
        width="303"
        height="532"
        patternUnits="userSpaceOnUse"
        :patternTransform="kind === 'rose' ? 'rotate(89)' : 'rotate(0)'"
      >
        <path
          v-for="n in 55"
          :key="n"
          :d="
            'M' +
            n * 5.6 +
            ' -3 q' +
            ((n % 6) - 3) * 4 +
            ' 92 0 134 t0 134t0 134t0 134'
          "
          :stroke="n % 3 ? '#441306' : '#fff2b6'"
          :stroke-width="(1 + (n % 5)) * 0.52"
          :opacity="kind === 'rose' ? 0.09 : 0.043"
          fill="none"
        />
        <path
          v-if="kind === 'rose'"
          v-for="n in 6"
          :key="'curl' + n"
          :d="
            'M150 0C150 124 ' +
            (63 + n * 11) +
            ' 186 151 372T150 532 M150 0C150 124 ' +
            (241 - n * 11) +
            ' 186 151 372T150 532'
          "
          fill="none"
          stroke="#38130a"
          stroke-width="1.2"
          opacity=".1"
        />
      </pattern>
      <pattern
        :id="id('waves')"
        width="62"
        height="32"
        patternUnits="userSpaceOnUse"
      >
        <g
          v-for="(tx, i) in [
            'translate(0 31)',
            'translate(62 31)',
            'translate(31 15)',
            'translate(31 47)',
            'translate(0 -1)',
            'translate(62 -1)',
          ]"
          :key="tx"
          :transform="tx"
        >
          <path
            v-for="n in [5, 4, 3, 2, 1]"
            :key="n"
            :d="
              'M-' +
              n * 6.2 +
              ' 0a' +
              n * 6.2 +
              ' ' +
              n * 6.2 +
              ' 0 0 1 ' +
              n * 12.4 +
              ' 0'
            "
            :stroke="theme.wash"
            :fill="theme.base[1]"
            stroke-width="1.4"
          />
        </g>
      </pattern>
      <g
        :id="id('corner')"
        stroke="currentColor"
        stroke-width="2.3"
        fill="none"
      >
        <path
          d="M0 94V0h94M6 60V36h29V6h25 M6 6h23v22H13V13h9v8h-4M12 51h14v-9h-7M51 12v14h-9v-7"
        />
      </g>
      <g v-if="kind === 'bloom'" :id="id('flower')">
        <path
          v-for="k in 5"
          :key="k"
          :transform="'rotate(' + 72 * k + ')'"
          d="M0 2C-4 0-13-13-3-16L0-13 3-16C12-15 7-2 0 2"
          fill="#d06b78"
          stroke="#fff1da"
          stroke-width="1.1"
        />
        <circle r="4.8" fill="#ad3b47" /><circle r="2.4" fill="#ffe284" />
      </g>
      <g v-if="kind === 'bloom'" :id="id('sprig')">
        <path
          d="M-15 13Q50 -18 102 -22L150 -54 199 -70 152 -49 118 -20 146 -20Q68 -19 20 4L59 25 100 17 59 28 15 8 -15 28Z"
          fill="#744231"
        />
        <use
          v-for="([x, y, size], i) in blooms"
          :key="i"
          :href="'#' + id('flower')"
          :transform="
            'translate(' +
            x +
            ' ' +
            y +
            ') scale(' +
            size +
            ') rotate(' +
            i * 41 +
            ')'
          "
        />
      </g>
    </defs>
    <rect
      x="1"
      y="1"
      width="950"
      height="1050"
      rx="22"
      :fill="paint('ground')"
      stroke="#4e2d1826"
      stroke-width="2"
    />
    <g :clip-path="paint('clip')" :color="theme.wash">
      <rect
        v-if="kind === 'maple' || kind === 'rose'"
        width="952"
        height="1052"
        :fill="paint('wood')"
      />
      <g v-if="kind === 'mist'">
        <circle cx="729" cy="302" r="84" fill="#d36941" opacity=".14" />
        <g
          v-for="(pose, j) in [
            'translate(952 125) scale(-2.2 2.83)',
            'translate(0 215) scale(1.85 2.1)',
            'translate(0 632) scale(2.55 3.4)',
            'translate(952 717) scale(-1.9 2.7)',
            'translate(952 469) scale(-.86 .78)',
            'translate(0 444) scale(.83 .98)',
          ]"
          :key="j"
          :transform="pose"
        >
          <path
            v-for="(d, i) in peaks"
            :key="i"
            :d="d"
            :fill="paint('wash')"
            :opacity="(j > 3 ? 0.42 : 0.11) + i * 0.06"
          />
        </g>
        <g fill="currentColor" opacity=".83" transform="translate(474 502)">
          <path
            d="M-48 39Q-1 45 47 37L34 46H-35Z M-4 36L-6-11Q-9 16-27 33Z M0 35L-3-4Q6 18 25 33Z"
          />
          <path
            d="M-4-14V41M-62 50h100m-49 5h34m-52 4h10m50-6h45"
            stroke="currentColor"
            stroke-width="1.5"
          />
        </g>
        <path
          d="M381 512q6-4 13 3q5-10 12-9m75-27q6-3 11 3q2-7 11-8m24 31q7-2 13 3q4-9 11-9"
          fill="none"
          stroke="currentColor"
          stroke-width="2.4"
          stroke-linecap="round"
        />
      </g>
      <g v-if="kind === 'bloom'">
        <use
          :href="'#' + id('sprig')"
          transform="translate(0 180) scale(2.05)"
          opacity=".23"
        />
        <use
          :href="'#' + id('sprig')"
          transform="translate(952 900) scale(-2.3 -2.3)"
          opacity=".22"
        />
        <use
          :href="'#' + id('sprig')"
          transform="translate(16 546) scale(1.13)"
          opacity=".83"
        />
        <use
          :href="'#' + id('sprig')"
          transform="translate(943 501) scale(-1.12)"
          opacity=".83"
        />
        <use
          :href="'#' + id('flower')"
          transform="translate(481 523) scale(1.62) rotate(17)"
        />
        <path
          v-for="k in 27"
          :key="k"
          d="M0 0Q1-19 12-17Q16-6 0 0Z"
          fill="#bb4960"
          :opacity="k % 3 === 0 ? 0.25 : 0.14"
          :transform="
            'translate(' +
            ((k * 231) % 910) +
            ' ' +
            ((k * 337) % 1025) +
            ') rotate(' +
            k * 51 +
            ')'
          "
        />
      </g>
      <g v-if="kind === 'blue' || kind === 'night'">
        <rect width="952" height="1052" :fill="paint('waves')" opacity=".085" />
        <path
          d="M0 399Q31 490 136 544L359 567Q468 538 603 560C731 580 840 522 952 420V574H0Z"
          :fill="paint('waves')"
          opacity=".47"
        />
        <circle cx="476" cy="526" r="38" :fill="theme.wash" opacity=".94" />
        <circle
          v-if="kind === 'night'"
          cx="492"
          cy="512"
          r="33"
          :fill="theme.base[1]"
        />
        <g v-else stroke="#ecf8ff" stroke-width="3" fill="none">
          <path
            v-for="n in 5"
            :key="n"
            :transform="'translate(0 ' + (491 + n * 9) + ')'"
            d="M448 0Q461-11 476 0T504 0"
          />
        </g>
        <g v-if="kind === 'night'" fill="currentColor">
          <path
            v-for="(p, i) in [
              '484 527',
              '511 496',
              '542 537',
              '404 513',
              '569 521',
              '390 549',
            ]"
            :key="p"
            :transform="
              'translate(' + p + ') scale(' + (i === 0 ? 1.3 : 0.7) + ')'
            "
            d="M0-10Q0-1 8 0Q0 1 0 10Q0 1-8 0Q0-1 0-10Z"
          />
        </g>
      </g>
      <g
        v-if="kind === 'rose'"
        :stroke="paint('metal')"
        stroke-width="3"
        fill="none"
      >
        <path
          v-for="t in ['translate(476 526)', 'translate(476 526) rotate(180)']"
          :key="t"
          :transform="t"
          d="M0 -37L37 0H105M37 0L0 37M28-16h26v-8h-9v20H28M28 16h26v8h-9V4H28M0-23l23 23-23 23"
        />
        <circle cx="476" cy="526" r="10" :fill="paint('metal')" />
      </g>
      <g v-if="theme.wash" :color="theme.dark ? '#f2cf8b' : theme.ink">
        <rect
          x="6"
          y="6"
          width="940"
          height="1040"
          rx="18"
          fill="none"
          :stroke="theme.dark ? paint('metal') : 'currentColor'"
          :stroke-width="theme.dark ? 5 : 2"
          opacity=".78"
        />
        <use
          v-for="t in [
            'translate(12 12)',
            'translate(940 12) scale(-1 1)',
            'translate(12 1040) scale(1 -1)',
            'translate(940 1040) scale(-1 -1)',
          ]"
          :key="t"
          :transform="t + ' scale(.59)'"
          :href="'#' + id('corner')"
        />
      </g>
    </g>
  </g>
</template>
