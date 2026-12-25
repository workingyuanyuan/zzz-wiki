// Speed for the checks on the built site (check-dist.mjs, prose-review.mjs). Copy this file
// unchanged between sites.
//
// - runPool: runs one function over many pages in worker threads (defaultThreads), each taking the
//   next page when it is done with one. jsdom parses one page at a time per thread, so threads are
//   what make the checks fast.
// - PageCache: keeps each page's result under a hash of everything it was computed from (the
//   page's files, the code that computes it, the records it reads). A page whose hash is
//   unchanged is not parsed again. The cache lives in node_modules/.cache/check-dist/. The deploy
//   keeps it from one run to the next within an ISO week (.github/workflows/deploy.yml), so the
//   first deploy of each week checks every page. CHECK_CACHE=0 turns it off.
// - codeHash: the hash of the code behind a cached result: only what the named functions run, so
//   a change to another script, to a comment or to the notes of llms.txt keeps the results.
// - The key of a page leaves its sidebar out (scripts/check-parts.mjs), so what a check reads of the
//   sidebar goes through sidebarText, readTo and sidebarUnread.
// - CHECK_THREADS and CHECK_PER_WORKER set the number of threads and how many pages a thread
//   takes before a new one replaces it (default: defaultThreads, 400).

import { Worker, isMainThread, parentPort, workerData } from 'node:worker_threads';
import { availableParallelism, freemem } from 'node:os';
import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync, mkdirSync, existsSync, readdirSync, realpathSync, renameSync } from 'node:fs';
import { join, dirname, relative } from 'node:path';
import { createRequire } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';

/** Hash of strings or JSON values, each part delimited. */
export function hash(...parts) {
	const h = createHash('sha1');
	for (const p of parts) h.update(typeof p === 'string' || p instanceof Uint8Array ? p : String(JSON.stringify(p))).update('\0');
	return h.digest('hex');
}

/** Hash of files: every file named, every file directly inside a folder named (sorted), missing ones as empty. */
export function filesHash(root, paths) {
	const h = createHash('sha1');
	for (const rel of paths) {
		const path = join(root, rel);
		if (!existsSync(path)) {
			h.update(`${rel}\0-\0`);
			continue;
		}
		const files = rel.endsWith('/')
			? readdirSync(path, { withFileTypes: true })
					.filter((e) => e.isFile())
					.map((e) => join(rel, e.name))
					.sort()
			: [rel];
		for (const file of files) h.update(file).update('\0').update(readFileSync(join(root, file))).update('\0');
	}
	return h.digest('hex');
}

const squash = (text) => text.replace(/\s+/g, ' ');

/** The text of a sidebar as pageParts gives it, whitespace collapsed; scripts, styles and icons have none. */
export function sidebarText(JSDOM, sidebar) {
	const nav = JSDOM.fragment(sidebar);
	for (const el of nav.querySelectorAll('script, style, template, svg')) el.remove();
	return squash(nav.textContent);
}

/**
 * How far into a page's whole text, navigation included, one must read to have met every one of
 * `texts`, whitespace collapsed: `to` characters and the length of the sidebar's text, or null when
 * one of them does not come after the sidebar; `own`, a hash of the sidebar's text as the page has
 * it. `doc` has lost its scripts, styles, templates and icons. `split`: whether pageParts found
 * the sidebar; without it the whole text counts as after it.
 */
export function readTo(doc, texts, split) {
	const nav = split && doc.querySelector('nav.sidebar');
	let before = '';
	let own = '';
	let after = doc.body.textContent;
	if (nav) {
		const mark = '\u0000';
		own = nav.textContent;
		const marks = [doc.createTextNode(mark), doc.createTextNode(mark)];
		nav.before(marks[0]);
		nav.after(marks[1]);
		[before, , after] = doc.body.textContent.split(mark);
		for (const m of marks) m.remove();
	}
	const rest = squash(after);
	const ends = texts.map((text) => [rest.indexOf(squash(text).trim()), squash(text).trim().length]);
	return { to: ends.some(([at]) => at < 0) ? null : squash(before).length + Math.max(...ends.map(([at, n]) => at + n)), own: hash(squash(own)) };
}

/**
 * Whether the article Readability kept cannot depend on the sidebar: Readability takes elements
 * with a class such as "sidebar" out before it scores anything, and puts them back only when what
 * is left is too short, which clears the flag. `reader` has parsed the page `doc` was cloned from.
 */
