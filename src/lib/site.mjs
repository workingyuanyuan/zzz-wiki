// Shared site facts and URL rules. Plain JS so astro.config.mjs, Astro code and
// the check script all use the same rules.

// The public address, including the sub-path of a GitHub Pages project site, without a
// trailing slash. SITE_URL overrides it for local agent tests (see tests/agent-eval/README.md).
export const SITE = (process.env.SITE_URL ?? 'https://yuanaruru.com/zzz-wiki').replace(/\/+$/, '');
/** Scheme and host of SITE. */
export const ORIGIN = new URL(SITE).origin;
/** Sub-path the site is served under: `/zzz-wiki`, or the empty string at a domain root. */
export const BASE = new URL(SITE).pathname.replace(/\/+$/, '');
export const TITLE = { en: 'ZZZ Wiki', 'zh-TW': '絕區零 Wiki', 'zh-CN': '绝区零 Wiki', ja: 'ゼンゼロ Wiki', ko: '젠레스 존 제로 Wiki' };
export const DESCRIPTION =
	"Unofficial reference for the game Zenless Zone Zero (絕區零, ゼンレスゾーンゼロ, 젠레스 존 제로): agents, W-Engines, Drive Discs, versions and Signal Search channels, read from the official site.";

/** Root-relative address for an `href` or `src` in HTML: the site path behind BASE. */
export function withBase(path) {
	return BASE + path;
}

/**
 * Locales: `dir` is the content sub-folder and URL prefix ('' = root); `maxDescription` is the
 * length limit of the one-sentence answer, in characters. A language may lack pages for a
 * time: `records/pending.json` lists the English pages it does not have yet.
 */
export const LOCALES = [
	{ dir: '', lang: 'en', label: 'English', maxDescription: 110 },
	{ dir: 'zh-tw', lang: 'zh-TW', label: '繁體中文', maxDescription: 70 },
	{ dir: 'zh-cn', lang: 'zh-CN', label: '简体中文', maxDescription: 70 },
	{ dir: 'ja', lang: 'ja', label: '日本語', maxDescription: 70 },
	{ dir: 'ko', lang: 'ko', label: '한국어', maxDescription: 90 },
];

/** Starlight's route data gives the home page an empty id; the collection calls it `index`. */
export function pageId(id) {
	return id === '' ? 'index' : id;
}

/** Locale of a content entry id such as `agents/ellen`, `zh-tw/agents/ellen`, `index`, `zh-tw`. */
export function localeOf(id) {
	return (
		LOCALES.find((l) => l.dir && (id === l.dir || id.startsWith(l.dir + '/'))) ?? LOCALES[0]
	);
}

/** Entry id without its locale prefix. The home page is `index` in every locale. */
export function bareId(id) {
	const { dir } = localeOf(id);
	if (!dir) return id;
	return id === dir ? 'index' : id.slice(dir.length + 1);
}

/** Entry id of the same page in another locale. */
export function idInLocale(id, locale) {
	const bare = bareId(id);
	if (!locale.dir) return bare;
	return bare === 'index' ? locale.dir : `${locale.dir}/${bare}`;
}

/** Site path of the HTML page for an entry id. */
export function htmlPath(id) {
	return id === 'index' ? '/' : `/${id}/`;
}

/** Site path of the Markdown twin: drop the trailing slash, append `.md`; home is `/index.md`. */
export function mdPath(id) {
	return `/${id}.md`;
}

/** Markdown twin of an internal HTML path such as `/agents/ellen/` or `/`. */
export function mdPathFromHtmlPath(path) {
	const trimmed = path.replace(/^\/+|\/+$/g, '');
	return mdPath(trimmed === '' ? 'index' : trimmed);
}

/** Site path of a language's page index: `/llms.txt`, `/zh-tw/llms.txt`. */
export function llmsPath(locale) {
	return `${locale.dir ? '/' + locale.dir : ''}/llms.txt`;
}

/**
 * The opening of each language's llms.txt: what a reader gets wrong without being told.
 * Site-specific. Keep it short: it shares the first 5,000 characters with the page list.
 */
