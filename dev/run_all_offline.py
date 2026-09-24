"""Run every chapter program that works without an OpenAI API key.

    python dev/run_all_offline.py            offline programs only
    python dev/run_all_offline.py --mock     ... plus the LLM programs (and the
                                             optional-LLM ones a second time)
                                             against the offline mock server
    python dev/run_all_offline.py --keep     do not delete generated files
    python dev/run_all_offline.py -k ch13    only steps whose name contains ch13

Each program runs from the repository root, as the chapter READMEs show, with
a timeout. A PASS/FAIL/SKIP table is printed at the end and the exit code is
non-zero if anything failed. Programs that need Java, morph-kgc, the MCP SDK,
AWS or the internet are skipped with a reason when that is not available.

--mock uses the mock at 127.0.0.1:$MOCKOAI_PORT (default 8765). If nothing is
listening there, the script starts dev/mock_openai_server.py itself.

In offline mode OPENAI_API_KEY is set to an empty string and OPENAI_BASE_URL
points at a closed local port, so a stray LLM call fails fast instead of
reaching (and billing) the real API, even if your .env holds a real key.
"""
import argparse
import importlib.util
import os
import shutil
import socket
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", ".venv", "venv", ".venv-rml", "node_modules", ".mypy_cache"}
DEAD_URL = "http://127.0.0.1:9/v1"  # discard port: nothing answers there


@dataclass
class Step:
    name: str
    args: list[str]
    mode: str = "offline"  # offline | llm (mock only) | both
    modules: tuple[str, ...] = ()  # importable modules required
    programs: tuple[str, ...] = ()  # executables required on PATH
    skip: str = ""  # always skipped, with this reason
    env: dict[str, str] = field(default_factory=dict)
    timeout: int = 300
    server: list[str] | None = None  # background process started first
    server_port: int = 0


def py(*args: str) -> list[str]:
    return [sys.executable, *args]


SPARQL_PORT = int(os.getenv("EKAI_TEST_SPARQL_PORT", "7899"))

