export interface Point {
  x: number;
  y: number;
}

type Span = [from: number, to: number];
type Key = [time: number, value: number];

interface Turn {
  number: number;
  photos: number[];
  write: Span;
  lift: Span;
  walk: Span;
  place: Span;
  back: Span;
  home: Point;
  slot: Point;
}

export const FLOOR = 222;
export const BOX = { width: 60, height: 46 };
export const STACK_X = 70;
export const SHELF = { left: 400, right: 544, boards: [86, 150, 214] };
export const DONE_TAP = 8.2;
export const EXPORT_TAP = 31.4;

const TAPS = [DONE_TAP, EXPORT_TAP];
const PHOTO_X = 170;
const WRITE_X = 138;
const CARRY_X = 176;
const CHEER: Span = [34.4, 36.4];
const LAST_X = 300;
const REACH = 38;
const LEG = 46;
const ARM = 38;
const STRIDE = 96;
const SPEED_UP = 0.25;
const STRAIGHT = 0.9;
const FLASH = 0.4;

const onStack = (below: number): Point => ({
  x: STACK_X,
  y: FLOOR - BOX.height * (below + 0.5),
});
const onShelf = (column: number, board: number): Point => ({
  x: column ? 509 : 437,
  y: (SHELF.boards[board] ?? FLOOR) - BOX.height / 2,
});

const TURNS: Turn[] = [
  {
    number: 12,
    photos: [1.6, 3.6],
    write: [5.9, 7.6],
    lift: [10.2, 10.9],
    walk: [11, 13],
    place: [13, 13.8],
    back: [14.2, 16],
    home: onStack(3),
    slot: onShelf(0, 1),
  },
  {
    number: 13,
    photos: [16.8, 17.4],
    write: [18, 19],
    lift: [19.5, 20.1],
    walk: [20.1, 21.9],
    place: [21.9, 22.5],
    back: [22.7, 24.5],
    home: onStack(2),
    slot: onShelf(1, 1),
  },
  {
    number: 14,
    photos: [24.9, 25.4],
    write: [25.9, 26.8],
    lift: [27.2, 27.8],
    walk: [27.9, 29.3],
    place: [29.3, 29.9],
    back: [30, 30.8],
    home: onStack(1),
    slot: onShelf(0, 0),
  },
];

export const STILL_BOXES = [
  { number: 10, ...onShelf(0, 2) },
  { number: 11, ...onShelf(1, 2) },
  { number: undefined, ...onStack(0) },
];

const clamp = (value: number) => Math.min(Math.max(value, 0), 1);
const mix = (from: number, to: number, share: number) => from + (to - from) * share;
const between = (from: Point, to: Point, share: number): Point => ({
  x: mix(from.x, to.x, share),
  y: mix(from.y, to.y, share),
});
const progress = (time: number, [from, to]: Span) => clamp((time - from) / (to - from));
const ease = (share: number) => share * share * share * (share * (share * 6 - 15) + 10);
const stride = (share: number): number =>
  share > 0.5
    ? 1 - stride(1 - share)
    : (share < SPEED_UP ? share ** 2 / (2 * SPEED_UP) : share - SPEED_UP / 2) / (1 - SPEED_UP);
const eased = (time: number, span: Span) => ease(progress(time, span));
const during = (time: number, [from, to]: Span, lead: number) =>
  eased(time, [from - lead, from]) - eased(time, [to, to + lead]);

function follow(time: number, keys: Key[], curve = ease): number {
  const next = keys.findIndex(([at]) => at > time);
  const [before, after] = [keys.at(next === -1 ? -1 : Math.max(next - 1, 0)), keys.at(next)];
  if (!before || !after) return 0;
  return mix(before[1], after[1], before === after ? 0 : curve(progress(time, [before[0], after[0]])));
}

const isLast = (turn: Turn) => turn === TURNS.at(-1);

