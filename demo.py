"""Local form and report. Run with python demo.py."""

from collections import Counter
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from string import Template
from urllib.parse import parse_qs

from checker import VERDICTS, check_answer
from cli import EXAMPLES, load_example

PAGE = Template(Path(__file__).with_name("demo.html").read_text(encoding="utf-8"))


def render(reference, answer):
    results = check_answer(reference, answer)
    counts = Counter(row["verdict"] for row in results)
    summary = "".join(
        f'<span class="{v}"><b>{counts[v]}</b> {v.replace("_", " ").title()}</span>'
        for v in VERDICTS
    )
    rows = []
    for row in results:
        verdict = row["verdict"]
        rows.append(
            f'<tr><td>{escape(row["claim"])}</td>'
            f'<td><strong class="{verdict}">{verdict}</strong></td>'
            f'<td>{escape(row["evidence"]) or "—"}</td>'
            f'<td>{escape(row["reason"])}</td></tr>'
        )
    return PAGE.substitute(
        reference=escape(reference), answer=escape(answer), summary=summary,
        rows="".join(rows) or '<tr><td colspan="4">Enter an answer to check.</td></tr>',
        examples="".join(f'<a href="/{name}">{name.title()}</a>' for name in EXAMPLES),
    )


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        name = "mixed" if self.path == "/" else self.path[1:]
        if name not in EXAMPLES:
            return self.send_error(404)
        self.report(**load_example(name))

    def do_POST(self):
        if self.path != "/":
            return self.send_error(404)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 <= size <= 65536:
                return self.send_error(413)
            data = parse_qs(self.rfile.read(size).decode(), keep_blank_values=True, max_num_fields=2)
            reference, answer = data["reference"][0], data["answer"][0]
        except (ValueError, KeyError):
            return self.send_error(400)
        if max(len(reference), len(answer)) > 4000:
            return self.send_error(413)
        self.report(reference, answer)

    def report(self, reference, answer):
        body = render(reference, answer).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'")
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 8765), Handler) as server:
        print("Open http://127.0.0.1:8765/  (Ctrl+C to stop)")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
