# How the code fits together

```text
phone ──> web app (Vercel) ──/api──> API Lambda (FastAPI) ──────> Postgres (Neon)
  │                                       │                            ▲
  │                                       │ box id                     │ listing, price
  │                                       ▼                            │
  │                                  SQS queue ──> pricing Lambda ─────┤
  │                                                     │              │
  └── photos ──> S3 <────────── reads the label ────────┘              │
                                                        └──> Claude, SoldComps, CompsAPI
```

The web app passes `/api/*` on to the API. All rules and prices live in the API; the web app only displays them. Photos skip both and go straight to S3.

The two Lambdas are the same code and the same Docker image, started from different files:

| | Woken by | Does | Time limit |
| --- | --- | --- | --- |
| `lambdas/api.py` | A web request | Logins, boxes, edits, exports and upload links | 30 seconds |
| `lambdas/pricing.py` | A message in SQS | Reads the label, writes the listing and finds the price | 5 minutes |

**On one computer** the same code runs without AWS: `./start.sh` starts the API and `worker.py`, which looks for waiting boxes in Postgres every second. Photos are files on disk.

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
| archived | You're not selling it. Press Unarchive to bring it back as ready, or as scanned if something is missing |

## Where to look

**API: `apps/api/src/garage_ebay/`**

| To change | Open |
| --- | --- |
| Fees, discount, how many sales are enough | `services/pricing.py` |
| When an item is ready, allowed status moves | `services/items.py` |
| What Haiku is told | `services/claude.py` |
| The research steps | `services/research.py` |
| The queue and its retries | `services/queue.py`, and `worker.py` for one computer |
| Sold-price lookups | `services/market.py` |
| Request limits for each site | `services/sites.py` |
| The label, price and listing tests, and their cases | `evals/` |
| The eBay file | `services/exports.py` |
| Category search | `services/categories.py` |
| Photo cleaning | `services/photos.py` |
| Where photos are kept, and upload links | `services/storage.py` |
| What runs on AWS, its limits and permissions | `infra/aws.yaml` |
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

1. The phone asks the API for an upload link, sends the label photo straight to S3, then tells the API it's there.
2. The API shrinks the photo, removes its location data and moves it to `labels/`. It saves the box in Postgres with `research_state` set to `waiting`, and sends the box's id to SQS.
3. SQS wakes the pricing Lambda, which does the steps below. Up to 4 boxes are priced at once, each in its own copy.

The photo of the closed box takes the same route into `photos/`, but nothing is priced from it.

**Pricing a box**

1. **Label:** `services/research.py` sends up to 5 label photos to Haiku in one call, which returns the product and its condition. This starts before the photo of the closed box is taken. It can search the web for a part number. If it can't tell, the app asks you and waits. A name typed on the Scan page skips this step.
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
| A site's limit for the minute is used up | The next request waits its turn. The counters are in Postgres, so every Lambda shares them |
| A site still says "too many requests" | The box goes back in the queue until the site allows more. After 3 tries it's marked failed |
| A sold-price site is down or out of requests for the month | The other site is used. If that isn't enough, Haiku may search the web up to 3 times |
| Pricing fails | The title and description are kept, and you type a price with Edit |
| Pricing stops partway | A few minutes later another try starts from the last saved step. After 3 tries it's marked failed |
| SQS delivers a box twice | The second one sees that the box is taken or finished, and stops |
| SQS can't be reached | The box isn't saved, and the phone offers to try again |

Each box is priced once. If you don't like the result, press Edit. Anthropic may still charge for attempts that fail.

## Logins

Clerk checks the password and signs a token. The API checks that token on every request, then looks up the email's role in the `members` table. The web app only hides things; the API is what refuses. If Clerk isn't set up, every request is refused. Only `AUTH=local`, used by `./start.sh live`, the test app and the tests, skips the login.

## Choices worth knowing

- **Haiku does every step.** It costs 1/20 as much as Sonnet per token and passed the cheap price evals. Sonnet only judges those evals.
- **Haiku marks bad matches by row number,** so it can't copy a price wrong.
- **SQS wakes the pricing Lambda.** Postgres can hold a queue, but on Neon it can't start a Lambda, so something would have to keep checking it, which costs money and keeps Neon awake. Postgres still decides who works on a box, so a repeated message is harmless.
- **SQS waits 15 minutes at most.** For a longer wait, the pricing Lambda sends the box back until `research_at` has passed.
- **Photos go straight to S3** because a Lambda's own disk and memory are wiped, and a request to one can only be 6 MB.
- **Labels are private and deleted after 30 days.** Only `photos/` is public, because eBay has to load those.
- **Exports are stored as sent,** so "Download again" always gives the same file.
- **`data/draft-header.csv` and `data/live-header.csv` are eBay's own headers.** A test fails if they change.
- **The S3 bucket decides the file.** With one, `services/exports.py` makes scheduled listings with photo links. Without one, it makes drafts.
- **The `category_fields` table says what eBay requires in each computer category.** It comes from eBay's own Seller Hub templates, saved on January 1, 2027 in `data/category-fields.json.gz`. Haiku fills in the fields for the category it picked, and a box isn't ready until every required one is filled. Other categories only ask for a brand and a type. If eBay changes its templates, download them again and load them in a new migration.
- **`data/categories.csv.gz` is eBay's US category list** from June 2026. Replace it when eBay publishes a new one.

See [apps/api/README.md](apps/api/README.md) for tests, checks and database changes. GitHub runs the checks on every push and marks the commit with a tick or a cross. It never deploys anything or calls Claude or the lookup sites.