const STEPS: Key[] = [
  [0, PHOTO_X],
  ...TURNS.flatMap((turn): Key[] => [
    [(turn.photos.at(-1) ?? 0) + 0.1, PHOTO_X],
    [turn.write[0], WRITE_X],
    [turn.lift[0] + 0.1, WRITE_X],
    [turn.lift[1], CARRY_X],
    [turn.walk[0], CARRY_X],
    [turn.walk[1], turn.slot.x - REACH],
    [turn.back[0], turn.slot.x - REACH],
    [turn.back[1], isLast(turn) ? LAST_X : PHOTO_X],
  ]),
];

const FACING: Key[] = [
  [0, -1],
  ...TURNS.flatMap(({ lift, walk, place, back }): Key[] => [
    [lift[1] - 0.15, -1],
    [walk[0] + 0.35, 1],
    [place[1] + 0.1, 1],
    [back[0] + 0.35, -1],
  ]),
  [30.7, -1],
  [31.05, 1],
];

const WALKED = STEPS.reduce<Key[]>((walked, [time, x], index) => {
  const [from, start] = STEPS[index - 1] ?? [time, x];
  const ahead = Math.sign(follow((from + time) / 2, FACING));
  return [...walked, [time, (walked.at(-1)?.[1] ?? 0) + (x - start) * ahead]];
}, []);

const HOLDING: Key[] = [
  [0.2, 0],
  [0.9, 1],
  ...TURNS.flatMap(({ lift, back }): Key[] => [
    [lift[0] - 0.8, 1],
    [lift[0] - 0.35, 0],
    [back[1] - 0.2, 0],
    [back[1] + 0.3, 1],
  ]),
];

function bend(from: Point, to: Point, bone: number, side: number): [joint: Point, end: Point] {
  const reach = Math.hypot(to.x - from.x, to.y - from.y) || 1;
  const slack = 1 - STRAIGHT;
  const over = Math.max(reach / (bone * 2) - STRAIGHT, 0);
  const far = Math.min(reach, bone * 2 * (STRAIGHT + slack * (1 - Math.exp(-over / slack))));
  const along = { x: (to.x - from.x) / reach, y: (to.y - from.y) / reach };
  const out = Math.sqrt(bone * bone - (far / 2) ** 2) * side;
  return [
    {
      x: from.x + (along.x * far) / 2 + along.y * out,
      y: from.y + (along.y * far) / 2 - along.x * out,
    },
    { x: from.x + along.x * far, y: from.y + along.y * far },
  ];
}

function footAt(walked: number, rest: number, pace: number): Point {
  const cycle = (((walked / STRIDE) % 1) + 1) % 1;
  const isDown = cycle < 0.5;
  const swing = isDown ? 0.25 - cycle : ease((cycle - 0.5) * 2) / 2 - 0.25;
  const height = isDown ? 0 : Math.sin((cycle - 0.5) * 2 * Math.PI) * 11;
  return { x: mix(rest, swing * STRIDE, pace), y: FLOOR - 3 - height * pace };
}

