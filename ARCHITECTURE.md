# How the code fits together

```text
browser ──> apps/web (Next.js, :3000) ──/api──> apps/api (FastAPI, :8000) ──> Postgres
                                                      │
                                                      ├──> photos on disk
                                                      └──> UPCitemdb, Claude
```

The browser only talks to the web app, which passes `/api/*` on to the API. All rules and prices live in the API; the web app only displays them.

## An item's life

```text
scanned → photographed → awaiting approval → approved → exported → listed → sold → shipped
```

| Moves to | When |
| --- | --- |
| photographed | It has a photo |
| awaiting approval | It also has a title and a price |
| approved | You approve it, which locks the price. It needs a category too |
| exported | It's written to a file |
| listed, sold, shipped | You say so |
| failed | eBay rejected it. Fix it and approve again |
| ended | You ended the listing. Approve it to list again |
| archived | You're not selling it |

Editing an approved item sends it back for approval.

## Where to look

**API: `apps/api/src/garage_ebay/`**

| To change | Open |
| --- | --- |
| Fees, discount, market price | `services/pricing.py` |
| Barcode checks, approval, allowed status moves | `services/items.py` |
| What Claude is told, and which model | `services/claude.py` |
| The background research job and retries | `services/research.py` |
| The eBay file | `services/exports.py` |
| Category search | `services/categories.py` |
| Photo cleaning and storage | `services/photos.py` |
| Tables | `models.py` |
| What the API accepts and returns | `schemas.py` |
| Web addresses | `routes/` |

**Web: `apps/web/`**

| To change | Open |
| --- | --- |
| A screen | `app/` (one folder per page) |
| A part of a screen | `components/` |
| Buttons, fields, the big number, the main button's spot | `components/ui.tsx` |
| Colors, text sizes | `app/globals.css` |
| The menu | `components/nav.tsx` |
| Status names, filters, sorting, totals | `lib/items.ts` |
| Home's table and its Filter menu | `components/item-table.tsx`, `components/filter-menu.tsx` |
| Saving boxes in the background, and retries | `lib/boxes.ts` |
| The live camera, shared by the barcode and photo steps | `lib/camera.ts`, `components/camera.tsx` |
| Calls to the API | `lib/api.ts` |

**Test app: `apps/demo/`**

`server.py` runs the real API on the `garage_ebay_demo` database with a stand-in for Claude, and passes page requests to its own copy of the web app. `static/` holds the pretend phone, its camera and the sample boxes in `boxes.json`.

## What happens when you add a photo

1. `routes/photos.py` checks the upload. `services/photos.py` shrinks it and strips its metadata.
2. For the first photo, the reply goes out straight away and research starts in the background, as an async job on the event loop. It holds no thread while it waits for Claude or the database. Only reading the photo files and matching the category run on threads.
3. `services/research.py` looks up the barcode, then sends the photo and facts to Claude.
4. Claude searches the web and returns a title, description, category and comparable listings.
5. `services/pricing.py` takes the middle price of the good matches. Fewer than 3 is marked low confidence.
6. Home and the item page refresh every 5 seconds and show the result.

If something fails, the item shows why and you can try again. Failed attempts don't use up a retry, but Anthropic may still charge for them.

## Choices worth knowing

- **Claude picks comparables; Python does the maths.** Prices are repeatable and easy to check.
- **Research runs inside the API** instead of a separate queue. It's simpler, and a job lost to a restart is marked failed.
- **Exports are stored as sent,** so "Download again" always gives the same file.
- **`data/draft-header.csv` is eBay's own header,** byte for byte. A test fails if it changes.
- **`data/categories.csv.gz` is eBay's US category list** from June 2026. Replace it when eBay publishes a new one.

See [apps/api/README.md](apps/api/README.md) for tests, checks and database changes.
