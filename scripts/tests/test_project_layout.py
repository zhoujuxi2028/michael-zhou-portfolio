"""仓库项目目录迁移和 CI 路径过滤回归测试。"""

import fnmatch
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
PROJECTS = {
    "devops-platform-demo": "projects/platform/devops-platform-demo",
    "android-app": "projects/android/android-app",
    "android-testing-demo-compose": "projects/android/android-testing-demo-compose",
    "android-testing-demo-view": "projects/android/android-testing-demo-view",
    "adas-log-toolchain-lab": "projects/data/adas-log-toolchain-lab",
    "edi-reporting-demo": "projects/data/edi-reporting-demo",
    "dual-agent-dev-review-demo": "projects/engineering/dual-agent-dev-review-demo",
    "gjb-dev-standards-lab": "projects/engineering/gjb-dev-standards-lab",
    "ai-security-evaluation-demo": "projects/engineering/ai-security-evaluation-demo",
    "local-rag-ollama": "projects/engineering/local-rag-ollama",
}
FILTERS = {
    ".github/workflows/ai-security.yml": ("projects/engineering/ai-security-evaluation-demo/**",),
    ".github/workflows/ci.yml": (
        "projects/android/android-testing-demo-compose/**",
        "projects/android/android-testing-demo-view/**",
        "projects/data/edi-reporting-demo/**",
        "projects/data/adas-log-toolchain-lab/**",
        "projects/data/adas-log-toolchain-lab/analysis/**",
        "projects/data/adas-log-toolchain-lab/dashboard/**",
        "projects/engineering/dual-agent-dev-review-demo/**",
    ),
    ".github/workflows/adas-pages.yml": (
        "projects/data/adas-log-toolchain-lab/**",
    ),
    ".github/workflows/dvp-deploy.yml": (
        "projects/platform/devops-platform-demo/**",
    ),
    ".github/workflows/dvp-devcontainer.yml": (
        "projects/platform/devops-platform-demo/.devcontainer/**",
    ),
    ".github/workflows/dvp-terraform.yml": (
        "projects/platform/devops-platform-demo/terraform/**",
    ),
    ".github/workflows/gjb-cpp-gate.yml": (
        "projects/engineering/gjb-dev-standards-lab/practice/csrc-gate-demo/**",
    ),
    ".github/workflows/gjb-docs.yml": (
        "projects/engineering/gjb-dev-standards-lab/**",
    ),
}


