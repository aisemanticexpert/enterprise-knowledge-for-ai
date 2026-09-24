# Enterprise Knowledge for AI

**Capturing Business Meaning with Ontologies, Knowledge Graphs and GraphRAG - Theory and Practical Implementation in Python**

Companion code for the book by **Rajesh Kumar Gupta** (First Edition, 2026).

This repository holds every program printed in the book, the shared `ekai` kit the chapters build on, and the ontology, shapes, rules, data and documents of **Kestrelford Group**, the fictional insurance and wealth-management company used as the running example. The programs are tested with Python 3.11 and 3.12 as of September 2026.

## What is inside

```text
enterprise-knowledge-for-ai/
  ekai/             the shared kit: llm, ns, paths, kit, store
  ontology/         layers: enterprise, insurance, finance, commercial,
                    alignment, evidence, vocabularies (SKOS)
  shapes/           SHACL shapes per layer
  rules/            SHACL-AF rules (insurance, finance)
  data/             Kestrelford CSVs: parties, policies, claims, positions ...
  docs/             fictional policy wordings and a wealth policy statement
  queries/          saved SPARQL queries (.rq)
  tests/            pytest checks for the kit
  dev/              offline mock OpenAI server and helper scripts
  ch01_why/ ... ch20_capstone/   one folder per chapter, each with a README
  Dockerfile  docker-compose.yml  requirements.txt  pyproject.toml  .env.example
```

The `ekai` package is installed in editable mode, so every chapter imports the same helpers:

| Module | What it gives you |
|---|---|
| `ekai.llm` | `chat()`, `embed()`, one OpenAI client and the model tiers |
| `ekai.ns` | Namespaces (`ENT`, `INS`, `FIN`, `COM`, `ALN`, `EV`, ...), `bind_all()`, `PREFIXES` |
| `ekai.paths` | `ROOT`, `ONTOLOGY_DIR`, `SHAPES_DIR`, `RULES_DIR`, `DATA_DIR`, `DOCS_DIR`, `QUERIES_DIR` |
| `ekai.kit` | `load_ontology()`, `load_shapes()`, `load_rules()`, `load_instances()`, `validate()`, `reason()` |
| `ekai.store` | `LocalStore`, `SparqlHttpStore`, `NeptuneStore` and `get_store()` |

Every organisation, person, policy and document in the data is fictional. All IRIs use the reserved `example.com` and `example.org` domains.

## Chapters

"API key" says whether a chapter needs an OpenAI API key. "Optional" means the programs run offline and use a model only for an extra step when a key is set. Every program that uses a model also runs against the offline mock server (see below).

