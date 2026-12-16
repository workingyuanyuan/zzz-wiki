// Read HoYoWiki (wiki.hoyolab.com), the publisher's wiki, in a headless browser at a human pace, one page
// at a time, and keep only facts (SOURCES.md; owner, 2026-12-09): each agent's skill tab names under the
// six skill icons, the table under each icon (the labels and values of each skill's multipliers at
// Lv. 1 to 16, and the level-up materials: item entries and amounts; owner, 2026-12-11), its six Mindscape
// Cinema names and its promotion materials at each Breakthrough step; the names of those items (from the
// title of each item's entry); the enemy list's names and weakness and resistance icons. No page, picture or description is saved,
// and HoYoWiki's API is never called by this script (the page calls it, as in any browser).
// pipeline/hoyowiki.py turns the reading into records/hoyowiki.json.
//
//   PWCORE=<path to playwright-core> CHROME=<chrome or chrome-headless-shell> \
//     node pipeline/hoyowiki_read.mjs cache/hoyowiki/<date>.json [agents|items|enemies|all|birthdays]
//
// Env: PAUSE (ms between pages, default 8000, plus up to 4 s at random), SKIP (entry ids to pass over,
// such as an unreleased agent), IDS (read only these entry ids), EDITIONS (read only these editions,
// comma-separated). A reading is resumed: editions already in the file are not read again.
import { createRequire } from 'module';
import fs from 'fs';
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PWCORE);

const OUT = process.argv[2];
const WHAT = process.argv[3] || 'all';
const LIMIT = Number(process.argv[4] || 0);
const EDITIONS = (process.env.EDITIONS || 'en-us,zh-tw,zh-cn,ja-jp,ko-kr').split(',');
const PAUSE = Number(process.env.PAUSE || 8000);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const data = fs.existsSync(OUT) ? JSON.parse(fs.readFileSync(OUT, 'utf8')) : { read: new Date().toISOString(), agents: {}, enemies: {}, agentIds: null };
const save = () => fs.writeFileSync(OUT, JSON.stringify(data, null, 1));

const browser = await chromium.launch({ executablePath: process.env.CHROME });
const page = await browser.newPage({ viewport: { width: 1400, height: 1000 } });

async function open(url) {
  for (let i = 0; i < 3; i++) {
    try {
      await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 60000 });
      return;
    } catch (e) {
      console.error('retry', url, e.message.split('\n')[0]);
      await sleep(15000);
    }
  }
  throw new Error('could not open ' + url);
}

// Entry ids of the cards on an aggregate page: each card opens its entry with window.open.
async function cards(url, nameSel) {
  await open(url);
  await sleep(4000);
  // Scroll until the list has not grown for five tries in a row (the next batch can take seconds).
  let n = -1;
  for (let i = 0, still = 0; i < 200 && still < 5; i++) {
    const m = await page.evaluate(() => { window.scrollTo(0, document.body.scrollHeight - 1200); window.scrollTo(0, document.body.scrollHeight); return document.querySelectorAll('main .tw-font-zzz, main [class*="name"]').length; });
    await sleep(2000);
    still = m === n ? still + 1 : 0;
    n = m;
  }
  return await page.evaluate(async (nameSel) => {
    const opened = [];
    window.open = (u) => { opened.push(u); return null; };
    const out = [];
    const names = [...document.querySelectorAll(nameSel)];
    for (const el of names) {
      opened.length = 0;
      el.click();
      await new Promise((r) => setTimeout(r, 120));
      const m = (opened[0] || '').match(/entry\/(\d+)/);
      const card = el.closest('.tw-flex-1') || el.parentElement;
      const icons = (label) => {
        const span = [...card.querySelectorAll('span')].find((s) => s.textContent.trim() === label);
        if (!span || !span.nextElementSibling) return null;
        return [...span.nextElementSibling.querySelectorAll('img')].map((i) => (i.getAttribute('src') || '').split('/').pop().split('.')[0]);
      };
      out.push({ id: m ? m[1] : null, name: el.textContent.trim(), weak: icons('__W__'), res: icons('__R__') });
    }
    return out;
  }, nameSel);
}

