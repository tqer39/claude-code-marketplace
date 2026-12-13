# デフォルトタスク: 利用可能なコマンドを一覧表示
default:
    @just --list

# Brewfile から依存パッケージをインストール
install:
    brew bundle
    mise trust
    mise install
    mise exec -- npm install

# 環境セットアップ: 依存インストール + Git フックのインストール
setup: install
    mise exec -- npx --no-install lefthook install

# ローカルと CI で同じ検査を全ファイルに対して実行
lint:
    mise run lint

# ファイル選別とフックの失敗・修正動作を検証
test:
    mise run test
