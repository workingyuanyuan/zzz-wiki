# Agent test

Checks whether an agent with only a fetch tool answers questions about the game better from this site than from the official site and guide sites.

## Files

| File | Role |
| --- | --- |
| `questions.json` | The questions with the expected answer, the qualifier that is easy to miss, and the page that holds them. Written by the author of the site from the official notices, the Signal Search details and the game data |
| `fetch.mjs` | The fetch tool given to the agent. Modelled on the MCP reference Fetch server: main-article extraction, Markdown output, 5,000 characters per call, `start_index` to continue. Every call is logged to `runs/<run>.log` |
| `results/<date>/` | Answers and fetch logs of each recorded run |

## How to run

1. Build the site with a local address and serve it:

```
SITE_URL=http://127.0.0.1:4402/zzz-wiki pnpm build
pnpm preview
```

2. Give a fresh agent the questions (without the expected answers), the fetch command below as its only source, a start URL, and a budget of 3 fetches per question.

```
node tests/agent-eval/fetch.mjs --run <run-name> --q <question-id> <url> [start_index]
```

Start URL for this site: `http://127.0.0.1:4402/zzz-wiki/`. Start URLs for the baseline: `https://zenless.hoyoverse.com/en-us/news` and `https://zenless-zone-zero.fandom.com/wiki/Zenless_Zone_Zero_Wiki`.

3. Score each answer against `questions.json`: pass needs the answer and the qualifier; partial is one of the two or an unverified inference; fail is a wrong or missing answer.

4. Run `pnpm verify` afterwards so that `dist/` carries the public address again.

## Search test

Checks whether an agent that starts from a question, with no URL, finds this site. It runs on the live site once its pages are indexed. It is a record, not a gate for publishing.

1. Give a fresh agent the questions from `questions.json` (without the expected answers, and without this site's name or address), a web search tool, and the fetch command above as its only way to read a page. No start URL.
2. Record the search tool, the queries the agent made and its answers. The fetch log holds the URLs it read.
3. Score each question: pass needs a page of this site among the pages read, and the answer with its qualifier. Record "not found" when no page of this site was read.
4. For each miss, find the cause: the page is not indexed (sitemap, links, `robots.txt`); it is indexed but not chosen (the question's words are not in its title or headings, it has nothing the source lacks, nothing links to the site); or it was read and the qualifier was lost.

## Results

### 2026-12-08, before publishing

12 questions. This site: 10 pass, 2 partial, 0 fail, 11 fetches from the log. Original sources (official news, Fandom): 0 pass; the news page needs scripts and Fandom answered 403. Each partial answer gave the main fact and its first qualifier but missed a second one that the page's body or another page's caveat holds. One Claude Sonnet reader per side, one run, local serving; questions and scores by the author of the site. Details in `results/2026-12-08/scores.md`.

### 2026-12-10, after the pages added since

25 questions, the 12 above and 13 on the pages added since. Two runs on this site, one Claude Sonnet reader each, local serving. Run 1: 21 pass, 3 partial, 1 fail, 28 fetches; it found that the extractor dropped most headings on every page (Starlight's heading anchor text), which `src/lib/anchor-label.mjs` now fixes and `check-dist.mjs` now checks. Run 2, on the fixed build: 20 pass, 3 partial, 1 over budget, 1 fail, 33 fetches; the fail is a reader's misreading of a section that the extract gives in order. Original sources: 0 pass, as before. Questions and scores by the author of the site. Details in `results/2026-12-10/scores.md`.

### 2026-12-11, indexing check before the search test

Not indexed yet, so the search test waits. Google: the site's sitemap had not been submitted, and URL inspection of the home page gave "URL is unknown to Google" (no sitemap, no referring page); the sitemap was submitted and indexing requested for the home page on 2026-12-11. Bing: sitemap known since 2026-12-09 and IndexNow answered 200 at publishing; the English and Traditional Chinese home pages and `/agents/ellen/` are "Discovered but not crawled" (discovered 2026-12-08); indexing requested for the home page. Search Console shows no impressions for the site up to 2026-12-09.

### 2026-12-11, after the fixes from the runs of 2026-12-10

25 questions, one Claude Sonnet reader, one run, local serving: 23 pass, 2 partial, 27 fetches (run 2 of 2026-12-10: 20 pass, 33 fetches). q14, q18 and q19, which failed, went over budget or were partial before, now give the answer in one fetch or none. q09 was partial: the agent page wrote the special form with its base attribute in brackets, and the reader answered "No" to "Is Yixuan an Ether agent?"; the row now says the form counts as that attribute. Questions and scores by the author of the site. Details in `results/2026-12-11/scores.md`.
