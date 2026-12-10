"""Tests for the tier and routing rules. Run: python3 -m pytest skills/pr-review/scripts -q"""

import subprocess
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import pr_review  # noqa: E402

CFG = tomllib.loads(pr_review.CONFIG.read_text())
LAB = "c12-ai/BIC-lab-service"


def f(path, add=10, delete=0):
    return {"path": path, "additions": add, "deletions": delete}


def tier(files, repo="c12-ai/some-repo", labels=()):
    return pr_review.classify(repo, files, list(labels), CFG)[0]


def test_trellis_archive_is_t0_at_any_size():
    assert tier([f(".trellis/tasks/archive/2026-12/x/prd.md", 3000),
                 f(".trellis/tasks/archive/2026-12/x/task.json", 50)]) == "T0"


def test_small_docs_change_is_t0():
    assert tier([f("README.md", 20), f("docs/guide/setup.md", 30)]) == "T0"


def test_large_docs_change_is_t1():
    assert tier([f("docs/a.md", 150), f("docs/b.md", 100)]) == "T1"


def test_one_code_file_makes_docs_pr_t1():
    assert tier([f("README.md"), f("src/app.py")]) == "T1"


def test_ci_workflow_is_t2_even_when_small():
    assert tier([f(".github/workflows/ci.yml", 2)]) == "T2"


def test_migration_is_t2():
    assert tier([f("app/db/migrations/0042_add_col.py", 5)]) == "T2"
    assert tier([f("alembic/versions/abc.py", 5)]) == "T2"


def test_line_count_above_limit_is_t2():
    assert tier([f("src/a.py", 500, 301)]) == "T2"


def test_critical_label_is_t2():
    assert tier([f("src/a.py")], labels=["Critical"]) == "T2"


def test_core_path_beats_docs():
    core = CFG["t2"].get("repos", {})
    repo, entry = next(iter(core.items()))
    path = entry["core"][0].replace("*", "x")
    assert tier([f(path, 1)], repo=repo) == "T2"


def test_empty_file_list_is_t1():
    assert tier([]) == "T1"


def test_routing():
    assert pr_review.owner_bot("c12-ai/BIC-argo-backend", "development", CFG) == "Argophonic"
    assert pr_review.owner_bot("c12-ai/BIC-agent-service", "development", CFG) == "iChory"
    assert pr_review.owner_bot(LAB, "development", CFG) == "iChory"
    assert pr_review.owner_bot(LAB, "bic-argo", CFG) == "Argophonic"
    assert pr_review.owner_bot("c12-ai/Trellis", "main", CFG) == "Watchdog"
    assert pr_review.owner_bot("c12-ai/noosphere-arsenal", "main", CFG) == "Watchdog"


def test_parse_ref():
    assert pr_review.parse_ref("c12-ai/BIC-meta#861") == ("c12-ai/bic-meta", 861)
    assert pr_review.parse_ref("https://github.com/c12-ai/Trellis/pull/7") == ("c12-ai/trellis", 7)


def test_trellis_lines_do_not_count_with_other_files():
    assert tier([f(".trellis/tasks/archive/x/prd.md", 3000), f("README.md", 5)]) == "T0"


def test_large_docs_change_is_never_t2():
    assert tier([f("docs/a.md", 900)]) == "T1"


def test_docs_under_core_folder_stay_docs():
    assert tier([f("docs/migrations/notes.md", 10)]) == "T0"
    assert tier([f(".trellis/tasks/fix-migrations/prd.md", 10)]) == "T0"


def test_compose_yaml_and_nested_dockerfile_are_t2():
    assert tier([f("deploy/compose.prod.yaml", 3)]) == "T2"
    assert tier([f("services/api/Dockerfile", 3)]) == "T2"


def test_repo_and_label_case_do_not_matter():
    assert tier([f("app/session/orchestrator.py", 1)], repo="c12-ai/bic-agent-service") == "T2"
    assert tier([f("src/a.py")], labels=["CRITICAL"]) == "T2"


def test_label_beats_trellis_only():
    assert tier([f(".trellis/tasks/x/prd.md")], labels=["critical"]) == "T2"


def test_claim_is_once_per_sha(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    def run(*a):
        return subprocess.run([sys.executable, pr_review.__file__, *a], cwd=tmp_path).returncode

    assert run("claim", "c12-ai/X#1", "aaa") == 0
    assert run("claim", "C12-AI/x#1", "aaa") == 1          # same PR, other case
    assert run("record", "c12-ai/x#1", "--sha", "aaa", "--tier", "T1", "--verdict", "skipped") == 0
    assert run("claim", "c12-ai/x#1", "aaa") == 0           # skipped can be taken again
    assert run("claim", "c12-ai/x#1", "aaa") == 1           # claimed again: in progress
    assert run("record", "c12-ai/x#1", "--sha", "aaa", "--tier", "T1", "--verdict", "failed") == 0
    assert run("claim", "c12-ai/x#1", "aaa") == 0           # failed frees the head for a retry
    assert run("claim", "c12-ai/x#1", "bbb") == 0           # new head


def test_dry_run_writes_nothing(tmp_path):
    def run(*a):
        return subprocess.run([sys.executable, pr_review.__file__, *a], cwd=tmp_path,
                              capture_output=True, text=True)

    assert run("claim", "c12-ai/x#1", "aaa", "--dry-run").returncode == 0
    out = run("record", "c12-ai/x#1", "--sha", "aaa", "--tier", "T1", "--verdict", "approved", "--dry-run")
    assert out.returncode == 0 and "would write" in out.stdout
    assert not (tmp_path / "state").exists()
