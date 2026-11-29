# A2CharaGuide

AION2（ユスティエル／Global・AS）の4キャラ向けビルドガイド。公式キャラクター情報室のデータからダメージ計算を行い、ディーヴァニオン・スティグマ・ホットバー配置のおすすめを1枚のHTMLにまとめる。

## 使い方

### サイトで見る
公開URL: https://jinwktk.github.io/A2CharaGuide/

- GitHub Actions（`.github/workflows/update.yml`）が、公式データを取り直してガイドを作り、GitHub Pages に公開する。
- 動くタイミング: 1日1回（日本時間 5:00 ごろ）、`main` への push、手動実行。
- 今すぐ更新したい時: ページ上部の「今すぐ更新」ボタン。
  - トークン未登録: GitHub の実行画面が開くので「Run workflow」を押す。
  - トークン登録済み（「設定」から）: ワンタップで開始し、終わると自動で読み直す。トークンは Fine-grained、対象は A2CharaGuide のみ、Actions を Read and write。保存先はその端末のブラウザだけ。
- 公式データの取得に失敗した時は、リポジトリに入っている前回のデータで作る。
- リポジトリに60日間動きが無いと、GitHub が定期実行を自動で止める（Actions の画面から再開できる）。

### 手元で作る（Windows）
- `aion2_guide_tool/更新.bat` をダブルクリック（Python 3.9 以上が必要）。
- できあがり: `aion2_guide_tool/aion2_build_guide.html`

## 未反映の差分
ホームと各キャラページの「まだゲームに反映していない変更」に、公式データの現在値とおすすめの差（スティグマLv・スキルの素Lv・通常盤の付け替え）が出る。ゲーム内で変えてから更新すると、済んだ項目が消える。

## 設定
各キャラページの先頭の「育成プラン（次にやること）」で、ゲーム内の未割り当てポイント（ディーヴァニオン・スキル・スティグマ）を入力すると、その分で開けるマス・上げるスキル・スティグマの配分が出る。「更新」で公式データを取り直す。

同じジョブのキャラ（にめ・にめーや）は、どちらも取得済みのスティグマの中から選ぶので、装着する5つと配置が同じになる。Lvは所持点の差だけ変わる。

- 所持スティグマ点: `aion2_guide_tool/app/settings.json` の `stig_owned`
- 対象キャラ: `aion2_guide_tool/app/builds.py` の `CHARS`

## 構成
```
build.sh              ビルド（取得 → ガイド作成）
.github/workflows/update.yml  定期更新と公開
aion2_guide_tool/
  更新.bat            手元で更新する時の入口
  app/                取得・計算・ページ生成のスクリプトと公式データ
  icons64/ nodes/ top/  アイコンと参照データ
```

## 手元での確認
```bash
SKIP_FETCH=1 bash build.sh   # 取得を飛ばしてビルドだけ試す
```
最後に `NG 0 of 318` と出れば検算はすべて一致。
