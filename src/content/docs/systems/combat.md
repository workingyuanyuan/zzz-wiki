---
title: "Combat mechanics"
description: "A hit deals skill multiplier × ATK × DMG Bonus × CRIT × DEF × RES × Stun; Anomaly damage has no CRIT."
appliesTo: "Zenless Zone Zero, mechanics as players measured them in versions 1.0 to 3.2"
caveat: "The Anomaly and Disorder values are from versions 1.0 to 2.1, before the first Wind agent (version 3.0) and the first Lumiflux agent (version 3.1)."
lastVerified: 2026-12-08
aliases:
  - "戰鬥機制"
  - "战斗机制"
  - "戦闘メカニクス"
  - "전투 메커니즘"
  - "damage formula"
  - "傷害公式"
  - "伤害公式"
  - "ダメージ計算式"
  - "피해 공식"
  - "Daze"
  - "Stun"
  - "Disorder"
  - "失衡"
  - "紊亂"
  - "紊乱"
sources:
  - title: "sunnyopt, 异常伤害研究最终版，以感电为例, NGA 空洞漫游指南, posted 2024-07-15, read 2026-12-08"
    url: https://bbs.nga.cn/read.php?tid=40883092
  - title: "DunkeyDun, 紊乱的机制和结算方式, NGA 空洞漫游指南, posted 2024-07-13, edited 2024-07-14, read 2026-12-08"
    url: https://bbs.nga.cn/read.php?tid=40866902
  - title: "DunkeyDun, 记录一下2.1版本异常伤害底层机制改动, NGA 空洞漫游指南, posted 2025-08-07, read 2026-12-08"
    url: https://bbs.nga.cn/read.php?tid=44788948
  - title: "DunkeyDun, 深入了解冻结机制，备战冰异常版本, NGA 空洞漫游指南, posted 2024-11-26, edited 2024-11-30, read 2026-12-08"
    url: https://bbs.nga.cn/read.php?tid=42567215
  - title: "DunkeyDun, 深入解读1.1版本失衡连携机制，三大规则助你延长失衡时间, NGA 空洞漫游指南, posted 2024-08-19, edited 2024-08-20, read 2026-12-08"
    url: https://bbs.nga.cn/read.php?tid=41331117
  - title: "Cbea311, 关于喧响值, NGA 空洞漫游指南, posted 2024-07-13, read 2026-12-08"
    url: https://bbs.nga.cn/read.php?tid=40862555
  - title: "Version 1.4 \"A Storm of Falling Stars\" Update Details"
    url: https://zenless.hoyoverse.com/en-us/news/127445
  - title: "Version 3.0 \"A Sleepwalker's Confession\" Update Announcement"
    url: https://zenless.hoyoverse.com/en-us/news/164775
  - title: "Version 3.1 \"The Long Goodbye\" Update Announcement"
    url: https://zenless.hoyoverse.com/en-us/news/165414
  - title: "ユウ吉, 【ゼンゼロ】ダメージ計算式、ダメージ倍率を徹底解説！, GAME WALKER, posted 2024-08-08, edited 2025-12-28, read 2026-12-23"
    url: https://game-walker.com/zenzero_damage/
  - title: "ダメージ計算式, ゼンレスゾーンゼロ Wiki*, read 2026-12-23"
    url: https://wikiwiki.jp/zenless/%E3%83%80%E3%83%A1%E3%83%BC%E3%82%B8%E8%A8%88%E7%AE%97%E5%BC%8F
  - title: "マル江, 【ゼンゼロ】照最終裁決のダメージ計算式と理想ビルド【検証】, note, posted 2026-09-15, read 2026-12-23"
    url: https://note.com/malue_48964/n/nc416d8f67ae9
  - title: "えるあく, 【ゼンゼロ】あまりにも情報が少ないから書き残しておく雑記, えるあくの乱数調整, posted 2024-07-11, read 2026-12-23"
    url: https://eruakudiary.hatenablog.com/entry/2024/07/11/195256
  - title: "ブレイク, ゼンレスゾーンゼロ Wiki*, read 2026-12-23"
    url: https://wikiwiki.jp/zenless/%E3%83%96%E3%83%AC%E3%82%A4%E3%82%AF
  - title: "Arche-Lightning, 【ゼンゼロ】クラレッタは会心率と防御力どっちを優先？ニャン運到来でW会心を実測検証, アラおじのゲーム・ガジェット備忘録, posted 2026-09-29, read 2026-12-23"
    url: https://www.araoji-game.com/entry/zenzero020
  - title: "H311crozz, The Effectiveness of Mixing Defense Shred and PEN Ratio [ZZZ 2.2], HoYoLAB, read 2026-12-23"
    url: https://www.hoyolab.com/article/41060247
  - title: "儀玄, ゼンレスゾーンゼロ Wiki*, read 2026-12-23"
    url: https://wikiwiki.jp/zenless/%E5%84%80%E7%8E%84
  - title: "狛野真斗, ゼンレスゾーンゼロ Wiki*, read 2026-12-23"
    url: https://wikiwiki.jp/zenless/%E7%8B%9B%E9%87%8E%E7%9C%9F%E6%96%97
  - title: "《绝区零》2.0 仪玄攻略, 17173, posted 2025-06-08, read 2026-12-23"
    url: https://news.17173.com/content/06082025/180602006.shtml
  - title: "猫冬MT, 【绝区零攻略图鉴】狛野真斗：音擎/驱动盘/配队讲解, Bilibili, posted 2025-10-18, read 2026-12-23"
    url: https://www.bilibili.com/video/BV11pWbzYEeL/
  - title: "クラレッタの評価とおすすめパーティ編成・凸効果, GameWith, read 2026-12-23"
    url: https://gamewith.jp/zenless/560588
