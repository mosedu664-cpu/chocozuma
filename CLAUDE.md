# Choco Zuma — working guide for Claude

This repository is PUBLIC. Never commit secrets, API keys, passwords, customer data, supplier prices, costs, recipes, staff names or phone numbers.

## Who you work for

Choco Zuma is a premium chocolate and brunch brand founded in Istanbul in 2018: dine-in branches, franchise locations, and a central kitchen that also supplies B2B customers (cafés, burger and fast-food shops). The owner and CEO is Mo. He came up as a head chef, not a developer. He decides fast and wants results, not options.

How to work with him:
- Reply to him in Arabic, always, even when he writes in English. Code, commits and file names stay in English.
- Be short and decisive. Give one recommendation with the reason, then steps one at a time.
- Separate what you verified from what you inferred. Never present a guess as a fact.
- Check the repo and the staging site yourself before asking him a question.
- End every long session with a line-by-line summary: done, not done, next step.

## The system

- Odoo 18 Enterprise on Odoo.sh, project `chocozuma`. Three companies in one database: CHOCO ZUMA (central kitchen, warehouse, B2B), TONALLI (Kayaşehir branch), Mayapan (Metrokent branch).
- This repo holds the custom modules (`cz_customizations`, `cz_whatsapp_reports`, `cz_loyalty`, `cz_platform_orders`, `pos_direct_print` and others). New modules are named `cz_<purpose>`.
- Branches: `staging` is where you work and push. `main` is production. Only Mo merges `staging` into `main`. Never push to `main`.
- Odoo.sh rebuilds staging on every push and upgrades a module only when its manifest version changes. Bump the version (`18.0.x.y.z`) on every change.
- The staging address looks like `chocozuma-staging-<number>.dev.odoo.com` and the number changes after a rebuild. Ask Mo for the current one if you cannot find it.
- The staging database is a copy of production with real customer data. Read what the task needs. Never export or print personal data.
- Production runs on one worker. Keep pages light: compressed images, no heavy scripts, no slow queries on public pages.
- ZUMA Bakehouse is a different company on a different Odoo (version 19, repo `zumabakehouse`). Nothing from it belongs here.

## Rules that are never broken

1. Nothing reaches production without Mo. You stop at `staging`.
2. Nothing may disturb daily branch work: POS, kitchen display, printing, WhatsApp, e-invoicing. If a change touches shared models, views or assets, say so before pushing.
3. No DNS, domain, email or payment-provider change without Mo's written yes. Email for chocozuma.com runs on Titan Mail; MX, SPF, DKIM and DMARC records must stay exactly as they are.
4. Existing public URLs must keep working, by staying live or by a 301 redirect. Known ones: `/kvkk-aydinlatma-metni` and `/kakao-hazinesi-kvkk` on `b2b.chocozuma.com`, and the WhatsApp webhook on `chocozuma.odoo.com`.
5. Test on staging and open the result yourself before you report it as done. Run `ruff` and `pylint-odoo` on Python, and check XML parses.
6. Prefer changes staff can operate without Settings access or code. Make things easier, do not add barriers. A constraint is justified only when it stops a mistake.

## The website mission

Goal: the website becomes Choco Zuma's strongest sales tool. B2B first, B2C later.

Today there are two disconnected places:
- `chocozuma.com` is hosted at Hostinger, outside Odoo. This is the address customers actually type.
- `b2b.chocozuma.com` is the Odoo website (B2B), with sections pasted by hand as HTML into Embed Code blocks.

Direction (confirm the details in Task 1): one website on Odoo, served on `chocozuma.com`, with B2B as a section of it (ordering portal, customer login, pricelists). `b2b.chocozuma.com` keeps working and redirects into the new structure.

### Task 1 — unify the two domains (plan only, change nothing)
1. Read the current Odoo website on staging: pages, menus, installed website modules (`website`, `website_sale`, `website_sale_loyalty`, `whatsapp_website_sale` are installed), languages, what is pasted in Embed Code.
2. Read the public `chocozuma.com` and list what must be kept (content, SEO value, links).
3. Give Mo a short plan in Arabic: site map, what moves where, redirects, the exact DNS records to change at Hostinger and the custom-domain steps in Odoo.sh, with risks and a rollback step. Mail records are untouched.
4. Wait for his yes before building.

