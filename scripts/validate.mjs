#!/usr/bin/env node
// Structural gate for this marketplace.
//
// It parses the marketplace manifest, every plugin manifest, and every SKILL.md
// frontmatter, then confirms that each relative link a skill cites actually
// exists on disk. It prints how many checks it ran, because a gate that hides
// its check count can quietly stop checking and still report success.
//
// It exits 1 when any check fails AND when it finds zero SKILL.md files.
// Zero matched files is not a pass. That is the first pattern in the catalogue
// this repository ships, and the repository does not get to commit it.
//
// Node 22+, ESM, no external dependencies.

import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { dirname, join, relative, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const rel = (absolute) => relative(root, absolute).split(sep).join('/') || '.';

const NAME_MAX = 64;
const DESCRIPTION_MAX = 1024;
const NAME_SHAPE = /^[a-z0-9-]+$/;
const XML_TAG = /<[A-Za-z]/;
// Reserved vendor words. A skill name carrying one of these reads as an
// official component and is rejected here rather than at install time.
const RESERVED_IN_NAME = ['claude', 'anthropic'];
// [text](target) with an optional "title" after the target.
const MARKDOWN_LINK = /\[[^\]]*\]\(\s*([^)\s]+)(?:\s+"[^"]*")?\s*\)/g;
// http:, https:, mailto:, data: and friends. Anything with a scheme is external.
const URL_SCHEME = /^[A-Za-z][A-Za-z0-9+.-]*:/;

let checksRun = 0;
let filesInspected = 0;
let currentFile = '(repository)';
const failures = [];

function section(label) {
  currentFile = label;
  console.log('');
  console.log(label);
}

function check(label, ok, detail) {
  checksRun += 1;
  const suffix = detail ? ` -- ${detail}` : '';
  if (ok) {
    console.log(`  pass  ${label}`);
    return true;
  }
  console.log(`  FAIL  ${label}${suffix}`);
  failures.push(`${currentFile}: ${label}${suffix}`);
  return false;
}

function note(text) {
  console.log(`  note  ${text}`);
}

function readJson(path) {
  try {
    return { ok: true, value: JSON.parse(readFileSync(path, 'utf8')) };
  } catch (error) {
    return { ok: false, error: error.message };
  }
}

function isNonEmptyString(value) {
  return typeof value === 'string' && value.trim() !== '';
}

// --- minimal YAML frontmatter reader -----------------------------------------
// Deliberately small: top-level `key: value` pairs, quoted scalars, folded and
// literal block scalars, and indented continuation lines. Anything richer than
// that does not belong in skill frontmatter, so failing to parse it is the
// correct answer rather than a reason to pull in a YAML dependency.

function unquote(raw) {
  const value = raw.trim();
  if (value.length >= 2) {
    const first = value[0];
    const last = value[value.length - 1];
    if ((first === '"' || first === "'") && first === last) {
      return value.slice(1, -1).replace(/\\"/g, '"').replace(/''/g, "'");
    }
  }
  return value;
}

function parseFrontmatter(text) {
  const lines = text.replace(/\r\n/g, '\n').split('\n');
  if (lines[0]?.trim() !== '---') {
    return { ok: false, error: 'file does not open with a --- frontmatter fence' };
  }
  let fenceEnd = -1;
  for (let i = 1; i < lines.length; i += 1) {
    if (lines[i].trim() === '---') {
      fenceEnd = i;
      break;
    }
  }
  if (fenceEnd === -1) {
    return { ok: false, error: 'frontmatter fence is opened and never closed' };
  }

  const data = {};
  let currentKey = null;
  for (const raw of lines.slice(1, fenceEnd)) {
    if (raw.trim() === '' || raw.trim().startsWith('#')) continue;
    const indented = /^\s/.test(raw);
    const pair = /^([A-Za-z0-9_-]+):\s*(.*)$/.exec(raw);
    if (!indented && pair) {
      currentKey = pair[1];
      const value = pair[2].trim();
      // `>`, `|`, `>-`, `|-` open a block scalar; the value arrives on the
      // following indented lines.
      data[currentKey] = /^[>|][+-]?$/.test(value) ? '' : unquote(value);
      continue;
    }
    if (currentKey !== null) {
      data[currentKey] = `${data[currentKey]} ${raw.trim()}`.trim();
      continue;
    }
    return { ok: false, error: `unparsable frontmatter line: ${raw.trim()}` };
  }
  return { ok: true, data };
}

// --- discovery ---------------------------------------------------------------

function walkFiles(dir, out = []) {
  if (!existsSync(dir)) return out;
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    if (entry.name === '.git' || entry.name === 'node_modules') continue;
    const full = join(dir, entry.name);
    if (entry.isDirectory()) walkFiles(full, out);
    else out.push(full);
  }
  return out;
}

