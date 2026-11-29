# A2CharaGuide 作業メモ

## 概要
AION2 の4キャラ（Nyrneia=テンプラー `nyr` / にめ=チャンター `nime` / あーぜま=クレリック `azema` / にめーや=チャンター `nimeya`）向けビルドガイド。1枚のHTML（画像は埋め込み）を生成する。

## ファイル構成
- `build.sh` … GitHub Actions から呼ぶビルド。`fetch.py`（公式データ取得）→ `planner.py`（生成）→ `public/index.html`。取得失敗時は前回データで続行。`SKIP_FETCH=1` で取得を飛ばす。
- `.github/workflows/update.yml` … 毎日 20:00 UTC・main への push・手動で、`bash build.sh` → `public/` を GitHub Pages に公開（`upload-pages-artifact` → `deploy-pages`）。Secrets は不要。
- `aion2_guide_tool/app/` … スクリプト本体（標準ライブラリのみ）。
  - `updater.py` ページ内「今すぐ更新」ボタンのHTML・CSS・JS（`workflow_dispatch` を呼び、実行を監視して読み直す。トークンは localStorage `aion2guide:v1:ghtoken`）
  - `growplan.py` キャラページ先頭の「育成プラン」欄（更新ボタン・未割り当てポイント入力・次にやること）
  - `fetch.py` 取得 / `planner.py` 生成の入口 / `site.py` ページ / `fx.py` ダメージ計算 / `research_patch.py` 回し・ホットバー配置 / `boardopt.py` `stigsel.py` 最適化 / `builds.py` キャラ定義 / `settings.json` 所持スティグマ点
  - `*_info.json` `*_equip.json` `*_b1..6.json` `items/` … 公式データの保存分
- `aion2_guide_tool/ガイドを開く.bat` … 手元で開く用。`app/serve.py` を起動してブラウザで開く。ページの「今すぐ更新」「更新」がこのPCで直接動く（GitHub 不要）。
- `aion2_guide_tool/更新.bat` … 手元更新用。
- `public/` … ビルド出力（gitignore）。

## ビルド
- `aion2_guide_tool/app` で `python -I -X utf8 planner.py <出力パス>`（1〜3分）。末尾の `NG 0 of 315` が検算結果。
- 出力はスキル説明辞書の並び順だけ実行ごとに変わる（内容は同じ）。

## 作業履歴
- 2026-11-28〜29: ガイド作成。プリセット2種（PvE兼用／表層PvP）、調整タブ、余りポイント入力、使わない方が強い技の除外、ホットバー12枠（左4手動・中4マクロ・右4手動）。
- 2026-11-29: Documents\A2CharaGuide に移動。Git 管理開始。公開用に `build.sh` を追加。手元で `SKIP_FETCH=1 bash build.sh` が通ることを確認（NG 0 of 315）。

- 2026-11-29: スティグマは必ず5枠埋める方針に変更。Lv1 の攻撃スティグマは「装着のみ」扱い（`fx.py` と `planner.py` 内JSで、Lv2以上だけダメージを回しに入れる）。`stigsel.py` は空き枠を Lv1 で必ず埋め、`idle` として返す。にめ=粉砕撃1、にめーや=マルクタンの怒り1。検算 NG 0 of 317。

