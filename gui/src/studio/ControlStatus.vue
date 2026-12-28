<script setup>
import { inject } from 'vue'
const { link } = inject('studio')
</script>
<template>
  <details class="group" @toggle="$event.target.open && link.series.check()">
    <summary>操作检测</summary>
    <p class="smalltext">
      急停键 Ctrl+Alt+. ·
      {{ link.series.state.diagnostic?.post ? '可用' : '未就绪' }}
    </p>
    <p class="smalltext">
      请保持目标窗口打开。后台点击需要目标程序接受窗口消息。若急停键被占用，请解除冲突后重新启动棋眸。
    </p>
  </details>
</template>