| Ch | Topic | Folder | API key? |
|---|---|---|---|
| 1 | Why Enterprise AI Needs Enterprise Knowledge | [ch01_why](ch01_why/) | No |
| 2 | RDF: Turning Business Facts into Graphs | [ch02_rdf](ch02_rdf/) | No |
| 3 | RDFS and OWL: Modelling Meaning and Inference | [ch03_owl](ch03_owl/) | No (HermiT aside needs Java) |
| 4 | SHACL: Validating and Enriching Enterprise Data | [ch04_shacl](ch04_shacl/) | No |
| 5 | SPARQL: Asking the Graph Questions | [ch05_sparql](ch05_sparql/) | No |
| 6 | Capturing Business Knowledge: From Conversations to Concepts | [ch06_capture](ch06_capture/) | For `extract_glossary.py` |
| 7 | The Layered Enterprise Ontology | [ch07_layers](ch07_layers/) | No |
| 8 | Standing on Standards: FIBO, gist, SKOS, PROV-O, schema.org and More | [ch08_standards](ch08_standards/) | No (internet for the IRI check) |
| 9 | Populating the Graph from Enterprise Data | [ch09_mapping](ch09_mapping/) | No |
| 10 | Governance, Versioning and Ontology DevOps | [ch10_govern](ch10_govern/) | No |
| 11 | LLMs as Ontology Engineers: Ontology-Constrained Extraction | [ch11_extraction](ch11_extraction/) | For `extract_policy_facts.py` |
| 12 | From Documents to Evidence Graphs | [ch12_documents](ch12_documents/) | Optional (embeddings) |
| 13 | GraphRAG Fundamentals | [ch13_graphrag](ch13_graphrag/) | Optional (answers, reports) |
| 14 | Ontology-Grounded Text2SPARQL | [ch14_text2sparql](ch14_text2sparql/) | Optional (generation) |
| 15 | Hybrid Retrieval and Rank Fusion | [ch15_hybrid](ch15_hybrid/) | Optional (embeddings) |
| 16 | Evidence-Grounded Answers and Citation Checks | [ch16_grounded](ch16_grounded/) | Optional (answers, judge) |
| 17 | Ontology-Aware Agents and MCP | [ch17_agents](ch17_agents/) | For `agent.py` |
| 18 | Running on Amazon Neptune and Other Triple Stores | [ch18_neptune](ch18_neptune/) | No (AWS for live Neptune) |
| 19 | Evaluating Knowledge-Grounded AI | [ch19_evaluation](ch19_evaluation/) | Only with `--llm` |
| 20 | Capstone: The Kestrelford Enterprise Knowledge Platform | [ch20_capstone](ch20_capstone/) | Only with `--llm` |

Each chapter folder has a `README.md` listing its files, what each one does, and the exact commands to run it.

## Quick start

You need Python 3.11 or later and git (or download the ZIP from GitHub).

```bash
git clone https://github.com/aisemanticexpert/enterprise-knowledge-for-ai.git
cd enterprise-knowledge-for-ai

python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -e .

cp .env.example .env                 # Windows: copy .env.example .env
pytest
```

`pytest` runs the kit's checks (ontology loading, SHACL validation, rules, reasoning, saved queries, the store abstraction including offline SigV4 signing, and the LLM helper against the mock server). It needs no API key and no external service:

```text
32 passed
```

Then edit `.env` and put your OpenAI key in `OPENAI_API_KEY` if you want to use a real model. `.env` is listed in `.gitignore`; never commit it.

Optional extras that are deliberately not in `requirements.txt`:

```bash
pip install owlready2        # Chapter 3 HermiT aside (also needs Java 11 or later)
pip install "mcp>=2.2"       # Chapter 17 MCP server and client
```

Do not install morph-kgc (the optional RML engine in Chapter 9) into this environment: it pins older rdflib and pyoxigraph versions. Use a separate virtual environment, as `ch09_mapping/README.md` shows.

## Running the chapters

Run every program **from the repository root**, not from inside the chapter folder:

```bash
python ch02_rdf/first_graph.py
python ch04_shacl/validate_kit.py
python ch05_sparql/cross_domain.py 0.55
python ch10_govern/ontology_lint.py
python ch15_hybrid/eval_retrieval.py
python -m ch20_capstone.platform ingest
python -m ch20_capstone.platform ask "Which policies does Brambleway Retail hold?"
```

Programs that write files put them in an `out/` folder inside their chapter (a few write next to the program, as their README says). These files are ignored by git.

To run everything at once, `dev/run_all_offline.py` runs every chapter program that works without an API key, each with a timeout, and prints a PASS / FAIL / SKIP table. Programs that need Java, morph-kgc, the MCP SDK, AWS or the internet are skipped with a reason when that prerequisite is missing. Generated files are deleted afterwards (keep them with `--keep`).

```bash
python dev/run_all_offline.py              # offline programs only
python dev/run_all_offline.py --mock       # plus the LLM programs, on the mock
python dev/run_all_offline.py -k ch13 -v   # only Chapter 13, with its output
```

The chapter tests run with pytest as well:

```bash
pytest ch06_capture ch10_govern/tests ch19_evaluation -q
```

## Models and prices

