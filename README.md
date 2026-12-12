# tqer39-plugins

Personal SRE/DevOps plugin marketplace for Claude Code.

## Overview

A centralized marketplace that distributes shared skills and commands across ~20 personal repositories. Built on the [Claude Code Plugin Marketplace](https://code.claude.com/docs/en/plugin-marketplaces) system.

## Installation

```bash
# Add marketplace
/plugin marketplace add tqer39/claude-code-marketplace

# Install plugins
/plugin install git@tqer39-plugins
/plugin install architecture@tqer39-plugins
/plugin install marketplace@tqer39-plugins
/plugin install security@tqer39-plugins
/plugin install agent-config@tqer39-plugins
/plugin install grill-me@tqer39-plugins
```

## Usage

### Adding the marketplace

From within a Claude Code session:

```bash
/plugin marketplace add tqer39/claude-code-marketplace
```

Or configure it in `.claude/settings.json` for your project:

```json
{
  "extraKnownMarketplaces": {
    "tqer39-plugins": {
      "source": {
        "source": "github",
        "repo": "tqer39/claude-code-marketplace"
      }
    }
  }
}
```

### Installing plugins

Install individual plugins by scope:

```bash
# User scope (you, all projects) — default
/plugin install git@tqer39-plugins

# Project scope (shared with team via .claude/settings.json)
/plugin install git@tqer39-plugins --scope project

# Local scope (you, this project only)
/plugin install git@tqer39-plugins --scope local
```

### Managing plugins

```bash
# Browse all available plugins
/plugin

# Enable/disable without uninstalling
/plugin enable git@tqer39-plugins
/plugin disable git@tqer39-plugins

# Uninstall
/plugin uninstall git@tqer39-plugins

# Reload after changes
/reload-plugins
```

### Updating

```bash
# Update all marketplaces
/plugin marketplace update

# Update a specific marketplace
/plugin marketplace update tqer39-plugins
```

### Removing the marketplace

```bash
/plugin marketplace remove tqer39-plugins
```

> **Note:** Removing a marketplace also uninstalls all plugins from it.

### Pre-configuring plugins per project

Add to your project's `.claude/settings.json`:

```json
{
  "extraKnownMarketplaces": {
    "tqer39-plugins": {
      "source": {
        "source": "github",
        "repo": "tqer39/claude-code-marketplace"
      }
    }
  },
  "enabledPlugins": {
    "git@tqer39-plugins": true,
  }
}
```

## Plugins

### git

Git workflow commands and skills.

| Type | Name | Description |
|------|------|-------------|
| Command | auto-commit | Auto stage and commit with emoji prefix + Japanese summary |
| Command | create-branch | Create feature branches with naming conventions |
| Command | create-pr | Create a PR from the current branch with auto push and `claude-auto` label |
| Command | push | Push changes to remote with safety checks |
| Skill | gitignore | Generate and update .gitignore files with automatic project detection |
| Skill | pull-request | Automate GitHub PR workflow with rebase, conflict resolution, and description generation |
| Skill | auto-merge | Generate auto-approve and auto-merge workflow for PRs with `claude-auto` label |

### architecture

Architecture analysis and redesign proposal skills.

| Skill | Description |
|-------|-------------|
| redesign | Architectural analysis and redesign proposal workflow |
| editorconfig | Generate and update .editorconfig files with automatic file type detection |

### marketplace

Marketplace validation and management skills.

| Skill | Description |
|-------|-------------|
| marketplace-lint | Lint marketplace for config issues, doc drift, and structural inconsistencies |

### security

Security review skills: supply chain, dependency auditing, and vulnerability detection.

| Skill | Description |
|-------|-------------|
| supply-chain | Audit supply chain security: lockfile integrity, dependency pinning, typosquatting detection, GitHub Actions SHA pinning, vulnerability scanning config |

### agent-config

LLM coding agent configuration: AGENTS.md creation and tool-specific symlink management.

| Skill | Description |
|-------|-------------|
| agent-config-init | Initialize unified LLM coding agent configuration (AGENTS.md) with symlinks to Claude Code, Cursor, Copilot, Gemini CLI |

### grill-me

Socratic interviewer skill that grills you on plans/designs until shared understanding is reached.

| Skill | Description |
|-------|-------------|
| grill-me | Interview user relentlessly about a plan or design, walking down each branch of the decision tree to reach shared understanding |

Upstream: [mattpocock/skills](https://github.com/mattpocock/skills) (MIT License).

## Development

```bash
make bootstrap    # Install dependencies
just setup        # 依存パッケージと Git フックをインストール
just lint         # Run linting
just test         # フックの回帰テストを実行
```

Git フックは `lefthook.yml` で管理し、`pre-commit` でステージ済みファイルを検査します。
修正されたファイルは確認して再ステージしてください。`commit-msg` では既存の処理でプラグインのバージョンを更新します。
CI と `just lint` は同じ検査を全ファイルに実行します。
Homebrew を使わない環境では mise、Python 3.11 以降、ShellCheck、jq を用意します。
リポジトリのツール設定を確認して `mise trust`、`mise install` を実行します。
続いて `mise exec -- npm install`、`mise exec -- npx --no-install lefthook install` を実行してください。
`mise.toml` で Node.js と uv、`package.json` で Node 製検査ツールの直接依存の版を固定します。
Python 製検査ツールの依存は `scripts/run-hook.py.lock` で固定します。
Node 製検査ツールの推移依存は、旧構成と同じく固定せず、ロックファイルを生成しません。

既存クローンも移行後に `just setup` を再実行し、旧フックを置き換えてください。
`core.hooksPath` の設定がある環境では、フックの保存先を確認してから `mise exec -- npx --no-install lefthook install --force` を実行します。
新しい worktree でも初回に `mise exec -- npm install` が必要です。依存がない場合、フックはエラーでコミットを止めます。

## Validation

```bash
claude plugin validate .
```

## License

Private use only.
