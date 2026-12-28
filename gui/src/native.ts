// 仅转发应用约定的消息。引擎由原生层白名单选择，界面无需提供可执行文件路径。
const host = window as any
const ready = new Promise<void>((resolve) => {
  if (host.pywebview?.api) resolve()
  else
    window.addEventListener('pywebviewready', () => resolve(), { once: true })
})
// WebView2 把调用交给不同线程。引擎命令和窗口绑定分别串行，保证换局时先暂停再恢复。
let engineQueue = Promise.resolve()
let bindingQueue = Promise.resolve()
export const native = (op: string, data: any = {}): Promise<any> => {
  const call = () => ready.then(() => host.pywebview.api.request(op, data))
  if (
    [
      'arm',
      'holdMove',
      'resumeMove',
      'disarm',
      'seriesArm',
      'seriesNext',
      'seriesStop',
      'changeInput',
      'pause',
      'region',
      'follow',
      'end',
      'pick',
    ].includes(op)
  ) {
    const result = bindingQueue.then(call)
    bindingQueue = result.catch(() => {})
    return result
  }
  if (!['start', 'send', 'stop'].includes(op)) return call()
  const result = engineQueue.then(call)
  engineQueue = result.catch(() => {})
  return result
}
