# Tracker table v1.2 (approved)

Status: approved by Nick Shlepov, 18 December 2026. Cookie names were checked on 18 December 2026 against the Open Cookie Database and, where it had no entry, against vendor or documentation pages (see the check record). Hosts were not systematically checked and stay "assumed". Used by the rule-based baseline (plan/baseline-spec-v1.md). Never edited after the first run on dev; any change needs a new version and a new hash.

## What the table is for

A rule-based baseline reads a captured website bundle and reports possible tracking by looking each cookie name and each requested host up in this table. Nothing else. If a cookie or host is not in the table, the baseline says nothing about it (unknown is never a finding).

## How matching works

- Cookie names: exact and case-sensitive. A trailing `*` means "starts with".
- Hosts: a requested host matches if it equals the pattern or ends with `.` + pattern.
- One finding per vendor per issue type, named by the cookie name if the vendor has a cookie in the capture, otherwise by the host.
- "Tracking before consent": a table item present in the capture taken before any choice. "Rejection not honoured": a table item still present after Reject.
- Not in the table on purpose: OpenStreetMap, YouTube and Vimeo embeds, Google Fonts, reCAPTCHA, Intercom, and cookies for login, sessions, CSRF, routing, or the consent choice itself.

## The rows

| # | Vendor | Cookie names | Hosts |
|---|--------|--------------|-------|
| 1 | Google Analytics | `_ga`, `_ga_*`, `_gid`, `_gat`, `_gat_*`, `_gac_*`, `__utma`, `__utmb`, `__utmc`, `__utmt`, `__utmv`, `__utmz`, `_dc_gtm_*`, `FPLC` | `google-analytics.com`, `analytics.google.com` |
| 2 | Google Tag Manager (host only) | none | `googletagmanager.com` |
| 3 | Google Ads and DoubleClick | `IDE`, `DSID`, `_gcl_au`, `_gcl_aw`, `_gcl_dc`, `_gcl_gb`, `_gcl_gs`, `__gads`, `__gpi` | `doubleclick.net`, `googlesyndication.com`, `googleadservices.com` |
| 4 | Meta Pixel and Facebook plugins | `_fbp`, `_fbc` | `connect.facebook.net`, `facebook.net` |
| 5 | LinkedIn Insight Tag | `bcookie`, `lidc`, `UserMatchHistory`, `AnalyticsSyncHistory`, `li_sugr`, `li_fat_id` | `snap.licdn.com`, `px.ads.linkedin.com` |
| 6 | Hotjar | `_hjSessionUser_*`, `_hjSession_*`, `_hjid`, `_hjFirstSeen`, `_hjAbsoluteSessionInProgress`, `_hjIncludedInSessionSample*`, `_hjTLDTest` | `hotjar.com`, `hotjar.io` |
| 7 | Microsoft (Clarity and Advertising/UET, one vendor) | `_clck`, `_clsk`, `CLID`, `ANONCHK`, `MUID`, `MR`, `_uetsid`, `_uetvid` | `clarity.ms`, `bat.bing.com`, `bat.bing.net`, `c.bing.com` |
| 8 | TikTok Pixel | `_ttp`, `_tt_enable_cookie` | `analytics.tiktok.com`, `business-api.tiktok.com` |
| 9 | X (Twitter) ads | `personalization_id`, `muc_ads` | `ads-twitter.com`, `analytics.twitter.com`, `analytics.x.com` |
| 10 | Pinterest Tag | `_pin_unauth`, `_pinterest_ct_ua`, `_derived_epik`, `_epik` | `ct.pinterest.com`, `s.pinimg.com` |
| 11 | Snapchat Pixel | `_scid`, `_scid_r`, `sc_at` | `sc-static.net`, `tr.snapchat.com` |
| 12 | Amazon Ads | `ad-id`, `ad-privacy` | `amazon-adsystem.com` |
| 13 | Adobe Analytics and Experience Cloud | `s_cc`, `s_sq`, `s_vi`, `s_fid`, `s_ecid`, `AMCV_*`, `AMCVS_*`, `demdex` | `omtrdc.net`, `demdex.net`, `2o7.net`, `adobedtm.com` |
| 14 | Matomo (cloud) | `_pk_id.*`, `_pk_ses.*`, `_pk_ref.*`, `_pk_cvar.*` | `matomo.cloud`, `innocraft.cloud` |
| 15 | Mixpanel | `mp_*` | `mixpanel.com`, `mxpnl.com` |
| 16 | Segment | `ajs_user_id`, `ajs_anonymous_id`, `ajs_group_id` | `segment.com`, `segment.io` |
| 17 | HubSpot tracking | `__hstc`, `__hssc`, `__hssrc`, `hubspotutk` | `hs-scripts.com`, `hs-analytics.net` |
| 18 | Criteo | `cto_bundle` | `criteo.com`, `criteo.net` |
| 19 | Taboola | `t_gid`, `t_pt_gid`, `taboola*` | `taboola.com` |
| 20 | Outbrain | `obuid` | `outbrain.com` |
| 21 | FullStory | `fs_uid` | `fullstory.com` |
| 22 | Heap | `_hp2_id.*`, `_hp2_ses_props.*` | `heapanalytics.com` |
| 23 | Amplitude | `amplitude_id_*` | `amplitude.com` |
| 24 | Quantcast | `__qca` | `quantserve.com` |
| 25 | The Trade Desk | `TDID`, `TDCPM` | `adsrvr.org` |
| 26 | Xandr (AppNexus) | none | `adnxs.com` |

## Decisions by Nick (18 December 2026)

1. Google Tag Manager has its own row, host only. 2. No plain hosts such as `facebook.com`, `linkedin.com`, `tiktok.com`, `snapchat.com`, `pinterest.com`, `hubspot.com`, `t.co`, `platform.twitter.com`. 3. `IDE` stays, matched by name only.

## Name check record (18 December 2026)

Method: every cookie name was looked up in the Open Cookie Database (public, github.com/jkwakman/Open-Cookie-Database, downloaded the same day). Names it did not cover were searched on the web.
Confirmed in the database: all names in rows 1, 3 to 12 (except as listed below), 13 (Adobe), 14 (Matomo, all four, including `_pk_cvar`), 15, 17, 19 to 20, 22 to 25. Microsoft names also confirmed on the Microsoft Clarity cookie page.
Confirmed outside the database: `ajs_*` (Twilio Segment documentation), `fs_uid` (Fullstory help centre), `cto_bundle` (a third-party cookie site, weaker evidence).
Confirmed only partly: `_hp2_id.*` and `_hp2_ses_props.*` (database has the names without the app-id suffix); `trc_cookie_storage` is listed under Yahoo, not Taboola, so removed.
Removed because no public source confirmed them: `_gcl_ag`, `_uetmsclkid`, `ttclid` (normally a URL parameter), `tt_chain_token`, `_sctr`, `cto_bidid`. Removed because of the review: `fr`, `SM`, `test_cookie`, `mtm_*` (the database confirms Matomo's `mtm_consent` cookies store the consent choice), `li_giant` and `_gaexp` (listed as functional or Optimize, a retired test tool).
Not checked: the host column. The database mostly has no host data, so hosts rest on general knowledge of each vendor's script and pixel domains.
Note: the database labels some listed names (Hotjar, `li_fat_id`) as "functional". The baseline does not use cookie categories; it flags a service by what the service is (analytics, advertising, social), as rubric v0.2 will say.
Known risk accepted: `mp_*` (matches any cookie starting `mp_`) and `IDE` (generic name).
