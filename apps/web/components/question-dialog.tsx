"use client";

import { useEffect, useRef } from "react";
import { question } from "@/lib/questions";
import { useStore } from "@/lib/store";
import { Button, Field, Form, inputClass } from "./ui";

export function QuestionDialog() {
  const asked = useStore(question, (current) => current);
  const dialog = useRef<HTMLDialogElement>(null);
  const isOpen = asked?.isOpen;
  const cancel = () => asked?.answer(null);

  useEffect(() => {
    if (isOpen) dialog.current?.showModal();
    else dialog.current?.close();
  }, [isOpen]);

  return (
    <dialog
      ref={dialog}
      aria-labelledby="question"
      onCancel={cancel}
      onClick={(event) => event.target === event.currentTarget && cancel()}
      className="sheet"
    >
      {asked && (
        <Form
          className="grid gap-4 p-3"
          onSubmit={(form) => asked.answer(String(new FormData(form).get("answer") ?? "").trim())}
        >
          <h2 id="question" className="text-2xl">
            {asked.title}
          </h2>
          <p className="text-soft">{asked.text}</p>
          {asked.field && (
            <Field label={asked.field.label}>
              <input
                name="answer"
                required
                pattern=".*\S.*"
                maxLength={asked.field.maxLength}
                placeholder={asked.field.placeholder}
                className={inputClass}
              />
            </Field>
          )}
          <div className="flex gap-3 pt-2 *:flex-1">
            <Button onClick={cancel}>Cancel</Button>
            <Button variant="action" type="submit">
              {asked.yes}
            </Button>
          </div>
        </Form>
      )}
    </dialog>
  );
}
