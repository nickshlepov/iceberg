"""The browser's only route to the outside world, for synthetic sites.

The capture browser is told to send all outside traffic through this proxy.
The proxy never connects anywhere: it writes down which address was asked
for and refuses. Requests the page makes are normally answered earlier, by
the stand-ins, so anything that reaches this proxy is something that slipped
past them (for example the browser's own early connections). Each such
attempt is refused and listed in the capture file, for the record only.
"""
import socketserver
import threading


class _Handler(socketserver.StreamRequestHandler):
    def handle(self):
        try:
            first_line = self.rfile.readline(4096).decode("latin-1").strip()
        except OSError:
            return
        # "CONNECT host:443 HTTP/1.1" for HTTPS, "GET http://host/... HTTP/1.1" for HTTP
        parts = first_line.split()
        if len(parts) >= 2:
            target = parts[1]
            host = target.split("//")[-1].split("/")[0].split(":")[0]
            self.server.attempts.append(host)
        try:
            self.wfile.write(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n")
        except OSError:
            pass


class _Server(socketserver.ThreadingTCPServer):
    daemon_threads = True
    allow_reuse_address = True


class RefusingProxy:
    def __init__(self):
        self._server = _Server(("127.0.0.1", 0), _Handler)
        self._server.attempts = []
        self.address = f"http://127.0.0.1:{self._server.server_address[1]}"

    @property
    def attempts(self) -> list[str]:
        return list(self._server.attempts)

    def __enter__(self):
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *exc):
        self._server.shutdown()
        self._server.server_close()
