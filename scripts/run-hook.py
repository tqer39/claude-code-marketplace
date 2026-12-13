# /// script
# requires-python = ">=3.11"
# dependencies = ["pre-commit-hooks==6.0.0", "identify==2.6.16"]
# ///
"""旧フックのファイル種別・除外条件と、修正時に失敗する動作を維持する。"""

import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys

from identify.identify import tags_from_path


# 種別、パスの正規表現、実行コマンドを一か所にまとめる。
HOOKS = {
    "check-added-large-files": ({"file"}, "", [sys.executable, "-m", "pre_commit_hooks.check_added_large_files", "--maxkb=512"]),
    "detect-aws-credentials": ({"text"}, "", [sys.executable, "-m", "pre_commit_hooks.detect_aws_credentials", "--allow-missing-credentials"]),
    "detect-private-key": ({"text"}, "", [sys.executable, "-m", "pre_commit_hooks.detect_private_key"]),
    "end-of-file-fixer": ({"text"}, "", [sys.executable, "-m", "pre_commit_hooks.end_of_file_fixer"]),
    "mixed-line-ending": ({"text"}, "", [sys.executable, "-m", "pre_commit_hooks.mixed_line_ending", "--fix=lf"]),
    "trailing-whitespace": ({"text"}, "", [sys.executable, "-m", "pre_commit_hooks.trailing_whitespace_fixer"]),
    "cspell": ({"text"}, "", ["cspell", "--no-must-find-files", "--no-progress", "--no-summary", "--gitignore", "--files"]),
    "markdownlint": ({"markdown"}, r"", ["markdownlint-cli2"]),
    "textlint": ({"file"}, r"\.(txt|md|mdown|markdown)$", ["textlint"]),
    "shellcheck": ({"shell"}, "", ["shellcheck"]),
    "biome": ({"json"}, r"\.(jsx?|tsx?|c(js|ts)|m(js|ts)|d\.(ts|cts|mts)|jsonc?|css|svelte|vue|astro|graphql|gql)$", ["biome", "check", "--write", "--files-ignore-unknown=true", "--no-errors-on-unmatched"]),
    "prettier": ({"yaml"}, "", ["prettier", "--write", "--list-different", "--ignore-unknown"]),
    "renovate": ({"file"}, r"renovate\.json", ["renovate-config-validator"]),
}

# 旧定義で commit-msg を対象から外していなかった検査を同じ順序で適用する。
COMMIT_MSG_HOOKS = (
    "detect-aws-credentials", "detect-private-key", "mixed-line-ending", "cspell",
    "markdownlint", "textlint", "shellcheck", "biome", "prettier", "renovate",
)

FIXING_HOOKS = {"end-of-file-fixer", "mixed-line-ending", "trailing-whitespace", "biome", "prettier"}


def content_digest(filename):
    with open(filename, "rb") as source:
        return hashlib.file_digest(source, "sha256").digest()


def select_files(name, candidates):
    types, pattern, _ = HOOKS[name]
    selected = []
    for filename in candidates:
        if not os.path.lexists(filename) or re.search(r"^.+/package.*.json$", filename):
            continue
        tags = tags_from_path(filename)
        if not types <= tags or not re.search(pattern, filename):
            continue
        if name == "textlint" and filename.startswith(".claude/"):
            continue
        selected.append(filename)
    return selected


def run_hook(name, candidates):
    files = select_files(name, candidates)
    if not files:
        return 0
    # フォーマッタの成功でも書き換えがあればコミットを止め、再ステージを求める。
    # サイズ検査などの読み取り専用ジョブでは不要。修正ジョブも一定量ずつ読む。
    before = {f: content_digest(f) for f in files if Path(f).is_file()} if name in FIXING_HOOKS else {}
    command = HOOKS[name][2]
    if command[0] not in (sys.executable, "shellcheck"):
        binary = Path(__file__).resolve().parent.parent / "node_modules" / ".bin" / command[0]
        if not binary.is_file():
            print("検査ツールがありません。mise exec -- npm install を実行してください。", file=sys.stderr)
            return 1
        command = [str(binary), *command[1:]]
    result = subprocess.run([*command, *files], check=False)
    changed = [f for f, digest in before.items() if content_digest(f) != digest]
    if changed:
        print("修正されたファイルを確認して再ステージしてください: " + ", ".join(changed))
    return (128 - result.returncode if result.returncode < 0 else result.returncode) or bool(changed)


def check_commit_message(filename):
    failed = False
    for name in COMMIT_MSG_HOOKS:
        result = run_hook(name, [filename])
        failed = bool(result) or failed
    return int(failed)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--commit-msg"]:
        sys.exit(check_commit_message(sys.argv[2]))
    if sys.argv[1:] == ["--test"]:
        import unittest

        sys.path.insert(0, str(Path(__file__).resolve().parent))
        suite = unittest.defaultTestLoader.discover("scripts", pattern="test_hooks.py")
        sys.exit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())
    sys.exit(run_hook(sys.argv[1], sys.argv[2:]))
