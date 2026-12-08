// Design and copy rules that a test can check (SPEC 12.3, 12.4, 12.5, 11.6).
import { CHECKUP_DISCLAIMER } from '../src/lib/checkup';
import { readdirSync, readFileSync, statSync } from 'fs';
import { join } from 'path';

import { DISCLAIMER } from '../src/components/Disclaimer';
import { SMS_CONSENT_TEXT } from '../src/lib/consent';
import { contrastRatio } from '../src/lib/contrast';
import { dark, light, type Palette } from '../src/theme/colors';

describe('contrast (WCAG AA, 4.5 to 1)', () => {
  test('hand-checked ratios', () => {
    expect(contrastRatio('#000000', '#FFFFFF')).toBeCloseTo(21, 5);
    expect(contrastRatio('#FFFFFF', '#FFFFFF')).toBeCloseTo(1, 5);
    // #767676 on white is the well-known lightest gray that passes: about 4.54.
    expect(contrastRatio('#767676', '#FFFFFF')).toBeCloseTo(4.54, 2);
  });

  const pairs = (p: Palette): [string, string, string][] => [
    ['ink on paper', p.ink, p.paper],
    ['muted on paper', p.muted, p.paper],
    ['accent on paper', p.accent, p.paper],
    ['up on paper', p.up, p.paper],
    ['down on paper', p.down, p.paper],
    ['button text on accent', p.onAccent, p.accent],
    ['ink on pressed row', p.ink, p.rule],
    ['paper on ink (remove button, checked box)', p.paper, p.ink],
    // Cards and the tinted header card (2026-12-09).
    ...(['card', 'upTint', 'downTint'] as const).flatMap((bg) =>
      (['ink', 'muted', 'up', 'down', 'accent'] as const).map(
        (fg): [string, string, string] => [`${fg} on ${bg}`, p[fg], p[bg]],
      ),
    ),
    ['badge text on up', p.onFill, p.up],
    ['badge text on down', p.onFill, p.down],
  ];

  for (const [mode, palette] of [
    ['light', light],
    ['dark', dark],
  ] as const) {
    for (const [name, fg, bg] of pairs(palette)) {
      test(`${mode}: ${name} is at least 4.5`, () => {
        expect(contrastRatio(fg, bg)).toBeGreaterThanOrEqual(4.5);
      });
    }
  }
});

// Every source file under app/ and src/.
function sourceFiles(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return sourceFiles(path);
    return /\.(ts|tsx)$/.test(name) ? [path] : [];
  });
}
const root = join(__dirname, '..');
const files = [...sourceFiles(join(root, 'app')), ...sourceFiles(join(root, 'src'))];

// The text a user can see: string literals and JSX text. Code comments are skipped.
function visibleText(source: string): string[] {
  const noComments = source.replace(/\/\*[\s\S]*?\*\//g, '').replace(/^\s*\/\/.*$/gm, '').replace(/\{\s*\/\*.*?\*\/\s*\}/g, '');
  const strings = [...noComments.matchAll(/'((?:[^'\\\n]|\\.)*)'|`((?:[^`\\]|\\.)*)`|"((?:[^"\\\n]|\\.)*)"/g)].map(
    (m) => m[1] ?? m[2] ?? m[3] ?? '',
  );
  const jsxText = [...noComments.matchAll(/>([^<>{}]*[A-Za-z][^<>{}]*)</g)].map((m) => m[1] ?? '');
  return [...strings, ...jsxText];
}

