"""컨테이너 연결 확인용 Backend 상태 응답 서버를 제공한다."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class PlaceholderHandler(BaseHTTPRequestHandler):
    """상태 확인 경로에 placeholder 응답을 반환하는 HTTP 핸들러."""

    def do_GET(self):
        """GET 요청에 대해 상태 확인 응답을 반환한다."""
        if self.path != "/api/health":
            self.send_error(404)
            return

        body = json.dumps(
            {"status": "UP", "placeholder": True},
            separators=(",", ":"),
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), PlaceholderHandler).serve_forever()