- 2026-11-29: 公開先を GitHub Pages に決定（https://jinwktk.github.io/A2CharaGuide/）。いったん Vercel で試し、データセンターからでも公式データが取れること（Python 3.12・約5分半）は確認済みだが、アカウント連携の都合で採用せず、Vercel 用の設定は削除。無料プランの Pages は公開リポジトリが条件のため、リポジトリを公開に変更。
- 2026-11-29: ページに「今すぐ更新」ボタンを追加（`updater.py`、`planner.py` の書き出し直前で差し込み）。トークン未登録なら GitHub の実行画面を開き、登録済みなら API で起動して完了後に再読み込み。検算 NG 0 of 318。
- 2026-11-29: 「まだゲームに反映していない変更」を追加。`site.py` の `pending_items(k)` が公式データの現在値とおすすめの差（スティグマLv・素Lv・通常盤の付け替え）を出し、ホーム（`pending_home`、`planner.py` で更新欄の直後に差し込み）と各キャラページ（`pending_char`）に表示。クイックスロット・マクロ・特化は公式データに無いので対象外。
- 2026-11-29: 同じジョブ（にめ・にめーや＝チャンター）は同じ装着にする方針に変更。`research_patch.py` の `SHARED` が「そのジョブの全員が取得済みのスティグマ」を作り、`stigsel.choose(..., only=)` で候補を限る（Lvは所持点が違うのでキャラごと。同じ点数なら同じ振り方になることを確認）。表層PvPも `PVP['nime']` を にめーや と同じ装着・配置にした。にめの5枠目は粉砕撃→マルクタンの怒り（火力指数 +8.78%→+8.59%）。Lvまでそろえる案（にめの各Lvをにめーや以上に固定）は +5.44% まで落ちるので不採用。`stigsel.run` に `floor`（下げないLv）を追加。検算 NG 0 of 318。
- 2026-11-30: 各キャラページの先頭に「育成プラン（次にやること）」を追加（`growplan.py`: `panel`・`CSS`・`JS`。`site.char_page` で差し込み、`planner.py` で CSS/JS を追加）。「更新」ボタン（ホームの今すぐ更新と同じ処理）、読み込みからの経過、未割り当てのディーヴァニオン／スキル／スティグマ ポイントの入力（localStorage `aion2guide:v1:<k>:grow`、取得日時が変わると初期値に戻る）→ 開けるマス・上げる素Lv・スティグマ配分・特化チェックの残数を表示。計算は調整タブと同じものを `window.A2GP[k]()`（`planner.py` のJS内、`official(fn)` の間だけ公式の現在＋推奨スティグマで計算）経由で使う。データに `skRaw`（素Lv）と `skillCost` を追加。検算 NG 0 of 319。
- 2026-11-30: 岩撃砕の使用条件を火力計算に追加。スキル説明の「スキル使用時に Ns間、スキル[X]を使用できます」を `fx.build` が `gate`（例: 岩撃砕 ← 打撃砕2s・回転撃2s・マルクタンの怒り3s・結縛の烙印3s）として読み、`evaluate` と `planner.py` のJS（`calc1`）で「使えるようにする技の回数 × その時間内に撃てる回数（再使用5sなら1回、CDなし特化なら 時間÷1.5）」を上限にする。これまでは岩撃砕をいつでも撃てる前提で過大評価していた。Lv1のマルクタンの怒りを毎回使う場合は `X['gate_lv1']` で試算でき、にめは −0.18%（ほぼ同じ）なので装着のみのまま、説明文に試算を表示。おすすめのLv配分は変わらず、火力指数の数字だけ変化（にめ +8.59%→+6.92%、にめーや +3.92%→+2.36%）。検算 NG 0 of 319。
- 2026-11-30: 岩撃砕の特化の優先を ④→⑤→③ から ④→③→⑤ に変更（`research_patch.py` の `setp`、対ボス・雑魚狩り）。使用条件を入れた計算では、Lv16で③確定クリティカルを⑤CDなしに替えると にめ −3.65%、④＋③のままなら +0.60%。⑤は3つ目が選べるLv20から。「CDなしは1.5秒に1回」の仮定に依存（ゲーム内で2〜3秒の間に入る回数は未計測）。今のおすすめ（2人ともLv14）は変わらない。
- 2026-11-30: 手元のPCで、ページのボタンから直接更新できるようにした。`aion2_guide_tool/ガイドを開く.bat` → `app/serve.py`（標準ライブラリのみ、127.0.0.1:8765 だけで待ち受け）がガイドを配信し、`POST /api/update`（Host・独自ヘッダー `X-A2Guide`・Origin を確認）で `fetch.py` → `planner.py` を実行、`GET /api/status` で進行状況を返す。`updater.py` のJSは、ホスト名が 127.0.0.1／localhost の時だけこちらを使い（トークン設定は隠す）、完了後に読み直す。公開ページ（GitHub Pages）の動きは従来どおり。実測: 全4キャラの取得＋作り直しで約4分。

- 2026-11-30: キャラページの「更新」を、そのキャラだけの更新にした（手元のみ。実測18秒）。`fetch.py <k>` はそのキャラだけを4本並列で取得（引数なしは従来どおり全キャラ・1秒に1回）、キャラごとの取得日時を `fetched.json` に記録（`growplan.panel` が使う）。`serve.py` は `POST /api/update?k=<k>`、`updater.py` は `window.A2Update(k)` を公開し、`growplan.py` のボタンが呼ぶ。作り直しは `stats.parse_desc` と盤面のスキル名解析に `lru_cache` を付けて約100秒→約14秒（出力は同一）。

## 注意
- 公式APIはブラウザからの直接取得不可（CORS）。取得はサーバー側（ビルド時）で行う。
- 取得は、全キャラ（自動更新・ホームのボタン）は1秒に1回まで。キャラ指定（手元のキャラ別更新）だけ4本並列（`fetch.py`）。
- Windows の `python3` はストア案内の偽物のことがあるので、`build.sh` は実際に動く方を選ぶ。
- リポジトリは公開。秘密情報や個人のメールアドレス・ローカルのパスをコミットしない。
