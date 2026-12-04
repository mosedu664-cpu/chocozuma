# Choco Zuma — working guide for Claude

## Status (update at the end of every session; start every summary to Mo from here)
Last update: 2026-12-04 22:45 (second session).
- Done:
  - Tasks 1 and 2: `cz_website` merged to production (5499b10). The live B2B site lives in the repository; production matched staging after the merge.
  - Batch 1, on staging (`cz_website` 18.0.1.5.2, upgraded and checked as visitor and as TEST Kafe at phone width, no JS errors):
    - `/terms` → `/satis-sozlesmesi` (301), needed for the PayTR review.
    - Contract customers by the "Anlaşmalı müşteri" box (customer card, Sales tab); the old head list is ticked automatically on upgrade (tested locally); no list and no name in the page source.
    - Head and checkout CSS/JS in the repository.
    - Jost site-wide (body and shop/checkout CSS); headings stay Playfair.
    - "Giriş" label, "İçeriğe Atla" skip link, `/b2b#teslimat` links.
    - Brand homepage on (also switches on by itself on production at merge); tasting box in 1 tap (link under the hero buttons) or 2 taps via "İşletmeler için".
    - `b2b.chocozuma.com` → `www` 301 code for public pages only, inactive until the website domain is set (tested locally).
  - Batch 1 additions (`cz_website` 18.0.1.6.2, checked on staging as visitor at phone width, no JS errors):
    - Public B2B prices (Mo, decision 1): setting "Fiyatlar herkese açık" + "Ziyaretçi fiyat listesi" (B2B Base, set by migration). Visitors see box and per-piece price with "KDV hariç · toptan fiyat" on /b2b, /shop, product pages; no add to cart (server refuses). Members keep their own pricelist; the visitor pricelist is dropped from the session at login. Rollback: untick the setting.
    - Brand homepage switches on by itself only on staging; production keeps the B2B landing at `/` until Mo switches it on on domain day.
    - Footer: "Yarın sabah" heading and daily 14:00 countdown removed.
    - Contacts filter "Anlaşmalı müşteri" (to check the tick after the merge).
  - Croissant photo: the cheese croissant photo is already the hero of the brand homepage and the B2B landing.
- Legal texts, nothing live until Mo writes "approved" for each:
  - KVKK transfer-abroad wording pending lawyer review: Açık Rıza section 2 and Aydınlatma section 6 stay as they are. Note for the lawyer: both name Plausible as a transfer abroad, while Aydınlatma section 5 says Plausible collects no personal data.
  - KVKK texts (`/basvuru-kvkk`, `/basvuru-acik-riza`): draft 2 approved by Mo 2026-12-04 for `domain-prep` (aeee11a). Section 5 names the cookies seen on staging: session_id, frontend_lang, tz, and with a UTM link odoo_utm_source/medium/campaign (31 days).
  - Teslimat, İptal ve İade (view 4303): approved by Mo 2026-12-04 (section 7 "vadeli ödeme talebiniz ... talebiniz değerlendirilir"; "kendi soğutmalı aracımızla" stays). Goes to staging with `delivery-v1`.
- 2026-12-04 night: Mo merged Batch 1 to `main` (798c8f6, `cz_website` 18.0.1.6.5) after a backup. Mo checked production (B2B page, visitor prices, the three settings, contract customer, POS); Search Console verified; Plausible on through Odoo's own setting and counting. Claude's read-only visitor check of production: 10 public pages 200, prices shown, no cart for visitors, one Plausible script, Search Console tag present, `/terms` → `/satis-sozlesmesi`.
- `domain-prep` pushed to `staging` 2026-12-04 night (`cz_website` 18.0.1.8.0). `delivery-v1` must get a version above 18.0.1.8.0 and its migration folder renamed to that version before it goes to staging, or its migration will not run.
- Done earlier tonight: Mo merges Batch 1 (`staging` = `cz_website` 18.0.1.6.5) after 22:30, backup first. Mo checked staging on his phone as visitor and TEST Kafe and approved Batch 1. The merge carries Batch 1 only, plus:
  - Search Console meta tag (in `live/website/custom_code_head.html`; the same value verifies www later).
  - Plausible: ONLY Odoo's own setting (Website settings > SEO > Plausible Analytics, shared link of site `chocozuma.com`) adds the script. The module has no Plausible script (removed in 18.0.1.6.5) so a visit is never counted twice. In Plausible, Shields > Hostnames: allow b2b.chocozuma.com and www.chocozuma.com only (keeps staging out). Privacy page 4304 mentions Plausible (no cookies).
  - After the merge, Mo checks in Contacts > filter "Anlaşmalı müşteri" that the contract customer is ticked.
