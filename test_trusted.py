import http.client
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch, Mock

from chat_contract import ChatEndpoint
from remote_chat import Rejected, Server
import trusted
from trusted import Registry, Trusted, TrustedHandler
from remote_service import plist

ORIGIN = 'https://studio.example.ts.net:8443'
VERIFIER = Path(os.environ.get("LEMMA_TEST_VERIFIER",trusted.ROOT/"verify-browser"))
LOGIN = 'demo@example.invalid'


class Tests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db=Registry(Path(temp.name))
        self.model=Mock(return_value="OK")
        self.worker=self.restart()
        self.data=b'{"action":"chat","text":"Hello"}'

    def restart(self):
        return Trusted(LOGIN, ORIGIN, "Demo", ChatEndpoint(self.model), Registry(self.db.root))

    def permit(self):
        self.db.enroll(self.db.invite(),"key")

    def call(self,path,raw=b'{}',key="key"):
        return self.worker.signed(path,raw,key,"signature",self.worker.challenge()["nonce"])

    @patch("trusted.verify")
    def test_standalone_pairing_and_public_assets(self, verify):
        from remote_service import home_assets
        self.permit()
        code = self.db.invite()
        with self.assertRaises(Rejected):
            self.call("/pair",json.dumps(dict(code=code,replace=True)).encode(),"standalone")
        self.call("/pair",json.dumps(dict(code=code)).encode(),"standalone")
        self.assertEqual(self.call("/resume"),{"name":"Demo"})
        self.assertEqual(self.call("/resume",b'{"permissions":true}',"standalone"),{})
        assets = home_assets()
        manifest = json.loads(assets["/app.webmanifest"][0])
        self.assertEqual((manifest["name"],manifest["display"],manifest["start_url"]),("Lemma","standalone","/"))
        self.assertTrue(assets[manifest["icons"][0]["src"]][0].startswith(b"\x89PNG"))

    def test_duplicate_key_cannot_consume_an_unrelated_invitation(self):
        self.permit()
        code = self.db.invite("Laptop")
        before = self.db.path.read_bytes()
        with self.assertRaises(Rejected):
            self.db.enroll(code,"key")
        self.assertEqual(self.db.path.read_bytes(),before)
        self.assertEqual(self.db.enroll(code,"other")["name"],"Laptop")

    def test_invitation(self):
        code=self.db.invite()
        self.assertNotIn(code,self.db.path.read_text())
        for _ in range(5):
            with self.assertRaises(Rejected): self.db.enroll('wrong','key')
        with self.assertRaises(Rejected): self.db.enroll(code,'key')
        code=self.db.invite()
        with patch("trusted.time.time",return_value=10**11):
            with self.assertRaises(Rejected): self.db.enroll(code,'key')
        self.db.enroll(code,"key")
        with self.assertRaises(Rejected): self.db.enroll(code,"new")
        with patch("trusted.time.time",return_value=10**11):
            with self.assertRaises(Rejected): self.db.check("key")
        self.assertEqual(self.db.path.stat().st_mode & 0o077,0)

    @patch("trusted.verify")
    def test_restart_revoke(self, verify):
        self.permit()
        self.worker=self.restart()
        self.assertEqual(self.call("/resume"),{"name":"Demo"})
        with self.assertRaises(Rejected): self.call("/chat",self.data,"other")
        self.assertEqual(self.call("/chat",self.data),{"answer":"OK"})
        self.call("/end")
        self.worker=self.restart()
        with self.assertRaises(Rejected): self.call("/chat",self.data)
        self.model.assert_called_once_with("Hello")

    @patch("trusted.verify")
    def test_revoke_in_flight(self, verify):
        self.permit()
        self.model.side_effect=lambda _:self.db.revoke()
        with self.assertRaises(Rejected): self.call("/chat",self.data)

    @patch("trusted.verify")
    def test_replay_and_boundaries(self, verify):
        self.permit()
        nonce=self.worker.challenge()["nonce"]
        self.worker.signed('/resume',b'{}','key','signature',nonce)
        with self.assertRaises(Rejected): self.worker.signed('/resume',b'{}','key','signature',nonce)
        for k in ["scope","model","path","folder","system","user","history"]:
            with self.assertRaises(ValueError):
                self.call('/chat',json.dumps({**json.loads(self.data),k:'x'}).encode())
        self.model.assert_not_called()
        self.db.enroll(self.db.invite(),"new")
        self.call("/resume")
        self.db.revoke(self.db.check("key"))
        with self.assertRaises(Rejected): self.call("/resume")
        self.db.revoke()
        with self.assertRaises(Rejected): self.db.check("new")

    def test_agent(self):
        agent=plist()
        self.assertTrue(agent["KeepAlive"] and agent["RunAtLoad"])
        self.assertEqual(agent["ProgramArguments"][1],"-IB")
        self.assertEqual(agent["StandardOutPath"],"/dev/null")

    @unittest.skipUnless(os.getenv("LEMMA_LOOPBACK_TEST")=="1","local HTTP")
    def test_http(self):
        with Server(self.worker,TrustedHandler,"trusted_phone") as server, patch("trusted.verify"):
            t=threading.Thread(target=server.serve_forever,daemon=True)
            t.start()
            def call(path,data=b'{}',origin=ORIGIN,login=LOGIN):
                c=http.client.HTTPConnection(*server.server_address,timeout=5)
                try:
                    headers={"Origin":origin,"Content-Type":"application/json",
                             "Tailscale-User-Login":login,"X-Lemma-Key":"key",
                             "X-Lemma-Signature":"sig","X-Lemma-Nonce":self.worker.challenge()["nonce"]}
                    c.request('POST',path,data,headers)
                    r=c.getresponse()
                    return r.status,json.loads(r.read())
                finally: c.close()
            try:
                self.assertEqual(call("/challenge",login="another")[0],403)
                self.assertEqual(call("/challenge",origin="null")[0],403)
                self.assertIn("nonce",call("/challenge")[1])
                self.assertEqual(call("/pair",json.dumps({"code":self.db.invite()}).encode())[0],200)
                self.assertEqual(call("/resume")[0],200)
                self.assertEqual(call("/chat",self.data)[1],{"answer":"OK"})
                self.assertEqual(call("/end")[0],200)
                self.assertEqual(call("/resume")[0],401)
            finally:
                server.shutdown()
                t.join()

    @unittest.skipUnless(shutil.which("node") and VERIFIER.is_file(),"Web Crypto and CryptoKit")
    def test_signed_browser(self):
        root = patch.object(trusted,"ROOT",VERIFIER.parent)
        root.start()
        self.addCleanup(root.stop)
        messages=[]
        for path,body in (("/pair",json.dumps(dict(code=self.db.invite())).encode()),
                          ("/chat",self.data),("/chat",self.data)):
            nonce=self.worker.challenge()["nonce"]
            messages.append((path,nonce,body))
        source="""
const c=require('node:crypto').webcrypto.subtle;
(async()=>{
 const pair=await c.generateKey({name:'ECDSA',namedCurve:'P-256'},false,['sign','verify']);
 const key=Buffer.from(await c.exportKey('raw',pair.publicKey)).toString('base64');
 const sigs=[];
 for(const msg of JSON.parse(require('fs').readFileSync(0,'utf8'))){
   const sig=await c.sign({name:'ECDSA',hash:'SHA-256'},pair.privateKey,Buffer.from(msg));
   sigs.push(Buffer.from(sig).toString('base64'));
 }
 console.log(JSON.stringify([key,...sigs]));
})();
"""
        data=[f"Lemma/1\n{ORIGIN}\n{p}\n{n}\n{b.decode()}" for p,n,b in messages]
        key,*sigs=json.loads(subprocess.check_output(["node","-e",source],input=json.dumps(data).encode()))
        for (path,nonce,body),sig in zip(messages[:2],sigs):
            self.worker.signed(path,body,key,sig,nonce)
        with self.assertRaises(Rejected):
            self.worker.signed('/chat',self.data+b' ',key,sigs[2],messages[2][1])
        self.model.assert_called_once_with("Hello")

