import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Route,
  Truck,
  Package,
  TriangleAlert,
  LayoutDashboard,
  MapPin,
  Sparkles,
  SlidersHorizontal,
  CircleCheck,
  ChevronRight,
  Search,
  LoaderCircle,
  Navigation,
  Download,
  Check,
} from "lucide-react";
import "@fontsource-variable/inter/index.css";
import Mapa from "./Mapa";
import { Assistant, Editor } from "./Paineis";
import { palette, fmt, km, count, api } from "./utils";
import example from "./exemplo.json";
import initial from "./resultado.json";
import "./style.css";

function Bar({ label, value, limit, unit }) {
  return (
    <div className="meter">
      <div>
        {label}
        <span>
          {fmt(value)} / {fmt(limit)} {unit}
        </span>
      </div>
      <div className="bar">
        <div
          style={{
            width: Math.min((value / limit) * 100, 100) + "%",
            background: value > limit ? "#de3845" : undefined,
          }}
        />
      </div>
    </div>
  );
}
function Fleet({ plan, choose, selected }) {
  return (
    <aside className="panel fleet">
      <div className="row">
        <h2>Rotas por veículo</h2>
        <span className="number">{plan.rotas.length}</span>
      </div>
      {plan.rotas.map((r, i) => (
        <button
          key={r.veiculo_id}
          className={"vehicle " + (selected === r.veiculo_id ? "sel" : "")}
          aria-pressed={selected === r.veiculo_id}
          onClick={() => choose(selected === r.veiculo_id ? "" : r.veiculo_id)}
          style={{ "--color": palette[i] }}
        >
          <div className="vehicleHead">
            <span className="icon">
              <Truck size={21} />
            </span>
            <div>
              <strong>{r.veiculo_nome}</strong>
              <small>
                {count(r.paradas.length)} <b>·</b> {km(r.distancia_km)}
              </small>
            </div>
            <ChevronRight size={18} />
          </div>
          <div className="pair">
            <Bar
              label="Carga"
              value={r.carga_total_kg}
              limit={r.capacidade_max_kg}
              unit="kg"
            />
            <Bar
              label="Autonomia"
              value={r.distancia_km}
              limit={r.autonomia_max_km}
              unit="km"
            />
          </div>
        </button>
      ))}
    </aside>
  );
}
function Deliveries({ plan, selected, onPick }) {
  const [q, setQ] = useState("");
  const norm = (s) =>
    s
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase();
  const stops = plan.rotas
    .flatMap((r, i) => r.paradas.map((p) => ({ ...p, r, i })))
    .filter(
      (p) =>
        (!selected || p.r.veiculo_id === selected) &&
        norm(
          [
            p.destino,
            p.descricao_carga,
            p.entrega_id,
            p.r.veiculo_nome,
            p.prioridade,
          ].join(" "),
        ).includes(norm(q.trim())),
    );
  return (
    <section className="panel table">
      <div className="row">
        <h2>
          Entregas <span className="number">{stops.length}</span>
        </h2>
        <label className="search">
          <Search size={16} />
          <input
            type="search"
            value={q}
            placeholder="Buscar entrega"
            aria-label="Buscar entrega"
            onChange={(e) => setQ(e.target.value)}
          />
        </label>
      </div>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "Destino",
                "Prioridade",
                "Veículo",
                "Carga",
                "Trecho",
                "Acumulado",
                "",
              ].map((h) => (
                <th key={h}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {stops.map((p) => (
              <tr
                key={p.entrega_id}
                onClick={() => onPick(p)}
                style={{ "--color": palette[p.i] }}
              >
                <td>
                  <button>
                    <b>{p.ordem}</b>
                    {p.destino}
                  </button>
                  {p.descricao_carga && <small>{p.descricao_carga}</small>}
                </td>
                <td>
                  {p.prioridade === "critica" ? (
                    <span className="badge red">Crítica</span>
                  ) : (
                    <span className="badge gray">Regular</span>
                  )}
                </td>
                <td>
                  <span className="dot" />
                  {p.r.veiculo_nome}
                </td>
                <td>{fmt(p.demanda_kg)} kg</td>
                <td>{km(p.distancia_trecho_km)}</td>
                <td>{km(p.distancia_acumulada_km)}</td>
                <td>
                  <MapPin size={16} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {!stops.length && <p>Nenhuma entrega encontrada.</p>}
    </section>
  );
}
function App() {
  const [plan, setPlan] = useState(initial),
    [input, setInput] = useState(example),
    [dialog, open] = useState(""),
    [selected, choose] = useState(""),
    [target, focus] = useState(null),
    [health, status] = useState(null),
    [busy, setBusy] = useState(false),
    [error, fail] = useState(""),
    [done, setDone] = useState(false),
    [chat, setChat] = useState([]),
    [active, tab] = useState("Visão geral"),
    [download, allowDownload] = useState(false);
  const check = () =>
    api("/health")
      .then(status)
      .catch(() => status(false));
  useEffect(() => {
    check();
    fetch("/RotaMed.zip", { method: "HEAD" })
      .then((r) =>
        allowDownload(r.ok && r.headers.get("content-type")?.includes("zip")),
      )
      .catch(() => {});
    const id = setInterval(check, 60000);
    return () => clearInterval(id);
  }, []);
  useEffect(() => {
    if (done) {
      const t = setTimeout(() => setDone(false), 3300);
      return () => clearTimeout(t);
    }
  }, [done]);
  async function optimize(data) {
    setBusy(true);
    fail("");
    setDone(false);
    try {
      const next = await api("/api/v1/routes/optimize", data);
      setPlan(next);
      setInput(data);
      choose("");
      focus(null);
      setChat([]);
      open("");
      tab("Visão geral");
      setDone(true);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (e) {
      fail(
        e instanceof TypeError
          ? "Sem conexão com a API. Inicie o servidor e tente de novo."
          : e.message,
      );
    } finally {
      setBusy(false);
      check();
    }
  }
  const s = plan.resumo;
  function go(name) {
    tab(name);
    if (name === "Visão geral") {
      choose("");
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
    if (name === "Entregas") {
      choose("");
      document.querySelector(".table").scrollIntoView({ behavior: "smooth" });
    }
    if (name === "Veículos") {
      open("Veículos");
      fail("");
    }
  }
  return (
    <>
      <header>
        <div className="wrap top">
          <button className="brand" onClick={() => go("Visão geral")}>
            <span>
              <Route size={25} strokeWidth={2.4} />
            </span>
            Rota<em>Med</em>
          </button>
          <nav>
            {[
              [LayoutDashboard, "Visão geral"],
              [Package, "Entregas"],
              [Truck, "Veículos"],
            ].map(([Icon, name]) => (
              <button
                key={name}
                className={active === name ? "active" : ""}
                onClick={() => go(name)}
              >
                <Icon size={17} />
                {name}
              </button>
            ))}
          </nav>
          <div className="right">
            <span className={"status " + (!health ? "offline" : "")}>
              <i />
              {health
                ? "API online"
                : health === null
                  ? "Conectando"
                  : "API offline"}
            </span>
            <button
              className="btn ai"
              disabled={busy}
              onClick={() => {
                open("ia");
                check();
              }}
            >
              <Sparkles />
              RotaMed AI
            </button>
          </div>
        </div>
      </header>
      <main className="wrap">
        <div className="heading">
          <div>
            <div className="title">
              <h1>Planejamento de rotas</h1>
              <span className={"badge " + (plan.executavel ? "green" : "red")}>
                {plan.executavel ? (
                  <CircleCheck size={14} />
                ) : (
                  <TriangleAlert size={14} />
                )}
                {plan.executavel ? "Plano viável" : "Plano inviável"}
              </span>
            </div>
            <div className="sub">
              <MapPin size={16} />
              {plan.deposito.nome}
              {plan.deposito.lat === example.deposito.lat &&
                plan.deposito.lon === example.deposito.lon && (
                  <>
                    {" "}
                    <b>·</b> São Paulo, SP
                  </>
                )}
            </div>
          </div>
          <div className="buttons">
            <button
              className="btn"
              disabled={busy}
              onClick={() => {
                open("Entregas");
                fail("");
              }}
            >
              <SlidersHorizontal />
              Editar plano
            </button>
            <button
              className="btn primary"
              disabled={busy}
              onClick={() => optimize(input)}
            >
              {busy ? <LoaderCircle className="spin" /> : <Route />}
              {busy ? "Otimizando…" : "Otimizar rotas"}
            </button>
          </div>
        </div>
        {error && !dialog && <p role="alert">{error}</p>}
        {health === false && (
          <p role="alert">
            API indisponível. Exibindo o último plano calculado.
          </p>
        )}
        {!plan.executavel && (
          <p role="alert">
            Revise o plano antes de sair.{" "}
            {s.restricoes_violadas
              .map(
                (v) =>
                  v.veiculo_id +
                  " excede " +
                  (v.unidade === "kg" ? "a carga" : "a autonomia") +
                  " em " +
                  fmt(v.excesso) +
                  " " +
                  v.unidade +
                  ".",
              )
              .join(" ")}
          </p>
        )}
        <div className="stats">
          {[
            [Truck, "Veículos utilizados", s.veiculos_utilizados, "#2068ec"],
            [Package, "Total de entregas", s.total_entregas, "#8946e3"],
            [
              TriangleAlert,
              "Entregas críticas",
              s.entregas_criticas,
              "#e94c54",
            ],
            [
              Route,
              "Distância total",
              fmt(s.distancia_total_km, 2),
              "#059b7c",
              "km",
            ],
          ].map(([Icon, label, n, c, u]) => (
            <div className="panel stat" key={label} style={{ "--color": c }}>
              <span className="icon">
                <Icon size={23} />
              </span>
              <div>
                {label}
                <strong>
                  {n} <small>{u}</small>
                </strong>
              </div>
            </div>
          ))}
        </div>
        <div className="grid">
          <Mapa
            plan={plan}
            selected={selected}
            choose={choose}
            target={target}
          />
          <Fleet plan={plan} selected={selected} choose={choose} />
        </div>
        <div className="note">
          <Navigation size={14} />
          Distâncias estimadas pelo algoritmo, incluindo o retorno ao depósito.
        </div>
        <Deliveries
          plan={plan}
          selected={selected}
          onPick={(p) => {
            choose(p.r.veiculo_id);
            focus({ id: p.entrega_id });
            tab("Visão geral");
            document
              .querySelector(".map")
              .scrollIntoView({ behavior: "smooth", block: "center" });
          }}
        />
        <footer>
          {plan.geracoes_executadas} gerações · {fmt(plan.tempo_execucao_ms, 0)}{" "}
          ms{" "}
          {download && (
            <a href="/RotaMed.zip" download>
              <Download size={16} />
              Baixar projeto em ZIP
            </a>
          )}
        </footer>
      </main>
      {done && (
        <div className="toast" role="status">
          <Check size={18} />
          Cálculo concluído · {km(s.distancia_total_km)}
        </div>
      )}
      {dialog === "ia" ? (
        <Assistant
          {...{ health, plan, chat, setChat }}
          close={() => {
            setChat([]);
            open("");
          }}
        />
      ) : (
        dialog && (
          <Editor
            {...{ input, busy, error, optimize }}
            start={dialog}
            close={() => {
              open("");
              tab("Visão geral");
              fail("");
            }}
          />
        )
      )}
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);
