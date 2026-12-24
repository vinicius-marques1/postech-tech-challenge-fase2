import { base } from "./base";
import React, { useEffect, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import {
  Maximize,
  Minimize,
  LocateFixed,
  Plus,
  Minus,
  Layers,
  ChevronDown,
} from "lucide-react";
import vias from "./vias.json";
import { km, fmt, palette } from "./utils";
const coord = (p) => [p.lat, p.lon];
function way(depot, r) {
  const points = [depot, ...r.paradas, depot];
  const line = vias[points.map((p) => p.lon + "," + p.lat).join(";")];
  return { path: line || points.map(coord), road: !!line };
}
function pin(map, point, text, html, size, offset) {
  const info = document.createElement("div");
  info.className = "pinInfo";
  info.textContent = text;
  return L.marker(coord(point), {
    icon: L.divIcon({ html, className: "pin", iconSize: [size, size] }),
    title: text,
    zIndexOffset: offset,
  })
    .addTo(map)
    .bindPopup(info, {
      className: "stopPopup",
      offset: [0, -size / 2],
      autoPanPaddingTopLeft: [10, 63],
      autoPanPaddingBottomRight: [60, 66],
    });
}
export default function Mapa({ plan, selected, choose, target }) {
  const el = useRef(),
    map = useRef(),
    fit = useRef(),
    pins = useRef({});
  const [full, setFull] = useState(false),
    [failure, setFailure] = useState(false);
  const depot = plan.deposito,
    routes = plan.rotas.filter((r) => !selected || selected === r.veiculo_id);
  useEffect(() => {
    const m = (map.current = L.map(el.current, {
      minZoom: 2,
      maxZoom: 19,
      zoomControl: false,
      zoomSnap: 0.1,
      attributionControl: false,
      scrollWheelZoom: false,
    }));
    const clean = base(m, setFailure);
    let popup;
    // Reposiciona a janela se o conteúdo mudar depois da abertura.
    const contentSize = new ResizeObserver(() => popup?.update());
    m.on("popupopen", (e) => {
      popup = e.popup;
      contentSize.observe(popup.getElement());
      const close = popup.getElement().querySelector(".leaflet-popup-close-button");
      close?.setAttribute("aria-label", "Fechar detalhes");
      close?.setAttribute("title", "Fechar detalhes");
    });
    m.on("popupclose", () => {
      contentSize.disconnect();
      popup = null;
    });
    const obs = new ResizeObserver(() => {
      m.invalidateSize();
      fit.current?.();
      popup?.update();
    });
    obs.observe(el.current);
    return () => {
      contentSize.disconnect();
      obs.disconnect();
      clean();
      m.remove();
    };
  }, []);
  useEffect(() => {
    const m = map.current,
      g = L.featureGroup().addTo(m);
    pins.current = {};
    plan.rotas.forEach((r, i) => {
      if (selected && r.veiculo_id !== selected) return;
      const color = palette[i],
        { path, road } = way(depot, r);
      L.polyline(path, {
        color: "white",
        weight: 8,
        opacity: 0.94,
        interactive: false,
      }).addTo(g);
      L.polyline(path, { color, weight: 4.8, dashArray: road ? null : "8 8" })
        .addTo(g)
        .on("click", () => choose(r.veiculo_id));
      for (const p of r.paradas) {
        const urgent = p.prioridade === "critica";
        pins.current[p.entrega_id] = pin(
          g,
          p,
          [
            p.destino,
            r.veiculo_nome + " · Parada " + p.ordem,
            (urgent ? "Crítica" : "Regular") +
              " · " +
              fmt(p.demanda_kg) +
              " kg",
            "Trecho de " + km(p.distancia_trecho_km),
            p.descricao_carga,
          ]
            .filter(Boolean)
            .join("\n"),
          '<b style="background:' +
            color +
            '">' +
            p.ordem +
            (urgent ? "<i>!</i>" : "") +
            "</b>",
          30,
          urgent ? 200 : 100,
        );
      }
    });
    pin(
      g,
      depot,
      "Depósito central\n" + depot.nome,
      '<b class="depot"><svg width="23" height="23" viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="1.85" stroke-linejoin="round"><path d="M2 21h20M4 21V8l8-5 8 5v13M8 21v-9h8v9M8 15h8M8 18h8"/></svg></b>',
      39,
      500,
    );
    fit.current = () =>
      m.fitBounds(g.getBounds(), {
        paddingTopLeft: [40, 67],
        paddingBottomRight: [40, 55],
        maxZoom: 15,
        animate: false,
      });
    fit.current();
    return () => {
      g.remove();
    };
  }, [plan, selected]);
  useEffect(() => {
    if (target) pins.current[target.id]?.openPopup();
  }, [target]);
  useEffect(() => {
    const close = (e) => {
      if (e.key === "Escape") setFull(false);
    };
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, []);
  const schematic = routes.some((r) => !way(depot, r).road);
  return (
    <section
      className={"map panel " + (full ? "full" : "")}
      aria-label="Mapa de rotas"
    >
      <div className="surface" ref={el} />
      <label className="mapFilter floating">
        <Layers size={17} />{" "}
        <select
          aria-label="Mostrar no mapa"
          value={selected}
          onChange={(e) => choose(e.target.value)}
        >
          <option value="">Todos os veículos</option>
          {plan.rotas.map((r) => (
            <option key={r.veiculo_id} value={r.veiculo_id}>
              {r.veiculo_nome}
            </option>
          ))}
        </select>
        <ChevronDown size={16} />
      </label>
      <button
        className="floating expand"
        title={full ? "Reduzir mapa" : "Ampliar mapa"}
        onClick={() => setFull(!full)}
      >
        {full ? <Minimize /> : <Maximize />}
      </button>
      <div className="zoom">
        <button
          className="floating"
          title="Centralizar rotas"
          onClick={() => fit.current()}
        >
          <LocateFixed />
        </button>
        <div className="floating">
          <button title="Aproximar" onClick={() => map.current.zoomIn()}>
            <Plus />
          </button>
          <button title="Afastar" onClick={() => map.current.zoomOut()}>
            <Minus />
          </button>
        </div>
      </div>
      <div className="legend floating">
        <span className="square" />
        Depósito <span className="danger">!</span>Crítica
        {schematic && <span>┄ Linha direta</span>}
      </div>
      {failure && (
        <span className="mapError floating">Mapa-base indisponível</span>
      )}
    </section>
  );
}
