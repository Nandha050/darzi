import React, { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import { useTranslation } from "react-i18next";
import "./lang";
import "./style.css";
import {
  Mic,
  MicOff,
  PhoneOff,
  Scissors,
  Plus,
  Users,
  ClipboardList,
  CalendarDays,
  Clock3,
  Wallet,
  ChevronRight,
  Globe2,
  ArrowRight,
  X,
  House,
  Search,
} from "lucide-react";
import Editor, { statuses } from "./Editor";
import { start } from "./live";

async function api(path, data) {
  const res = await fetch(
    "/api/" + path,
    data
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(data),
        }
      : {},
  );
  const body = await res.json();
  if (!res.ok)
    throw Error(
      typeof body.detail === "string"
        ? body.detail
        : body.detail?.[0]?.msg || "Check details",
    );
  return body;
}
const cash = (n) =>
  "₹" + Number(n).toLocaleString("en-IN", { maximumFractionDigits: 2 });
function App() {
  const { t, i18n } = useTranslation();
  const [page, go] = useState("Home"),
    [book, setBook] = useState({ orders: [] }),
    [people, setPeople] = useState([]),
    [filter, filterBy] = useState("All"),
    [q, search] = useState(""),
    [matches, setMatches] = useState([]);
  const [detail, show] = useState(null),
    [paused, setPaused] = useState(false),
    [speech, setSpeech] = useState(localStorage.darziSpeech || "auto"),
    [browser, setBrowser] = useState(false),
    [interim, setInterim] = useState(""),
    [dictation, setDictation] = useState(""),
    [correction, correct] = useState(null),
    [speechError, setSpeechError] = useState(""),
    [form, edit] = useState(null),
    [draft, preview] = useState(null),
    [notice, say] = useState(""),
    [state, phase] = useState("idle"),
    [muted, mute] = useState(false),
    [lines, transcript] = useState([]),
    [result, display] = useState(null);
  const live = useRef(),
    turn = useRef(0),
    active = state !== "idle";
  const refresh = () =>
    Promise.all([api("dashboard"), api("customers")])
      .then(([b, p]) => {
        setBook(b);
        setPeople(p);
      })
      .catch(() => say("connection"));
  useEffect(() => {
    refresh();
    const end = () => live.current?.stop();
    window.addEventListener("pagehide", end);
    return () => {
      end();
      window.removeEventListener("pagehide", end);
    };
  }, []);
  useEffect(() => {
    let skip = false;
    if (q)
      api("customers?q=" + encodeURIComponent(q))
        .then((p) => {
          if (!skip) setMatches(p);
        })
        .catch(() => say("connection"));
    return () => {
      skip = true;
    };
  }, [q, people]);
  const date = (s, long = false) =>
    s &&
    new Date(s.slice(0, 10) + "T12:00:00").toLocaleDateString(
      i18n.language + "-IN",
      {
        day: "numeric",
        month: long ? "long" : "short",
        ...(long ? { weekday: "long", year: "numeric" } : {}),
      },
    );
  function reset() {
    show(null);
    edit(null);
    preview(null);
    say("");
  }
  function navigate(p, f = "All") {
    reset();
    go(p);
    filterBy(f);
    search("");
    display(null);
  }
  function receive(e) {
    if (e.paused !== undefined) {
      setPaused(e.paused);
      mute(false);
    }
    if (e.fallback) setSpeechError("localFallback");
    if (e.dictation || e.user) setSpeechError("");
    if (e.dictation !== undefined) setDictation(e.dictation);
    if (e.browser) setBrowser(true);
    if (e.interim !== undefined) setInterim(e.interim);
    if (e.speechError !== undefined) setSpeechError(e.speechError);
    if (e.state) phase(e.state);
    if (e.state === "idle") {
      preview(null);
      mute(false);
    }
    if (e.fatal) say(e.fatal);
    if (e.user) phase("listening");
    if (e.working) phase("working");
    if (e.done) turn.current++;
    if (e.user || e.assistant) {
      const role = e.user ? "user" : "assistant",
        id = role + turn.current;
      transcript((prev) =>
        prev.at(-1)?.id === id
          ? [
              ...prev.slice(0, -1),
              { id, role, text: prev.at(-1).text + e[role] },
            ]
          : [...prev.slice(-2), { id, role, text: e[role] }],
      );
    }
    if (
      e.partial ||
      e.orders ||
      e.matches ||
      e.saved ||
      e.preview ||
      e.cancelled ||
      e.error
    ) {
      preview(e.preview ? e : null);
      display(e);
      say(e.error || "");
      if (e.saved) {
        refresh();
        say("Saved");
      }
    }
  }
  function begin() {
    setPaused(false);
    correct(null);
    setDictation("");
    setBrowser(false);
    setSpeechError("");
    setInterim("");
    navigate("Home");
    transcript([]);
    live.current = start(i18n.language, receive, speech);
  }
  async function review(data) {
    try {
      say("");
      preview(await api("preview", data));
    } catch (e) {
      say(e.message);
    }
  }
  async function decide(confirm) {
    const token = draft.token;
    if (active) {
      live.current.send(confirm ? { token } : { cancel: true });
      preview(null);
      return;
    }
    preview(null);
    try {
      const res = await api("decision", { token, confirm });
      if (res.saved) {
        reset();
        show(res.saved);
        say("Saved");
        refresh();
      }
    } catch (e) {
      say(e.message);
    }
  }
  const alert = notice && (
    <div className="notice" role="status">
      {t(notice)}
      <button aria-label="Close" onClick={() => say("")}>
        <X size={17} />
      </button>
    </div>
  );
  function card(r, actions = false) {
    return (
      <div className="box grid gap-3" key={r.order_id || r.customer_id}>
        <div>
          <h3>
            {r.name} {r.order_id && <small>#{r.order_id}</small>}
          </h3>
          <p>
            {r.phone} {r.address}
          </p>
        </div>
        {r.order_id && (
          <>
            <div>
              {t("Delivery")} · {date(r.delivery, true)}{" "}
              <span className={"badge " + r.status}>{t(r.status)}</span>
            </div>
            {r.garments.map((g, i) => (
              <div className="piece" key={i}>
                <b>
                  {g.quantity} × {g.original || t(g.kind, { lng: r.order_language })}
                </b>
                <div className="flex gap-3 flex-wrap">
                  {Object.entries(g.measurements).map(([k, v]) => (
                    <span key={k}>
                      {t(k, { lng: r.order_language })}{" "}
                      <b>
                        {v} {g.unit}
                      </b>
                    </span>
                  ))}
                </div>
                {g.instructions}
              </div>
            ))}
            {r.notes}
            {r.transcript && (
              <details className="my-3">
                <summary className="cursor-pointer">{t("Original transcript")}</summary>
                <p className="whitespace-pre-wrap break-words">{r.transcript}</p>
              </details>
            )}
            <div className="flex justify-between flex-wrap">
              {["total", "paid", "balance"].map((k) => (
                <div key={k}>
                  {t(k[0].toUpperCase() + k.slice(1))}
                  <h3>{cash(r[k])}</h3>
                </div>
              ))}
            </div>
            {!!r.payments.length && (
              <div>
                <b>{t("Payments")}</b>
                {r.payments.map((p, i) => (
                  <p key={i}>
                    {date(p.date)} · {p.kind} · {cash(p.amount)}
                  </p>
                ))}
              </div>
            )}
            {actions && (
              <div className="flex gap-3 flex-wrap">
                {[
                  ["edit", "Edit"],
                  ["create", "Repeat order"],
                  ...(Number(r.balance) > 0 && r.status !== "cancelled"
                    ? [["payment", "Record payment"]]
                    : []),
                ].map(([action, label]) => (
                  <button
                    key={action}
                    className="outline"
                    onClick={() => {
                      say("");
                      edit({ ...r, action });
                    }}
                  >
                    {t(label)}
                  </button>
                ))}
              </div>
            )}
          </>
        )}
      </div>
    );
  }
  const confirmation = draft && (
    <div className="grid gap-3">
      {draft.before && (
        <>
          <b>{t("Before")}</b>
          {card(draft.before)}
        </>
      )}
      <b>{t("Review")}</b>
      {card(draft.preview)}
      <div className="flex gap-4">
        <button className="primary" onClick={() => decide(true)}>
          {t("Confirm")}
        </button>
        <button onClick={() => decide(false)}>{t("Cancel")}</button>
      </div>
    </div>
  );
  const home = page === "Home",
    modal = form || detail;
  const rows = book.orders.filter(
    (o) =>
      (!q ||
        matches.some((c) => c.customer_id === o.customer_id) ||
        String(o.order_id) === q) &&
      (filter === "All" ||
        filter === o.status ||
        (filter === "Overdue" && o.overdue) ||
        (filter === "Due today" && o.active && o.delivery === book.today) ||
        (filter === "Pending orders" && o.active) ||
        (filter === "Outstanding" &&
          Number(o.balance) > 0 &&
          o.status !== "cancelled")),
  );
  const upcoming = book.orders
    .filter((o) => o.active && !o.overdue)
    .sort((a, b) => a.delivery.localeCompare(b.delivery));
  function list(orders, compact = false) {
    return orders.length ? (
      orders.map((o) => (
        <button
          className="row"
          key={o.order_id}
          onClick={() => {
            say("");
            show(o);
          }}
        >
          <span className={"avatar a" + (o.customer_id % 4)}>
            {o.name
              .split(" ")
              .slice(0, 2)
              .map((w) => w[0])
              .join("")}
          </span>
          <span className="grow text-left">
            <b>{o.name}</b>
            <small>
              #{o.order_id} ·{" "}
              {o.garments.map((g) => g.quantity + " " + t(g.kind)).join(", ")}
            </small>
          </span>
          {!compact && (
            <span className={"badge " + (o.overdue ? "late" : o.status)}>
              {t(o.overdue ? "Overdue" : o.status)}
            </span>
          )}
          <span className="when">
            {compact && o.delivery === book.today
              ? t("Today")
              : date(o.delivery)}
          </span>
          <ChevronRight size={16} />
        </button>
      ))
    ) : (
      <p className="p-6">{t("No records")}</p>
    );
  }
  return (
    <>
      <header>
        <div className="wrap flex items-center justify-between">
          <div className="brand">
            <Scissors />
            Darzi
          </div>
          <nav>
            {[
              [House, "Home"],
              [ClipboardList, "Orders"],
              [Users, "Customers"],
            ].map(([Icon, p]) => (
              <button
                key={p}
                disabled={active}
                className={page === p ? "selected" : ""}
                onClick={() => navigate(p)}
              >
                <Icon size={18} />
                {t(p)}
              </button>
            ))}
          </nav>
          <div className="flex items-center gap-2">
            <Globe2 size={18} />
            <select
              aria-label="Language"
              disabled={active}
              value={i18n.language}
              onChange={(e) => {
                localStorage.lang = e.target.value;
                i18n.changeLanguage(e.target.value);
              }}
            >
              <option value="en">English</option>
              <option value="te">తెలుగు</option>
              <option value="hi">हिन्दी</option>
            </select>
          </div>
        </div>
      </header>
      <main className="wrap">
        <div className="top flex justify-between items-center">
          <div className="flex items-center gap-2">
            <CalendarDays size={18} />
            {date(book.today, true)}
          </div>
          {!active && (
            <button
              className="primary"
              onClick={() => {
                reset();
                edit({ action: "create" });
              }}
            >
              <Plus />
              {t("New order")}
            </button>
          )}
        </div>
        {!modal && alert}
        {home && (
          <section className="hero">
            <div className="intro">
              <div className="eyebrow">SPEAK. SAVE. RETRIEVE.</div>
              {!active && (
                <label className="voice-language">
                  {t("Speech")}{" "}
                  <select
                    aria-label={t("Speech")}
                    value={speech}
                    onChange={(e) => {
                      localStorage.darziSpeech = e.target.value;
                      setSpeech(e.target.value);
                    }}
                  >
                    <option value="auto">{t("Auto detect")}</option>
                    <option value="tenglish">Tenglish</option>
                    <option value="te">తెలుగు</option>
                    <option value="en">English</option>
                    <option value="hinglish">Hinglish</option>
                    <option value="hi">हिन्दी</option>
                  </select>
                </label>
              )}
              <h1>
                {active
                  ? t(
                      paused && state !== "working" && state !== "speaking"
                        ? "Mic off"
                        : muted
                          ? "Mute"
                          : state,
                    )
                  : t("Speak to manage your orders.")}
              </h1>
              {!active ? (
                <div className="examples">
                  {t("Try saying")} <br />“{t("Who has a delivery today?")}”
                  <br />“{t("Show Ravi’s measurements")}”
                </div>
              ) : (
                <div className="flex gap-5">
                  {!paused && (
                    <button
                      onClick={() => {
                        mute(!muted);
                        live.current.mute(!muted);
                      }}
                    >
                      {muted ? <Mic /> : <MicOff />}
                      {t(muted ? "Unmute" : "Mute")}
                    </button>
                  )}
                  <button onClick={() => live.current.stop()}>
                    <PhoneOff />
                    {t("End")}
                  </button>
                </div>
              )}
            </div>
            <div className="voice">
              <button
                aria-label={t(
                  active
                    ? browser
                      ? paused
                        ? "Speak again"
                        : "Finish"
                      : "End"
                    : "Start speaking",
                )}
                disabled={
                  active && browser && ["working", "connecting"].includes(state)
                }
                onClick={
                  active
                    ? () =>
                        browser
                          ? paused
                            ? live.current.resume()
                            : live.current.send({ finish: true })
                          : live.current.stop()
                    : begin
                }
                className={"mic " + (active && !paused ? "on" : "")}
              >
                {muted ? <MicOff /> : <Mic />}
              </button>
              <b>
                {t(
                  active
                    ? browser
                      ? paused
                        ? "Speak again"
                        : "Finish"
                      : "End"
                    : "Start speaking",
                )}
              </b>
            </div>
            <img src="/machine.svg" alt="" />
          </section>
        )}
        {active ? (
          <section className="panel p-5 grid gap-3" aria-live="polite">
            {browser && (
              <>
                {speechError && <p className="notice">{t(speechError)}</p>}
                <b>{t(paused ? "pausedHint" : "listeningHint")}</b>
                {(dictation || interim) && (
                  <div className="box">
                    {dictation} {interim}
                    {speechError === "incomplete" && correction === null && (
                      <button className="underline ml-2" onClick={() => correct(dictation)}>
                        {t("Edit transcript")}
                      </button>
                    )}
                  </div>
                )}
                <form
                  className="flex gap-2"
                  onSubmit={(e) => {
                    e.preventDefault();
                    const input = e.currentTarget.elements.command;
                    if (input.value.trim()) {
                      live.current.send({ text: input.value.trim() });
                      input.value = "";
                    }
                  }}
                >
                  <input
                    name="command"
                    aria-label={t("Type a command")}
                    placeholder={t("Type a command")}
                    maxLength={3000}
                  />
                  <button
                    className="primary"
                    disabled={state === "connecting" || state === "working"}
                  >
                    {t("Send")}
                  </button>
                </form>
              </>
            )}
            {lines.map((l, i) => (
              <p key={i}>
                <b>{l.role === "assistant" ? "Darzi" : "🎙"} </b>
                {l.text}
                {browser &&
                  l.role === "user" &&
                  !lines.slice(i + 1).some((v) => v.role === "user") &&
                  !result?.saved &&
                  state !== "working" &&
                  correction === null && (
                    <button
                      className="underline"
                      onClick={() => correct(l.text)}
                    >
                      {t("Edit transcript")}
                    </button>
                  )}
              </p>
            ))}
            {correction !== null && (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (correction.trim()) {
                    live.current.send({
                      text: correction.trim(),
                      replace: true,
                    });
                    preview(null);
                    correct(null);
                  }
                }}
              >
                <textarea
                  autoFocus
                  className="w-full border rounded-lg p-3"
                  rows={4}
                  value={correction}
                  onChange={(e) => correct(e.target.value)}
                  aria-label={t("Edit transcript")}
                />
                <div className="flex gap-4">
                  <button className="primary">{t("Review")}</button>
                  <button type="button" onClick={() => correct(null)}>
                    {t("Cancel")}
                  </button>
                </div>
              </form>
            )}
            {result?.partial && (
              <div className="box whitespace-pre-line">{result.partial}</div>
            )}
            {correction === null &&
              (confirmation ||
                (result?.saved && card(result.saved)) ||
                result?.orders?.map((o) => card(o)) ||
                result?.matches?.map((o) => card(o)))}
          </section>
        ) : (
          <>
            {home ? (
              <div className="stats">
                {[
                  [Users, "Customers", book.customers],
                  [ClipboardList, "Pending orders", book.pending],
                  [CalendarDays, "Due today", book.due],
                  [Clock3, "Overdue", book.overdue],
                  [Wallet, "Outstanding", cash(book.outstanding || 0)],
                ].map(([Icon, k, n]) => (
                  <button
                    key={k}
                    onClick={() =>
                      k === "Customers" ? navigate(k) : navigate("Orders", k)
                    }
                  >
                    <i>
                      <Icon />
                    </i>
                    <span>
                      {t(k)}
                      <strong>{n ?? "–"}</strong>
                    </span>
                  </button>
                ))}
              </div>
            ) : (
              <div className="flex gap-3 flex-wrap items-center mb-5">
                <h2 className="grow">{t(page)}</h2>
                <div className="search">
                  <Search size={18} />
                  <input
                    placeholder={t("Name or phone")}
                    value={q}
                    onChange={(e) => search(e.target.value)}
                  />
                </div>
                {page === "Orders" && (
                  <select
                    value={filter}
                    onChange={(e) => filterBy(e.target.value)}
                  >
                    {[
                      "All",
                      ...statuses,
                      "Overdue",
                      "Pending orders",
                      "Due today",
                      "Outstanding",
                    ].map((s) => (
                      <option key={s} value={s}>
                        {t(s)}
                      </option>
                    ))}
                  </select>
                )}
              </div>
            )}
            {page === "Customers" ? (
              <section className="panel">
                {(q ? matches : people).map((c) => (
                  <button
                    className="row"
                    key={c.customer_id}
                    onClick={() => show(c)}
                  >
                    <b>{c.name}</b> {c.phone} {c.address}
                    <ChevronRight />
                  </button>
                ))}
                {!(q ? matches : people).length && (
                  <p className="p-6">{t("No records")}</p>
                )}
              </section>
            ) : (
              <div className={home ? "split" : ""}>
                <section className="panel">
                  {home && (
                    <div className="heading">
                      <h2>{t("Recent orders")}</h2>
                      <button onClick={() => navigate("Orders")}>
                        {t("View all")}
                        <ArrowRight size={16} />
                      </button>
                    </div>
                  )}
                  {list(home ? rows.slice(0, 5) : rows)}
                </section>
                {home && (
                  <section className="panel">
                    <div className="heading">
                      <h2>{t("Upcoming deliveries")}</h2>
                      <CalendarDays size={21} />
                    </div>
                    {list(upcoming.slice(0, 5), true)}
                  </section>
                )}
              </div>
            )}
          </>
        )}
      </main>
      {modal && (
        <div className="shade">
          <article role="dialog" aria-modal="true">
            <button
              className="close"
              aria-label={t("Cancel")}
              onClick={() => {
                if (draft) decide(false);
                reset();
              }}
            >
              <X />
            </button>
            {alert}
            <div hidden={!!draft}>
              {form ? (
                <Editor source={form} customers={people} review={review} />
              ) : detail.order_id ? (
                card(detail, true)
              ) : (
                <div className="grid gap-4">
                  {card(detail)}
                  <div className="flex gap-4">
                    <button
                      onClick={() => edit({ ...detail, action: "customer" })}
                    >
                      {t("Edit")}
                    </button>
                    <button
                      className="primary"
                      onClick={() => edit({ ...detail, action: "create" })}
                    >
                      {t("New order")}
                    </button>
                  </div>
                  {book.orders
                    .filter((o) => o.customer_id === detail.customer_id)
                    .map((o) => card(o, true))}
                </div>
              )}
            </div>
            {confirmation}
          </article>
        </div>
      )}
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);