`ekai.llm` defines four model tiers. The defaults, as of September 2026, are:

| Tier | Environment variable | Default |
|---|---|---|
| Cheap | `OPENAI_CHEAP_MODEL` | `gpt-5.4-nano` |
| Default | `OPENAI_MODEL` | `gpt-5.4-mini` |
| Strong | `OPENAI_STRONG_MODEL` | `gpt-6-sol` |
| Embeddings | `OPENAI_EMBED_MODEL` | `text-embedding-3-small` (1,536 dimensions) |

Override any of them in `.env`. GPT-5.x and GPT-6 are reasoning models, so the code never passes `temperature`. Model names and prices change often; check the provider's pricing page before a large run. Chapter 19's evaluation reports cost only when you set `EKAI_PRICE_IN_PER_M` and `EKAI_PRICE_OUT_PER_M` (prices per million tokens) yourself. `OPENAI_BASE_URL` sends the requests to any other OpenAI-compatible server.

## Working offline with the mock LLM server

`dev/mock_openai_server.py` is a small OpenAI-compatible server. It answers chat completions (structured outputs against a JSON schema, tool calls, streaming), embeddings (deterministic 1,536-dimension vectors, so similar texts get similar vectors) and a minimal Responses call. It lets every LLM program run end to end with no key and no cost.

```bash
# terminal 1
python dev/mock_openai_server.py              # listens on 127.0.0.1:8765

# terminal 2
export OPENAI_API_KEY=sk-test
export OPENAI_BASE_URL=http://127.0.0.1:8765/v1
python ch11_extraction/extract_policy_facts.py
python ch17_agents/agent.py "Which claims are high-value, and why?"
```

On macOS and Linux, `source dev/run_mock.sh` starts the server in the background and exports both variables in your shell. `MOCKOAI_PORT` changes the port, `MOCKOAI_HOST` the bind address (use `0.0.0.0` in a container) and `MOCKOAI_LOG=1` prints each request. On Windows PowerShell, set the variables with `$env:OPENAI_API_KEY="sk-test"` and `$env:OPENAI_BASE_URL="http://127.0.0.1:8765/v1"`.

The mock's answers are plausible but not intelligent: use it to test plumbing, not to judge quality. To go back to the real API, remove `OPENAI_BASE_URL` and set a real key.

## Switching triple stores

Programs that call `ekai.store.get_store()` choose the store from `EKAI_STORE`. The three stores have the same methods (`load_turtle`, `load_graph`, `query`, `update`, `count`), and in all of them the query default graph is the union of the named graphs, so the same code gives the same answers.

| `EKAI_STORE` | Store | Settings |
|---|---|---|
| `local` (default) | Embedded pyoxigraph, no server | `EKAI_LOCAL_PATH` (optional; in memory when unset) |
| `http` | Any SPARQL 1.1 endpoint: Oxigraph server, Apache Jena Fuseki, GraphDB ... | `EKAI_SPARQL_QUERY_URL`, `EKAI_SPARQL_UPDATE_URL` (defaults to the query URL), `EKAI_SPARQL_USER`, `EKAI_SPARQL_PASSWORD` (optional) |
| `neptune` | Amazon Neptune Database, IAM (SigV4) signed | `NEPTUNE_ENDPOINT` (host name only, no `https://`, no port), `AWS_REGION` |

For example, against an Oxigraph server on your machine:

```bash
EKAI_STORE=http \
EKAI_SPARQL_QUERY_URL=http://127.0.0.1:7878/query \
EKAI_SPARQL_UPDATE_URL=http://127.0.0.1:7878/update \
  python ch18_neptune/store_switch_demo.py
```

For Fuseki the URLs look like `http://localhost:3030/ds/sparql` and `http://localhost:3030/ds/update`. Without Docker, `python ch18_neptune/local_sparql_server.py --load ch18_neptune/out/kestrelford.nq` starts a small practice endpoint at `http://127.0.0.1:7878/sparql` (create the file first with `python ch18_neptune/export_nquads.py`).