export function sidebarUnread(reader, doc) {
	const nav = doc.querySelector('nav.sidebar');
	const name = `${nav?.className} ${nav?.id}`;
	const { unlikelyCandidates, okMaybeItsACandidate } = reader.REGEXPS;
	return Boolean(nav) && reader._flagIsActive(reader.FLAG_STRIP_UNLIKELYS) && unlikelyCandidates.test(name) && !okMaybeItsACandidate.test(name);
}

/**
 * Threads when CHECK_THREADS is not set: half the machine's logical cores (all of them up to 4, as
 * on a CI runner), and no more than fit in the memory that is free now at 1 GB each. jsdom is bound
 * by memory more than by cores: on 8 cores with 16 logical ones, 8 threads took as long as 16 for
 * reverse1999-wiki's 11,856 pages, with 6 GB instead of 12, and left cores to whatever else runs.
 */
export function defaultThreads(cores = availableParallelism(), free = freemem()) {
	return Math.max(1, Math.min(cores, Math.max(4, Math.ceil(cores / 2)), Math.floor(free / 2 ** 30)));
}

/** Whether this thread is a worker of runPool for the given task name. */
export const poolTask = (name) => !isMainThread && workerData?.checkPool?.name === name;

/**
 * Main thread: runs `run(item)` for every item in worker threads started from `script` (the
 * calling module, which must call servePool when poolTask(name) is true) and returns the results
 * in the order of the items. Items and results must survive structured cloning. jsdom keeps about
 * 1 MB of every window until its thread ends, so a thread takes at most `perWorker` items and a
 * new one takes over from it.
 */
// The pools of one process share one number of threads, so two pools that run at once (pages
// and prose) do not start twice as many jsdom threads; a thread counts until it has exited.
const slots = { free: null, waiting: [] };
async function takeSlot() {
	slots.free ??= Number(process.env.CHECK_THREADS) || defaultThreads();
	if (slots.free > 0) slots.free--;
	else await new Promise((resolve) => slots.waiting.push(resolve));
}
function giveSlot() {
	const next = slots.waiting.shift();
	if (next) next();
	else slots.free++;
}

export async function runPool(script, name, items, { minPerThread = 4, perWorker = 400, threads: max } = {}) {
	if (!items.length) return [];
	const want = Number(process.env.CHECK_THREADS) || max || defaultThreads();
	const threads = Math.max(1, Math.min(want, Math.ceil(items.length / minPerThread)));
	const counter = new SharedArrayBuffer(4);
	const taken = new Int32Array(counter);
	const results = new Array(items.length);
	const filled = new Uint8Array(items.length);
	const worker = (t) =>
		new Promise((resolve, reject) => {
			const w = new Worker(script, {
				workerData: { checkPool: { name, items, counter, perWorker: Number(process.env.CHECK_PER_WORKER) || perWorker } },
				resourceLimits: { maxOldGenerationSizeMb: 4096 },
			});
			let done = false;
			w.on('message', ({ list, last }) => {
				for (const [i, r] of list) {
					results[i] = r;
					filled[i] = 1;
				}
				if (last) {
					done = true;
					w.terminate();
				}
			});
			w.once('error', reject);
			w.once('exit', (code) => (done ? resolve() : reject(new Error(`${name} worker ${t} stopped (exit code ${code}) before its last result`))));
		});
	await Promise.all(
		Array.from({ length: threads }, async (_, t) => {
			while (Atomics.load(taken, 0) < items.length) {
				await takeSlot();
				try {
					if (Atomics.load(taken, 0) < items.length) await worker(t);
				} finally {
					giveSlot();
				}
			}
		})
	);
	const missing = filled.indexOf(0);
	if (missing >= 0) throw new Error(`${name}: no result for item ${missing}`);
	return results;
}

/**
 * Worker thread: takes items until none is left or it has taken `perWorker`, runs
 * `run(item, index)` on each and sends the results to the main thread. The await between items
 * lets jsdom free closed windows.
 */
export async function servePool(run) {
	const { items, counter, perWorker } = workerData.checkPool;
	const next = new Int32Array(counter);
	const out = [];
	for (let n = 0; n < perWorker; n++) {
		const i = Atomics.add(next, 0, 1);
		if (i >= items.length) break;
		out.push([i, await run(items[i], i)]);
		if (out.length >= 32) parentPort.postMessage({ list: out.splice(0), last: false });
		await new Promise((resolve) => setImmediate(resolve));
	}
	parentPort.postMessage({ list: out, last: true });
}

