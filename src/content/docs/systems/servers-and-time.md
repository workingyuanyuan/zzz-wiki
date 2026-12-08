---
title: "Servers and time"
description: "The global service has four servers; a version update starts at 06:00 UTC+8 on all of them at once."
appliesTo: "Zenless Zone Zero, global servers, version 3.4"
caveat: "Times marked server time are each server's own clock, so a Signal Search that ends at 14:59 server time closes 13 hours later on the America server than on the Asia server."
lastVerified: 2026-12-08
aliases:
  - "伺服器與時間"
  - "服务器与时间"
  - "サーバーと時間"
  - "서버와 시간"
  - "server time"
  - "daily reset"
  - "伺服器時間"
  - "サーバー時間"
  - "서버 시간"
sources:
  - title: "Version 3.4 \"The Finality of the Day\" Update Announcement"
    url: https://zenless.hoyoverse.com/en-us/news/167559
  - title: "V3.4 Limited-Time Channels"
    url: https://zenless.hoyoverse.com/en-us/news/167503
  - title: "What Time is Daily Reset in Zenless Zone Zero (ZZZ)?, The Escapist, 2024-07-04"
    url: https://www.escapistmagazine.com/what-time-is-daily-reset-in-zenless-zone-zero-zzz/
---

## Two kinds of time

| Kind | Written as | Version 3.4 example |
| --- | --- | --- |
| One instant on every server | (UTC+8) in the English and Chinese editions, (JST) or (KST) in the Japanese and Korean ones, one hour later on the clock | Update start 2026-12-02 06:00 (UTC+8), 07:00 (JST) |
| Each server's own clock | (server time) | Signal Search end 2027-01-12 14:59 (server time) |

A version update starts at 06:00 UTC+8 on every server and takes about 5 hours. A Signal Search that starts "after the update" opens when the maintenance ends. Version 3.4 runs 42 days, until 2027-01-13 06:00 (UTC+8).

## Servers

| Server | Server time[^1] | Daily reset[^1] |
| --- | --- | --- |
| America | UTC-5 | 04:00 server time |
| Europe | UTC+1 | 04:00 server time |
| Asia | UTC+8 | 04:00 server time |
| TW, HK, MO | UTC+8 | 04:00 server time |

## One end time on each server

| Server | 2027-01-12 14:59 server time is | 2026-12-02 06:00 UTC+8 is |
| --- | --- | --- |
| America | 2027-01-13 03:59 (UTC+8) | 2026-12-01 17:00 server time |
| Europe | 2027-01-12 21:59 (UTC+8) | 2026-12-01 23:00 server time |
| Asia | 2027-01-12 14:59 (UTC+8) | 2026-12-02 06:00 server time |
| TW, HK, MO | 2027-01-12 14:59 (UTC+8) | 2026-12-02 06:00 server time |

The Japanese and Korean editions give the 3.4 Signal Search end as 2027-01-12 15:59 (JST) and (KST): the Asia server's 14:59, which on the America and Europe servers is not the end.

[^1]: [What Time is Daily Reset in Zenless Zone Zero (ZZZ)?, The Escapist, 2024-07-04](https://www.escapistmagazine.com/what-time-is-daily-reset-in-zenless-zone-zero-zzz/)
