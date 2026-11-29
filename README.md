# A2CharaGuide

AION2（ユスティエル／Global・AS）の4キャラ向けビルドガイド。公式キャラクター情報室のデータからダメージ計算を行い、ディーヴァニオン・スティグマ・ホットバー配置のおすすめを1枚のHTMLにまとめる。

## 使い方

### サイトで見る
公開URL: https://a2charaguide.vercel.app

- GitHub Actions（`.github/workflows/update.yml`）が、公式データを取り直してガイドを作り、Vercel に公開する。
- 動くタイミング: 1日1回（日本時間 5:00 ごろ）、`main` への push、手動実行。
- 今すぐ更新したい時: GitHub の Actions →「Update guide」→「Run workflow」。
- 公式データの取得に失敗した時は、リポジトリに入っている前回のデータで作る。
- リポジトリに60日間動きが無いと、GitHub が定期実行を自動で止める（Actions の画面から再開できる）。

### 手元で作る（Windows）
- `aion2_guide_tool/更新.bat` をダブルクリック（Python 3.9 以上が必要）。
- できあがり: `aion2_guide_tool/aion2_build_guide.html`

## 設定
- 所持スティグマ点: `aion2_guide_tool/app/settings.json` の `stig_owned`
- 対象キャラ: `aion2_guide_tool/app/builds.py` の `CHARS`

## GitHub の Secrets
| 名前 | 中身 |
|---|---|
| `VERCEL_TOKEN` | Vercel の Account Settings → Tokens で発行したトークン |
| `VERCEL_ORG_ID` / `VERCEL_PROJECT_ID` | `.vercel/project.json` の値（登録済み） |

Vercel と GitHub のログイン連携は使っていない（GitHub アカウントが別の Vercel アカウントに結びついているため）。

## 構成
```
build.sh              ビルド（取得 → ガイド作成）
vercel.json           Vercel のビルド設定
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
最後に `NG 0 of 317` と出れば検算はすべて一致。