export function poseAt(time: number) {
  const x = follow(time, STEPS, stride);
  const walked = follow(time, WALKED, stride);
  const facing = follow(time, FACING);
  const speed = Math.abs(follow(time + 0.1, STEPS, stride) - follow(time - 0.1, STEPS, stride)) * 5;
  const pace = ease(clamp(speed / 90));
  const turn = TURNS.find(({ place }) => time < place[1] + 0.5) ?? TURNS.at(-1);
  if (!turn) throw new Error("There are no boxes to scan.");

  const { write, lift, place, home, photos } = turn;
  const writing = during(time, write, 0.35);
  const grip = during(time, [lift[0], place[1]], 0.35);
  const lifted = eased(time, lift);
  const placed = eased(time, place);
  const low = Math.max(home.y - 100, 0) * during(time, [write[0], lift[0] + 0.1], 0.5);
  const breath = Math.sin(time * 1.8) * 0.8;
  const bob = Math.cos((walked / STRIDE) * 4 * Math.PI) * 2 * pace;

  const hip = { x: x - facing * low * 0.3, y: FLOOR - 88 + low * 0.55 + pace * 4 + bob };
  const lean = facing * (writing * 5 + low * 0.5 + pace * 4 - lifted * (1 - placed) * 6);
  const shoulder = { x: hip.x + lean, y: hip.y - 62 + breath + low * 0.1 };
  const head = { x: shoulder.x + facing * (4 + writing * 2), y: shoulder.y - 27 + writing * 2 };

  const carried = { x: shoulder.x + facing * REACH, y: shoulder.y + 32 };
  const lowered = eased(time, [mix(...lift, 0.5), lift[1] + 0.15]);
  const raised = eased(time, [lift[0], mix(...lift, 0.35)]) - lowered;
  const lifting = {
    x: mix(home.x, carried.x, eased(time, [mix(...lift, 0.1), lift[1]])),
    y: mix(home.y, carried.y, lowered) - raised * 12,
  };
  const box = between(lifting, turn.slot, placed);
  box.y -= Math.sin(placed * Math.PI) * 9;

  const hold = follow(time, HOLDING);
  const aim = during(time, [photos[0] ?? 0, (photos.at(-1) ?? 0) + 0.15], 0.45);
  const tap = Math.max(...TAPS.map((at) => during(time, [at, at + 0.1], 0.3)));
  const swing = Math.sin((walked / STRIDE) * 2 * Math.PI) * 20 * pace;
  const rest = (side: number): Point => ({
    x: shoulder.x + facing * 5 + side * (5 + swing),
    y: shoulder.y + 68 - Math.abs(swing) * 0.2,
  });
  const phone = between(
    rest(-1),
    between(
      { x: shoulder.x + facing * 36, y: shoulder.y + 26 },
      { x: shoulder.x + facing * 52, y: Math.max(shoulder.y - 10, home.y - 26) },
      aim,
    ),
    hold,
  );
  const written = progress(time, write);
  const pen = {
    x: home.x - 8 + written * 26 + Math.sin(written * 24) * 3,
    y: home.y + 6 + Math.cos(written * 31) * 6,
  };
  const under = box.y + BOX.height / 2 + 1;
  const farGrip = { x: box.x + facing * 14, y: under };
  const nearGrip = { x: box.x - facing * 10, y: under };
  const atPhone = { x: phone.x - facing * 2, y: phone.y + 6 };
  const cheer = during(time, CHEER, 0.5);
  const overhead = { x: shoulder.x + 38, y: shoulder.y - 52 + Math.sin(time * 9) * 3 };
  const nearHand = [
    { to: atPhone, share: Math.max(aim, tap) },
    { to: pen, share: writing },
    { to: nearGrip, share: grip },
    { to: overhead, share: cheer },
  ].reduce((hand, { to, share }) => between(hand, to, share), rest(1));

  const legs = [0, STRIDE / 2].map((offset, index) => {
    const foot = footAt(walked + offset, index ? -8 : 8, pace);
    return bend(hip, { x: x + foot.x * facing, y: foot.y }, LEG, facing);
  });
  const flash = Math.max(
    ...TURNS.flatMap((each) => each.photos).map((at) =>
      time < at ? 0 : 1 - clamp((time - at) / FLASH),
    ),
  );

  return {
    facing,
    hip,
    shoulder,
    head,
    legs,
    farArm: bend(shoulder, between(phone, farGrip, grip), ARM, -facing),
    nearArm: bend(shoulder, nearHand, ARM, -facing),
    phone: { ...phone, size: hold, tilt: facing * 14 * (1 - aim) },
    isWriting: writing > 0.3,
    flash,
    target: home,
    boxes: TURNS.map((each) => ({
      number: each.number,
      written: progress(time, each.write),
      ...(each === turn ? box : time < each.lift[0] ? each.home : each.slot),
    })),
  };
}
