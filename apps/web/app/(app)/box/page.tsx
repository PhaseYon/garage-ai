"use client";

import Link from "next/link";
import { redirect, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect } from "react";
import { BoxTopBar } from "@/components/box-top-bar";
import { NextStep } from "@/components/item-actions";
import { BoxDetails, ListingDetails, ShippingDetails } from "@/components/item-details";
import { ItemEditor } from "@/components/item-form";
import { AddPhoto, ItemPhotos, LabelPhotos } from "@/components/item-photos";
import { ItemResearch } from "@/components/item-research";
import { ProductName } from "@/components/product-name";
import { RetryPricing } from "@/components/retry-pricing";
import { SaleDetails } from "@/components/sale-details";
import { StageTracker } from "@/components/stage-tracker";
import {
  BigNumber,
  BottomBar,
  Button,
  buttonClass,
  cardClass,
  ErrorText,
  LoadingRows,
  Message,
  OutsideLink,
} from "@/components/ui";
import { useApi, usePolling } from "@/lib/cache";
import { money } from "@/lib/format";
import { useNow } from "@/lib/hooks";
import {
  boxPage,
  canNameProduct,
  isEditable,
  isResearching,
  isSold,
  isUnfinished,
  itemName,
  needsName,
  needsOnlyPhoto,
  PHOTO,
  statusText,
} from "@/lib/items";
import { useMe } from "@/lib/me";
import { archiveItems, deleteItems, ITEMS, itemPath } from "@/lib/moves";
import { attempt } from "@/lib/toasts";
import type { FullItem, Item } from "@/lib/types";

const PRICING_MS = 5_000;
const QUIET_MS = 30_000;

function priceReason(item: FullItem, garageDiscount: number): string | undefined {
  if (!isEditable(item)) return undefined;
  if (item.final_price) return "Your own price.";
  if (!item.market_price) return undefined;
  const discount = item.discount_percent ?? garageDiscount;
  return discount
    ? `${discount}% under the ${money(item.market_price)} market price.`
    : "The same as the market price.";
}

function shippingWords({ shipping_cost, shipping_estimate }: Item): string {
  if (shipping_cost) return ` and ${money(shipping_cost)} shipping`;
  return shipping_estimate ? ` and about ${money(shipping_estimate)} shipping` : ", before shipping";
}

function Price({ item, full }: { item: Item; full?: FullItem }) {
  const { garage } = useMe();
  if (!item.price) {
    return (
      <p className="text-3xl font-light text-soft">
        {isResearching(item) ? "Finding the price…" : "No price yet"}
      </p>
    );
  }
  return (
    <div>
      <BigNumber>{money(item.sold_price ?? item.price)}</BigNumber>
      <p>
        {isSold(item) ? "You made about " : "You’d make about "}
        {money(item.payout ?? 0)} after eBay’s fees
        {shippingWords(item)}
      </p>
      {isEditable(item) && (
        <p className="min-h-6 text-soft">
          {full && priceReason(full, garage?.discount_percent ?? 0)}
        </p>
      )}
    </div>
  );
}

const Missing = ({ item }: { item: Item }) => (
  <section className={`${cardClass} grid gap-3`}>
    <h2>Before you can export it, add</h2>
    <div className="flex flex-wrap gap-2">
      {item.missing.map((name) =>
        name === PHOTO ? (
          <AddPhoto key={name} item={item} variant="card" />
        ) : (
          <Link key={name} href={boxPage(item.id, name)} className={buttonClass("card")}>
            {/^[a-z]/.test(name) ? `A ${name}` : name}
          </Link>
        ),
      )}
    </div>
  </section>
);

const Rejected = () => (
  <section className={`${cardClass} grid justify-items-start gap-3`}>
    <h2>eBay rejected this box</h2>
    <p>Open the file’s results on eBay to see why. Fix it here, then export it again.</p>
    <OutsideLink href="https://www.ebay.com/sh/reports/uploads" className={buttonClass("card")}>
      See why on eBay
    </OutsideLink>
  </section>
);

function PutAway({ item }: { item: Item }) {
  const router = useRouter();
  const remove = async () => {
    if (await deleteItems([item])) router.replace("/boxes");
  };
  return (
    <section className="grid gap-3">
      <h2>Done with this box?</h2>
      <p className="text-soft">
        {item.archived_at
          ? "It’s archived, so Home only shows it under Archived."
          : "Archive it to hide it from Home. You can bring it back any time."}
      </p>
      <div className="flex flex-wrap gap-3">
        <Button onClick={() => void attempt(() => archiveItems([item], !item.archived_at))}>
          {item.archived_at ? "Unarchive" : "Archive"}
        </Button>
        <Button variant="plain" onClick={() => void attempt(remove)}>
          Delete…
        </Button>
      </div>
    </section>
  );
}

