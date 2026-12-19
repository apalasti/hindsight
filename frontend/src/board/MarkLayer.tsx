import { ARROW_STYLE, arrowShape, visibleArrows, type Arrow } from "./marks";

const points = (list: [number, number][]) =>
  list.map(([x, y]) => `${x},${y}`).join(" ");

export function MarkLayer({
  arrows,
  orientation,
}: {
  arrows: Arrow[];
  orientation: "white" | "black";
}) {
  return (
    <svg
      viewBox="0 0 8 8"
      className="pointer-events-none absolute inset-0 z-[3] size-full"
    >
      {visibleArrows(arrows).map((arrow) => {
        const { shaft, head } = arrowShape(arrow, orientation);
        const style = ARROW_STYLE[arrow.kind];
        return (
          <g key={`${arrow.from}${arrow.to}${arrow.kind}`}>
            <polyline
              points={points(shaft)}
              stroke={style.color}
              strokeWidth={style.shaft}
              strokeLinejoin="miter"
              strokeLinecap="butt"
              fill="none"
            />
            <polygon points={points(head)} fill={style.color} />
          </g>
        );
      })}
    </svg>
  );
}
