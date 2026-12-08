---
title: "Combat mechanics"
description: "Attribute Anomalies deal damage based on ATK; Disorder ends one with extra damage, and Daze Stuns an enemy."
appliesTo: "Zenless Zone Zero, mechanics as players measured them in versions 1.0 to 2.1"
caveat: "Players measured these values in versions 1.0 to 2.1, before the first Wind agent (version 3.0) and the first Lumiflux agent (version 3.1)."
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
---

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