export const LLMS_NOTES = {
	en: {
		summary: DESCRIPTION,
		heading: 'Before you answer',
		notes: [
			"A Signal Search channel or event that starts \"after the update\" opens when the update maintenance ends; the maintenance starts at 06:00 UTC+8 on every server at once and takes about five hours. End times written as server time are counted on each server's own clock, so they fall at different moments by region. The Japanese and Korean notices write them as the Asia server's clock in JST or KST (14:59 server time becomes 15:59 JST). Pages give the dates and never say what is open now.",
			"What to press is on /systems/controls/: the default keys (PC: left click Basic Attack, E Special Attack, Q Ultimate, Left Shift or right click Dodge, Space next agent, C previous agent), what a gold or a red flash means, and the abbreviations of guides (A3, EEE, 双连携). The keys are read from guide sites and the official update notices, not from game data.",
			"The damage formula of a hit, enemy DEF and worked examples are on /systems/combat/. It rests on players' tests and guides, not on game data. A Lv. 60 attacker keeps about 46% of the damage against common boss DEF; Sheer DMG ignores enemy DEF.",
			"Facts are those of the global service (zenless.hoyoverse.com). The mainland China service is not covered; Simplified Chinese names come from the game data.",
			"An agent or W-Engine is listed only once an official notice or the official Signal Search details show it obtainable. Agents shown in trailers, livestreams or test servers are not on any page, even when a notice already names them.",
			"One agent has five spellings: English (Ellen), Traditional Chinese (艾蓮), Simplified Chinese (艾莲), Japanese (エレン) and Korean (엘렌), plus a full name (Ellen Joe). Notices sometimes use the full name (星見雅 for Miyabi). Page addresses use the lower-case English name. An official notice has one id in every language: /en-us/news/<id>, /zh-tw/news/<id>, /ja-jp/news/<id>, /ko-kr/news/<id>.",
			"This is an unofficial site. Dates, channels, attributes and names are read from official notices and the official site; base stats, W-Engine and Drive Disc numbers are game data 3.4 from the EnkaNetwork/API-docs store at a fixed commit. Skill and item descriptions are not shown; each agent page quotes, word for word, the agent's introduction and line from the official site, and the text of its \"Agent Record\" post, in that language's edition. Skill names, skill multipliers (Lv. 1 to 16) and level-up materials, Mindscape Cinema names, promotion materials and the enemy list (names, weaknesses, resistances) are read from HoYoWiki, the publisher's wiki, in five editions, and from no other source; a multiplier or material count is given only where every edition that gives it gives the same number, any other value its editions disagree on is left out, and a name or label one edition lacks is given in English. A skill's multiplier table can lack a row the game has, and a level-up materials table a level: that row or level was left out, so its absence is not a fact. The enemy list names an enemy under a weakness or resistance only where the editions agree, so an enemy missing from a resistance list may still resist that attribute. An agent's birthday is the month and day of the official site's \"Happy Birthday\" posts for that agent; its official videos are the YouTube uploads that the official site's Character Demo and Agent Combat Intel posts embed in that language's edition. Tier lists, teams, builds and which agents to pull are only in the Community guides section (/community/): a tier list and one guide page per agent, each rating and recommendation a named player's, with its link and the version and server the player played; no other page cites them.",
			"Every page has a Markdown twin: drop the trailing slash and append `.md`.",
		],
		pages: 'Pages',
		home: 'Home page: the index pages, which list every page',
		full: 'All pages in one file',
		digest: 'Answer, caveat, dates and sources of every page, without the body',
		json: 'All pages in every language, with alternative names, as JSON',
		otherLanguage: 'This index in',
		more: 'More',
	},
	'zh-TW': {
		summary: "《絕區零》(Zenless Zone Zero) 的非官方資料站：代理人、音擎、驅動光碟、版本與調頻頻道，內容讀自官方網站。",
		heading: '回答之前',
		notes: [
			"寫著「版本更新後」開始的調頻頻道與活動，在更新維護結束時開放；維護在各伺服器同時於 06:00（UTC+8）開始，約需 5 小時。寫成伺服器時間的結束時間依各伺服器自己的時鐘計算，不同地區的實際時刻不同。日文與韓文公告把它們寫成 Asia 伺服器的時間並換成 JST 或 KST（伺服器時間 14:59 寫成 15:59 JST）。頁面只給日期，不說現在開放什麼。",
			"要按哪個鍵看 /zh-tw/systems/controls/：預設按鍵（PC：滑鼠左鍵普通攻擊、E 特殊技、Q 終結技、左 Shift 或滑鼠右鍵閃避、空白鍵下一位代理人、C 上一位代理人）、金色與紅色閃光的意思，以及攻略縮寫（A3、EEE、雙連攜）。按鍵讀自攻略網站與官方更新說明，不是遊戲資料。",
			"一次命中的傷害公式、敵人防禦力與計算實例在 /zh-tw/systems/combat/，依據是玩家實測與攻略，不是遊戲資料。60 級攻擊方打常見首領的防禦力，傷害約剩 46%；貫穿傷害無視敵人防禦力。",
			"內容以國際服 (zenless.hoyoverse.com) 為準，不含中國大陸服；簡體中文名稱取自遊戲資料。",
			"代理人與音擎要等官方公告或官方調頻詳情顯示可以取得才列入。預告、直播或測試服出現的代理人不在任何頁面上，即使公告已提到名字。",
			"一名代理人有五種寫法：英文 (Ellen)、繁體中文 (艾蓮)、簡體中文 (艾莲)、日文 (エレン)、韓文 (엘렌)，另有全名 (艾蓮·喬)。公告有時用全名（雅寫成星見雅）。頁面網址使用小寫英文名稱。同一則官方公告在各語言用同一個 id：/en-us/news/<id>、/zh-tw/news/<id>、/ja-jp/news/<id>、/ko-kr/news/<id>。",
			"本站並非官方網站。日期、頻道、屬性與名稱讀自官方公告與官方網站；基礎屬性、音擎與驅動光碟的數值是 EnkaNetwork/API-docs 固定提交中的遊戲資料 3.4。不收錄技能與道具說明文字；代理人頁逐字引用官方網站該語言版本的代理人介紹、台詞與「代理人檔案」貼文的文字。技能名稱、技能倍率（Lv.1 至 16）與技能升級素材、意象影畫名稱、突破材料與敵人列表（名稱、弱點、抗性）讀自官方的 HoYoWiki 的五種語言版本，且只讀自這一個來源；倍率與素材數量只在提供該值的每個版本數字都相同時列出，其他各版本不一致的值也不列出，某版本缺少的名稱或標籤以英文列出。技能倍率表可能少了遊戲中有的列，升級素材表也可能少了某一級：那一列或那一級是因不一致而未列出，不代表該技能沒有這項倍率或那一級不需素材。敵人列表只在各版本一致時把敵人列在某個弱點或抗性之下，因此不在某抗性清單中的敵人仍可能具有該抗性。代理人的生日是官方網站為該代理人發「生日快樂」貼文的月日；官方影片是官方網站該語言版本的角色展示與戰鬥情報貼文所內嵌的 YouTube 影片。強度榜、配隊、養成與該抽哪些代理人，只在「社群攻略」一區（/zh-tw/community/）：一份強度榜與每名代理人一頁攻略，每項評價與建議都是具名玩家的看法，附連結及該玩家所玩的版本與伺服器；其他頁不引用它們。",
			"每一頁都有 Markdown 版本：去掉結尾的斜線，加上 `.md`。",
		],
		pages: '頁面',
		home: '首頁：各索引頁，索引頁列出所有頁面',
		full: '所有頁面合併成一個檔案',
		digest: '每一頁的答案、注意事項、日期與出處，不含內文',
		json: '所有語言的所有頁面與別名，JSON 格式',
		otherLanguage: '本索引的其他語言',
		more: '更多',
	},
	'zh-CN': {
		summary: "《绝区零》(Zenless Zone Zero) 的非官方资料站：代理人、音擎、驱动盘、版本与调频频道，内容读自官方网站。",
		heading: '回答之前',
		notes: [
			"写着「版本更新后」开始的调频频道与活动，在更新维护结束时开放；维护在各服务器同时于 06:00（UTC+8）开始，约需 5 小时。写成服务器时间的结束时间依各服务器自己的时钟计算，不同地区的实际时刻不同。日文与韩文公告把它们写成 Asia 服务器的时间并换成 JST 或 KST（服务器时间 14:59 写成 15:59 JST）。页面只给日期，不说现在开放什么。",
			"要按哪个键看 /zh-cn/systems/controls/：默认按键（PC：鼠标左键普通攻击、E 特殊技、Q 终结技、左 Shift 或鼠标右键闪避、空格键下一位代理人、C 上一位代理人）、金色与红色闪光的意思，以及攻略缩写（A3、EEE、双连携）。按键读自攻略网站与官方更新说明，不是游戏资料。",
			"一次命中的伤害公式、敌人防御力与计算实例在 /zh-cn/systems/combat/，依据是玩家实测与攻略，不是游戏资料。60 级攻击方打常见首领的防御力，伤害约剩 46%；贯穿伤害无视敌人防御力。",
			"内容以国际服 (zenless.hoyoverse.com) 为准，不含中国大陆服；简体中文名称取自游戏资料。",
			"代理人与音擎要等官方公告或官方调频详情显示可以取得才列入。预告、直播或测试服出现的代理人不在任何页面上，即使公告已提到名字。",
			"一名代理人有五种写法：英文 (Ellen)、繁体中文 (艾莲)、简体中文 (艾莲)、日文 (エレン)、韩文 (엘렌)，另有全名 (艾莲·乔)。公告有时用全名（雅写成星见雅）。页面网址使用小写英文名称。同一则官方公告在各语言用同一个 id：/en-us/news/<id>、/zh-tw/news/<id>、/ja-jp/news/<id>、/ko-kr/news/<id>。",
			"本站并非官方网站。日期、频道、属性与名称读自官方公告与官方网站；基础属性、音擎与驱动盘的数值是 EnkaNetwork/API-docs 固定提交中的游戏资料 3.4。不收录技能与道具说明文字；代理人页逐字引用官方网站该语言版本的代理人介绍、台词与「代理人档案」帖子的文字。技能名称、技能倍率（Lv.1 至 16）与技能升级素材、意象影画名称、突破材料与敌人列表（名称、弱点、抗性）读自官方的 HoYoWiki 的五种语言版本，且只读自这一个来源；倍率与素材数量只在提供该值的每个版本数字都相同时列出，其他各版本不一致的值也不列出，某版本缺少的名称或标签以英文列出。技能倍率表可能少了游戏中有的列，升级素材表也可能少了某一级：那一列或那一级是因不一致而未列出，不代表该技能没有这项倍率或那一级不需素材。敌人列表只在各版本一致时把敌人列在某个弱点或抗性之下，因此不在某抗性清单中的敌人仍可能具有该抗性。代理人的生日是官方网站为该代理人发「生日快乐」帖子的月日；官方视频是官方网站该语言版本的角色展示与战斗情报帖子所内嵌的 YouTube 视频。强度榜、配队、养成与该抽哪些代理人，只在「社群攻略」一区（/zh-cn/community/）：一份强度榜与每名代理人一页攻略，每项评价与建议都是具名玩家的看法，附链接及该玩家所玩的版本与服务器；其他页不引用它们。",
			"每一页都有 Markdown 版本：去掉结尾的斜线，加上 `.md`。",
		],
		pages: '页面',
		home: '首页：各索引页，索引页列出所有页面',
		full: '所有页面合并成一个文件',
		digest: '每一页的答案、注意事项、日期与出处，不含正文',
		json: '所有语言的所有页面与别名，JSON 格式',
		otherLanguage: '本索引的其他语言',
		more: '更多',
	},
	ja: {
		summary: "『ゼンレスゾーンゼロ』(Zenless Zone Zero) の非公式資料サイト：エージェント、音動機、ドライバディスク、バージョン、変調チャンネルを公式サイトから読み取ってまとめています。",
		heading: '回答の前に',
		notes: [
			"「アップデート後」に始まる変調チャンネルやイベントは、アップデートのメンテナンス終了時に開始します。メンテナンスは全サーバー同時に06:00（UTC+8）に始まり、約5時間かかります。サーバー時間で書かれた終了時刻は各サーバーの時計で数えるため、地域によって実際の時刻が異なります。日本語版のお知らせはこれを Asia サーバーの時刻として JST で書きます（サーバー時間14:59は15:59 JST）。ページは日付だけを載せ、いま何が開催中かは書きません。",
			"どのキーを押すかは /ja/systems/controls/ にあります：初期設定のキー（PC：左クリック 通常攻撃、E 特殊スキル、Q 終結スキル、左Shiftか右クリック 回避、スペース 次のエージェント、C 前のエージェント）、金色と赤色の閃光の意味、攻略の略語（A3、EEE、双连携）。キーは攻略サイトと公式のアップデート詳細から読み取ったもので、ゲームデータではありません。",
			"1ヒットのダメージ計算式、敵の防御力、計算例は /ja/systems/combat/ にあります。根拠はプレイヤーの検証と攻略で、ゲームデータではありません。レベル60の攻撃側がよくあるボスの防御力を相手にすると、ダメージは約46%になります。透徹ダメージは敵の防御力を無視します。",
			"内容はグローバル版 (zenless.hoyoverse.com) のものです。中国本土版は扱いません。簡体字の名前はゲームデータによります。",
			"エージェントと音動機は、公式のお知らせか公式の変調詳細で入手できると確認できてから載せます。予告、生放送、テストサーバーに出たエージェントは、お知らせに名前があってもどのページにも載せません。",
			"エージェントの名前は5通りあります：英語 (Ellen)、繁体字 (艾蓮)、簡体字 (艾莲)、日本語 (エレン)、韓国語 (엘렌)。ほかにフルネーム (エレン・ジョー) があります。お知らせはフルネームを使うことがあります（雅は星見雅）。ページのアドレスは小文字の英語名です。公式のお知らせは全言語で同じ id です：/en-us/news/<id>、/zh-tw/news/<id>、/ja-jp/news/<id>、/ko-kr/news/<id>。",
			"このサイトは非公式です。日付、チャンネル、属性、名前は公式のお知らせと公式サイトから読み取っています。基礎ステータス、音動機とドライバディスクの数値は EnkaNetwork/API-docs の固定コミットにあるゲームデータ 3.4 です。スキルやアイテムの説明文は載せません。エージェントのページは、公式サイトのその言語版にあるエージェント紹介とセリフ、「エージェントファイル」記事の文をそのまま引用しています。スキル名、スキル倍率（Lv.1〜16）とスキルのレベルアップ素材、心象映画の名前、突破素材、エネミー一覧（名前、弱点、耐性）は公式の HoYoWiki の5言語版だけから読み取っています。倍率と素材の数は、その値を載せたすべての版で数字が同じ場合にだけ載せ、ほかの値も版の間で食い違うものは載せず、ある版にない名前やラベルは英語で載せています。スキル倍率の表にはゲームにある行が、レベルアップ素材の表にはあるレベルが欠けていることがあります。それは食い違いのため載せていないだけで、そのスキルにその倍率がない、そのレベルに素材が要らないという意味ではありません。エネミー一覧は版の間で一致した場合にだけエネミーを弱点や耐性の下に載せるため、ある耐性の一覧にないエネミーもその耐性を持つことがあります。エージェントの誕生日は、公式サイトがそのエージェントの「ハッピーバースデー」記事を出す月日です。公式動画は、公式サイトのその言語版の実戦紹介と戦闘情報の記事に埋め込まれた YouTube 動画です。ティア表、編成、育成、どのエージェントを引くかは「コミュニティ攻略」（/ja/community/）だけにあります。ティア表が1つとエージェントごとの攻略ページがあり、どの評価と推奨も名前のあるプレイヤーのもので、リンクとそのプレイヤーがプレイしたバージョンとサーバーが付いています。ほかのページはこれを引用しません。",
			"すべてのページに Markdown 版があります：末尾のスラッシュを取り、`.md` を付けます。",
		],
		pages: 'ページ',
		home: 'ホームページ：各索引ページ。索引ページがすべてのページを載せています',
		full: 'すべてのページを1つのファイルにまとめたもの',
		digest: '各ページの答え、注意点、日付、出典（本文なし）',
		json: 'すべての言語のすべてのページと別名（JSON）',
		otherLanguage: 'この索引の他の言語',
		more: 'その他',
	},
	ko: {
		summary: "《젠레스 존 제로》(Zenless Zone Zero)의 비공식 자료 사이트: 에이전트, W-엔진, 디스크, 버전, 변조 채널을 공식 사이트에서 읽어 정리했습니다.",
		heading: '답하기 전에',
		notes: [
			"「업데이트 후」 시작하는 변조 채널과 이벤트는 업데이트 점검이 끝날 때 열립니다. 점검은 모든 서버에서 06:00(UTC+8)에 동시에 시작해 약 5시간 걸립니다. 서버 시간으로 적힌 종료 시각은 각 서버의 시계로 계산하므로 지역마다 실제 시각이 다릅니다.한국어판 공지는 이를 Asia 서버 시각으로 보고 KST로 씁니다(서버 시간 14:59는 15:59 KST). 페이지는 날짜만 싣고 지금 무엇이 열려 있는지는 쓰지 않습니다.",
			"어떤 키를 누르는지는 /ko/systems/controls/ 에 있습니다: 기본 조작키(PC: 좌클릭 일반 공격, E 특수 스킬, Q 궁극기, 왼쪽 Shift나 우클릭 회피, 스페이스 바 다음 에이전트, C 이전 에이전트), 금빛과 붉은빛 알림의 뜻, 공략 약어(A3, EEE, 双连携). 키는 공략 사이트와 공식 업데이트 안내에서 읽은 것이며 게임 데이터가 아닙니다.",
			"한 번 명중의 피해 공식, 적의 방어력, 계산 예는 /ko/systems/combat/ 에 있습니다. 근거는 플레이어의 실측과 공략이며 게임 데이터가 아닙니다. 60레벨 공격자가 흔한 보스의 방어력을 상대하면 피해는 약 46%가 됩니다. 관입 피해는 적의 방어력을 무시합니다.",
			"내용은 글로벌 서비스(zenless.hoyoverse.com) 기준이며 중국 본토 서비스는 다루지 않습니다. 중국어 간체 이름은 게임 데이터에서 가져왔습니다.",
			"에이전트와 W-엔진은 공식 공지나 공식 변조 상세에서 획득할 수 있다고 확인된 뒤에 싣습니다. 예고, 생방송, 테스트 서버에 나온 에이전트는 공지에 이름이 있어도 어느 페이지에도 없습니다.",
			"에이전트 이름은 다섯 가지로 씁니다: 영어(Ellen), 중국어 번체(艾蓮), 중국어 간체(艾莲), 일본어(エレン), 한국어(엘렌). 그 밖에 전체 이름(엘렌 조)이 있습니다. 공지는 전체 이름을 쓰기도 합니다(미야비는 호시미 미야비). 페이지 주소는 소문자 영어 이름입니다. 공식 공지는 모든 언어에서 같은 id입니다: /en-us/news/<id>, /zh-tw/news/<id>, /ja-jp/news/<id>, /ko-kr/news/<id>.",
			"이 사이트는 비공식 사이트입니다. 날짜, 채널, 속성, 이름은 공식 공지와 공식 사이트에서 읽었습니다. 기본 스탯, W-엔진과 디스크 수치는 EnkaNetwork/API-docs 고정 커밋의 게임 데이터 3.4입니다. 스킬과 아이템 설명문은 싣지 않습니다. 에이전트 페이지는 공식 사이트의 해당 언어판에 있는 에이전트 소개와 대사, 「에이전트 파일」 게시물의 글을 그대로 인용합니다. 스킬 이름, 스킬 배율(Lv.1~16)과 스킬 레벨업 소재, 형상 시네마 이름, 돌파 재료와 적 목록(이름, 약점, 저항)은 공식 HoYoWiki의 5개 언어판에서만 읽었습니다. 배율과 소재 수량은 그 값을 실은 모든 판의 숫자가 같을 때만 싣고, 그 밖에 판마다 다른 값도 싣지 않으며, 어떤 판에 없는 이름이나 라벨은 영어로 적습니다. 스킬 배율 표에는 게임에 있는 행이, 레벨업 소재 표에는 어떤 레벨이 빠져 있을 수 있습니다. 판끼리 달라 싣지 않은 것이며, 그 스킬에 그 배율이 없거나 그 레벨에 소재가 필요 없다는 뜻이 아닙니다. 적 목록은 판끼리 일치할 때만 적을 약점이나 저항 아래에 싣기 때문에, 어떤 저항 목록에 없는 적도 그 저항을 가질 수 있습니다. 에이전트의 생일은 공식 사이트가 그 에이전트의 「생일 축하해」 게시물을 올리는 날짜입니다. 공식 영상은 공식 사이트 해당 언어판의 캐릭터 플레이·전투 정보 게시물에 삽입된 YouTube 영상입니다. 티어표, 파티 구성, 육성, 어떤 에이전트를 뽑을지는 「커뮤니티 공략」(/ko/community/)에만 있습니다. 티어표 하나와 에이전트별 공략 페이지가 있으며, 모든 평가와 추천은 이름이 밝혀진 플레이어의 것으로 링크와 그 플레이어가 플레이한 버전과 서버가 붙어 있습니다. 다른 페이지는 이를 인용하지 않습니다.",
			"모든 페이지에 Markdown 버전이 있습니다: 끝의 슬래시를 빼고 `.md`를 붙입니다.",
		],
		pages: '페이지',
		home: '홈페이지: 각 색인 페이지. 색인 페이지가 모든 페이지를 나열합니다',
		full: '모든 페이지를 한 파일로 합친 것',
		digest: '각 페이지의 답, 주의 사항, 날짜, 출처(본문 제외)',
		json: '모든 언어의 모든 페이지와 다른 이름(JSON)',
		otherLanguage: '이 색인의 다른 언어',
		more: '더 보기',
	},
};

