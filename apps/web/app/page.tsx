"use client";

import Link from "next/link";
import { ItemRow } from "@/components/item-row";
import { BigNumber, Button, Content, Dock, ErrorText, Message, ScanLink } from "@/components/ui";
import { useAction, useApi } from "@/lib/hooks";
import { isSold, isUnsold, payoutTotal, TASKS } from "@/lib/items";
import type { Item } from "@/lib/types";

const RECENT = 3;

export default function HomePage() {
  const { data: items, error, reload } = useApi<Item[]>("/items", { poll: true });
  const retrying = useAction();

  if (!items && error) {
    return (
      <>
        <Message title="Can’t load your items">
          Nothing is lost. Check that the app is running.
        </Message>
        <Dock>
          <Button variant="dot" disabled={retrying.busy} onClick={() => retrying.run(reload)}>
            {retrying.busy ? "Trying…" : "Try\nagain"}
          </Button>
        </Dock>
      </>
    );
  }

  if (items?.length === 0) {
    return (
      <>
        <Message title="No boxes yet">Scan one to see what you’d make</Message>
        <Dock>
          <ScanLink />
        </Dock>
      </>
    );
  }

  const sold = items?.filter(isSold) ?? [];
  return (
    <>
      <Content className="gap-y-0 md:gap-y-10 lg:grid-cols-2 lg:gap-x-16">
        {items ? (
          <>
            <div className="lg:col-span-2">
              <ErrorText>{error}</ErrorText>
              <BigNumber>{payoutTotal(items.filter(isUnsold))}</BigNumber>
              <p>You’d make this, before shipping</p>
              {sold.length > 0 && (
                <p className="text-soft">
                  {payoutTotal(sold)} from {sold.length} sold so far
                </p>
              )}
            </div>
            <ul className="py-6 md:py-0">
              {TASKS.map(({ key, label, matches }) => ({
                key,
                label,
                count: items.filter(matches).length,
              }))
                .filter(({ count }) => count > 0)
                .map(({ key, label, count }) => (
                  <li key={key}>
                    <Link
                      href={`/items?stage=${key}`}
                      className="flex h-12 items-center gap-3 text-2xl font-light"
                    >
                      {label}
                      <span className="text-soft tabular-nums">{count}</span>
                    </Link>
                  </li>
                ))}
            </ul>
            <ul>
              {items.slice(0, RECENT).map((item) => (
                <li key={item.id}>
                  <ItemRow item={item} />
                </li>
              ))}
            </ul>
          </>
        ) : (
          <div>
            <div className="my-3 h-18 w-60 rounded-lg bg-fill" />
            <p role="status" className="text-soft">
              Loading your items…
            </p>
          </div>
        )}
      </Content>
      <Dock>
        <ScanLink />
      </Dock>
    </>
  );
}
