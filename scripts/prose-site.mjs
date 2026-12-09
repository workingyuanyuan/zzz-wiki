// Site settings for scripts/prose-review.mjs (the prose ledger).
//
// - derived: locales a script writes from another (Simplified Chinese from Traditional);
//   their prose is the source locale's, converted, and is read there.
// - skip(path, lang): text a page shows as its source gives it. The agents' introductions are in
//   blockquotes, which prose-review.mjs leaves out already; the titles of the official video posts,
//   which an agent page links as its edition gives them (records/agents.json, pipeline/news.py), are
//   skipped here.

import { readFileSync } from 'node:fs';

const AGENTS = JSON.parse(readFileSync(new URL('../records/agents.json', import.meta.url), 'utf8'));
const KEY = { 'zh-tw': 'zh-tw', 'zh-cn': 'zh-cn', ja: 'ja', ko: 'ko' };

export default {
	derived: ['zh-cn'],
	skip(path) {
		const m = String(path).match(/^(?:(zh-tw|zh-cn|ja|ko)\/)?agents\/([a-z0-9-]+)\/?$/);
		const agent = m && AGENTS.find((a) => a.slug === m[2]);
		return agent ? agent.videos.map((v) => v.title[KEY[m[1]] ?? 'en']) : [];
	},
};