function directoriesIn(dir) {
  if (!existsSync(dir)) return [];
  return readdirSync(dir, { withFileTypes: true })
    .filter((entry) => entry.isDirectory())
    .map((entry) => join(dir, entry.name))
    .sort();
}

// --- marketplace manifest ----------------------------------------------------

const marketplacePath = join(root, '.claude-plugin', 'marketplace.json');
section(rel(marketplacePath));
filesInspected += 1;

let marketplace = null;
if (check('manifest exists', existsSync(marketplacePath))) {
  const parsed = readJson(marketplacePath);
  if (check('manifest is valid JSON', parsed.ok, parsed.error)) {
    marketplace = parsed.value;
  }
}

const marketplaceEntries = Array.isArray(marketplace?.plugins) ? marketplace.plugins : [];

if (marketplace) {
  check('name is present', isNonEmptyString(marketplace.name));
  check(
    'owner is present',
    isNonEmptyString(marketplace.owner) ||
      (typeof marketplace.owner === 'object' &&
        marketplace.owner !== null &&
        isNonEmptyString(marketplace.owner.name)),
    'owner must be a string or an object carrying a name',
  );
  check(
    'plugins[] is a non-empty array',
    marketplaceEntries.length > 0,
    'a marketplace advertising no plugins installs nothing',
  );

  marketplaceEntries.forEach((entry, index) => {
    const label = `plugins[${index}]`;
    check(`${label}.name is present`, isNonEmptyString(entry?.name));
    check(`${label}.source is present`, isNonEmptyString(entry?.source));
    // The duplicated-version trap: two copies of a version number drift, and
    // the installer reads only one of them.
    check(
      `${label} carries no version field`,
      !(entry && typeof entry === 'object' && 'version' in entry),
      'version lives in plugin.json only',
    );
  });
}

const pluginRootSetting =
  typeof marketplace?.metadata?.pluginRoot === 'string' ? marketplace.metadata.pluginRoot : '.';
const declaredSources = new Set(
  marketplaceEntries
    .filter((entry) => isNonEmptyString(entry?.source))
    .map((entry) => resolve(root, pluginRootSetting, entry.source)),
);

// --- plugin manifests --------------------------------------------------------

const pluginDirs = directoriesIn(join(root, 'plugins'));

section('plugins/');
check(
  'at least one plugin directory exists',
  pluginDirs.length > 0,
  'plugins/ is empty, so nothing below it can be validated',
);

const skillFiles = [];

