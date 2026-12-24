// Renders og cards for tools/og_cards.py: node og_render.js <jobs.json>, jobs = [[html_path, out_jpg], ...]
const { chromium } = require('playwright');
(async () => {
  const jobs = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));
  const b = await chromium.launch(); const pg = await b.newPage({ viewport: { width: 1200, height: 630 } });
  for (const [src, out] of jobs) {
    await pg.goto('file://' + src); await pg.evaluate(() => document.fonts.ready);
    await pg.screenshot({ path: out, type: 'jpeg', quality: 76, clip: { x: 0, y: 0, width: 1200, height: 630 } });
  }
  await b.close();
})().catch(e => { console.error(e); process.exit(1); });
