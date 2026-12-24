import { useState } from "react";
import { ListOrdered } from "lucide-react";
import { TextField } from "./Controls";

export function parseRange(value: string, total: number) {
  const ids = new Set<number>();
  for (const entry of value.split(",")) {
    const match = /^\s*(\d+)\s*(?:-\s*(\d+))?\s*$/.exec(entry);
    if (!match) return;
    const start = Number(match[1]),
      end = Number(match[2] || start);
    if (start < 1 || end < start || end > total) return;
    for (let i = start; i <= end; i++) ids.add(i - 1);
  }
  return Array.from(ids).sort((a, b) => a - b);
}
export function Selection({
  total,
  select,
}: {
  total: number;
  select: (items: number[]) => void;
}) {
  const [text, setText] = useState("");
  const items = parseRange(text, total);
  return (
    <details className="extras">
      <summary>
        <ListOrdered />
        Select by number
      </summary>
      <div className="row wrap">
        <TextField
          icon={ListOrdered}
          label={"Item numbers (1–" + total + ")"}
          value={text}
          onChange={setText}
          placeholder="1, 3-6, 9"
        />
        <button
          disabled={!items}
          className="outline"
          onClick={() => items && select(items)}
        >
          Replace selection
        </button>
      </div>
      {text && !items && (
        <small role="alert">
          Use item numbers or ascending ranges within the list.
        </small>
      )}
    </details>
  );
}