/** Name and version of packages and of every package they need, as installed under `root`. */
function installed(root, names) {
	const found = new Map();
	const visit = (name, from) => {
		let dir = from;
		while (!existsSync(join(dir, 'node_modules', name, 'package.json'))) {
			if (dirname(dir) === dir) return found.set(name, '-');
			dir = dirname(dir);
		}
		const real = realpathSync(join(dir, 'node_modules', name));
		if (found.has(real)) return;
		const pkg = JSON.parse(readFileSync(join(real, 'package.json'), 'utf8'));
		found.set(real, `${pkg.name}@${pkg.version}`);
		for (const dep of Object.keys({ ...pkg.dependencies, ...pkg.optionalDependencies })) visit(dep, real);
	};
	for (const name of names) visit(name, root);
	return [...found.values()].sort();
}

/**
 * Hash of the code a cached result depends on: what the functions `names` of the module `entry`
 * (a path under `root`) run, bundled by Rolldown, which Astro brings, without unused exports and
 * comments; the packages that parse pages, with all they need; Node's version. The functions may
 * read no file that is not in the key of their results. Without Rolldown it hashes every script,
 * src/lib/ and the lockfile instead.
 */
export async function codeHash(root, entry, names) {
	const packages = installed(root, ['jsdom', '@mozilla/readability', 'turndown', 'yaml']);
	let code;
	try {
		const astro = createRequire(realpathSync(join(root, 'node_modules/astro/package.json')));
		const { rolldown } = await import(pathToFileURL(astro.resolve('rolldown')).href);
		const start = `\0entry`;
		const bundle = await rolldown({
			input: start,
			cwd: root,
			platform: 'node',
			external: (id) => id !== start && !/^(\.|\/|[A-Za-z]:)/.test(id),
			plugins: [{ name: 'entry', resolveId: (id) => (id === start ? id : null), load: (id) => (id === start ? `export { ${names.join(', ')} } from ${JSON.stringify(join(root, entry))};` : null) }],
			logLevel: 'silent',
		});
		const { output } = await bundle.generate({ format: 'esm', minify: { compress: false, mangle: false, codegen: { removeWhitespace: true } }, codeSplitting: false });
		await bundle.close();
		code = output.map((o) => o.code ?? '').join('\0');
	} catch (error) {
		console.warn(`note: ${relative(root, join(root, entry))} could not be bundled (${String(error.message).split('\n')[0]}); its results are kept under a hash of every script`);
		code = filesHash(root, ['scripts/', 'src/lib/', 'pnpm-lock.yaml']);
	}
	return hash(code, packages, process.version, process.env.SITE_URL ?? '');
}

/** Results by key, kept between runs in node_modules/.cache/<name>.json under the site's root. */
export class PageCache {
	constructor(root, name) {
		this.file = join(root, 'node_modules', '.cache', 'check-dist', `${name}.json`);
		this.on = process.env.CHECK_CACHE !== '0';
		this.old = new Map();
		this.now = new Map();
		if (this.on && existsSync(this.file)) {
			try {
				this.old = new Map(Object.entries(JSON.parse(readFileSync(this.file, 'utf8'))));
			} catch {
				this.old = new Map();
			}
		}
	}
	has(key) {
		return this.on && this.old.has(key);
	}
	get(key) {
		const value = this.old.get(key);
		this.now.set(key, value);
		return value;
	}
	set(key, value) {
		this.fresh = true;
		this.now.set(key, value);
	}
	/** Writes the results of this run only, so entries for pages that changed do not pile up. */
	save() {
		// Nothing new and nothing dropped: the file on disk is what would be written.
		if (!this.on || (!this.fresh && this.now.size === this.old.size)) return;
		mkdirSync(dirname(this.file), { recursive: true });
		const tmp = `${this.file}.${process.pid}.tmp`;
		writeFileSync(tmp, JSON.stringify(Object.fromEntries(this.now)));
		renameSync(tmp, this.file);
	}
}

/** The site's root folder, from a module in its scripts/ folder. */
export const siteRoot = (moduleUrl) => fileURLToPath(new URL('../', moduleUrl));
