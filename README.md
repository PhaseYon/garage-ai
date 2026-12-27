# garage-ebay

Turns boxed items into eBay listings. Scan the barcode, snap a photo, and Claude identifies the item, finds the going price and writes the listing. You approve, download one file, and upload it to eBay.

It runs on your computer. It never logs in to eBay or posts anything for you.

## Start it

You need Docker, [uv](https://docs.astral.sh/uv/), Node 24 and [pnpm](https://pnpm.io/).

```bash
./start.sh
```

Open http://localhost:3000. Press Ctrl+C to stop. The database keeps running in Docker until you run `docker compose stop`.

### Turn on AI pricing

Without a key everything still works, but you type the details and prices yourself.

1. Create a key in the [Claude Console](https://platform.claude.com/) and add some credit. This is separate from a claude.ai subscription.
2. Put it in `apps/api/.env`, which git ignores:

   ```text
   ANTHROPIC_API_KEY=your-key
   ```

3. Restart the app.

Expect very roughly $0.20 to $0.50 per item. That's an estimate, so check the Console after your first few and set a spending limit there.

## Use it

Home lists every box, newest first, with its price and status, and shows what you'd make from everything unsold. Filter sorts by price or shows one status, such as To approve or Research failed. You can always set your own price on an item.

| Step | Where | What you do |
| --- | --- | --- |
| 1. Scan | Scan | On your phone, point the camera at the barcode, take a photo and tap Next. The type starts as New sealed; change it above the photo. On a computer, type the barcode or use a USB scanner, and upload a photo |
| 2. Approve | Home | Press Filter, then To approve. Check the price and category, change what you like, tick and approve |
| 3. Export | Home | Press Filter, then Ready to export, then Export to download one file with everything you approved |
| 4. Upload | [Seller Hub](https://www.ebay.com/sh/reports/uploads) | Upload the file, then check eBay's results for failed rows |
| 5. Publish | [eBay drafts](https://www.ebay.com/sh/lst/drafts) | Add photos and anything eBay asks for, then publish |
| 6. Track | Home | Open the item and mark it listed, sold and shipped |

**Price** = the middle price of matching listings, minus your discount. The default discount is 20%. Change it in Settings (the gear), or per item.

**You'd make** = the price minus estimated eBay fees, before shipping. eBay prices the label from the box's weight, size and destination, so the app can't know it. If the buyer pays shipping, eBay also charges its fee on that amount.

### Good to know

- Don't open and re-save the file in Excel. It can drop leading zeros from barcodes.
- eBay's file only accepts New or Used. For open box and for parts, pick the condition on eBay.
- The file can't carry photos, because eBay needs them on a public website.
- An exported item can't be edited. If eBay rejects it, mark it rejected, fix it and approve it again.

### Use it from your phone

The app has no login, so only do this on your home Wi-Fi.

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

The test app shows the same screens as the real app but has its own database and photos, so it can't touch your real items. Prices are made up, and nothing is sent to Claude or UPCitemdb. Both apps can run at the same time.

To check that every screen still works, start the test app and run the click-through test. It deletes the boxes in the test app first.

```bash
cd apps/api
uv run --with playwright playwright install firefox
uv run --with playwright python ../demo/click_through.py
```

## Your data

- **Photos:** `apps/api/data/photos`. Location data is removed.
- **Everything else:** Postgres, in a Docker volume. `docker compose down -v` deletes it for good.
- **Sent out:** the barcode goes to UPCitemdb. Photos, barcode, condition and hints go to Anthropic when AI pricing is on.

## The code

Start with [ARCHITECTURE.md](ARCHITECTURE.md). Rules for contributors and AI agents are in [AGENTS.md](AGENTS.md).