class SecondaryTests(unittest.TestCase):
    def test_binding(self):
        import remote_service as service
        info = dict(Self=dict(DNSName="studio.example.ts.net.", UserID=1, ID="n"),
                    User={"1":{"LoginName":LOGIN}}, BackendState="Running")
        with tempfile.TemporaryDirectory() as tmp, patch.object(service,"DATA",Path(tmp)):
            config = Path(tmp)/"secondary.json"
            config.write_text(json.dumps(dict(host=LOGIN, guest="guest@example.invalid")))
            config.chmod(0o600)
            with patch.object(service,"query",side_effect=[info,{"TCP":{"8443":{}}}]):
                b = service.preflight("ts")
                self.assertEqual(b['origin'],ORIGIN[:-4]+"8444")
                self.assertEqual(b['login'],"guest@example.invalid")
                self.assertEqual(b['host'],LOGIN)
            with patch.object(service,"query",side_effect=[info,{"TCP":{"8444":{}}}]):
                with self.assertRaises(SystemExit): service.preflight("ts")
            info["User"]["1"]["LoginName"]="wrong@example.invalid"
            with patch.object(service,"query",side_effect=[info,{}]):
                with self.assertRaises(SystemExit): service.preflight("ts")
            config.chmod(0o644)
            with self.assertRaises(ValueError): service.secondary()

    @patch("trusted.verify")
    def test_private_wallpaper(self,verify):
        with tempfile.TemporaryDirectory() as tmp:
            db = Registry(Path(tmp))
            image = db.root/"wallpaper.jpg"
            image.write_bytes(bytes.fromhex("ffd8ff"))
            image.chmod(0o600)
            worker=Trusted(LOGIN,ORIGIN,"Demo",ChatEndpoint(Mock()),db)
            def resume():
                return worker.signed("/resume",b"{}","key","signature",worker.challenge()["nonce"])
            with self.assertRaises(Rejected): resume()
            db.enroll(db.invite(),"key")
            self.assertIn("wallpaper",resume())
            image.chmod(0o644)
            self.assertNotIn("wallpaper",resume())

    def test_guest_only(self):
        import io
        from email.message import Message
        handler=TrustedHandler.__new__(TrustedHandler)
        handler.server=Mock()
        handler.server.session.login='guest@example.invalid'
        handler.server.session.origin=ORIGIN[:-4]+'8444'
        handler.command='POST'
        handler.path='/challenge'
        handler.headers=Message()
        handler.headers['Tailscale-User-Login']=LOGIN
        handler.headers['Origin']=handler.server.session.origin
        handler.headers['Content-Type']='application/json'
        handler.headers['Content-Length']='2'
        handler.rfile=io.BytesIO(b'{}')
        handler.reply=Mock()
        with self.assertRaises(Rejected): handler.route()
        handler.headers.replace_header('Tailscale-User-Login',handler.server.session.login)
        handler.route()
        handler.reply.assert_called_once()
