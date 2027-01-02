"""Run the installed worker loop against a fictional CLI, no network or launchd."""
import json
from pathlib import Path
import sys
import time
from unittest.mock import MagicMock, patch

data = Path(sys.argv[1]).resolve()
if data != Path.home()/"Remote" or sys.argv[2] not in ("foreground", "legacy"):
    sys.exit("Expected isolated journey directory")
sys.path.insert(0, str(data/"app"))
import remote_service as service
import web_release

service.DATA = web_release.DATA = data
service.FLAG = data/"ready"
host = "node.example.ts.net"
login = "test@example.invalid"
binding = dict(login=login, origin="https://"+host+":8443", node="demo", ts="fixture")
service.DB = MagicMock()
service.DB.locked.return_value.__enter__.return_value = {"binding": binding}
listener = MagicMock(server_port=38215)
listener.handle_request.side_effect = lambda: time.sleep(.1)
process = MagicMock()
process.poll.return_value = None


def status(command, **kwargs):
    if command == ["fixture", "status", "--json"]:
        config = dict(Self=dict(ID="demo", DNSName=host+".", UserID=1),
                      User={"1":dict(LoginName=login)}, BackendState="Running")
    elif command == ["fixture", "serve", "status", "--json"]:
        config = {}
        if serve.called:
            args = serve.call_args.args[0]
            if args != ["fixture","serve","--https=8443","http://127.0.0.1:38215"]:
                raise ValueError("Unexpected listener binding")
            config = dict(TCP={"8443":{"HTTPS":True}},
                          Web={host+":8443":{"Handlers":{"/":{"Proxy":args[-1]}}}})
            if sys.argv[2] == "foreground":
                config = dict(Foreground={"session":config})
    else:
        raise ValueError("Unexpected CLI call")
    return json.dumps(config).encode()


with patch.object(service, "Server") as server, patch.object(service, "local_chat"), \
        patch.object(service, "assistant"), patch.object(service.subprocess, "check_output", status), \
        patch.object(service.subprocess, "Popen", return_value=process) as serve:
    server.return_value.__enter__.return_value = listener
    service.run()
