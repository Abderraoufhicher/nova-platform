
import { useState } from "react";
import {
  ArrowUpFromLine,
  ArrowLeftRight,
  CheckCircle2,
  AlertCircle,
  PackagePlus,
} from "lucide-react";

import {
  issueInventoryStock,
  transferInventoryStock,
  createInventoryOpeningBalance,
} from "./services/inventory";

const labels = {
  ar: {
    issue: "صرف مواد",
    opening: "الرصيد الافتتاحي",
    submitOpening: "تسجيل الرصيد الافتتاحي",
    openingHelp: "يسجل مرة واحدة فقط قبل أول حركة للصنف في المستودع. يتطلب صلاحية مدير الشركة أو مدير المشتريات.",
    transfer: "تحويل بين المستودعات",
    warehouse: "المستودع",
    source: "المستودع المصدر",
    destination: "المستودع المستلم",
    item: "الصنف",
    quantity: "الكمية",
    reference: "المرجع",
    notes: "ملاحظات",
    submitIssue: "تأكيد الصرف",
    submitTransfer: "تأكيد التحويل",
    select: "اختر",
    successIssue: "تم صرف المواد وتحديث الرصيد.",
    successOpening: "تم تسجيل الرصيد الافتتاحي في سجل المخزون.",
    successTransfer: "تم التحويل وتحديث أرصدة المستودعين.",
    required: "يرجى إكمال الحقول المطلوبة.",
    different: "يجب اختيار مستودعين مختلفين.",
    saving: "جارٍ التنفيذ...",
  },
  fr: {
    issue: "Sortie de stock",
    opening: "Stock initial",
    submitOpening: "Enregistrer le stock initial",
    openingHelp: "À enregistrer une seule fois avant le premier mouvement de l’article dans l’entrepôt. Réservé à l’administrateur ou au responsable des achats.",
    transfer: "Transfert entre entrepôts",
    warehouse: "Entrepôt",
    source: "Entrepôt source",
    destination: "Entrepôt destinataire",
    item: "Article",
    quantity: "Quantité",
    reference: "Référence",
    notes: "Notes",
    submitIssue: "Confirmer la sortie",
    submitTransfer: "Confirmer le transfert",
    select: "Sélectionner",
    successIssue: "Sortie enregistrée et stock mis à jour.",
    successOpening: "Le stock initial a été enregistré dans le registre.",
    successTransfer: "Transfert enregistré et stocks mis à jour.",
    required: "Veuillez remplir les champs obligatoires.",
    different: "Les deux entrepôts doivent être différents.",
    saving: "Traitement...",
  },
  en: {
    issue: "Stock issue",
    opening: "Opening balance",
    submitOpening: "Post opening balance",
    openingHelp: "Recorded once, before the first stock movement for this item in this warehouse. Requires company administrator or procurement manager permission.",
    transfer: "Warehouse transfer",
    warehouse: "Warehouse",
    source: "Source warehouse",
    destination: "Destination warehouse",
    item: "Item",
    quantity: "Quantity",
    reference: "Reference",
    notes: "Notes",
    submitIssue: "Confirm issue",
    submitTransfer: "Confirm transfer",
    select: "Select",
    successIssue: "Stock issue posted and balance updated.",
    successOpening: "Opening balance posted to the stock ledger.",
    successTransfer: "Transfer posted and both balances updated.",
    required: "Please complete the required fields.",
    different: "Select two different warehouses.",
    saving: "Processing...",
  },
};

const initialForm = {
  warehouse_id: "",
  source_warehouse_id: "",
  destination_warehouse_id: "",
  item_id: "",
  quantity: "",
  reference: "",
  notes: "",
};

