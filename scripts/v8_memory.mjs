// Run `_start` once under one V8 tier and hash every exported memory afterwards.
// Flags, linking and WASI setup are those of scripts/v8_time.mjs. With --dump DIR, each
// exported memory other than "memory" is also written to DIR/<export>.bin.gz.
//
// Usage: node --no-warnings --no-wasm-lazy-compilation <tier flag> scripts/v8_memory.mjs
//          --tier liftoff|turbofan --app APP.wasm --out OUT.json [--lib NAME=PATH ...]
//          [--stdout FILE] [--dump DIR]
import { WASI } from 'node:wasi';
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import zlib from 'node:zlib';

const TIER_FLAGS = { liftoff: '--liftoff-only', turbofan: '--no-liftoff' };

function parse(argv) {
  const a = { lib: [], stdout: '/dev/null' };
  for (let i = 0; i < argv.length; i += 2) {
    const key = argv[i].replace(/^--/, '');
    if (key === 'lib') a.lib.push(argv[i + 1]);
    else a[key] = argv[i + 1];
  }
  return a;
}

const sha256 = (buf) => crypto.createHash('sha256').update(buf).digest('hex');

function main() {
  const a = parse(process.argv.slice(2));
  if (!TIER_FLAGS[a.tier] || !process.execArgv.includes(TIER_FLAGS[a.tier])) {
    throw new Error(`tier ${a.tier} needs node flag ${TIER_FLAGS[a.tier]}; got ${process.execArgv.join(' ')}`);
  }
  if (!process.execArgv.includes('--no-wasm-lazy-compilation')) throw new Error('needs --no-wasm-lazy-compilation');
  if (fs.existsSync(a.out)) throw new Error(`${a.out} exists; results are never overwritten`);

  const fd = fs.openSync(a.stdout, 'w');
  const devnull = fs.openSync('/dev/null', 'w');
  const opts = (name) => ({ version: 'preview1', args: [name], env: { TO_CONSOLE: 'true' },
    returnOnExit: true, stdout: fd, stderr: devnull });
  const imports = {};
  const libInfo = [];
  for (const spec of a.lib) {
    const [name, p] = spec.split(/=(.*)/s);
    const bytes = fs.readFileSync(p);
    const wasi = new WASI(opts(name));
    const inst = new WebAssembly.Instance(new WebAssembly.Module(bytes), { wasi_snapshot_preview1: wasi.wasiImport });
    wasi.initialize(inst);
    imports[name] = inst.exports;
    libInfo.push({ name, path: p, sha256: sha256(bytes) });
  }
  const appBytes = fs.readFileSync(a.app);
  // The program copies argv into its own memory, so every module gets the same argv[0].
  const wasi = new WASI(opts('app.wasm'));
  imports.wasi_snapshot_preview1 = wasi.wasiImport;
  const inst = new WebAssembly.Instance(new WebAssembly.Module(appBytes), imports);
  let code = 0;
  let error = null;
  try {
    code = wasi.start(inst);
  } catch (e) {
    error = String(e).slice(0, 500);
  }
  fs.closeSync(fd);
  fs.closeSync(devnull);

  const memories = {};
  for (const [name, item] of Object.entries(inst.exports)) {
    if (!(item instanceof WebAssembly.Memory)) continue;
    const data = Buffer.from(item.buffer);
    memories[name] = { bytes: data.length, sha256: sha256(data) };
    if (a.dump && name !== 'memory') {
      fs.mkdirSync(a.dump, { recursive: true });
      fs.writeFileSync(path.join(a.dump, `${name}.bin.gz`), zlib.gzipSync(data), { flag: 'wx' });
    }
  }
  const out = {
    tool: 'v8_memory.mjs', node: process.version, v8: process.versions.v8, exec_argv: process.execArgv,
    tier: a.tier, app: a.app, app_sha256: sha256(appBytes), libs: libInfo,
    exit_codes: [code], errors: error ? [error] : [], memories, finished_at: new Date().toISOString(),
  };
  fs.mkdirSync(path.dirname(path.resolve(a.out)), { recursive: true });
  fs.writeFileSync(a.out, JSON.stringify(out, null, 1) + '\n', { flag: 'wx' });
  process.exitCode = error || code !== 0 ? 1 : 0;
}

main();
