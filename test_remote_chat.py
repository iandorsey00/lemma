import io
import json
import http.client
import os
import threading
import types
import unittest
from unittest.mock import Mock

from chat_contract import ChatEndpoint
from remote_chat import Handler, Rejected, Server, Session, server_identity

LOGIN = "test@example.invalid"
ORIGIN = "https://studio.example.ts.net:8443"
QUESTION = dict(action="chat", text="Hello")


class RemoteTests(unittest.TestCase):
    def setUp(self):
        self.respond = Mock(return_value="OK")
        self.s = Session(LOGIN, ORIGIN, "Test", ChatEndpoint(self.respond))

    def pair(self):
        return self.s.post("/pair", {"code": self.s.code}, "")["token"]

    def request(self, path, data, token="", login=LOGIN, origin=ORIGIN):
        body = json.dumps(data).encode() if type(data) is not bytes else data
        head = (f"POST {path} HTTP/1.0\r\nHost: studio\r\nOrigin: {origin}\r\n"
                f"Tailscale-User-Login: {login}\r\nAuthorization: Bearer {token}\r\n"
                f"Content-Type: application/json\r\nContent-Length: {len(body)}\r\n\r\n")
        request = Mock()
        request.makefile.return_value = io.BytesIO(head.encode() + body)
        chunks = []
        request.sendall.side_effect = chunks.append
        Handler(request, ("127.0.0.1", 0), types.SimpleNamespace(session=self.s))
        headers, result = b"".join(chunks).split(b"\r\n\r\n", 1)
        self.assertIn(b"Cache-Control: no-store", headers)
        return int(headers.split()[1]), json.loads(result)

    def test_status(self):
        info = dict(BackendState="Running", Self=dict(DNSName="studio.example.ts.net.",UserID=7),
                    User={"7":dict(LoginName=LOGIN)})
        self.assertEqual(server_identity(info), (LOGIN, ORIGIN))
        info["Self"]["DNSName"] = "bad.example.com"
        with self.assertRaises(ValueError):
            server_identity(info)

    def test_pair_once(self):
        code = {"code":self.s.code}
        for kw in [dict(login="another"), dict(origin="https://other.invalid")]:
            self.assertEqual(self.request("/pair", code, **kw)[0],403)
        status, result = self.request("/pair", code)
        self.assertEqual(status, 200)
        self.assertEqual(self.request("/pair", code)[0],403)
        token = result["token"]
        self.assertEqual(self.request("/chat", QUESTION, token, login="other")[0],403)
        self.assertEqual(self.request("/chat", QUESTION, token, origin="null")[0],403)
        self.assertEqual(self.request("/chat", QUESTION, "bad")[0],401)
        self.assertEqual(self.request("/chat", b'{"action":"chat","text":"a","text":"b"}',token)[0],400)
        self.assertEqual(self.request("/chat", b"x"*4097, token)[0],413)
        for field in ["scope","folder","model","action","system","user","history"]:
            self.assertEqual(self.request("/chat",{**QUESTION,field:"override"},token)[0],400)
        self.assertEqual(self.request("/chat",dict(action="chat",text="/memories"),token)[0],400)
        self.respond.assert_not_called()
        self.assertEqual(self.request("/chat",QUESTION,token),(200,{"answer":"OK"}))
        self.assertEqual(self.request("/end",{},token)[0],200)
        self.assertEqual(self.request("/chat",QUESTION,token)[0],401)
        self.respond.assert_called_once_with("Hello")

    def test_failed_attempts(self):
        for _ in range(5):
            self.assertEqual(self.request("/pair",{"code":"wrong"})[0],403)
        self.assertTrue(self.s.ended.is_set())
        with self.assertRaises(Rejected):
            self.pair()

    def test_expiry(self):
        token = self.pair()
        self.s.expires=0
        with self.assertRaises(Rejected):
            self.s.post("/chat",QUESTION,token)
        self.respond.assert_not_called()

    def test_other_session(self):
        token = self.pair()
        other = Session(LOGIN, ORIGIN, "Other", ChatEndpoint(self.respond))
        other.post("/pair",dict(code=other.code),"")
        with self.assertRaises(Rejected):
            other.post("/chat",QUESTION,token)
        self.respond.assert_not_called()

    def test_revoke_during_response(self):
        self.respond.side_effect = lambda _: self.s.stop()
        token = self.pair()
        with self.assertRaises(Rejected):
            self.s.post("/chat",QUESTION,token)

    @unittest.skipUnless(os.getenv("LEMMA_LOOPBACK_TEST") == "1", "local socket check")
    def test_loopback(self):
        with Server(self.s) as server:
            self.assertEqual(server.server_address[0],"127.0.0.1")
            thread = threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            try:
                def call(path, data=None, token=""):
                    c=http.client.HTTPConnection(*server.server_address,timeout=5)
                    try:
                        c.request("GET" if data is None else "POST",path,
                                  None if data is None else json.dumps(data),
                                  {"Tailscale-User-Login":LOGIN,"Origin":ORIGIN,
                                   "Authorization":"Bearer "+token,"Content-Type":"application/json"})
                        r=c.getresponse()
                        self.assertEqual(r.status,200)
                        return r.read()
                    finally:
                        c.close()
                self.assertIn(b"Pair with your Mac",call("/"))
                token=json.loads(call("/pair",{"code":self.s.code}))["token"]
                self.assertEqual(json.loads(call("/chat",QUESTION,token)),{"answer":"OK"})
                self.assertTrue(json.loads(call("/end",{},token))["ended"])
            finally:
                server.shutdown()
                thread.join()
