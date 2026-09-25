import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import {execFileSync} from 'node:child_process';

const root = '/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition';
const retained = '/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/guest-cloud-consent-production-gap';
const scratch = path.join(root, '.superpowers/sdd');
const mode = process.argv[2];
if (mode === 'baseline') {
  const output = path.join(scratch, 'backup-view-baseline.json');
  if (fs.existsSync(output)) throw new Error('Baseline already exists; refusing overwrite');
  const status = execFileSync('git', ['status', '--porcelain=v1', '-z', '--untracked-files=all'], {cwd: root}).toString();
  const rows = status.split('\0').filter(Boolean);
  const records = rows.map(row => {
    if (row.slice(0, 2).includes('R') || row.slice(0, 2).includes('C')) throw new Error('Rename requires explicit handling');
    const relative = row.slice(3);
    const source = path.join(root, relative);
    if (!fs.statSync(source).isFile()) throw new Error('Expected regular file');
    const bytes = fs.readFileSync(source);
    const destination = path.join(scratch, 'backup-view-before', relative);
    fs.mkdirSync(path.dirname(destination), {recursive: true});
    fs.copyFileSync(source, destination, fs.constants.COPYFILE_EXCL);
    return {path: relative, status: row.slice(0, 2), sha256: crypto.createHash('sha256').update(bytes).digest('hex')};
  });
  fs.writeFileSync(output, JSON.stringify(records, null, 2) + '\n', {flag: 'wx'});
  console.log(`Captured ${records.length} dirty files with byte-for-byte copies`);
} else if (mode === 'link') {
  if (!fs.readFileSync(path.join(root, 'pnpm-lock.yaml')).equals(fs.readFileSync(path.join(retained, 'pnpm-lock.yaml')))) throw new Error('Lockfiles differ');
  const created = [];
  for (const relative of ['', 'apps/admin']) {
    const pkg = JSON.parse(fs.readFileSync(path.join(root, relative, 'package.json')));
    const dependencies = {...pkg.dependencies, ...pkg.devDependencies};
    for (const [name, version] of Object.entries(dependencies)) {
      const target = fs.realpathSync(path.join(retained, relative, 'node_modules', name));
      const manifest = JSON.parse(fs.readFileSync(path.join(target, 'package.json')));
      if (manifest.name !== name || manifest.version !== version) throw new Error(`Dependency mismatch: ${name}`);
      const destination = path.join(root, relative, 'node_modules', name);
      if (fs.existsSync(destination)) {
        if (fs.realpathSync(destination) !== target) throw new Error(`Existing different entry: ${destination}`);
        continue;
      }
      fs.mkdirSync(path.dirname(destination), {recursive: true});
      fs.symlinkSync(target, destination, 'dir');
      created.push({path: destination, target});
    }
  }
  const report = path.join(scratch, 'backup-view-local-dependency-links.json');
  if (fs.existsSync(report)) throw new Error('Link inventory already exists');
  fs.writeFileSync(report, JSON.stringify(created, null, 2) + '\n', {flag: 'wx'});
  console.log(`Created ${created.length} local dependency links; no install, download or overwrite`);
} else if (mode === 'review') {
  const label = process.argv[3];
  const files = process.argv.slice(4);
  if (!/^(?:[1-6]|final)(?:-v[2-9])?$/.test(label ?? '') || files.length === 0) throw new Error('Review task and paths required');
  const baseline = JSON.parse(fs.readFileSync(path.join(scratch, 'backup-view-baseline.json')));
  const prior = new Set(baseline.map(item => item.path));
  let report = '# Incremental owner-backup task ' + label + '\n\n';
  report += 'Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.\n';
  report += 'Dirty paths compared with captured turn baseline, clean paths with HEAD, new paths with empty.\n\n';
  const hashes = [];
  for (const relative of files) {
    if (path.isAbsolute(relative) || relative.split('/').includes('..')) throw new Error('Relative repository path required');
    const current = path.join(root, relative);
    const before = path.join(scratch, 'backup-view-review-before', relative);
    fs.mkdirSync(path.dirname(before), {recursive: true});
    let bytes;
    if (prior.has(relative)) bytes = fs.readFileSync(path.join(scratch, 'backup-view-before', relative));
    else {
      try { bytes = execFileSync('git', ['show', `HEAD:${relative}`], {cwd: root, stdio: ['ignore', 'pipe', 'pipe']}); }
      catch { bytes = Buffer.alloc(0); }
    }
    fs.writeFileSync(before, bytes);
    let diff;
    try { diff = execFileSync('git', ['diff', '--no-index', '--no-ext-diff', '--unified=10', '--', before, current], {cwd: root, maxBuffer: 16 * 1024 * 1024}).toString(); }
    catch (error) { if (error.status !== 1) throw error; diff = error.stdout.toString(); }
    report += `\n## ${relative}\n\n` + (diff || '(unchanged)\n');
    hashes.push({path: relative, sha256: crypto.createHash('sha256').update(fs.readFileSync(current)).digest('hex')});
  }
  const reportPath = path.join(scratch, `backup-view-task-${label}-diff.md`);
  fs.writeFileSync(reportPath, report, {flag: 'wx'});
  fs.writeFileSync(path.join(scratch, `backup-view-task-${label}-hashes.json`), JSON.stringify(hashes, null, 2) + '\n', {flag: 'wx'});
  console.log(reportPath);
} else {
  throw new Error('Use baseline, link or review');
}
