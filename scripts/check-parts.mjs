// A built page's HTML without what every page repeats and one new page changes on all of them: the
// sidebar, and the hashed names of the CSS and JS files. The page checks and the prose ledger keep
// their results under a hash of the rest, so a new page does not have every other page parsed again
// (scripts/check-pool.mjs). Copy this file unchanged between sites.

import { readFileSync } from 'node:fs';
import { hash, runPool, servePool, poolTask } from './check-pool.mjs';

// A tag with its attributes, quoted values included (a value may hold a `>`).
const TAG = /<(\/?[a-zA-Z][\w-]*)(?:\s+[^\s"'>=/]+(?:\s*=\s*(?:"[^"]*"|'[^']*'|[^\s"'>]+))?)*\s*\/?>/g;
const ASSET = /(<(?:link|script)\b[^>]*\s(?:href|src)="[^"]*\/_astro\/)[^"]*\.(?:css|js)"/g;
const SIDEBAR = '<nav class="sidebar';

/**
 * A built page in two parts: `rest`, a hash of its HTML without the sidebar and without the names
 * of its CSS and JS files, and `sidebar`, the sidebar's HTML without attributes, which is the same
 * string on every page with the same entries (the empty string when the page has no sidebar, or
 * not exactly one: `rest` then covers the whole page). For a file that is not HTML, `rest` is the
 * hash of its bytes.
 */
function splitPage(path) {
	if (!path.endsWith('.html')) return { rest: hash(readFileSync(path)), sidebar: '' };
	const html = readFileSync(path, 'utf8');
	const from = html.indexOf(SIDEBAR);
	const to = from < 0 ? -1 : html.indexOf('</nav>', from);
	const inner = to < 0 ? '' : html.slice(from, to);
	const one = inner && inner.indexOf('<nav', 1) < 0 && html.indexOf(SIDEBAR, to) < 0;
	const strip = (text) => text.replace(ASSET, '$1"');
	if (!one) return { rest: hash(strip(html)), sidebar: '' };
	return { rest: hash(strip(html.slice(0, from)), strip(html.slice(to))), sidebar: `${inner.replace(TAG, '<$1>')}</nav>` };
}

/** The parts of the files read so far, by path: the checks and the prose ledger share them. */
const partsOf = new Map();
export function pageParts(path) {
	if (!partsOf.has(path)) partsOf.set(path, splitPage(path));
	return partsOf.get(path);
}

/** Reads the parts of many files in threads, for pageParts to give. */
export async function readParts(paths) {
	const chunks = [];
	const todo = paths.filter((path) => !partsOf.has(path));
	for (let i = 0; i < todo.length; i += 200) chunks.push(todo.slice(i, i + 200));
	const results = await runPool(new URL(import.meta.url), 'page-parts', chunks, { minPerThread: 2 });
	const same = new Map();
	results.forEach(({ rests, which, sidebars }, n) => {
		const shared = sidebars.map((s) => same.get(s) ?? (same.set(s, s), s));
		chunks[n].forEach((path, i) => partsOf.set(path, { rest: rests[i], sidebar: shared[which[i]] }));
	});
}

/** What a thread of readParts answers for its paths: each sidebar once. */
function splitPages(paths) {
	const sidebars = new Map();
	const parts = paths.map(splitPage);
	for (const { sidebar } of parts) if (!sidebars.has(sidebar)) sidebars.set(sidebar, sidebars.size);
	return { rests: parts.map((p) => p.rest), which: parts.map((p) => sidebars.get(p.sidebar)), sidebars: [...sidebars.keys()] };
}

if (poolTask('page-parts')) await servePool(splitPages);
