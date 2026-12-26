import http.server, io, os, sys, threading, unittest, urllib.parse
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).parent.parent))
import login

PAGE = '<div class="team t27714"><a href="/Team/Details/27714">Secret Team</a><td>1,250</td><script>hidden()</script></div>'


class Site(http.server.BaseHTTPRequestHandler):
    def reply(self, code, body="", **headers):
        self.send_response(code)
        for k, v in headers.items():
            self.send_header(k.replace("_", "-"), v)
        self.end_headers()
        self.wfile.write(body.encode())

    def do_POST(self):
        form = urllib.parse.parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode())
        if form["username"] == ["me"] and form["password"] == ["p&ss wörd"]:
            self.reply(302, Location=form["returnUrl"][0], Set_Cookie="auth=1; path=/")
        else:
            self.reply(200, "Log On")

    def do_GET(self):
        if self.path.startswith("/Account") or "auth=1" in self.headers.get("Cookie", ""):
            self.reply(200, PAGE)
        else:
            self.reply(302, Location="/Account/LogOn")

    def log_message(self, *a):
        pass


class Tests(unittest.TestCase):
    def setUp(self):
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        p = mock.patch.object(login, "SITE", f"http://127.0.0.1:{self.server.server_port}")
        p.start()
        self.addCleanup(p.stop)

    def test_login_reaches_the_league_page(self):
        with mock.patch.dict(os.environ, DTB_USERNAME="me", DTB_PASSWORD="p&ss wörd"):
            self.assertEqual(login.get(login.login(), login.LEAGUE), PAGE)

    def test_wrong_password_is_reported(self):
        with mock.patch.dict(os.environ, DTB_USERNAME="me", DTB_PASSWORD="nope"):
            with self.assertRaises(SystemExit):
                login.get(login.login(), login.LEAGUE)

    def test_outline_hides_names_and_ids(self):
        out = login.outline(PAGE)
        for private in ("Secret", "27714", "1,250", "hidden"):
            self.assertNotIn(private, out)
        self.assertNotIn("Someone", login.outline('<a href="/profile/Someone">x</a>'))
        self.assertIn("a  /Team/Details/*", out)


    def test_labels_hide_members(self):
        page = '<div class="teambox"><h4>1. Team</h4><p>Owner: <a href="/profile/Someone">Someone</a></p><li><a href="/profile/Someone">Someone</a> traded</li>'
        self.assertNotIn("Someone", "".join(login.labels(page)))


if __name__ == "__main__":
    unittest.main()
