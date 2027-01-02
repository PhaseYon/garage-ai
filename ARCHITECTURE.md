# How the code fits together

```text
phone ──> web app (Vercel) ──/api──> API Lambda (FastAPI) ──────> Postgres (Neon)
  │                                       │                            ▲
  │                                       │ box id                     │ listing, price
  │                                       ▼                            │
  │                                  SQS queue ──> pricing Lambda ─────┤
  │                                                     │              │
  └── photos ──> S3 <────────── reads the label ────────┘              │
                                                        └──> Claude, SoldComps, CompsAPI, Frankfurter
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
| listed, sold, shipped | You say so. Each one saves its date, which you can change for a sale |
| failed | eBay rejected it. Edit it, then press Export again |
| ended | You ended the listing. Press List again to put it in a new file |

Every move can be undone for a few seconds, and the ⋯ menu moves a box to any other stage.

Archiving isn't a stage. It hides a box from Home and the totals, and the box keeps its place until you press Unarchive. Deleting removes its photos, price and history for good.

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
| Loading a garage's own boxes and exports | `routes/find.py` |
| Garages, people and their roles | `services/garages.py` |
| Invite emails | `services/invites.py` |
| How many requests, scans and invites are allowed | `services/limits.py` |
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
| Who gets in | `components/access.tsx`, `app/join/` |
| Managing people and garages | `components/people.tsx`, `components/garages.tsx` |
| The menu, and how often boxes refresh | `components/nav.tsx` |
| Stage names, tabs, sorting, search, ship-by dates | `lib/items.ts` |
| A box's button and its ⋯ menu | `components/item-actions.tsx` |
| The Next up cards | `lib/next-up.ts` |
| What a button does: export, move, archive, delete, undo | `lib/moves.ts` |
| Sums and weeks for Home and Money | `lib/money.ts` |
| Charts | `components/columns.tsx`, `components/ranked-bars.tsx` |
| Messages and questions | `lib/toasts.ts`, `lib/questions.ts` |
| Data kept between screens | `lib/cache.ts` |
| Saving boxes in the background, and retries | `lib/boxes.ts` |
| The home-screen icon | `app/manifest.ts`, `app/icon.svg` |
| The live camera, and both photo steps | `lib/camera.ts`, `components/camera.tsx`, `components/take-photo.tsx` |
| Calls to the API | `lib/api.ts` |

**Test app: `apps/demo/`**

`server.py` runs the real API on the `garage_ebay_demo` database with stand-ins for Claude, the lookup sites, logins and invites, and passes page requests to its own copy of the web app. `fake_boxes.py` makes two garages, with three months of sales. `static/` holds the pretend phone, its camera and the sample boxes in `boxes.json`.

## What happens when you scan a box

1. The phone shrinks the label photo, asks the API for an upload link, sends the photo straight to S3, then tells the API it's there. If the connection drops, it tries each step again up to 3 times before asking you to.
2. The API shrinks the photo, removes its location data and moves it to `labels/`. It saves the box in Postgres with `research_state` set to `waiting`, and sends the box's id to SQS.
3. SQS wakes the pricing Lambda, which does the steps below. Up to 4 boxes are priced at once, each in its own copy.

The photo of the closed box takes the same route into `photos/`, but nothing is priced from it.

**Pricing a box**

1. **Label:** `services/research.py` sends up to 5 label photos to Haiku in one call, which returns the product and its condition. This starts before the photo of the closed box is taken. It can search the web for a part number. If it can't tell, the app asks you and waits. A name typed on the Scan page skips this step.
2. **Listing:** Haiku reads the product name and writes the title, description and category, and picks search words. Then it fills in the fields eBay requires. If the brand, type, category or a required field is still missing, it tries that part again with web search. This is saved straight away.
3. **Sales:** SoldComps returns recent sales, and Haiku marks the bad matches by row number.
4. **Older sales:** with fewer than 3 good sales in 60 days, CompsAPI adds older sales and live listings.
5. **Web search:** for every box, Haiku searches the web at least once, and up to 10 times if that helps. It stops when it has good prices that agree. It reports every price for this exact product, in the currency on the page. Made-up pages are thrown out. `services/market.py` turns other currencies into dollars with Frankfurter's daily rates, and keeps similar products only when the exact one has no price anywhere. A search that takes over 90 seconds is cut off. With too few sales, it's tried again right away. If it still fails, a box that has any price goes on without it, and one without waits in the queue for another try.
6. **Price:** Haiku decides the market price, explains it and says if it's confident. Recent sales count most, and asking prices least. If it isn't confident and step 4 was skipped, CompsAPI adds its data and Haiku decides once more. It has to name a price.
7. **Your price:** `services/pricing.py` takes off the discount and works out the fees.

**Shipping:** while the listing is written, Haiku searches the web for the packed weight and size. It may not answer from memory, and `services/claude.py` throws the answer away unless its page was in the search results. `services/shipping.py` looks up the postage in USPS's own price list, `data/ground-advantage.json`, for zone 6, a rough average distance. When USPS changes its prices, add another entry with its start date. The market price already includes shipping, so the estimate only lowers "You'd make".

**Retry:** `services/retries.py` makes a hidden copy of the box, with `retry_of_id` set and the same label photos. It goes through the same queue and steps as a new scan, so the real box doesn't change. Using the retry swaps the two answers, and Undo swaps them back. A box keeps only its last retry. **New label photos** replaces the label first, then does the same. A box without a title has nothing to compare, so it starts over itself instead of making a copy. Lists, exports and box pages skip retries through `in_garage` and `find_item`.

The photo of the closed box is separate: it's for the listing, and Claude never sees it. Only step 1 sees the label, so a note on the box can't affect the price.

The app refreshes every 5 seconds while a box is being priced, and every 30 seconds otherwise. With fewer than 3 good sales, or if Haiku still isn't confident, it's marked low confidence. The research only fails when nobody, anywhere, shows a price for it or a similar product.

**When something goes wrong**

| Problem | What happens |
| --- | --- |
| A site's limit for the minute is used up | The next request waits its turn. The counters are in Postgres, so every Lambda shares them |
| A site still says "too many requests" | The box goes back in the queue until the site allows more. After 3 tries it's marked failed |
| A sold-price site is down or out of requests for the month | The other site and the web search are used |
| A web search is slow or fails while writing the listing | The box goes on with what Haiku already knows, and you can fill in the rest with Edit |
| Pricing fails | The title and description are kept, and you type a price with Edit |
| Pricing stops partway | A few minutes later another try starts from the last saved step. After 3 tries it's marked failed |
| SQS delivers a box twice | The second one sees that the box is taken or finished, and stops |
| SQS can't be reached | The box isn't saved, and the phone offers to try again |

Each box is priced once. If you don't like the result, press Edit. Anthropic may still charge for attempts that fail.

## Logins and garages

Clerk checks the password and signs a token. The API checks that token on every request and looks up the email in the `members` table, which says what each person can do in each garage. The web app only hides things; the API is what refuses. If Clerk isn't set up, every request is refused. Only `AUTH=local`, used by `./start.sh live` and the tests, skips the login. The test app replaces it with a list of made-up people.

| Role | Allows |
| --- | --- |
| Can look (`viewer`) | See every box and price |
| Can change (`editor`) | Also scan, edit, archive, delete, and mark boxes listed, sold and shipped |
| Owner (`admin`) | Also export, change the garage's settings, and invite people |

- **Each garage has its own** boxes, box numbers, batch numbers, exports, people, town, discount and goal.
- **The web app says which garage is open** in an `X-Garage` header. The API refuses it with 403 if you're not in that garage. Without the header, it opens the first one you own.
- **Another garage's box gives a 404,** the same as one that doesn't exist.
- **A garage always has an owner.** The last one can't leave or be given less access.
- **Only `OWNER_EMAIL` starts garages,** for themself or for someone else. They can't see inside a garage they gave away.
- **An invite** adds the person to `members`, then asks Clerk to email them a link to `/join`. Without `CLERK_SECRET_KEY`, they're added but no email goes out.

**Limits,** in `services/limits.py`. Past one, the API answers 429 and says when to try again. The counters are in Postgres, because Lambdas don't share memory.

| What | Most |
| --- | --- |
| Requests | 300 a minute per person |
| Boxes scanned or named | 300 a day per garage |
| Invites | 20 a day per garage |

## Choices worth knowing

- **Haiku does every step.** It costs 1/20 as much as Sonnet per token and passed the cheap price evals. Sonnet only judges those evals.
- **Haiku marks bad matches by row number,** so it can't copy a price wrong.
- **SQS wakes the pricing Lambda.** Postgres can hold a queue, but on Neon it can't start a Lambda, so something would have to keep checking it, which costs money and keeps Neon awake. Postgres still decides who works on a box, so a repeated message is harmless.
- **SQS waits 15 minutes at most.** For a longer wait, the pricing Lambda sends the box back until `research_at` has passed.
- **Photos go straight to S3** because a Lambda's own disk and memory are wiped, and a request to one can only be 6 MB.
- **Labels are private, and kept until you replace them or delete the box,** so Retry can read them again. Only `photos/` is public, because eBay has to load those.
- **Exports are stored as sent,** so downloading one again always gives the same file.
- **Every export is a batch with its own number.** An undone export's number is never used again, so no two files share one.
- **The box number is the SKU.** Box 12 is `GE-12` on eBay, so an order tells you which box to grab.
- **An export locks the price.** `exported_price` is what the file said, so changing the discount later never changes a listed box.
- **Exports name their boxes.** The web app sends the ids it shows, so a box that became ready a second ago never slips into the file.
- **`data/draft-header.csv` and `data/live-header.csv` are eBay's own headers.** A test fails if they change.
- **The S3 bucket decides the file.** With one, `services/exports.py` makes scheduled listings with photo links. Without one, it makes drafts.
- **The `category_fields` table says what eBay requires in each computer category.** It comes from eBay's own Seller Hub templates, saved on January 1, 2027 in `data/category-fields.json.gz`. Haiku fills in the fields for the category it picked, and a box isn't ready until every required one is filled. Other categories only ask for a brand and a type. If eBay changes its templates, download them again and load them in a new migration.
- **`data/categories.csv.gz` is eBay's US category list** from June 2026. Replace it when eBay publishes a new one.

See [apps/api/README.md](apps/api/README.md) for tests, checks and database changes. GitHub runs the checks on every push and marks the commit with a tick or a cross. It never deploys anything or calls Claude or the lookup sites.
