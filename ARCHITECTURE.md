# How the code fits together

```text
browser ──> apps/web (Next.js, :3000) ──/api──> apps/api (FastAPI, :8000) ──> Postgres
                                                      │
                                                      ├──> photos on disk
                                                      └──> SoldComps, CompsAPI, Claude
```

The browser only talks to the web app, which passes `/api/*` on to the API. All rules and prices live in the API; the web app only displays them.

## An item's life

```text
scanned → ready → exported → listed → sold → shipped
```

| Moves to | When |
| --- | --- |
| ready | Pricing is done, and it has a title, a category and a price |
| exported | You press Export. It's written to a file, and its price is locked |
| listed, sold, shipped | You say so |
| failed | eBay rejected it. Edit it, then press Export it again |
| ended | You ended the listing. Press List it again to put it back in the next file |
| archived | You're not selling it |

## Where to look

**API: `apps/api/src/garage_ebay/`**

| To change | Open |
| --- | --- |
| Fees, discount, how many sales are enough | `services/pricing.py` |
| When an item is ready, allowed status moves | `services/items.py` |
| What Haiku is told | `services/claude.py` |
| The research steps | `services/research.py` |
| The queue and its retries | `services/queue.py` |
| Sold-price lookups | `services/market.py` |
| Request limits for each site | `services/sites.py` |
| The label, price and listing tests, and their cases | `evals/` |
| The eBay file | `services/exports.py` |
| Category search | `services/categories.py` |
| Photo cleaning and storage | `services/photos.py` |
| Who can do what | `routes/access.py`, `services/auth.py` |
| Traces and error reports | `tracing.py` |
| Tables | `models.py` |
| What the API accepts and returns | `schemas.py` |
| Web addresses | `routes/` |

**Web: `apps/web/`**

| To change | Open |
| --- | --- |
| A screen | `app/(app)/` (one folder per page) |
| A part of a screen | `components/` |
| Buttons, fields, the big number, the main button's spot | `components/ui.tsx` |
| Colors, text sizes | `app/globals.css` |
| The homepage and login | `app/page.tsx`, `app/login/` |
| Who gets in, and managing people | `components/login-gate.tsx`, `components/people.tsx` |
| The menu | `components/nav.tsx` |
| Status names, filters, sorting, totals | `lib/items.ts` |
| Home's table and its Filter menu | `components/item-table.tsx`, `components/filter-menu.tsx` |
| Saving boxes in the background, and retries | `lib/boxes.ts` |
| The live camera, and both photo steps | `lib/camera.ts`, `components/camera.tsx`, `components/take-photo.tsx` |
| Calls to the API | `lib/api.ts` |

**Test app: `apps/demo/`**

`server.py` runs the real API on the `garage_ebay_demo` database with stand-ins for Claude and the lookup sites, and passes page requests to its own copy of the web app. `static/` holds the pretend phone, its camera and the sample boxes in `boxes.json`.

## What happens when you scan a box

Every box waits in a queue, which is just the `items` table: `research_state` is `waiting` and `research_at` says when to start. One worker in the API takes the oldest waiting box and works on up to 8 at once, all async.

1. **Scan:** `services/research.py` sends up to 5 label photos to Haiku in one call, which returns the product and its condition. This starts before the photo of the closed box is taken. It can search the web for a part number. If it can't tell, the app asks you and waits. A name typed on the Scan page skips this step.
2. **Listing:** Haiku reads the product name and writes the title, description and category, and picks search words. This is saved straight away.
3. **Sales:** SoldComps returns recent sales, and Haiku marks the bad matches by row number.
4. **Price:** with at least 3 good sales in 60 days, Haiku decides the market price, explains it and says if it's confident.
5. **More data:** with fewer sales, or if Haiku isn't confident, CompsAPI adds older sales and live listings, and Haiku tries again.
6. **Web search:** if that isn't enough either, Haiku decides once more and can search the web.
7. **Your price:** `services/pricing.py` takes off the discount and works out the fees.

The photo of the closed box is separate: it's for the listing, and Claude never sees it. Only step 1 sees the label, so a note on the box can't affect the price.

Home and the item page refresh every 5 seconds and show the result. With fewer than 3 good sales, or if Haiku still isn't confident, it's marked low confidence. With no price at all, the research fails.

**When something goes wrong**

| Problem | What happens |
| --- | --- |
| A site's limit for the minute is used up | The next request waits its turn |
| A site still says "too many requests" | The box waits until the site allows more. After 3 tries it's marked failed |
| A sold-price site is down or out of requests for the month | The other site is used. If that isn't enough, Haiku may search the web up to 3 times |
| Pricing fails | The title and description are kept, and you type a price with Edit |
| The app restarts | Unfinished boxes go back in the queue |

Each box is priced once. If you don't like the result, press Edit. Anthropic may still charge for attempts that fail.

## Logins

Clerk checks the password and signs a token. The API checks that token on every request, then looks up the email's role in the `members` table. The web app only hides things; the API is what refuses. If Clerk isn't set up, every request is refused. Only `AUTH=local`, used by `./start.sh live`, the test app and the tests, skips the login.

## Choices worth knowing

- **Haiku does every step.** It costs 1/20 as much as Sonnet per token and passed the cheap price evals. Sonnet only judges those evals.
- **Haiku marks bad matches by row number,** so it can't copy a price wrong.
- **Postgres is the queue.** Every box is already a row there, so there's nothing extra to run and nothing is lost in a restart.
- **Request counters live in memory,** which works because there is one API process. Several would need shared counters.
- **Exports are stored as sent,** so "Download again" always gives the same file.
- **`data/draft-header.csv` and `data/live-header.csv` are eBay's own headers.** A test fails if they change.
- **The S3 bucket decides the file.** With one, `services/exports.py` makes scheduled listings with photo links. Without one, it makes drafts.
- **`data/categories.csv.gz` is eBay's US category list** from June 2026. Replace it when eBay publishes a new one.

See [apps/api/README.md](apps/api/README.md) for tests, checks and database changes. GitHub runs the checks on every push and marks the commit with a tick or a cross. It never deploys anything or calls Claude or the lookup sites.
