"use client";

import { openGarage } from "@/lib/garage";
import { useMe } from "@/lib/me";
import { Menu, menuItemClass } from "./ui";

export function GarageMenu() {
  const { me, garage } = useMe();
  if (!me || !garage) return <span className="flex min-h-12 items-center font-semibold">Garage AI</span>;
  return (
    <div className="flex min-h-12 items-center">
      <span className="truncate font-semibold">{garage.name}</span>
      {me.garages.length > 1 && (
        <Menu
          label="Switch garage"
          title="Your garages"
          icon="down"
          panelClass="from-left md:w-64"
        >
          {me.garages.map(({ garage: { id, name } }) => (
            <button
              key={id}
              type="button"
              aria-current={id === garage.id ? "true" : undefined}
              className={menuItemClass}
              onClick={() => openGarage(id)}
            >
              {name}
            </button>
          ))}
        </Menu>
      )}
    </div>
  );
}
