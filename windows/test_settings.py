"""用真实 WebView2 检查托管设置、延迟启动及运行时参数。"""
from pathlib import Path
import tempfile
import time
import json
import app


def check(host):
    w, js = host.window, host.window.evaluate_js
    sent = []
    send = host.engine.send

    def record(cmd, **kwargs):
        sent.append(cmd)
        return send(cmd, **kwargs)

    def wait(fn):
        for _ in range(160):
            if fn():
                return
            time.sleep(.09)
        raise AssertionError((sent[-9:], js("document.body.innerText.slice(-600)")))

    def number(name, value):
        w.run_js(f"""(()=>{{const e=document.querySelector('input[aria-label="{name}"]');
        e.value='{value}';for(const k of ['input','change'])e.dispatchEvent(new Event(k,{{bubbles:true}}));}})()""")

    def click(label):
        w.run_js(f"""[...document.querySelectorAll('.dialog button')].find(b=>b.innerText.trim()==='{label}').click()""")

    def prefs():
        return json.loads(js("localStorage.getItem('jq2:workspace-v3')||'{}'")).get("prefs", {})

    try:
        host.engine.send = record
        wait(lambda: js("!!window.onStudyAction"))
        w.run_js("onStudyAction(6)")
        wait(lambda: js("""!!document.querySelector('input[aria-label="线程数"]')"""))
        threads = min(4, js("navigator.hardwareConcurrency"))
        number("线程数", threads)
        number("置换表内存", 1024)
        click("用时")
        wait(lambda: js("!!document.querySelector('.timing-editor')"))
        click("固定深度")
        wait(lambda: js("""!!document.querySelector('input[aria-label="搜索深度"]')"""))
        number("搜索深度", 37)
        number("保护上限", 1000)
        click("应用设置")
        wait(lambda: prefs().get("depth") == 37 and prefs().get("hash") == 1024)
        assert prefs()["autoDepthMs"] == 1000 and prefs()["threads"] == threads
        assert not any(cmd.startswith("go ") for cmd in sent)
        w.run_js("onStudyAction(5)")
        wait(lambda: "go infinite" in sent)
        assert "setoption name Hash value 1024" in sent and f"setoption name Threads value {threads}" in sent
        time.sleep(1.3)
        assert host.moves.searching, "手动分析不应受到托管时间限制"
        w.run_js("onStudyAction(17)")
        wait(lambda: bool(host.moves.best))
        print("Settings: threads, 1024 MB, depth 37, cap 1000 ms, unlimited analysis OK")
        check.passed = True
    finally:
        w.destroy()


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        app.HOME = Path(profile)
        app.Samples = lambda: __import__('samples').Samples(app.HOME)
        app.main(check)
    assert getattr(check, 'passed', False)
