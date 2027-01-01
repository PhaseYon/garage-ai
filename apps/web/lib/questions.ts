import { createStore } from "./store";

interface Asked {
  title: string;
  text: string;
  yes: string;
  field?: { label: string; placeholder: string; maxLength: number };
}

export interface Question extends Asked {
  isOpen: boolean;
  answer: (text: string | null) => void;
}

export const question = createStore<Question | undefined>(undefined);

export const askFor = (asked: Asked) =>
  new Promise<string | null>((resolve) => {
    const answer = (text: string | null) => {
      question.set({ ...asked, isOpen: false, answer });
      resolve(text);
    };
    question.set({ ...asked, isOpen: true, answer });
  });

export const ask = async (asked: Asked) => (await askFor(asked)) !== null;
