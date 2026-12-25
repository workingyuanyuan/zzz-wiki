// Acceptance checks on the built site in dist/. Run with `pnpm check` after `pnpm build`.
// Fails (exit 1) when an agent would get a worse page than a human does.
//
//  1. Pairing: every HTML page has a Markdown twin, an alternate link, a visible
//     link to the twin, and entries in llms.txt and index.json.
//  2. Clean Markdown: no JSX, no MDX imports, no `:::` directives.
//  3. First 5,000 characters: the answer, scope and caveat appear within the first
//     5,000 characters of the Markdown twin and of the text extracted from the HTML.
//  4. Equivalence: headings and code blocks extracted from the HTML match the twin, and so do
//     the headings a readability-style extractor keeps.
//  5. No decoration leak: marks the skin draws with CSS must not appear in the
//     text extracted from the HTML.
//     Home page: it links every page, or an index page that links it.
//  6. Language parity: every language has the same pages, dates, sources, names, code
//     blocks and link targets. Japanese and Korean are partial: a page they lack must be
//     listed in records/pending.json, a listed page must not exist, links to listed pages
//     are absent from that language, and Starlight's English fallback at such an address
//     is noindex and listed nowhere.
//  7. Bundles: each language's llms-full.txt and llms-small.txt carry every page's
//     answer and caveat; a hidden pointer to the Markdown twin survives extraction.
//  8. llms.txt: notes, bundles and other languages within the first 5,000 characters.
//  9. The 404 page links each language's home page and page list.
// 10. robots.txt names the sitemap and carries a Content-Signal line.
// 11. The header links the first page of each sidebar section (agents, gear, versions,
//     systems, community guides); the page notes link the Markdown twin, llms.txt and index.json; no text in <main>
//     is about the site or the page; the body does not open with a paragraph after the
//     answer line; every footnote links a listed source; under community/ every judgment names
//     its source (scripts/check-page-text.mjs).
// 12. Released only: agent pages and records hold only ids of records/released.json (outfits, agent
//     stories and stable channel additions of records/version-content.json included), and no output
//     or record names an unreleased agent or W-Engine (when the Enka cache is present).
// 13. Simplified game terms: no zh-cn page writes the conversion of a Traditional game term that the
//     game's zh-cn edition writes otherwise (频道 for 频段, 讯号 for 信号; scripts/to-zh-cn.py GAME_TERMS).
// 14. Prose ledger: every unit of the site's own prose has been read against
//     scripts/prose-rubric.md and is recorded in reviews/prose-ledger.json (scripts/prose-review.mjs).
// 15. Introductions as given: an agent page quotes the official site's introduction and line in its
//     language's edition word for word (records/agents.json, and cache/official when present).
// 16. Birthdays and official videos as posted: an agent page's birthday is the month and day of its
//     "Happy Birthday" posts, and its video links and titles are those its language's edition of the
//     official site's posts embeds and gives (records/agents.json, and cache/official when present).
// 17. Agent Records as given: an agent page quotes the official site's Agent Record post in its
//     language's edition word for word (records/agents.json, and cache/official when present).
// 18. HoYoWiki facts as recorded: an agent page's skill, skill multiplier, level-up material, Mindscape Cinema and promotion material tables,
//     and the enemy list, hold the names of records/hoyowiki.json in their language's edition, and
//     nothing else under those headings. Launch sets and stages match records/launch-discs.json
//     on both the Drive Disc list and the 1.0 page.
// Being found: title, description, canonical, hreflang and sitemap (scripts/check-found.mjs).
// Heading levels: h2, h3 and h4 get smaller in that order at every width (scripts/check-headings.mjs).
//
// Speed (scripts/check-pool.mjs): the checks that parse a page's HTML (1-5, 11, and the page side of
// 15-18) are in scripts/check-page.mjs. They run in worker threads, and their result is kept under a
// hash of the page's files, its records and the code they run, so an unchanged page is not parsed
// again. The checks here compare a page with the rest of the site (llms.txt, index.json, bundles,
// other languages, the sidebar, what the home page reaches) or the records with cache/official, and
// run on every page every time.

import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';
import { SITE, LOCALES, LLMS_NOTES, localeOf, bareId, idInLocale, htmlPath, mdPath, llmsPath } from '../src/lib/site.mjs';
import { bundlePath } from '../src/lib/llms.mjs';
import { readPages, readPending, pageFiles } from '../src/lib/content-index.mjs';
import { checkFound } from './check-found.mjs';
import { checkHeadings } from './check-headings.mjs';
import { TASKS, HEAD_TEXT, REACH, COMMUNITY, DECORATION, LIMIT, KEY, fileOf, isHome, isCommunity, recordsOf, json, normalize, required } from './check-page.mjs';
import { checkProse, openUnits } from './prose-review.mjs';
import { rawUnits } from './prose-units.mjs';
import { runPool, servePool, poolTask, PageCache, hash, filesHash, codeHash } from './check-pool.mjs';
import { pageParts, readParts } from './check-parts.mjs';