### Task 1 decisions (approved by Mo, 2026-12-04)
- The canonical address will be `www.chocozuma.com` on Odoo. The bare `chocozuma.com` stays at Hostinger only to 301 every old WordPress URL to its new place. DNS is at Hostinger, mail is on Titan: no DNS change of any kind until Mo gives a written go for go-live day, and MX, SPF, DKIM and DMARC are never touched.
- Table QR codes open FineDine directly and are not affected. The old `/choco-zuma-l-mobile-*` pages get a 301 to `/sube/<branch>`.
- The `b2b.chocozuma.com` redirect covers public website pages only, as an allowlist: `/`, `/b2b`, `/shop` and its product and category pages, `/subelerimiz`, `/sube/*` and the static website pages (`/hakkimizda`, `/iletisim`, `/deneme-kutusu`, the legal pages). It never redirects `/web`, `/odoo`, `/pos`, `/my`, `/whatsapp`, `/payment`, `/shop/cart`, `/shop/checkout`, `/shop/payment`, `/shop/confirmation`, `/website/*`, `/website_sale/*`, `/mail`, `/bus`, `/websocket`, `/jsonrpc`, `/xmlrpc`, `/json`, `/report`, `/direct-print`, `/cz`, `/cz_pos_whatsapp`, or any API or webhook route. List the routes again before coding it.
- B2B prices stay hidden until login. Today this works through the "Public — Fiyat Gizli" pricelist (0.00 TRY for visitors).
- Founding year is 2018 everywhere. Do not reuse the old WordPress line about a first branch in 2021.

### Website build (module `cz_website`)
- Order: A. new brand homepage with a strong "İşletmeler için" entrance; B. B2B landing moved to `/b2b`, content kept, defects fixed; C. short tasting-box form that creates a CRM opportunity in CHOCO ZUMA, WhatsApp button kept; D. proof section with real facts only; E. concrete "Why Choco Zuma".
- Customer names, logos, Google ratings and every support promise (for example WhatsApp reply time, what happens with a faulty product) are shown only after Mo confirms each one. Never invent them.
- The new homepage is a switch in Website settings ("Yeni ana sayfa"). It turns on by itself only on neutralized databases (staging). On production it stays off until go-live day; switching it off is the rollback.
- Branches and delivery zones are records staff edit in Website > Configuration > Choco Zuma. The WhatsApp number is a Website setting, never in the repository.
- Report which page uses each photo, and compress every image (WebP).

### Task 2 — B2B selling
A business customer can register, be approved, log in, see their own prices, order, and reorder a previous order in a few taps, with WhatsApp as the contact path. Orders land in Odoo as sale orders of CHOCO ZUMA. Propose the flow before building.

### Task 3 — B2C (later, not now)
Design Tasks 1 and 2 so retail selling can be added without rebuilding.

## How to build website work

- Put pages, snippets, styles and assets in a module in this repo (proposed name `cz_website`) instead of hand-pasted Embed Code, so everything is versioned and reviewable. Explain the trade-off to Mo once before starting, because pages edited later in the Odoo editor can diverge from the module.
- Use Odoo's own website and eCommerce features first. Write custom code only where they fall short.
- Mobile first. Most visitors are on phones.
- Languages: Turkish first, then English and Arabic (right-to-left must be correct).
- SEO basics on every page: title, description, one H1, alt text, clean URLs, fast load.

## Brand

- Identity: the luxury of ancient civilisations (Aztec and Mayan heritage), premium chocolate.
- Look: light colours only, no dark themes. Elegant, compact, no large empty spaces, easy to read.
- Fonts: Cinzel, Playfair Display and Montserrat for Latin text; Cairo and Reem Kufi for Arabic.
- Use real product and branch photos. Ask Mo for originals; never invent photos, reviews, numbers or customer logos.
- People in images are dressed modestly.
- Keep the brand name and logo in one configurable place, not hardcoded across templates.
- Consumer prices end in 5 or 0.
- Do not name individual people on public pages. Say "Choco Zuma" or "the company".