- Local branches, NOT on staging until Mo says the merge is done (they live in this container; push the session branch if the session must end):
  - `domain-prep` (0576627, 18.0.1.8.0): `/franchise` page (CRM lead + KVKK consent), `/basvuru-kvkk`, `/basvuru-acik-riza`, Odoo-side 301s for old WordPress URLs, `deploy/hostinger/htaccess.txt`. Mo's corrections still to apply (2026-12-04):
    - KVKK texts: remove Google Analytics, Meta Pixel and AWS; name only what the Odoo site really uses. Show Mo the final Turkish text before domain day.
    - Franchise thank-you: no number of days, only "en kısa sürede dönüş yapacağız". The "garanti ediyoruz" sentence stays removed.
    - Careers: WordPress form is NOT kept. `/kariyer` and every old careers URL (`/karyier/`, `/kariyer-thank-you/`, `/hiring_old/`) 301 to `/iletisim`. No "Kariyer" footer link. The .htaccess is redirects only (WordPress is switched off after domain day). Update the map and the GO list.
  - `delivery-v1` (9963fc5, 18.0.1.7.0): zones, closed days, lead-time and cut-off settings, `/cz/delivery/dates`, commitment_date on website orders, dates on /b2b, cart, product panel. Untested in Odoo. Mo's corrections before it goes to staging:
    - Never "açılıştan önce" and no fixed hour. Wording: "Teslimat günü 08:00–14:00 arasında". Delivery window is a Website setting, default 08:00–14:00.
    - Hazırlık süresi 3 days for everything. A shorter "from stock" time stays as a switch, off by default.
    - Two delivery days per zone; zones A (today Çar/Cum) and D (today Per/Cmt) to be re-spaced. Send Mo the proposed days in a small table; do not apply new days until he confirms with the driver.
    - Payment terms are not automatic: text says "after the first orders, contact us on WhatsApp".
    - Teslimat, İptal ve İade page (view 4303): draft new Turkish wording from these rules and show Mo before it goes to staging.
- Domain day: tomorrow 2026-12-05, daytime, after a small second merge (domain-prep). Mo gives his written yes before any DNS or Hostinger change. Mo sends photos of the two branches, hot chocolate and breakfast for the consumer homepage.
- Prices for "what the café earns": Mo prepares suggested selling prices (incl. KDV, ending in 0/5) for Kruvasan Midi 75 ₺, Peynirli Kruvasan Midi 97 ₺, Pain au Chocolat 97 ₺, San Sebastián Cheesecake 120 ₺/dilim, Chocolate Tiramisu 125 ₺ (B2B Base per piece, KDV hariç) and confirms the KDV rate. Nothing built yet.
- Google Business Profile for the central kitchen: Mo creates it (name, category, description and fields sent 2026-12-04).
- Next:
  1. 22:15 merge steps to Mo; after his merge: read-only check of production, then push `domain-prep` (with the corrections above) to staging.
  2. Domain day.
  3. `delivery-v1` with corrections, after Mo's answers.
  4. Batch 2, starting with tasting box follow-up (CRM task + WhatsApp alert on each request, reminder 3 days after delivery) and the funnel view in Odoo.
  5. Small fixes left: `/shop` has no H1 and og:title "Products"; `/forum` and profile pages in the sitemap; "DK-0000" placeholder; stray "*+".
- Waiting on Mo — everything, by batch:
  - Batch 1:
    - Photos for the 22 products below.
    - Domain day: a date and his written yes.
    - The logos he sent stay in Website settings, not in the repository. The croissant is confirmed real and is the hero.
  - Batch 2:
    - Real numbers he agrees to publish: businesses supplied today, deliveries per week, years of the central kitchen, districts served.
    - 1–3 customer references with written permission (name, logo or quote).
    - Photos: central kitchen and production (people dressed modestly), packaging and boxes, delivery vehicle, products in a café showcase.
    - Promises: tasting box delivery time, confirmation of the 5,000 ₺ minimum and free delivery, what is guaranteed when a product has a problem.
    - Certificates, only those that exist (food safety, halal).
    - Sales example for "what the café earns": wholesale price and suggested shelf price for 2–3 products.
    - Per customer type (café, restaurant, hotel, pastry shop): the 5–7 best-suited products.
    - Shelf life of each product, confirmed.
  - Batch 3:
    - PayTR account approval; he enters the test keys himself in Odoo.
    - Who pays the card commission.
    - Cancellation and refund wording for card payments.
  - Batch 4:
    - Priority districts.
    - Instagram link.
    - Ad budget, if any.
