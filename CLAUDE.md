# A2CharaGuide 作業メモ

## 概要
AION2 の4キャラ（Nyrneia=テンプラー `nyr` / にめ=チャンター `nime` / あーぜま=クレリック `azema` / にめーや=チャンター `nimeya`）向けビルドガイド。1枚のHTML（画像は埋め込み）を生成する。

## ファイル構成
- `build.sh` … Vercel のビルド。`fetch.py`（公式データ取得）→ `planner.py`（生成）→ `public/index.html`。取得失敗時は前回データで続行。`SKIP_FETCH=1` で取得を飛ばす。
- `vercel.json` … framework なし、`buildCommand: bash build.sh`、出力 `public`、Cron `0 20 * * *`（UTC）で `/api/refresh`。
- `api/refresh.js` … `CRON_SECRET` を確認し `DEPLOY_HOOK_URL` に POST して再ビルドさせる。
- `aion2_guide_tool/app/` … スクリプト本体（標準ライブラリのみ）。
  - `fetch.py` 取得 / `planner.py` 生成の入口 / `site.py` ページ / `fx.py` ダメージ計算 / `research_patch.py` 回し・ホットバー配置 / `boardopt.py` `stigsel.py` 最適化 / `builds.py` キャラ定義 / `settings.json` 所持スティグマ点
  - `*_info.json` `*_equip.json` `*_b1..6.json` `items/` … 公式データの保存分
- `aion2_guide_tool/更新.bat` … 手元更新用。
- `public/` … ビルド出力（gitignore）。

## ビルド
- `aion2_guide_tool/app` で `python -I -X utf8 planner.py <出力パス>`（1〜3分）。末尾の `NG 0 of 315` が検算結果。
- 出力はスキル説明辞書の並び順だけ実行ごとに変わる（内容は同じ）。

## 作業履歴
- 2026-11-28〜29: ガイド作成。プリセット2種（PvE兼用／表層PvP）、調整タブ、余りポイント入力、使わない方が強い技の除外、ホットバー12枠（左4手動・中4マクロ・右4手動）。
- 2026-11-29: Documents\A2CharaGuide に移動。Git 管理開始。Vercel 用に `build.sh` `vercel.json` `api/refresh.js` を追加。手元で `SKIP_FETCH=1 bash build.sh` が通ることを確認（NG 0 of 315）。Vercel 上での公式データ取得可否は未確認。

- 2026-11-29: スティグマは必ず5枠埋める方針に変更。Lv1 の攻撃スティグマは「装着のみ」扱い（`fx.py` と `planner.py` 内JSで、Lv2以上だけダメージを回しに入れる）。`stigsel.py` は空き枠を Lv1 で必ず埋め、`idle` として返す。にめ=粉砕撃1、にめーや=マルクタンの怒り1。検算 NG 0 of 317。

- 2026-11-29: Vercel プロジェクト `a2charaguide` を CLI で作成し本番デプロイ（https://a2charaguide.vercel.app）。Vercel のビルド環境は Python 3.12 があり、公式データの取得も成功（ビルド約5分半）。取得日時は日本時間で記録するよう `fetch.py` を修正。`vercel git connect` は Vercel アカウントに GitHub の Login Connection が無く失敗（未接続）。そのため push での自動デプロイと Deploy Hook（定期更新）は未設定で、更新は `vercel deploy --prod --yes` を手元で実行する。

## 注意
- 公式APIはブラウザからの直接取得不可（CORS）。取得はサーバー側（ビルド時）で行う。
- 取得は1秒に1回まで（`fetch.py` の `get`）。
- Windows の `python3` はストア案内の偽物のことがあるので、`build.sh` は実際に動く方を選ぶ。
- 秘密情報（Deploy Hook のURL、CRON_SECRET）は Vercel の環境変数にだけ置き、コミットしない。
