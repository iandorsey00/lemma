"""Synthetic private Serve status only. No network or installed account."""
from copy import deepcopy
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

import remote_service as service
import web_release as web

HOST = "node.example.ts.net"
AUTH = HOST + ":8443"
ORIGIN = "https://" + AUTH
DEST = "http://127.0.0.1:38412"
BIND = dict(ts="fixture", login="owner@example.invalid", node="test", origin=ORIGIN)
INFO = dict(Self=dict(ID="test", DNSName=HOST+".", UserID=1),
            User={"1": dict(LoginName=BIND["login"])}, BackendState="Running")


def route(port="8443", dest=DEST):
    return dict(TCP={port: dict(HTTPS=True)},
                Web={HOST+":"+port: dict(Handlers={"/":dict(Proxy=dest)})})


def matches(data):
    return service.private_route(data, ORIGIN, "8443", 38412)


class ServeHealth(unittest.TestCase):
    def test_both_accounts(self):
        other = route("8444", DEST+"0")  # invalid port
        self.assertFalse(matches(dict(**route(), Foreground={"b":other})))
        other = route("8444", "http://127.0.0.1:38413/")
        for data in (route(), dict(Foreground={"session":route()}),
                     dict(**other, Foreground={"session":route()}),
                     dict(Foreground={"b":other, "a":route()})):
            self.assertTrue(matches(data))
        self.assertTrue(service.private_route(other, "https://"+HOST+":8444", "8444", 38413))
        self.assertFalse(matches(other))

    def test_no_overlay_or_alias(self):
        r = route()
        for cfg in (None, [], {}, dict(Foreground=[]), dict(Foreground={"":r}),
                    dict(Foreground={"a":None}), dict(Foreground={"a":r,"b":r}),
                    dict(**r, Foreground={"a":r}), dict(Foreground={"a":dict(Foreground={"b":r})}),
                    dict(TCP=r["TCP"], Foreground={"a":dict(Web=r["Web"])}),
                    dict(Foreground={"a":dict(TCP=r["TCP"]), "b":dict(Web=r["Web"])}),
                    dict(**r, Foreground={"a":route("8444")}),
                    dict(**r, AllowFunnel={AUTH:True}), dict(**r, AllowFunnel={AUTH:0}),
                    dict(AllowFunnel={AUTH:True}, Foreground={"a":r}),
                    dict(Foreground={"a":dict(**r,AllowFunnel={AUTH:True})})):
            with self.subTest(cfg=cfg):
                self.assertFalse(matches(cfg))
        with patch.object(service.subprocess, "check_output", return_value=b'{"Web":{},"Web":{}}'):
            with self.assertRaises(ValueError):
                service.query("fixture", "serve", "status")

    def test_malformed_or_conflicting_fields(self):
        for path, values in [
            (["TCP"], [None, [], {}, {"8444":{"HTTPS":True}}]),
            (["TCP","8443"], [None, {}, {"HTTPS":1}, {"HTTPS":False},
                              {"HTTPS":True,"TCPForward":DEST}, {"HTTP":True}]),
            (["Web"], [None, [], {}, {"elsewhere.ts.net:8443":route()["Web"][AUTH]}]),
            (["Web",AUTH], [False, {}]),
            (["Web",AUTH,"Handlers"], [None, {"/sub":{"Proxy":DEST}},
                                        {"/":{"Proxy":DEST},"/other":{}}]),
            (["Web",AUTH,"Handlers","/"], [{}, None, {"Path":"x","Proxy":DEST}]),
            (["Web",AUTH,"Handlers","/","Proxy"], [None, 38412, DEST+"//", DEST+"/path",
                DEST+"?q", DEST+"#x", "http://localhost:38412", "http://127.0.0.1:38413",
                "https://127.0.0.1:38412", DEST+"@example.invalid"]) ]:
            for value in values:
                data = route()
                obj = data
                for key in path[:-1]:
                    obj = obj[key]
                obj[path[-1]] = value
                with self.subTest(path=path, value=value):
                    self.assertFalse(matches(data))
                    self.assertFalse(matches(dict(Foreground={"s":data})))

    def test_heartbeat_identity_process_and_freshness(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(service, "DATA", Path(tmp)), \
                patch.object(web, "DATA", Path(tmp)):
            started = time.time()
            version = "v1.2.3"
            def tick(info, data):
                with patch.object(service, "query", side_effect=[info, data]):
                    return service.heartbeat(BIND, 38412, version, started)
            for field in ("ID","DNSName","LoginName"):
                changed = deepcopy(INFO)
                target = changed["User"]["1"] if field == "LoginName" else changed["Self"]
                target[field] = "other.example.ts.net"
                self.assertFalse(tick(changed, route()))
            self.assertTrue(tick(INFO, {}))
            path = Path(tmp)/"health"
            self.assertFalse(path.exists())
            for r in (route(), dict(Foreground={"a":route()})):
                self.assertTrue(tick(INFO, r))
                mark = web.read(path)
                self.assertEqual(mark["pid"], os.getpid())
                self.assertTrue(web.healthy(version, started))
                self.assertFalse(web.healthy(version, started+1))
                self.assertFalse(web.healthy("v1.2.4", started))
                with patch.object(time, "time", return_value=mark["time"]+41):
                    tick(INFO, dict(**route(), AllowFunnel={AUTH:True}))
                    self.assertFalse(web.healthy(version, started))
                self.assertEqual(web.read(path), mark)
