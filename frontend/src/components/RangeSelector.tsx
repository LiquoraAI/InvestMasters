export type RangeKey = "1W" | "1M" | "3M" | "6M" | "ALL";

export const RANGES: { key: RangeKey; label: string; days: number }[] = [
  { key: "1W", label: "近1周", days: 7 },
  { key: "1M", label: "近1月", days: 31 },
  { key: "3M", label: "近3月", days: 92 },
  { key: "6M", label: "近6月", days: 183 },
  { key: "ALL", label: "全部", days: 36500 },
];

interface Props {
  value: RangeKey;
  onChange: (r: RangeKey) => void;
}

export function cutoffDate(latest: string, days: number): string {
  const d = new Date(latest);
  d.setDate(d.getDate() - days);
  return d.toISOString().slice(0, 10);
}

export default function RangeSelector({ value, onChange }: Props) {
  return (
    <div className="range-selector">
      {RANGES.map((r) => (
        <button
          key={r.key}
          className={`range-btn ${value === r.key ? "active" : ""}`}
          onClick={() => onChange(r.key)}
        >
          {r.label}
        </button>
      ))}
    </div>
  );
}