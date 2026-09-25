import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import {execFileSync} from 'node:child_process';

const root = process.cwd();
const scratch = path.join(root, '.superpowers/sdd');
const prefix = process.env.TUNTUN_ARTIFACT_PREFIX ?? 'installed-loop';
if (!/^[a-z0-9-]+$/.test(prefix)) throw new Error('Invalid artifact prefix');
const hash = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
const git = args => execFileSync('git', args, {cwd: root, maxBuffer: 32 * 1024 * 1024, stdio: ['ignore', 'pipe', 'pipe']});
const baselinePath = path.join(scratch, `${prefix}-baseline.json`);
const mode = process.argv[2];
if (mode === 'baseline') {
  if (fs.existsSync(baselinePath)) throw new Error('Refusing to overwrite baseline');
  const records = git(['status', '--porcelain=v1', '-z', '--untracked-files=all']).toString().split('\0').filter(Boolean).map(row => {
    if (/[RC]/.test(row.slice(0, 2))) throw new Error('Rename requires manual handling');
    const relative = row.slice(3);
    const source = path.join(root, relative);
    const bytes = fs.readFileSync(source);
    const before = path.join(scratch, `${prefix}-before`, relative);
    fs.mkdirSync(path.dirname(before), {recursive: true});
    fs.copyFileSync(source, before, fs.constants.COPYFILE_EXCL);
    return {path: relative, status: row.slice(0, 2), sha256: hash(bytes)};
  });
  fs.writeFileSync(baselinePath, JSON.stringify({head: git(['rev-parse', 'HEAD']).toString().trim(), records}, null, 2) + '\n', {flag: 'wx'});
  console.log(`Captured ${records.length} prior dirty paths`);
} else if (mode === 'review') {
  const label = process.argv[3];
  if (!/^[a-z0-9-]+$/.test(label ?? '')) throw new Error('Invalid label');
  const baseline = JSON.parse(fs.readFileSync(baselinePath));
  const prior = new Set(baseline.records.map(r => r.path));
  let report = `# ${prefix} incremental review ${label}\n\nBase and HEAD: ${baseline.head}; no commits.\nDirty files compared with captured baseline; clean files with HEAD; new files with empty.\n`;
  const hashes = [];
  for (const relative of process.argv.slice(4)) {
    if (path.isAbsolute(relative) || relative.split('/').includes('..')) throw new Error('Relative path required');
    const current = path.join(root, relative);
    let bytes;
    if (prior.has(relative)) bytes = fs.readFileSync(path.join(scratch, `${prefix}-before`, relative));
    else { try { bytes = git(['show', `HEAD:${relative}`]); } catch { bytes = Buffer.alloc(0); } }
    const before = path.join(scratch, `${prefix}-review-before`, relative);
    fs.mkdirSync(path.dirname(before), {recursive: true});
    fs.writeFileSync(before, bytes);
    let diff;
    try { diff = git(['diff', '--no-index', '--no-ext-diff', '--unified=10', '--', before, current]); }
    catch (error) { if (error.status !== 1) throw error; diff = error.stdout; }
    report += `\n## ${relative}\n\n${diff.toString() || '(unchanged)\n'}`;
    hashes.push({path: relative, sha256: hash(fs.readFileSync(current))});
  }
  const output = path.join(scratch, `${prefix}-${label}-diff.md`);
  fs.writeFileSync(output, report, {flag: 'wx'});
  fs.writeFileSync(path.join(scratch, `${prefix}-${label}-hashes.json`), JSON.stringify(hashes, null, 2) + '\n', {flag: 'wx'});
  console.log(output);
} else if (mode === 'audit') {
  const baseline = JSON.parse(fs.readFileSync(baselinePath));
  const changed = baseline.records.filter(r => hash(fs.readFileSync(path.join(root, r.path))) !== r.sha256).map(r => r.path);
  const prior = new Set(baseline.records.map(r => r.path));
  const current = git(['status', '--porcelain=v1', '-z', '--untracked-files=all']).toString().split('\0').filter(Boolean).map(row => row.slice(3));
  const added = current.filter(p => !prior.has(p));
  console.log(JSON.stringify({baseline: baseline.records.length, changed, currentCount: current.length, added, headUnchanged: git(['rev-parse', 'HEAD']).toString().trim() === baseline.head, indexEmpty: git(['diff', '--cached', '--name-only']).length === 0}, null, 2));
} else throw new Error('Use baseline, review LABEL FILES, or audit');
