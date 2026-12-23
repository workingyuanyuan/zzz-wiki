// @ts-check
import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';
import sitemap from '@astrojs/sitemap';
import starlightLinksValidator from 'starlight-links-validator';
import { sitemapOptions } from './src/lib/sitemap.mjs';
import { ORIGIN, BASE, TITLE, DESCRIPTION } from './src/lib/site.mjs';
import { satteri } from '@astrojs/markdown-satteri';
import { hastBase, hastFootnotes } from './src/lib/hast-base.mjs';
import { anchorLabel } from './src/lib/anchor-label.mjs';
import { existsSync, readdirSync, readFileSync } from 'node:fs';

/** Page slugs in a folder of the English pages, without its index, in file-name order. */
const slugsIn = (dir) =>
	readdirSync(new URL(`./src/content/docs/${dir}/`, import.meta.url))
		.filter((f) => f.endsWith('.md') && f !== 'index.md')
		.map((f) => f.slice(0, -3))
		.sort();
// The agent pages, in the order pipeline/build_pages.py writes into src/agent-order.json (release order).
const agentSlugs = JSON.parse(readFileSync(new URL('./src/agent-order.json', import.meta.url), 'utf-8'));
const versionSlugs = slugsIn('versions').sort((a, b) => b.localeCompare(a, 'en', { numeric: true }));
// The guide pages of the community section (pipeline/build_community.py writes it).
const guideSlugs = JSON.parse(readFileSync(new URL('./src/community-guides.json', import.meta.url), 'utf-8'));

export default defineConfig({
	site: ORIGIN,
	base: BASE || undefined,
	trailingSlash: 'always',
	// Content links are written without the sub-path; this adds it in the HTML.
	// No smart quotes: story pages show the game's text with its own quote marks.
	markdown: { smartypants: false, processor: satteri({ hastPlugins: [hastBase, hastFootnotes] }) },
	integrations: [
		// Added here so that it takes options; Starlight then leaves its own copy out.
		sitemap(sitemapOptions()),
		starlight({
			title: TITLE,
			description: DESCRIPTION,
			defaultLocale: 'root',
			locales: {
				root: { label: 'English', lang: 'en' },
				'zh-tw': { label: '繁體中文', lang: 'zh-TW' },
				'zh-cn': { label: '简体中文', lang: 'zh-CN' },
				// Partial for now: records/pending.json lists the pages they lack. Starlight builds an
				// English fallback at those addresses; src/routeData.ts marks it noindex and keeps it
				// out of the sidebar and the hreflang links.
				ja: { label: '日本語', lang: 'ja' },
				ko: { label: '한국어', lang: 'ko' },
			},
			sidebar: [
				{
					label: 'Agents',
					translations: { 'zh-TW': '代理人', 'zh-CN': '代理人', ja: 'エージェント', ko: '에이전트' },
					collapsed: true,
					items: [{ slug: 'agents' }, { slug: 'outfits' }, ...agentSlugs.map((s) => ({ slug: `agents/${s}` }))],
				},
				{
					label: 'Gear',
					translations: { 'zh-TW': '裝備', 'zh-CN': '装备', ja: '装備', ko: '장비' },
					items: [{ slug: 'w-engines' }, { slug: 'drive-discs' }, { slug: 'bangboo' }],
				},
				{
					label: 'Versions',
					translations: { 'zh-TW': '版本', 'zh-CN': '版本', ja: 'バージョン', ko: '버전' },
					collapsed: true,
					items: [{ slug: 'versions' }, { slug: 'story' }, { slug: 'banners' }, { slug: 'modes' }, ...versionSlugs.map((s) => ({ slug: `versions/${s}` }))],
				},
				{
					label: 'Systems',
					translations: { 'zh-TW': '系統', 'zh-CN': '系统', ja: 'システム', ko: '시스템' },
					items: [{ slug: 'systems/signal-search' }, { slug: 'systems/servers-and-time' }, { slug: 'systems/controls' }, { slug: 'systems/combat' }, { slug: 'systems/drive-disc-stats' }, { slug: 'enemies' }, { slug: 'materials' }, { slug: 'skill-materials' }, { slug: 'systems/attributes' }, { slug: 'systems/factions' }, { slug: 'glossary' }],
				},
				// The community section joins the sidebar once its index page is written.
				...(existsSync(new URL('./src/content/docs/community/index.md', import.meta.url))
					? [
							{
								label: 'Community guides',
								translations: { 'zh-TW': '社群攻略', 'zh-CN': '社群攻略', ja: 'コミュニティ攻略', ko: '커뮤니티 공략' },
								items: [{ slug: 'community' }, ...guideSlugs.map((s) => ({ slug: `community/${s}` }))],
							},
						]
					: []),
			],
			customCss: ['@fontsource/barlow-condensed/700-italic.css', '@fontsource/barlow-condensed/800-italic.css', './src/styles/zzz.css'],
			components: {
				// Three overrides: the site name with its links, the answer above the body with the page notes after it, and the theme buttons.
				SiteTitle: './src/components/SiteTitle.astro',
				MarkdownContent: './src/components/MarkdownContent.astro',
				ThemeSelect: './src/components/ThemeSelect.astro',
			},
			routeMiddleware: './src/routeData.ts',
			credits: false,
			pagination: false,
			expressiveCode: {
				themes: ['night-owl', 'github-light'],
				// `patch` gets diff colours but keeps the literal +/- in the page text.
				// The `diff` language is not used: Expressive Code draws its +/- with CSS,
				// so an agent reading the HTML would not see which lines were added or removed.
				shiki: { langAlias: { patch: 'diff' } },
				styleOverrides: { borderRadius: '0', borderWidth: '1px', frames: { shadowColor: 'transparent' } },
			},
			plugins: [
				starlightLinksValidator({
					exclude: ['/**/*.md', '/*.md', '/llms.txt', '/**/llms.txt', '/index.json', '/**/index.json', '/**/art/**'],
				}),
			],
		}),
		// After Starlight: moves the heading anchor's hidden label to aria-label.
		anchorLabel(),
	],
});