class ProjectLayoutTest(unittest.TestCase):
    def test_adas_tdd_replay_uses_parent_source_without_parent_tests(self):
        project = "projects/data/adas-log-toolchain-lab"
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = root / "repo"
            repo.mkdir()
            binary = root / "bin"
            binary.mkdir()
            runner = binary / "npx"
            runner.write_text(
                "#!/bin/sh\n"
                "if grep -q '^parent$' src/example.ts 2>/dev/null; then\n"
                "  echo '  Tests  1 failed'\n"
                "elif grep -q '^commit$' src/example.ts 2>/dev/null; then\n"
                "  echo '  Tests  1 passed'\n"
                "else\n"
                "  echo \"Cannot find module 'parent source'\"\n"
                "fi\n",
                encoding="utf-8",
            )
            runner.chmod(0o755)
            env = dict(os.environ, GIT_AUTHOR_NAME="Fixture", GIT_AUTHOR_EMAIL="fixture@example.invalid",
                       GIT_COMMITTER_NAME="Fixture", GIT_COMMITTER_EMAIL="fixture@example.invalid",
                       PATH=str(binary) + os.pathsep + os.environ["PATH"], TMPDIR=temp)

            def git(*args):
                return subprocess.run(
                    ["git", *args], cwd=repo, env=env, check=True,
                    capture_output=True, text=True,
                ).stdout.strip()

            git("init", "-q")
            source = repo / "adas-log-toolchain-lab/src/example.ts"
            source.parent.mkdir(parents=True)
            source.write_text("parent\n", encoding="utf-8")
            git("add", "adas-log-toolchain-lab")
            message = "test: fixture\n\nCo-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>"
            git("commit", "-q", "-m", message)
            (repo / "projects/data").mkdir(parents=True)
            git("mv", "adas-log-toolchain-lab", project)
            (repo / project / "src/example.ts").write_text("commit\n", encoding="utf-8")
            tests = repo / project / "tests"
            tests.mkdir()
            (tests / "example.test.ts").write_text("test\n", encoding="utf-8")
            scripts = repo / project / "scripts"
            scripts.mkdir()
            for name in ("tdd-redgreen.sh", "tdd-project-path.sh", "tdd-prepare-parent.sh"):
                shutil.copyfile(ROOT / project / "scripts" / name, scripts / name)
            git("add", project)
            git("commit", "-q", "-m", message)
            commit = git("rev-parse", "HEAD")
            for ref in (commit, "HEAD"):
                with self.subTest(ref=ref):
                    result = subprocess.run(
                        ["bash", str(scripts / "tdd-redgreen.sh"), ref], cwd=repo,
                        env=env, capture_output=True, text=True,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn("RED: Tests  1 failed", result.stdout)
                    self.assertIn("GREEN: Tests  1 passed", result.stdout, result.stderr)

    def test_adas_tdd_parent_source_follows_migration(self):
        helper = ROOT / "projects/data/adas-log-toolchain-lab/scripts/tdd-prepare-parent.sh"
        with tempfile.TemporaryDirectory() as temp:
            worktree = Path(temp)
            source = worktree / "adas-log-toolchain-lab/src/example.ts"
            source.parent.mkdir(parents=True)
            source.write_text("parent source\n", encoding="utf-8")
            result = subprocess.run(
                ["bash", str(helper), str(worktree), "adas-log-toolchain-lab",
                 "projects/data/adas-log-toolchain-lab"],
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                (worktree / "projects/data/adas-log-toolchain-lab/src/example.ts").read_text(
                    encoding="utf-8"
                ),
                "parent source\n",
            )

    def test_adas_tdd_parent_source_does_not_overwrite_existing_directory(self):
        helper = ROOT / "projects/data/adas-log-toolchain-lab/scripts/tdd-prepare-parent.sh"
        with tempfile.TemporaryDirectory() as temp:
            worktree = Path(temp)
            old = worktree / "adas-log-toolchain-lab"
            new = worktree / "projects/data/adas-log-toolchain-lab"
            old.mkdir(parents=True)
            new.mkdir(parents=True)
            (old / "parent").write_text("parent", encoding="utf-8")
            (new / "existing").write_text("existing", encoding="utf-8")
            result = subprocess.run(
                ["bash", str(helper), str(worktree), "adas-log-toolchain-lab",
                 "projects/data/adas-log-toolchain-lab"],
                capture_output=True, text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual((old / "parent").read_text(encoding="utf-8"), "parent")
            self.assertEqual((new / "existing").read_text(encoding="utf-8"), "existing")

    def test_adas_tdd_path_resolves_commits_before_and_after_migration(self):
        helper = ROOT / "projects/data/adas-log-toolchain-lab/scripts/tdd-project-path.sh"
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp)
            env = dict(os.environ, GIT_AUTHOR_NAME="Fixture", GIT_AUTHOR_EMAIL="fixture@example.invalid",
                       GIT_COMMITTER_NAME="Fixture", GIT_COMMITTER_EMAIL="fixture@example.invalid")

            def git(*args):
                return subprocess.run(
                    ["git", *args], cwd=repo, env=env, check=True,
                    capture_output=True, text=True,
                ).stdout.strip()

            git("init", "-q")
            old = repo / "adas-log-toolchain-lab/tests"
            old.mkdir(parents=True)
            (old / "example.test.ts").write_text("test\n", encoding="utf-8")
            git("add", "adas-log-toolchain-lab")
            message = "test: fixture\n\nCo-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>"
            git("commit", "-q", "-m", message)
            before = git("rev-parse", "HEAD")
            (repo / "projects/data").mkdir(parents=True)
            git("mv", "adas-log-toolchain-lab", "projects/data/adas-log-toolchain-lab")
            git("commit", "-q", "-m", message)
            after = git("rev-parse", "HEAD")

            for commit, expected in (
                (before, "adas-log-toolchain-lab"),
                (after, "projects/data/adas-log-toolchain-lab"),
            ):
                with self.subTest(commit=commit):
                    result = subprocess.run(
                        ["bash", str(helper), commit], cwd=repo, env=env,
                        capture_output=True, text=True,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stdout.strip(), expected)

    def test_gjb_docs_workflow_scans_moved_project(self):
        workflow = (ROOT / ".github/workflows/gjb-docs.yml").read_text(encoding="utf-8")
        command = re.search(r"run: python (\S*check_docs\.py) (\S+)", workflow)
        self.assertIsNotNone(command)
        script, scan_path = command.groups()
        self.assertEqual((ROOT / script).resolve().parents[1], (ROOT / scan_path).resolve())
        self.assertTrue((ROOT / scan_path / "README.md").is_file())

    def test_android_instrumentation_names_and_paths(self):
        workflow = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        job = workflow.split("  android-instrumentation:", 1)[1].split("\n  edi:", 1)[0]
        self.assertIn("project: [android-testing-demo-compose, android-testing-demo-view]", job)
        self.assertIn("name: android-ui-reports-${{ matrix.project }}", job)
        self.assertIn("cd projects/android/${{ matrix.project }} &&", job)
        for report in ("reports/androidTests/connected", "outputs/androidTest-results/connected"):
            self.assertIn("projects/android/${{ matrix.project }}/app/build/" + report, job)

    def test_gjb_cross_project_links_resolve(self):
        project = ROOT / "projects/engineering/gjb-dev-standards-lab"
        for name in (
            "lessons/04-srs-sdd-writing.md",
            "lessons/05-gjb5000-maturity.md",
            "practice/repo-self-check.md",
            "templates/doc-tailoring-example.md",
        ):
            file = project / name
            text = file.read_text(encoding="utf-8")
            for link in re.findall(r"\]\(([^)#]+)", text):
                if link.startswith("../"):
                    with self.subTest(file=name, link=link):
                        self.assertTrue((file.parent / link).exists())

    def test_devcontainer_drift_paths_follow_project_relocation(self):
        project = ROOT / "projects/platform/devops-platform-demo"
        script = (project / ".devcontainer/verify-tools.sh").read_text(encoding="utf-8")
        test = (project / ".devcontainer/tests/test-verify-tools.sh").read_text(encoding="utf-8")
        self.assertIn('$SCRIPT_DIR/../../../..', script)
        self.assertNotIn('"$d/devops-platform-demo"', test)
        self.assertNotIn('"$empty/devops-platform-demo"', test)

    def test_argocd_paths_remain_relative_to_the_external_repository(self):
        apps = ROOT / "projects/platform/devops-platform-demo/gitops/argocd/applications"
        for name in ("dev", "staging", "production"):
            with self.subTest(environment=name):
                content = (apps / f"qa-portfolio-{name}.yaml").read_text(encoding="utf-8")
                self.assertIn("path: devops-platform-demo/helm/qa-portfolio", content)

    def test_devops_tests_resolve_repository_root(self):
        project = ROOT / "projects/platform/devops-platform-demo"
        for filename in (
            "test-capability-matrix.sh",
            "test-dvp-deploy-workflow.sh",
            "test-dvp-pr-workflow.sh",
        ):
            content = (project / "tests" / filename).read_text(encoding="utf-8")
            with self.subTest(script=filename):
                if filename == "test-capability-matrix.sh":
                    root = re.search(r'ROOT="\$\(cd "\$DVP/([^"]+)"', content)
                    base = project
                else:
                    root = re.search(r'ROOT="\$\(cd "\$\(dirname "\$0"\)/([^"]+)"', content)
                    base = project / "tests"
                self.assertIsNotNone(root)
                self.assertEqual((base / root.group(1)).resolve(), ROOT)

    def test_tracked_project_files_are_only_under_their_new_paths(self):
        tracked = subprocess.run(
            ["git", "ls-files"], cwd=ROOT, check=True, capture_output=True, text=True
        ).stdout.splitlines()

        for old_path, new_path in PROJECTS.items():
            with self.subTest(project=old_path):
                self.assertFalse(any(path.startswith(old_path + "/") for path in tracked))
                self.assertTrue(any(path.startswith(new_path + "/") for path in tracked))

    def test_workflow_path_filters_match_moved_project_files(self):
        for workflow, expected_patterns in FILTERS.items():
            content = (ROOT / workflow).read_text(encoding="utf-8")
            patterns = re.findall(r"""['"]([^'"]+\*\*[^'"]*)['"]""", content)
            for pattern in expected_patterns:
                with self.subTest(workflow=workflow, pattern=pattern):
                    self.assertIn(pattern, patterns)
                    sample_path = pattern.removesuffix("**") + "README.md"
                    self.assertTrue(
                        any(fnmatch.fnmatchcase(sample_path, item) for item in patterns),
                        f"{sample_path} is not matched by a configured workflow glob",
                    )


if __name__ == "__main__":
    unittest.main()
