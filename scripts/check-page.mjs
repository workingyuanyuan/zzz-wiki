// The checks of check-dist.mjs that parse a built page's HTML, one function per kind of work.
// They run in the threads of check-pool.mjs, and check-dist.mjs keeps their results under a hash of
// what they read and of the code they run (codeHash), so only what a page's own check needs belongs
// here: a check that compares pages, or reads llms.txt or the index, goes in check-dist.mjs. A file
// read here that is not in the key of its result would leave a stale verdict.

import { readFileSync, existsSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';
import { SITE, BASE, LOCALES, localeOf, bareId, idInLocale, htmlPath, mdPath, llmsPath, withBase } from '../src/lib/site.mjs';
import { headFacts } from './check-found.mjs';
import { checkHeaderAndOutputs, checkSelfReference, checkOpening, checkFootnotes, checkCommunity } from './check-page-text.mjs';
import { bodyOf } from '../src/lib/content-index.mjs';
import { hash, sidebarText, sidebarUnread, readTo } from './check-pool.mjs';

const ROOT = fileURLToPath(new URL('../', import.meta.url));
const DIST = fileURLToPath(new URL('../dist/', import.meta.url));
export const LIMIT = 5000;

/** Marks in a page's problems for those that check-dist.mjs finds, since they need more than the page. */
export const HEAD_TEXT = { find: 'head text' };
export const REACH = { find: 'reach' };
export const COMMUNITY = { find: 'community' };

/** Text the skin draws with CSS `content`, which may not be in the text of a page (check 5). */
export const DECORATION = [
	['footnote back-link glyph', /↩/],
	// Add a pattern here for every piece of text the skin draws with CSS `content`.
	['double slash before a section name', /(^|\s)\/\/\s?\S/],
];

const read = (path) => readFileSync(join(DIST, path), 'utf8');
export const fileOf = (id) => (htmlPath(id) + 'index.html').slice(1);
export const isHome = (id) => id === 'index' || LOCALES.some((l) => l.dir === id);
export const isCommunity = (id) => /^community(\/|$)/.test(bareId(id));
export const normalize = (text) => text.replace(/\s+/g, ' ').trim();
/** A record file below the site's root, parsed. */
export const json = (rel) => JSON.parse(readFileSync(join(ROOT, rel), 'utf8'));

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

/** The records the page side of checks 15-18 reads for a page, as paths below the site's root: the key
 * of the page's result holds them. */
export function recordsOf(id) {
	const bare = bareId(id);
	if (/^agents\/[^/]+$/.test(bare)) return ['records/agents.json', 'records/hoyowiki.json'];
	if (bare === 'drive-discs' || bare === 'versions/1-0') return ['records/launch-discs.json', 'records/drive-discs.json'];
	if (bare === 'enemies' || bare === 'materials') return ['records/hoyowiki.json', 'records/terms.json'];
	if (bare === 'skill-materials') return ['records/hoyowiki.json', 'records/terms.json', 'records/agents.json'];
	return [];
}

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
export const KEY = { '': 'en', 'zh-tw': 'zh-tw', 'zh-cn': 'zh-cn', ja: 'ja', ko: 'ko' };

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
 * frontmatter, the sidebar sections and the records of checks 15-18 (`records`: whether the page has
 * any): the cache key covers exactly these, less the sidebar, of which only the text is read, by
 * `HEAD_TEXT` and by the patterns of DECORATION.
 * `split`: whether the page has a sidebar that its key leaves out (pageParts). `prose`: the page as
 * the prose ledger knows it, when `rawUnits` is to read its units as well, from the same parse.
 *
 * Returns the problems, in order, with a mark where check-dist.mjs puts those it finds from
 * the whole site; the <head> facts for check-found; `to` and `own`, how far into its text the
 * answer, scope and caveat come (readTo); `links`, the site's pages linked within the first 5,000 characters an extractor returns; and
 * `sidebar`, true when what the extractor keeps can depend on the sidebar.
 */
export function checkPageHtml({ id, data, sections, records, split, prose }, rawUnits) {
	const out = [];
	const fail = (page, message) => out.push(`${page}: ${message}`);
	const { Readability, turndown } = loadParser();
	const md = read(mdPath(id).slice(1));
	const html = read(fileOf(id));
	const dom = jsdom(html, { url: SITE + htmlPath(id) });
	const doc = dom.window.document;
	const head = headFacts(doc.head);
	// Read first: the checks below change the document.
	const units = prose && rawUnits(doc, prose);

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
	// Readability changes the document it reads: it reads a copy made before anything is removed.
	const pristine = doc.cloneNode(true);
	// Worst case for HTML: a fetch tool that keeps the whole body, navigation included.
	for (const el of doc.querySelectorAll('script, style, template, svg')) el.remove();
	const reached = readTo(doc, required(data).map(([, text]) => text), split);
	out.push(HEAD_TEXT);

	// 4. Equivalence, on the article that a readability-style extractor keeps.
	const reader = new Readability(pristine);
	const article = reader.parse();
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
	const kept = turndown.turndown(article?.content ?? '');
	const keptHeadings = article ? headings(kept)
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
		out.push(REACH);
	}

	// Header, page notes and page text (scripts/check-page-text.mjs): the header links the
	// sections in the sidebar's order, the page notes link the twin, llms.txt and index.json,
	// and no text in <main> is about the site or the page.
	checkHeaderAndOutputs(doc, id, fail, {
		sections: sections.map((s) => withBase(htmlPath(idInLocale(s, localeOf(id))))),
		outputs: [withBase(mdPath(id)), withBase(llmsPath(localeOf(id))), withBase('/index.json')],
	});
	checkSelfReference(doc, id, fail);
	checkOpening(doc, id, fail);
	checkFootnotes(doc, id, fail, (data.sources || []).map((s) => s.url.replace(/\/$/, '')));
	if (isCommunity(id)) out.push(COMMUNITY);

	// 5. No decoration leak into extracted text.
	const visible = normalize(doc.body.textContent);
	for (const [name, pattern] of DECORATION) {
		if (pattern.test(visible)) fail(id, `decoration leaked into page text: ${name}`);
	}
	// The skin draws a double slash before each section heading. It may not be typed into one.
	for (const h of doc.querySelectorAll('main h1, main h2, main h3')) {
		if (/^\/\//.test(h.textContent.trim())) fail(id, `decoration typed into a heading: ${h.textContent.trim().slice(0, 40)}`);
	}

	const sidebar = split && !sidebarUnread(reader, doc);
	closeWindows();
	const linked = [...kept.slice(0, LIMIT).matchAll(/\(([^()]*)\)/g)].map(([, to]) => sitePath(to)).filter(Boolean);
	return { failures: out, head, ...reached, links: [...new Set(linked)], ...(sidebar ? { sidebar } : {}), ...(units ? { units } : {}) };
}

/** The path below the site's address that a link leads to, or null when it leaves the site. */
function sitePath(href) {
	if (href.startsWith(SITE + '/')) return href.slice(SITE.length);
	return href.startsWith(BASE + '/') ? href.slice(BASE.length) : null;
}

/** Prose of a Markdown body: code blocks removed. */
const proseOf = (body) => body.replace(/^```[^\n]*\n[\s\S]*?^```/gm, '');

/**
 * What the checks read of a page's Markdown: the source below its frontmatter (`file`) and the twin.
 * Returns the problems of check 2 and of check 3 on the twin; `links`, the internal link paths of the
 * source outside code, in order; `code` and `headings`, a hash of the twin's fenced code blocks and
 * the number of its headings, to compare with the other languages.
 */
export function readMarkdown({ id, data, file }) {
	const md = read(mdPath(id).slice(1));
	const body = bodyOf(readFileSync(file, 'utf8'));
	const unclean = [];
	const mdProse = proseOf(md).replace(/`[^`\n]*`/g, '');
	// An escaped \< is text (game text such as \<MARTHE 월간지\>), not a tag.
	if (/(?<!\\)<[A-Z][A-Za-z]*[\s/>]/.test(mdProse)) unclean.push(`${id}: JSX component tag in Markdown twin`);
	if (/^import\s.+from\s/m.test(mdProse)) unclean.push(`${id}: MDX import in Markdown twin`);
	if (/^:::/m.test(mdProse)) unclean.push(`${id}: \`:::\` directive in Markdown twin`);
	const mdHead = normalize(md.slice(0, LIMIT));
	return {
		unclean,
		late: required(data).filter(([, text]) => !mdHead.includes(text)).map(([name]) => `${id}: ${name} not within the first ${LIMIT} characters of the Markdown twin`),
		links: [...proseOf(body).matchAll(/\]\((\/[^)\s#]*)/g)].map((m) => m[1]),
		code: hash(codeBlocks(md)),
		headings: headings(md).length,
		length: md.length,
	};
}

/** The community section (../COMMUNITY.md): every judgment links its source or names one its h2 section linked. It has a
 * key of its own, because its rules change more often than the others and few pages are under it. */
export function checkCommunityPage({ id, sources }) {
	const out = [];
	const doc = jsdom(read(fileOf(id)), { url: SITE + htmlPath(id) }).window.document;
	for (const el of doc.querySelectorAll('script, style, template, svg')) el.remove();
	checkCommunity(doc, id, (page, message) => out.push(`${page}: ${message}`), sources.map((url) => url.replace(/\/$/, '')));
	closeWindows();
	return { failures: out };
}

/** What the first 5,000 characters of a page must hold (check 3). */
export const required = (data) => [
	['answer', data.description],
	['scope', data.appliesTo],
	['caveat', data.caveat],
].map(([name, text]) => [name, normalize(String(text))]);

/** Check 3 on the HTML, for a page where readTo does not settle it: the first characters of the whole body. */
export function checkHeadText({ id, data }) {
	const doc = jsdom(read(fileOf(id)), { url: SITE + htmlPath(id) }).window.document;
	for (const el of doc.querySelectorAll('script, style, template, svg')) el.remove();
	const bodyHead = normalize(doc.body.textContent).slice(0, LIMIT);
	closeWindows();
	return { failures: required(data).filter(([, text]) => !bodyHead.includes(text)).map(([name]) => `${id}: ${name} not within the first ${LIMIT} characters of the full HTML text`) };
}

/** The text of a sidebar (pageParts). */
export const readSidebar = ({ sidebar }) => sidebarText(loadParser().JSDOM, sidebar);

/** Checks 15-18 on a page that has no page check of its own (a page without a Markdown twin). */
export function checkRecordsOnly({ id }) {
	const out = [];
	recordChecks(jsdom(read(fileOf(id))).window.document, id, (page, message) => out.push(`${page}: ${message}`));
	closeWindows();
	return { failures: out };
}

// A Starlight English fallback at the address of a pending page is not a page of its language:
// noindex, no hreflang, no JSON-LD, not searched.
export function checkFallback({ file }) {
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
export function checkNotFound() {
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

/** What a thread of check-dist.mjs runs, by the name of the work. */
export const TASKS = { page: checkPageHtml, markdown: readMarkdown, community: checkCommunityPage, headText: checkHeadText, sidebar: readSidebar, records: checkRecordsOnly, fallback: checkFallback, notFound: checkNotFound };