const operationStyles = `
.nova-inventory .operation-switch {
  display:flex;
  gap:7px;
  flex-wrap:wrap;
  margin:12px 0;
}
.nova-inventory .operation-switch button {
  min-height:32px;
  border:1px solid var(--border-color, rgba(130,130,150,.25));
  border-radius:8px;
  padding:6px 10px;
  background:var(--card-bg, rgba(120,120,140,.08));
  color:inherit;
  cursor:pointer;
  display:inline-flex;
  align-items:center;
  justify-content:center;
  gap:6px;
  font:inherit;
  font-size:11px;
  font-weight:600;
}
.nova-inventory .operation-switch button.active {
  background:#6752d5;
  border-color:#6752d5;
  color:white;
}
.nova-inventory .operation-form {
  display:grid;
  grid-template-columns:repeat(2,minmax(0,1fr));
  gap:10px;
}
.nova-inventory .operation-field {
  display:flex;
  flex-direction:column;
  gap:5px;
  min-width:0;
}
.nova-inventory .operation-field.full {
  grid-column:1/-1;
}
.nova-inventory .operation-field label {
  font-size:11px;
  font-weight:700;
}
.nova-inventory .operation-field input,
.nova-inventory .operation-field select,
.nova-inventory .operation-field textarea {
  width:100%;
  min-height:34px;
  padding:7px 9px;
  border:1px solid var(--border-color, rgba(130,130,150,.3));
  border-radius:7px;
  background:var(--input-bg, transparent);
  color:inherit;
  font:inherit;
  font-size:11px;
}
.nova-inventory .operation-field textarea {
  min-height:65px;
  resize:vertical;
}
.nova-inventory .operation-submit {
  min-height:32px;
  margin-top:12px;
  border:1px solid #6752d5;
  border-radius:8px;
  padding:6px 12px;
  background:#6752d5;
  color:white;
  font:inherit;
  font-size:11px;
  font-weight:600;
  cursor:pointer;
}
.nova-inventory .operation-submit:disabled {
  opacity:.55;
  cursor:not-allowed;
}
@media(max-width:650px) {
  .nova-inventory .operation-form {
    grid-template-columns:1fr;
  }
  .nova-inventory .operation-field.full {
    grid-column:auto;
  }
  .nova-inventory .operation-switch button {
    flex:1 1 42%;
  }
}
`;