const ROOT = fileURLToPath(new URL('../', import.meta.url));
const DIST = fileURLToPath(new URL('../dist/', import.meta.url));
// The top-level sidebar groups, in order, by the id of their first page (astro.config.mjs).
const SECTIONS = ['agents', 'w-engines', 'versions', 'systems/signal-search', ...(existsSync(new URL('../src/content/docs/community/index.md', import.meta.url)) ? ['community'] : [])];

const read = (path) => readFileSync(join(DIST, path), 'utf8');
const recordHashes = new Map();
/** Hash of the records the page side of checks 15-18 reads for a page, computed once per set of files. */
const recordHash = (id) => {
	const paths = recordsOf(id);
	const name = paths.join(' ');
	if (!recordHashes.has(name)) recordHashes.set(name, filesHash(ROOT, paths));
	return recordHashes.get(name);
};

/** Edition key -> the official site's language code in cache/official file names. */
const EDITION = { en: 'en-us', 'zh-tw': 'zh-tw', 'zh-cn': 'zh-cn', ja: 'ja-jp', ko: 'ko-kr' };
/** Page id of an agent's page in a language. */
const agentPage = (a, locale) => (locale.dir ? `${locale.dir}/` : '') + `agents/${a.slug}`;

if (poolTask('check-dist')) {
	await servePool((item) => TASKS[item.task](item, rawUnits));
} else {
	await main();
}

