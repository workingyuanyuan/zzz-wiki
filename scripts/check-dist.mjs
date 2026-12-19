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
// 15-18) run in worker threads, and their result is kept under a hash of the page's files, its
// records and these scripts, so an unchanged page is not parsed again. The checks that compare a
// page with the rest of the site (llms.txt, index.json, bundles, other languages) and the records
// with cache/official run on every page every time.

import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';
import { SITE, LOCALES, LLMS_NOTES, localeOf, bareId, idInLocale, htmlPath, mdPath, llmsPath, withBase } from '../src/lib/site.mjs';
import { bundlePath } from '../src/lib/llms.mjs';
import { readPages, readPending } from '../src/lib/content-index.mjs';
import { checkFound, headFacts } from './check-found.mjs';
import { checkHeadings } from './check-headings.mjs';
import { checkHeaderAndOutputs, checkSelfReference, checkOpening, checkFootnotes, checkCommunity } from './check-page-text.mjs';
import { checkProse } from './prose-review.mjs';
import { runPool, servePool, poolTask, PageCache, hash, fileHash, codeHash } from './check-pool.mjs';

const ROOT = fileURLToPath(new URL('../', import.meta.url));
const DIST = fileURLToPath(new URL('../dist/', import.meta.url));
const LIMIT = 5000;
// The top-level sidebar groups, in order, by the id of their first page (astro.config.mjs).
const SECTIONS = ['agents', 'w-engines', 'versions', 'systems/signal-search', ...(existsSync(new URL('../src/content/docs/community/index.md', import.meta.url)) ? ['community'] : [])];

const read = (path) => readFileSync(join(DIST, path), 'utf8');
const normalize = (text) => text.replace(/\s+/g, ' ').trim();
const fileOf = (id) => (htmlPath(id) + 'index.html').slice(1);
const isHome = (id) => id === 'index' || LOCALES.some((l) => l.dir === id);
/** A record file below the site's root, parsed. */
const json = (rel) => JSON.parse(readFileSync(join(ROOT, rel), 'utf8'));

