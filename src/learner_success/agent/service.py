"""HTTP service the n8n workflow talks to.

Standard library only, so it starts with no extra install. Every endpoint
corresponds to one node in n8n_workflows/learner_success_agent.json, which is
why the workflow can be split into nodes without duplicating logic.

  POST /nlp/extract   {query}                     -> entities and sentiment
  POST /rag/retrieve  {query, module_hint}        -> top passages
  POST /generate      {query, hits, entities, learner_id}
  POST /route         {sentiment, entities, learner_id}
  POST /query         {query, learner_id}         -> the whole path in one hop
  POST /escalate      {ticket_id, ...}            -> writes the escalation row
  GET  /health
"""
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from ..db.connection import session
from . import pipeline

HOST = "127.0.0.1"
PORT = 8765


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _send(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if not length:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/health":
            self._send({"status": "ok", "service": "learner_success_agent"})
        else:
            self._send({"error": "not found"}, 404)

    def do_POST(self) -> None:  # noqa: N802
        payload = self._body()
        query = payload.get("query", "")

        if self.path == "/nlp/extract":
            self._send(pipeline.extract(query))
        elif self.path == "/rag/retrieve":
            self._send(pipeline.retrieve(query, payload.get("module_hint")))
        elif self.path == "/generate":
            self._send(
                pipeline.generate(
                    query,
                    payload.get("hits", []),
                    payload.get("entities", {"module_names": [], "date_strings": []}),
                    pipeline.learner_context(payload.get("learner_id")),
                )
            )
        elif self.path == "/route":
            context = pipeline.learner_context(payload.get("learner_id"))
            self._send(
                pipeline.route(
                    payload.get("sentiment", {}), payload.get("entities", {}), context
                )
            )
        elif self.path == "/query":
            self._send(pipeline.handle(query, payload.get("learner_id"), payload.get("ticket_id")))
        elif self.path == "/escalate":
            decision = payload.get("route", {})
            with session() as connection:
                connection.execute(
                    "UPDATE support_tickets SET routed_to = ?, priority = ?, escalation_reason = ?,"
                    " status = 'in_progress' WHERE ticket_id = ?",
                    (
                        decision.get("destination", "human_operator"),
                        decision.get("priority", "high"),
                        decision.get("reason", "agent_escalation"),
                        payload.get("ticket_id"),
                    ),
                )
            self._send({"escalated": True, "ticket_id": payload.get("ticket_id")})
        else:
            self._send({"error": "not found"}, 404)

    def log_message(self, format: str, *args) -> None:  # noqa: A002
        return


def serve(port: int = PORT) -> None:
    server = ThreadingHTTPServer((HOST, port), Handler)
    print(f"learner success agent listening on http://{HOST}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    serve()