for (const pluginDir of pluginDirs) {
  const manifestPath = join(pluginDir, '.claude-plugin', 'plugin.json');
  section(rel(manifestPath));
  filesInspected += 1;

  if (!check('manifest exists', existsSync(manifestPath))) continue;

  const parsed = readJson(manifestPath);
  if (!check('manifest is valid JSON', parsed.ok, parsed.error)) continue;
  const manifest = parsed.value;

  check('name is present', isNonEmptyString(manifest?.name));
  check(
    'name matches its directory',
    manifest?.name === rel(pluginDir).split('/').pop(),
    `manifest says "${manifest?.name}", directory says "${rel(pluginDir).split('/').pop()}"`,
  );
  check('description is present', isNonEmptyString(manifest?.description));
  check(
    'version is present',
    isNonEmptyString(manifest?.version),
    'the marketplace entry omits it, so this is the only copy',
  );
  check(
    'version looks like semver',
    /^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$/.test(String(manifest?.version ?? '')),
    `got "${manifest?.version}"`,
  );
  check(
    'directory is declared in marketplace.json',
    declaredSources.has(resolve(pluginDir)),
    'a plugin nobody points at never gets installed',
  );

  const skillsDir = join(pluginDir, 'skills');
  const found = walkFiles(skillsDir).filter((file) => file.endsWith(`${sep}SKILL.md`));
  check(
    `${rel(skillsDir)} contains at least one SKILL.md`,
    found.length > 0,
    'a plugin with no skills ships nothing',
  );
  skillFiles.push(...found.sort());
}

// --- skills ------------------------------------------------------------------

section('skill discovery');
check(
  'at least one SKILL.md was discovered',
  skillFiles.length > 0,
  'zero matched files cannot report success; check the search root before trusting this run',
);

let linkChecks = 0;

for (const skillPath of skillFiles) {
  section(rel(skillPath));
  filesInspected += 1;

  const text = readFileSync(skillPath, 'utf8');
  const parsed = parseFrontmatter(text);
  if (!check('frontmatter parses', parsed.ok, parsed.error)) continue;

  const { name, description } = parsed.data;

  if (check('name is present', isNonEmptyString(name))) {
    check(`name is at most ${NAME_MAX} characters`, name.length <= NAME_MAX, `got ${name.length}`);
    check(
      'name uses lowercase letters, digits and hyphens only',
      NAME_SHAPE.test(name),
      `got "${name}"`,
    );
    for (const reserved of RESERVED_IN_NAME) {
      check(
        `name does not contain "${reserved}"`,
        !name.toLowerCase().includes(reserved),
        'reserved vendor word',
      );
    }
  }

  if (check('description is present and not empty', isNonEmptyString(description))) {
    check(
      `description is at most ${DESCRIPTION_MAX} characters`,
      description.length <= DESCRIPTION_MAX,
      `got ${description.length}`,
    );
    check(
      'description contains no XML tag',
      !XML_TAG.test(description),
      'an unescaped tag truncates the description where it opens',
    );
  }

  // Every relative link the skill cites must resolve to a real file. A skill
  // that points at a reference it does not ship is a promise never exercised.
  const targets = [];
  for (const match of text.matchAll(MARKDOWN_LINK)) {
    const raw = match[1];
    if (raw.startsWith('#') || URL_SCHEME.test(raw)) continue;
    const cleaned = raw.split('#')[0].split('?')[0];
    if (cleaned === '') continue;
    targets.push(cleaned);
  }

  if (targets.length === 0) {
    note('no relative markdown links to resolve');
  }
  for (const target of [...new Set(targets)]) {
    let decoded = target;
    try {
      decoded = decodeURIComponent(target);
    } catch {
      // Leave malformed percent-escapes as written; the existence check below
      // will report the path exactly as the author typed it.
    }
    const resolved = resolve(dirname(skillPath), decoded);
    linkChecks += 1;
    check(`link resolves: ${target}`, existsSync(resolved), `no file at ${rel(resolved)}`);
  }
}

// --- report ------------------------------------------------------------------

console.log('');
console.log('--------------------------------------------------------------');
console.log(`files inspected:   ${filesInspected}`);
console.log(`plugins found:     ${pluginDirs.length}`);
console.log(`skills found:      ${skillFiles.length}`);
console.log(`links resolved:    ${linkChecks}`);
console.log(`checks run:        ${checksRun}`);
console.log(`failures:          ${failures.length}`);

if (failures.length > 0) {
  console.log('');
  for (const failure of failures) console.log(`  ${failure}`);
  console.log('');
  console.log(`validate.mjs: ${failures.length} check(s) failed out of ${checksRun}.`);
  process.exit(1);
}

console.log('');
console.log(`validate.mjs: ${checksRun} check(s) passed.`);
process.exit(0);
