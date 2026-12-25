// Reads page frontmatter straight from disk, for scripts that run outside Astro
// (scripts/check-dist.mjs, the sitemap options).

import { readdirSync, readFileSync } from 'node:fs';
import { join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';
import { isDeepStrictEqual } from 'node:util';
import { parse } from 'yaml';

const DOCS_DIR = fileURLToPath(new URL('../content/docs/', import.meta.url));

function walk(dir) {
	return readdirSync(dir, { withFileTypes: true }).flatMap((e) =>
		e.isDirectory() ? walk(join(dir, e.name)) : e.name.endsWith('.md') ? [join(dir, e.name)] : []
	);
}

/** The Markdown file of every page. */
export const pageFiles = () => walk(DOCS_DIR);

const FRONTMATTER = /^---\n([\s\S]*?)\n---\n?/;
/** The Markdown of a page's file below its frontmatter. */
export const bodyOf = (text) => text.replace(FRONTMATTER, '');

/**
 * Every page as `{ id, data, body, file }`, with ids matching the content collection ids. `cache`
 * (has, get, set by key; scripts/check-pool.mjs) keeps parsed frontmatter between runs, keyed by
 * `key(file)`, which must change with the file's text; then a kept page's file is read only when its
 * `body` is asked for. A value JSON cannot carry is parsed every time.
 */
export function readPages({ cache, key } = {}) {
	const frontmatter = (file) => {
		const k = cache && 'frontmatter ' + key(file);
		if (cache?.has(k)) return cache.get(k);
		const match = FRONTMATTER.exec(readFileSync(file, 'utf8'));
		const data = match ? parse(match[1]) : {};
		if (cache && isDeepStrictEqual(JSON.parse(JSON.stringify(data)), data)) cache.set(k, data);
		return data;
	};
	return pageFiles()
		.map((file) => {
			const rel = relative(DOCS_DIR, file).replace(/\\/g, '/').replace(/\.md$/, '');
			const id = rel === 'index' ? 'index' : rel.replace(/\/index$/, '');
			return {
				id,
				file,
				data: frontmatter(file),
				get body() {
					return bodyOf(readFileSync(file, 'utf8'));
				},
			};
		})
		.filter((page) => !page.data.draft)
		.sort((a, b) => a.id.localeCompare(b.id));
}

/** Pages that a partial language does not have yet: `{ ja: [id, ...], ko: [...] }`, by content folder. */
export function readPending() {
	return JSON.parse(readFileSync(fileURLToPath(new URL('../../records/pending.json', import.meta.url)), 'utf8'));
}
