import { Button } from "./ui";

const MENU = "filter-menu";

interface Choice {
  key: string;
  label: string;
}

interface GroupProps {
  title: string;
  choices: Choice[];
  value: string;
  onPick: (key: string) => void;
}

function Group({ title, choices, value, onPick }: GroupProps) {
  return (
    <div role="group" aria-label={title}>
      <p className="px-6 pt-2 text-soft">{title}</p>
      {choices.map(({ key, label }) => (
        <button
          key={key}
          type="button"
          popoverTarget={MENU}
          popoverTargetAction="hide"
          aria-pressed={key === value}
          className="flex min-h-12 w-full cursor-pointer items-center px-6 text-left hover:bg-fill aria-pressed:font-semibold aria-pressed:text-accent md:min-h-10"
          onClick={() => onPick(key)}
        >
          {label}
        </button>
      ))}
    </div>
  );
}

export function FilterMenu({ label, groups }: { label: string; groups: GroupProps[] }) {
  return (
    <>
      <Button popoverTarget={MENU} className="[anchor-name:--filter]">
        {label}
      </Button>
      <div
        id={MENU}
        popover="auto"
        className="[position-anchor:--filter] inset-x-0 top-auto bottom-0 max-h-[85dvh] w-full max-w-none overflow-y-auto rounded-t-3xl border border-fill bg-white py-4 pb-[calc(1rem+env(safe-area-inset-bottom))] text-ink shadow-[0_0_2rem_#0000001f] backdrop:bg-black/20 md:inset-0 md:m-auto md:h-fit md:w-72 md:rounded-2xl md:pb-4 md:supports-[top:anchor(bottom)]:inset-auto md:supports-[top:anchor(bottom)]:top-[anchor(bottom)] md:supports-[top:anchor(bottom)]:right-[anchor(right)] md:supports-[top:anchor(bottom)]:m-0 md:supports-[top:anchor(bottom)]:mt-2"
      >
        {groups.map((group) => (
          <Group key={group.title} {...group} />
        ))}
      </div>
    </>
  );
}
