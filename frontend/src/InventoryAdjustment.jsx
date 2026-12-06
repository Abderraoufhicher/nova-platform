
import { useEffect, useMemo, useState } from "react";
import {
  ClipboardCheck,
  AlertCircle,
  CheckCircle2,
} from "lucide-react";
import {
  createInventoryAdjustment,
  getInventoryBalances,
} from "./services/inventory";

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
    balanceLoading: "جارٍ تحميل الرصيد...",
    balanceError: "تعذر تحميل رصيد المستودع. يرجى إعادة اختيار المستودع.",
    trackedBlocked: "الجرد المباشر للأصناف المتتبعة بالدُفعات أو الأرقام التسلسلية غير متاح بعد. استخدم حركات التتبع حتى يكتمل مسار التسوية.",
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
    balanceLoading: "Chargement du stock...",
    balanceError: "Impossible de charger le stock. Veuillez sélectionner à nouveau l'entrepôt.",
    trackedBlocked: "Le comptage des articles suivis par lot ou numéro de série n'est pas encore disponible. Utilisez les mouvements de traçabilité jusqu'à l'activation du rapprochement.",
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
    balanceLoading: "Loading warehouse balance...",
    balanceError: "Unable to load the warehouse balance. Please select the warehouse again.",
    trackedBlocked: "Physical counts for lot- or serial-tracked items are not available yet. Use tracked stock movements until reconciliation is implemented.",
  },
};

const adjustmentStyles = `
.nova-inventory-adjustment .inv-head h2 {
  font-size:14px;
  font-weight:700;
}
.nova-inventory-adjustment .inv-head h2 svg {
  width:15px;
  height:15px;
}
.nova-inventory-adjustment .inv-form {
  display:grid;
  grid-template-columns:repeat(2,minmax(0,1fr));
  gap:10px;
}
.nova-inventory-adjustment .inv-field {
  display:flex;
  flex-direction:column;
  gap:5px;
  min-width:0;
}
.nova-inventory-adjustment .inv-field.full {
  grid-column:1/-1;
}
.nova-inventory-adjustment .inv-field label {
  font-size:11px;
  font-weight:700;
}
.nova-inventory-adjustment .inv-field input,
.nova-inventory-adjustment .inv-field select,
.nova-inventory-adjustment .inv-field textarea {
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
.nova-inventory-adjustment .inv-field textarea {
  min-height:65px;
  resize:vertical;
}
.nova-inventory-adjustment .inv-field input[readonly] {
  opacity:.8;
  cursor:default;
}
.nova-inventory-adjustment .inv-actions {
  margin-top:12px;
}
.nova-inventory-adjustment .inv-actions .inv-btn {
  min-height:32px;
  padding:6px 12px;
  font-size:11px;
}
.nova-inventory-adjustment .inv-balance-status {
  font-size:10px;
  opacity:.7;
  margin-top:3px;
}
@media(max-width:650px) {
  .nova-inventory-adjustment .inv-form {
    grid-template-columns:1fr;
  }
  .nova-inventory-adjustment .inv-form .inv-field.full {
    grid-column:auto;
  }
}
`;

