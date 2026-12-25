// The units of the prose ledger (scripts/prose-review.mjs), in two steps: rawUnits reads them from a
// page's parsed HTML, and unitMarker masks what varies between pages, hashes each text and
// leaves out those too short to read. Copy this file unchanged between sites; site settings go in
// scripts/prose-site.mjs. The first step is kept between runs per page, under a hash of the code
// it runs (check-pool.mjs, codeHash); the second needs the names of every page and runs again when one of them changes.

import { createHash } from 'node:crypto';
import site from './prose-site.mjs';

const sha = (text) => createHash('sha256').update(text).digest('hex').slice(0, 16);
export const squash = (text) => text.replace(/\s+/g, ' ').trim();

/** Words of a text: a CJK character counts as one, a run of Latin letters or digits as one. */
const size = (text) => (text.match(/[぀-ヿ㐀-鿿가-힯]|[\p{L}\p{N}]+/gu) || []).length;

/**
 * A masker for names: every title and alias in dist/index.json, in any language. Names are
 * looked up by their first two characters, so a site with thousands of pages stays fast.
 */
export function nameMasker(pages) {
	const buckets = new Map();
	for (const p of pages) {
		for (const name of [p.title, ...(p.aliases || [])]) {
			if (!name || name.length < 2) continue;
			const key = name.slice(0, 2);
			if (!buckets.has(key)) buckets.set(key, new Set());
			buckets.get(key).add(name);
		}
	}
	const sorted = new Map([...buckets].map(([k, set]) => [k, [...set].sort((a, b) => b.length - a.length)]));
	return (text) => {
		let out = '';
		for (let i = 0; i < text.length; ) {
			const hit = (sorted.get(text.slice(i, i + 2)) || []).find((n) => text.startsWith(n, i));
			if (hit) {
				out += '⟨名⟩';
				i += hit.length;
			} else out += text[i++];
		}
		return out;
	};
}

/** Masks what varies between pages written from one template, so the unit hashes the same. */
function mask(text, names = (t) => t) {
	return names(squash(text))
		.replace(/「[^」]*」|『[^』]*』|“[^”]*”|《[^》]*》|"[^"]*"/g, '⟨引⟩')
		.replace(/\d[\d.,:/\-–]*/g, '#');
}

function sentences(text) {
	return text
		.split(/(?<=[。！？])\s*|(?<=[.!?])\s+(?=\S)/)
		.map(squash)
		.filter(Boolean);
}

/**
 * The texts of one built page that can be units of the site's own prose, in reading order, before
 * names are masked: `{ kind, text, head? }`, a cell with its table's header row.
 */
export function rawUnits(doc, page) {
	const skip = (site.skip?.(page.path, page.lang) || []).map(squash).filter((s) => s.length > 1).sort((a, b) => b.length - a.length);
	const out = [];
	const push = (kind, raw, head) => {
		let text = squash(raw || '');
		for (const s of skip) if (text.includes(s)) text = squash(text.split(s).join(' '));
		if (text) out.push(head ? { kind, text, head } : { kind, text });
	};
	push('title', page.title);
	push('answer', page.answer);
	push('caveat', page.caveat);
	const content = doc.querySelector('main .sl-markdown-content');
	if (!content) return out;
	const copy = content.cloneNode(true);
	const drop = ['pre', 'script', 'style', 'blockquote', '.agent-note', '.answer', '.facts', '.not-found', '.sl-anchor-link', '.sr-only', ...(site.skipSelectors || [])];
	for (const el of copy.querySelectorAll(drop.join(','))) el.remove();
	// A link to one of the site's pages names that page; its text varies from page to page.
	for (const a of copy.querySelectorAll('a[href]')) {
		const href = a.getAttribute('href');
		if (href.startsWith(page.base) || href.startsWith('/') || href.startsWith('#')) a.textContent = '⟨名⟩';
	}
	for (const el of copy.querySelectorAll('h2, h3, h4, h5, h6, thead tr, td, p, li, dt, dd, figcaption')) {
		const tag = el.tagName.toLowerCase();
		if (/^h\d$/.test(tag)) push('heading', el.textContent);
		else if (tag === 'tr') push('table head', [...el.children].map((c) => squash(c.textContent)).join(' | '));
		else if (tag === 'td') {
			// a cell is read with its table's header row, which can name whose words the cells hold
			const head = el.closest('table')?.querySelector('thead tr');
			push('cell', el.textContent, head ? [...head.children].map((c) => squash(c.textContent)).join(' | ') : undefined);
		}
		else {
			if (el.closest('li') && el.closest('li') !== el) continue;
			const own = el.cloneNode(true);
			for (const nested of own.querySelectorAll('ul, ol, table')) nested.remove();
			let text = squash(own.textContent);
			for (const s of skip) if (text.includes(s)) text = text.split(s).join(' ');
			for (const s of sentences(text)) push('sentence', s);
		}
	}
	return out;
}

/**
 * Gives a text of rawUnits its key in the ledger, or null when it is too short to read. `pages`:
 * every page of the site, whose names are masked. A text that many pages share is masked once.
 */
export function unitMarker(pages, names = nameMasker(pages)) {
	const known = new Map();
	return ({ kind, text }) => {
		if (!known.has(text)) {
			const masked = mask(text, names);
			known.set(text, { words: size(masked.replace(/⟨[名引]⟩/g, '')), key: sha(masked) });
		}
		const { words, key } = known.get(text);
		return words < (kind === 'cell' ? 8 : 3) ? null : key;
	};
}

/** The units of one built page with their keys, in reading order; `names`: nameMasker() of every page. */
export function unitsOf(doc, page, names = nameMasker([page])) {
	const mark = unitMarker([page], names);
	return rawUnits(doc, page).flatMap(({ kind, text, head }) => {
		const key = mark({ kind, text });
		return key ? [{ kind, text, key, ...(head ? { head } : {}) }] : [];
	});
}
