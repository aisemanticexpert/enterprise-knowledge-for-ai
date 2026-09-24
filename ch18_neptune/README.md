# Chapter 18 - Running on Amazon Neptune and Other Triple Stores

| File | What it does | Needs |
|---|---|---|
| `export_nquads.py` | Kit graph -> `out/kestrelford.nq`, one named graph per source | Nothing |
| `local_sparql_server.py` | Local SPARQL 1.1 Protocol endpoint over pyoxigraph (`POST /sparql`) | Nothing |
| `store_switch_demo.py` | Same queries on `EKAI_STORE=local`, `http` or `neptune` | AWS only for `neptune` |
| `neptune_bulk_load.py` | Upload to S3, start the Neptune loader, poll status (SigV4) | AWS (or `--dry-run`) |

Run from the repository root (no API key is needed in this chapter):

```bash
python ch18_neptune/export_nquads.py
EKAI_STORE=local python ch18_neptune/store_switch_demo.py
python ch18_neptune/local_sparql_server.py --load ch18_neptune/out/kestrelford.nq &
EKAI_STORE=http EKAI_SPARQL_QUERY_URL=http://127.0.0.1:7878/sparql \
  python ch18_neptune/store_switch_demo.py
python ch18_neptune/neptune_bulk_load.py start --dry-run
```

The Neptune steps without `--dry-run` require an AWS account, a Neptune cluster
with IAM authentication, network access to its VPC, `NEPTUNE_ENDPOINT` and
`AWS_REGION`. Generated files go to `ch18_neptune/out/`.