async function agentEntry(id, ed) {
  await open(`https://wiki.hoyolab.com/pc/zzz/entry/${id}?lang=${ed}`);
  await page.waitForSelector('[role=slider]', { timeout: 12000 }).catch(() => {});
  await page.waitForSelector('.home-common-module-tabs-item', { timeout: 12000 }).catch(() => {});
  await sleep(2500);
  return await page.evaluate(async () => {
    const wait = (ms) => new Promise((r) => setTimeout(r, ms));
    const res = { title: document.title, skills: null, tables: null, mindscapes: null, promotion: null };
    const T = document.getElementById('3_agent_talent');
    if (T) {
      // A group of several skills shows them as tabs; a group of one shows its name as the heading.
      const tabs = () => {
        const t = [...T.querySelectorAll('.home-common-module-tabs-item')].map((x) => x.textContent.trim());
        if (t.length) return t;
        const h = T.querySelector('div.tw-mb-4.tw-font-bold');
        return h && h.textContent.trim() ? [h.textContent.trim()] : [];
      };
      const row = T.querySelector('.tw-overflow-x-scroll');
      const icons = row ? [...row.children] : [];
      // The table under each icon: a block per skill (a row of the skill's name and Lv.1 to Lv.16, then
      // one row per multiplier: its label and a value per level) and the level-up materials row, whose
      // cells hold item icons with amounts. An item is identified by the entry its icon opens
      // (window.open is caught, so nothing is opened); its name is read from that entry later.
      const opened = [];
      window.open = (u) => { opened.push(u); return null; };
      const itemsOf = async (cell) => {
        const out = [];
        for (const it of cell.querySelectorAll('.m-d-talent-material-list .tw-cursor-pointer')) {
          // Every icon is clicked, none is looked up by its picture: until a picture loads, every icon
          // shows one placeholder, so a picture does not tell items apart. The click opens the entry at
          // once; an icon whose click opens no entry, or more than one, is null.
          opened.length = 0;
          it.click();
          for (let i = 0; i < 30 && !opened.length; i++) await wait(100);
          const got = [...new Set(opened.map((u) => (u.match(/entry\/(\d+)/) || [])[1]).filter(Boolean))];
          const amount = (it.querySelector('[class*="amount"]') || it).innerText.replace(/\s+/g, '').trim();
          out.push([got.length === 1 ? got[0] : null, amount]);
        }
        return out;
      };
      const sig = () => [...T.querySelectorAll('table tr')].map((r) => r.innerText).join('|');
      const table = async () => {
        const rows = [];
        for (const tb of T.querySelectorAll('table')) {
          for (const r of tb.rows) {
            const cells = [];
            for (const c of r.cells) {
              if (c.querySelector('.m-d-talent-material-list')) cells.push({ items: await itemsOf(c) });
              else {
                const t = c.innerText.replace(/\s+/g, ' ').trim();
                cells.push(t.length > 80 ? null : t); // labels and numbers only; never a description
              }
            }
            rows.push(cells);
          }
        }
        return rows;
      };
      res.skills = [];
      res.tables = [];
      let prev = null;
      let prevTable = null;
      for (let k = 0; k < icons.length; k++) {
        icons[k].click();
        let now = tabs();
        for (let i = 0; i < 30 && (!now.length || JSON.stringify(now) === prev); i++) {
          await wait(200);
          now = tabs();
        }
        for (let i = 0; i < 15 && sig() === prevTable; i++) await wait(200);
        await wait(300);
        res.skills.push(now);
        res.tables.push(await table());
        prev = JSON.stringify(now);
        prevTable = sig();
      }
    }
    const M = document.getElementById('4_summaryList');
    if (M) res.mindscapes = [...M.querySelectorAll('[class*="name_"]')].map((e) => e.textContent.trim());
    const A = document.getElementById('2_ascension');
    if (A) {
      const sl = A.querySelector('[role=slider]');
      res.promotion = [];
      let last = null;
      // From the first step: an edition can open the slider elsewhere.
      for (let i = 0; i < 70 && sl; i++) {
        sl.focus();
        sl.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowLeft', code: 'ArrowLeft', keyCode: 37, bubbles: true }));
        await wait(40);
      }
      for (let i = 0; i < 70 && sl; i++) {
        sl.focus();
        sl.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight', code: 'ArrowRight', keyCode: 39, bubbles: true }));
        await wait(110);
        const lv = sl.getAttribute('aria-valuetext');
        const td = A.querySelector('td[rowspan]');
        const items = td ? [...td.querySelectorAll('[class*="item"], li, a')].map((x) => x.innerText.replace(/\s+/g, ' ').trim()).filter(Boolean) : [];
        const text = td ? td.innerText.replace(/\s+/g, ' ').trim() : '';
        if (text !== last) {
          res.promotion.push({ level: lv, text, items });
          last = text;
        }
      }
    }
    return res;
  });
}

