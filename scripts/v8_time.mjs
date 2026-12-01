// Time `_start` of a WASI module under one V8 tier in Node, in process.
//
// The tier comes from node's own flags: --liftoff-only (baseline) or --no-liftoff
// (optimizing), always with --no-wasm-lazy-compilation so that every function is
// compiled inside `new WebAssembly.Module`, before any timing, and --expose-gc so
// that a collection runs before each timed call. Each run builds fresh WASI
// objects and instances: libraries first (one WASI object each, bound to the
// library's own memory), then the application. Only `wasi.start` is timed.
//
// Usage: node --no-warnings --expose-gc --no-wasm-lazy-compilation <tier flag> scripts/v8_time.mjs
//          --tier liftoff|turbofan --app APP.wasm --out OUT.json [--lib NAME=PATH ...]
//          [--warmup W] [--runs N] [--stdout FILE]
import { WASI } from 'node:wasi';
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';

const TIER_FLAGS = { liftoff: '--liftoff-only', turbofan: '--no-liftoff' };

function parse(argv) {
  const a = { lib: [], warmup: 1, runs: 5, stdout: '/dev/null' };
  for (let i = 0; i < argv.length; i += 2) {
    const key = argv[i].replace(/^--/, '');
    const val = argv[i + 1];
    if (key === 'lib') a.lib.push(val);
    else if (key === 'warmup' || key === 'runs') a[key] = Number(val);
    else a[key] = val;
  }
  return a;
}

const sha256 = (p) => crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex');

function compile(p) {
  const bytes = fs.readFileSync(p);
  const t0 = process.hrtime.bigint();
  const module = new WebAssembly.Module(bytes);
  return { module, ns: Number(process.hrtime.bigint() - t0) };
}

function oneRun(libs, app, argv0, stdoutPath) {
  const fd = fs.openSync(stdoutPath, 'w');
  const devnull = fs.openSync('/dev/null', 'w');
  const opts = (name) => ({ version: 'preview1', args: [name], env: { TO_CONSOLE: 'true' },
    returnOnExit: true, stdout: fd, stderr: devnull });
  const imports = {};
  for (const { name, module } of libs) {
    const wasi = new WASI(opts(name));
    const inst = new WebAssembly.Instance(module, { wasi_snapshot_preview1: wasi.wasiImport });
    wasi.initialize(inst);
    imports[name] = inst.exports;
  }
  const wasi = new WASI(opts(argv0));
  imports.wasi_snapshot_preview1 = wasi.wasiImport;
  const inst = new WebAssembly.Instance(app, imports);
  globalThis.gc();
  let code = 0;
  let error = null;
  const t0 = process.hrtime.bigint();
  try {
    code = wasi.start(inst);
  } catch (e) {
    error = String(e).slice(0, 500);
  }
  const ns = Number(process.hrtime.bigint() - t0);
  fs.closeSync(fd);
  fs.closeSync(devnull);
  return { ns, code, error };
}

function main() {
  const a = parse(process.argv.slice(2));
  if (!TIER_FLAGS[a.tier] || !process.execArgv.includes(TIER_FLAGS[a.tier])) {
    throw new Error(`tier ${a.tier} needs node flag ${TIER_FLAGS[a.tier]}; got ${process.execArgv.join(' ')}`);
  }
  if (!process.execArgv.includes('--no-wasm-lazy-compilation') || typeof globalThis.gc !== 'function') {
    throw new Error('needs --no-wasm-lazy-compilation and --expose-gc');
  }
  if (fs.existsSync(a.out)) throw new Error(`${a.out} exists; results are never overwritten`);

  const libs = [];
  const libInfo = [];
  for (const spec of a.lib) {
    const [name, p] = spec.split(/=(.*)/s);
    const { module, ns } = compile(p);
    libs.push({ name, module });
    libInfo.push({ name, path: p, sha256: sha256(p), compile_ns: ns });
  }
  const { module: app, ns: appCompileNs } = compile(a.app);
  const argv0 = path.basename(a.app);
  const records = [];
  for (let i = 0; i < a.warmup + a.runs; i++) {
    const r = oneRun(libs, app, argv0, a.stdout);
    records.push({ ...r, warmup: i < a.warmup });
    if (r.error) break;
  }
  const out = {
    timer: 'v8_time.mjs', node: process.version, v8: process.versions.v8, exec_argv: process.execArgv,
    tier: a.tier, app: a.app, app_sha256: sha256(a.app), libs: libInfo, app_compile_ns: appCompileNs,
    warmup: a.warmup, runs: a.runs,
    run_ns: records.filter((r) => !r.warmup).map((r) => r.ns),
    warmup_ns: records.filter((r) => r.warmup).map((r) => r.ns),
    exit_codes: [...new Set(records.map((r) => r.code))].sort(),
    errors: records.filter((r) => r.error).map((r) => r.error),
    finished_at: new Date().toISOString(),
  };
  fs.mkdirSync(path.dirname(path.resolve(a.out)), { recursive: true });
  fs.writeFileSync(a.out, JSON.stringify(out, null, 1) + '\n', { flag: 'wx' });
  process.exitCode = out.errors.length ? 1 : 0;
}

main();
