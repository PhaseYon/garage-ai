import { api } from "./api";
import { change, read, reload, useApi } from "./cache";
import { savedGarage } from "./garage";
import type { Garage, Me } from "./types";

export const ME = "/me";

export async function saveGarage(changes: Partial<Garage>): Promise<void> {
  await change(() => api<Garage>("/garage", "PATCH", changes));
  await reload(ME);
}

const openGarage = (me?: Me) =>
  me?.garages.find(({ garage }) => garage.id === savedGarage()) ?? me?.garages[0];

export function needsTown(): boolean {
  const me = read<Me>(ME);
  return !!me?.goes_live && !openGarage(me)?.garage.ships_from;
}

export function useMe() {
  const { data: me, error } = useApi<Me>(ME);
  const mine = openGarage(me);
  return {
    me,
    error,
    garage: mine?.garage,
    isOwner: mine?.role === "admin",
    canEdit: mine?.role === "admin" || mine?.role === "editor",
  };
}