try {
  if (WHAT === 'agents' || WHAT === 'all') {
    if (!data.agentIds) {
      data.agentIds = (await cards('https://wiki.hoyolab.com/pc/zzz/aggregate/8?lang=en-us', 'main .tw-font-zzz')).map(({ id, name }) => ({ id, name }));
      save();
      console.log('agents listed', data.agentIds.length);
      await sleep(PAUSE);
    }
    let done = 0;
    for (const { id, name } of data.agentIds) {
      if (!id) continue;
      if (process.env.IDS && !process.env.IDS.split(',').includes(id)) continue;
      if (process.env.SKIP && process.env.SKIP.split(',').includes(id)) continue;
      if (LIMIT && done >= LIMIT) break;
      data.agents[id] = data.agents[id] || {};
      for (const ed of EDITIONS) {
        if (data.agents[id][ed]) continue;
        let r = await agentEntry(id, ed);
        const thin = (x) => !x.promotion || x.promotion.length < 2 || !x.skills || x.skills.some((s) => !s.length) || !x.mindscapes || x.mindscapes.length < 6 || !x.tables || x.tables.filter((t) => t.length).length < 5;
        if (thin(r)) {
          await sleep(PAUSE);
          const again = await agentEntry(id, ed);
          if (!thin(again)) r = again;
          r.retried = true;
        }
        data.agents[id][ed] = r;
        save();
        console.log(id, name, ed, r.skills ? r.skills.length : 'no skills', r.mindscapes ? r.mindscapes.length : '-', r.promotion ? r.promotion.length : '-', r.tables ? r.tables.map((t) => t.length).join('/') : 'no tables');
        await sleep(PAUSE + Math.random() * 4000);
      }
      done++;
    }
  }
  if (WHAT === 'birthdays') {
    // A second witness for the birthdays (records/agents.json): the Birthday field of each agent's
    // English entry, compared by pipeline/hoyowiki.py --birthdays; not written into any record.
    data.birthdays = data.birthdays || {};
    for (const { id, name } of data.agentIds) {
      if (!id || data.birthdays[id] !== undefined) continue;
      if (process.env.SKIP && process.env.SKIP.split(',').includes(id)) continue;
      await open(`https://wiki.hoyolab.com/pc/zzz/entry/${id}?lang=en-us`);
      await page.waitForSelector('#\\31 _baseInfo', { timeout: 15000 }).catch(() => {});
      await sleep(2000);
      data.birthdays[id] = await page.evaluate(() => {
        const t = (document.getElementById('1_baseInfo') || document.body).innerText;
        const m = t.match(/\nBirthday\s*\n+\s*([^\n]+)/);
        return m ? m[1].trim() : null;
      });
      save();
      console.log(id, name, data.birthdays[id]);
      await sleep(PAUSE + Math.random() * 4000);
    }
  }
  if (WHAT === 'items' || WHAT === 'all') {
    // The name of each item that a skill's level-up materials take, from the title of its entry
    // ("<name> - <game> - HoYoWiki") in each edition.
    data.items = data.items || {};
    const ids = new Set();
    for (const eds of Object.values(data.agents)) {
      for (const r of Object.values(eds)) {
        for (const t of r.tables || []) for (const row of t) for (const c of row) for (const [e] of (c && c.items) || []) if (e) ids.add(e);
      }
    }
    for (const id of [...ids].sort((a, b) => a - b)) {
      data.items[id] = data.items[id] || {};
      for (const ed of EDITIONS) {
        if (data.items[id][ed] !== undefined) continue;
        await open(`https://wiki.hoyolab.com/pc/zzz/entry/${id}?lang=${ed}`);
        let title = '';
        for (let i = 0; i < 40 && !/ - .+ - HoYoWiki$/.test(title); i++) {
          await sleep(300);
          title = await page.title();
        }
        const m = title.match(/^(.*) - [^-]+ - HoYoWiki$/);
        data.items[id][ed] = m ? m[1].trim() : null;
        save();
        console.log('item', id, ed, data.items[id][ed]);
        await sleep(PAUSE + Math.random() * 4000);
      }
    }
  }
  if (WHAT === 'enemies' || WHAT === 'all') {
    for (const ed of EDITIONS) {
      if (data.enemies[ed]) continue;
      await open(`https://wiki.hoyolab.com/pc/zzz/aggregate/13?lang=${ed}`);
      await sleep(3000);
      // The two labels in this edition, read from the first card.
      const labels = await page.evaluate(() => {
        const spans = [...document.querySelectorAll('main span')].filter((s) => s.nextElementSibling && s.nextElementSibling.classList.contains('tw-flex'));
        return [spans[0] && spans[0].textContent.trim(), spans[1] && spans[1].textContent.trim()];
      });
      const sel = 'main .tw-font-zzz';
      let list = await cards(`https://wiki.hoyolab.com/pc/zzz/aggregate/13?lang=${ed}`, sel);
      // Re-read icons with this edition's labels.
      list = await page.evaluate(({ sel, labels }) => {
        return [...document.querySelectorAll(sel)].map((el) => {
          const card = el.closest('.tw-flex-1') || el.parentElement;
          const icons = (label) => {
            const span = [...card.querySelectorAll('span')].find((s) => s.textContent.trim() === label);
            if (!span || !span.nextElementSibling) return null;
            return [...span.nextElementSibling.querySelectorAll('img')].map((i) => (i.getAttribute('src') || '').split('/').pop().split('.')[0]);
          };
          return { name: el.textContent.trim(), weak: icons(labels[0]), res: icons(labels[1]) };
        });
      }, { sel, labels }).then((icons) => list.map((x, i) => ({ ...x, weak: icons[i] && icons[i].weak, res: icons[i] && icons[i].res })));
      data.enemies[ed] = { labels, list };
      save();
      console.log('enemies', ed, list.length, labels);
      await sleep(PAUSE);
    }
  }
} finally {
  await browser.close();
}
