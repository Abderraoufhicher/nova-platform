import { useMemo, useState } from "react";
import { ClipboardCheck, AlertCircle, CheckCircle2 } from "lucide-react";
import { createInventoryAdjustment } from "./services/inventory";

const copy = {
  ar: {
    title: "الجرد الفعلي وتسوية المخزون",
    warehouse: "المستودع",
    item: "الصنف",
    select: "اختر",
    system: "الرصيد في النظام",
    counted: "الكمية الفعلية بعد الجرد",
    reason: "سبب التسوية",
    reference: "المرجع (اختياري)",
    submit: "اعتماد نتيجة الجرد",
    saving: "جارٍ تسجيل التسوية...",
    required: "يرجى إكمال الحقول المطلوبة.",
    success: "تم تسجيل نتيجة الجرد وتحديث رصيد المخزون.",
    noData: "أنشئ مستودعاً وصنفاً أولاً.",
  },
  fr: {
    title: "Inventaire physique et ajustement",
    warehouse: "Entrepôt",
    item: "Article",
    select: "Sélectionner",
    system: "Stock dans le système",
    counted: "Quantité physique comptée",
    reason: "Motif de l'ajustement",
    reference: "Référence (facultatif)",
    submit: "Valider le comptage",
    saving: "Enregistrement...",
    required: "Veuillez remplir les champs obligatoires.",
    success: "Comptage enregistré et stock mis à jour.",
    noData: "Créez d'abord un entrepôt et un article.",
  },
  en: {
    title: "Physical stock count and adjustment",
    warehouse: "Warehouse",
    item: "Item",
    select: "Select",
    system: "System balance",
    counted: "Physical counted quantity",
    reason: "Adjustment reason",
    reference: "Reference (optional)",
    submit: "Post stock count",
    saving: "Posting adjustment...",
    required: "Please complete the required fields.",
    success: "Physical count posted and stock balance updated.",
    noData: "Create a warehouse and an item first.",
  },
};

export default function InventoryAdjustment({
  company,
  warehouses = [],
  items = [],
  balances = [],
  language = "ar",
  onSuccess,
}) {
  const t = copy[language] || copy.ar;
  const rtl = language === "ar";

  const [warehouseId, setWarehouseId] = useState("");
  const [itemId, setItemId] = useState("");
  const [counted, setCounted] = useState("");
  const [reason, setReason] = useState("");
  const [reference, setReference] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const selectedBalance = useMemo(
    () =>
      balances.find(
        (row) =>
          String(row.warehouse_id) === String(warehouseId) &&
          String(row.item_id) === String(itemId)
      ),
    [balances, warehouseId, itemId]
  );

  const selectedItem = items.find(
    (item) => String(item.id) === String(itemId)
  );

  async function submit(event) {
    event.preventDefault();
    setError("");
    setNotice("");

    if (
      !warehouseId ||
      !itemId ||
      counted === "" ||
      !Number.isFinite(Number(counted)) ||
      Number(counted) < 0 ||
      reason.trim().length < 3
    ) {
      setError(t.required);
      return;
    }

    setSaving(true);

    try {
      await createInventoryAdjustment(company.id, {
        warehouse_id: warehouseId,
        item_id: itemId,
        counted_quantity: Number(counted),
        reason: reason.trim(),
        reference: reference.trim() || null,
      });

      setNotice(t.success);
      setCounted("");
      setReason("");
      setReference("");

      if (onSuccess) {
        await onSuccess();
      }
    } catch (err) {
      setError(err.message || t.required);
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="inv-panel" dir={rtl ? "rtl" : "ltr"}>
      <div className="inv-head">
        <h2>
          <ClipboardCheck
            size={19}
            style={{
              verticalAlign: "middle",
              marginInlineEnd: 8,
            }}
          />
          {t.title}
        </h2>
      </div>

      {warehouses.length === 0 || items.length === 0 ? (
        <div className="inv-empty">{t.noData}</div>
      ) : (
        <form onSubmit={submit}>
          {error && (
            <div className="inv-alert">
              <AlertCircle size={16} /> {error}
            </div>
          )}

          {notice && (
            <div className="inv-alert inv-success">
              <CheckCircle2 size={16} /> {notice}
            </div>
          )}

          <div className="inv-form">
            <div className="inv-field">
              <label>{t.warehouse}</label>
              <select
                required
                value={warehouseId}
                onChange={(e) => {
                  setWarehouseId(e.target.value);
                  setItemId("");
                }}
              >
                <option value="">{t.select}</option>
                {warehouses.map((w) => (
                  <option key={w.id} value={w.id}>
                    {w.name}
                  </option>
                ))}
              </select>
            </div>

            <div className="inv-field">
              <label>{t.item}</label>
              <select
                required
                value={itemId}
                onChange={(e) => setItemId(e.target.value)}
              >
                <option value="">{t.select}</option>
                {items
                  .filter((item) => item.is_active !== false)
                  .map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.sku} — {item.name} ({item.unit})
                    </option>
                  ))}
              </select>
            </div>

            <div className="inv-field">
              <label>{t.system}</label>
              <input
                readOnly
                value={
                  selectedBalance
                    ? `${Number(selectedBalance.quantity).toLocaleString()} ${selectedItem?.unit || ""}`
                    : `0 ${selectedItem?.unit || ""}`
                }
              />
            </div>

            <div className="inv-field">
              <label>{t.counted}</label>
              <input
                required
                type="number"
                min="0"
                step="0.0001"
                value={counted}
                onChange={(e) => setCounted(e.target.value)}
              />
            </div>

            <div className="inv-field">
              <label>{t.reference}</label>
              <input
                maxLength={120}
                value={reference}
                onChange={(e) => setReference(e.target.value)}
              />
            </div>

            <div className="inv-field full">
              <label>{t.reason}</label>
              <textarea
                required
                minLength={3}
                maxLength={1000}
                value={reason}
                onChange={(e) => setReason(e.target.value)}
              />
            </div>
          </div>

          <div className="inv-actions">
            <button
              className="inv-btn inv-primary"
              disabled={saving || !warehouseId || !itemId}
            >
              {saving ? t.saving : t.submit}
            </button>
          </div>
        </form>
      )}
    </section>
  );
}