async function main() {
	const failures = [];
	const fail = (page, message) => failures.push(`${page}: ${message}`);

	if (!existsSync(DIST)) {
		console.error('dist/ not found. Run `pnpm build` first.');
		process.exit(1);
	}

	function htmlFiles(dir) {
		return readdirSync(dir, { withFileTypes: true }).flatMap((e) =>
			e.isDirectory()
				? e.name.startsWith('_') || e.name === 'pagefind'
					? []
					: htmlFiles(join(dir, e.name))
				: e.name.endsWith('.html')
					? [relative(DIST, join(dir, e.name)).replace(/\\/g, '/')]
					: []
		);
	}
	const files = htmlFiles(DIST);
	const PAGE = 'scripts/check-page.mjs';
	// Every page's three files: HTML, twin, source.
	const twinOf = (file) => (file === 'index.html' ? 'index.md' : file.replace(/\/index\.html$/, '.md'));
	const reading = readParts([...files.flatMap((file) => [join(DIST, file), join(DIST, twinOf(file))]).filter((path) => path.endsWith('.html') || existsSync(path)), ...pageFiles()]);
	// The threads start once this one pauses; the kept results are read while they work.
	await new Promise((resolve) => setImmediate(resolve));
	const cache = new PageCache(ROOT, 'check-dist');
	const [readCode, pageCode, markdownCode, communityCode, open] = await Promise.all([
		codeHash(ROOT, 'src/lib/content-index.mjs', ['readPages']),
		codeHash(ROOT, PAGE, ['checkPageHtml', 'checkRecordsOnly', 'checkFallback', 'checkNotFound', 'readSidebar']),
		codeHash(ROOT, PAGE, ['readMarkdown']),
		codeHash(ROOT, PAGE, ['checkCommunityPage']),
		// 14. The prose ledger reads every page too: where both need a page, it is parsed once.
		openUnits(DIST, reading),
		reading,
	]);
	const pages = readPages({ cache, key: (file) => hash(readCode, pageParts(file).rest) });
	const byId = new Map(pages.map((p) => [p.id, p]));
	const ids = new Set(byId.keys());
	const english = pages.filter((p) => localeOf(p.id) === LOCALES[0]);

	// Partial languages. records/pending.json lists, per content folder, the English pages that
	// language does not have yet. Every other English page must exist in every language.
	const pendingRaw = readPending();
	/** Locale -> set of bare page ids that language lacks. */
	const pending = new Map(LOCALES.map((l) => [l, new Set()]));
	for (const [dir, list] of Object.entries(pendingRaw)) {
		const locale = LOCALES.find((l) => l.dir && l.dir === dir);
		if (!locale) {
			fail('records/pending.json', `"${dir}" is not a language folder of the site`);
			continue;
		}
		for (const bare of list) {
			if (!ids.has(bare)) fail('records/pending.json', `${dir}: ${bare} is not an English page`);
			if (ids.has(idInLocale(bare, locale))) fail('records/pending.json', `${dir}: ${bare} is listed as pending, but ${idInLocale(bare, locale)} exists`);
			pending.get(locale).add(bare);
		}
	}
	const isPending = (bare, locale) => pending.get(locale).has(bare);
	for (const { id } of english) {
		for (const locale of LOCALES.slice(1)) {
			const otherId = idInLocale(id, locale);
			if (!ids.has(otherId) && !isPending(id, locale)) fail(otherId, `missing: no ${locale.label} version of ${id}, and records/pending.json does not list it`);
		}
	}
	for (const { id } of pages) {
		if (!ids.has(bareId(id))) fail(id, `no English page ${bareId(id)}`);
	}

	/** Whether an internal link names a file (an image) rather than a page. */
	const isFile = (path) => /\.[a-z0-9]+$/i.test(path);
	/** Page id named by an internal link path: `/ja/operators/` -> `ja/operators`, `/` -> `index`. */
	function idFromLink(path) {
		const trimmed = path.replace(/^\/+|\/+$/g, '');
		return trimmed === '' ? 'index' : trimmed;
	}

	/** Each language's llms.txt, by locale. */
	const llmsTxt = new Map(LOCALES.map((l) => [l, read(llmsPath(l).slice(1))]));
	const indexJson = JSON.parse(read('index.json'));
	const listedTwins = new Set(indexJson.pages.map((p) => p.markdown));
	/**
	 * Whether a bundle, whitespace collapsed, holds a text (whitespace collapsed). The bundle is read
	 * once. A text found in the bundle as written is found in it collapsed too, since the text has
	 * no runs of whitespace and neither starts nor ends with any; the bundle is collapsed only for a
	 * text it does not hold as written. Each search starts where the last one matched, as the
	 * bundle lists the pages in about the order they are checked; then it searches from the start.
	 */
	const bundles = new Map();
	const inBundle = (locale, set, text) => {
		const path = bundlePath(locale, set);
		if (!bundles.has(path)) bundles.set(path, { raw: read(path.slice(1)), collapsed: null, at: 0 });
		const b = bundles.get(path);
		let i = b.raw.indexOf(text, b.at);
		if (i < 0) i = b.raw.indexOf(text);
		if (i >= 0) {
			b.at = i;
			return true;
		}
		b.collapsed ??= normalize(b.raw);
		return b.collapsed.includes(text);
	};
	/** Markdown twins, each read once. */
	const twins = new Map();
	const readTwin = (id) => {
		if (!twins.has(id)) twins.set(id, read(mdPath(id).slice(1)));
		return twins.get(id);
	};

	// Every HTML file in dist must belong to a known page (or be the 404 page).
	const expectedHtml = new Set(pages.map((p) => fileOf(p.id)));
	/** Starlight's English fallbacks at the addresses of pending pages: file -> locale page id. */
	const fallbackHtml = new Map(
		[...pending].flatMap(([locale, set]) => [...set].map((bare) => [fileOf(idInLocale(bare, locale)), idInLocale(bare, locale)]))
	);
	/** Work for the threads: each item with the key of its cached result. */
	const work = [];
	for (const file of files) {
		if (file === '404.html' || expectedHtml.has(file)) continue;
		if (!fallbackHtml.has(file)) {
			fail(file, 'HTML page without a content entry');
			continue;
		}
		work.push({ item: { task: 'fallback', file }, key: hash(pageCode, 'fallback', file, readFileSync(join(DIST, file))) });
	}
	// No output for agents names a fallback address or a twin of one.
	const fallbackUrls = [...fallbackHtml.values()].flatMap((id) => [SITE + htmlPath(id), SITE + mdPath(id)]);
	const outputs = [
		['index.json', read('index.json')],
		...LOCALES.flatMap((l) => [llmsPath(l), bundlePath(l, 'full'), bundlePath(l, 'small')].map((path) => [path, read(path.slice(1))])),
	];
	for (const [name, text] of outputs) {
		for (const url of fallbackUrls) if (text.includes(url + ')') || text.includes(url + '>') || text.includes(url + '"') || text.includes(url + '\n')) fail(name, `names ${url}, a page its language does not have`);
	}
	for (const id of fallbackHtml.values()) {
		if (existsSync(join(DIST, mdPath(id).slice(1)))) fail(mdPath(id), 'Markdown twin of a page its language does not have');
	}

	// The pages whose HTML checks 15-18 read: every agent's page in every language, and, when
	// records/hoyowiki.json is there, the enemy list and the promotion and skill material pages that exist.
	const agents = json('records/agents.json');
	const hwFile = join(ROOT, 'records/hoyowiki.json');
	const hw = existsSync(hwFile) ? json('records/hoyowiki.json') : null;
	const recordPages = new Set(agents.flatMap((a) => LOCALES.map((locale) => agentPage(a, locale))));
	for (const locale of LOCALES) {
		for (const bare of ['drive-discs', 'versions/1-0']) recordPages.add(idInLocale(bare, locale));
		for (const bare of ['enemies', 'materials', 'skill-materials']) {
			const id = (locale.dir ? `${locale.dir}/` : '') + bare;
			if (hw && existsSync(join(DIST, fileOf(id)))) recordPages.add(id);
		}
	}

	// Per page: the checks against the rest of the site here, every time; the checks that parse
	// the page's HTML in the threads, unless the cache holds their result.
	/** Page id -> problems found here, in page order; the threads' problems follow each page's. */
	const own = new Map();
	const parts = new Map();
	const present = pages.filter(({ id }) => {
		if (!existsSync(join(DIST, fileOf(id)))) {
			fail(id, `missing HTML page ${fileOf(id)}`);
			return false;
		}
		if (!existsSync(join(DIST, mdPath(id).slice(1)))) {
			fail(id, `missing Markdown twin ${mdPath(id).slice(1)}`);
			return false;
		}
		parts.set(id, pageParts(join(DIST, fileOf(id))));
		return true;
	});
	const cached = async (list) => {
		const todo = list.filter((w) => !cache.has(w.key));
		const results = await runPool(new URL(import.meta.url), 'check-dist', todo.map((w) => w.item));
		const fresh = new Map(todo.map((w, n) => [w, results[n]]));
		for (const [w, r] of fresh) cache.set(w.key, r);
		return list.map((w) => (fresh.has(w) ? fresh.get(w) : cache.get(w.key)));
	};
	// The text of each sidebar. The key of a page's checks leaves its sidebar out but for what the
	// patterns of DECORATION find in it, ends included, where a match could reach into the page.
	const sidebarList = [...new Set([...parts.values()].map((p) => p.sidebar))].filter(Boolean);
	const sidebarTexts = await cached(sidebarList.map((sidebar) => ({ item: { task: 'sidebar', sidebar }, key: hash(pageCode, 'sidebar', sidebar) })));
	const sidebars = new Map(sidebarList.map((sidebar, n) => {
		const text = sidebarTexts[n];
		const marks = DECORATION.map(([, pattern]) => text.match(new RegExp(pattern.source, `${pattern.flags.replace('g', '')}g`)) ?? []);
		return [sidebar, { text, key: hash(marks, text.slice(0, 8), text.slice(-8)) }];
	}));
	sidebars.set('', { text: '', key: '' });
	// What the checks read of each page's Markdown (scripts/check-page.mjs, readMarkdown), a page without HTML included.
	const twinned = pages.filter(({ id }) => existsSync(join(DIST, mdPath(id).slice(1))));
	const twinHash = new Map(twinned.map(({ id }) => [id, pageParts(join(DIST, mdPath(id).slice(1))).rest]));
	const markdownTexts = await cached(twinned.map(({ id, data, file }) => ({ item: { task: 'markdown', id, data, file }, key: hash(markdownCode, 'markdown', id, required(data), pageParts(file).rest, twinHash.get(id)) })));
	const markdown = new Map(twinned.map(({ id }, n) => [id, markdownTexts[n]]));
	/** Link targets of a page, sorted, each once: pages without their language prefix, files as written. */
	const targetsOf = new Map();
	const linkTargetsOf = (id) => {
		if (!targetsOf.has(id)) targetsOf.set(id, [...new Set(markdown.get(id).links.map((path) => (isFile(path) ? path : bareId(idFromLink(path)))))].sort());
		return targetsOf.get(id);
	};
	/** What the languages of a page must share, as strings, computed once per page. */
	const asJson = (value) => JSON.stringify(value ?? null);
	const shared = new Map(pages.map(({ id, data }) => [id, {
		lastVerified: asJson(data.lastVerified),
		effectiveDate: asJson(data.effectiveDate),
		// The page title in one language is an alias in the other, so compare the whole set of names.
		names: data.aliases ? asJson([data.title, ...data.aliases].map(String).sort()) : null,
		sources: asJson(data.sources?.map((s) => s.url)),
	}]));
	for (const { id, data } of present) {
		const out = [];
		own.set(id, out);
		const failHere = (page, message) => out.push(`${page}: ${message}`);
		const text = markdown.get(id);

		// 1. Pairing, 7. Bundles
		if (!llmsTxt.get(localeOf(id)).includes(SITE + mdPath(id))) failHere(id, `Markdown twin not listed in ${llmsPath(localeOf(id))}`);
		if (!listedTwins.has(SITE + mdPath(id))) failHere(id, 'page not listed in index.json');
		for (const set of ['full', 'small']) {
			for (const t of [data.description, data.caveat]) {
				if (!inBundle(localeOf(id), set, normalize(String(t)))) failHere(id, `answer or caveat missing from ${bundlePath(localeOf(id), set)}`);
			}
		}

		// 2. Clean Markdown
		out.push(...text.unclean);

		// The answer under the title is one short sentence: LOCALES gives each language's limit
		// (English 110, Chinese 70, Japanese 70, Korean 90 characters).
		const maxAnswer = localeOf(id).maxDescription;
		// On a page about one thing (a character, a chapter), the answer line does not repeat the game's
		// name: the reader is on that game's wiki (root AGENTS.md, Content contract).
		{
			const loc = localeOf(id);
			const bare = loc.dir && id.startsWith(loc.dir + '/') ? id.slice(loc.dir.length + 1) : id;
			const home = byId.get(loc.dir || 'index')?.data;
			if (home && /^(agents|versions)\/./.test(bare)) {
				const names = [home.title, ...(home.aliases ?? [])].map((n) => String(n).replace(/\s*(wiki|위키)$/i, '')).filter((n) => n.length >= 3);
				const hit = names.find((n) => String(data.description).includes(n));
				if (hit) failHere(id, `the answer line repeats the game's name (${hit}); the page is about one thing of the game`);
			}
		}
		if (String(data.description).length > maxAnswer) failHere(id, `description is ${String(data.description).length} characters; the limit is ${maxAnswer}`);

		// 3. First 5,000 characters of the Markdown twin.
		out.push(...text.late);

		// 6. Language parity
		const mine = localeOf(id);
		// Links stay inside the page's language and never lead to a page that language lacks.
		for (const path of text.links.filter((path) => !isFile(path))) {
			if (localeOf(idFromLink(path)) !== mine) failHere(id, `link ${path} leaves the page's language`);
			else if (isPending(bareId(idFromLink(path)), mine)) failHere(id, `link ${path} leads to a page ${mine.label} does not have yet (records/pending.json)`);
			else if (!ids.has(idFromLink(path))) failHere(id, `link ${path} leads to no page`);
		}
		for (const other of LOCALES) {
			if (other === mine) continue;
			const otherId = idInLocale(id, other);
			if (!ids.has(otherId)) {
				// Reported once, above, for each English page a language lacks.
				continue;
			}
			const here = shared.get(id);
			const there = shared.get(otherId);
			if (here.lastVerified !== there.lastVerified) failHere(id, `lastVerified differs from ${otherId}`);
			if (here.effectiveDate !== there.effectiveDate) failHere(id, `effectiveDate differs from ${otherId}`);
			if ((here.names === null) !== (there.names === null)) failHere(id, `aliases present in only one of ${id} and ${otherId}`);
			else if (here.names !== there.names) failHere(id, `title and aliases do not name the same set as ${otherId}`);
			if (here.sources !== there.sources) failHere(id, `source URLs differ from ${otherId}`);
			// The twin of a page in another language; a missing one stops the run, as it did before.
			const otherText = markdown.get(otherId);
			if (text.code !== otherText.code) failHere(id, `code blocks differ from ${otherId}`);
			if (text.headings !== otherText.headings) failHere(id, `number of headings differs from ${otherId}`);
			// The same link targets, except links to pages that either language lacks.
			const lacking = (bare) => isPending(bare, mine) || isPending(bare, other);
			const targets = (pageId) => linkTargetsOf(pageId).filter((t) => !lacking(t));
			const a = targets(id);
			const b = targets(otherId);
			if (asJson(a) !== asJson(b)) {
				failHere(id, `link targets differ from ${otherId}: only here ${a.filter((t) => !b.includes(t)).join(' ') || '-'}; only there ${b.filter((t) => !a.includes(t)).join(' ') || '-'}`);
			}
		}

		const records = recordPages.has(id);
		const { rest, sidebar } = parts.get(id);
		work.push({
			item: { task: 'page', id, data, sections: SECTIONS, records, split: Boolean(sidebar) },
			key: hash(pageCode, 'page', id, data, SECTIONS, records, recordHash(id), rest, sidebars.get(sidebar).key, twinHash.get(id)),
			sidebar,
		});
		if (isCommunity(id)) {
			const sources = (data.sources || []).map((s) => s.url);
			work.push({ item: { task: 'community', id, sources }, key: hash(communityCode, 'community', id, sources, rest) });
		}
	}
	// Checks 15-18 on a page they read that has no page check above.
	const checked = new Set(present.map((p) => p.id));
	for (const id of recordPages) {
		if (checked.has(id)) continue;
		work.push({ item: { task: 'records', id }, key: hash(pageCode, 'records', id, pageParts(join(DIST, fileOf(id))).rest, recordHash(id)) });
	}
	work.push({ item: { task: 'notFound' }, key: hash(pageCode, 'notFound', readFileSync(join(DIST, '404.html'))) });

	// A page whose article an extractor may take the sidebar into is kept under its sidebar too:
	// its first key then holds that alone.
	const keyWith = (w) => hash(w.key, w.sidebar);
	const needsSidebar = (w) => Boolean(w.sidebar) && cache.has(w.key) && cache.get(w.key).sidebar === true;
	// The first time a sidebar is seen, the three shortest pages that carry it are checked with it:
	// there an extractor is most likely to take in what is around the article.
	const again = new Set();
	const carriers = new Map();
	for (const w of work) {
		if (!w.sidebar) continue;
		if (!carriers.has(w.sidebar)) carriers.set(w.sidebar, []);
		carriers.get(w.sidebar).push(w);
	}
	for (const [sidebar, list] of carriers) {
		const key = hash(pageCode, 'seen', sidebar);
		if (cache.has(key)) {
			cache.get(key);
			continue;
		}
		for (const w of list.sort((a, b) => markdown.get(a.item.id).length - markdown.get(b.item.id).length).slice(0, 3)) again.add(w);
		cache.set(key, true);
	}
	const keyOf = (w) => (needsSidebar(w) ? keyWith(w) : w.key);
	const todo = work.filter((w) => again.has(w) || !cache.has(keyOf(w)));
	for (const { item } of todo) if (item.task === 'page') item.prose = open.todo.get(htmlPath(item.id).slice(1))?.page;
	const results = await runPool(new URL(import.meta.url), 'check-dist', todo.map((w) => w.item));
	const fresh = new Map(todo.map((w, n) => [w, results[n]]));
	for (const [w, { units, own, ...result }] of fresh) {
		if (units) open.add(w.item.prose.path, units);
		if (w.item.task === 'page' && own !== hash(sidebars.get(w.sidebar).text)) throw new Error(`${w.item.id}: its sidebar's text is not what scripts/check-pool.mjs reads`);
		if (result.sidebar) {
			cache.set(w.key, { sidebar: true });
			cache.set(keyWith(w), result);
		} else cache.set(w.key, result);
		fresh.set(w, result);
	}
	/** Page id -> result of its checks, with its sidebar; of the checks of the community section. */
	const pageResults = new Map();
	const communityResults = new Map();
	const resultOf = new Map(work.map((w) => [w, fresh.get(w) ?? cache.get(keyOf(w))]));
	for (const [w, result] of resultOf) {
		if (w.item.task === 'page') pageResults.set(w.item.id, { ...result, sidebar: w.sidebar });
		else if (w.item.task === 'community') communityResults.set(w.item.id, result);
	}

	// What a page's own check leaves to this one.
	// 3. First 5,000 characters of the HTML: what is required comes `to` characters in and the
	// sidebar's text; where that is too far, or not known, the page itself is read.
	const far = work.filter((w) => w.item.task === 'page').filter(({ item: { id } }) => {
		const { to, sidebar } = pageResults.get(id);
		return to === null || to + sidebars.get(sidebar).text.length > LIMIT;
	});
	const farResults = await runPool(new URL(import.meta.url), 'check-dist', far.map(({ item: { id, data } }) => ({ task: 'headText', id, data })));
	const headTextOf = new Map(far.map(({ item }, n) => [item.id, farResults[n].failures]));

	// The home page reaches every page of its language in at most two steps: it links the
	// page itself, or an index page that links it, each within the first 5,000 characters
	// an extractor returns. A page that neither lists is one an agent cannot find.
	const linksOf = (list) => new Set(list.flatMap((id) => pageResults.get(id)?.links ?? []));
	const checkReach = (id) => {
		const mine = pages.filter((p) => p.id !== id && localeOf(p.id) === localeOf(id)).map((p) => p.id);
		const linked = linksOf([id]);
		const fromIndexes = linksOf(mine.filter((other) => linked.has(htmlPath(other))));
		return mine
			.map(htmlPath)
			.filter((path) => !linked.has(path) && !fromIndexes.has(path))
			.map((path) => `${id}: ${path} is linked neither from the home page nor from an index page it links, within the first ${LIMIT} extracted characters`);
	};
	const FINDERS = {
		[HEAD_TEXT.find]: (id) => headTextOf.get(id) ?? [],
		[REACH.find]: checkReach,
		[COMMUNITY.find]: (id) => communityResults.get(id).failures,
	};
	const heads = new Map();
	for (const [{ item }, result] of resultOf) {
		if (item.task === 'page') {
			failures.push(...own.get(item.id), ...result.failures.flatMap((f) => (typeof f === 'string' ? [f] : FINDERS[f.find](item.id))));
			heads.set(item.id, result.head);
		} else if (item.task !== 'community') failures.push(...result.failures);
	}

	// 8. llms.txt: what an agent must know before it answers, the bundles and the other
	// languages all come within the first 5,000 characters, ahead of the page list.
	for (const locale of LOCALES) {
		const name = llmsPath(locale);
		const head = llmsTxt.get(locale).slice(0, LIMIT);
		for (const note of LLMS_NOTES[locale.lang].notes) {
			if (!head.includes(note)) fail(name, `a note is not within the first ${LIMIT} characters`);
		}
		const links = [
			...['full', 'small'].map((set) => bundlePath(locale, set)),
			'/index.json',
			...LOCALES.filter((other) => other !== locale).map(llmsPath),
		];
		for (const link of links) {
			if (!head.includes(`${SITE}${link}`)) fail(name, `link to ${link} is not within the first ${LIMIT} characters`);
		}
		const listed = pages.filter((p) => localeOf(p.id) === locale);
		const beyond = listed.filter((p) => !head.includes(SITE + mdPath(p.id))).length;
		if (beyond) console.warn(`note: ${name} lists ${beyond} of ${listed.length} pages beyond its first ${LIMIT} characters`);
	}

	// 10. robots.txt names the sitemap and states how the content may be used.
	const robots = existsSync(join(DIST, 'robots.txt')) ? read('robots.txt') : '';
	if (!robots.includes(`Sitemap: ${SITE}/sitemap-index.xml`)) fail('robots.txt', 'missing or without the sitemap');
	if (!/^Content-Signal: /m.test(robots)) fail('robots.txt', 'no Content-Signal line');

	// 12. Released only (fail closed): every agent page and every agent or W-Engine record is an id of
	//     records/released.json. When cache/enka holds the store at the pinned commit (a local run;
	//     the deploy has no cache), no page text names an agent or W-Engine that released.json lacks.
	{
		const rec = (f) => json(`records/${f}`);
		const released = new Set(rec('released.json').entries.map((r) => `${r.kind}:${r.id}`));
		for (const a of agents) if (!released.has(`agent:${a.id}`)) fail('records/agents.json', `id ${a.id} is not released`);
		const weng = rec('w-engines.json');
		for (const w of Array.isArray(weng) ? weng : weng.entries) if (!released.has(`w-engine:${w.id}`)) fail('records/w-engines.json', `id ${w.id} is not released`);
		// What the version notices add (pipeline/build_version_content.py): every agent or W-Engine an
		// outfit, an agent story or a stable channel addition names is released.
		const content = rec('version-content.json');
		for (const v of content.versions) {
			for (const o of v.outfits) if (o.agent != null && !released.has(`agent:${o.agent}`)) fail('records/version-content.json', `${v.version}: outfit of agent ${o.agent}, which is not released`);
			for (const st of v.agent_stories) if (!released.has(`agent:${st.agent}`)) fail('records/version-content.json', `${v.version}: agent story of agent ${st.agent}, which is not released`);
			for (const st of v.stable) if (!released.has(`${st.kind}:${st.id}`)) fail('records/version-content.json', `${v.version}: stable channel addition ${st.kind} ${st.id}, which is not released`);
		}
		const slugs = new Set(agents.map((a) => a.slug));
		for (const { id } of pages) {
			const m = /^agents\/(?!index$)([a-z0-9-]+)$/.exec(bareId(id));
			if (m && !slugs.has(m[1])) fail(id, 'agent page without a released record');
		}
		const pin = rec('pins.json').enka.commit;
		const store = new URL(`../cache/enka/${pin}/`, import.meta.url);
		if (existsSync(store)) {
			const enka = (f) => JSON.parse(readFileSync(new URL(f, store), 'utf8'));
			const locs = enka('locs.json');
			const unreleased = [];
			for (const [kind, file] of [['agent', 'avatars.json'], ['w-engine', 'weapons.json']]) {
				for (const [k, v] of Object.entries(enka(file))) {
					if (released.has(`${kind}:${k}`)) continue;
					for (const lang of ['en', 'zh-tw', 'zh-cn', 'ja', 'ko']) {
						const name = locs[lang]?.[v.Name ?? v.ItemName];
						if (name && name.length >= 2) unreleased.push(name);
					}
				}
			}
			const names = [...new Set(unreleased)];
			const outs = [...llmsTxt.values(), JSON.stringify(indexJson), JSON.stringify(content), JSON.stringify(rec('bangboo.json'))];
			for (const { id } of pages) outs.push(readTwin(id));
			for (const text of outs) {
				for (const n of names) if (text.includes(n)) fail('dist', `names an entry that is not released: ${n}`);
			}
		} else {
			console.log(`note: cache/enka/${pin}/ is absent; the unreleased-name check did not run`);
		}
	}

	// 13. Simplified game terms. The zh-cn edition of the Signal Search details writes 独家频段, 常驻频段,
	//     邦布频段 and S级信号 where the conversion of the zh-tw edition gives 频道 and 讯号. Community pages
	//     may name a creator's video channel (频道), so there only the game's compound terms count.
	{
		const site = [/频道/, /讯号/, /讯源/];
		const community = [/(独家|常驻|音擎|邦布|限时)频道/, /级讯号/, /讯号(余波|残响)/];
		for (const { id } of pages) {
			if (localeOf(id).dir !== 'zh-cn') continue;
			const text = readTwin(id);
			for (const re of bareId(id).startsWith('community/') ? community : site) {
				const m = re.exec(text);
				if (m) fail(id, `writes "${m[0]}": the game's zh-cn edition writes 频段 / 信号 (scripts/to-zh-cn.py GAME_TERMS)`);
			}
		}
	}

	// 15-17, the records' side: each introduction, post and Agent Record in records/agents.json against
	// the edition's text in cache/official when it is there (a local run). The page side of 15-18
	// (the quotations, birthday, videos and tables on the built pages) ran with the page checks.
	{
		const official = (name) => {
			const cached = {};
			for (const [k, e] of Object.entries(EDITION)) {
				const file = new URL(`../cache/official/${name}-${e}.json`, import.meta.url);
				if (existsSync(file)) cached[k] = new Map(JSON.parse(readFileSync(file, 'utf8')).map((x) => [x.iInfoId, x]));
			}
			return cached;
		};
		// 15. Introductions as given.
		const characters = official('characters');
		if (Object.keys(characters).length < 5) console.log('note: cache/official lacks a character list; introductions were checked against the records only');
		for (const a of agents) {
			if (!a.intro) continue;
			for (const locale of LOCALES) {
				const k = KEY[locale.dir];
				const src = a.intro[k];
				const id = agentPage(a, locale);
				if (!src) {
					fail(id, `no ${k} introduction in records/agents.json`);
					continue;
				}
				const entry = characters[k]?.get(a.art?.official_id);
				if (characters[k] && (!entry || entry.sContent !== src.html || (JSON.parse(entry.sExt)['chara-line'] ?? '').trim() !== src.line)) {
					fail('records/agents.json', `${a.slug}: the ${k} introduction differs from cache/official (run pipeline/build_entities.py)`);
				}
			}
		}
		// 16. Birthdays and official videos.
		const news = official('news');
		if (Object.keys(news).length < 5) console.log('note: cache/official lacks the news channel; birthdays and videos were checked against the records only');
		const title = (x) => x.sTitle.replace(/\s+/g, ' ').trim();
		if (Object.keys(news).length >= 5) {
			for (const a of agents) {
				for (const p of [...(a.birthday?.posts ?? []), ...(a.birthday?.alias_post ? [a.birthday.alias_post] : []), ...a.videos]) {
					for (const k of Object.keys(EDITION)) {
						const x = news[k].get(p.id);
						if (!x || title(x) !== p.title[k]) fail('records/agents.json', `${a.slug}: post ${p.id}, ${k} title differs from cache/official (run pipeline/build_entities.py)`);
					}
				}
				for (const p of a.birthday?.posts ?? []) {
					const t = news.en.get(p.id)?.dtStartTime ?? '';
					if (Number(t.slice(5, 7)) !== a.birthday.month || Number(t.slice(8, 10)) !== a.birthday.day) fail('records/agents.json', `${a.slug}: birthday post ${p.id} is dated ${t.slice(0, 10)}, not ${a.birthday.month}-${a.birthday.day}`);
				}
				for (const v of a.videos) {
					for (const k of Object.keys(EDITION)) {
						const embedded = [...(news[k].get(v.id)?.sContent ?? '').matchAll(/youtube\.com\/embed\/([\w-]{11})/g)].map((m) => m[1]);
						if (embedded.length !== 1 || embedded[0] !== v.youtube[k]) fail('records/agents.json', `${a.slug}: post ${v.id}, the ${k} edition embeds ${embedded.join(', ') || 'no video'}, not ${v.youtube[k]}`);
					}
				}
			}
		}
		// 17. Agent Records.
		if (Object.keys(news).length === 5) {
			for (const a of agents) {
				if (!a.record) continue;
				for (const locale of LOCALES) {
					const k = KEY[locale.dir];
					const x = news[k].get(a.record.id);
					if (!x || x.sContent !== a.record.html[k] || x.sTitle.replace(/\s+/g, ' ').trim() !== a.record.title[k]) fail('records/agents.json', `${a.slug}: Agent Record ${a.record.id}, the ${k} edition differs from cache/official (run pipeline/build_entities.py)`);
				}
			}
		}
	}

	// 18. HoYoWiki facts: the enemy list and the promotion and skill material pages exist exactly when
	//     records/hoyowiki.json does; their tables ran with the page checks.
	{
		json('records/terms.json');
		for (const [bare, what] of [
			['enemies', ['an enemy list with no records/hoyowiki.json', 'no enemy list, though records/hoyowiki.json has enemies']],
			['materials', ['a promotion material page with no records/hoyowiki.json', 'no promotion material page, though records/hoyowiki.json has promotion materials']],
			['skill-materials', ['a skill material page with no records/hoyowiki.json', 'no skill material page, though records/hoyowiki.json has skill materials']],
		]) {
			for (const locale of LOCALES) {
				const id = (locale.dir ? `${locale.dir}/` : '') + bare;
				const exists = existsSync(join(DIST, fileOf(id)));
				if (!hw) {
					if (exists) fail(id, what[0]);
				} else if (!exists) fail(id, what[1]);
			}
		}
	}

	// 14. Prose ledger: text the site writes itself, read once by a reader.
	await checkProse(fail, DIST, open);

	checkFound(DIST, pages, fail, { heads });
	checkHeadings(fail);
	cache.save();
	console.log(`note: ${work.length - todo.length} of ${work.length} page checks came from the cache (node_modules/.cache/check-dist/; CHECK_CACHE=0 runs them all)`);

	if (failures.length) {
		console.error(`FAIL: ${failures.filter((f) => !f.startsWith('    ')).length} problem(s) in ${pages.length} pages\n`);
		for (const f of failures) console.error('- ' + f);
		process.exit(1);
	}
	console.log(`PASS: ${pages.length} pages, each with a Markdown twin; all checks passed.`);
}