- Products without a real photo (22):
  - Empty Odoo image: Kruvasan Maxi (9'lu).
  - Text card only: Peynirli Kruvasan Maxi, Zeytinli Kruvasan Maxi, Brioche Somun, Pistachio Cake Cup, Carrot Cake Cup, Lotus Cup, Brownie Mousse Cup, Mini Classic Cheesecake, Mini Blueberry Cheesecake, Mini Raspberry Cheesecake, Mini Oreo Cheesecake, Kalp Cookie Pie, Fudgy Brownie, Vişneli Fudgy Brownie, Acı Sos, Soğuk Sos, Gouda Peynir Sos, Diploma Kreması, Chocolate Mousse, Lotus Kreması, Orman Meyveli Komposto.
- Staging address: `https://chocozuma-staging-43328372.dev.odoo.com` (changes after a rebuild).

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
- B2B list prices are public (Mo, 2026-12-04, replaces "hidden until login"): visitors see the "B2B Base" list price per box and per piece, "KDV hariç · toptan fiyat", and cannot order. Contract prices stay private. Rollback: untick "Fiyatlar herkese açık" in Website settings.
- Founding year is 2018 everywhere. Do not reuse the old WordPress line about a first branch in 2021.

### Website decisions (approved by Mo, 2026-12-04, second round)
- Goal: a simple site. A café owner sees the products, asks for a tasting box, gets an account, orders in two minutes, pays by bank transfer or card, and gets clear emails. Prefer standard Odoo features over custom scripts.
- One site on `www.chocozuma.com` with B2B inside it. Turkish only: no `/en`, no Arabic pages for now.
- The existing B2B site keeps working as it is: tasting box builder (`/deneme-kutusu`), CRM, portal, checkout and emails. No new tasting form.
- `/kakao-hazinesi-kvkk` stays live. It belongs to the branch loyalty program and is linked from WhatsApp messages.
- Design system of the live B2B site: colour tokens `--ink #231A11`, `--ink2 #4A3A2C`, `--dim #8A7460`, `--amber #E8A33D`, `--deep #C77E1E`, `--cream #FBEFD9`, `--bg1 #FFF7EF`, `--bg2 #FCE4CB`, `--card #FFFDF9`; Playfair Display headings; Jost body text; primary button is an amber-to-deep gradient pill. This replaces the font list in "Brand".
- Words never used on the site: "taze", "fırından taze", "sağlıklı". No testimonials, customer names, logos, ratings or support promises until Mo confirms each one.
- Odoo API access: write only to the staging URL (`*.dev.odoo.com`). Never send a write request to `b2b.chocozuma.com` or `chocozuma.odoo.com`; reading their public pages is fine. Payment-provider keys (PayTR) are entered by Mo in Odoo, never in the repository or in chat.
- Internal handover documents stay out of this public repository.

### Website decisions (Mo, 2026-12-04, third round)
- B2B is the base of the website and the channel that must sell. The consumer side only introduces the brand: the homepage stays short (brand intro, the branches, menu link, "İşletmeler için" as the first and strongest button). No extra effort on consumer pages.
- Branches on the website: Kayaşehir and Metrokent only. Old branch URLs (`/sube/golet`, `/sube/atakent`, `/sube/beylikduzu`, `/sube/karakoy`) redirect to `/subelerimiz`.
- Visibility: everyone can browse the website and see list prices (since 2026-12-04). Ordering only for approved customers after login. Retail buying (B2C) opens later and must not need a rebuild: keep it a matter of pricelists, access settings and payment methods, not code paths written for B2B only.
- A visitor never sees a login page on `/`, `/b2b`, `/shop`, `/deneme-kutusu` or `/subelerimiz`.
- First fix in Task 3: the contract customer name visible in the page source (`window.CZ` in `custom_code_head`).
- Logo: the one already on the website record (Website settings). Do not add a logo file in the repository.

### Live site in the repository (Task 2 rules, approved by Mo, 2026-12-04)
- Single source of truth: the live website pages (views 2614, 3494, 4029, 4308, 4171, 4377 and the others brought in), their CSS and JS, and `custom_code_head` / `custom_code_footer` are changed only through this repository. Nobody edits them in the Odoo website editor or directly in the database. Content changes are requested from Claude and go through `staging` first.
- How the module holds them: it does not take ownership of the existing records (no external IDs of its own on them). On each version change it writes the content from repository files into the existing records, all languages at once (the stored `arch_db` value per language, byte for byte), after saving the current content as a snapshot record. If the database content differs from what the module last wrote (someone edited it), that version is kept as a snapshot and a warning is logged; nothing is lost.
- Nothing in the database is deleted during Task 2: old attachments, snapshots and backups stay.
- What the module holds (`cz_website/live`, see its README): 19 views with Choco Zuma content, `custom_code_footer`, and the CSS/JS files the pages load (as attachments owned by the module). The company WhatsApp number and IBAN are Website settings (block "Choco Zuma") and appear in the repository only as `{{cz:...}}` tokens. Since Batch 1, `custom_code_head`, `cz-checkout.css` and `cz-checkout.js` are in the repository too. Contract customers are a box on the customer card ("Anlaşmalı müşteri", Sales tab), never a list in the page. The other website-specific views in the database are standard Odoo copies and are not managed.
- Emergency restore: Website > Configuration > Choco Zuma > Sayfa yedekleri (system administrators), button "Geri yükle".
- The staging API key is used for reading only. Changes reach staging only through a push and the module upgrade.
- Rollback, never by uninstalling: uninstalling `cz_website` would leave the pages with their last content but break the CSS and JS files the module serves. Do not uninstall it on production.
  - Staging: revert the commit in the repository, bump the version, push. The upgrade writes the previous content back.
  - Production, normal: Mo merges the revert from `staging` into `main`; the upgrade writes the previous content back.
  - Production, emergency: restore the previous version of a page from its snapshot record (Website > Configuration > Choco Zuma). Last resort only: restore the Odoo.sh backup taken before the merge, which loses orders made after it.
- Before Mo merges Task 2 into `main`: a fresh production backup in Odoo.sh, a read-only comparison of the production public pages against staging on the same day (Turkish and English visitor views), and the merge during the day once the preparation is verified, never between 19:30 and 22:30 (Mo, 2026-12-04). Until that merge nobody edits website pages on production, and staging is refreshed from production first so `cz_website/live` holds the current production content.
- Branch history (2026-12-04): `staging` was rebuilt as `main` plus `cz_website` and this file. The old staging history is kept in `staging-old-2026-12-04`; its content was already on `main` in newer versions.
- Comparison before and after, on staging: every page as a Turkish visitor, an English visitor and a logged-in member, at phone width; HTML and screenshots must match.

### How Mo wants the work done (2026-12-04, replaces the task-by-task order)
- Only a handful of customers order from the website, so the risk is a site that does not sell. The website must become the best sales manager; B2B is the channel.
- Work in large batches; each batch must make the site sell more.
- Decide technical steps yourself, test them on staging, and report what you did.
- Ask Mo only for what is his: promises to customers, prices, wording on legal pages, anything that costs money, DNS and payment-provider changes.
- Mo merges each finished batch to `main` after a backup, never between 19:30 and 22:30.
- Still fixed: nothing may disturb POS, kitchen display, printing or WhatsApp; never uninstall `cz_website`; no secrets, customer names or internal numbers in the repository.
- Batch 1 "Open the door":
  - Task 3 fixes.
  - Brand homepage on, with "İşletmeler için" strongest.
  - Homepage to tasting box in under three taps on a phone.
  - List of products without a photo.
  - Visitor measurement (Mo's yes).
  - Domain switch (Mo's written yes on the day).
- Batch 2 "Convince":
  - A proof section from real facts only.
  - "Why Choco Zuma" in concrete terms (Mo approves the promises).
  - Landing pages per customer type.
  - Funnel view in Odoo.
  - Wording conflicts; shelf lives only with Mo's confirmation.
- Batch 3 "Make ordering easy":
  - PayTR next to bank transfer (test mode first; recommend module vs own).
  - Repeat the last order in one tap.
  - Order rules on the server.
  - Every Turkish email checked end to end.
- Batch 4 "Bring visitors":
  - District and business-type pages.
  - Share links with source tracking.
  - Anything else that brings qualified café owners.
- Branches are records staff edit in Website > Configuration > Choco Zuma > Şubeler.
- Report which page uses each photo, and compress every image (WebP).

### B2B selling goal
A business customer can register, be approved, log in, see their own prices, order, and reorder a previous order in a few taps, with WhatsApp as the contact path. Orders land in Odoo as sale orders of CHOCO ZUMA. Propose the flow before building.

### B2C (later, not now)
Design the website and B2B work so retail selling can be added without rebuilding.

## How to build website work

- Put pages, snippets, styles and assets in a module in this repo (`cz_website`) instead of hand-pasted Embed Code, so everything is versioned and reviewable. Explain the trade-off to Mo once before starting, because pages edited later in the Odoo editor can diverge from the module.
- Use Odoo's own website and eCommerce features first. Write custom code only where they fall short.
- Mobile first. Most visitors are on phones.
- Language: Turkish only for now (see Website decisions).
- SEO basics on every page: title, description, one H1, alt text, clean URLs, fast load.

## Brand

- Identity: the luxury of ancient civilisations (Aztec and Mayan heritage), premium chocolate.
- Look: light colours only, no dark themes. Elegant, compact, no large empty spaces, easy to read.
- Fonts: Playfair Display for headings, Jost for body text (see Website decisions).
- Use real product and branch photos. Ask Mo for originals; never invent photos, reviews, numbers or customer logos.
- People in images are dressed modestly.
- Keep the brand name and logo in one configurable place, not hardcoded across templates.
- Consumer prices end in 5 or 0.
- Do not name individual people on public pages. Say "Choco Zuma" or "the company".
