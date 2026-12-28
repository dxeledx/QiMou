"""Test Studio against all seven Windows engines and the rendered starting board."""
import base64
import io
import sys
import tempfile
import time

from PIL import Image
import vision
from pathlib import Path
import app
from profiles import PROFILES

def check(host):
    w = host.window
    js = w.evaluate_js
    def wait(predicate):
        for _ in range(250):
            if predicate():
                return
            time.sleep(.1)
        raise AssertionError(js('document.body.innerText.slice(0,600)'))
    try:
        wait(lambda: js("document.querySelectorAll('.man').length === 32"))
        w.run_js("document.querySelector('button[title=更多工具]').click()")
        wait(lambda: js("!!document.querySelector('.menu')"))
        assert js("document.querySelector('.menu').innerText.includes('经典揭棋界面')")
        w.run_js("document.querySelector('button[title=更多工具]').click()")
        wait(lambda: js("Array.from(document.fonts).some(f => f.family.includes('Material Design Icons') && f.status === 'loaded')"))
        for size in (None, (960,680)):
            if size:
                w.resize(*size)
                time.sleep(.6)
            assert js("""(() => {
                const a = document.querySelector('.study-board').getBoundingClientRect()
                const b = document.querySelector('.studio-side').getBoundingClientRect()
                return a.width > 250 && a.left >= 0 && a.right <= b.left + 1 &&
                       b.right <= innerWidth + 1 && document.querySelectorAll('.variant button').length === 2
            })()"""), js("document.body.innerText.slice(0,350)")
        # 不依赖本机字体或外部图片，预览取消后应恢复原主题。
        w.run_js("window.onStudyAction(29)")
        wait(lambda: js("document.querySelectorAll('[data-board]').length === 8"))
        w.run_js("document.querySelector('[data-board=night]').click()")
        wait(lambda: js("document.querySelector('[data-board=night]').getAttribute('aria-pressed')==='true'"))
        w.run_js("document.querySelector('.dialog-head .icon').click()")
        wait(lambda: js("!document.querySelector('.dialog')"))
        assert host.engine.proc is None
        assert js("document.querySelectorAll('.desk-presets button').length === 4 && document.querySelectorAll('.top-tools button').length > 10")
        wait(lambda: host.moves.ready)
        w.run_js("document.querySelector('.top-tools [aria-label=自动走棋]').click()")
        wait(lambda: js("document.querySelector('.top-tools [aria-label=自动走棋]').classList.contains('lit')"))
        assert not host.moves.key and not host.engine.proc
        w.run_js("document.querySelector('.top-tools .stop-tool').click()")
        wait(lambda: not js("document.querySelector('.top-tools [aria-label=自动走棋]').classList.contains('lit')"))
        print("Pre-armed without window, no click or engine, emergency stop OK", flush=True)
        for model, (variant, _) in PROFILES.items():
            i = int(variant == "jieqi")
            w.run_js(f"document.querySelectorAll('.variant button')[{i}].click()")
            time.sleep(.25)
            w.run_js(f"""(() => {{
              const el = document.querySelector('.engine-chooser select')
              el.value = '{model}'
              el.dispatchEvent(new Event('change', {{bubbles:true}}))
            }})()""")
            # 模型切换时启动/握手也显示停止按钮。只在界面明确待命时启动一次，
            # 不能按固定延时翻转开关，否则较慢的启动会被测试自身取消。
            print("Checking", model, flush=True)
            w.run_js("""(() => {
              const b=document.querySelector('.desktop-analysis .actions .solid')
              if(b && b.innerText.trim()==='开始分析' && !b.disabled)b.click()
            })()""")
            wait(lambda: host.engine.profile and host.engine.profile.model == model
                 and (host.moves.searching or host.moves.best))
            time.sleep(.6)
            if host.moves.searching:
                w.run_js("window.onStudyAction(17)")
            wait(lambda: host.moves.best and js("!!document.querySelector('.play-one')"))
            print(model, host.moves.best, host.moves.fen, flush=True)
        w.run_js("""(() => {
        const svg=document.querySelector('.study-board').cloneNode(true)
        svg.setAttribute('width',952)
        svg.setAttribute('height',1052)
        const img=new Image()
        img.onload=()=>{
          const canvas=document.createElement('canvas')
          canvas.width=952
          canvas.height=1052
          canvas.getContext('2d').drawImage(img,0,0)
          window.boardTest=canvas.toDataURL()
        }
        img.src='data:image/svg+xml;charset=utf-8,'+encodeURIComponent(new XMLSerializer().serializeToString(svg))
        })()""")
        wait(lambda: js("!!window.boardTest"))
        png = base64.b64decode(js("window.boardTest").split(",")[1])
        image = Image.open(io.BytesIO(png)).convert("RGB")
        expected = "rnbakabnr........." + ".c.....c." + "p.p.p.p.p" + "."*18 + "P.P.P.P.P.C.....C..........RNBAKABNR"
        for rect in ((), (76/952, 76/1052, 800/952, 900/1052)):
            frame = host.scan(image, rect)
            cells = "".join(".?KABNRCPkabnrcp"[row[0]] for row in frame["layout"])
            assert cells == expected, cells
        host.change(image=image, label="test")
        wait(lambda: js("document.body.innerText.includes('图片已识别')"))
        host.change()
        time.sleep(.5)
        w.run_js("document.querySelector('button[title^=悬浮棋盘]').click()")
        wait(lambda: js("!!document.querySelector('.floating')") and w.width < 600)
        w.run_js("document.querySelector('button[title^=恢复完整窗口]').click()")
        wait(lambda: js("!!document.querySelector('.desktop-work')") and w.width >= 900)
        print("Studio: 7 engines, board detection, image input and floating window passed")
        # 只向本轮内存页面送测试棋盘，不选择其他应用，不授权点击。
        import json
        session = host.source_id + 1
        w.run_js(f"onScanStatus({{state:'live', label:'练习窗口', session:{session}}})")
        for seq in (1, 2):
            packet = {**frame, "session": session, "sequence": seq}
            w.run_js("onScanBoxes(" + json.dumps(packet) + ")")
        wait(lambda: js("document.querySelectorAll('.automation select').length===2"))
        for route in ("direct", "mouse", "window"):
            w.run_js(f"""(() => {{
               const a=document.querySelectorAll('.automation select')[0]
               a.value='{route}';a.dispatchEvent(new Event('change',{{bubbles:true}}))
            }})()""")
            wait(lambda: js(f"""(()=>{{
             const [m,r]=document.querySelectorAll('.automation select')
             return m.value==='{route}' && r.value==='window' && r.options.length===5 &&
                    m.closest('.operation').scrollWidth<=m.closest('.operation').clientWidth+2
            }})()"""))
        assert not host.moves.key and not host.moves.series.key
        print("WebView2: independent routes, no implicit authorization OK")
        check.passed = True
    finally:
        w.destroy()

if __name__ == '__main__':
    if len(sys.argv) > 1:
        app.PAGE = Path(sys.argv[1]).resolve(strict=True).as_uri()
        app.VENDOR = vision.VENDOR = Path(sys.argv[1]).resolve().parents[1]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        app.HOME = Path(profile)
        app.Samples = lambda: __import__('samples').Samples(app.HOME)
        app.main(check)
    assert getattr(check, 'passed', False)