export default function InventoryAdjustment({
  company,
  warehouses = [],
  bins = [],
  items = [],
  language = "ar",
  onSuccess,
}) {
  const t = copy[language] || copy.ar;
  const rtl = language === "ar";

  const [warehouseId, setWarehouseId] = useState("");
  const [binId, setBinId] = useState("");
  const [itemId, setItemId] = useState("");
  const [counted, setCounted] = useState("");
  const [reason, setReason] = useState("");
  const [reference, setReference] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [warehouseBalances, setWarehouseBalances] = useState([]);
  const [balanceLoading, setBalanceLoading] = useState(false);
  const [balanceError, setBalanceError] = useState("");

  useEffect(() => {
    let active = true;

    setWarehouseBalances([]);
    setBalanceError("");

    if (!warehouseId) {
      setBalanceLoading(false);
      return () => {
        active = false;
      };
    }

    async function loadWarehouseBalance() {
      setBalanceLoading(true);

      try {
        const result = await getInventoryBalances(
          company.id,
          warehouseId
        );

        if (active) {
          setWarehouseBalances(
            Array.isArray(result) ? result : []
          );
        }
      } catch {
        if (active) {
          setWarehouseBalances([]);
          setBalanceError(t.balanceError);
        }
      } finally {
        if (active) {
          setBalanceLoading(false);
        }
      }
    }

    loadWarehouseBalance();

    return () => {
      active = false;
    };
  }, [company.id, warehouseId, t.balanceError]);

  const selectedBalance = useMemo(
    () => {
      const selectedBin = binId || bins.find((bin) => bin.warehouse_id === warehouseId && bin.is_default)?.id;
      return warehouseBalances.find((row) =>
        String(row.warehouse_id) === String(warehouseId) &&
        String(row.item_id) === String(itemId) &&
        (!selectedBin || String(row.bin_id) === String(selectedBin))
      );
    },
    [warehouseBalances, warehouseId, itemId, binId, bins]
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

    if (selectedItem?.tracking_mode && selectedItem.tracking_mode !== "none") {
      setError(t.trackedBlocked);
      return;
    }

    if (balanceLoading || balanceError) {
      setError(balanceError || t.balanceLoading);
      return;
    }

    setSaving(true);

    try {
      await createInventoryAdjustment(company.id, {
        warehouse_id: warehouseId,
        bin_id: binId || null,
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

      const updatedBalances = await getInventoryBalances(
        company.id,
        warehouseId
      );

      setWarehouseBalances(
        Array.isArray(updatedBalances) ? updatedBalances : []
      );
    } catch (err) {
      setError(err.message || t.required);
    } finally {
      setSaving(false);
    }
  }

  return (
    <section
      className="inv-panel nova-inventory-adjustment"
      dir={rtl ? "rtl" : "ltr"}
    >
      <style>{adjustmentStyles}</style>

      <div className="inv-head">
        <h2>
          <ClipboardCheck
            size={15}
            style={{
              verticalAlign: "middle",
              marginInlineEnd: 7,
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

          <div className="inv-form">
            <div className="inv-field">
              <label>{t.warehouse}</label>
              <select
                required
                value={warehouseId}
                onChange={(e) => {
                  setWarehouseId(e.target.value);
                  setBinId("");
                  setItemId("");
                  setCounted("");
                  setError("");
                  setNotice("");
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
              <label>{language === "ar" ? "الموقع الداخلي" : language === "fr" ? "Emplacement" : "Bin / location"}</label>
              <select value={binId} onChange={(e) => { setBinId(e.target.value); setItemId(""); setCounted(""); }}>
                <option value="">{t.select}</option>
                {bins.filter((bin) => bin.warehouse_id === warehouseId).map((bin) => (
                  <option key={bin.id} value={bin.id}>{bin.bin_code} — {bin.name}{bin.is_default ? " ★" : ""}</option>
                ))}
              </select>
            </div>
            <div className="inv-field">
              <label>{t.item}</label>
              <select
                required
                value={itemId}
                onChange={(e) => {
                  setItemId(e.target.value);
                  setCounted("");
                  setError("");
                }}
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

            {selectedItem?.tracking_mode && selectedItem.tracking_mode !== "none" && (
              <div className="inv-alert" style={{ gridColumn: "1 / -1" }}>{t.trackedBlocked}</div>
            )}

            <div className="inv-field">
              <label>{t.system}</label>
              <input
                readOnly
                value={
                  balanceLoading
                    ? t.balanceLoading
                    : balanceError
                      ? t.balanceError
                      : selectedBalance
                        ? `${Number(selectedBalance.quantity).toLocaleString()} ${selectedItem?.unit || ""}`
                        : warehouseId && itemId
                          ? `0 ${selectedItem?.unit || ""}`
                          : ""
                }
              />
              {balanceLoading && (
                <span className="inv-balance-status">
                  {t.balanceLoading}
                </span>
              )}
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
              disabled={
                saving ||
                balanceLoading ||
                Boolean(balanceError) ||
                !warehouseId ||
                !itemId
              }
            >
              {saving ? t.saving : t.submit}
            </button>
          </div>
        </form>
      )}
    </section>
  );
}
