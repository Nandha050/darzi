import React, { useState } from "react";
import { useTranslation } from "react-i18next";
import { X, Plus } from "lucide-react";
export const statuses = [
  "pending",
  "in_progress",
  "ready",
  "delivered",
  "cancelled",
];
const blank = () => ({
  kind: "shirt",
  quantity: 1,
  unit: "",
  instructions: "",
  pairs: [],
});
export default function Editor({ source, customers, review }) {
  const { t, i18n } = useTranslation();
  const {
    action,
    order_id,
    customer_id,
    name,
    phone,
    address,
    delivery,
    total,
    status,
    notes,
    garments,
    aliases,
  } = source;
  const edit = action === "edit",
    pay = action === "payment",
    contact = action === "customer";
  const [x, set] = useState({
    action,
    customer_id,
    name,
    phone,
    address,
    aliases,
    language: source.language || i18n.language,
    ...(edit || pay ? { order_id } : {}),
    ...(!pay && !contact
      ? {
          delivery: edit ? delivery : "",
          total,
          status: edit ? status : "pending",
          notes,
          garments: garments?.map((g) => ({
            ...g,
            pairs: Object.entries(g.measurements),
          })) || [blank()],
        }
      : {}),
  });
  const [problem, error] = useState("");
  const change = (k, v) => set({ ...x, [k]: v });
  function field(k, label, type = "text", required = true) {
    return (
      <label>
        {t(label)}
        <input
          value={x[k] ?? ""}
          type={type}
          required={required}
          pattern={k === "phone" ? "[0-9]{10}" : undefined}
          min={pay ? "0.01" : "0"}
          step="0.01"
          onChange={(e) => change(k, e.target.value)}
        />
      </label>
    );
  }
  function submit(e) {
    e.preventDefault();
    const data = { ...x };
    if (!data.amount) delete data.amount;
    if (x.garments) {
      for (const g of x.garments)
        if (
          new Set(g.pairs.map(([k]) => k.trim().toLowerCase())).size !==
          g.pairs.length
        )
          return error(t("Check details"));
      data.garments = x.garments.map(({ pairs, ...g }) => ({
        ...g,
        measurements: Object.fromEntries(pairs),
      }));
    }
    review(data);
  }
  return (
    <form onSubmit={submit} className="grid gap-4">
      <h2>
        {t(pay ? "Record payment" : edit || contact ? "Edit" : "New order")}{" "}
        {source.name}
      </h2>
      {pay ? (
        <>
          <p>
            {t("Balance")} ₹{source.balance}
          </p>
          {field("amount", "Record payment", "number")}
        </>
      ) : (
        <>
          {!edit && !contact && (
            <label>
              {t("Existing customer")}
              <select
                value={x.customer_id || ""}
                onChange={(e) =>
                  set({
                    ...x,
                    customer_id: Number(e.target.value) || undefined,
                    name: "",
                    address: "",
                    phone: "",
                    aliases: [],
                  })
                }
              >
                <option value="">{t("New customer")}</option>
                {customers.map((c) => (
                  <option key={c.customer_id} value={c.customer_id}>
                    {c.name} · {c.phone || c.address} #{c.customer_id}
                  </option>
                ))}
              </select>
            </label>
          )}
          {(contact || !x.customer_id) && (
            <>
              {field("name", "Name")}
              {field("phone", "Phone", "tel", false)}
              {field("address", "Address", "text", false)}
            </>
          )}
          {!contact && (
            <>
              <div className="grid grid-cols-2 gap-3">
                {field("delivery", "Delivery", "date")}
                {field("total", "Total", "number")}
                {edit ? (
                  <label>
                    {t("Status")}
                    <select
                      value={x.status}
                      onChange={(e) => change("status", e.target.value)}
                    >
                      {statuses.map((s) => (
                        <option value={s} key={s}>
                          {t(s)}
                        </option>
                      ))}
                    </select>
                  </label>
                ) : (
                  field("amount", "Advance", "number", false)
                )}
                {field("notes", "Notes", "text", false)}
              </div>
              {x.garments.map((g, i) => {
                const update = (patch) =>
                  change(
                    "garments",
                    x.garments.map((v, j) =>
                      i === j ? { ...v, ...patch } : v,
                    ),
                  );
                return (
                  <section key={i} className="box grid gap-3">
                    <div className="flex items-end gap-2">
                      <label>
                        {t("Garment")}
                        <select
                          value={g.kind}
                          onChange={(e) =>
                            update({ kind: e.target.value, original: "" })
                          }
                        >
                          {[
                            "shirt",
                            "pant",
                            "blouse",
                            "kurta",
                            "salwar",
                            "other",
                          ].map((k) => (
                            <option value={k} key={k}>
                              {t(k)}
                            </option>
                          ))}
                        </select>
                      </label>
                      <label>
                        {t("Quantity")}
                        <input
                          type="number"
                          required
                          min="1"
                          value={g.quantity}
                          onChange={(e) => update({ quantity: e.target.value })}
                        />
                      </label>
                      <label>
                        {t("Unit")}
                        <select
                          required={!!g.pairs.length}
                          value={g.unit}
                          onChange={(e) => update({ unit: e.target.value })}
                        >
                          <option value="">—</option>
                          <option>in</option>
                          <option>cm</option>
                        </select>
                      </label>
                      {x.garments.length > 1 && (
                        <button
                          type="button"
                          aria-label={t("Remove")}
                          onClick={() =>
                            change(
                              "garments",
                              x.garments.filter((_, j) => i !== j),
                            )
                          }
                        >
                          <X />
                        </button>
                      )}
                    </div>
                    {g.pairs.map((pair, j) => (
                      <div key={j} className="flex gap-2">
                        {pair.map((v, m) => (
                          <input
                            key={m}
                            required
                            placeholder={m ? "0" : t("Measurement")}
                            type={m ? "number" : "text"}
                            step="any"
                            min="0.001"
                            value={v}
                            onChange={(e) =>
                              update({
                                pairs: g.pairs.map((p, k) =>
                                  j === k
                                    ? p.map((a, b) =>
                                        m === b ? e.target.value : a,
                                      )
                                    : p,
                                ),
                              })
                            }
                          />
                        ))}
                        <button
                          type="button"
                          aria-label={t("Remove")}
                          onClick={() =>
                            update({ pairs: g.pairs.filter((_, k) => j !== k) })
                          }
                        >
                          <X />
                        </button>
                      </div>
                    ))}
                    <button
                      type="button"
                      onClick={() => update({ pairs: [...g.pairs, ["", ""]] })}
                    >
                      <Plus />
                      {t("Add measurement")}
                    </button>
                    <label>
                      {t("Instructions")}
                      <input
                        value={g.instructions}
                        onChange={(e) =>
                          update({ instructions: e.target.value })
                        }
                      />
                    </label>
                  </section>
                );
              })}
              <button
                type="button"
                onClick={() => change("garments", [...x.garments, blank()])}
              >
                <Plus />
                {t("Add garment")}
              </button>
            </>
          )}
        </>
      )}
      {problem}
      <button className="primary">{t("Review")}</button>
    </form>
  );
}