---

## Damage of a hit

Damage = skill multiplier × ATK × DMG Bonus × CRIT × DEF × RES × DMG taken × Stun.[^8][^9]

Bonuses inside one zone add up; different zones multiply. The number on screen drops the decimals.[^8][^10] Some attacks have one more factor of their own, such as bullets that weaken over distance.[^9]

| Zone | Value | Evidence |
| --- | --- | --- |
| Skill multiplier | The DMG Multiplier of the move at its skill level | Game text |
| ATK | (Base ATK of agent and W-Engine × (1 + ATK%) + flat ATK) × (1 + in-combat ATK%) + in-combat flat ATK | Players' guides: before combat[^8][^9], in combat[^9] |
| DMG Bonus | 1 + all DMG bonuses that apply to the hit | Players' tests[^10] |
| CRIT | 1 + CRIT DMG on a critical hit, otherwise 1; on average 1 + CRIT Rate × CRIT DMG | Players' guides[^8][^9] |
| DEF | Attacker's level value ÷ (attacker's level value + enemy's effective DEF) | Players' tests[^8][^10] |
| RES | 1 − RES + RES reduction + RES ignored: 1.2 against a weakness, 1 with neither, 0.8 against a resistance | 1.2 and 1: players' tests[^8][^10]; 0.8: players' guides[^11] |
| DMG taken | 1 + increases − reductions of the DMG the enemy takes; one guide knows of no such increase since the beta test[^9] | Players' guides, which disagree[^8][^9] |
| Stun | The Stun DMG Multiplier while the enemy is Stunned, otherwise 1; the base is 150%, and buffs add to it | 1.5: players' tests[^13]; adding buffs: players' guides[^12] |

### Enemy DEF

Effective DEF = DEF × (1 − DEF reduction − DEF ignored) × (1 − PEN Ratio) − PEN, and never below 0.[^9][^14] With PEN or PEN Ratio on the Drive Discs, computed and shown damage differed by about 1%.[^10]

DEF = the enemy's base DEF × its level value ÷ 50. Above Lv. 60 the DEF of most enemies stops rising. The gap between the two levels has no effect of its own.[^8][^9]

| Level | 1 | 10 | 20 | 30 | 40 | 50 | 60 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Level value[^9] | 50 | 94 | 172 | 281 | 421 | 592 | 794 |

| Enemy | Base DEF[^9] | DEF from Lv. 60 |
| --- | --- | --- |
| Thanatos | 45 | 714.6 |
| Dullahan | 58 | 921.04 |
| Notorious - Thanatos and the bosses of version 1.1 | 60 | 952.8 |

