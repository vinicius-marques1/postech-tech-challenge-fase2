import React, { useState, useRef, useEffect } from "react";
const Markdown = React.lazy(() => import("react-markdown"));
import {
  X,
  Trash2,
  Plus,
  Sparkles,
  Send,
  LoaderCircle,
  Route,
  RotateCcw,
} from "lucide-react";
import { api } from "./utils";
import example from "./exemplo.json";
function Dialog({ title, close, busy, children, side }) {
  const ref = useRef();
  useEffect(() => {
    const el = ref.current;
    el.showModal();
    return () => el.close();
  }, []);
  return (
    <dialog
      ref={ref}
      className={side ? "drawer" : ""}
      onCancel={(e) => {
        e.preventDefault();
        if (!busy) close();
      }}
      onClick={(e) => {
        if (!busy && e.target === ref.current) close();
      }}
    >
      <div className="modal">
        <div className="row">
          <h2>
            {side && <Sparkles size={21} />}
            {title}
          </h2>
          <button title="Fechar" disabled={busy} onClick={close}>
            <X />
          </button>
        </div>
        {children}
      </div>
    </dialog>
  );
}
const fields = {
  Entregas: [
    ["destino", "Destino"],
    ["demanda_kg", "Carga (kg)", 0.01],
    ["prioridade", "Prioridade"],
    ["lat", "Latitude", -90, 90],
    ["lon", "Longitude", -180, 180],
    ["descricao_carga", "Descrição (opcional)"],
  ],
  Veículos: [
    ["nome", "Nome"],
    ["capacidade_max_kg", "Capacidade (kg)", 0.01],
    ["autonomia_max_km", "Autonomia (km)", 0.01],
  ],
  Depósito: [
    ["nome", "Nome"],
    ["lat", "Latitude", -90, 90],
    ["lon", "Longitude", -180, 180],
  ],
};
const keys = {
  Entregas: "entregas",
  Veículos: "veiculos",
  Depósito: "deposito",
};
export function Editor({ input, start, busy, error, optimize, close }) {
  const [data, update] = useState(() => structuredClone(input)),
    [tab, set] = useState(start),
    [warn, alert] = useState("");
  const depot = tab === "Depósito",
    key = keys[tab],
    list = depot ? [data.deposito] : data[key],
    limit = tab === "Entregas" ? 30 : 10;
  const panel = useRef();
  function change(index, k, val) {
    const draft = structuredClone(data);
    const item = depot ? draft.deposito : draft[key][index];
    item[k] = val;
    update(draft);
    alert("");
  }
  function add() {
    let i = 1;
    const prefix = key === "entregas" ? "ENT-" : "VEIC-";
    while (
      [...data.entregas, ...data.veiculos, data.deposito].some(
        (o) => o.id === prefix + i,
      )
    )
      i++;
    const id = prefix + i;
    const item =
      key === "entregas"
        ? {
            id,
            destino: "",
            lat: "",
            lon: "",
            demanda_kg: 10,
            prioridade: "regular",
          }
        : { id, nome: "", capacidade_max_kg: 100, autonomia_max_km: 80 };
    update({ ...data, [key]: [...list, item] });
    requestAnimationFrame(() =>
      panel.current.querySelector("article:last-of-type input")?.focus(),
    );
  }
  function submit(e) {
    e.preventDefault();
    for (const [t, spec] of Object.entries(fields)) {
      const rows = t === "Depósito" ? [data.deposito] : data[keys[t]];
      for (const [i, r] of rows.entries())
        for (const [k, label, min, max] of spec) {
          if (
            k !== "descricao_carga" &&
            (!String(r[k] ?? "").trim() || r[k] < min || r[k] > max)
          ) {
            set(t);
            alert(
              "Confira o campo “" +
                label +
                "” no item " +
                (i + 1) +
                " de " +
                t +
                ".",
            );
            return;
          }
        }
    }
    alert("");
    optimize(data);
  }
  return (
    <Dialog title="Editar plano" {...{ close, busy }}>
      <form onSubmit={submit}>
        <div className="tabs">
          {Object.keys(keys).map((t) => (
            <button
              key={t}
              type="button"
              className={tab === t ? "active" : ""}
              onClick={() => set(t)}
            >
              {t}
            </button>
          ))}
        </div>
        <div className="body" ref={panel} key={tab}>
          <fieldset disabled={busy}>
            {list.map((r, i) => (
              <article key={r.id}>
                <div className="row">
                  <strong>{r.id}</strong>
                  {!depot && (
                    <button
                      type="button"
                      title={"Remover " + r.id}
                      disabled={list.length <= 1}
                      onClick={() =>
                        update({
                          ...data,
                          [key]: list.filter((o) => o.id !== r.id),
                        })
                      }
                    >
                      <Trash2 size={16} />
                    </button>
                  )}
                </div>
                <div className="fields">
                  {fields[tab].map(([k, label, min, max]) => (
                    <label key={k}>
                      {label}
                      {k === "prioridade" ? (
                        <select
                          value={r[k]}
                          onChange={(e) => change(i, k, e.target.value)}
                        >
                          <option value="regular">Regular</option>
                          <option value="critica">Crítica</option>
                        </select>
                      ) : (
                        <input
                          type={min == null ? "text" : "number"}
                          required={k !== "descricao_carga"}
                          step="any"
                          min={min}
                          max={max}
                          value={r[k] ?? ""}
                          onChange={(e) =>
                            change(
                              i,
                              k,
                              min == null || !e.target.value
                                ? e.target.value
                                : e.target.valueAsNumber,
                            )
                          }
                        />
                      )}
                    </label>
                  ))}
                </div>
              </article>
            ))}
            {!depot && (
              <button
                type="button"
                className="btn"
                disabled={list.length >= limit}
                onClick={add}
              >
                <Plus />
                Adicionar {tab === "Entregas" ? "entrega" : "veículo"}
              </button>
            )}
          </fieldset>
        </div>
        {(warn || error) && <p role="alert">{warn || error}</p>}
        <div className="actions">
          <button
            type="button"
            disabled={busy}
            onClick={() => {
              update(structuredClone(example));
              alert("");
            }}
          >
            <RotateCcw size={16} />
            Restaurar exemplo
          </button>
          <button className="btn primary" disabled={busy}>
            {busy ? <LoaderCircle className="spin" /> : <Route />}
            {busy ? "Otimizando…" : "Salvar e otimizar"}
          </button>
        </div>
      </form>
    </Dialog>
  );
}
const modes = {
  Chat: "ask",
  Instruções: "driver-instructions",
  Relatório: "efficiency-report",
  Sugestões: "improvement-suggestions",
};
export function Assistant({ plan, health, chat, setChat, close }) {
  const [mode, set] = useState("Chat"),
    [vehicle, pick] = useState(""),
    [text, type] = useState(""),
    [busy, wait] = useState(false),
    [error, fail] = useState("");
  const end = useRef(),
    isChat = mode === "Chat",
    driver = mode === "Instruções",
    enabled = health?.llm_configurado;
  const answers = chat.filter((m) => m.mode === mode);

  useEffect(() => {
    end.current?.scrollIntoView({ block: "nearest" });
  }, [mode, chat, busy]);
  async function send(e) {
    e.preventDefault();
    if (!enabled || busy) return;
    const body = isChat
      ? { resultado: plan, pergunta: text.trim() }
      : driver
        ? { resultado: plan, veiculo_id: vehicle || null }
        : { resultados: [plan] };
    wait(true);
    fail("");
    try {
      const a = await api("/api/v1/llm/" + modes[mode], body);
      const question = isChat
        ? text.trim()
        : driver
          ? plan.rotas.find((r) => r.veiculo_id === vehicle)?.veiculo_nome ||
            "Todos os veículos"
          : mode;
      setChat((c) => [
        ...c,
        {
          mode,
          question,
          answer: a.conteudo,
          warning: a.validacao?.numeros_sem_correspondencia?.length > 0,
        },
      ]);
      if (isChat) type("");
    } catch (e) {
      fail(e.message);
    } finally {
      wait(false);
    }
  }
  return (
    <Dialog title="RotaMed AI" side close={close} busy={busy}>
      <div className="tabs">
        {Object.keys(modes).map((t) => (
          <button
            key={t}
            className={mode === t ? "active" : ""}
            onClick={() => {
              set(t);
              fail("");
            }}
          >
            {t}
          </button>
        ))}
      </div>
      <div className="body conversation">
        {!enabled && (
          <p role="status">
            {health === false
              ? "A API está indisponível."
              : health == null
                ? "Verificando conexão…"
                : "Para ativar o assistente, configure GEMINI_API_KEY no arquivo .env do servidor e reinicie a aplicação. O mapa e a otimização continuam disponíveis."}
          </p>
        )}
        {!answers.length && (
          <>
            <h3>
              {
                {
                  Chat: "O que você quer saber sobre o plano?",
                  Instruções: "Instruções para o motorista",
                  Relatório: "Relatório diário de eficiência",
                  Sugestões: "Como melhorar as rotas?",
                }[mode]
              }
            </h3>
            {isChat ? (
              [
                "Quais são as entregas críticas?",
                "Qual veículo percorre a maior distância?",
              ].map((q) => (
                <button
                  key={q}
                  disabled={!enabled}
                  className="example"
                  onClick={() => type(q)}
                >
                  {q}
                </button>
              ))
            ) : (
              <p>
                Use os dados do plano atual para gerar{" "}
                {driver
                  ? "as orientações de entrega."
                  : mode === "Relatório"
                    ? "um resumo de distâncias, carga e eficiência."
                    : "sugestões para a operação."}
              </p>
            )}
          </>
        )}
        {answers.map((m, i) => (
          <div key={i}>
            <div className="bubble">{m.question}</div>
            <React.Suspense fallback="Carregando…">
              <Markdown skipHtml disallowedElements={["img"]}>
                {m.answer}
              </Markdown>
            </React.Suspense>
            {m.warning && (
              <p role="alert">Confira os números da resposta com o plano.</p>
            )}
          </div>
        ))}
        {busy && <p>Gerando resposta…</p>}
        {error && <p role="alert">{error}</p>}
        <div ref={end} />
      </div>
      <form className="compose" onSubmit={send}>
        {driver && (
          <select
            aria-label="Veículo para instruções"
            value={vehicle}
            onChange={(e) => pick(e.target.value)}
          >
            <option value="">Todos os veículos</option>
            {plan.rotas.map((r) => (
              <option key={r.veiculo_id} value={r.veiculo_id}>
                {r.veiculo_nome}
              </option>
            ))}
          </select>
        )}
        {isChat && (
          <input
            aria-label="Pergunta"
            placeholder="Pergunte sobre as rotas"
            minLength={3}
            maxLength={500}
            value={text}
            disabled={!enabled || busy}
            onChange={(e) => type(e.target.value)}
          />
        )}
        <button
          className="btn primary"
          disabled={!enabled || busy || (isChat && text.trim().length < 3)}
          title={isChat ? "Enviar" : "Gerar"}
        >
          {busy ? (
            <LoaderCircle className="spin" />
          ) : isChat ? (
            <Send />
          ) : (
            <>
              <Sparkles />
              Gerar
            </>
          )}
        </button>
      </form>
    </Dialog>
  );
}
