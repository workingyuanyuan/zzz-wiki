// Site settings for scripts/prose-review.mjs (the prose ledger).
//
// - derived: locales a script writes from another (Simplified Chinese from Traditional);
//   their prose is the source locale's, converted, and is read there.
// - skip(path, lang): text a page shows as its source gives it. The agents' introductions and Agent Records are in
//   blockquotes, which prose-review.mjs leaves out already; the titles of the official video posts,
//   which an agent page links as its edition gives them (records/agents.json, pipeline/news.py), are
//   skipped here, and so are the names read from HoYoWiki (records/hoyowiki.json): skill, Mindscape Cinema,
//   material and enemy names (the promotion material page's seal names and the skill material page's item names included)
//   and the multiplier row labels,
//   which the pages give as each edition writes them.

import { readFileSync, existsSync } from 'node:fs';

const AGENTS = JSON.parse(readFileSync(new URL('../records/agents.json', import.meta.url), 'utf8'));
const KEY = { 'zh-tw': 'zh-tw', 'zh-cn': 'zh-cn', ja: 'ja', ko: 'ko' };
const HW_FILE = new URL('../records/hoyowiki.json', import.meta.url);
const HW = existsSync(HW_FILE) ? JSON.parse(readFileSync(HW_FILE, 'utf8')) : null;
// Every name HoYoWiki gives for one agent, or for the enemy list, in one edition.
const hwNames = (slug, k) => {
	if (!HW) return [];
	if (!slug) return HW.enemies.map((e) => e.name[k]).filter(Boolean);
	const r = Object.values(HW.agents).find((a) => a.slug === slug);
	if (!r) return [];
	const skills = Object.values(r.skills).flatMap((g) => g[k] ?? []);
	const items = r.promotion ? HW.promotion[r.promotion].steps.map((st) => st.item[k]).filter(Boolean) : [];
	const mult = (r.multipliers ?? []).flatMap((b) => [b.name[k] ?? b.name.en, ...b.rows.map((row) => row.label[k] ?? row.label.en)]);
	const mats = Object.values(r.materials ?? {}).flatMap((steps) => (steps ?? []).flatMap((st) => st.items.map(([e]) => HW.items[e][k] ?? HW.items[e].en)));
	return [...skills, ...(r.mindscapes[k] ?? []).filter(Boolean), ...items, ...mult, ...mats];
};

export default {
	derived: ['zh-cn'],
	skip(path) {
		const e = String(path).match(/^(?:(zh-tw|zh-cn|ja|ko)\/)?enemies\/?$/);
		if (e) return hwNames(null, KEY[e[1]] ?? 'en');
		const mt = String(path).match(/^(?:(zh-tw|zh-cn|ja|ko)\/)?materials\/?$/);
		if (mt && HW) return Object.values(HW.promotion).flatMap((g) => g.steps.map((st) => st.item[KEY[mt[1]] ?? 'en'] ?? st.item.en));
		const sm = String(path).match(/^(?:(zh-tw|zh-cn|ja|ko)\/)?skill-materials\/?$/);
		if (sm && HW) return Object.values(HW.items).filter((n) => n.en !== 'Denny').map((n) => n[KEY[sm[1]] ?? 'en'] ?? n.en);
		const m = String(path).match(/^(?:(zh-tw|zh-cn|ja|ko)\/)?agents\/([a-z0-9-]+)\/?$/);
		const agent = m && AGENTS.find((a) => a.slug === m[2]);
		const k = m ? KEY[m[1]] ?? 'en' : 'en';
		return agent ? [...agent.videos.map((v) => v.title[k]), ...hwNames(agent.slug, k)] : [];
	},
};
