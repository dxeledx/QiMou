"""检查在 Windows 工作台中切换布局、双引擎并行与停止，以及预开不产生落子。"""
from pathlib import Path
import tempfile
import time
import app


def check(host):
    w, js = host.window, host.window.evaluate_js

    def wait(predicate):
        for _ in range(150):
            if predicate():
                return
            time.sleep(.1)
        raise AssertionError(js("document.body.innerText.slice(0,800)"))

    try:
        wait(lambda: js("document.querySelectorAll('.desk-presets button').length===4"))
        for i in (1, 2, 3, 0):
            w.run_js(f"document.querySelectorAll('.desk-presets button')[{i}].click()")
            wait(lambda: js(f"document.querySelectorAll('.desk-presets button')[{i}].classList.contains('selected')"))
        assert not host.engine.proc
        w.run_js("onStudyAction(5)")
        wait(lambda: host.moves.searching and js("!!document.querySelector('.line-choice')"))
        w.run_js("document.querySelector('.compare button').click()")
        wait(lambda: host.engines[1].moves.searching)
        assert host.engine.proc.pid != host.engines[1].proc.pid
        assert host.engine.profile.model != host.engines[1].profile.model
        assert not host.moves.key and not host.engines[1].moves.key
        w.run_js("document.querySelector('.compare button').click()")
        wait(lambda: host.engines[1].proc is None)
        assert host.moves.searching
        w.run_js("onStudyAction(17)")
        wait(lambda: bool(host.moves.best))
        w.run_js("onStudyAction(36)")
        wait(lambda: js("!!document.querySelector('.dialog') && document.body.innerText.includes('双局赛')"))
        print("Layouts, real parallel engine lanes and league dialog OK")
        check.passed = True
    finally:
        w.destroy()


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        app.HOME = Path(profile)
        app.Samples = lambda: __import__('samples').Samples(app.HOME)
        app.main(check)
    assert getattr(check, 'passed', False)
