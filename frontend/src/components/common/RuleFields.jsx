import React, { useState } from "react";
const labels = {
  mse: "Mid-semester maximum",
  mse3: "Count third mid-semester exam",
  tasks: "Task maxima",
  practical: "Lab MSE, conduction and record maxima",
  experiments: "Experiment maxima",
  internal: "Internal assessment",
  see_raw: "Raw end-semester maximum",
  see: "Scaled end-semester maximum",
  attendance: "Attendance threshold (%)",
  condone: "Condonation window (%)",
};
export default function RuleFields({ initial, root = true, onUpdate }) {
  const [values, set] = useState(initial);
  function change(k, v) {
    const next = { ...values, [k]: v };
    set(next);
    onUpdate?.(next);
  }
  return (
    <div className="rules grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 my-4">
      {root && (
        <input type="hidden" value={JSON.stringify(values)} name="json" />
      )}
      {Object.entries(values).map(([k, v]) => {
        const title = labels[k] || k.replaceAll("_", " ");
        if (k === "default")
          return (
            <details className="col-span-full" key={k}>
              <summary>Default assessment formula</summary>
              <RuleFields
                root={false}
                initial={v}
                onUpdate={(x) => change(k, x)}
              />
            </details>
          );
        if (k === "grades")
          return (
            <details className="col-span-full" key={k}>
              <summary>Grade bands · minimum, letter and points</summary>
              {v.map((row, i) => (
                <div className="flex gap-2 mt-2" key={i}>
                  {row.map((cell, j) => (
                    <input
                      key={j}
                      aria-label={
                        "Band " +
                        (i + 1) +
                        " " +
                        ["minimum", "grade", "points"][j]
                      }
                      type={j === 1 ? "text" : "number"}
                      required
                      value={cell}
                      onChange={(e) =>
                        change(
                          k,
                          v.map((a, b) =>
                            b === i
                              ? a.map((x, c) =>
                                  c === j
                                    ? j === 1
                                      ? e.target.value
                                      : +e.target.value
                                    : x,
                                )
                              : a,
                          ),
                        )
                      }
                    />
                  ))}
                </div>
              ))}
            </details>
          );
        return (
          <label className="text-sm capitalize" key={k}>
            {title}
            {typeof v === "boolean" ? (
              <input
                type="checkbox"
                checked={v}
                onChange={(e) => change(k, e.target.checked)}
              />
            ) : Array.isArray(v) ? (
              <input
                required
                pattern="[0-9]+(, *[0-9]+)*"
                title="Comma-separated positive integers"
                defaultValue={v.join(", ")}
                onChange={(e) =>
                  change(k, e.target.value.split(",").map(Number))
                }
              />
            ) : k === "rounding" ? (
              <select value={v} onChange={(e) => change(k, e.target.value)}>
                {["exact", "nearest", "up"].map((r) => (
                  <option key={r}>{r}</option>
                ))}
              </select>
            ) : (
              <input
                type="number"
                required
                min="1"
                defaultValue={v}
                onChange={(e) => change(k, +e.target.value)}
              />
            )}
          </label>
        );
      })}
    </div>
  );
}