STEPS = [
    Step("ch01 three_answers", py("ch01_why/three_answers.py")),
    Step("ch02 first_graph", py("ch02_rdf/first_graph.py")),
    Step("ch02 named_graphs", py("ch02_rdf/named_graphs.py")),
    Step("ch03 subclass_inference", py("ch03_owl/subclass_inference.py")),
    Step("ch03 kit_closure", py("ch03_owl/kit_closure.py")),
    Step("ch03 hermit_aside", py("ch03_owl/hermit_aside.py"),
         modules=("owlready2",), programs=("java",)),
    Step("ch04 first_shapes", py("ch04_shacl/first_shapes.py")),
    Step("ch04 validate_kit", py("ch04_shacl/validate_kit.py")),
    Step("ch04 rules_demo", py("ch04_shacl/rules_demo.py")),
    Step("ch04 pipeline", py("ch04_shacl/pipeline.py")),
    Step("ch05 explore", py("ch05_sparql/explore.py")),
    Step("ch05 cross_domain", py("ch05_sparql/cross_domain.py")),
    Step("ch05 cross_domain 0.55", py("ch05_sparql/cross_domain.py", "0.55")),
    Step("ch05 views_and_updates", py("ch05_sparql/views_and_updates.py")),
    Step("ch05 benchmark 3", py("ch05_sparql/benchmark.py", "3"), timeout=600),
    Step("ch06 competency questions", py("ch06_capture/test_competency_questions.py")),
    Step("ch06 glossary_to_skos", py("ch06_capture/glossary_to_skos.py")),
    Step("ch06 extract_glossary", py("ch06_capture/extract_glossary.py"), mode="llm"),
    Step("ch07 layer_report", py("ch07_layers/layer_report.py")),
    Step("ch07 export_jsonld", py("ch07_layers/export_jsonld.py")),
    Step("ch07 alignment_demo", py("ch07_layers/alignment_demo.py")),
    Step("ch08 alignment_patterns", py("ch08_standards/alignment_patterns.py")),
    Step("ch08 check_external_iris", py("ch08_standards/check_external_iris.py"),
         skip="downloads FIBO/gist/schema.org releases (needs internet)"),
    Step("ch09 build_source_db", py("ch09_mapping/build_source_db.py")),
    Step("ch09 sql_to_rdf", py("ch09_mapping/sql_to_rdf.py")),
    Step("ch09 incremental_load", py("ch09_mapping/incremental_load.py")),
    Step("ch09 resolve_parties", py("ch09_mapping/resolve_parties.py")),
    Step("ch09 rml/run_rml", py("ch09_mapping/rml/run_rml.py"),
         skip="needs morph-kgc in a separate virtual environment"),
    Step("ch10 ontology_lint", py("ch10_govern/ontology_lint.py")),
    Step("ch10 ontology_diff", py("ch10_govern/ontology_diff.py")),
    Step("ch10 data_dictionary", py("ch10_govern/data_dictionary.py")),
    Step("ch11 ontology_models", py("ch11_extraction/ontology_models.py")),
    Step("ch11 extract_policy_facts", py("ch11_extraction/extract_policy_facts.py"),
         mode="llm"),
    Step("ch12 chunker", py("ch12_documents/chunker.py")),
    Step("ch12 build_evidence_graph", py("ch12_documents/build_evidence_graph.py"),
         mode="both"),
    Step("ch13 local_search", py("ch13_graphrag/local_search.py"), mode="both"),
    Step("ch13 global_search", py("ch13_graphrag/global_search.py"), mode="both"),
    Step("ch14 text2sparql", py("ch14_text2sparql/text2sparql.py"), mode="both"),
    Step("ch14 evaluate", py("ch14_text2sparql/evaluate.py"), mode="both"),
    Step("ch15 hybrid_retrieval", py("ch15_hybrid/hybrid_retrieval.py"), mode="both"),
    Step("ch15 eval_retrieval", py("ch15_hybrid/eval_retrieval.py"), mode="both"),
    Step("ch16 grounded_answer", py("ch16_grounded/grounded_answer.py"), mode="both"),
    Step("ch16 faithfulness", py("ch16_grounded/faithfulness.py"), mode="both"),
    Step("ch17 tools_demo", py("ch17_agents/tools_demo.py")),
    Step("ch17 mcp_client_check", py("ch17_agents/mcp_client_check.py"),
         modules=("mcp",)),
    Step("ch17 agent", py("ch17_agents/agent.py"), mode="llm"),
    Step("ch18 export_nquads", py("ch18_neptune/export_nquads.py")),
    Step("ch18 store_switch_demo local", py("ch18_neptune/store_switch_demo.py"),
         env={"EKAI_STORE": "local"}),
    Step("ch18 store_switch_demo http", py("ch18_neptune/store_switch_demo.py"),
         env={"EKAI_STORE": "http",
              "EKAI_SPARQL_QUERY_URL": f"http://127.0.0.1:{SPARQL_PORT}/sparql"},
         server=py("ch18_neptune/local_sparql_server.py", "--port",
                   str(SPARQL_PORT), "--load", "ch18_neptune/out/kestrelford.nq"),
         server_port=SPARQL_PORT),
    Step("ch18 neptune_bulk_load --dry-run",
         py("ch18_neptune/neptune_bulk_load.py", "start", "--dry-run")),
    Step("ch18 store_switch_demo neptune", py("ch18_neptune/store_switch_demo.py"),
         skip="needs an AWS account and a Neptune cluster"),
    Step("ch19 ontology_quality", py("ch19_evaluation/ontology_quality.py")),
    Step("ch19 run_eval", py("ch19_evaluation/run_eval.py")),
    Step("ch19 run_eval --llm", py("ch19_evaluation/run_eval.py", "--llm"),
         mode="llm"),
    Step("ch20 platform ingest", py("-m", "ch20_capstone.platform", "ingest")),
    Step("ch20 platform ask (docs)",
         py("-m", "ch20_capstone.platform", "ask",
            "How soon must a cyber incident be notified?")),
    Step("ch20 platform ask (graph)",
         py("-m", "ch20_capstone.platform", "ask",
            "Which policies does Brambleway Retail hold?")),
    Step("ch20 platform eval", py("-m", "ch20_capstone.platform", "eval")),
    Step("ch20 platform ask --llm",
         py("-m", "ch20_capstone.platform", "ask",
            "What is the flood deductible?", "--llm"), mode="llm"),
]


# ------------------------------------------------------------ helpers
def port_open(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket() as sock:
        sock.settimeout(0.5)
        return sock.connect_ex((host, port)) == 0


def wait_for_port(port: int, seconds: float = 30) -> bool:
    deadline = time.time() + seconds
    while time.time() < deadline:
        if port_open(port):
            return True
        time.sleep(0.2)
    return False


def snapshot() -> dict[Path, tuple[float, int]]:
    """Every file under the repository (except VCS and virtual envs)."""
    files = {}
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames
                       if d not in SKIP_DIRS and not d.startswith(".venv")]
        for name in filenames:
            path = Path(dirpath) / name
            stat = path.stat()
            files[path] = (stat.st_mtime, stat.st_size)
    return files


def clean(before: dict[Path, tuple[float, int]]) -> tuple[int, list[Path]]:
    """Delete files and folders created since `before`; report changed files."""
    after = snapshot()
    created = [p for p in after if p not in before]
    for path in created:
        path.unlink(missing_ok=True)
    before_dirs = {p.parent for p in before}
    for dirpath, _, _ in sorted(os.walk(ROOT), key=lambda t: -len(t[0])):
        folder = Path(dirpath)
        if folder in before_dirs or folder == ROOT:
            continue
        if any(part in SKIP_DIRS or part.startswith(".venv")
               for part in folder.relative_to(ROOT).parts):
            continue
        if not any(folder.iterdir()):
            folder.rmdir()
    changed = [p for p, sig in before.items()
               if p in after and after[p] != sig and "__pycache__" not in p.parts]
    return len(created), changed