Version 2.3 added a Lv. 70 enemy with 1,590 DEF.[^9]

DEF multiplier of a Lv. 60 attacker:

| Enemy DEF | No PEN | 24% PEN Ratio | 40% DEF reduction | Both |
| --- | --- | --- | --- | --- |
| 921.04 | 46.3% | 53.1% | 59.0% | 65.4% |
| 952.8 | 45.5% | 52.3% | 58.1% | 64.6% |
| 1,590 | 33.3% | 39.7% | 45.4% | 52.3% |

### Sheer DMG and Sharp DMG

- Sheer DMG uses Sheer Force in place of ATK and ignores enemy DEF, so PEN Ratio and DEF reduction do nothing for it. Enemy RES still applies.[^15][^17]
- Sheer Force = 0.3 × ATK + 0.1 × Max HP for [Yixuan](/agents/yixuan/)[^15][^17] and [Manato](/agents/manato/)[^16][^18]. Manato with 18,996 HP and 1,920 ATK: 1,899.6 + 576 = 2,475.6; the stat screen shows 2,475.[^18]
- Sheer DMG bonuses are a zone of their own, multiplied with the DMG Bonus zone.[^15]
- [Claret](/agents/claret/)'s skills deal Sharp DMG, which uses her DEF in place of ATK.[^19] With 2,031, 2,275 and 2,298 DEF, the same critical hit dealt 80.22 damage per point of DEF each time.[^13]
- On a critical hit, Sharp DMG takes the Laceration DMG bonus in place of CRIT DMG. CRIT Rate above 100% is the chance of a second Laceration check on the same hit.[^13][^19] That second check raised one hit of Claret from 73,003 to 182,508, 2.5 times as much.[^13]

### Worked examples

[Soldier 11](/agents/soldier-11/) at Lv. 50 with 1,509 ATK hits a Lv. 50 Tyrfing with the first hit of her Basic Attack.[^8] Tyrfing is weak to Ice and Ether only. Its base DEF of 36 is worked out from the 14 damage numbers shown in the game: each fits 36 and no other whole number, so any one of them predicts the other 13.

| Step | Calculation | Result |
| --- | --- | --- |
| ATK | (691 agent + 50 core skill + 496 W-Engine) × (1 + 22%) | 1,509.14 |
| Skill multiplier × ATK | 53.6% × 1,509 | 808.82 |
| Enemy DEF | 36 × 592 ÷ 50 | 426.24 |
| DEF zone | 592 ÷ (592 + 426.24) | 0.5814 |
| RES zone | No weakness or resistance | 1 |
| Damage | 808.82 × 0.5814 | 470.25, shown as 470 |

| Tyrfing's level | 754 ATK: computed | 754 ATK: shown[^8] | 1,509 ATK: computed | 1,509 ATK: shown[^8] |
| --- | --- | --- | --- | --- |
| 10 | 362.68 | 362 | 725.84 | 725 |
| 20 | 334.23 | 334 | 668.90 | 668 |
| 30 | 301.21 | 301 | 602.81 | 602 |
| 40 | 267.29 | 267 | 534.93 | 534 |
| 50 | 234.97 | 234 | 470.25 | 470 |
| 60 and 70 | 205.60 | 205 | 411.47 | 411 |

[Zhao](/agents/zhao/)'s Final Verdict adds damage from her Max HP: 28% for each second of charge at skill level 16, ×1.4 with her sixth Mindscape Cinema, so 28% × 5 × 1.4 = 196% after 5 s. Against a Lv. 60 Dullahan, weak to Ice:[^10]

| Max HP | Calculation | Computed | Shown, less the 212 of an uncharged hit[^10] |
| --- | --- | --- | --- |
| 10,759 | 10,759 × 196% × 794 ÷ (794 + 921.04) × 1.2 | 11,715.36 | 11,715 |
| 13,506 | 13,506 × 196% × 794 ÷ (794 + 921.04) × 1.2 | 14,706.53 | 14,706 |

A Stunned enemy took 273,761 from the critical hit of Claret that dealt 182,508 without Stun: 1.5 times as much.[^13]

## Anomaly damage

Anomaly DMG = Anomaly multiplier × ATK × DMG Bonus × Anomaly Proficiency ÷ 100 × DEF × RES × DMG taken × Stun × level multiplier.[^1]