/** UI labels for the facts shown on every page, in both outputs. */
export const LABELS = {
	en: {
		appliesTo: 'Applies to',
		caveat: 'Caveat',
		effectiveDate: 'Source dated',
		lastVerified: 'Last verified',
		aliases: 'Also written',
		sources: 'Sources',
		art: 'Art',
		artBy: 'HoYoverse, from the official site',
		markdown: 'Markdown',
		page: 'Page',
		otherLanguage: 'Other language',
		allPages: 'All pages',
		home: 'Home',
		pageList: 'list of all pages',
		unofficial: 'unofficial',
		sections: 'Sections',
	},
	'zh-TW': {
		appliesTo: '適用範圍',
		caveat: '注意事項',
		effectiveDate: '來源日期',
		lastVerified: '最後查證',
		aliases: '其他寫法',
		sources: '出處',
		art: '美術',
		artBy: 'HoYoverse，取自官方網站',
		markdown: 'Markdown',
		page: '頁面',
		otherLanguage: '其他語言',
		allPages: '所有頁面',
		home: '首頁',
		pageList: '所有頁面清單',
		unofficial: '非官方',
		sections: '分類',
	},
	'zh-CN': {
		appliesTo: '适用范围',
		caveat: '注意事项',
		effectiveDate: '来源日期',
		lastVerified: '最后查证',
		aliases: '其他写法',
		sources: '出处',
		art: '美术',
		artBy: 'HoYoverse，取自官方网站',
		markdown: 'Markdown',
		page: '页面',
		otherLanguage: '其他语言',
		allPages: '所有页面',
		home: '首页',
		pageList: '所有页面清单',
		unofficial: '非官方',
		sections: '分类',
	},
	ja: {
		appliesTo: '対象',
		caveat: '注意点',
		effectiveDate: '出典の日付',
		lastVerified: '最終確認',
		aliases: '別表記',
		sources: '出典',
		art: 'アート',
		artBy: 'HoYoverse、公式サイトより',
		markdown: 'Markdown',
		page: 'ページ',
		otherLanguage: '他の言語',
		allPages: 'すべてのページ',
		home: 'ホーム',
		pageList: 'ページ一覧',
		unofficial: '非公式',
		sections: 'セクション',
	},
	ko: {
		appliesTo: '적용 범위',
		caveat: '주의 사항',
		effectiveDate: '출처 날짜',
		lastVerified: '마지막 확인',
		aliases: '다른 표기',
		sources: '출처',
		art: '아트',
		artBy: 'HoYoverse, 공식 사이트에서',
		markdown: 'Markdown',
		page: '페이지',
		otherLanguage: '다른 언어',
		allPages: '모든 페이지',
		home: '홈',
		pageList: '페이지 목록',
		unofficial: '비공식',
		sections: '섹션',
	},
};

/** Format a Date (or date string) as YYYY-MM-DD. */
export function isoDate(d) {
	return new Date(d).toISOString().slice(0, 10);
}
