# garage-ebay

Turns boxed items into eBay listings. Scan the barcode, snap a photo, and the app looks up the product while Claude finds the going price and writes the listing. You approve, download one file, and upload it to eBay.

It runs on your computer. It never logs in to eBay or posts anything for you.

## Start it

You need Docker, [uv](https://docs.astral.sh/uv/), Node 24 and [pnpm](https://pnpm.io/).

```bash
./start.sh live
```

This is the private version for your own boxes: no login, real keys, and its own database (`garage_ebay_live`) and photos. `./start.sh` without `live` runs the website with its homepage and logins, and needs [Clerk](#turn-on-logins) first. Use one at a time.

Open http://localhost:3000/boxes. Press Ctrl+C to stop. The database keeps running in Docker until you run `docker compose stop`.

### Turn on AI pricing

Without any keys everything still works, but you type the details and prices yourself.

1. Create a key in the [Claude Console](https://platform.claude.com/) and add some credit. This is separate from a claude.ai subscription.
2. Create free accounts at [SoldComps](https://sold-comps.com/) and [CompsAPI](https://compsapi.com/pricing) for sold prices. Never give either one your eBay login.
3. Put the keys in `apps/api/.env`, which git ignores:

   ```text
   ANTHROPIC_API_KEY=your-key
   SOLDCOMPS_API_KEY=your-key
   COMPSAPI_API_KEY=your-key
   ```

4. Restart the app.

Only the Anthropic key is required. Without a sold-price key, or if it's rejected, Claude uses the other site or searches the web, which is less reliable. The terminal shows a warning when a site refuses a request.

Expect very roughly 2 to 8 cents per item. That's a guess, not a measurement, so check the Console after your first few and set a spending limit there.

### Turn on logins

Only people you invite can log in. The Sign up button just says sign-ups are closed.

1. Create a free app at [Clerk](https://clerk.com/) with email login.
2. In its dashboard, set the access mode to **Invite-only**, then create your own user under **Users**.
3. Under **Sessions**, add this to the session token:

   ```json
   { "email": "{{user.primary_email_address}}" }
   ```

4. Copy `apps/web/.env.example` to `apps/web/.env.local` and paste the publishable key. The secret key isn't used.
5. In `apps/api/.env`, set `CLERK_ISSUER` to Clerk's Frontend API URL and `OWNER_EMAIL` to your own email. That email is always an admin.
6. Run `./start.sh` and log in.

To let someone else in, invite them in Clerk, then add the same email under Settings → People:

| Access | Allows |
| --- | --- |
| Can look | See everything, change nothing |
| Can look and change | Scan, edit, approve and export |
| Admin | All of that, and manage people |

### Turn on monitoring

Every priced box saves a trace: each lookup, what Claude was told and answered, tokens, token cost and errors. Traces stay in Postgres until you delete them, with or without the accounts below.

- **Alarms, [Sentry](https://sentry.io/):** put the project's DSN in `SENTRY_DSN`. Then add an alert with the trigger "An event or issue activity is captured" that emails you, throttled to 60 minutes. An error is sent for every 3 boxes that fail in a row, and for every crash.
- **Charts, [Grafana Cloud](https://grafana.com/):** copy `OTEL_EXPORTER_OTLP_ENDPOINT` and `OTEL_EXPORTER_OTLP_HEADERS` from your stack's OpenTelemetry tile. The free plan keeps traces for 14 days.

Both go in `apps/api/.env`. To read the latest traces yourself:

```bash
docker compose exec db psql -U garage garage_ebay_live -c "select trace_id, name, ended_at - started_at as took, error, attributes from spans order by started_at desc limit 30"
```

## Use it

Home lists every box, newest first, with its price and status, and shows what you'd make from everything unsold. Filter sorts by price or shows one status, such as To approve or Research failed. You can always set your own price on an item.

| Step | Where | What you do |
| --- | --- | --- |
| 1. Scan | Scan | Pick the type (it starts as New sealed and stays on what you pick), then point your phone at the barcode. Pricing starts right away. On a computer, type the barcode or use a USB scanner. The photo afterwards is optional |
| 2. Approve | Home | Press Filter, then To approve. Check the price and category, change what you like, tick and approve |
| 3. Export | Home | Press Filter, then Ready to export, then Export to download one file with everything you approved |
| 4. Upload | [Seller Hub](https://www.ebay.com/sh/reports/uploads) | Upload the file, then check eBay's results for failed rows |
| 5. Publish | [eBay drafts](https://www.ebay.com/sh/lst/drafts) | Add photos and anything eBay asks for, then publish |
| 6. Track | Home | Open the item and mark it listed, sold and shipped |

**Price** = the market price Claude decides from recent sales, minus your discount. The item page shows the reasoning and every listing behind it. The default discount is 20%. Change it in Settings (the gear), or per item.

**You'd make** = the price minus estimated eBay fees, before shipping. eBay prices the label from the box's weight, size and destination, so the app can't know it. If the buyer pays shipping, eBay also charges its fee on that amount.

### Good to know

- The photo is only saved with the box, for you. Claude never sees it.
- If the barcode lookup finds nothing, the app asks for the product. Type it, and pricing starts.
- Scan as fast as you like. Boxes wait their turn, because the free barcode lookup allows 6 a minute and 100 a day.
- Don't open and re-save the file in Excel. It can drop leading zeros from barcodes.
- eBay's file only accepts New or Used. For open box and for parts, pick the condition on eBay.
- The file can't carry photos, because eBay needs them on a public website.
- An exported item can't be edited. If eBay rejects it, mark it rejected, fix it and approve it again.

### Use it from your phone

`./start.sh live` has no login, so anyone on the same Wi-Fi who opens the address can use it. Only do this at home.

Your phone opens `http://<your computer's address>:3000`. Use "Photo of barcode". "Open camera" only appears over HTTPS, because browsers block the live camera without it.

On Windows with WSL, other devices usually can't reach the app at first. Mirrored networking should fix that, though this hasn't been tested here: add the lines below to `C:\Users\<you>\.wslconfig`, run `wsl --shutdown`, start again, and allow port 3000 through Windows Firewall.

```text
[wsl2]
networkingMode=mirrored
```

## Try it with made-up boxes

```bash
./apps/demo/start.sh
```

Open http://localhost:3100/phone. Click a box and the pretend phone scans it. "Reset test data" clears everything there.

The test app shows the same screens as the real app but has its own database and photos, so it can't touch your real items. Prices are made up, and nothing is sent to Claude or the lookup sites. Both apps can run at the same time.

Open **What’s happening** and press **Simulate a box** to watch one box go from barcode to price, step by step. The steps are scripted.

To check that every screen still works, start the test app and run the click-through test. It deletes the boxes in the test app first.

```bash
cd apps/api
uv run --with playwright playwright install firefox
uv run --with playwright python ../demo/click_through.py
```

## Your data

- **Photos:** `apps/api/data/live-photos` for `live`, `apps/api/data/photos` for the website. Location data is removed.
- **Everything else:** Postgres, in a Docker volume. `docker compose down -v` deletes it for good.
- **Sent out:** the barcode goes to UPCitemdb. Photos stay on your computer. When AI pricing is on, the product name, condition and hints go to Anthropic, and the product name and condition go to SoldComps and CompsAPI. If you add their keys, Grafana gets the pricing traces and Sentry gets errors.

## The code

Start with [ARCHITECTURE.md](ARCHITECTURE.md). Rules for contributors and AI agents are in [AGENTS.md](AGENTS.md).
