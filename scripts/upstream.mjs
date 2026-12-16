// Compares the sources of this site with what its pages were written from.
// upstream/README.md says what is watched, what each line of the report means and how to
// update the pages.
//
//   pnpm upstream            report. Exit 0: no difference. 1: differences. 2: the check could not be made
//   pnpm upstream --write    also record the notices seen, the fingerprints of the cited notices and
//                            the Signal Search channels in upstream/manifest.json (exit 0 whatever it reports)
//
// A line whose `kind: id` is a key of upstream/held.json is printed as `held: <line> — <reason>`,
// does not count as a difference, and --write does not record its notice (upstream/README.md).
//
// A line names only a notice id, a channel id, a commit or one of our pages: never a title, which
// can name an entry that is not released (AGENTS.md, Decisions).
//
// Eight things are watched:
//
//   1. The official announcement list (content API channel 296, Traditional Chinese edition, whose
//      titles classify a notice as pipeline/list_notices.py does), newest first: a new version or
//      banner notice is a difference, any other new notice a note.
//   2. The text of the official notices that the pages cite from the current version on (the
//      earliest notice of the newest version in records/notices.json): a SHA-256 of the English edition.
//   3. The Enka.Network store (store/zzz/ of EnkaNetwork/API-docs): a commit after the one in
//      records/pins.json.
//   4. The official Signal Search details (gacha/list.json): a channel id not in the manifest.
//   5. Dates in each page's caveat that were in the future when the page was verified and are
//      past now. This needs no network.
//   6. The items of the Bangboo channel (gacha type 5001): an id that records/bangboo.json lacks,
//      holds with another rank, or holds and the channel no longer lists.
//   7. The character list (content API channel 287) in the five editions the agent pages quote:
//      an introduction or line that differs from records/agents.json.
//   8. The news channel (content API channel 295, English edition), the newest 100 posts: a
//      "Happy Birthday", Character Demo, Agent Combat Intel or Agent Record post of a released agent
//      that records/agents.json does not cite, and an Agent Record whose English text differs from
//      the record (pipeline/news.py reads them).

