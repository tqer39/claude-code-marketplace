.PHONY: bootstrap

# Homebrew をインストールし、依存パッケージをセットアップ
bootstrap:
	@command -v brew >/dev/null 2>&1 || /bin/bash -c "$$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
	@command -v just >/dev/null 2>&1 || brew install just
	@just install
