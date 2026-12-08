// Takes a screenshot of every screen in light and dark mode for the design review
// (gate H6), using the Chrome already installed on this Mac at an iPhone-sized window.
//
// 1. Start the web preview:   npm run web -- --port 8082
// 2. In another terminal:     node scripts/screenshots.mjs
// Pictures land in docs/img/ at the repo root.
//
// This is the web build of the same React Native code, so fonts, colors and layout match
// the phone; native details (the system switch, the status bar) look slightly different.
import { mkdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

import { chromium } from 'playwright-core';

const BASE = process.env.BASE_URL ?? 'http://localhost:8082';
const OUT = join(dirname(fileURLToPath(import.meta.url)), '..', '..', 'docs', 'img');

// [file name, path, optional setup step]. The setup runs before the picture is taken.
const SCREENS = [
  ['01-welcome', '/welcome'],
  ['02-name-email', '/name'],
  ['03-code', '/code?to=sam%40example.com'],
  ['04-add-stocks', '/stocks'],
  ['05-reach', '/reach'],
  [
    '06-reach-text-consent',
    '/reach?choice=both',
    async (page) => {
      await page.getByLabel('Mobile number').fill('(415) 555-0123');
    },
  ],
  ['07-notifications', '/notifications'],
  ['08-watchlist', '/watchlist'],
  ['09-updates', '/updates'],
  ['10-company', '/company/AAPL'],
  ['11-event', '/event/e1'],
  ['12-ideas-locked', '/ideas'],
  ['13-ideas-preview', '/ideas-preview'],
  ['14-idea-detail', '/idea/AVGO'],
  ['15-scoreboard', '/scoreboard'],
  ['16-methodology', '/methodology'],
  ['17-settings', '/settings'],
  ['18-add', '/add'],
];

mkdirSync(OUT, { recursive: true });
const browser = await chromium.launch({ channel: 'chrome', headless: true });

for (const scheme of ['light', 'dark']) {
  const context = await browser.newContext({
    viewport: { width: 390, height: 844 },
    deviceScaleFactor: 2,
    colorScheme: scheme,
    isMobile: true,
    hasTouch: true,
  });
  const page = await context.newPage();
  for (const [name, path, setup] of SCREENS) {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(BASE + path, { waitUntil: 'networkidle' });
    await page.waitForTimeout(800); // fonts and the chart's first layout
    if (setup) await setup(page);
    // React Native Web scrolls inside a div, so a full-page capture would miss the
    // bottom. Make the window as tall as the longest scrolling content instead.
    const tall = await page.evaluate(() =>
      Math.max(...[...document.querySelectorAll('div')].map((d) => d.scrollHeight - d.clientHeight)),
    );
    if (tall > 0) {
      await page.setViewportSize({ width: 390, height: Math.min(844 + tall, 4000) });
      await page.waitForTimeout(500);
    }
    const file = join(OUT, `${name}-${scheme}.png`);
    await page.screenshot({ path: file });
    console.log('saved', file.slice(file.indexOf('docs/')));
  }
  await context.close();
}
await browser.close();
