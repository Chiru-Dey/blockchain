"use client";

import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";

export function StatusChart({
  data,
}: {
  data: Array<{ name: string; value: number }>;
}) {
  const colors = ["#4f46e5", "#10b981", "#ef4444"];
  const description = data
    .map((item) => `${item.name}: ${item.value}`)
    .join(", ");
  return (
    <div
      className="h-64"
      role="img"
      aria-label={`Blockchain transaction status chart. ${description}`}
    >
      <ResponsiveContainer width="100%" height="100%">
        <PieChart>
          <Pie
            data={data}
            dataKey="value"
            nameKey="name"
            innerRadius={55}
            outerRadius={85}
            paddingAngle={3}
          >
            {data.map((entry, index) => (
              <Cell key={entry.name} fill={colors[index % colors.length]} />
            ))}
          </Pie>
          <Tooltip />
        </PieChart>
      </ResponsiveContainer>
    </div>
  );
}