/** Fenced code blocks of a Markdown string, as trimmed strings. */
function codeBlocks(markdown) {
	return [...markdown.matchAll(/^```[^\n]*\n([\s\S]*?)^```/gm)].map((m) => m[1].trim());
}
/** ATX headings of a Markdown string outside code blocks, as `level text`. */
function headings(markdown) {
	const withoutCode = markdown.replace(/^```[^\n]*\n[\s\S]*?^```/gm, '');
	return [...withoutCode.matchAll(/^(#{1,6}) (.+)$/gm)].map((m) => `${m[1].length} ${m[2].trim()}`);
}

// jsdom, Readability and Turndown load only where a page is parsed: a run whose pages are all
// cached does without them.
const require = createRequire(import.meta.url);
let parser;
const loadParser = () => {
	if (!parser) {
		const TurndownService = require('turndown');
		parser = {
			JSDOM: require('jsdom').JSDOM,
			Readability: require('@mozilla/readability').Readability,
			turndown: new TurndownService({ headingStyle: 'atx', codeBlockStyle: 'fenced' }),
		};
	}
	return parser;
};
// A JSDOM window holds its whole document until it is closed and the event loop has turned;
// with long pages (story text) the checks run out of memory unless each page's windows are
// closed and the loop yields before the next page (scripts/check-pool.mjs yields).
const openWindows = [];
const jsdom = (html, options) => {
	const dom = new (loadParser().JSDOM)(html, options);
	openWindows.push(dom.window);
	return dom;
};
const closeWindows = () => {
	while (openWindows.length) openWindows.pop().close();
};

/** The records the page side of checks 15-18 reads for a page, as paths below the site's root. */
function recordsOf(id) {
	const bare = bareId(id);
	if (/^agents\/[^/]+$/.test(bare)) return ['records/agents.json', 'records/hoyowiki.json'];
	if (bare === 'drive-discs' || bare === 'versions/1-0') return ['records/launch-discs.json', 'records/drive-discs.json'];
	if (bare === 'enemies' || bare === 'materials') return ['records/hoyowiki.json', 'records/terms.json'];
	if (bare === 'skill-materials') return ['records/hoyowiki.json', 'records/terms.json', 'records/agents.json'];
	return [];
}
const recordHash = (id) => recordsOf(id).map((rel) => (existsSync(join(ROOT, rel)) ? fileHash(join(ROOT, rel)) : '-'));

// Records of checks 15-18, read once per thread.
const memo = new Map();
const once = (name, make) => {
	if (!memo.has(name)) memo.set(name, make());
	return memo.get(name);
};
const agentsRecord = () => once('agents', () => json('records/agents.json'));
const hoyowiki = () => once('hoyowiki', () => (existsSync(join(ROOT, 'records/hoyowiki.json')) ? json('records/hoyowiki.json') : null));
const termsRecord = () => once('terms', () => json('records/terms.json'));

/** Locale folder -> key of the editions in records/agents.json and records/hoyowiki.json. */
const KEY = { '': 'en', 'zh-tw': 'zh-tw', 'zh-cn': 'zh-cn', ja: 'ja', ko: 'ko' };
/** Edition key -> the official site's language code in cache/official file names. */
const EDITION = { en: 'en-us', 'zh-tw': 'zh-tw', 'zh-cn': 'zh-cn', ja: 'ja-jp', ko: 'ko-kr' };
/** Page id of an agent's page in a language. */
const agentPage = (a, locale) => (locale.dir ? `${locale.dir}/` : '') + `agents/${a.slug}`;

// The text of the blockquotes in the sections whose h2 is one of `headings`, white space removed.
const INTRO_HEADINGS = new Set(['Introduction', '代理人介紹', '代理人介绍', 'エージェント紹介', '에이전트 소개']);
const RECORD_HEADINGS = new Set(['Agent Record', '代理人檔案', '代理人档案', 'エージェントファイル', '에이전트 파일']);
function quotesUnder(doc, headings) {
	let inside = false;
	let text = '';
	for (const el of doc.querySelectorAll('main h2, main blockquote')) {
		if (el.tagName === 'H2') inside = headings.has(el.textContent.trim());
		else if (inside) text += el.textContent;
	}
	return text.replace(/\s+/g, '');
}
/** Text of an HTML fragment of a record, white space removed. */
const textOf = (html) => jsdom(`<div>${html}</div>`).window.document.body.textContent.replace(/\s+/g, '');

/**
 * The page side of checks 15-18: the quotations, birthday, videos and HoYoWiki tables of an agent
 * page, and the launch Drive Disc, enemy, promotion material and skill material tables, against records/launch-discs.json, records/agents.json,
 * records/hoyowiki.json and records/terms.json. `doc` is the page as parsed, nothing removed.
 */
function recordChecks(doc, id, fail) {
	const bare = bareId(id);
	const k = KEY[localeOf(id).dir];
	const hw = hoyowiki();
	const agent = /^agents\/([^/]+)$/.exec(bare);
	if (agent) {
		for (const a of agentsRecord().filter((x) => x.slug === agent[1])) {
			// 15. Introductions as given.
			if (a.intro?.[k]) {
				const src = a.intro[k];
				const quoted = quotesUnder(doc, INTRO_HEADINGS);
				if (quoted !== textOf(src.line) + textOf(src.html)) fail(id, 'the quoted introduction differs from the edition\'s text in records/agents.json');
			}
			// 16. Birthdays and official videos.
			{
				const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
				const BIRTHDAY = new Set(['Birthday', '生日', '誕生日', '생일']);
				const row = [...doc.querySelectorAll('main tr')].find((tr) => BIRTHDAY.has(tr.cells[0]?.textContent.trim()));
				const b = a.birthday;
				if (!b !== !row) fail(id, b ? 'no birthday row, though records/agents.json has a birthday' : 'a birthday row with no birthday in records/agents.json');
				else if (b) {
					const value = row.cells[1].textContent.trim();
					const ok = k === 'en' ? value === `${MONTHS[b.month - 1]} ${b.day}` : new RegExp(`^${b.month} ?[月월] ?${b.day} ?[日일]$`).test(value);
					if (!ok) fail(id, `birthday "${value}" is not ${b.month}-${b.day} (records/agents.json)`);
				}
				const links = [...doc.querySelectorAll('main a[href^="https://www.youtube.com/watch?v="]')].map((x) => [x.href.split('v=')[1], x.textContent.trim()]);
				const want = a.videos.map((v) => [v.youtube[k], v.title[k]]);
				if (JSON.stringify(links) !== JSON.stringify(want)) fail(id, 'the video links or titles differ from the edition\'s posts in records/agents.json');
			}
			// 17. Agent Records.
			{
				const quoted = quotesUnder(doc, RECORD_HEADINGS);
				const want = a.record ? textOf(a.record.html[k]) : '';
				if (quoted !== want) fail(id, a.record ? 'the quoted Agent Record differs from the edition\'s text in records/agents.json' : 'an Agent Record with none in records/agents.json');
				const all = [...doc.querySelectorAll('main blockquote')].map((b) => b.textContent).join('').replace(/\s+/g, '');
				if (all !== quotesUnder(doc, INTRO_HEADINGS) + quoted && all !== quoted + quotesUnder(doc, INTRO_HEADINGS)) fail(id, 'a blockquote outside the introduction and the Agent Record');
			}
			// 18. HoYoWiki facts on the agent page.
			{
				const r = hw?.agents[String(a.id)];
				const skills = tableUnder(doc, HW_HEADS.skills);
				const minds = tableUnder(doc, HW_HEADS.mindscape);
				const mats = tableUnder(doc, HW_HEADS.materials);
				if (!r) {
					if (skills || minds || mats) fail(id, 'a skill, Mindscape Cinema or promotion material table with no record in records/hoyowiki.json');
					continue;
				}
				// What the English edition gives, in the edition's names or else the English ones.
				const want = Object.values(r.skills).filter((g) => g.en).map((g) => (g[k] ?? g.en).join(' / '));
				const got = (skills ?? []).map((row) => row[1]);
				if (JSON.stringify(got) !== JSON.stringify(want)) fail(id, 'the skill names differ from records/hoyowiki.json');
				const ms = r.mindscapes[k] ?? [];
				const en = r.mindscapes.en ?? [];
				const wantM = [0, 1, 2, 3, 4, 5].filter((i) => en[i]).map((i) => [String(i + 1), ms[i] || en[i]]);
				const gotM = (minds ?? []).map((row) => [row[0], row[1]]);
				if (JSON.stringify(gotM) !== JSON.stringify(wantM)) fail(id, 'the Mindscape Cinema names differ from records/hoyowiki.json');
				// The multipliers, one table per skill under an h4 of its name (a row per level, a column per
				// label), and the level-up materials, in the edition's names and labels or else the English ones.
				{
					const mult = multUnder(doc, HW_HEADS.mult);
					const want = (r.multipliers ?? []).map((b) => ({ name: b.name[k] ?? b.name.en,
						rows: [b.rows.map((row) => row.label[k] ?? row.label.en),
							...Array.from({ length: 16 }, (_, i) => b.rows.map((row) => row.values[i]))] }));
					if (!mult.length !== !want.length) fail(id, want.length ? 'no skill multiplier table, though records/hoyowiki.json has multipliers' : 'a skill multiplier table with none in records/hoyowiki.json');
					else {
						const got = mult.map(({ name, rows }) => ({ name, rows: rows.map((row, i) => {
							if (i && Number(row[0].replace(/^Lv\. ?/, '')) !== i) fail(id, `the skill multiplier table of ${name}: row ${i} is not Lv. ${i}`);
							return row.slice(1);
						}) }));
						if (JSON.stringify(got) !== JSON.stringify(want)) fail(id, 'the skill multipliers differ from records/hoyowiki.json');
					}
					const SEP = { en: ', ', 'zh-tw': '、', 'zh-cn': '、', ja: '、', ko: ', ' }[k];
					const name = (e) => hw.items[e][k] ?? hw.items[e].en;
					for (const what of ['skill', 'core']) {
						const steps = r.materials?.[what];
						const got = tableUnder(doc, what === 'skill' ? HW_HEADS.skillmat : HW_HEADS.coremat, 'H3');
						if (!steps !== !got) { fail(id, steps ? `no ${what} level-up material table, though records/hoyowiki.json has one` : `a ${what} level-up material table with none in records/hoyowiki.json`); continue; }
						if (!steps) continue;
						const w = steps.map((st) => [typeof st.level === 'number' ? (k === 'en' ? `Lv. ${st.level}` : `Lv.${st.level}`) : st.level,
							st.items.filter(([e]) => hw.items[e].en === 'Denny').map(([, n]) => n.toLocaleString('en-US')).join(''),
							st.items.filter(([e]) => hw.items[e].en !== 'Denny').map(([e, n]) => `${name(e)} ×${n}`).join(SEP)]);
						if (JSON.stringify(got) !== JSON.stringify(w)) fail(id, `the ${what} level-up materials differ from records/hoyowiki.json`);
					}
				}
				const g = r.promotion ? hw.promotion[r.promotion] : null;
				if (!g !== !mats) fail(id, g ? 'no promotion material table, though records/hoyowiki.json has one' : 'a promotion material table with none in records/hoyowiki.json');
				else if (g) {
					const wantP = g.steps.map((s) => [s.denny.toLocaleString('en-US'), `${s.item[k] ?? s.item.en} ×${s.count}`]);
					const gotP = mats.map((row) => [row[2], row[3]]);
					if (JSON.stringify(gotP) !== JSON.stringify(wantP)) fail(id, 'the promotion materials differ from records/hoyowiki.json');
				}
			}
		}
	} else if (bare === 'drive-discs' || bare === 'versions/1-0') {
		const launch = json('records/launch-discs.json');
		const sets = new Map(json('records/drive-discs.json').map((d) => [d.id, d.name]));
		const index = bare === 'drive-discs';
		const mode = index ? launch.renamed.mode : launch.mode;
		const label = k === 'zh-cn' ? mode['zh-tw'].replace('區', '区') : mode[k];
		const rows = [...doc.querySelectorAll('main table tbody tr')];
		for (const stage of launch.stages) {
			const title = stage.name[k];
			const drop = label + (k === 'en' ? ` "${title}"` : `${k === 'ko' ? ' ' : ''}「${title}」`);
			for (const d of stage.sets) {
				const name = sets.get(d.id)?.[k]?.trim();
				const found = rows.filter((r) => r.cells[0]?.textContent.trim() === name);
				if (found.length !== 1 || found[0].cells[index ? 3 : 1]?.textContent.trim() !== drop ||
					(index && !found[0].cells[2]?.querySelector('a[href$="/versions/1-0/"]')?.textContent.includes(launch.version))) {
					fail(id, `missing or incorrect launch Drive Disc release or drop for ${d.name}`);
				}
			}
		}
	} else if (bare === 'enemies' && hw) {
		// 18. One section per set of weaknesses, its heading in the page's attribute terms (records/terms.json;
		// zh-cn: the zh-tw term converted), then a table of its enemies with their weaknesses and resistances (blank
		// where the record lacks them); the enemies with no weakness list under the last heading.
		const ORDER = ['Physics', 'Fire', 'Ice', 'Elec', 'Ether', 'Wind'];
		const ATTR = termsRecord().attribute;
		const TW2CN = { 電: '电', 風: '风' };
		const termOf = (a) => (k === 'zh-cn' ? [...ATTR[a]['zh-tw']].map((c) => TW2CN[c] ?? c).join('') : ATTR[a][k]);
		const [fmt, wsep] = { en: ['Weak to ', ' and '], 'zh-tw': ['弱點：', '、'], 'zh-cn': ['弱点：', '、'], ja: ['弱点：', '・'], ko: ['약점: ', ', '] }[k];
		const SEP = { en: ', ', 'zh-tw': '、', 'zh-cn': '、', ja: '・', ko: ', ' }[k];
		const OTHER = { en: 'Other enemies', 'zh-tw': '其他敵人', 'zh-cn': '其他敌人', ja: 'その他のエネミー', ko: '기타 적' }[k];
		const sorted = (xs) => [...(xs ?? [])].sort((a, b) => ORDER.indexOf(a) - ORDER.indexOf(b));
		const got = [];
		let head = null;
		for (const el of doc.querySelectorAll('main h2, main table')) {
			if (el.tagName === 'H2') head = el.textContent.trim();
			else for (const tr of el.querySelectorAll('tbody tr')) got.push(JSON.stringify([head, ...[...tr.cells].map((c) => c.textContent.trim())]));
		}
		const want = hw.enemies.map((e) => JSON.stringify([e.weak?.length ? fmt + sorted(e.weak).map(termOf).join(wsep) : OTHER, e.name[k] ?? e.name.en, sorted(e.weak).map(termOf).join(SEP), sorted(e.res).map(termOf).join(SEP), e.version ?? '—']));
		got.sort();
		want.sort();
		if (JSON.stringify(got) !== JSON.stringify(want)) fail(id, 'the enemy tables differ from records/hoyowiki.json');
	} else if (bare === 'materials' && hw) {
		// 18. The promotion material page: one seal per specialty and run of levels, and the amounts of each promotion.
		const SPEC = termsRecord().specialty;
		const tables = [...doc.querySelectorAll('main table')].map((t) => [...t.querySelectorAll('tbody tr')].map((tr) => [...tr.cells].map((c) => c.textContent.trim())));
		const specs = Object.keys(SPEC).filter((s) => hw.promotion[s]);
		const wantSeals = specs.map((s) => [...new Set(hw.promotion[s].steps.map((st) => st.item[k] ?? st.item.en))]);
		const gotSeals = (tables[0] ?? []).map((row) => row.slice(1));
		if (JSON.stringify(gotSeals) !== JSON.stringify(wantSeals)) fail(id, 'the seal names differ from records/hoyowiki.json');
		const steps = hw.promotion[specs[0]].steps;
		const wantAmounts = steps.map((st) => [st.denny.toLocaleString('en-US'), String(st.count)]);
		const gotAmounts = (tables[1] ?? []).slice(0, steps.length).map((row) => [row[2], row.slice(3).find((c) => c) ?? '']);
		if (JSON.stringify(gotAmounts) !== JSON.stringify(wantAmounts)) fail(id, 'the Denny or seal counts differ from records/hoyowiki.json');
		for (const s of specs) {
			if (JSON.stringify(hw.promotion[s].steps.map((st) => [st.level, st.denny, st.count])) !== JSON.stringify(steps.map((st) => [st.level, st.denny, st.count])))
				fail(id, `${s}: its Denny or seal counts differ from the other specialties', which the page gives once`);
		}
	} else if (bare === 'skill-materials' && hw) {
		// 18. The skill material page, against every agent's materials rows: each chip in its attribute's row and
		// level column, each level's Denny and counts in the amount tables, each agent's core items in its row.
		const ATTR = termsRecord().attribute;
		const TW2CN = { 電: '电', 風: '风' };
		const termOf = (a) => (k === 'zh-cn' ? [...ATTR[a]['zh-tw']].map((c) => TW2CN[c] ?? c).join('') : ATTR[a][k]);
		const name = (e) => hw.items[e][k] ?? hw.items[e].en;
		const DENNY = Object.keys(hw.items).find((e) => hw.items[e].en === 'Denny');
		const tables = [...doc.querySelectorAll('main table')].map((t) => ({
			head: [...t.querySelectorAll('thead th')].map((c) => c.textContent.trim()),
			rows: [...t.querySelectorAll('tbody tr')].map((tr) => [...tr.cells].map((c) => c.textContent.trim())) }));
		const [chips, skill, core, byAgent] = tables;
		if (tables.length !== 4) fail(id, `${tables.length} tables, not 4`);
		else {
			const lvl = (n) => (k === 'en' ? `Lv. ${n}` : `Lv.${n}`);
			// The level column of a chip: the heading that spans `n` ("Lv. 4–Lv. 7").
			const col = (n) => chips.head.findIndex((h, i) => i && (() => {
				const [a, b] = h.split(/[–〜~]/).map((x) => Number(x.replace(/^Lv\. ?/, '')));
				return n >= a && n <= (b || a);
			})());
			const byLevel = new Map(skill.rows.map((r) => [r[0], r]));
			const coreBy = new Map(core.rows.map((r) => [r[0], r]));
			const agentRow = new Map(byAgent.rows.map((r) => [r[0], r]));
			// An attribute has a row when the records give its chip in every level column, an agent when they
			// give its two core items: a cell for an unknown item would read as "none".
			const covered = new Map();
			let listed = 0;
			for (const a of agentsRecord()) {
				const r = hw.agents[String(a.id)];
				const mats = r?.materials ?? {};
				const others = (st) => st.items.filter(([e]) => e !== DENNY);
				for (const st of mats.skill ?? []) {
					const row = chips.rows.find((x) => x[0] === termOf(a.attribute));
					const amounts = byLevel.get(lvl(st.level));
					const denny = st.items.find(([e]) => e === DENNY)?.[1];
					if (!amounts) { fail(id, `no row for Lv. ${st.level}`); continue; }
					if (!covered.has(a.attribute)) covered.set(a.attribute, new Set());
					covered.get(a.attribute).add(col(st.level));
					if (amounts[1] !== denny.toLocaleString('en-US')) fail(id, `${a.slug} Lv. ${st.level}: Denny ${amounts[1]}, not ${denny} (records/hoyowiki.json)`);
					if (!row) continue;
					for (const [e, n] of others(st)) {
						const chip = row[col(st.level)] === name(e);
						const shared = skill.head.indexOf(name(e));
						if (chip ? amounts[col(st.level) + 1] !== String(n) : shared < 0 || amounts[shared] !== String(n))
							fail(id, `${a.slug} Lv. ${st.level}: ${name(e)} ×${n} is not on the page as its chip or a shared item`);
					}
				}
				const items = new Set((mats.core ?? []).flatMap((st) => others(st).map(([e]) => name(e))));
				const cells = agentRow.get(a.name[k] ?? a.name.en);
				if (items.size === 2) listed++;
				if (!cells !== (items.size !== 2)) fail(id, cells ? `a row for ${a.slug}, whose two core items records/hoyowiki.json does not give` : `no row for ${a.slug} (${a.name[k] ?? a.name.en})`);
				else if (cells) {
					if (cells[1] !== termOf(a.attribute)) fail(id, `${a.slug}: attribute ${cells[1]}, not ${termOf(a.attribute)}`);
					const shown = new Set(cells.slice(2));
					if (JSON.stringify([...shown].sort()) !== JSON.stringify([...items].sort())) fail(id, `${a.slug}: core items ${[...shown]} on the page, ${[...items]} in records/hoyowiki.json`);
				}
				for (const st of mats.core ?? []) {
					const row = coreBy.get(st.level);
					const want = [st.items.find(([e]) => e === DENNY)?.[1].toLocaleString('en-US'), ...others(st).map(([, n]) => String(n)).sort()];
					const got = row ? [row[1], ...row.slice(2).filter((c) => c).sort()] : null;
					if (JSON.stringify(got) !== JSON.stringify(want)) fail(id, `${a.slug} core ${st.level}: ${got} on the page, ${want} in records/hoyowiki.json`);
				}
			}
			if (byAgent.rows.length !== listed) fail(id, `${byAgent.rows.length} agent rows, ${listed} agents whose two core items records/hoyowiki.json gives`);
			for (const [attribute, cols] of covered) {
				const row = chips.rows.some((x) => x[0] === termOf(attribute));
				if (row !== (cols.size === chips.head.length - 1)) fail(id, row ? `a chip row for ${attribute}, whose chips records/hoyowiki.json does not give at every level` : `no chip row for ${attribute}`);
			}
			if (chips.rows.length !== [...covered.values()].filter((c) => c.size === chips.head.length - 1).length) fail(id, 'a chip row for an attribute no agent gives');
		}
	}
}
const HW_HEADS = {
	skills: new Set(['Skills', '技能', 'スキル', '스킬']),
	mindscape: new Set(['Mindscape Cinema', '意象影畫', '意象影画', '心象映画', '형상 시네마']),
	materials: new Set(['Promotion materials', '突破材料', '突破素材', '돌파 재료']),
	mult: new Set(['Skill multipliers', '技能倍率', 'スキル倍率', '스킬 배율']),
	skillmat: new Set(['Skill level-up materials', '技能升級素材', '技能升级素材', 'スキルレベルアップ素材', '스킬 레벨업 소재']),
	coremat: new Set(['Core Skill level-up materials', '核心技升級素材', '核心技升级素材', 'コアスキルレベルアップ素材', '핵심 스킬 레벨업 소재']),
};
// The table after the heading (h2, or h3 with level 'H3') whose text is in `heads`: its rows as arrays of
// cell texts, the head row first when `head`.
/** The h4 headings and the tables under them (joined column-wise) in the h3 section whose heading is one of `heads`. */
const multUnder = (doc, heads) => {
	const out = [];
	let inside = false;
	for (const el of doc.querySelectorAll('main h2, main h3, main h4, main table')) {
		if (el.tagName === 'H2' || el.tagName === 'H3') inside = el.tagName === 'H3' && heads.has(el.textContent.trim());
		else if (!inside) continue;
		else if (el.tagName === 'H4') out.push({ name: el.textContent.trim(), rows: [] });
		else if (out.length) {
			// A skill's further tables continue its columns, row by row (a wide skill is split).
			const rows = [...el.querySelectorAll('tr')].map((tr) => [...tr.cells].map((c) => c.textContent.trim()));
			const cur = out.at(-1);
			if (!cur.rows.length) cur.rows = rows;
			else if (rows.length !== cur.rows.length || rows.some((r, i) => i && r[0] !== cur.rows[i][0])) cur.rows.push(['a table whose levels differ']);
			else cur.rows = cur.rows.map((r, i) => r.concat(rows[i].slice(1)));
		} else inside = false;
	}
	return out;
};

const tableUnder = (doc, heads, level = 'H2', head = false) => {
	let inside = false;
	for (const el of doc.querySelectorAll('main h2, main h3, main table')) {
		if (el.tagName === 'H2' || el.tagName === 'H3') {
			// A table under an h2 comes before its first h3: the skill names, not the multipliers under them.
			if (el.tagName === level) inside = heads.has(el.textContent.trim());
			else inside = false;
		} else if (inside) return [...el.querySelectorAll(head ? 'tr' : 'tbody tr')].map((tr) => [...tr.cells].map((c) => c.textContent.trim()));
	}
	return null;
};

/**
 * The checks of one page that parse its HTML. They read the page's HTML and Markdown twin, its
 * frontmatter, the sidebar sections, the records of checks 15-18 and, on a home page, the pages
 * of its language that it links: the cache key covers exactly these. Returns the problems and
 * the <head> facts for check-found.
 */
function checkPageHtml({ id, data, mine, records }) {
	const out = [];
	const fail = (page, message) => out.push(`${page}: ${message}`);
	const { Readability, turndown } = loadParser();
	const md = read(mdPath(id).slice(1));
	const html = read(fileOf(id));
	const dom = jsdom(html, { url: SITE + htmlPath(id) });
	const doc = dom.window.document;
	const head = headFacts(doc.head);

	// 1. Pairing
	const alternate = doc.querySelector('link[rel="alternate"][type="text/markdown"]');
	if (alternate?.getAttribute('href') !== SITE + mdPath(id)) fail(id, 'missing or wrong <link rel="alternate" type="text/markdown">');
	if (!doc.querySelector(`main a[href="${withBase(mdPath(id))}"]`)) fail(id, 'no visible link to the Markdown twin inside <main>');
	if (!doc.querySelector('script[type="application/ld+json"]')) fail(id, 'missing JSON-LD');

	// 7. The pointer for agents
	const note = doc.querySelector('main .agent-note');
	if (!note?.textContent.includes(SITE + mdPath(id)) || !note.textContent.includes(SITE + llmsPath(localeOf(id)))) fail(id, 'missing hidden pointer to the Markdown twin and the page list');
	if (note && (note.hasAttribute('hidden') || note.getAttribute('aria-hidden') === 'true' || note.getAttribute('style'))) {
		fail(id, 'the pointer for agents must be hidden by CSS class only, or extractors drop it');
	}

	// 15-18 read the page as parsed, before the checks below take scripts and drawings out.
	if (records) recordChecks(doc, id, fail);

	// 3. First 5,000 characters of the HTML.
	const required = [
		['answer', data.description],
		['scope', data.appliesTo],
		['caveat', data.caveat],
	];
	// Readability changes the document it reads: it reads a copy made before anything is removed.
	const pristine = doc.cloneNode(true);
	// Worst case for HTML: a fetch tool that keeps the whole body, navigation included.
	for (const el of doc.querySelectorAll('script, style, template, svg')) el.remove();
	const bodyHead = normalize(doc.body.textContent).slice(0, LIMIT);
	for (const [name, text] of required) {
		if (!bodyHead.includes(normalize(String(text)))) fail(id, `${name} not within the first ${LIMIT} characters of the full HTML text`);
	}

	// 4. Equivalence, on the article that a readability-style extractor keeps.
	const article = new Readability(pristine).parse();
	const mainEl = doc.querySelector('main');
	const extracted = turndown.turndown(mainEl.innerHTML);
	const mdBody = md.slice(md.indexOf('\n---\n') + 5);
	// A heading's Markdown escapes (a skill name's "\~") are not part of its text.
	const wantHeadings = headings(mdBody).map((h) => normalize(h.replace(/\\([\\`*_{}[\]()#+.!~|<>-])/g, '$1').replace(/`/g, '')));
	const gotHeadings = headings(extracted)
		.filter((h) => !h.startsWith('1 '))
		.map((h) => normalize(h.replace(/\\/g, '').replace(/`/g, '')));
	if (JSON.stringify(wantHeadings) !== JSON.stringify(gotHeadings)) {
		fail(id, `headings differ between HTML and Markdown twin\n    md:   ${wantHeadings.join(' | ')}\n    html: ${gotHeadings.join(' | ')}`);
	}
	// The same headings on the article a readability-style extractor keeps: a heading it
	// drops leaves the rows below it under the previous heading (Starlight's anchor label as
	// link text did this to short headings; src/lib/anchor-label.mjs moves it to aria-label).
	const keptHeadings = article ? headings(turndown.turndown(article.content))
		.filter((h) => !h.startsWith('1 '))
		.map((h) => normalize(h.replace(/\\/g, '').replace(/`/g, ''))) : [];
	if (JSON.stringify(wantHeadings) !== JSON.stringify(keptHeadings)) {
		fail(id, `a readability-style extractor drops headings\n    md:   ${wantHeadings.join(' | ')}\n    kept: ${keptHeadings.join(' | ')}`);
	}
	const wantCode = codeBlocks(mdBody).map(normalize);
	const gotCode = [...mainEl.querySelectorAll('pre')].map((pre) => {
		const lines = [...pre.querySelectorAll('.ec-line')];
		const text = lines.length ? lines.map((l) => l.textContent).join('\n') : pre.textContent;
		return normalize(text);
	});
	if (JSON.stringify(wantCode) !== JSON.stringify(gotCode)) {
		fail(id, `code blocks differ between HTML (${gotCode.length}) and Markdown twin (${wantCode.length})`);
		for (let i = 0; i < Math.max(wantCode.length, gotCode.length); i++) {
			if (wantCode[i] !== gotCode[i]) {
				out.push(`    block ${i + 1}\n      md:   ${wantCode[i]}\n      html: ${gotCode[i]}`);
				break;
			}
		}
	}
	if (!article || !normalize(article.textContent).includes(normalize(String(data.description)))) {
		fail(id, 'a readability-style extractor does not keep the answer');
	}
	if (article && !article.textContent.includes(SITE + mdPath(id))) {
		fail(id, 'a readability-style extractor does not keep the pointer to the Markdown twin');
	}

	// The home page reaches every page of its language in at most two steps: it links the
	// page itself, or an index page that links it, each within the first 5,000 characters
	// an extractor returns. A page that neither lists is one an agent cannot find.
	if (isHome(id)) {
		// A game wiki's home page shows an official key visual of the game (root AGENTS.md, Visible page).
		if (!/<img[^>]+src="[^"]*\/art\/key-visual\.webp"/.test(html)) fail(id, 'the home page shows no key visual (/art/key-visual.webp)');
		// A game wiki's home page says in its answer line what the game is: its name and when it came out,
		// not a list of what the site holds (root AGENTS.md, Content contract).
		{
			const game = String(data.title).replace(/\s*(wiki|위키)$/i, '');
			if (!String(data.description).includes(game) || !/\d{4}-\d{2}-\d{2}/.test(String(data.description)))
				fail(id, `the home page's description does not say what ${game} is (its name and its release date)`);
		}
		const head = turndown.turndown(article?.content ?? '').slice(0, LIMIT);
		const direct = mine.filter((other) => head.includes(`(${withBase(htmlPath(other))})`) || head.includes(`(${SITE}${htmlPath(other)})`));
		const indexHeads = direct.map((other) => {
			const parsed = new Readability(jsdom(read(fileOf(other)), { url: SITE + htmlPath(other) }).window.document).parse();
			return turndown.turndown(parsed?.content ?? '').slice(0, LIMIT);
		});
		for (const other of mine) {
			if (direct.includes(other)) continue;
			const link = [`(${withBase(htmlPath(other))})`, `(${SITE}${htmlPath(other)})`];
			if (!indexHeads.some((h) => link.some((l) => h.includes(l)))) {
				fail(id, `${htmlPath(other)} is linked neither from the home page nor from an index page it links, within the first ${LIMIT} extracted characters`);
			}
		}
	}

	// Header, page notes and page text (scripts/check-page-text.mjs): the header links the
	// sections in the sidebar's order, the page notes link the twin, llms.txt and index.json,
	// and no text in <main> is about the site or the page.
	checkHeaderAndOutputs(doc, id, fail, {
		sections: SECTIONS.map((s) => withBase(htmlPath(idInLocale(s, localeOf(id))))),
		outputs: [withBase(mdPath(id)), withBase(llmsPath(localeOf(id))), withBase('/index.json')],
	});
	checkSelfReference(doc, id, fail);
	checkOpening(doc, id, fail);
	checkFootnotes(doc, id, fail, (data.sources || []).map((s) => s.url.replace(/\/$/, '')));
	// The community section (../COMMUNITY.md): every judgment links its source or names one its h2 section linked.
	if (/^community(\/|$)/.test(bareId(id))) checkCommunity(doc, id, fail, (data.sources || []).map((s) => s.url.replace(/\/$/, '')));

	// 5. No decoration leak into extracted text.
	const visible = normalize(doc.body.textContent);
	for (const [name, pattern] of [
		['footnote back-link glyph', /↩/],
		// Add a pattern here for every piece of text the skin draws with CSS `content`.
		['double slash before a section name', /(^|\s)\/\/\s?\S/],
	]) {
		if (pattern.test(visible)) fail(id, `decoration leaked into page text: ${name}`);
	}
	// The skin draws a double slash before each section heading. It may not be typed into one.
	for (const h of doc.querySelectorAll('main h1, main h2, main h3')) {
		if (/^\/\//.test(h.textContent.trim())) fail(id, `decoration typed into a heading: ${h.textContent.trim().slice(0, 40)}`);
	}

	closeWindows();
	return { failures: out, head };
}

/** Checks 15-18 on a page that has no page check of its own (a page without a Markdown twin). */
function checkRecordsOnly({ id }) {
	const out = [];
	recordChecks(jsdom(read(fileOf(id))).window.document, id, (page, message) => out.push(`${page}: ${message}`));
	closeWindows();
	return { failures: out };
}

// A Starlight English fallback at the address of a pending page is not a page of its language:
// noindex, no hreflang, no JSON-LD, not searched.
function checkFallback({ file }) {
	const out = [];
	const head = jsdom(read(file)).window.document;
	if (head.querySelector('meta[name="robots"]')?.getAttribute('content') !== 'noindex') out.push(`${file}: fallback page without <meta name="robots" content="noindex">`);
	if (head.querySelector('link[hreflang]')) out.push(`${file}: fallback page with hreflang links`);
	if (head.querySelector('script[type="application/ld+json"]')) out.push(`${file}: fallback page with JSON-LD`);
	if (head.querySelector('[data-pagefind-body]')) out.push(`${file}: fallback page in the site search`);
	closeWindows();
	return { failures: out };
}

// 9. A wrong URL is not a dead end: the 404 page links each language's home and page list.
function checkNotFound() {
	const out = [];
	const notFound = jsdom(read('404.html')).window.document;
	for (const locale of LOCALES) {
		for (const href of [locale.dir ? `/${locale.dir}/` : '/', llmsPath(locale)].map(withBase)) {
			if (!notFound.querySelector(`main a[href="${href}"]`)) out.push(`404.html: no link to ${href}`);
		}
	}
	closeWindows();
	return { failures: out };
}

const TASKS = { page: checkPageHtml, records: checkRecordsOnly, fallback: checkFallback, notFound: checkNotFound };

if (poolTask('check-dist')) {
	await servePool((item) => TASKS[item.task](item));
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

	const cache = new PageCache(ROOT, 'check-dist');
	const code = codeHash(ROOT);
	const pages = readPages({ cache, key: (text) => hash(code, text) });
	const byId = new Map(pages.map((p) => [p.id, p]));
	const ids = new Set(byId.keys());
	const english = pages.filter((p) => localeOf(p.id) === LOCALES[0]);

	// The prose ledger reads every page in threads of its own; it runs alongside the checks below.
	const prose = [];
	const proseDone = checkProse((page, message) => prose.push(`${page}: ${message}`), DIST).catch((error) => error);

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

	/** Prose of a Markdown body: code blocks removed. */
	const prose_ = (body) => body.replace(/^```[^\n]*\n[\s\S]*?^```/gm, '');
	/** Whether an internal link names a file (an image) rather than a page. */
	const isFile = (path) => /\.[a-z0-9]+$/i.test(path);
	/** Page id named by an internal link path: `/ja/operators/` -> `ja/operators`, `/` -> `index`. */
	function idFromLink(path) {
		const trimmed = path.replace(/^\/+|\/+$/g, '');
		return trimmed === '' ? 'index' : trimmed;
	}
	/** Internal link paths of a body outside code, in order. */
	const internalLinks = (body) => [...prose_(body).matchAll(/\]\((\/[^)\s#]*)/g)].map((m) => m[1]);
	/** Link targets of a body: pages without their language prefix, files as written. */
	const linkTargets = (body) => new Set(internalLinks(body).map((path) => (isFile(path) ? path : bareId(idFromLink(path)))));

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
	const expectedHtml = new Set(pages.map((p) => fileOf(p.id)));
	/** Starlight's English fallbacks at the addresses of pending pages: file -> locale page id. */
	const fallbackHtml = new Map(
		[...pending].flatMap(([locale, set]) => [...set].map((bare) => [fileOf(idInLocale(bare, locale)), idInLocale(bare, locale)]))
	);
	/** Work for the threads: each item with the key of its cached result. */
	const work = [];
	for (const file of htmlFiles(DIST)) {
		if (file === '404.html' || expectedHtml.has(file)) continue;
		if (!fallbackHtml.has(file)) {
			fail(file, 'HTML page without a content entry');
			continue;
		}
		work.push({ item: { task: 'fallback', file }, key: hash(code, 'fallback', file, readFileSync(join(DIST, file))) });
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
	const htmlHash = new Map();
	const present = pages.filter(({ id }) => {
		if (!existsSync(join(DIST, fileOf(id)))) {
			fail(id, `missing HTML page ${fileOf(id)}`);
			return false;
		}
		if (!existsSync(join(DIST, mdPath(id).slice(1)))) {
			fail(id, `missing Markdown twin ${mdPath(id).slice(1)}`);
			return false;
		}
		htmlHash.set(id, fileHash(join(DIST, fileOf(id))));
		return true;
	});
	for (const { id, data, body } of present) {
		const out = [];
		own.set(id, out);
		const failHere = (page, message) => out.push(`${page}: ${message}`);
		const md = readTwin(id);

		// 1. Pairing, 7. Bundles
		if (!llmsTxt.get(localeOf(id)).includes(SITE + mdPath(id))) failHere(id, `Markdown twin not listed in ${llmsPath(localeOf(id))}`);
		if (!listedTwins.has(SITE + mdPath(id))) failHere(id, 'page not listed in index.json');
		for (const set of ['full', 'small']) {
			for (const t of [data.description, data.caveat]) {
				if (!inBundle(localeOf(id), set, normalize(String(t)))) failHere(id, `answer or caveat missing from ${bundlePath(localeOf(id), set)}`);
			}
		}

		// 2. Clean Markdown
		const mdProse = md.replace(/^```[^\n]*\n[\s\S]*?^```/gm, '').replace(/`[^`\n]*`/g, '');
		// An escaped \< is text (game text such as \<MARTHE 월간지\>), not a tag.
		if (/(?<!\\)<[A-Z][A-Za-z]*[\s/>]/.test(mdProse)) failHere(id, 'JSX component tag in Markdown twin');
		if (/^import\s.+from\s/m.test(mdProse)) failHere(id, 'MDX import in Markdown twin');
		if (/^:::/m.test(mdProse)) failHere(id, '`:::` directive in Markdown twin');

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
		const mdHead = normalize(md.slice(0, LIMIT));
		for (const [name, text] of [
			['answer', data.description],
			['scope', data.appliesTo],
			['caveat', data.caveat],
		]) {
			if (!mdHead.includes(normalize(String(text)))) failHere(id, `${name} not within the first ${LIMIT} characters of the Markdown twin`);
		}

		// 6. Language parity
		const mine = localeOf(id);
		// Links stay inside the page's language and never lead to a page that language lacks.
		for (const path of internalLinks(body).filter((path) => !isFile(path))) {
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
			const twin = byId.get(otherId).data;
			const same = (a, b) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null);
			if (!same(data.lastVerified, twin.lastVerified)) failHere(id, `lastVerified differs from ${otherId}`);
			if (!same(data.effectiveDate, twin.effectiveDate)) failHere(id, `effectiveDate differs from ${otherId}`);
			// The page title in one language is an alias in the other, so compare the whole set of names.
			const names = (d) => (d.aliases ? [d.title, ...d.aliases].map(String).sort() : null);
			if (Boolean(data.aliases) !== Boolean(twin.aliases)) failHere(id, `aliases present in only one of ${id} and ${otherId}`);
			else if (data.aliases && !same(names(data), names(twin))) failHere(id, `title and aliases do not name the same set as ${otherId}`);
			if (!same(data.sources?.map((s) => s.url), twin.sources?.map((s) => s.url))) failHere(id, `source URLs differ from ${otherId}`);
			const otherMd = readTwin(otherId);
			if (!same(codeBlocks(md), codeBlocks(otherMd))) failHere(id, `code blocks differ from ${otherId}`);
			if (headings(md).length !== headings(otherMd).length) failHere(id, `number of headings differs from ${otherId}`);
			// The same link targets, except links to pages that either language lacks.
			const lacking = (bare) => isPending(bare, mine) || isPending(bare, other);
			const targets = (pageId) => [...linkTargets(byId.get(pageId).body)].filter((t) => !lacking(t)).sort();
			const a = targets(id);
			const b = targets(otherId);
			if (!same(a, b)) {
				failHere(id, `link targets differ from ${otherId}: only here ${a.filter((t) => !b.includes(t)).join(' ') || '-'}; only there ${b.filter((t) => !a.includes(t)).join(' ') || '-'}`);
			}
		}

		// A home page's check reads the pages of its language that it links.
		const mineIds = isHome(id) ? pages.filter((p) => p.id !== id && localeOf(p.id) === mine).map((p) => p.id) : [];
		const records = recordPages.has(id);
		work.push({
			item: { task: 'page', id, data, mine: mineIds, records },
			key: hash(code, 'page', id, data, SECTIONS, records, htmlHash.get(id), md, recordHash(id), mineIds.map((other) => [other, htmlHash.get(other)])),
		});
	}
	// Checks 15-18 on a page they read that has no page check above.
	const checked = new Set(present.map((p) => p.id));
	for (const id of recordPages) {
		if (checked.has(id)) continue;
		work.push({ item: { task: 'records', id }, key: hash(code, 'records', id, fileHash(join(DIST, fileOf(id))), recordHash(id)) });
	}
	work.push({ item: { task: 'notFound' }, key: hash(code, 'notFound', readFileSync(join(DIST, '404.html'))) });

	const todo = work.filter((w) => !cache.has(w.key));
	const results = await runPool(new URL(import.meta.url), 'check-dist', todo.map((w) => w.item));
	todo.forEach((w, n) => cache.set(w.key, results[n]));
	const fresh = new Map(todo.map((w, n) => [w, results[n]]));
	const resultOf = (w) => (fresh.has(w) ? fresh.get(w) : cache.get(w.key));
	const heads = new Map();
	for (const w of work) {
		const result = resultOf(w);
		if (w.item.task === 'page') {
			failures.push(...own.get(w.item.id), ...result.failures);
			heads.set(w.item.id, result.head);
		} else failures.push(...result.failures);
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
	const proseError = await proseDone;
	if (proseError) throw proseError;
	failures.push(...prose);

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
