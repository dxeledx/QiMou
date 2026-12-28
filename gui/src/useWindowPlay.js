import { ref, computed, watch, onUnmounted } from 'vue'
import { decode, sideName } from './vision.js'
import {
  proofBackoff,
  receiptPlan,
  landingBackoff,
  landingVote,
} from './moveReceipt.js'

// 所有开关和凭据仅在这一次选择窗口时有效，不写入用户配置或自动存档。
export function useWindowPlay({
  native,
  record = () => {},
  trace = () => {},
  identity = null,
  safeMove = () => true,
  sourceSession = null,
  revalidate = null,
  game,
  engine,
  mode,
  turn,
  state,
  warn,
  paused,
  auto,
  preview,
  analyse,
  sameFrame,
  stable,
  gap = () => 210,
  route = () => 'window',
  device = () => '',
  // 工作台支持跨局保留开关。两个平台均可使用独立的单手回执协议。
  resilient = false,
  boundedRecovery = resilient,
  allowLanding = () => true,
  checkingButton = () => false,
}) {
  // 解码器会把棋局统一成红下黑上。flipped 保存的是游戏窗口中谁在下方，
  // 它是走棋身份的唯一来源，不能随分析棋盘的本地翻转或上局的我方颜色而改变。
  const side = computed(() =>
      state.value ? (state.value.flipped ? 'black' : 'red') : '',
    ),
    // armed 是这次窗口共享的开关，held 只冻结当前棋局的执行，二者不能相互替代。
    armed = ref(false),
    once = ref(false),
    status = ref('idle'),
    receipt = ref(''),
    sending = ref(false),
    receiptMs = ref(0),
    retries = ref(0),
    landingChecks = ref(0),
    landings = ref(0),
    held = ref(false),
    arming = ref(false),
    changingInput = ref(false),
    message = ref(''),
    needsPermission = ref(false),
    waitingForReceipt = ref(false),
    waitingForChange = ref(false),
    deliveryPhase = ref('idle')
  let key = '',
    generation = 0,
    expected = '',
    confirmTimer = 0,
    retryTimer = 0,
    retryLevel = 0,
    posting = false,
    resumeTimer = 0,
    waitNext = false,
    newGame = false,
    focusOnResume = false,
    binding = false,
    busy = false,
    submittedAt = 0,
    waitTimer = 0,
    landingTimer = 0,
    recovery = null,
    proofBlock = '',
    frameWakeUsed = false,
    earlyWindow = false,
    usedEarlyWindow = false,
    cleanSample = null,
    passiveUsed = false,
    passiveSequence = 0,
    nextSignal = 0,
    signalFailures = 0,
    lastSignalSeq = 0,
    resumeAttempts = 0,
    rebindAttempts = 0,
    rebuiltForPly = false,
    recheckedFen = ''
  // 取帧和复核只读。超时的旧回复不允许签发点击，按下/松开命令绝不按这个规则重试。
  async function readEvidence(op, data) {
    if (!boundedRecovery) return native(op, data)
    let timer
    try {
      return await Promise.race([
        native(op, data),
        new Promise((resolve) => {
          timer = setTimeout(
            () =>
              resolve({
                retry: true,
                waiting: true,
                block: 'frame',
                reason: '原窗口取帧超时',
              }),
            route() === 'adb' ? 6300 : 2150,
          )
        }),
      ])
    } finally {
      clearTimeout(timer)
    }
  }
  function stage(value, extra = {}) {
    status.value = value
    trace(value, { ...extra })
  }
  // 一旦可能已发出第一点，短时间关开开关也不能抹掉这手。仅在真正换盘、换手或确认从未投递时释放。
  let submitted = null
  function samePly() {
    return (
      identity &&
      submitted?.id === identity() &&
      submitted?.fen === game.generateFen()
    )
  }
  function restoreReceipt() {
    if (!samePly()) return false
    expected = submitted.move
    submittedAt = submitted.at
    deliveryPhase.value = 'unknown'
    message.value = '同一手已投递，继续等候回读'
    awaitReceipt(generation, expected)
    return true
  }
  const boardReady = computed(
    () =>
      mode.value === 'live' &&
      !!turn.value &&
      !!state.value &&
      !paused.value &&
      !preview.value &&
      !warn.value &&
      !state.value.uncertain &&
      !state.value.manualReview &&
      game.validationStatus.value === '正常',
  )
  const allowed = computed(
    () => boardReady.value && engine.isEngineLoaded.value,
  )
  // 引擎初次加载可能比棋盘识别慢，允许先开启，但必须等引擎就绪并重新绑定后才能发送。
  const canArm = computed(() => (resilient ? boardReady.value : allowed.value))
  // 预开只表达意图，不持有目标或落子凭据。只在当前进程中等待下一次有效的实时棋盘。
  const queued = ref(false)
  const enabled = computed(() => queued.value || armed.value || arming.value)
  const waiting = computed(() => {
    if (mode.value !== 'live') return '已预开 · 等待连接窗口'
    if (paused.value) return '已预开 · 等待恢复跟随'
    if (route() === 'adb' && !device()) return '已预开 · 请选择安卓设备'
    return '已预开 · 等待棋盘和轮次'
  })
  const hint = computed(() => {
    if (queued.value) return waiting.value
    if (message.value) return message.value
    if (mode.value !== 'live') return '选择游戏或投屏窗口后开启'
    if (!armed.value && !canArm.value) return '请先确认棋盘和当前行棋方'
    if (!armed.value)
      return route() === 'adb'
        ? '先在下方选择安卓设备，再开启触控'
        : route() === 'window'
          ? '定向操作所选窗口下方一方，不移动鼠标'
          : '自动操作原窗口下方一方，请确保游戏窗口可见'
    if (receipt.value) return '已发送着法，等待投屏确认'
    return turn.value === side.value ? '正在等待引擎推荐着法' : '等待对方走棋'
  })
  // 界面仅呈现当前任务和需要用户处理的异常，取帧过程留在连线详情。
  const shortHint = computed(() => {
    if (queued.value) return waiting.value
    if (needsPermission.value) return '请检查控制权限'
    if (arming.value) return '正在开启'
    if (!armed.value) {
      if (message.value && message.value !== '自动走棋已关闭')
        return message.value
      if (route() === 'adb' && !device()) return '请选择安卓设备'
      return canArm.value ? '已就绪' : '等待棋盘和轮次'
    }
    if (waitingForChange.value && receipt.value)
      return '落子未生效，请检查目标窗口'
    if (held.value && waitNext) return '等待新局'
    if (waitingForChange.value && proofBlock === 'window')
      return '等待目标窗口恢复'
    if (waitingForChange.value && proofBlock === 'engine')
      return '等待引擎重新就绪'
    if (waitingForChange.value) return '尚未点击 · 正在重取棋盘'
    if (receipt.value || sending.value) return '正在走棋'
    if (held.value) return '正在恢复本局走棋'
    if (!engine.isEngineLoaded.value) return '等待引擎就绪'
    if (!allowed.value) return '核对当前棋盘'
    return turn.value !== side.value
      ? '等待对方走棋'
      : engine.isThinking.value
        ? '我方思考'
        : '准备走棋'
  })
  function clearRetry() {
    clearTimeout(retryTimer)
    retryTimer = retryLevel = 0
    proofBlock = ''
    frameWakeUsed = false
    earlyWindow = usedEarlyWindow = passiveUsed = false
    cleanSample = null
    passiveSequence = nextSignal = signalFailures = lastSignalSeq = 0
    waitingForChange.value = false
  }
  function clearReceipt() {
    clearTimeout(confirmTimer)
    clearTimeout(landingTimer)
    landingTimer = 0
    if (recovery && key) native('closeHand', recovery.request).catch(() => {})
    recovery = null
    deliveryPhase.value = 'idle'
    receipt.value = ''
    waitingForChange.value = false
    waitingForReceipt.value = false
    expected = ''
  }
  function park(reason, block) {
    proofBlock = block
    cleanSample = null
    waitingForChange.value = true
    stage('等待变化', { reason })
    message.value = reason + ' · 条件恢复后继续'
    record(message.value)
    // 宿主确认恢复的消息有可能先于上一轮异步返回。只消费一次提前到达的通知，
    // 等 finally 解开 busy 后重试，避免本手停在一个永远收不到第二次通知的状态。
    if (block === 'window' && earlyWindow && !usedEarlyWindow) {
      earlyWindow = false
      usedEarlyWindow = true
      const current = generation
      queueMicrotask(() => {
        if (current === generation && proofBlock === 'window') wake('window')
      })
    }
  }
  // 复核预算按真实手次计算。监督计时器和重复画面不能自己恢复预算。
  function retryProof(reason, block = 'frame') {
    if (!resilient && !boundedRecovery) return off(reason)
    if (!armed.value || held.value || expected || retryTimer || proofBlock)
      return
    if (boundedRecovery && retryLevel >= proofBackoff.length)
      return park(reason, block)
    const at = generation
    retries.value++
    stage('等候复核', { retry: retryLevel + 1 })
    message.value = reason + '，正在自动复核'
    const delay = proofBackoff[retryLevel++] ?? 1200
    if (retryLevel === 1) record(message.value)
    retryTimer = setTimeout(() => {
      retryTimer = 0
      if (at !== generation || !armed.value || held.value || expected) return
      tryMove(engine.bestMove.value)
    }, delay)
  }
  // 窗口重新可见、恢复焦点或有效画面恢复才唤醒。普通同盘新帧仅允许额外唤醒一次，
  // 防止 12 Hz 的动画或时钟刷新把复核退避变成持续轮询。
  function wake(cause) {
    if (cause === 'route' && !armed.value && !arming.value) {
      message.value = ''
      needsPermission.value = false
      return
    }
    if (!boundedRecovery || !armed.value) return
    if (cause === 'route' && !expected) {
      if (held.value) retryResume()
      else tryMove(engine.bestMove.value)
      return
    }
    if (expected) {
      const job = recovery
      if (
        (cause === 'window' || cause === 'ready') &&
        (job?.partial || job?.audit) &&
        job.interrupted &&
        !job.reopened &&
        performance.now() - job.at < 10000
      ) {
        job.reopened = true
        job.probes = 0
        job.vote(null)
        scheduleLanding(job)
      }
      return
    }
    if (!proofBlock || posting || busy) {
      if (
        cause === 'window' &&
        !usedEarlyWindow &&
        (busy || binding || retryTimer || resumeTimer)
      )
        earlyWindow = true
      return
    }
    if (cause === 'frame') {
      if (proofBlock !== 'frame' || frameWakeUsed) return
      frameWakeUsed = true
    } else if (cause !== 'window' && cause !== 'ready') return
    if (
      proofBlock === 'window' &&
      cause !== 'window' &&
      !(cause === 'ready' && route() !== 'ax')
    )
      return
    if (proofBlock === 'engine') {
      if (cause === 'frame') return
      rebindAttempts = 0
      engine.invalidate?.()
    }
    if (cause !== 'frame') {
      retryLevel = resumeAttempts = 0
      frameWakeUsed = false
    }
    proofBlock = ''
    waitingForChange.value = false
    if (held.value) retryResume()
    else if (engine.bestMove.value) tryMove(engine.bestMove.value)
    else analyse('recover')
  }
  // 没点过、暂停绑定和已投递是三个阶段。独立的新画面只能唤醒对应阶段，
  // 不能把未收到回执当成没点过。定时器、缓存和重复帧不能提供此证据。
  function resetSamples() {
    cleanSample = null
  }
  function observeCleanFrame(sequence, age = 0, view = null) {
    const job = recovery
    const now = performance.now()
    const resume = proofBlock === 'window' && route() !== 'ax'
    const check = proofBlock === 'frame' && frameWakeUsed
    const audit =
      expected &&
      job &&
      !job.corrected &&
      !job.reopened &&
      (job.partial || job.audit) &&
      !job.reviewing &&
      !landingTimer &&
      job.probes >= landingBackoff.length &&
      now - job.at < 19500
    if (
      !boundedRecovery ||
      !armed.value ||
      once.value ||
      !Number.isSafeInteger(sequence) ||
      sequence < 1 ||
      sequence <= lastSignalSeq ||
      !Number.isFinite(age) ||
      age < 0 ||
      age > (view ? 740 : 480) ||
      !allowed.value ||
      !sameFrame() ||
      busy ||
      binding ||
      posting ||
      changingInput.value ||
      checkingButton() ||
      (view &&
        (view.uncertain ||
          view.review ||
          view.lifted ||
          view.manualReview ||
          view.board !== state.value?.board ||
          view.flipped !== state.value?.flipped))
    ) {
      // 过期或重复的传输包只忽略，不能抹掉仍在有效期内的首张独立样本。
      if (view && sequence > lastSignalSeq && age <= 740) resetSamples()
      return
    }
    if (expected ? !audit : !(resume || check)) return
    // 首次补救后必须有真实解码结果和递增帧号，不能只有时钟或序号在变。
    if (
      (!view && (passiveUsed || resume || audit)) ||
      now < nextSignal ||
      (!held.value && turn.value !== side.value)
    )
      return
    lastSignalSeq = sequence
    const outline = [
      generation,
      identity?.(),
      game.generateFen(),
      expected,
      route(),
      proofBlock,
    ].join('|')
    if (
      !cleanSample ||
      cleanSample.outline !== outline ||
      now - cleanSample.at > 2800
    ) {
      cleanSample = { outline, at: now }
      return
    }
    if (now - cleanSample.at < 180) return
    resetSamples()
    if (audit) {
      job.reopened = true
      job.probes = 0
      job.vote(null)
      job.recovered = true
      trace('画面恢复后复核原手')
      scheduleLanding(job)
      return
    }
    // 连续失败逐级退避。不清除发送锁，也不靠复核结果发起下一轮自查。
    nextSignal = now + [1400, 2600, 4800, 8000][Math.min(3, signalFailures++)]
    passiveUsed = true
    proofBlock = ''
    waitingForChange.value = false
    if (held.value) {
      trace('新帧恢复窗口绑定')
      retryResume(0)
    } else if (engine.bestMove.value) {
      passiveSequence = sequence
      trace('新帧重取落子凭据')
      tryMove(engine.bestMove.value)
    } else analyse('recover')
  }
  // 观察到原子仍被选中时，优先补终点。该手不再允许从起点重试。
  function observeSelection(hand) {
    const job = recovery
    if (
      !boundedRecovery ||
      !job ||
      !hand ||
      hand !== job.request.hand ||
      job.partial ||
      job.corrected ||
      job.observed ||
      once.value ||
      !armed.value ||
      job.session !== generation ||
      performance.now() - job.at >= 19500
    )
      return
    job.observed = true
    job.audit = false
    clearTimeout(landingTimer)
    landingTimer = 0
    job.vote(null)
    job.partial = true
    job.probes = 0
    deliveryPhase.value = 'source'
    scheduleLanding(job)
  }
  // 起点与落点之间中断，或目标实际仍选中起点时，须两张独立新帧均支持相同棋盘。
  function scheduleLanding(job) {
    if (
      landingTimer ||
      !job ||
      job !== recovery ||
      job.reviewing ||
      (!job.partial && !job.audit) ||
      job.probes >= landingBackoff.length ||
      performance.now() - job.at >= 22000
    )
      return
    const live = () =>
      job === recovery &&
      !job.corrected &&
      job.session === generation &&
      armed.value &&
      expected === job.request.move &&
      !held.value &&
      turn.value === side.value &&
      game.generateFen() === job.request.fen &&
      (!identity || identity() === job.id) &&
      state.value?.board === job.board &&
      state.value?.flipped === job.flipped
    landingTimer = setTimeout(
      async () => {
        landingTimer = 0
        if (!live()) return
        job.probes++
        if (
          !allowLanding() ||
          checkingButton() ||
          posting ||
          paused.value ||
          preview.value
        ) {
          job.interrupted = true
          job.vote(null)
          return scheduleLanding(job)
        }
        job.reviewing = true
        try {
          landingChecks.value++
          const evidence = await readEvidence('reviewHand', job.request)
          if (!live()) return
          trace(evidence?.unchanged ? '核对未响应' : '核对选中状态', {
            attempt: job.probes,
            ack: !!evidence?.selected,
            ms: Math.round(performance.now() - job.at),
          })
          if (evidence?.retired) {
            job.audit = job.partial = false
            return
          }
          job.interrupted = !!evidence?.waiting
          const proof = job.vote(evidence)
          if (
            !proof ||
            (proof.repeatPair &&
              (!job.audit ||
                job.partial ||
                job.observed ||
                once.value ||
                !sameFrame() ||
                !allowed.value ||
                engine.bestMove.value !== expected)) ||
            !allowLanding() ||
            checkingButton() ||
            posting ||
            paused.value ||
            preview.value ||
            !engine.isEngineLoaded.value ||
            !safeMove(expected) ||
            !game.getAllLegalMovesForCurrentPosition().includes(expected)
          )
            return
          posting = job.session
          sending.value = true
          const result = await native('landHand', { ...job.request, ...proof })
          if (!live()) return
          if (result?.retired || result?.landed) job.audit = job.partial = false
          if (result?.landed) {
            job.corrected = true
            landings.value++
            deliveryPhase.value = 'pair'
            waitingForChange.value = false
            waitingForReceipt.value = false
            // 迟到的补点已经改变投递阶段，按实际落点重启一次回读期限，保留本手总耗时。
            clearTimeout(confirmTimer)
            awaitReceipt(job.session, job.request.move, performance.now())
            stage(proof.repeatPair ? '确认未响应后重试一次' : '已补落点')
            message.value =
              (proof.repeatPair
                ? '未见响应，已放慢重试一次 · '
                : '已确认选子并补发终点 · ') + expected
            record(message.value)
          }
        } catch (e) {
          if (live()) off(e.message || String(e))
        } finally {
          job.reviewing = false
          if (posting === job.session) {
            posting = false
            sending.value = false
          }
          if (live()) scheduleLanding(job)
        }
      },
      job.audit && !job.probes && !job.recovered
        ? 1400
        : landingBackoff[job.probes],
    )
  }
  function awaitReceipt(session, move, since = submittedAt) {
    receipt.value = move
    stage('等待回读')
    if (boundedRecovery) {
      // 单一时钟管理主动回读，结束后仅消费跟随器的新证据。延迟的合法着法仍可继续下一手。
      let index = 0
      const next = () => {
        if (session !== generation || expected !== move) return
        const age = performance.now() - since
        if (age >= receiptPlan[1] && !waitingForReceipt.value) {
          waitingForReceipt.value = true
          stage('核对实际盘面')
          message.value = recovery?.partial
            ? '核对选中状态 · ' + move
            : '等待实际走法 · ' + move
        }
        if (age >= receiptPlan.at(-1) || index >= receiptPlan.length) {
          deliveryPhase.value = 'unconfirmed'
          waitingForChange.value = true
          stage('未确认落子', { ms: Math.round(age) })
          message.value = recovery?.partial
            ? '未能确认选中状态 · 已停止补点，仍跟随棋盘'
            : '未确认 ' + move + ' · 已停止重复复核，仍跟随实际棋盘'
          record(message.value)
          return
        }
        while (index < receiptPlan.length && age >= receiptPlan[index]) index++
        confirmTimer = setTimeout(
          () => {
            if (session !== generation || expected !== move) return
            index++
            if (
              index < receiptPlan.length &&
              !checkingButton() &&
              !posting &&
              !recovery?.reviewing &&
              !((recovery?.partial || recovery?.audit) && landingTimer)
            )
              native('retry').catch(() => {})
            next()
          },
          Math.max(1, Math.ceil(receiptPlan[index] - age)),
        )
      }
      next()
      return
    }
    const poll = () => {
      if (session !== generation || expected !== move) return
      if (!waitingForReceipt.value && performance.now() - since >= 4200) {
        // 超时仅放宽跟随器的首着约束。只有另一条经验证的合法路径或新局能释放发送锁。
        waitingForReceipt.value = true
        stage('回读延迟')
        message.value = '投屏回读较慢 · 正在同步 ' + move + '，不会重复点击'
        record(message.value)
      }
      if (!resilient) return
      if (!checkingButton() && !posting) native('retry').catch(() => {})
      confirmTimer = setTimeout(poll, waitingForReceipt.value ? 2500 : 1100)
    }
    confirmTimer = setTimeout(poll, resilient ? 1100 : 4500)
  }
  function leaveQueue() {
    if (!queued.value) return
    queued.value = false
    native('pendingPlay', { enabled: false }).catch(() => {})
  }
  function off(reason = '') {
    leaveQueue()
    const was = armed.value || arming.value
    clearTimeout(waitTimer)
    if (was) stage('关闭')
    once.value = false
    ++generation
    clearTimeout(resumeTimer)
    resumeTimer = 0
    binding = waitNext = newGame = focusOnResume = false
    held.value = false
    resumeAttempts = rebindAttempts = 0
    rebuiltForPly = false
    recheckedFen = ''
    armed.value = false
    arming.value = false
    changingInput.value = false
    key = ''
    busy = false
    clearRetry()
    clearReceipt()
    if (was) {
      native('disarm').catch(() => {})
      if (reason) record(reason)
      engine.invalidate?.()
    }
    message.value = reason
    needsPermission.value = /辅助功能|授权|权限|模拟点击/.test(reason)
  }
  function retryResume(delay = 360) {
    if (
      !armed.value ||
      !held.value ||
      waitNext ||
      binding ||
      resumeTimer ||
      proofBlock
    )
      return
    const at = generation
    resumeTimer = setTimeout(async () => {
      resumeTimer = 0
      if (
        at !== generation ||
        !armed.value ||
        !held.value ||
        waitNext ||
        binding
      )
        return
      if (
        !allowed.value ||
        !sameFrame() ||
        (!auto.value && !once.value) ||
        !side.value ||
        checkingButton()
      )
        return
      const bottom = side.value,
        fen = game.generateFen()
      binding = true
      try {
        const ack = await native('resumeMove', {
          key,
          side: bottom,
          newGame,
          ...(recheckedFen && recheckedFen === fen ? { recheckedFen } : {}),
          focus: focusOnResume,
        })
        if (at !== generation || !armed.value) return
        binding = false
        focusOnResume = false
        if (ack?.waiting) {
          const reason = ack.reason || '等待游戏窗口恢复'
          if (boundedRecovery && ++resumeAttempts >= 3) {
            park(reason, 'window')
            return
          }
          message.value = '自动走棋已开启，' + reason
          retryResume(850)
          return
        }
        if (!ack?.ready) {
          off('窗口授权已失效，请检查后重新开启')
          return
        }
        if (
          !allowed.value ||
          !sameFrame() ||
          bottom !== side.value ||
          fen !== game.generateFen()
        ) {
          hold('正在重新确认棋局', false, true)
          return
        }
        const changed = newGame
        resumeAttempts = 0
        recheckedFen = ''
        newGame = false
        held.value = false
        message.value = ''
        record(
          (changed ? '新局继续自动走棋' : '恢复自动走棋') +
            ' · ' +
            (bottom === 'red' ? '执红' : '执黑'),
        )
        // 不使用结算前的箭头或缓存着法。只有本局新搜索完成且新帧一致才会点击。
        stage('已恢复')
        analyse('resume')
      } catch (e) {
        if (at === generation) off(e.message || String(e))
      }
    }, delay)
  }
  function hold(reason, untilNext = false, force = false) {
    if (!armed.value) return
    if (once.value) return off('单步确认已失效，请核对后重试')
    if (!force && held.value && (waitNext || !untilNext)) return
    // 已发送但未回读时不重发。只在明确的结算/新局边界注销未完成的旧手。
    if (expected && !force && !untilNext) return
    clearTimeout(resumeTimer)
    resumeTimer = 0
    clearRetry()
    clearReceipt()
    binding = busy = false
    waitNext = untilNext
    held.value = true
    stage(untilNext ? '等待新局' : '校对中')
    const at = ++generation
    message.value = reason
    record(reason)
    native('holdMove', { key }).catch((e) => {
      if (at === generation) off(e.message || '窗口授权已结束')
    })
    if (!untilNext) retryResume()
  }
  function beginRound(estimated = false) {
    submitted = null
    recheckedFen = ''
    resumeAttempts = rebindAttempts = 0
    rebuiltForPly = false
    if (!armed.value) return
    newGame = true
    focusOnResume = false
    hold(
      estimated
        ? '自动走棋已开启，等待确认新局轮次'
        : '自动走棋已开启，正在核对新局',
      false,
      true,
    )
  }
  function confirmTurn() {
    if (!armed.value) return
    focusOnResume = true
    hold('正在核对行棋方', false, true)
  }
  // 没有可信回执时保持原有防重。用户确认客户端既没走也没选子后，才允许按当前局面重新搜索。
  function retryNow() {
    if (
      !boundedRecovery ||
      !armed.value ||
      once.value ||
      !waitingForChange.value ||
      !allowed.value ||
      !sameFrame() ||
      checkingButton() ||
      posting ||
      busy
    )
      return
    if (!expected) {
      rebindAttempts = 0
      rebuiltForPly = false
      wake('window')
      return
    }
    const at = generation,
      move = expected,
      fen = game.generateFen()
    if (
      !window.confirm(
        '请确认原棋盘上 ' +
          move +
          ' 确实没有走出，且没有棋子处于选中状态。确认后将重新计算并复核，不会沿用旧坐标。',
      )
    )
      return
    if (
      at !== generation ||
      expected !== move ||
      game.generateFen() !== fen ||
      !allowed.value ||
      !sameFrame() ||
      checkingButton() ||
      posting
    )
      return
    submitted = null
    recheckedFen = fen
    engine.invalidate?.()
    hold('已确认本手未走，正在重新核对', false, true)
  }
  async function changeInput(method, serial) {
    if (
      !armed.value ||
      arming.value ||
      changingInput.value ||
      posting ||
      recovery?.reviewing ||
      (recovery?.partial && !waitingForChange.value)
    )
      return { busy: true }
    const token = key
    changingInput.value = true
    try {
      const result = await native('changeInput', {
        channel: 'move',
        key: token,
        method,
        serial,
      })
      if (!armed.value || key !== token) return null
      if (result?.ready) {
        // 已经发过的动作不跨路径重放。未执行的着法保留引擎结果，重新申请当前路径的凭据。
        if (recovery) {
          recovery.audit = recovery.partial = false
          recovery.corrected = true
        }
        if (!expected) {
          clearRetry()
          resumeAttempts = rebindAttempts = 0
        }
      }
      return result
    } finally {
      if (key === token) changingInput.value = false
    }
  }
  const readyToBind = computed(
    () => canArm.value && !!sameFrame() && (route() !== 'adb' || !!device()),
  )
  function request() {
    if (enabled.value) return off('自动走棋已关闭')
    if (readyToBind.value) return toggle()
    message.value = ''
    needsPermission.value = false
    queued.value = true
    const at = ++generation
    native('pendingPlay', { enabled: true }).catch((err) => {
      if (queued.value && at === generation)
        off(err.message || '暂时无法注册急停键')
    })
  }
  // 先让当前批次中的换边、应用方案和撤销操作完成，避免把上一局的意图提交给旧窗口。
  watch(
    [readyToBind, queued],
    () => {
      if (!queued.value || !readyToBind.value || armed.value || arming.value)
        return
      queued.value = false
      toggle()
    },
    { flush: 'post' },
  )
  async function toggle(single = null) {
    // 只有已显示给用户确认的正式着法能进入单步模式。模板监听器传入的 DOM 事件不算提交请求。
    if (!single?.task) single = null
    if (armed.value || arming.value) {
      off('自动走棋已关闭')
      return
    }
    if (route() === 'adb' && !device()) {
      message.value = '请先检测并选择已授权的安卓设备'
      return
    }
    if (!canArm.value || !sameFrame()) {
      message.value = '等待棋盘稳定后再开启'
      return
    }
    if (single && samePly()) return off('这一手已投递，请等待画面回读')
    const attempt = ++generation
    once.value = !!single
    stage('授权中')
    arming.value = true
    message.value = '正在确认窗口和点击权限…'
    needsPermission.value = false
    try {
      const result = await native('arm', {
        ...(boundedRecovery && sourceSession
          ? { sourceSession: sourceSession() }
          : {}),
        side: side.value,
        method: route(),
        serial: route() === 'adb' ? device() : '',
      })
      if (generation !== attempt) return
      if ((!allowed.value || !sameFrame()) && !resilient) {
        off('画面正在变化，请重新开启')
        return
      }
      if (typeof result !== 'string' || !result) {
        off('没有取得走棋授权，未开启')
        return
      }
      key = result
      if (single) {
        if (
          !allowed.value ||
          !sameFrame() ||
          turn.value !== side.value ||
          single.fen !== game.generateFen()
        )
          return off('棋盘已变，单步取消')
        const ack = await native('claimSearch', { key, ...single })
        if (generation !== attempt) return
        if (
          !ack?.ready ||
          !allowed.value ||
          !sameFrame() ||
          !engine.claim?.(single)
        )
          return off('本手已过期，请重新分析')
        arming.value = false
        armed.value = true
        message.value = '仅执行本手'
        stage('已确认')
        tryMove(single.move)
        return
      }
      auto.value = true
      message.value = ''
      arming.value = false
      armed.value = true
      record('自动走棋已开启 · ' + (side.value === 'red' ? '执红' : '执黑'))
      if (restoreReceipt()) return
      if (!allowed.value || !sameFrame()) {
        hold(
          engine.isEngineLoaded.value
            ? '正在等候棋盘稳定，随后自动恢复'
            : '自动走棋已开启，正在等候引擎就绪',
        )
        return
      }
      // 开启时重新搜索，避免使用开启之前的最佳着法。
      stage('已开启')
      analyse('armed')
    } catch (e) {
      if (attempt === generation) off(e.message || String(e))
    }
  }
  // 回读真实投屏作为唯一落子回执。自己一手与对手应手可能同时出现在下一次采样中。
  function changed(moves, prev, next) {
    if (!armed.value || held.value) return
    if (next.flipped !== prev.flipped || next.start) {
      off('棋盘方向或对局发生变化，请重新开启')
      return
    }
    clearRetry()
    rebindAttempts = 0
    rebuiltForPly = false
    const first = moves?.[0]
    if (
      !first ||
      first.turn === turn.value ||
      !game.getAllLegalMovesForCurrentPosition().includes(first.uci)
    ) {
      off('走棋顺序或着法异常，已关闭自动走棋')
      return
    }
    if (expected) {
      if (first.uci !== expected || turn.value !== side.value) {
        // 工作台的 changed 只接收跟随器已经按棋规确认的完整路径。
        // 提前手动走了另一着也应同步，不能把已落地的旧推荐继续当成当前手。
        if (resilient && (boundedRecovery || waitingForReceipt.value)) {
          submitted = null
          hold('已确认不同的合法着法，正在同步', false, true)
        } else off('投屏着法与预期不符，请核对棋盘')
        return
      }
      submitted = null
      record('已回读落子 · ' + expected)
      receiptMs.value = Math.max(0, Math.round(performance.now() - submittedAt))
      stage('已回读', { ms: receiptMs.value, steps: moves.length })
      if (once.value) return off('单步已回读')
      clearReceipt()
      message.value = ''
    } else if (turn.value === side.value || moves.length > 1) {
      if (resilient) hold('已同步连续着法，正在复核轮次', false, true)
      else off('检测到手动落子或跳步，已关闭自动走棋')
    }
  }
  async function tryMove(move) {
    if (
      !move ||
      changingInput.value ||
      !armed.value ||
      held.value ||
      turn.value !== side.value ||
      expected ||
      retryTimer ||
      proofBlock ||
      checkingButton() ||
      posting ||
      busy
    )
      return
    const original = state.value,
      session = generation,
      fen = game.generateFen(),
      ticket = engine.ticket?.value
    if (engine.ticket && !ticket) return
    if (ticket?.earliest > performance.now()) {
      clearTimeout(waitTimer)
      waitTimer = setTimeout(
        () => {
          if (session === generation) tryMove(move)
        },
        Math.ceil(ticket.earliest - performance.now()),
      )
      return
    }
    const valid = () =>
      session === generation &&
      armed.value &&
      !changingInput.value &&
      !held.value &&
      (auto.value || once.value) &&
      (!ticket ||
        (engine.ticket?.value?.task === ticket.task &&
          ticket.move === move &&
          ticket.fen === fen &&
          performance.now() >= ticket.earliest)) &&
      allowed.value &&
      sameFrame() &&
      state.value?.board === original?.board &&
      state.value?.flipped === original?.flipped &&
      !checkingButton() &&
      turn.value === side.value &&
      game.sideToMove.value === side.value &&
      engine.bestMove.value === move &&
      game.generateFen() === fen &&
      engine.analysisBaseFen.value === fen &&
      !engine.isThinking.value &&
      !engine.isStopping.value &&
      !engine.isPondering.value
    if (!/^[a-i][0-9][a-i][0-9]$/.test(move)) {
      off('本局已结束或没有合法着法')
      return
    }
    // 动画期间不把上一次搜索当成授权。局面完全复原后再由独立新帧复核。
    if (stable && !stable.value) return
    if (!valid()) {
      if (resilient) return
      off('行棋状态发生变化，已停止')
      return
    }
    const from = (9 - Number(move[1])) * 9 + move.charCodeAt(0) - 97
    if (
      !safeMove(move) ||
      original.cells[from] === '.' ||
      sideName(original.cells[from]) !== side.value ||
      !game.getAllLegalMovesForCurrentPosition().includes(move)
    ) {
      off('着法与当前棋盘不匹配，未点击')
      return
    }
    busy = true
    try {
      const recheckAt = performance.now()
      stage('复核中', { task: ticket?.task })
      message.value = '正在复核投屏中的棋盘…'
      // 短暂字形分歧允许在首次点击前重取证据。被动恢复只消费一次新画面。
      let proof, fresh
      for (let attempt = 0; attempt < 2; attempt++) {
        if (attempt) {
          message.value = '等待遮挡消失后重新核对…'
          await new Promise((resolve) => setTimeout(resolve, 220))
        }
        if (session !== generation) return
        if (!valid()) {
          retryProof('正在同步当前局面')
          return
        }
        // 只在选子前重取画面。窗口授权中止会返回错误，短时失焦则等待原窗口再次可见。
        const frame = passiveSequence
        passiveSequence = 0
        proof = await readEvidence('recheck', {
          key,
          move,
          fen,
          task: ticket?.task,
          ...(frame ? { passiveSequence: frame } : {}),
        })
        if (session !== generation) return
        if (proof?.sent) {
          expected = move
          submittedAt = performance.now()
          deliveryPhase.value = 'unknown'
          message.value = '当前局面已发送，等待回读'
          awaitReceipt(session, move)
          return
        }
        if (proof?.retry) {
          if (proof.rebind && resilient) {
            if (boundedRecovery && ++rebindAttempts > 2) {
              // 同一盘面连续拒绝凭据，说明界面和引擎可能还持有不同的会话。
              // 仅在一手尚未发出任何点击时重建一次，不能形成无限重启与重新搜索。
              if (engine.reconnect && !rebuiltForPly && !once.value) {
                rebuiltForPly = true
                rebindAttempts = 0
                engine.invalidate?.()
                hold('正在重新连接引擎')
                engine.reconnect()
                return
              }
              return park('等待引擎与最新盘面一致', 'engine')
            }
            engine.invalidate?.()
            hold('引擎着法已过期，正在重新分析')
            return
          }
          if (attempt === 1 || proof.waiting || frame) {
            retryProof(proof.reason || '暂时没有清晰新帧', proof.block)
            return
          }
          continue
        }
        try {
          fresh = decode(proof.frame)
        } catch {
          fresh = null
        }
        if (
          fresh &&
          (fresh.board !== original.board || fresh.flipped !== original.flipped)
        ) {
          retryProof('复核时画面有变化')
          return
        }
        if (
          fresh &&
          proof?.ticket &&
          !fresh.uncertain &&
          !fresh.lifted &&
          !fresh.manualReview
        )
          break
        fresh = null
      }
      if (fresh && revalidate && !revalidate(proof.frame, fresh)) {
        retryProof('已吃区变化，正在重新核对暗子池')
        return
      }
      if (!fresh || !valid()) {
        retryProof('正在等待清晰棋盘')
        return
      }
      expected = move
      if (restoreReceipt()) return
      submittedAt = performance.now()
      const attempt = { id: identity?.(), move, fen, at: submittedAt }
      if (identity) submitted = attempt
      receipt.value = move
      deliveryPhase.value = 'sending'
      posting = session
      sending.value = true
      stage('提交中', {
        ms: Math.round(submittedAt - recheckAt),
        task: ticket?.task,
      })
      record('已核对起点和终点 · ' + move)
      message.value = '正在投屏中走棋 · ' + move
      const delivery = await native('play', {
        key,
        move,
        fen,
        ticket: proof.ticket,
        task: ticket?.task,
        flipped: fresh.flipped,
        grid: fresh.fitted,
        gap: gap(),
      })
      if (delivery?.defer && submitted === attempt) submitted = null
      if (session !== generation || expected !== move) return
      if (delivery?.defer) {
        clearReceipt()
        retryProof(delivery.defer, delivery.block)
        return
      }
      clearRetry()
      rebindAttempts = 0
      deliveryPhase.value = delivery?.partial ? 'source' : 'pair'
      if (boundedRecovery && delivery?.hand) {
        recovery = {
          id: attempt.id,
          session,
          at: submittedAt,
          request: {
            key,
            hand: delivery.hand,
            move,
            fen,
            ...(ticket?.task ? { task: ticket.task } : {}),
          },
          board: original.board,
          flipped: original.flipped,
          // 仅支持独立复核的桌面宿主可申请一次慢速重试。单步确认、手机触控不自动重发。
          audit:
            !!delivery.inspect &&
            !delivery.partial &&
            !once.value &&
            route() !== 'adb',
          partial: !!delivery.partial && delivery.phase === 'source',
          probes: 0,
          reviewing: false,
          vote: landingVote(original, move),
        }
        scheduleLanding(recovery)
      }
      stage(delivery?.partial ? '选子待核对' : '已投递', {
        ms: Math.round(performance.now() - submittedAt),
      })
      message.value = delivery?.partial || '等待投屏确认 · ' + move
      if (delivery?.partial) record(message.value)
      awaitReceipt(session, move)
    } catch (e) {
      if (session === generation) off(e.message || String(e))
    } finally {
      if (posting === session) {
        posting = false
        sending.value = false
      }
      if (session === generation) {
        busy = false
        // 极快的对手可能在投递确认返回前已走完，且引擎也给出了下一着。
        // 只接续已回读且局面不同的新着，绝不补发同一局面的点击。
        if (
          armed.value &&
          !expected &&
          sameFrame() &&
          turn.value === side.value &&
          game.generateFen() !== fen &&
          engine.analysisBaseFen.value === game.generateFen() &&
          engine.bestMove.value
        )
          queueMicrotask(() => tryMove(engine.bestMove.value))
      }
    }
  }
  watch(allowed, (ok) => {
    if (!ok) return
    if (proofBlock && proofBlock !== 'window') wake('frame')
    if (held.value) retryResume()
    else if (resilient) tryMove(engine.bestMove.value)
  })
  watch(() => engine.bestMove.value, tryMove)
  if (engine.ticket)
    watch(
      () => engine.ticket.value?.task,
      () => tryMove(engine.bestMove.value),
    )
  if (stable)
    watch(stable, (ok) => {
      if (ok) tryMove(engine.bestMove.value)
    })
  watch(
    () => engine.isEngineLoaded.value,
    (ok) => {
      if (ok && armed.value && proofBlock === 'engine') wake('ready')
      if (!ok && armed.value) {
        if (resilient) hold('引擎重连中，恢复后自动复核')
        else off('引擎已断开')
      }
    },
  )
  watch(auto, (v) => {
    if (!v && (armed.value || arming.value)) off('自动分析已关闭')
  })
  watch(side, () => {
    // 已确认的新局允许换边，局内无预警的翻转仍暂停控制，不能突然替另一方下棋。
    if ((armed.value && !(held.value && newGame)) || arming.value)
      off('原窗口上下方已换，走棋已停止')
  })
  window.onMoveDisabled = (reason) => off(reason)
  if (boundedRecovery)
    window.onMoveReady = (info) => {
      if (info?.key && info.key === key) wake('window')
    }
  onUnmounted(() => {
    off()
    delete window.onMoveDisabled
    if (boundedRecovery) delete window.onMoveReady
  })
  return {
    side,
    armed,
    enabled,
    queued,
    request,
    once,
    status,
    receipt,
    receiptMs,
    retries,
    landingChecks,
    landings,
    sending,
    held,
    hold,
    beginRound,
    confirmTurn,
    arming,
    changingInput,
    changeInput,
    allowed,
    hint,
    shortHint,
    needsPermission,
    waitingForReceipt,
    waitingForChange,
    deliveryPhase,
    wake,
    retryNow,
    off,
    toggle,
    changed,
    observeSelection,
    observeCleanFrame,
    resetSamples,
    needsFreshFrame: () =>
      armed.value &&
      !once.value &&
      !waitNext &&
      !posting &&
      !busy &&
      !binding &&
      !checkingButton() &&
      !changingInput.value &&
      (expected
        ? recovery &&
          !recovery.corrected &&
          (recovery.audit || recovery.partial) &&
          !recovery.reviewing &&
          !landingTimer &&
          performance.now() - recovery.at < 19500
        : held.value || proofBlock === 'frame' || proofBlock === 'window'),
    expectedMove: () => expected,
    expectedForFollow: () => (waitingForReceipt.value ? '' : expected),
    posting: () => !!posting,
    // 只由工作台在同一已授权连线内调用，补回被动画或异步回调错过的响应。
    recover() {
      if (
        !armed.value ||
        once.value ||
        expected ||
        proofBlock ||
        posting ||
        busy ||
        !allowed.value ||
        !sameFrame()
      )
        return
      if (held.value) return retryResume()
      if (
        turn.value !== side.value ||
        engine.isThinking.value ||
        engine.isStopping.value
      )
        return
      if (
        engine.bestMove.value &&
        engine.analysisBaseFen.value === game.generateFen()
      )
        tryMove(engine.bestMove.value)
      else analyse('recover')
    },
  }
}