export default function InventoryOperations({
  company,
  warehouses = [],
  items = [],
  language = "ar",
  onSuccess,
}) {
  const t = labels[language] || labels.ar;
  const rtl = language === "ar";

  const [mode, setMode] = useState("issue");
  const [form, setForm] = useState(initialForm);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  function update(field, value) {
    setForm((current) => ({
      ...current,
      [field]: value,
    }));
  }

  function resetMessages() {
    setError("");
    setNotice("");
  }

  async function submit(event) {
    event.preventDefault();
    resetMessages();

    if (
      !form.item_id ||
      !form.quantity ||
      Number(form.quantity) <= 0
    ) {
      setError(t.required);
      return;
    }

    if (mode !== "transfer" && !form.warehouse_id) {
      setError(t.required);
      return;
    }

    if (mode === "opening" && !form.reference.trim()) {
      setError(t.required);
      return;
    }

    if (
      mode === "transfer" &&
      (!form.source_warehouse_id || !form.destination_warehouse_id)
    ) {
      setError(t.required);
      return;
    }

    if (
      mode === "transfer" &&
      form.source_warehouse_id === form.destination_warehouse_id
    ) {
      setError(t.different);
      return;
    }

    setSaving(true);

    try {
      const common = {
        item_id: form.item_id,
        quantity: Number(form.quantity),
        reference: form.reference.trim() || null,
        notes: form.notes.trim() || null,
      };

      if (mode === "issue") {
        await issueInventoryStock(company.id, {
          ...common,
          warehouse_id: form.warehouse_id,
        });

        setNotice(t.successIssue);
      } else if (mode === "transfer") {
        await transferInventoryStock(company.id, {
          ...common,
          source_warehouse_id: form.source_warehouse_id,
          destination_warehouse_id: form.destination_warehouse_id,
        });

        setNotice(t.successTransfer);
      } else {
        await createInventoryOpeningBalance(company.id, {
          ...common,
          warehouse_id: form.warehouse_id,
          reference: form.reference.trim(),
        });

        setNotice(t.successOpening);
      }

      setForm(initialForm);

      if (onSuccess) {
        await onSuccess();
      }
    } catch (err) {
      setError(err.message || "Operation failed");
    } finally {
      setSaving(false);
    }
  }

  const availableItems = items.filter(
    (item) => item.is_active !== false
  );

  return (
    <section
      className="nova-inventory"
      dir={rtl ? "rtl" : "ltr"}
    >
      <style>{operationStyles}</style>

      <div className="inv-panel">
        <div className="inv-head">
          <h2>{mode === "issue" ? t.issue : mode === "transfer" ? t.transfer : t.opening}</h2>
        </div>

        <div className="operation-switch">
          <button
            type="button"
            className={mode === "issue" ? "active" : ""}
            onClick={() => {
              setMode("issue");
              resetMessages();
            }}
          >
            <ArrowUpFromLine size={14} />
            {t.issue}
          </button>

          <button
            type="button"
            className={mode === "transfer" ? "active" : ""}
            onClick={() => {
              setMode("transfer");
              resetMessages();
            }}
          >
            <ArrowLeftRight size={14} />
            {t.transfer}
          </button>
          <button
            type="button"
            className={mode === "opening" ? "active" : ""}
            onClick={() => {
              setMode("opening");
              resetMessages();
            }}
          >
            <PackagePlus size={14} />
            {t.opening}
          </button>

          <button
            type="button"
            className={mode === "opening" ? "active" : ""}
            onClick={() => {
              setMode("opening");
              resetMessages();
            }}
          >
            <PackagePlus size={14} />
            {t.opening}
          </button>
        </div>

        {error && (
          <div className="inv-alert">
            <AlertCircle size={14} />
            {error}
          </div>
        )}

        {notice && (
          <div className="inv-alert inv-success">
            <CheckCircle2 size={14} />
            {notice}
          </div>
        )}

        {mode === "opening" && (
          <div className="inv-alert" style={{ background: "rgba(103,82,213,.10)", color: "inherit" }}>
            {t.openingHelp}
          </div>
        )}

        <form onSubmit={submit}>
          <div className="operation-form">
            {mode !== "transfer" ? (
              <div className="operation-field">
                <label>{t.warehouse}</label>
                <select
                  required
                  value={form.warehouse_id}
                  onChange={(e) =>
                    update("warehouse_id", e.target.value)
                  }
                >
                  <option value="">{t.select}</option>
                  {warehouses.map((warehouse) => (
                    <option
                      key={warehouse.id}
                      value={warehouse.id}
                    >
                      {warehouse.name}
                    </option>
                  ))}
                </select>
              </div>
            ) : (
              <>
                <div className="operation-field">
                  <label>{t.source}</label>
                  <select
                    required
                    value={form.source_warehouse_id}
                    onChange={(e) =>
                      update("source_warehouse_id", e.target.value)
                    }
                  >
                    <option value="">{t.select}</option>
                    {warehouses.map((warehouse) => (
                      <option
                        key={warehouse.id}
                        value={warehouse.id}
                      >
                        {warehouse.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="operation-field">
                  <label>{t.destination}</label>
                  <select
                    required
                    value={form.destination_warehouse_id}
                    onChange={(e) =>
                      update("destination_warehouse_id", e.target.value)
                    }
                  >
                    <option value="">{t.select}</option>
                    {warehouses.map((warehouse) => (
                      <option
                        key={warehouse.id}
                        value={warehouse.id}
                      >
                        {warehouse.name}
                      </option>
                    ))}
                  </select>
                </div>
              </>
            )}

            <div className="operation-field">
              <label>{t.item}</label>
              <select
                required
                value={form.item_id}
                onChange={(e) =>
                  update("item_id", e.target.value)
                }
              >
                <option value="">{t.select}</option>
                {availableItems.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.sku} — {item.name} ({item.unit})
                  </option>
                ))}
              </select>
            </div>

            <div className="operation-field">
              <label>{t.quantity}</label>
              <input
                required
                type="number"
                min="0.0001"
                step="0.0001"
                value={form.quantity}
                onChange={(e) =>
                  update("quantity", e.target.value)
                }
              />
            </div>

            <div className="operation-field">
              <label>{t.reference}</label>
              <input
                value={form.reference}
                onChange={(e) =>
                  update("reference", e.target.value)
                }
              />
            </div>

            <div className="operation-field full">
              <label>{t.notes}</label>
              <textarea
                value={form.notes}
                onChange={(e) =>
                  update("notes", e.target.value)
                }
              />
            </div>
          </div>

          <button
            className="operation-submit"
            disabled={
              saving ||
              warehouses.length === 0 ||
              availableItems.length === 0
            }
          >
            {saving
              ? t.saving
              : mode === "issue"
                ? t.submitIssue
                : t.submitTransfer}
          </button>
        </form>
      </div>
    </section>
  );
}