- Attribute Anomalies and Disorder have no CRIT multiplier.[^2]
- The level multiplier is 1 at level 1 and 2 at level 60, and rises evenly in between.[^1]
- From version 2.1 Anomaly damage can defeat an enemy.[^3]

## Attribute Anomalies

| Attribute | Anomaly | Damage and effect |
| --- | --- | --- |
| Physical | Assault, then Flinch | |
| Fire | Burn | |
| Ice | Freeze and Frostbite, ended by Shatter | Shatter: 500% of ATK[^4]; Frostbite: CRIT DMG taken +10%[^4] |
| Electric | Shock | 125% of ATK each time it deals damage[^1] |
| Ether | Corruption | |

Flinch, Frostbite, Burn, Shock and Corruption last 10 s unless another Anomaly replaces them.[^2]

### Freeze and Shatter

- A full Ice buildup inflicts Freeze and Frostbite together. Frostbite usually lasts 10 s; its +10% CRIT DMG taken adds to the attacker's CRIT DMG.[^4]
- A Frozen enemy's Daze does not decay.[^4]
- Freeze ends in Shatter when it runs out, when the last hit of any move lands, when the enemy takes Anomaly damage, or when the enemy is Stunned.[^4]
- For more than 0.5 s and less than 1 s after Freeze begins, moves and Anomaly damage cannot Shatter it; being Stunned still does. An Ultimate's animation stops every timer, so the enemy stays in that window until the animation ends.[^4]
- Very large mechanical enemies cannot be Frozen, and a full Ice buildup Shatters them at once. An enemy launched into the air cannot be Frozen.[^4]

## Disorder

Inflicting an Anomaly on an enemy that suffers another ends the first and deals Disorder. The multipliers hold for 0 < T < 10, where T is the seconds since the first Anomaly began and the first Anomaly lasts its base 10 s; ⌊ ⌋ rounds down.[^2]

| Anomaly ended | Disorder multiplier of ATK[^2] |
| --- | --- |
| Flinch (Physical) | 450% + 7.5% × ⌊10 − T⌋ |
| Frostbite (Ice) | 450% + 7.5% × ⌊10 − T⌋ |
| Burn (Fire) | 450% + 50% × ⌊2 × (10 − T)⌋ |
| Shock (Electric) | 450% + 125% × ⌊10 − T⌋ |
| Corruption (Ether) | 450% + 62.5% × ⌊2 × (10 − T)⌋ |

- Disorder takes the stats of the agents who built up the first Anomaly, not those of the agent who triggers it.[^2]
- Disorder ends Frostbite but not Freeze.[^4]

## Daze and Stun

- An enemy at 100% Daze is Stunned by the last hit of an agent's own move. A Defensive Assist, a Bangboo, a summon or [Nicole](/agents/nicole/)'s energy field leaves it at 100% until such a hit lands.[^5]
- The Stun DMG Multiplier, shown under the Daze bar, is the extra damage a Stunned enemy takes.[^5]
- The Stun time stops for 1 s when the enemy is Stunned, and again each time a hit starts a Chain Attack. A hit that lands during such a 1 s stop still starts a Chain Attack and uses a point, but does not stop the Stun time for another 1 s, unless it uses the last point: then a new 1 s stop replaces the one running.[^5]
- Without Hollow Zero Resonia effects, the longest Stun of an enemy that is never Frozen lasts T + N + 1 seconds, where T is its Stun time and N its Chain Attack points.[^5]

## Chain Attacks

| Enemy | Chain Attack points in a full squad[^5] |
| --- | --- |
| Normal | 1 |
| Elite | 2 |
| Boss | 3 |

- A Chain Attack starts when the on-field agent lands the last hit of a move that can start one (most Basic Attack combos, Special Attacks, Chain Attacks and Ultimates) on an enemy that is Stunned or that the hit Stuns.[^5]
- Opening the agent choice uses a point at once, even if the Chain Attack is cancelled. The points return when the Stun ends.[^5]
- Each agent can be chosen once in a run of Chain Attacks; after the run breaks, any agent can be chosen again while points remain.[^5]

## Decibels and Ultimate

