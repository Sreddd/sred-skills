#!/usr/bin/env node
// Domain balance gate for the prose this repository publishes.
//
// Every example in a skill needs SOME domain, and the cheapest domain to reach
// for is the one the previous example used. Repeat that a few dozen times and
// the repository reads as a manual for one industry that happens to mention
// skills. Rotating domains keeps the patterns industry-neutral: someone working
// on scheduling should not have to translate a billing example before pattern
// 4 is usable to them.
//
// This script counts domain vocabulary across every .md file, groups the counts
// into families, and fails when one family takes more than DOMAIN_MAX_SHARE
// percent of everything counted. It also fails when it counts nothing at all:
// zero matches means the term lists rotted or the walk broke, and neither of
// those is a balanced repository. The other two gates here refuse to pass on an
// empty sweep for the same reason.
//
// Usage:
//   node scripts/check-domains.mjs [path]
//   DOMAIN_MAX_SHARE=25 node scripts/check-domains.mjs
//
// Node 22+, ESM, no external dependencies.

import { readFileSync, readdirSync } from 'node:fs';
import { dirname, extname, join, relative, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const repoRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..');

// An optional path argument narrows the scan, the same way the leak scanner
// takes one, so the gate can be aimed at a throwaway tree and checked.
const target = process.argv[2];
const root = target ? resolve(process.cwd(), target) : repoRoot;
const rel = (absolute) => relative(root, absolute).split(sep).join('/');

const SKIP_DIRS = new Set(['.git', 'node_modules', '.venv', 'dist', 'build', 'target', 'vendor']);

// The cap lives in the environment so it can be tightened without editing code.
// A threshold that requires a code change to move is a threshold nobody moves.
const DEFAULT_MAX_SHARE = 35;
const rawShare = process.env.DOMAIN_MAX_SHARE;
const MAX_SHARE = rawShare === undefined || rawShare === '' ? DEFAULT_MAX_SHARE : Number(rawShare);

if (!Number.isFinite(MAX_SHARE) || MAX_SHARE <= 0 || MAX_SHARE > 100) {
  console.log(`check-domains.mjs: DOMAIN_MAX_SHARE must be a number in (0, 100], got "${rawShare}".`);
  process.exit(1);
}

// Term lists hold roots, not full words. Inflection is handled below, so
// "schedule" also counts scheduled, schedules and scheduling.
//
// Terms are domain vocabulary, not repository vocabulary. Words this project
// uses to talk about itself -- gate, test, file, path, run, merge, review -- are
// deliberately absent: counting them would measure how much the docs discuss
// their own machinery, which is not what this gate is about.
const FAMILIES = {
  finance: [
    'payment', 'pay', 'charge', 'refund', 'invoice', 'billing', 'currency',
    'settlement', 'merchant', 'pricing', 'price', 'discount', 'tax', 'ledger',
    'checkout', 'acquirer', 'payout', 'subscription',
  ],
  logging: [
    'log', 'ingest', 'ingestion', 'telemetry', 'trace', 'span', 'metric',
    'logline', 'appender',
  ],
  scheduling: [
    'schedule', 'cron', 'worker', 'queue', 'enqueue', 'dequeue', 'backoff',
    'dispatch', 'poll', 'timer', 'throttle',
  ],
  documents: [
    'document', 'index', 'corpus', 'tokenize', 'crawl', 'snippet', 'excerpt',
  ],
  access: [
    'permission', 'role', 'grant', 'session', 'credential', 'authenticate',
    'authorization', 'token', 'tenant', 'principal',
  ],
  conversion: [
    'unit', 'convert', 'conversion', 'locale', 'timezone', 'rounding',
    'decimal', 'quantity',
  ],
  notifications: [
    'notification', 'notify', 'subscriber', 'topic', 'webhook', 'inbox',
    'digest', 'recipient',
  ],
  cache: [
    'cache', 'thumbnail', 'evict', 'resize', 'prefetch', 'memoize',
  ],
  sync: [
    'sync', 'synchronize', 'replica', 'mirror', 'snapshot', 'checksum', 'backup',
  ],
};

// Suffixes are enumerated rather than left open, so "log" does not swallow
// "logic" and "unit" does not swallow "unittest". An open-ended \w* would
// inflate every family with unrelated words and quietly make the gate useless.
const INFLECTIONS = '(?:s|es|ed|d|ing|er|ers|or|ors|ion|ions|ment|ments|able)?';

const escapeRe = (value) => value.replace(/[.*+?^${}()|[\]\\-]/g, '\\$&');

function termPattern(term) {
  // Verb roots ending in "e" drop it before -ing/-ed: schedule -> scheduling.
  // The bare stem ("schedul") never stands alone in prose, so allowing it costs
  // nothing and recovers the inflected forms.
  const stems = term.endsWith('e') ? [term, term.slice(0, -1)] : [term];
  const alternation = stems.map(escapeRe).join('|');
  return new RegExp(`\\b(?:${alternation})${INFLECTIONS}\\b`, 'gi');
}

const TERMS = [];
for (const [family, terms] of Object.entries(FAMILIES)) {
  for (const term of terms) {
    TERMS.push({ family, term, re: termPattern(term) });
  }
}

function walk(dir, out = []) {
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    if (entry.isDirectory()) {
      if (SKIP_DIRS.has(entry.name)) continue;
      walk(join(dir, entry.name), out);
    } else if (entry.isFile() && extname(entry.name).toLowerCase() === '.md') {
      out.push(join(dir, entry.name));
    }
  }
  return out;
}

