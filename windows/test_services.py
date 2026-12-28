"""只使用临时数据库、本地进程和模拟时钟事件，不触碰真实棋局。"""
import base64
import sqlite3
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import app
import capture
import desk_services


class Services(unittest.TestCase):
    def test_sqlite(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            path = root / "测试.db"
            with sqlite3.connect(path) as db:
                db.executescript("create table moves(position,uci,weight,enabled);"
                                 "insert into moves values('p','h2e2',7,1),('p','a0a1',5,0);")
            db.close()
            before = path.read_bytes()
            ref = desk_services.Library(root).add(path)
            self.assertEqual(ref["format"], "SQLite")
            self.assertNotIn("path", ref)
            found = desk_services.Library(root).lookup(dict(ref=ref["ref"], terms=["p"]))
            self.assertEqual([r["move"] for r in found["rows"]], ["h2e2"])
            self.assertEqual(found["rows"][0]["score"], 7)
            self.assertEqual(before, path.read_bytes())

    def test_xqb_and_unknown_format(self):
        with tempfile.TemporaryDirectory() as name:
            path = Path(name) / "opening.xqb"
            key = b"exampleXQBkey"
            with sqlite3.connect(path) as db:
                db.execute("CREATE TABLE book(key BLOB, move INTEGER)")
                db.execute("INSERT INTO book VALUES (?,?)", (key, 266))
            db.close()
            self.assertRaises(ValueError, desk_services.read_book, path)
            with sqlite3.connect(path) as db:
                db.executescript("create table information(name,value);"
                                 "insert into information values('type','xiangqi'),('version','1');")
            db.close()
            found = desk_services.read_book(path, dict(terms=["x"], variant="xiangqi",
                                                      key=base64.b64encode(key).decode()))
            self.assertEqual(found["rows"][0]["move"], 266)

    def test_cloud(self):
        cloud = desk_services.Cloud()
        query = dict(variant="xiangqi", board="9/9 w", ms=1000, metric="dtm", service="https")
        with patch("desk_services.http.client.HTTPSConnection") as https:
            response = https.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = b"move:h2e2"
            self.assertEqual(cloud.lookup(query), "move:h2e2")
            self.assertIn("action=queryall", https.return_value.request.call_args.args[1])
            self.assertRaises(ValueError, cloud.lookup, dict(query, service="http", manual=False))
            self.assertRaises(ValueError, cloud.lookup, dict(query, variant="jieqi"))
            self.assertRaises(ValueError, cloud.lookup, dict(query, service="custom", url="http://test.local"))
            response.status = 302
            self.assertRaises(ValueError, cloud.lookup, query)

    def test_promote_and_authorization(self):
        host = app.Host()
        m, e = host.moves, host.engine
        m.ready = True
        m.target = host.target = (999, "test")
        m.side, m.key = "w", "temporary"
        m.fen = "board w - - 0 1"
        e.profile = app.Profile("pika", "xiangqi", "p")
        e.proc = type("Alive", (), {"poll":lambda self:None})()
        e.arm, e.role, e.task = m.key, "forecast", "t"
        req = dict(session="p", task="t", fen=m.fen)
        self.assertFalse(e.valid(req))
        self.assertFalse(host.request("promoteSearch", dict(req, fen="other"))["ready"])
        self.assertTrue(host.request("promoteSearch", req)["ready"])
        self.assertTrue(e.valid(req))
        m.series.key = "independent"
        host.request("disarm", {})
        self.assertFalse(e.valid(req))
        self.assertEqual(m.series.key, "independent")
        self.assertFalse(host.request("promoteSearch", req)["ready"])

    def test_native_budget(self):
        events = []
        moves = capture.Moves(lambda *_:None)
        engine = app.Engine(lambda _, p: events.append(p), moves)
        try:
            engine.start("jieqi", "jieqi", "native-test")
            engine.send("uci")
            for _ in range(180):
                if any(p.get("text") == "uciok" for p in events):
                    break
                time.sleep(.05)
            engine.send("setoption name Threads value 1")
            engine.send("position fen xxxxkxxxx/9/1x5x1/x1x1x1x1x/9/9/X1X1X1X1X/1X5X1/9/XXXXKXXXX w R2N2B2A2C2P5r2n2b2a2c2p5 - 0 1")
            ack = engine.send("go infinite", timing=dict(task="1", role="move", attempt=1,
                             budget="b", minMs=0, limitMs=350, exact=True))
            self.assertTrue(ack["timed"])
            time.sleep(.1)
            self.assertIsNone(moves.best)
            for _ in range(90):
                if moves.best:
                    break
                time.sleep(.05)
            self.assertTrue(moves.best)
            self.assertGreaterEqual(time.monotonic()-engine.started,.34)
            self.assertEqual(sum(1 for e in events if e.get("timedStop")),1)
            print("Windows native clock, 350 ms budget OK")
        finally:
            engine.stop()


if __name__ == "__main__":
    unittest.main(verbosity=2)
