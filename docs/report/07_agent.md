## 13. The agent, the workflow and the latency budget

The brief asks for an event driven n8n workflow triggered by an HTTP node, forming the backbone of a retrieval augmented pipeline, with TextBlob sentiment inside it and escalation of negative sentiment to a human operator.

### 13.1 What the workflow does

The export in n8n_workflows/learner_success_agent.json has nine nodes and one branch.

A webhook receives the query. A code node trims and validates it, rejecting an empty body before any model work happens. An HTTP request node calls the local agent service for entity extraction and sentiment. A second calls the retrieval endpoint. A third calls generation. A code node makes the routing decision, an IF node splits on whether human review is required, the escalation branch writes the decision back to the support_tickets table, and a respond node returns the routing decision and the answer together.

Each node calls a real endpoint on the local service rather than reimplementing the logic in JavaScript. That is deliberate. It keeps one implementation of the routing rules, and it means the latency the workflow adds is measurable.

### 13.2 The retrieval corpus, and the gap in it

The knowledge base holds eighteen documents. Sixteen describe one module each: its sprint, its week, the date learners most often attached to it, how many posts mention it, its mean sentiment, how many escalations it generated, and how the cohort performed on that week's quiz. Two more hold the escalation policy and the assessment policy.

Those documents are assembled from tables that exist. They are not a syllabus, because there is no syllabus in the starter assets. The deck names the starter repository as the place a student would find one and that repository is not attached or linked anywhere, so the agent knows what the data says about a module and not what the module contains. For the repetitive questions in the brief, which are about which module, when and how many attempts, that is enough. For "explain backpropagation to me", it is not, and the escalation path covers that.

### 13.3 The generation step is a stand-in, and it says so

No OpenAI or other model key was supplied with this assignment. Rather than write a fake API call and a fabricated response, the generation step is extractive and deterministic: it takes the top retrieved passage, the recognised entities and the learner's own record, and assembles an answer from them. Every response carries `generator: "deterministic_extractive_stand_in"`.

What that costs is real. The answer cannot paraphrase, cannot ask a clarifying question, and cannot answer anything the retrieval did not surface. It is a floor, not a ceiling. Swapping in a model call means replacing one function in src/learner_success/agent/generator.py and adding a key; nothing else in the workflow changes.

### 13.4 Latency

Measured over 120 real forum queries, in process and over HTTP, with the retriever and spaCy warmed first.

| Path | Mean | p50 | p95 | Max |
|---|---:|---:|---:|---:|
| In process | 8.9 ms | 8.7 ms | 11.0 ms | 12.9 ms |
| Over HTTP | 13.9 ms | 10.1 ms | 12.4 ms | 428.7 ms |

Against a 3.5 second budget, the 95th percentile uses 0.35 percent of it.

The 429 millisecond maximum on the HTTP path is the first request, which pays for a cold connection; it is still an eighth of the budget. Where the time goes on the warm path: NLP 4.8 ms, retrieval 0.7 ms, generation 0.01 ms, routing 0.02 ms, and the database lookup for learner context about 3 ms.

I want to be careful about what this proves. It proves the orchestration is not the bottleneck, which is the thing the acceptance criterion is actually testing. It does not prove that a real language model call would fit in 3.5 seconds, because there is no model call here. A hosted model at 200 to 800 milliseconds would still fit comfortably; a large model with a long prompt might not, and the honest engineering answer is to cache the curriculum answers that repeat, which is what the self serve branch is for.

### 13.5 What is not verified

The n8n workflow was not executed inside n8n. There is no n8n installation and no Docker daemon in the build environment, and the starter repository that would have supplied a Docker setup does not exist. What was verified is the structure of the export, that every node's parameters and connections are consistent, and that the exact pipeline each node calls runs correctly and at the latency above over HTTP. Importing the JSON into n8n and pressing execute is the one step this build could not do, and it is listed first in the limitations.

<div class="pagebreak"></div>
