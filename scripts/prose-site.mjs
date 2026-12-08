// Site settings for scripts/prose-review.mjs (the prose ledger).
//
// - derived: locales a script writes from another (Simplified Chinese from Traditional);
//   their prose is the source locale's, converted, and is read there.
// - skip(path, lang): text a page shows as its source gives it. This site shows none of the
//   game's own text, so nothing is skipped.

export default {
	derived: ['zh-cn'],
	skip() {
		return [];
	},
};
