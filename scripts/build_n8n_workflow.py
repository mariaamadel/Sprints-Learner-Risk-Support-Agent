"""Generate n8n_workflows/learner_success_agent.json.

Written by a script rather than by hand so the node ids, positions and
connections stay consistent, and so the file can be rebuilt when an endpoint
changes. The workflow calls the local agent service at each hop, which means
every node has a real job and the latency the workflow sees is the latency
measured in docs/latency_benchmark.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from learner_success.config import PROJECT_ROOT  # noqa: E402

SERVICE = "http://127.0.0.1:8765"
OUT = PROJECT_ROOT / "n8n_workflows" / "learner_success_agent.json"


def node(name: str, type_name: str, version: float, position: list[int], parameters: dict, notes: str = "") -> dict:
    return {
        "parameters": parameters,
        "id": name.lower().replace(" ", "-").replace("(", "").replace(")", ""),
        "name": name,
        "type": type_name,
        "typeVersion": version,
        "position": position,
        "notes": notes,
    }


def http(name: str, path: str, position: list[int], body: str, notes: str = "") -> dict:
    return node(
        name,
        "n8n-nodes-base.httpRequest",
        4.2,
        position,
        {
            "method": "POST",
            "url": f"{SERVICE}{path}",
            "sendBody": True,
            "specifyBody": "json",
            "jsonBody": body,
            "options": {"timeout": 10000},
        },
        notes,
    )


def main() -> None:
    workflow = {
        "name": "Sprints Learner Success Agent",
        "nodes": [
            node(
                "Learner Query Webhook",
                "n8n-nodes-base.webhook",
                2,
                [-460, 300],
                {
                    "httpMethod": "POST",
                    "path": "learner-query",
                    "responseMode": "responseNode",
                    "options": {},
                },
                "Entry point. The LMS posts {query, learner_id} here.",
            ),
            node(
                "Normalise Query",
                "n8n-nodes-base.code",
                2,
                [-240, 300],
                {
                    "jsCode": (
                        "const body = $input.first().json.body || $input.first().json;\n"
                        "const query = String(body.query || '').trim();\n"
                        "const learnerId = String(body.learner_id || '').trim();\n"
                        "const ticketId = body.ticket_id || ('TCK-' + Date.now().toString(36).toUpperCase());\n"
                        "if (!query) { throw new Error('query is required'); }\n"
                        "return [{ json: { query, learner_id: learnerId, ticket_id: ticketId } }];"
                    )
                },
                "Trim and validate. Rejects an empty query before any model work.",
            ),
            http(
                "Extract Entities and Sentiment",
                "/nlp/extract",
                [-20, 300],
                '={{ JSON.stringify({ query: $json.query }) }}',
                "spaCy NER plus TextBlob sentiment. One hop so the workflow never reimplements either.",
            ),
            http(
                "Retrieve Curriculum Context",
                "/rag/retrieve",
                [200, 300],
                "={{ JSON.stringify({ query: $('Normalise Query').item.json.query, "
                "module_hint: ($json.entities.module_names[0] || null) }) }}",
                "TF-IDF retrieval over the curriculum knowledge base. This is the R in RAG.",
            ),
            http(
                "Generate Answer",
                "/generate",
                [420, 300],
                "={{ JSON.stringify({ query: $('Normalise Query').item.json.query, "
                "hits: $json.hits, entities: $('Extract Entities and Sentiment').item.json.entities, "
                "learner_id: $('Normalise Query').item.json.learner_id }) }}",
                "Deterministic extractive stand-in. No model API key exists in this build.",
            ),
            node(
                "Deliberative Routing",
                "n8n-nodes-base.code",
                2,
                [640, 300],
                {
                    "jsCode": (
                        "const sentiment = $('Extract Entities and Sentiment').item.json.sentiment;\n"
                        "const entities = $('Extract Entities and Sentiment').item.json.entities;\n"
                        "const polarity = Number(sentiment.polarity || 0);\n"
                        "const churn = (sentiment.churn_markers || []);\n"
                        "const blocked = (sentiment.blocked_markers || []);\n"
                        "const module = (entities.module_names || [])[0] || null;\n"
                        "let destination = 'self_serve';\n"
                        "let priority = 'low';\n"
                        "let reason = 'no_module_recognised';\n"
                        "if (churn.length) {\n"
                        "  destination = 'human_operator'; priority = 'urgent';\n"
                        "  reason = 'churn_signal:' + churn[0];\n"
                        "} else if (polarity <= -0.35) {\n"
                        "  destination = 'human_operator'; priority = 'high';\n"
                        "  reason = 'strongly_negative_sentiment';\n"
                        "} else if (polarity <= -0.1 && blocked.length) {\n"
                        "  destination = 'human_operator'; priority = 'high';\n"
                        "  reason = 'negative_and_blocked:' + blocked[0];\n"
                        "} else if (module) {\n"
                        "  destination = 'ta_queue'; priority = 'normal';\n"
                        "  reason = 'curriculum_question:' + module;\n"
                        "}\n"
                        "return [{ json: {\n"
                        "  ticket_id: $('Normalise Query').item.json.ticket_id,\n"
                        "  learner_id: $('Normalise Query').item.json.learner_id,\n"
                        "  query: $('Normalise Query').item.json.query,\n"
                        "  answer: $('Generate Answer').item.json.answer,\n"
                        "  generator: $('Generate Answer').item.json.generator,\n"
                        "  modules: entities.module_names || [],\n"
                        "  dates: entities.date_strings || [],\n"
                        "  polarity, destination, priority, reason,\n"
                        "  human_review_required: destination === 'human_operator'\n"
                        "} }];"
                    )
                },
                "Same decision order as src/learner_success/agent/router.py, kept in one place per side.",
            ),
            node(
                "Escalate To Human?",
                "n8n-nodes-base.if",
                2,
                [860, 300],
                {
                    "conditions": {
                        "options": {"caseSensitive": True, "version": 2},
                        "conditions": [
                            {
                                "leftValue": "={{ $json.human_review_required }}",
                                "rightValue": True,
                                "operator": {"type": "boolean", "operation": "true", "singleValue": True},
                            }
                        ],
                        "combinator": "and",
                    }
                },
                "The escalation branch the brief asks for.",
            ),
            http(
                "Write Escalation",
                "/escalate",
                [1080, 180],
                "={{ JSON.stringify({ ticket_id: $json.ticket_id, route: { destination: $json.destination, "
                "priority: $json.priority, reason: $json.reason } }) }}",
                "Persists the escalation to support_tickets. In production this node is also where the "
                "Slack or email notification goes.",
            ),
            node(
                "Respond To Learner",
                "n8n-nodes-base.respondToWebhook",
                1,
                [1300, 300],
                {"respondWith": "json", "responseBody": "={{ JSON.stringify($('Deliberative Routing').item.json) }}"},
                "Always returns the routing decision plus the answer.",
            ),
        ],
        "connections": {
            "Learner Query Webhook": {"main": [[{"node": "Normalise Query", "type": "main", "index": 0}]]},
            "Normalise Query": {"main": [[{"node": "Extract Entities and Sentiment", "type": "main", "index": 0}]]},
            "Extract Entities and Sentiment": {
                "main": [[{"node": "Retrieve Curriculum Context", "type": "main", "index": 0}]]
            },
            "Retrieve Curriculum Context": {"main": [[{"node": "Generate Answer", "type": "main", "index": 0}]]},
            "Generate Answer": {"main": [[{"node": "Deliberative Routing", "type": "main", "index": 0}]]},
            "Deliberative Routing": {"main": [[{"node": "Escalate To Human?", "type": "main", "index": 0}]]},
            "Escalate To Human?": {
                "main": [
                    [{"node": "Write Escalation", "type": "main", "index": 0}],
                    [{"node": "Respond To Learner", "type": "main", "index": 0}],
                ]
            },
            "Write Escalation": {"main": [[{"node": "Respond To Learner", "type": "main", "index": 0}]]},
        },
        "settings": {"executionOrder": "v1"},
        "pinData": {},
        "meta": {
            "instanceId": "sprints-capstone-local",
            "description": (
                "RAG backbone for the learner success agent. Webhook in, NLP and retrieval over HTTP, "
                "deterministic generation stand-in, deliberative routing, escalation branch."
            ),
        },
        "tags": [{"name": "sprints-capstone"}],
    }

    names = {n["name"] for n in workflow["nodes"]}
    for source, spec in workflow["connections"].items():
        assert source in names, source
        for branch in spec["main"]:
            for link in branch:
                assert link["node"] in names, link["node"]

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(workflow, indent=2), encoding="utf-8")
    print(f"wrote {OUT} with {len(workflow['nodes'])} nodes and {len(workflow['connections'])} connection sets")


if __name__ == "__main__":
    main()
