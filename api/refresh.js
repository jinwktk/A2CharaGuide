// 1日1回 Vercel Cron から呼ばれ、Deploy Hook を叩いてサイトを作り直す。
// 環境変数: CRON_SECRET（Vercel が Authorization に付ける）, DEPLOY_HOOK_URL（Deploy Hook のURL）
module.exports = async (req, res) => {
  const secret = process.env.CRON_SECRET;
  if (!secret || req.headers.authorization !== `Bearer ${secret}`) {
    return res.status(401).json({ ok: false, error: 'unauthorized' });
  }
  const hook = process.env.DEPLOY_HOOK_URL;
  if (!hook) {
    return res.status(500).json({ ok: false, error: 'DEPLOY_HOOK_URL is not set' });
  }
  try {
    const r = await fetch(hook, { method: 'POST' });
    return res.status(r.ok ? 200 : 502).json({ ok: r.ok, status: r.status });
  } catch (e) {
    console.error('deploy hook failed', e);
    return res.status(502).json({ ok: false, error: 'deploy hook request failed' });
  }
};
