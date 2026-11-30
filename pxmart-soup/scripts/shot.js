// Screenshot an HTML report to PNG: node shot.js <in.html> <out.png>
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1000, height: 1200 }, deviceScaleFactor: 2 });
  await p.goto('file://' + path.resolve(process.argv[2]));
  await p.waitForTimeout(300);
  await p.screenshot({ path: process.argv[3], fullPage: true });
  await b.close();
})();
