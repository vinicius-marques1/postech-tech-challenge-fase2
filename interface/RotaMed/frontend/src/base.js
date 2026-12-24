import L from "leaflet";
import names from "./labels.json";

// A imagem local usa a mesma projeção e grade de tiles do Leaflet (zoom 12).
export function base(m, notify) {
  const at = (x, y) => m.unproject([1514 * 256 + x, 2322 * 256 + y], 12);
  const area = L.latLngBounds(at(0, 0), at(1536, 1024));
  const backdrop = L.imageOverlay("/saopaulo.webp", area, {
    pane: "tilePane",
    zIndex: 1,
  }).addTo(m);
  const labels = L.layerGroup().addTo(m);
  m.createPane("labels").style.zIndex = "350";
  m.getPane("labels").style.pointerEvents = "none";
  L.control
    .attribution({ prefix: false })
    .addTo(m)
    .addAttribution(
      '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> · <a href="https://openfreemap.org">OpenFreeMap</a> · © <a href="https://openmaptiles.org/">OpenMapTiles</a> · OSRM',
    );
  const tiles = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    updateWhenIdle: true,
  });
  tiles.on("tileerror", () => notify(true)).on("tileload", () => notify(false));
  function update() {
    labels.clearLayers();
    const bounds = m.getBounds();
    if (!area.contains(bounds) || m.getZoom() > 14.5) {
      tiles.addTo(m);
      return;
    }
    tiles.remove();
    notify(false);
    const placed = [];
    for (const [name, x, y, kind] of names) {
      const pos =
        name === "São Paulo"
          ? m.containerPointToLatLng(
              m.latLngToContainerPoint(at(x, y)).subtract([0, 42]),
            )
          : at(x, y);
      if (!bounds.contains(pos)) continue;
      const pt = m.latLngToContainerPoint(pos);
      if (
        kind === "city" &&
        (pt.x < 50 || pt.x > m.getSize().x - 50 || pt.y > m.getSize().y - 48)
      )
        continue;
      const city = kind === "city",
        w = name.length * (city ? 5 : 3.6);
      if (
        placed.some(
          ([p, width]) =>
            Math.abs(pt.x - p.x) < width + w + 25 && Math.abs(pt.y - p.y) < 41,
        )
      )
        continue;
      placed.push([pt, w]);
      const html = document.createElement("span");
      html.textContent = name;
      L.marker(pos, {
        pane: "labels",
        interactive: false,
        keyboard: false,
        icon: L.divIcon({
          html,
          className: city ? "city" : "district",
          iconSize: [0, 0],
        }),
      }).addTo(labels);
    }
  }
  m.on("moveend", update);
  return () => {
    m.off("moveend", update);
    tiles.remove();
    backdrop.remove();
    labels.remove();
  };
}