import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync, readdirSync, existsSync, mkdirSync } from 'node:fs';
import { dirname, join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = fileURLToPath(new URL('..', import.meta.url));
const DOCS = join(ROOT, 'src/content/docs');
const MANIFEST = join(ROOT, 'upstream/manifest.json');
const HELD = join(ROOT, 'upstream/held.json');
const write = process.argv.includes('--write');

const CONTENT = 'https://sg-public-api-static.hoyoverse.com/content_v2_user/app/3e9196a4b9274bd7';
const ANNOUNCEMENTS = 296;
const CHARACTERS = 287;
const NEWS = 295;
// As pipeline/news.py reads the English titles.
const BIRTHDAY_TITLE = /^Happy Birthday,?\s+(.+?)\s*[|丨｜]/;
const VIDEO_TITLES = [/\| Zenless Zone Zero (.+?) Character Demo$/, /^([^|]+?) Character Demo\b/, /^Agent Combat Intel: (.+?) \|/];
const RECORD_TITLE = /Agent Record\s*[|｜]\s*(.+?)$/;
const NEWS_ALIASES = { "xiao'guang": 'ye-shunguang' };
// pipeline/news.py UNTIED: no official post ties the name to an agent.
const NEWS_UNTIED = new Set(['silver soldier - anby']);
// Record key -> edition of the character list (pipeline/build_entities.py INTRO_EDITIONS).
const INTRO_EDITIONS = { en: 'en-us', 'zh-tw': 'zh-tw', 'zh-cn': 'zh-cn', ja: 'ja-jp', ko: 'ko-kr' };
const LIST_PAGES = 3;
const PAGE_SIZE = 50;
const NOTICE_URL = /^https:\/\/zenless\.hoyoverse\.com\/en-us\/news\/(\d+)$/;
const GACHA = 'https://operation-webstatic.hoyoverse.com/gacha_info/nap/prod_gf_jp';
const BANGBOO_CHANNEL = 5001;
const ENKA_COMMITS = 'https://api.github.com/repos/EnkaNetwork/API-docs/commits?path=store/zzz&per_page=1';
// As pipeline/list_notices.py classifies the Traditional Chinese titles.
const VERSION_TITLE = /^(\d+\.\d+)版本(「[^」]+」)?更新(公告|說明)$/;
const BANNER_TITLE = /調頻(說明|活動)|调频说明|限時頻道|獨家重映|音擎迴響/;
const LANGUAGE_DIRS = new Set(['zh-tw', 'zh-cn', 'ja', 'ko']);
// A plain client name, without personal details (see the root AGENTS.md). The content API wants the site as referer.
const HEADERS = { 'user-agent': 'Mozilla/5.0 (compatible; docs-site-upstream-check)', referer: 'https://zenless.hoyoverse.com/' };

/** The key a line is held by: its kind and id, the first two fields. */
const keyOf = (line) => line.split(': ').slice(0, 2).join(': ');
const fingerprint = (text) => ({ sha256: createHash('sha256').update(text).digest('hex'), characters: text.length });
const day = (value) => (value instanceof Date ? value.toISOString().slice(0, 10) : String(value ?? ''));
const noticeUrl = (id) => `https://zenless.hoyoverse.com/en-us/news/${id}`;

/** Fetches a URL as text. Returns null for a 404, throws for any other failure; tries once more after a network error or a 5xx. */
async function request(url, headers = HEADERS, tries = 2) {
	let res;
	let body;
	try {
		res = await fetch(url, { headers, signal: AbortSignal.timeout(30_000) });
		if (res.ok) body = await res.text();
	} catch (error) {
		if (tries > 1) return retry(url, headers, tries);
		throw new Error(`${url}: ${error.cause?.code ?? error.name}`);
	}
	if (res.status === 404) return null;
	if (res.status >= 500 && tries > 1) return retry(url, headers, tries);
	if (!res.ok) throw new Error(`${url}: HTTP ${res.status}`);
	return body ?? '';
}
async function retry(url, headers, tries) {
	await new Promise((resolve) => setTimeout(resolve, 5_000));
	return request(url, headers, tries - 1);
}

/** The content API's data, or throws when it answers with an error code. */
async function content(path) {
	const text = await request(`${CONTENT}/${path}`);
	if (text === null) throw new Error(`${path}: 404`);
	const json = JSON.parse(text);
	if (json.retcode !== 0) throw new Error(`${path}: retcode ${json.retcode} ${json.message ?? ''}`.trim());
	return json.data;
}

/** The English pages: id (`agents/ellen`) and frontmatter. */
function englishPages(YAML) {
	const pages = [];
	const walk = (dir) => {
		for (const entry of readdirSync(dir, { withFileTypes: true })) {
			const path = join(dir, entry.name);
			if (entry.isDirectory()) {
				if (dir !== DOCS || !LANGUAGE_DIRS.has(entry.name)) walk(path);
			} else if (entry.name.endsWith('.md')) {
				const text = readFileSync(path, 'utf8');
				const match = text.match(/^---\n([\s\S]*?)\n---/);
				if (!match) throw new Error(`${relative(ROOT, path)}: no frontmatter`);
				pages.push({ id: relative(DOCS, path).replace(/\.md$/, ''), data: YAML.parse(match[1]) });
			}
		}
	};
	walk(DOCS);
	return pages.sort((a, b) => a.id.localeCompare(b.id));
}

/** Dates in a caveat with their time, as a moment in UTC+8. A date without a time counts from the end of that day. */
function caveatMoments(caveat) {
	return [...String(caveat ?? '').matchAll(/(\d{4}-\d{2}-\d{2})(?: (?:at )?(\d{2}:\d{2}))?/g)].map(([text, date, time]) => ({
		text,
		date,
		at: Date.parse(`${date}T${time ?? '23:59'}:00+08:00`),
	}));
}

const readJson = (rel) => JSON.parse(readFileSync(join(ROOT, rel), 'utf8'));

async function main() {
	// Imported here, so that a failure to load it is "check not made" (exit 2), not exit 1.
	const YAML = (await import('yaml')).default;
	if (!write && !existsSync(MANIFEST)) throw new Error('upstream/manifest.json is missing; run --write once the pages agree with the sources');
	const old = existsSync(MANIFEST) ? JSON.parse(readFileSync(MANIFEST, 'utf8')) : {};
	const oldNotices = old.notices ?? [];
	const oldCited = old.cited ?? {};
	const oldGacha = old.gacha ?? [];
	const held = existsSync(HELD) ? JSON.parse(readFileSync(HELD, 'utf8')) : {};
	// The ids of held lines: --write leaves their notices, fingerprints and channels as they were.
	const heldIds = new Set(Object.keys(held).map((key) => key.split(': ')[1]));

	const pages = englishPages(YAML);
	const differences = [];
	const notes = [];
	const failures = [];

	// 5. Caveat dates. First, because it needs no network.
	// UPSTREAM_NOW (an ISO date and time) stands in for the present, to test this check.
	const now = process.env.UPSTREAM_NOW ? Date.parse(process.env.UPSTREAM_NOW) : Date.now();
	if (Number.isNaN(now)) throw new Error('UPSTREAM_NOW is not a date');
	for (const { id, data } of pages) {
		const verified = day(data.lastVerified);
		for (const moment of caveatMoments(data.caveat)) {
			if (moment.date > verified && moment.at < now) differences.push(`caveat date passed: ${id}: ${moment.text}`);
		}
	}

	// What the pages cite.
	// Posts of the news channel (birthdays, videos, Agent Records) are watched by 8, not as notices.
	const newsPosts = new Set(readJson('records/agents.json').flatMap((a) => [...(a.birthday?.posts ?? []), ...(a.birthday?.alias_post ? [a.birthday.alias_post] : []), ...a.videos, ...(a.record ? [a.record] : [])]).map((p) => String(p.id)));
	const citedBy = new Map();
	for (const { id, data } of pages) {
		for (const { url } of data.sources ?? []) {
			const m = String(url).match(NOTICE_URL);
			if (m && !newsPosts.has(m[1])) citedBy.set(m[1], [...(citedBy.get(m[1]) ?? []), id]);
		}
	}
	const versions = readJson('records/versions.json');
	const current = versions[versions.length - 1];
	const noticeList = readJson('records/notices.json');
	const published = new Map(noticeList.map((n) => [String(n.id), n.published]));
	// The current version starts at its earliest notice: the banner notice comes out before the update.
	const since = noticeList.filter((n) => n.version === current.version).map((n) => n.published).sort()[0];
	if (!since) throw new Error(`version ${current.version}: no notice of it in records/notices.json`);

	// 1. The announcement list, newest first by its shown time. An edited notice can move back to
	// the top, so a known notice does not end the reading: a page does when every notice on it is
	// known or older than the oldest notice recorded (`floor`). Without a manifest, --write reads
	// up to the page that holds the current version's notice and records every notice read.
	const known = new Set([...oldNotices.map((n) => String(n.id)), ...citedBy.keys(), ...published.keys()]);
	const floor = oldNotices.map((n) => n.published).sort()[0] ?? since;
	const read = [];
	const seen = [];
	try {
		let done = false;
		for (let n = 1; n <= LIST_PAGES && !done; n++) {
			const data = await content(`getContentList?iPageSize=${PAGE_SIZE}&iPage=${n}&sLangKey=zh-tw&iChanId=${ANNOUNCEMENTS}`);
			const items = (data.list ?? []).map((x) => ({ id: String(x.iInfoId), published: x.dtStartTime, title: String(x.sTitle).trim() }));
			if (items.length === 0) throw new Error(`announcement list page ${n}: no notices found`);
			read.push(...items);
			const fresh = items.filter((item) => !known.has(item.id) && item.published >= floor);
			seen.push(...fresh);
			done = fresh.length === 0 || items.some((item) => item.published < floor);
		}
		if (!done) throw new Error(`the announcement list did not reach known notices in ${LIST_PAGES} pages`);
		const community = existsSync(join(ROOT, 'records/community/sources.json'));
		for (const item of seen) {
			const line = `${item.id}: published ${item.published} (UTC+8), ${noticeUrl(item.id)}`;
			if (VERSION_TITLE.test(item.title)) {
				differences.push(`new version notice: ${line}`);
				if (community) {
					// The community section holds the newest version's guides (../COMMUNITY.md): look for new ones.
					const vs = [...new Set(readJson('records/community/sources.json').sources.map((s) => s.version))].sort();
					differences.push(`community section may be old: ${item.id}: its guides are for ${vs.join(', ')}; look for guides of the new version (community/)`);
				}
			} else if (BANNER_TITLE.test(item.title)) differences.push(`new banner notice: ${line}`);
			else notes.push(`note: new notice: ${line}`);
		}
	} catch (error) {
		failures.push(error.message);
	}

	// 2. The cited notices of the current version.
	const cited = {};
	for (const [id, ids] of citedBy) {
		const at = published.get(id);
		if (at && at < since) continue;
		try {
			const by = `cited by ${ids.join(', ')}`;
			let data = null;
			try {
				data = await content(`getContent?iInfoId=${id}&sLangKey=en-us`);
			} catch (error) {
				if (!/retcode/.test(error.message)) throw error;
			}
			if (!data || !data.sContent) {
				differences.push(`cited notice gone: ${id}: ${noticeUrl(id)}, ${by}`);
				continue;
			}
			cited[id] = fingerprint(String(data.sContent));
			if (!oldCited[id]) differences.push(`not in the manifest: ${id}: ${noticeUrl(id)}, ${by}`);
			else if (oldCited[id].sha256 !== cited[id].sha256) differences.push(`cited notice changed: ${id}: ${noticeUrl(id)}, ${by}`);
		} catch (error) {
			failures.push(error.message);
		}
	}

	// 3. The Enka store.
	const pin = readJson('records/pins.json').enka;
	try {
		const headers = { 'user-agent': HEADERS['user-agent'], accept: 'application/vnd.github+json' };
		if (process.env.GITHUB_TOKEN) headers.authorization = `Bearer ${process.env.GITHUB_TOKEN}`;
		const text = await request(ENKA_COMMITS, headers);
		const [latest] = JSON.parse(text ?? '[]');
		if (!latest?.sha) throw new Error('EnkaNetwork/API-docs: no commit for store/zzz');
		if (latest.sha !== pin.commit_full && latest.sha !== pin.commit) {
			differences.push(`new game data: ${latest.sha.slice(0, 12)}: store/zzz changed on ${day(latest.commit?.committer?.date).slice(0, 10)}; the pages use ${pin.commit.slice(0, 12)} (game version ${pin.game_version})`);
		}
	} catch (error) {
		failures.push(error.message);
	}

	// 4. The Signal Search channels.
	let gacha = [];
	try {
		const text = await request(`${GACHA}/gacha/list.json`);
		if (text === null) throw new Error('gacha/list.json: 404');
		gacha = JSON.parse(text).data.list.map((g) => ({ id: g.gacha_id, type: g.gacha_type, begin: g.begin_time }));
		const knownGacha = new Set(oldGacha.map((g) => g.id));
		for (const g of gacha) {
			if (!knownGacha.has(g.id)) differences.push(`new channel details: ${g.id}: channel type ${g.type}, open from ${g.begin} (systems/signal-search)`);
		}
	} catch (error) {
		failures.push(error.message);
	}

	// 6. The Bangboo channel's items against records/bangboo.json. A line names the item id only.
	try {
		const channel = gacha.find((g) => g.type === BANGBOO_CHANNEL);
		if (!channel) throw new Error(`gacha/list.json: no channel of type ${BANGBOO_CHANNEL}`);
		const text = await request(`${GACHA}/${channel.id}/en-us.json`);
		if (text === null) throw new Error(`${channel.id}/en-us.json: 404`);
		const details = JSON.parse(text);
		const data = details.data ?? details;
		const live = new Map([...(data.items_pet_star_5 ?? []).map((i) => [i.origin_item_id, 'S']), ...(data.items_pet_star_4 ?? []).map((i) => [i.origin_item_id, 'A'])]);
		const recorded = new Map(readJson('records/bangboo.json').entries.filter((b) => b.id != null).map((b) => [b.id, b.rank]));
		for (const [id, rank] of live) {
			if (!recorded.has(id)) differences.push(`new Bangboo: ${id}: ${rank}-Rank item of the Bangboo channel, not in records/bangboo.json (bangboo)`);
			else if (recorded.get(id) !== rank) differences.push(`Bangboo rank changed: ${id}: ${recorded.get(id)} in records/bangboo.json, ${rank} in the channel (bangboo)`);
		}
		for (const id of recorded.keys()) if (!live.has(id)) differences.push(`Bangboo left the channel: ${id}: in records/bangboo.json, not in the channel (bangboo)`);
	} catch (error) {
		failures.push(error.message);
	}

	// 7. The agents' introductions and lines against records/agents.json. A line names our page only.
	try {
		const agents = readJson('records/agents.json').filter((a) => a.intro);
		for (const [key, edition] of Object.entries(INTRO_EDITIONS)) {
			const list = [];
			for (let n = 1; ; n++) {
				const data = await content(`getContentList?iPageSize=100&iPage=${n}&sLangKey=${edition}&iChanId=${CHARACTERS}`);
				list.push(...data.list);
				if (data.list.length < 100) break;
			}
			const byId = new Map(list.map((x) => [x.iInfoId, x]));
			for (const a of agents) {
				const x = byId.get(a.art?.official_id);
				const line = x ? (JSON.parse(x.sExt)['chara-line'] ?? '').trim() : null;
				if (!x) differences.push(`introduction gone: agents/${a.slug}: ${edition} edition of the character list (agents/${a.slug})`);
				else if (x.sContent !== a.intro[key].html || line !== a.intro[key].line) differences.push(`introduction changed: agents/${a.slug}: ${edition} edition (agents/${a.slug})`);
			}
		}
	} catch (error) {
		failures.push(error.message);
	}

	// 8. New birthday, video and Agent Record posts of released agents, and changed Agent Records.
	//    A line names the post id and our page only.
	try {
		const agents = readJson('records/agents.json');
		const cited = new Set(agents.flatMap((a) => [...(a.birthday?.posts ?? []), ...a.videos, ...(a.record ? [a.record] : [])].map((p) => p.id)));
		const records = new Map(agents.filter((a) => a.record).map((a) => [a.record.id, a]));
		const agentOf = (name) => {
			const n = name.trim().replace(/^"|"$/g, '').toLowerCase();
			if (NEWS_UNTIED.has(n)) return null;
			const exact = agents.find((a) => n === a.name.en.toLowerCase() || n === (a.full_name.en ?? '').toLowerCase());
			if (exact) return exact;
			if (NEWS_ALIASES[n]) return agents.find((a) => a.slug === NEWS_ALIASES[n]);
			const first = agents.filter((a) => a.name.en.toLowerCase().split(' ')[0] === n.split(' ')[0]);
			return first.length === 1 ? first[0] : null;
		};
		const data = await content(`getContentList?iPageSize=100&iPage=1&sLangKey=en-us&iChanId=${NEWS}`);
		for (const x of data.list) {
			const t = String(x.sTitle).replace(/\s+/g, ' ').trim();
			const birthday = t.match(BIRTHDAY_TITLE);
			const record = birthday ? null : t.match(RECORD_TITLE);
			const video = birthday || record ? null : VIDEO_TITLES.map((rx) => t.match(rx)).find(Boolean);
			const hit = birthday || record || video;
			const a = hit && agentOf(hit[1]);
			const kind = birthday ? 'birthday' : record ? 'Agent Record' : 'video';
			if (a && !cited.has(x.iInfoId)) differences.push(`new agent post: ${x.iInfoId}: ${kind} post of agents/${a.slug} not in records/agents.json (agents/${a.slug})`);
			const r = records.get(x.iInfoId);
			if (r && x.sContent !== r.record.html.en) differences.push(`Agent Record changed: ${x.iInfoId}: English edition (agents/${r.slug})`);
		}
	} catch (error) {
		failures.push(error.message);
	}

	const holding = differences.filter((line) => Object.hasOwn(held, keyOf(line)));
	const open = differences.filter((line) => !Object.hasOwn(held, keyOf(line)));
	for (const key of Object.keys(held)) if (!differences.some((line) => keyOf(line) === key)) notes.push(`note: held, not reported: ${key}`);
	for (const line of open) console.log(line);
	for (const line of holding) console.log(`held: ${line} — ${held[keyOf(line)]}`);
	for (const line of notes) console.log(line);
	console.log(`${seen.length} new notices read, ${Object.keys(cited).length} cited notices of version ${current.version} read, ${gacha.length} channels, ${pages.length} pages; ${open.length} differences, ${notes.length} notes, ${holding.length} held.`);
	if (failures.length) throw new Error(failures.join('; '));

	if (write) {
		const knownIds = new Set(oldNotices.map((n) => String(n.id)));
		const byId = new Map([...oldNotices, ...read.filter((n) => knownIds.has(n.id) || !heldIds.has(n.id)).map(({ id, published: p }) => ({ id, published: p }))].map((n) => [String(n.id), { id: String(n.id), published: n.published }]));
		for (const id of Object.keys(cited)) {
			if (!heldIds.has(id)) continue;
			if (oldCited[id]) cited[id] = oldCited[id];
			else delete cited[id];
		}
		const notices = [...byId.values()].sort((a, b) => b.published.localeCompare(a.published) || b.id.localeCompare(a.id));
		const channels = [...oldGacha.filter((g) => heldIds.has(g.id)), ...gacha.filter((g) => !heldIds.has(g.id))];
		const manifest = { read: new Date().toISOString().slice(0, 10), notices, cited, gacha: channels };
		mkdirSync(dirname(MANIFEST), { recursive: true });
		writeFileSync(MANIFEST, JSON.stringify(manifest, null, '\t') + '\n');
		console.log('manifest updated.');
		return 0;
	}
	return open.length ? 1 : 0;
}

try {
	process.exitCode = await main();
} catch (error) {
	console.error(`check not made: ${error.message}`);
	process.exitCode = 2;
}
