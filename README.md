# A2CharaGuide

AION2（ユスティエル／Global・AS）の4キャラ向けビルドガイド。公式キャラクター情報室のデータからダメージ計算を行い、ディーヴァニオン・スティグマ・ホットバー配置のおすすめを1枚のHTMLにまとめる。

## 使い方

### サイトで見る（Vercel）
- Vercel がビルド時に公式データを取り直し、`public/index.html` を作って公開する。
- 1日1回（日本時間 5:00 ごろ）自動で作り直す。今すぐ更新したい時は Vercel の Deploy Hook のURLを開くか、ダッシュボードから Redeploy する。
- 公式データの取得に失敗した時は、リポジトリに入っている前回のデータで作る。

公開URL: https://a2charaguide.vercel.app

現状は Vercel と GitHub が未接続のため、自動更新は動いていない。更新する時はこのフォルダで `vercel deploy --prod --yes` を実行する（約6分）。Vercel のアカウント設定で GitHub を接続すれば、push での自動デプロイと Deploy Hook が使える。

### 手元で作る（Windows）
- `aion2_guide_tool/更新.bat` をダブルクリック（Python 3.9 以上が必要）。
- できあがり: `aion2_guide_tool/aion2_build_guide.html`

## 設定
- 所持スティグマ点: `aion2_guide_tool/app/settings.json` の `stig_owned`
- 対象キャラ: `aion2_guide_tool/app/builds.py` の `CHARS`

## Vercel 側の設定
| 項目 | 値 |
|---|---|
| Framework Preset | Other（`vercel.json` で指定済み） |
| 環境変数 `DEPLOY_HOOK_URL` | Settings → Git → Deploy Hooks で作ったURL |
| 環境変数 `CRON_SECRET` | 任意の長いランダム文字列 |

2つの環境変数は自動更新（`/api/refresh`）にだけ使う。未設定でもサイトの表示と手動の再デプロイは動く。

## 構成
```
build.sh              Vercel のビルド（取得 → ガイド作成）
vercel.json           ビルド設定と定期実行
api/refresh.js        定期実行から Deploy Hook を叩く関数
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