| Action | Decibels in version 1.0, 11 agents tested[^6] |
| --- | --- |
| Perfect Dodge | 20 |
| Defensive Assist | 225 |
| Chain Attack | about 150 to over 200, by agent |
| Assault, Burn, Freeze or Shock | 170 |
| Shatter | 0 |
| Disorder (Burn ended by Shock) | 255 |

Version 1.4 counts each agent's Decibels separately. It raised the Decibels gained from hitting enemies, passes part of them to the other agents, and lowered the Decibels from Attribute Anomalies and Disorder on Normal and Elite enemies. An Ultimate restores 1 Assist Point instead of 3.[^7]

[^1]: [sunnyopt, 异常伤害研究最终版，以感电为例, NGA 空洞漫游指南](https://bbs.nga.cn/read.php?tid=40883092)
[^2]: [DunkeyDun, 紊乱的机制和结算方式, NGA 空洞漫游指南](https://bbs.nga.cn/read.php?tid=40866902)
[^3]: [DunkeyDun, 记录一下2.1版本异常伤害底层机制改动, NGA 空洞漫游指南](https://bbs.nga.cn/read.php?tid=44788948)
[^4]: [DunkeyDun, 深入了解冻结机制，备战冰异常版本, NGA 空洞漫游指南](https://bbs.nga.cn/read.php?tid=42567215)
[^5]: [DunkeyDun, 深入解读1.1版本失衡连携机制，三大规则助你延长失衡时间, NGA 空洞漫游指南](https://bbs.nga.cn/read.php?tid=41331117)
[^6]: [Cbea311, 关于喧响值, NGA 空洞漫游指南](https://bbs.nga.cn/read.php?tid=40862555)
[^7]: [Version 1.4 "A Storm of Falling Stars" Update Details](https://zenless.hoyoverse.com/en-us/news/127445)
[^8]: [ユウ吉, 【ゼンゼロ】ダメージ計算式、ダメージ倍率を徹底解説！, GAME WALKER](https://game-walker.com/zenzero_damage/)
[^9]: [ダメージ計算式, ゼンレスゾーンゼロ Wiki*](https://wikiwiki.jp/zenless/%E3%83%80%E3%83%A1%E3%83%BC%E3%82%B8%E8%A8%88%E7%AE%97%E5%BC%8F)
[^10]: [マル江, 【ゼンゼロ】照最終裁決のダメージ計算式と理想ビルド【検証】, note](https://note.com/malue_48964/n/nc416d8f67ae9)
[^11]: [えるあく, 【ゼンゼロ】あまりにも情報が少ないから書き残しておく雑記, えるあくの乱数調整](https://eruakudiary.hatenablog.com/entry/2024/07/11/195256)
[^12]: [ブレイク, ゼンレスゾーンゼロ Wiki*](https://wikiwiki.jp/zenless/%E3%83%96%E3%83%AC%E3%82%A4%E3%82%AF)
[^13]: [Arche-Lightning, 【ゼンゼロ】クラレッタは会心率と防御力どっちを優先？ニャン運到来でW会心を実測検証, アラおじのゲーム・ガジェット備忘録](https://www.araoji-game.com/entry/zenzero020)
[^14]: [H311crozz, The Effectiveness of Mixing Defense Shred and PEN Ratio \[ZZZ 2.2\], HoYoLAB](https://www.hoyolab.com/article/41060247)
[^15]: [儀玄, ゼンレスゾーンゼロ Wiki*](https://wikiwiki.jp/zenless/%E5%84%80%E7%8E%84)
[^16]: [狛野真斗, ゼンレスゾーンゼロ Wiki*](https://wikiwiki.jp/zenless/%E7%8B%9B%E9%87%8E%E7%9C%9F%E6%96%97)
[^17]: [《绝区零》2.0 仪玄攻略, 17173](https://news.17173.com/content/06082025/180602006.shtml)
[^18]: [猫冬MT, 【绝区零攻略图鉴】狛野真斗：音擎/驱动盘/配队讲解, Bilibili](https://www.bilibili.com/video/BV11pWbzYEeL/)
[^19]: [クラレッタの評価とおすすめパーティ編成・凸効果, GameWith](https://gamewith.jp/zenless/560588)
