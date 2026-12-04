# COMPLIANCE.md - EU and German rules: where the project stands

Written by the coding agent on 2026-11-12 at the owner's request ("follow all rules").
This is an engineering checklist, **not legal advice**. Where a rule needs a person's
identity or a legal judgement, it is the owner's job (AGENTS.md: the agent must not invent
legal text). Status: done = built and tested in code; owner = needs the owner; watch = fine
now, matters if the project changes.

| Area | Rule (short) | Status | What the project does / what is left |
|---|---|---|---|
| Provider identification | German Digital Services Act (DDG) section 5: websites offered "geschäftsmäßig" need an Impressum that is easy to find | **owner** | An Imprint page is linked from every page. It shows "Pending" until the owner writes `site_content/imprint.md` (name, postal address, e-mail). Whether a non-commercial research site needs one is the owner's call; having one is the safe default. HUMAN_TODO H05. |
| Privacy notice | GDPR Art. 13: tell visitors who is responsible, what is processed, why, legal basis, recipients, retention, their rights, the right to complain | **owner** (facts done) | The Privacy page states the technical facts (no cookies, no trackers, no third-party requests, no forms; GitHub Pages logs visitor IP addresses for security). The owner adds the controller identity, contact and rights text in `site_content/privacy.md`. H05. |
| Cookies and device storage | German TDDDG section 25 / ePrivacy: storing or reading information on a visitor's device needs consent unless strictly necessary | done | The site sets no cookies and uses no local or session storage, so no consent banner is needed. Since T130/T137 one self-hosted script (`static/app.js`: the game, sortable tables, the lock countdown, archive search and a theme toggle) runs in memory only on every page; a unit test fails if it ever mentions storage, cookies, `fetch` or an external URL, if a page has an inline script or event handler, or if a script comes from anywhere but `static/`. Every page carries a Content-Security-Policy (`script-src 'self'`). |
| Third-party requests | GDPR: loading e.g. Google Fonts sends the visitor's IP to a third party without consent (LG München I, 20 Jan 2022, 3 O 17493/20) | done | No external fonts, scripts, images or embeds; a unit test checks every page and the stylesheet. Links are plain links; `referrer` is set to `no-referrer`. |
| Hosting | GDPR: hosting provider as recipient; possible transfer to the USA | **owner** | GitHub Pages (GitHub, Inc.) logs IP addresses (GitHub docs, "Data collection"). The owner's privacy notice should name GitHub as recipient and point to the GitHub Privacy Statement; the owner should check the transfer basis GitHub states (e.g. EU-US Data Privacy Framework). |
| Personal data in content | GDPR data minimisation; S12 | done | No personal data in questions, forecasts or the ledger. Wikipedia articles about people are excluded (Wikidata "instance of: human" check, fail-closed). News tool stores headline, outlet, URL and time only. |
| Data licences | CC BY 4.0 (SMARD, DWD): credit and indicate changes; ECB: cite the source; Wikimedia: attribution; CoinGecko: "Data provided by CoinGecko" with a link | done | Credits on every page, with "computed by this project" where values are derived. CoinGecko credit with link appears once crypto questions exist. |
| AI transparency | EU AI Act Art. 50: people should be told when text is AI-generated, especially published text on matters of public interest (obligations apply from 2 Aug 2026) | done | Every page has an "AI disclosure"; AI forecasters carry an "AI" label; rationales say "AI-generated text, published unedited"; each forecast shows the model version. |
| Investment recommendations | EU Market Abuse Regulation Art. 20 (shares and other financial instruments) | done / watch | No questions about shares, indices or other financial instruments. Exchange rates are ECB reference rates. Every page says "not advice". Adding stocks would need a licence and legal advice first (docs/project/DECISIONS.md). |
| Crypto | MiCA (Regulation (EU) 2023/1114): authorisation for crypto-asset services such as advice, and market-abuse rules (manipulation, misleading information) | watch | Free, general probability forecasts of daily moves are not a regulated crypto-asset service (no personalised advice, no trading, no custody) and, crypto-assets not being financial instruments, not a financial analysis under the WpHG. Conditions: no recommendations or price targets as advice, no exchange or affiliate links, the not-advice notice and the CoinGecko credit on every page showing the data, honest track record, complete Impressum. Not live until H12 (HUMAN_TODO has the steps). If the project ever earns money from it, lets visitors stake anything or gives individual recommendations, get legal advice first. This is an assessment by the agent, not legal advice. |
| Accessibility | WCAG 2.x; the European Accessibility Act targets certain commercial services | done (voluntary) | axe-core check on every page, desktop light and phone dark, in CI: 0 serious or critical violations. Charts and bars always print their numbers. |
| Human panel | GDPR consent, information, right to erasure (Art. 17) vs. an append-only public ledger | **owner** before H06 | Members must agree in writing before joining. Because the ledger is append-only and public, entries cannot be deleted later; members must be told this. Proposal in docs/project/DECISIONS.md: publish the panel only as an aggregate (median), not per pseudonym. |
| AWS mirror (CloudFront, S3) | GDPR Art. 28/44: AWS as processor, transfer basis | **owner** | The mirror (T472) is a second host: CloudFront sees the visitor's IP. The stack is in eu-north-1, the distribution keeps no access logs (`logging_config` absent, tested) and sets no cookies. The owner's privacy notice must name AWS (AWS GDPR DPA in the AWS Service Terms) before the mirror is announced. |
| Ask API (opt-in, off) | GDPR Art. 6(1)(a) consent, Art. 13, Art. 44 transfers | **owner** (H68, H69) | Off. Built to run only on an `eu.*` Bedrock profile (Terraform and handler refuse others), only after `consent: true`, no question text in logs (7-day retention), Guardrails PII filter, hard cost caps. Ergo (`global.`) sees only public as-of data in the offline replay. Needs the owner's privacy notice and the checkbox (T469). |
| Ask the Arena estimates | EU AI Act Art. 50, consumer protection, MiCA (misleading information) | done | Typed questions are answered in the browser only; every estimate carries the label "estimate, not a locked forecast, not part of the record; research project, not advice"; finance and personal questions are refused by a guard that no classifier can override (tests). |
| AI Act classification | Art. 6 (high-risk lists), Art. 50 transparency | done | Forecasts about prices, weather and attention are not a listed high-risk use; AI-generated text is labelled. Re-check if a panel or personal-data use starts. See `docs/EU_AI_ACT.md`. |
| Cloud credentials | Security of processing (Art. 32) | done | GitHub OIDC with three scoped roles, no long-lived keys, a deny-all budget action, MFA on the account (owner). |
| Secrets | Security of keys | done | Keys only as GitHub Actions secrets; the CoinGecko key is sent in a header, never in URLs, logs or the ledger. |

## What the owner should do (in this order)

1. Write `site_content/imprint.md` (H05): name, postal address, e-mail. The site picks it up
   on the next build.
2. Write `site_content/privacy.md` (H05): who is responsible and how to reach them, that
   GitHub Pages logs IP addresses (recipient GitHub, Inc., with a link to its privacy
   statement and transfer basis), the legal basis you rely on, retention as stated by
   GitHub, visitors' rights (access, erasure, objection, complaint to a data-protection
   authority). A generator from a German data-protection authority or a lawyer can help.
3. Before the human panel: decide the panel publication form (aggregate only is safest)
   and write the consent text.
4. Before the Ask API or the CloudFront mirror goes live: the privacy notice names AWS as a
   processor and the region (eu-north-1), and explains the Ask API consent (H68, H69).
