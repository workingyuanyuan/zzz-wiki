// Site settings for scripts/prose-review.mjs (the prose ledger).
//
// - derived: locales a script writes from another (Simplified Chinese from Traditional);
//   their prose is the source locale's, converted, and is read there.
// - skip(path, lang): text a page shows as its source gives it. The only such text, the agents'
//   introductions, is in blockquotes, which prose-review.mjs leaves out already, so nothing is skipped.

export default {
	derived: ['zh-cn'],
	skip() {
		return [];
	},
};