describe('copy rules (SPEC 12.4)', () => {
  const banned = [
    /\bAI\b/,
    /\bsmart\b/i,
    /\binsights?\b/i,
    /\bunlock/i,
    /\bsupercharge/i,
    /\bseamless/i,
    /game-changer/i,
    /\bcrucial\b/i,
    /\bdelve/i,
    /\benhance/i,
    /\bfoster/i,
    /\bleverage/i,
    /\bempower/i,
    /\bvibrant\b/i,
    /\brobust\b/i,
  ];

  test.each(files.map((f) => [f.slice(root.length + 1), f]))('%s has no banned words, em dashes or exclamation marks', (_, file) => {
    const source = readFileSync(file, 'utf8');
    // Em dashes are banned anywhere, even in comments.
    expect(source).not.toContain('—');
    for (const text of visibleText(source)) {
      for (const word of banned) expect(text).not.toMatch(word);
      // An exclamation mark followed by a space or the end is sentence punctuation.
      // ("!==" and "!x" in code are not visible text, but this keeps strings honest too.)
      expect(text).not.toMatch(/![\s'"`]|!$/);
    }
  });

  test('the checker finds a banned word and an exclamation mark', () => {
    expect(visibleText("const a = 'Unlock smart insights!';")).toEqual(['Unlock smart insights!']);
  });
});

describe('no emoji anywhere in the app (SPEC 12.3)', () => {
  test.each(files.map((f) => [f.slice(root.length + 1), f]))('%s', (_, file) => {
    expect(readFileSync(file, 'utf8')).not.toMatch(/\p{Extended_Pictographic}/u);
  });
});

describe('Ideas rules (SPEC 11.6)', () => {
  test('the disclaimer is word for word', () => {
    expect(DISCLAIMER).toBe(
      'These ideas come from a published, rules-based model and are the same for every reader. ' +
        'They are not personalized advice or a recommendation to buy or sell. ' +
        'Past results, including backtests, do not predict future returns.',
    );
  });

  const ideaFiles = files.filter((f) => /idea|scoreboard|methodology/i.test(f) && !f.endsWith('Disclaimer.tsx'));

  test('there are Ideas files to check', () => {
    expect(ideaFiles.length).toBeGreaterThanOrEqual(6);
  });

  test.each(ideaFiles.map((f) => [f.slice(root.length + 1), f]))('%s never says buy, sell, you should, guaranteed or price target', (_, file) => {
    for (const text of visibleText(readFileSync(file, 'utf8'))) {
      expect(text).not.toMatch(/\b(buy|buying|sell|selling|you should|guaranteed?|price target)\b/i);
    }
  });

  test('every Ideas screen shows the disclaimer', () => {
    const screens = ['app/(tabs)/ideas.tsx', 'app/idea/[symbol].tsx', 'app/scoreboard.tsx', 'app/methodology.tsx', 'src/components/IdeasList.tsx'];
    for (const s of screens) expect(readFileSync(join(root, s), 'utf8')).toContain('<Disclaimer />');
  });

  // Personal data (watchlist, profile) only comes from the app state in src/state.
  test('Ideas code never imports the app state that holds personal data', () => {
    for (const f of ideaFiles) expect(readFileSync(f, 'utf8')).not.toMatch(/useStore|@\/state\//);
  });
});

test('the text consent wording matches SPEC 10.4 exactly', () => {
  expect(SMS_CONSENT_TEXT).toBe(
    'Text me alerts about stocks on my watchlist. Up to 2 texts a day. Msg and data rates may apply. Reply STOP to cancel, HELP for help.',
  );
});

describe('Check-up rules (SPEC 19.5)', () => {
  test('the disclaimer is word for word', () => {
    expect(CHECKUP_DISCLAIMER).toBe(
      'This check-up describes your own holdings using public data. It is not advice to buy, sell or switch anything.',
    );
  });

  const checkupFiles = files.filter((f) => /checkup|SharesField/i.test(f));

  test('there are check-up files to check', () => {
    expect(checkupFiles.length).toBeGreaterThanOrEqual(5);
  });

  // The disclaimer has to say "buy, sell or switch"; nothing else may.
  test.each(checkupFiles.map((f) => [f.slice(root.length + 1), f]))('%s says the number and nothing more', (_, file) => {
    for (const text of visibleText(readFileSync(file, 'utf8'))) {
      if (text === CHECKUP_DISCLAIMER) continue;
      expect(text).not.toMatch(/\b(buy|sell|switch|you should|too much|risky|diversify)\b/i);
    }
  });

  test('Ideas code never imports the check-up', () => {
    const ideaFiles = files.filter((f) => /idea|scoreboard|methodology/i.test(f));
    for (const f of ideaFiles) {
      expect(readFileSync(f, 'utf8')).not.toMatch(/from '[^']*(checkup|useCheckupAccess|SharesField)'/);
    }
  });
});