const familyTotals = new Map(Object.keys(FAMILIES).map((family) => [family, 0]));
const termTotals = new Map();
// family -> (file -> count), used to name the files worth editing on a failure.
const perFile = new Map(Object.keys(FAMILIES).map((family) => [family, new Map()]));

let scanned = 0;
let total = 0;

for (const file of walk(root).sort()) {
  const text = readFileSync(file, 'utf8');
  scanned += 1;
  const name = rel(file);

  for (const { family, term, re } of TERMS) {
    re.lastIndex = 0;
    const hits = text.match(re)?.length ?? 0;
    if (hits === 0) continue;

    total += hits;
    familyTotals.set(family, familyTotals.get(family) + hits);
    const termKey = `${family}/${term}`;
    termTotals.set(termKey, (termTotals.get(termKey) ?? 0) + hits);
    const files = perFile.get(family);
    files.set(name, (files.get(name) ?? 0) + hits);
  }
}

const share = (count) => (total === 0 ? 0 : (count / total) * 100);
const ranked = [...familyTotals.entries()].sort((a, b) => b[1] - a[1]);
const over = ranked.filter(([, count]) => share(count) > MAX_SHARE);

console.log('');
console.log('  family          occurrences    share');
console.log('  ------------------------------------');
for (const [family, count] of ranked) {
  const pct = `${share(count).toFixed(1)}%`;
  const flag = share(count) > MAX_SHARE ? '   <-- over cap' : '';
  console.log(`  ${family.padEnd(14)}  ${String(count).padStart(11)}   ${pct.padStart(6)}${flag}`);
}

console.log('');
console.log('--------------------------------------------------------------');
console.log(`files scanned:     ${scanned}`);
console.log(`terms tracked:     ${TERMS.length} across ${Object.keys(FAMILIES).length} families`);
console.log(`terms counted:     ${total}`);
console.log(`cap per family:    ${MAX_SHARE}% (DOMAIN_MAX_SHARE)`);
console.log('');

if (scanned === 0) {
  console.log('check-domains.mjs: zero files scanned. An empty sweep is a broken sweep, not a pass.');
  process.exit(1);
}

if (total === 0) {
  console.log(`check-domains.mjs: zero domain terms counted across ${scanned} file(s).`);
  console.log('Either the term lists no longer match the prose, or the walk is not reaching it.');
  console.log('A gate that matches nothing cannot report imbalance, so it does not get to pass.');
  process.exit(1);
}

if (over.length > 0) {
  for (const [family, count] of over) {
    console.log(`OVER CAP: ${family} holds ${share(count).toFixed(1)}% of ${total} domain terms (cap ${MAX_SHARE}%).`);

    const terms = [...termTotals.entries()]
      .filter(([key]) => key.startsWith(`${family}/`))
      .sort((a, b) => b[1] - a[1])
      .slice(0, 6)
      .map(([key, n]) => `${key.slice(family.length + 1)} (${n})`);
    console.log(`  top terms: ${terms.join(', ')}`);

    const files = [...perFile.get(family).entries()]
      .sort((a, b) => b[1] - a[1])
      .slice(0, 8);
    console.log('  heaviest files:');
    for (const [name, n] of files) {
      console.log(`    ${String(n).padStart(5)}  ${name}`);
    }
    console.log('');
  }
  console.log('Rewrite the examples in those files onto unrelated domains. Do not raise the cap.');
  process.exit(1);
}

console.log(`check-domains.mjs: ${scanned} file(s) balanced, no family above ${MAX_SHARE}%.`);
process.exit(0);
