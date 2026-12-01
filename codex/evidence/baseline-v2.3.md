# Baseline v2.3 test report

Commit under test: `98e6f6670bfbfdf2fad2efbf15954ecb8e500f9e` (`baseline-v2.3`)

Isolated copy of `codex/*.py` and `codex/index.html`. No SQLite files were written into the repository. Python 3.12.3. No provider calls.

Command:

```bash
python3 test_awakening.py
python3 test_enterprise.py
python3 test_evolution.py
python3 test_resilience.py
python3 test_runtime_http.py
python3 test_sentinel.py
python3 test_synapse.py
python3 test_vault.py
```

| Script | Exit | Log |
|---|---|---|
| test_awakening.py | 0 | PASS: 67 distinct contracts, four skills, authorization, cycle and schema rejection |
| test_enterprise.py | 0 | Enterprise component tests passed |
| test_evolution.py | 0 | Ran 1 test in 0.014s OK |
| test_resilience.py | 0 | PASS: recovery, health, backup, verification, corruption detection |
| test_runtime_http.py | 0 | PASS: HTTP auth, background dispatch, audit gate, dependent dispatch, disable, backup verification |
| test_sentinel.py | 0 | PASS: audit gate, rejection, integrity, approval, workflow gate, stop, quota |
| test_synapse.py | 0 | PASS: dependency gating, handoff, cycle rejection |
| test_vault.py | 0 | Ran 1 test in 0.009s OK |

All eight scripts exited 0. This records the unmodified import. It does not mark backlog tasks verified.