function ItemActions({ item }: { item: Item }) {
  const nextIsEdit = isUnfinished(item) && !needsOnlyPhoto(item);
  return (
    <BottomBar>
      {isEditable(item) && !item.archived_at && !nextIsEdit && (
        <Link href={boxPage(item.id, "")} className={buttonClass("pill")}>
          Edit
        </Link>
      )}
      <NextStep items={[item]} variant="action" />
    </BottomBar>
  );
}

function ItemDetail({
  item,
  full,
  items,
  error,
}: {
  item: Item;
  full?: FullItem;
  items?: Item[];
  error?: string;
}) {
  const now = useNow();
  const { canEdit } = useMe();
  const isNameable = canEdit && canNameProduct(item);

  useEffect(() => {
    document.getElementById(location.hash.slice(1))?.scrollIntoView();
  }, []);

  return (
    <div className="grid grid-cols-1 content-start gap-8 px-5 pb-28 md:px-0 md:pb-20">
      <header className="grid grid-cols-1 gap-6">
        <BoxTopBar item={item} items={items} canEdit={canEdit} />
        <ErrorText>{error}</ErrorText>
        <div>
          <h1 className="wrap-anywhere md:text-3xl/10">{itemName(item)}</h1>
          <p className="text-soft">
            <strong className="font-semibold text-ink">
              Box {item.number}
              {item.shelf && `, shelf ${item.shelf}`}
            </strong>{" "}
            · {statusText(item, now)}
          </p>
        </div>
        {!needsName(item) && (
          <>
            <StageTracker item={item} />
            <Price item={item} full={full} />
          </>
        )}
        {canEdit && !isNameable && <ItemActions item={item} />}
      </header>
      {canEdit && item.status === "failed" && !item.archived_at && <Rejected />}
      {isNameable && full && <ProductName item={full} />}
      {canEdit && isUnfinished(item) && !needsName(item) && item.missing.length > 0 && (
        <Missing item={item} />
      )}
      <div className="grid grid-cols-1 items-start gap-10 lg:grid-cols-2 lg:gap-x-16">
        <div className="grid grid-cols-1 gap-10">
          <div className="grid grid-cols-1 gap-3">
            <ItemPhotos item={item} canEdit={canEdit} />
            {full && <LabelPhotos labels={full.labels} />}
          </div>
          {isSold(item) && <SaleDetails item={item} canEdit={canEdit} />}
          <BoxDetails item={item} canEdit={canEdit} />
          {full && <ShippingDetails item={full} canEdit={canEdit} />}
        </div>
        <div className="grid grid-cols-1 gap-10">
          {full ? (
            <>
              <ListingDetails item={full} />
              <ItemResearch item={full} />
            </>
          ) : (
            <LoadingRows />
          )}
          {canEdit && full && <RetryPricing item={full} />}
          {canEdit && <PutAway item={item} />}
        </div>
      </div>
    </div>
  );
}

function Box({ id, focus }: { id: string; focus: string | null }) {
  const { canEdit } = useMe();
  const { data: items } = useApi<Item[]>(ITEMS);
  const { data: full, error } = useApi<FullItem>(itemPath(id));
  const item = full ?? items?.find((listed) => listed.id === id);
  const isPricing = [item, full?.retry].some((box) => box && isResearching(box));
  usePolling(itemPath(id), isPricing ? PRICING_MS : QUIET_MS);

  if (!item && error) {
    return (
      <Message title="Can’t open this box">
        <p className="text-soft">{error}</p>
        <Link href="/boxes" className={buttonClass("action")}>
          See all boxes
        </Link>
      </Message>
    );
  }
  const isEditing = focus !== null && canEdit && !!item && isEditable(item);
  if (!item || (isEditing && !full)) {
    return (
      <div className="px-5 pt-20 md:px-0">
        <LoadingRows error={error} />
      </div>
    );
  }
  return isEditing && full ? (
    <ItemEditor item={full} items={items} focus={focus} />
  ) : (
    <ItemDetail item={item} full={full} items={items} error={error} />
  );
}

function OpenBox() {
  const params = useSearchParams();
  const id = params.get("id");
  if (!id) redirect("/boxes");
  return <Box key={id} id={id} focus={params.get("edit")} />;
}

export default function BoxPage() {
  return (
    <Suspense>
      <OpenBox />
    </Suspense>
  );
}
