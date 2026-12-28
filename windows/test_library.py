"""检查持续分析收招、局面库持久化与重新搜索。"""
from pathlib import Path
import tempfile
import time
import app


def check(host):
    w, js = host.window, host.window.evaluate_js
    moves = []
    send = host.engine.send

    def record(cmd, **options):
        if cmd.startswith("go "):
            moves.append(cmd)
        return send(cmd, **options)

    def wait(predicate):
        for _ in range(180):
            try:
                if predicate():
                    return
            except Exception:
                pass
            time.sleep(.1)
        raise AssertionError((moves, js("document.body.innerText.slice(-500)")))

    library = 'document.querySelector(\'input[aria-label="本地局面库"]\')'
    body = "document.querySelector('.desktop-analysis').innerText"
    try:
        host.engine.send = record
        wait(lambda: js(f"!!{library}"))
        assert not js(library+".checked")
        w.run_js(library+".click()")
        w.run_js("onStudyAction(5)")
        wait(lambda: moves and js("!!document.querySelector('.line-choice')"))
        w.run_js("onStudyAction(17)")
        wait(lambda: js(body+".includes('1 个局面')"))
        prev = len(moves)
        w.run_js("window.testReload=1;location.reload()")
        wait(lambda: js(f"!window.testReload && {library}?.checked && !!window.onStudyAction"))
        w.run_js("onStudyAction(5)")
        wait(lambda: js(body+".includes('命中本地局面库')"))
        assert len(moves) == prev
        w.run_js("onStudyAction(5)")
        wait(lambda: len(moves)>prev and host.moves.searching)
        w.run_js("onStudyAction(17)")
        wait(lambda: host.moves.best)
        w.run_js("""[...document.querySelectorAll('.desktop-analysis button')].find(b=>b.innerText.trim()==='清空').click()""")
        wait(lambda: js(body+".includes('0 个局面')"))
        w.run_js(library+".click()")
        assert not js(library+".checked")
        print("Saved, reloaded, cache hit without search, recomputed and cleared OK")
        check.passed = True
    finally:
        w.destroy()


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        app.HOME = Path(profile)
        app.Samples = lambda: __import__('samples').Samples(app.HOME)
        app.main(check)
    assert getattr(check, 'passed', False)
