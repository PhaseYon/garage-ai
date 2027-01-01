# garage-ebay

Turns boxed items into eBay listings. Photograph the label, and Claude works out the product, finds the going price and writes the listing. You download one file and upload it to eBay.

It runs on your computer, or [online](#put-it-online). It never logs in to eBay or posts anything for you.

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

Only the Anthropic key is required. Without a sold-price key, or if it's rejected, Claude uses the other site and the web, which is less reliable. The terminal shows a warning when a site refuses a request.

A test box cost about 0.2 cents. Each web search adds about 1 cent. Every box uses 1 to 10 to research its price and 1 to 3 to find its weight, so expect about 2 to 13 cents a box plus what Claude reads. A box that's hard to identify can use up to 22 in all. A retry costs the same as a new box. Real boxes haven't been measured, so check the Console after your first few and set a spending limit there.

### Turn on logins

Only people you invite can log in. The Sign up button just says sign-ups are closed.

1. Create a free app at [Clerk](https://clerk.com/) with email login.
2. In its dashboard, set the access mode to **Invite-only**, then create your own user under **Users**.
3. Under **Sessions**, add this to the session token:

   ```json
   { "email": "{{user.primary_email_address}}" }
   ```

4. Copy `apps/web/.env.example` to `apps/web/.env.local` and paste the publishable key.
5. In `apps/api/.env`, set `CLERK_ISSUER` to Clerk's Frontend API URL, `CLERK_SECRET_KEY` to its secret key and `OWNER_EMAIL` to your own email. The secret key is only used to email invites.
6. Run `./start.sh` and log in.

Every garage is private: its own boxes, exports, people and settings. To let someone into yours, type their email under Settings → People. They get an email with a link.

| Access | Allows |
| --- | --- |
| Can look | See every box and price, change nothing |
| Can change | Also scan, edit, archive, delete, and mark boxes listed, sold and shipped |
| Owner | Also export, invite people and change the garage's settings |

To give someone a garage of their own, press **Start another garage** in Settings and type their email. It starts empty, they own it, and you can't see inside. Only `OWNER_EMAIL` can start garages.

Clerk's free development mode allows 100 people. Past that, Clerk needs a domain you own.

### Turn on monitoring

Every priced box saves a trace: each lookup, what Claude was told and answered, tokens, token cost and errors. Traces stay in Postgres until you delete them, with or without the accounts below.

- **Alarms, [Sentry](https://sentry.io/):** put the project's DSN in `SENTRY_DSN`. Then add an alert with the trigger "An event or issue activity is captured" that emails you, throttled to 60 minutes. An error is sent for every 3 boxes that fail in a row, and for every crash.
- **Charts, [Grafana Cloud](https://grafana.com/):** copy `OTEL_EXPORTER_OTLP_ENDPOINT` and `OTEL_EXPORTER_OTLP_HEADERS` from your stack's OpenTelemetry tile. Put quotes around the headers, because they have a space in them. The free plan keeps traces for 14 days.

Both go in `apps/api/.env`. To read the latest traces yourself:

```bash
docker compose exec db psql -U garage garage_ebay_live -c "select trace_id, name, ended_at - started_at as took, error, attributes from spans order by started_at desc limit 30"
```

## Use it

**Next up** on Home says what needs you first: boxes to ship, then ones eBay rejected, ones missing something, and ones ready to export. Below it are your boxes, with a tab for each stage.

| Step | Where | What you do |
| --- | --- | --- |
| 1. Scan | Scan | Photograph the label, close and sharp. "Add another" takes up to 5 labels per box. Claude starts as soon as you press Next. Then photograph the closed box for the listing, or skip it. Write the number you see on the box and press Done. Move on to the next box while Claude works. You can also type the product name instead |
| 2. Check | Home | Look over the names, prices and categories. To change one, open it and press Edit |
| 3. Export | Home | Press Export on one box, on a few you selected, or under Next up for every ready one. You get one file, named by its batch number. A box needs a title, photo, price and every field eBay requires for its category |
| 4. Upload | [Seller Hub](https://www.ebay.com/sh/reports/uploads) | Upload the file, then check eBay's results for failed rows. The Exports page links to each of these places |
| 5. Publish | [Scheduled listings](https://www.ebay.com/sh/lst/scheduled) | Delete anything wrong. The rest go live by themselves 24 hours after the export. On your computer, the file makes [drafts](https://www.ebay.com/sh/lst/drafts) instead, and you add photos and publish there |
| 6. Track | Home | Press Mark listed, Mark sold, then Mark shipped. Every press has an Undo |
| 7. Count it | Money | See what you made each week, what sells best and what's still to come. "Download for taxes" gives you every sale in one file |

Pressed the wrong thing, or need an earlier stage? The ⋯ menu on a box moves it to any stage, and archives or deletes it. Archived boxes are under the Archived tab, and Unarchive brings them back.

**Price** = the market price Claude decides from recent sales and a deep web search, minus your discount. Sales count more than what shops ask. The page of a box shows the reasoning and every listing behind it. The default discount is 20%. Change it in Settings, or per box.

**You'd make** = the price minus estimated eBay fees and shipping. Shipping is free for the buyer, so the label comes out of this amount. Claude looks up the packed weight and size online, and the app finds the USPS Ground Advantage price for an average distance. It's rough, because the real cost depends on where the buyer lives. You can correct the weight with Edit. Type the real cost after a sale, and Money uses that instead.

**Retry pricing,** at the bottom of a box's page, starts over from the label and shows both answers side by side. It never changes an eBay listing. On a box that isn't exported, you can use the new answer and undo it.

### Good to know

- Box 12 shows up as `GE-12` on eBay orders, so you know which box to grab. Set a shelf while scanning to find it faster.
- "Ship by" is 3 business days after the sale, because that's the handling time in the listing. It doesn't know about holidays.
- Claude only sees the label photos. The other one is for the listing.
- If the label only has a part number, Claude searches the web for it, at most 3 times. If the brand, category or a field eBay requires is still missing, it searches again for that. Each search costs 1 cent.
- A box counts as new and sealed unless the label says otherwise, such as "refurbished". You can change it with Edit.
- Notes on the box, such as "don't sell", are ignored.
- If Claude can't tell what it is, the app shows you the label and asks. Photograph the label again or type the product, and pricing starts.
- **New label photos,** on a box's page and in Edit, replaces the label with up to 5 new photos and prices the box again. The box keeps its number, shelf and listing photos. If it already has a listing, the new answer waits beside the old one, like any retry. It costs the same as a new box.
- Don't open and re-save the file in Excel. It can change the file.
- Upload a scheduled file within 24 hours, before its start time passes.
- A drafts file only accepts New or Used and has no photos. For open box and for parts, pick the condition on eBay.
- An exported box can't be edited. Exported by mistake? Press Undo on the Exports page before you upload it. If eBay rejects it, choose "eBay rejected it" in its ⋯ menu, edit it, then press Export again.

### Put it online

This gives you scheduled listings with photos, and a live camera on your phone. Nothing stays running between boxes. Lambda, SQS and Neon have free monthly allowances, and S3 charges for the photos you keep.

1. [Turn on logins](#turn-on-logins).
2. **Database:** create a project at [Neon](https://console.neon.tech/) in AWS US East 2 (Ohio). Press Connect, turn off connection pooling and copy the address.
3. **Website:** [import the repo on Vercel](https://vercel.com/new) with `apps/web` as the root directory, and add `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY`. It gives you the website's address. Nothing loads there until step 6.
4. Put these in `apps/api/.env.production`, which git ignores. Everything else comes from `apps/api/.env`.

   ```text
   DATABASE_URL=the address from Neon
   WEB_URL=https://your-site.vercel.app
   S3_BUCKET=a new name nobody else uses
   ```

5. **AWS:** sign in, then deploy. Run the second line again after any change to the API.

   ```bash
   aws login --profile garage
   ./infra/deploy.sh
   ```

6. In Vercel, set `API_URL` to the address it prints, then redeploy.

`S3_BUCKET` belongs only in `.env.production`. On your computer, photos stay on disk and exports make drafts.

### Use it from your phone

Online, open the site on your phone and choose Install or Add to Home screen in the browser's menu. It then opens like an app.

On your computer, `./start.sh live` has no login, so anyone on the same Wi-Fi who opens the address can use it. Only do this at home.

Your phone opens `http://<your computer's address>:3000`. "Take photo" opens your phone's own camera. The live camera inside the page only works over HTTPS.

On Windows with WSL, other devices usually can't reach the app at first. Mirrored networking should fix that, though this hasn't been tested here: add the lines below to `C:\Users\<you>\.wslconfig`, run `wsl --shutdown`, start again, and allow port 3000 through Windows Firewall.

```text
[wsl2]
networkingMode=mirrored
```

## Try it with made-up boxes

```bash
./apps/demo/start.sh
```

Open http://localhost:3100/phone for a pretend phone, or http://localhost:3100/boxes for the computer version. Press **Fill with fake boxes** in the Test app panel to get two garages with three months of made-up sales. On the pretend phone, click a box and take its photos.

The test app shows the same screens as the real app but has its own database and photos, so it can't touch your real boxes. Prices are made up, and nothing is sent to Claude, the lookup sites or Clerk. Both apps can run at the same time.

- **Log in as** shows the app as someone else: one who can only look, one who can change things, or the owner of another garage.
- **Simulate a box** shows one box go from label to price, step by step. The steps are scripted.
- **Empty it** shows what a new garage looks like.

To check that every screen still works, start the test app and run the click-through test. It deletes the boxes in the test app first.

```bash
cd apps/api
uv run --with playwright playwright install firefox
uv run --with playwright python ../demo/click_through.py
```

## Your data

- **Photos:** `apps/api/data/live-photos` for `live`, `apps/api/data/photos` for the website, or S3 when online. Location data is removed. In S3, label photos are private and kept until you replace them or delete the box.
- **Everything else:** Postgres, in a Docker volume or on Neon. `docker compose down -v` deletes the Docker one for good.
- **Sent out:** when AI pricing is on, the label photos go to Anthropic, and the product name and condition go to Anthropic, SoldComps and CompsAPI. Frankfurter, the free exchange-rate site, only gets a currency code. Online, anyone with the link can open a photo of a closed box, because eBay has to load it. If you add their keys, Grafana gets the pricing traces and Sentry gets errors.

## The code

Start with [ARCHITECTURE.md](ARCHITECTURE.md). Rules for contributors and AI agents are in [AGENTS.md](AGENTS.md).
