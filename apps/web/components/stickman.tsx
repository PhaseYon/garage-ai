"use client";

import { type RefObject, useEffect, useState } from "react";
import { BOX, FLOOR, type Point, poseAt, SHELF, STILL_BOXES } from "@/lib/stickman";

const line = (points: Point[]) => points.map(({ x, y }) => `${x.toFixed(2)},${y.toFixed(2)}`).join(" ");

function Box({ x, y, number, written = 1 }: Point & { number?: number; written?: number }) {
  const [left, top] = [-BOX.width / 2, -BOX.height / 2];
  return (
    <g transform={`translate(${x.toFixed(2)} ${y.toFixed(2)})`}>
      <rect x={left} y={top} width={BOX.width} height={BOX.height} rx="3" fill="#c9a06c" />
      <path d={`M${left} ${-top - 5}h${BOX.width}v2a3 3 0 0 1-3 3h${6 - BOX.width}a3 3 0 0 1-3-3z`} fill="#a98250" />
      <rect x="-6" y={top} width="12" height="9" fill="#e9dcc0" />
      <rect x={left + 5} y="-9" width="14" height="18" rx="1" fill="#fff" />
      <path d={`M${left + 8} -5h8M${left + 8} -1h6M${left + 8} 4h8`} stroke="#16161a" strokeWidth="2" />
      <text x="9" y="11" textAnchor="middle" fontSize="23" fontWeight="700" fill="#16161a">
        {String(number ?? "")
          .split("")
          .map((digit, index) => (
            <tspan key={index} opacity={Math.min(Math.max(written * 2 - index, 0), 1)}>
              {digit}
            </tspan>
          ))}
      </text>
    </g>
  );
}

export function Stickman({
  clock,
  start,
  seconds,
}: {
  clock: RefObject<HTMLElement | null>;
  start: number;
  seconds: number;
}) {
  const [time, setTime] = useState(0);

  useEffect(() => {
    const tick = () => {
      const passed = clock.current?.getAnimations()[0]?.currentTime;
      setTime(start + (typeof passed === "number" ? passed / 1000 : seconds));
      frame = requestAnimationFrame(tick);
    };
    let frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [clock, start, seconds]);

  const { facing, hip, shoulder, head, legs, farArm, nearArm, phone, flash, target, isWriting, boxes } =
    poseAt(time);
  const [, hand] = nearArm;

  return (
    <svg
      viewBox="0 -26 560 254"
      role="img"
      aria-label="A stick figure photographs a box, writes a number on it, puts it on a shelf and starts on the next one"
      className="size-full"
      fill="none"
      stroke="#fff"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d={`M8 ${FLOOR}H552`} strokeWidth="2" opacity="0.35" />
      <g strokeWidth="4" opacity="0.45">
        <path d={`M${SHELF.left} 24V${FLOOR}M${SHELF.right} 24V${FLOOR}`} />
        {SHELF.boards.map((board) => (
          <path key={board} d={`M${SHELF.left} ${board + 2}H${SHELF.right}`} />
        ))}
      </g>
      <polyline points={line([shoulder, ...farArm])} strokeWidth="7" stroke="#b5c3e8" />
      <g stroke="none">
        {[...STILL_BOXES, ...boxes].map((box, index) => (
          <Box key={index} {...box} />
        ))}
      </g>
      <g
        transform={`translate(${phone.x.toFixed(2)} ${phone.y.toFixed(2)}) rotate(${phone.tilt.toFixed(1)}) scale(${phone.size.toFixed(3)})`}
        stroke="none"
      >
        <rect x="-5" y="-15" width="10" height="28" rx="3" fill="#16161a" stroke="#fff" strokeWidth="2" />
      </g>
      {flash > 0 && (
        <g stroke="none" fill="#fff" opacity={flash}>
          <path
            d={`M${phone.x} ${phone.y - 8}L${target.x} ${target.y - BOX.height / 2}V${target.y + BOX.height / 2}Z`}
            opacity="0.45"
          />
          <circle cx={phone.x + facing * 4} cy={phone.y - 8} r={16 - flash * 8} />
        </g>
      )}
      <g strokeWidth="7">
        {legs.map((leg, index) => {
          const [, foot] = leg;
          return (
            <g key={index} stroke={index ? "#fff" : "#b5c3e8"}>
              <polyline points={line([hip, ...leg])} />
              <path d={`M${foot.x} ${foot.y}h${facing * 9}`} />
            </g>
          );
        })}
        <path d={`M${hip.x} ${hip.y}L${shoulder.x} ${shoulder.y - 8}`} />
      </g>
      <circle cx={head.x} cy={head.y} r="17" fill="#fff" stroke="none" />
      <g transform={`translate(${head.x} ${head.y})`} stroke="#7f97d6" strokeWidth="5">
        <path d="M-17-5a17.7 17.7 0 0 1 34 0z" fill="#7f97d6" stroke="none" />
        <path d={`M${facing * 8} -7L${facing * 27} -6`} />
      </g>
      <g transform={`translate(${shoulder.x} -12)`} stroke="none">
        <rect x="-21" y="-10" width="42" height="21" rx="10.5" fill="#fff" />
        <text y="5" textAnchor="middle" fontSize="13" fontWeight="600" fill="#002fa7">
          You
        </text>
      </g>
      {isWriting && (
        <path
          d={`M${hand.x + facing * 3} ${hand.y + 3}l${facing * -8} -14`}
          strokeWidth="6"
          stroke="#16161a"
        />
      )}
      <polyline points={line([shoulder, ...nearArm])} strokeWidth="7" />
    </svg>
  );
}
