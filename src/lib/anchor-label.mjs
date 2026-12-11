// Astro integration: Starlight's heading anchor link carries its label as visually hidden
// text ("Section titled …"). Readability counts that text as link text, so a short
// heading's wrapper looks like a block of links and is dropped with its heading, and the
// rows below it read as the previous section's. After the build this moves the label to
// the link's aria-label, so screen readers still hear it, and puts the heading's text in a
// span: Readability drops a block whose text is in no span, paragraph or cell. It also
// drops a heading whose id has a word such as "promo" ("stats-by-promotion"); the class
// `heading-text` weighs that back up, as "text" counts for the article.
// Starlight's own Markdown plugin adds the link after the site's plugins run, so this
// works on the built HTML. scripts/check-dist.mjs fails a page whose extracted headings
// differ from its Markdown twin.

import { readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const HEADING = /(<div class="sl-heading-wrapper level-h\d"><h(\d)) (id="[^"]*">)(.*?)(<\/h\2>)/g;
const LINK = /<a class="sl-anchor-link" href="([^"]*)">(<span aria-hidden="true" class="sl-anchor-icon">.*?<\/span>)<span class="sr-only" data-pagefind-ignore>([^<]*)<\/span><\/a>/g;

function* htmlFiles(dir) {
	for (const e of readdirSync(dir, { withFileTypes: true })) {
		const p = join(dir, e.name);
		if (e.isDirectory()) yield* htmlFiles(p);
		else if (e.name.endsWith('.html')) yield p;
	}
}

export function anchorLabel() {
	return {
		name: 'anchor-label',
		hooks: {
			'astro:build:done': ({ dir }) => {
				for (const file of htmlFiles(fileURLToPath(dir))) {
					const html = readFileSync(file, 'utf8');
					const out = html.replace(HEADING, (_, open, _n, id, inner, close) => `${open} class="heading-text" ${id}<span>${inner}</span>${close}`).replace(LINK, (_, href, icon, label) => `<a class="sl-anchor-link" href="${href}" aria-label="${label.replace(/"/g, '&quot;')}">${icon}</a>`);
					if (out !== html) writeFileSync(file, out);
				}
			},
		},
	};
}