## Docker

Docker is optional. `docker-compose.yml` defines three services:

| Service | What it runs | Port |
|---|---|---|
| `book` | Python 3.12 with the requirements and the `ekai` kit; the repository is mounted at `/app` | none |
| `oxigraph` | Oxigraph server (`ghcr.io/oxigraph/oxigraph`) with a persistent volume and the union default graph | 7878 |
| `mock` | The offline mock OpenAI server | 8765 |

```bash
docker compose build
docker compose run --rm book pytest
docker compose run --rm book python ch04_shacl/validate_kit.py
docker compose run --rm book                  # an interactive shell in /app
```

The `book` service reads `.env` if it exists (it also works without one). Inside the Compose network the services reach each other by name, so from `book` the store is `http://oxigraph:7878` and the mock is `http://mock:8765/v1`, while your host uses `localhost`. Do not copy a `127.0.0.1` URL from your `.env` into the container.

Use the Oxigraph server from the `book` container:

```bash
docker compose up -d oxigraph
docker compose run --rm book python ch18_neptune/export_nquads.py
curl -f -X POST -H "Content-Type: application/n-quads" \
     -T ch18_neptune/out/kestrelford.nq http://localhost:7878/store
docker compose run --rm \
  -e EKAI_STORE=http \
  -e EKAI_SPARQL_QUERY_URL=http://oxigraph:7878/query \
  -e EKAI_SPARQL_UPDATE_URL=http://oxigraph:7878/update \
  book python ch18_neptune/store_switch_demo.py
```

Use the mock from the `book` container:

```bash
docker compose up -d mock
docker compose run --rm \
  -e OPENAI_API_KEY=sk-test -e OPENAI_BASE_URL=http://mock:8765/v1 \
  book python ch16_grounded/grounded_answer.py
```

You can also put these variables in `.env`. Stop everything with `docker compose down` (add `-v` to delete the Oxigraph data). The Oxigraph service starts with `--union-default-graph`, which makes plain triple patterns see every named graph, as in Amazon Neptune and the local store. For the HermiT aside, uncomment the Java lines in the `Dockerfile` and add `owlready2`.

Chapter 20 has its own `ch20_capstone/Dockerfile` and `ch20_capstone/docker-compose.yml` that build the capstone platform image; the comments at the top of those files show the commands.

## Amazon Neptune (Chapter 18)

Everything in Chapter 18 except the live Neptune steps runs locally. To use Neptune Database:

- Create a Neptune cluster (the RDF/SPARQL data model) with IAM database authentication enabled. Requests are signed with AWS Signature Version 4 for the service `neptune-db`; credentials come from the standard AWS chain (environment variables, `~/.aws` profile, instance or task role). Never put AWS keys in `.env`.
- Neptune endpoints are reachable only from inside the cluster's VPC. Run from an EC2 instance or container in the VPC, or through a bastion host or VPN.
- Set `NEPTUNE_ENDPOINT` (host name only) and `AWS_REGION`, then `EKAI_STORE=neptune`.
- Load data with the bulk loader from S3 (the bucket must be in the cluster's region, and the cluster needs an IAM role that can read it):

```bash
python ch18_neptune/export_nquads.py
python ch18_neptune/neptune_bulk_load.py upload --bucket YOUR-BUCKET
python ch18_neptune/neptune_bulk_load.py start --bucket YOUR-BUCKET --role-arn YOUR-ROLE-ARN
python ch18_neptune/neptune_bulk_load.py wait --load-id LOAD-ID
EKAI_STORE=neptune python ch18_neptune/store_switch_demo.py
```

`python ch18_neptune/neptune_bulk_load.py start --dry-run` signs the request with dummy keys and prints it instead of sending it, so you can check it without AWS.

Neptune's default graph is the union of all named graphs; to read one graph, use `GRAPH <...> { ... }` rather than `FROM`. Neptune Analytics is a different engine: it loads RDF as N-Triples only and is queried with openCypher, not SPARQL. As of September 2026, a provisioned db.r5.large instance in us-east-1 costs USD 0.348 per hour on the Standard configuration, plus storage and I/O; check the AWS pricing page for current rates, and delete test clusters when you are done.

## Continuous integration

`.github/workflows/ci.yml` installs the requirements and the kit on Python 3.11 and 3.12, byte-compiles everything, runs the kit and chapter tests, starts the mock server and runs `dev/run_all_offline.py --mock`. It needs no secrets. `ch10_govern/ontology-ci.yml` is the ontology release gate from Chapter 10; copy it into `.github/workflows/` to use it.

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `ModuleNotFoundError: No module named 'ekai'` | Kit not installed, or wrong environment active | Activate `.venv`; run `pip install -e .` in the repository root |
| `pytest` cannot import `pyoxigraph` or `rdflib` | A `pytest` from another Python is on your `PATH` | Activate the virtual environment, or run `python -m pytest` |
| `FileNotFoundError` for `ontology/...` or `data/...` | Program run from inside a chapter folder | Run from the repository root |
| `ImportError: cannot import name 'RdfFormat'` | pyoxigraph downgraded (often by morph-kgc) | `pip install "pyoxigraph>=0.5,<0.6" "rdflib>=7.6"`; keep morph-kgc in its own venv |
| `openai.OpenAIError: The api_key client option must be set` | No `OPENAI_API_KEY` for a program that needs one | Put a key in `.env`, or use the mock server |
| `openai.AuthenticationError` | Wrong `OPENAI_API_KEY` | Check the key, or use the mock server |
| `APIConnectionError` to `127.0.0.1:8765` | `OPENAI_BASE_URL` set but mock not running | Start `python dev/mock_openai_server.py`, or remove the variable |
| Error about an unsupported `temperature` | Reasoning models reject sampling settings | Do not pass `temperature` to GPT-5.x or GPT-6 models |
| `Address already in use` on 7878 or 8765 | Another server holds the port | Stop it, or change the port (`--port`, `MOCKOAI_PORT`) |
| Oxigraph returns fewer rows than the local store | Server started without `--union-default-graph` | Restart with the flag, or query with `GRAPH ?g { ... }` |
| `KeyError: 'EKAI_SPARQL_QUERY_URL'` | `EKAI_STORE=http` without an endpoint | Set the query URL in `.env` or the environment |
| Connection refused from the `book` container | A `127.0.0.1` URL used inside Docker | Use `http://oxigraph:7878/...` and `http://mock:8765/v1` |
| Neptune request hangs or times out | Client outside the cluster's VPC | Run inside the VPC, or through a bastion or VPN |
| Neptune returns `403` | Credentials, region or IAM policy wrong | Check `AWS_REGION` and that the role allows the `neptune-db` actions |
| `hermit_aside.py` fails with a Java error | No Java runtime on `PATH` | Install Java 11 or later and reopen the terminal |
| `ModuleNotFoundError: No module named 'mcp'` | MCP SDK not installed | `pip install "mcp>=2.2"` (Chapter 17 only) |
| `conforms=False` with only a SHACL warning | pySHACL counts warnings as non-conformance | Pass `allow_warnings=True`, or read severities in the report |

If a problem is not listed, run `python -m pytest -x -q` to find the first failing check, then compare `pip list` with `requirements.txt`.

## Licence

The source code, data and configuration files in this repository are released under the [MIT License](LICENSE).

The text of the book *Enterprise Knowledge for AI* is copyright 2026 Rajesh Kumar Gupta. All rights reserved. It is not covered by the MIT License.

Kestrelford Group, Kestrelford Insurance, Kestrelford Wealth and every other organisation and person in the examples are fictional. Standards and products named in the book and in this repository (W3C, EDM Council FIBO, OMG, AWS, OpenAI and others) belong to their owners and are named for identification only.
