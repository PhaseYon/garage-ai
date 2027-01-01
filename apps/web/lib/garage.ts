const KEY = "garage";

export const GARAGE_HEADER = "X-Garage";

export const savedGarage = () => localStorage.getItem(KEY);

export const forgetGarage = () => localStorage.removeItem(KEY);

export function startOver(): void {
  history.pushState(null, "", "/boxes");
  location.reload();
}

export function openGarage(id: string): void {
  localStorage.setItem(KEY, id);
  startOver();
}
