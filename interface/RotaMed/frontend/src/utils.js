export const palette = [
  "#2166f6",
  "#8b47e8",
  "#00a384",
  "#ea7418",
  "#d13270",
  "#167493",
  "#927031",
  "#334195",
  "#467900",
  "#ac2934",
];
export const fmt = (n, d = 1) =>
  n.toLocaleString("pt-BR", { maximumFractionDigits: d });
export const km = (n) => fmt(n) + " km";
export const count = (n) => (n === 1 ? "1 entrega" : n + " entregas");
export async function api(path, body) {
  const res = await fetch(
    path,
    body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : {},
  );
  const data = await res.json();
  if (!res.ok) {
    const msg = Array.isArray(data.detail)
      ? data.detail
          .map((e) => e.loc.slice(1).join(" / ") + " — " + e.msg)
          .join(" ")
      : data.detail;
    throw new Error(msg || "Verifique os dados e tente novamente.");
  }
  return data;
}