def missing_requirement(step: Step) -> str:
    for module in step.modules:
        if importlib.util.find_spec(module) is None:
            return f"Python package '{module}' not installed"
    for program in step.programs:
        if shutil.which(program) is None:
            return f"'{program}' not found on PATH"
    return ""


def run(step: Step, env: dict[str, str], verbose: bool) -> tuple[str, str, float]:
    """Run one step; return (status, detail, seconds)."""
    reason = step.skip or missing_requirement(step)
    if reason:
        return "SKIP", reason, 0.0
    env = {**env, **step.env}
    server = None
    start = time.time()
    try:
        if step.server:
            if port_open(step.server_port):
                return "FAIL", f"port {step.server_port} already in use", 0.0
            server = subprocess.Popen(step.server, cwd=ROOT, env=env,
                                      stdout=subprocess.DEVNULL,
                                      stderr=subprocess.DEVNULL)
            if not wait_for_port(step.server_port):
                return "FAIL", "background server did not start", 0.0
        proc = subprocess.run(step.args, cwd=ROOT, env=env, timeout=step.timeout,
                              capture_output=True, text=True)
    except subprocess.TimeoutExpired:
        return "FAIL", f"timeout after {step.timeout}s", time.time() - start
    finally:
        if server:
            server.terminate()
            server.wait(timeout=10)
    seconds = time.time() - start
    if verbose:
        print(proc.stdout)
    if proc.returncode != 0:
        lines = (proc.stderr or proc.stdout).strip().splitlines()
        detail = lines[-1] if lines else ""
        print(f"\n----- {step.name} (exit {proc.returncode}) -----")
        print("\n".join((proc.stderr or proc.stdout).strip().splitlines()[-25:]))
        return "FAIL", f"exit {proc.returncode}: {detail}"[:120], seconds
    return "PASS", "", seconds


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--mock", action="store_true",
                        help="also run the LLM programs against the mock server")
    parser.add_argument("--keep", action="store_true",
                        help="keep generated files (out/ folders, *.db, ...)")
    parser.add_argument("-k", default="", help="only steps whose name contains this")
    parser.add_argument("-v", "--verbose", action="store_true",
                        help="print each program's output")
    args = parser.parse_args()

    base = {**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8"}
    base.pop("EKAI_STORE", None)  # chapters default to the local store
    offline_env = {**base, "OPENAI_API_KEY": "", "OPENAI_BASE_URL": DEAD_URL}

    plan = []  # (label, step, env)
    for step in STEPS:
        if step.mode in ("offline", "both"):
            plan.append((step.name, step, offline_env))
    mock_proc = None
    if args.mock:
        port = int(os.getenv("MOCKOAI_PORT", "8765"))
        mock_env = {**base, "OPENAI_API_KEY": "sk-test",
                    "OPENAI_BASE_URL": f"http://127.0.0.1:{port}/v1"}
        mock_env.pop("EKAI_EMBEDDER", None)
        if not port_open(port):
            print(f"Starting the mock server on port {port} ...")
            mock_proc = subprocess.Popen(
                py("dev/mock_openai_server.py"), cwd=ROOT,
                env={**base, "MOCKOAI_PORT": str(port)},
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if not wait_for_port(port):
                print("The mock server did not start.")
                return 2
        for step in STEPS:
            if step.mode in ("llm", "both"):
                plan.append((f"{step.name} [mock]", step, mock_env))
    plan = [item for item in plan if args.k in item[0]]

    before = snapshot()
    results = []
    try:
        for label, step, env in plan:
            print(f"running {label} ...", flush=True)
            results.append((label, *run(step, env, args.verbose)))
    finally:
        if mock_proc:
            mock_proc.terminate()
            mock_proc.wait(timeout=10)
        if not args.keep:
            created, changed = clean(before)
            print(f"\nRemoved {created} generated file(s).")
            for path in changed:
                print(f"WARNING: a program modified {path.relative_to(ROOT)}")

    width = max(len(label) for label, *_ in results) if results else 10
    print(f"\n{'Program':<{width}}  Result  Time    Detail")
    print(f"{'-' * width}  ------  ------  {'-' * 30}")
    for label, status, detail, seconds in results:
        print(f"{label:<{width}}  {status:<6}  {seconds:5.1f}s  {detail}")
    counts = {s: sum(1 for _, st, _, _ in results if st == s)
              for s in ("PASS", "FAIL", "SKIP")}
    print(f"\n{counts['PASS']} passed, {counts['FAIL']} failed, "
          f"{counts['SKIP']} skipped")
    return 1 if counts["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
