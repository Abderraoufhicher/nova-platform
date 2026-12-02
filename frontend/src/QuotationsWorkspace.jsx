
import { useEffect, useMemo, useState } from "react";
import {
  FileSpreadsheet,
  Plus,
  RefreshCw,
  Scale,
  CheckCircle2,
  AlertCircle,
  ChevronDown,
  ChevronUp,
} from "lucide-react";

import {
  getRFQQuotations,
  createRFQQuotation,
  compareRFQQuotations,
} from "./services/api";

const translations = {
  ar: {
    title: "عروض أسعار الموردين",
    subtitle: "تسجيل العروض المستلمة ومقارنتها",
    add: "تسجيل عرض سعر",
    refresh: "تحديث",
    compare: "مقارنة العروض",
    supplier: "المورد",
    selectSupplier: "اختر المورد",
    quotationNo: "رقم عرض المورد",
    deliveryDays: "مدة التوريد بالأيام",
    paymentTerms: "شروط الدفع",
    deliveryTerms: "شروط التسليم",
    validity: "صلاحية العرض حتى",
    tax: "الضريبة",
    discount: "الخصم",
    notes: "ملاحظات المورد",
    items: "الأصناف والأسعار",
    item: "الصنف",
    quantity: "الكمية",
    unit: "الوحدة",
    unitPrice: "سعر الوحدة",
    lineTotal: "الإجمالي",
    save: "حفظ العرض",
    cancel: "إلغاء",
    total: "الإجمالي النهائي",
    noQuotes: "لم يتم تسجيل عروض أسعار لهذا الطلب بعد.",
    noInvitations: "لا يوجد موردون مدعوون لهذا الطلب.",
    noItems: "لا توجد أصناف في طلب الأسعار.",
    loading: "جارٍ تحميل عروض الأسعار...",
    saving: "جارٍ الحفظ...",
    success: "تم حفظ عرض السعر بنجاح.",
    compareSuccess: "تمت مقارنة العروض بنجاح.",
    error: "تعذر تنفيذ العملية.",
    score: "النتيجة",
    rank: "الترتيب",
    recommendation: "التوصية الحسابية",
    recommendedNote: "هذه نتيجة مساعدة لاتخاذ القرار وليست اعتماداً نهائياً للمورد.",
    submitted: "مستلم",
    noCompare: "لا توجد عروض مسجلة قابلة للمقارنة.",
    comparisonNote: "الأوزان الحالية: السعر 50%، التوريد 25%، صلاحية العرض 15%، اكتمال الأصناف 10%. لا تدخل شروط الدفع والتسليم في التقييم الآلي الحالي.",
    currency: "العملة",
    received: "تاريخ الاستلام",
  },
  fr: {
    title: "Offres des fournisseurs",
    subtitle: "Saisir et comparer les offres reçues",
    add: "Saisir une offre",
    refresh: "Actualiser",
    compare: "Comparer les offres",
    supplier: "Fournisseur",
    selectSupplier: "Choisir un fournisseur",
    quotationNo: "N° de l'offre",
    deliveryDays: "Délai de livraison (jours)",
    paymentTerms: "Conditions de paiement",
    deliveryTerms: "Conditions de livraison",
    validity: "Validité jusqu'au",
    tax: "Taxe",
    discount: "Remise",
    notes: "Notes du fournisseur",
    items: "Articles et prix",
    item: "Article",
    quantity: "Quantité",
    unit: "Unité",
    unitPrice: "Prix unitaire",
    lineTotal: "Total",
    save: "Enregistrer l'offre",
    cancel: "Annuler",
    total: "Total final",
    noQuotes: "Aucune offre n'a encore été enregistrée.",
    noInvitations: "Aucun fournisseur invité.",
    noItems: "Aucun article dans cette demande.",
    loading: "Chargement des offres...",
    saving: "Enregistrement...",
    success: "Offre enregistrée avec succès.",
    compareSuccess: "Comparaison terminée.",
    error: "Impossible d'effectuer l'opération.",
    score: "Score",
    rank: "Classement",
    recommendation: "Recommandation calculée",
    recommendedNote: "Cette recommandation aide à la décision et ne constitue pas une attribution finale.",
    submitted: "Reçue",
    noCompare: "Aucune offre à comparer.",
    comparisonNote: "Pondération : prix 50 %, délai 25 %, validité 15 %, complétude 10 %. Les conditions commerciales ne sont pas incluses dans le score automatique actuel.",
    currency: "Devise",
    received: "Date de réception",
  },
  en: {
    title: "Supplier Quotations",
    subtitle: "Record received quotations and compare offers",
    add: "Record quotation",
    refresh: "Refresh",
    compare: "Compare quotations",
    supplier: "Supplier",
    selectSupplier: "Select supplier",
    quotationNo: "Supplier quotation number",
    deliveryDays: "Delivery time (days)",
    paymentTerms: "Payment terms",
    deliveryTerms: "Delivery terms",
    validity: "Valid until",
    tax: "Tax",
    discount: "Discount",
    notes: "Supplier notes",
    items: "Items and prices",
    item: "Item",
    quantity: "Quantity",
    unit: "Unit",
    unitPrice: "Unit price",
    lineTotal: "Line total",
    save: "Save quotation",
    cancel: "Cancel",
    total: "Final total",
    noQuotes: "No quotations have been recorded for this RFQ.",
    noInvitations: "No suppliers were invited to this RFQ.",
    noItems: "No items in this RFQ.",
    loading: "Loading quotations...",
    saving: "Saving...",
    success: "Quotation saved successfully.",
    compareSuccess: "Quotations compared successfully.",
    error: "The operation could not be completed.",
    score: "Score",
    rank: "Rank",
    recommendation: "Calculated recommendation",
    recommendedNote: "This is decision support, not a final supplier award.",
    submitted: "Received",
    noCompare: "No quotations are available for comparison.",
    comparisonNote: "Current weights: price 50%, delivery 25%, validity 15%, completeness 10%. Payment and delivery terms are not included in the current automatic score.",
    currency: "Currency",
    received: "Received",
  },
};

const numberValue = (value) => {
  const number = Number(value);
  return Number.isFinite(number) ? number : 0;
};

export default function QuotationsWorkspace({
  company,
  rfq,
  suppliers = [],
  language = "ar",
}) {
  const t = translations[language] || translations.ar;
  const rtl = language === "ar";

  const [quotations, setQuotations] = useState([]);
  const [comparison, setComparison] = useState(null);
  const [formOpen, setFormOpen] = useState(false);
  const [selectedInvitation, setSelectedInvitation] = useState("");
  const [saving, setSaving] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [form, setForm] = useState({
    quotation_number: "",
    delivery_days: "",
    payment_terms: "",
    delivery_terms: "",
    validity_until: "",
    tax_amount: "0",
    discount_amount: "0",
    supplier_notes: "",
    prices: {},
  });

  const supplierById = useMemo(
    () => new Map(suppliers.map((supplier) => [supplier.id, supplier])),
    [suppliers]
  );

  const invitations = rfq?.suppliers || [];
  const rfqItems = rfq?.items || [];

  const usedInvitationIds = new Set(
    quotations.map((quotation) => quotation.rfq_supplier_id)
  );

  const availableInvitations = invitations.filter(
    (invitation) => !usedInvitationIds.has(invitation.id)
  );

  async function loadQuotations() {
    if (!company?.id || !rfq?.id) return;

    setLoading(true);
    setError("");

    try {
      const result = await getRFQQuotations(company.id, rfq.id);
      setQuotations(Array.isArray(result) ? result : []);
      setComparison(null);
    } catch (err) {
      setError(err.message || t.error);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadQuotations();
  }, [company?.id, rfq?.id]);

  function updateField(field, value) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  function updatePrice(itemId, value) {
    setForm((current) => ({
      ...current,
      prices: {
        ...current.prices,
        [itemId]: value,
      },
    }));
  }

  function resetForm() {
    setForm({
      quotation_number: "",
      delivery_days: "",
      payment_terms: "",
      delivery_terms: "",
      validity_until: "",
      tax_amount: "0",
      discount_amount: "0",
      supplier_notes: "",
      prices: {},
    });
    setSelectedInvitation("");
    setFormOpen(false);
  }

  const calculatedSubtotal = rfqItems.reduce((sum, item) => {
    const unitPrice = numberValue(form.prices[item.id]);
    return sum + numberValue(item.quantity) * unitPrice;
  }, 0);

  const calculatedTotal =
    calculatedSubtotal +
    numberValue(form.tax_amount) -
    numberValue(form.discount_amount);

  async function submitQuotation(event) {
    event.preventDefault();
    setError("");
    setNotice("");

    if (!selectedInvitation) {
      setError(t.selectSupplier);
      return;
    }

    if (
      rfqItems.length === 0 ||
      rfqItems.some(
        (item) =>
          form.prices[item.id] === "" ||
          form.prices[item.id] === undefined ||
          !Number.isFinite(Number(form.prices[item.id])) ||
          Number(form.prices[item.id]) < 0
      )
    ) {
      setError(t.noItems);
      return;
    }

    if (numberValue(form.discount_amount) > calculatedSubtotal + numberValue(form.tax_amount)) {
      setError(t.error);
      return;
    }

    setSaving(true);

    try {
      const payload = {
        quotation_number: form.quotation_number.trim() || null,
        currency: rfq.currency,
        tax_amount: numberValue(form.tax_amount),
        discount_amount: numberValue(form.discount_amount),
        delivery_days:
          form.delivery_days === "" ? null : Number(form.delivery_days),
        payment_terms: form.payment_terms.trim() || null,
        delivery_terms: form.delivery_terms.trim() || null,
        validity_until: form.validity_until
          ? new Date(form.validity_until).toISOString()
          : null,
        supplier_notes: form.supplier_notes.trim() || null,
        items: rfqItems.map((item) => ({
          rfq_item_id: item.id,
          quoted_description: item.item_description,
          quoted_specification: item.specification || null,
          quantity: Number(item.quantity),
          unit: item.unit,
          unit_price: Number(form.prices[item.id]),
          lead_time_days: null,
          notes: null,
        })),
      };

      await createRFQQuotation(
        company.id,
        rfq.id,
        selectedInvitation,
        payload
      );

      resetForm();
      await loadQuotations();
      setNotice(t.success);
    } catch (err) {
      setError(err.message || t.error);
    } finally {
      setSaving(false);
    }
  }

  async function handleCompare() {
    setError("");
    setNotice("");
    setSaving(true);

    try {
      const result = await compareRFQQuotations(company.id, rfq.id);
      setComparison(result);
      setNotice(t.compareSuccess);
    } catch (err) {
      setError(err.message || t.error);
    } finally {
      setSaving(false);
    }
  }

  const styles = `
    .nova-quotes{margin:14px 0 22px;padding:16px;border:1px solid var(--border-color,rgba(130,130,150,.22));border-radius:14px;background:var(--card-bg,rgba(120,120,140,.035))}
    .nova-quotes-head,.nova-quotes-actions,.nova-quotes-row{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
    .nova-quotes h3{font-size:16px;margin:0 0 5px}
    .nova-quotes p{font-size:12px;line-height:1.7;opacity:.75}
    .nova-quotes-btn{border:1px solid var(--border-color,rgba(130,130,150,.3));border-radius:9px;padding:9px 12px;background:var(--input-bg,transparent);color:inherit;font:inherit;font-size:12px;font-weight:700;display:inline-flex;align-items:center;gap:7px;cursor:pointer}
    .nova-quotes-btn.primary{background:#6752d5;border-color:#6752d5;color:#fff}
    .nova-quotes-btn:disabled{opacity:.55;cursor:wait}
    .nova-quotes-form{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:11px;margin-top:15px}
    .nova-quotes-field{display:flex;flex-direction:column;gap:6px;min-width:0}
    .nova-quotes-field.full{grid-column:1/-1}
    .nova-quotes-field label{font-size:12px;font-weight:700}
    .nova-quotes-field input,.nova-quotes-field select,.nova-quotes-field textarea{box-sizing:border-box;width:100%;padding:10px;border:1px solid var(--border-color,rgba(130,130,150,.3));border-radius:9px;background:var(--input-bg,transparent);color:inherit;font:inherit;font-size:13px}
    .nova-quotes-field textarea{min-height:62px}
    .nova-quotes-table-wrap{overflow-x:auto;margin:12px 0}
    .nova-quotes-table{width:100%;border-collapse:collapse;min-width:570px;font-size:12px}
    .nova-quotes-table th,.nova-quotes-table td{padding:10px;border-bottom:1px solid var(--border-color,rgba(130,130,150,.2));text-align:start;vertical-align:middle}
    .nova-quotes-table th{opacity:.75}
    .nova-quotes-table input{width:115px;max-width:100%;box-sizing:border-box;padding:8px;border:1px solid var(--border-color,rgba(130,130,150,.3));border-radius:8px;background:var(--input-bg,transparent);color:inherit}
    .nova-quotes-card{border:1px solid var(--border-color,rgba(130,130,150,.2));border-radius:10px;padding:12px;margin:10px 0}
    .nova-quotes-tag{display:inline-block;padding:4px 8px;border-radius:20px;background:rgba(103,82,213,.13);color:#a99bf4;font-size:11px;font-weight:700}
    .nova-quotes-alert{padding:10px 12px;border-radius:9px;margin:10px 0;font-size:12px;display:flex;gap:8px;align-items:flex-start}
    .nova-quotes-alert.error{background:rgba(220,65,65,.1);color:#e36b6b}
    .nova-quotes-alert.success{background:rgba(35,165,110,.1);color:#31ae7b}
    .nova-quotes-result{border:1px solid var(--border-color,rgba(130,130,150,.2));border-radius:10px;padding:12px;margin:9px 0}
    .nova-quotes-result.best{border-color:#31ae7b}
    .nova-quotes-total{font-weight:800;font-size:16px}
    @media(max-width:650px){.nova-quotes-form{grid-template-columns:1fr}.nova-quotes-field.full{grid-column:auto}}
  `;

  return (
    <>
      <style>{styles}</style>

      <section className="nova-quotes" dir={rtl ? "rtl" : "ltr"}>
        <div className="nova-quotes-head">
          <div>
            <h3>
              <FileSpreadsheet size={17} style={{ verticalAlign: "middle" }} />{" "}
              {t.title}
            </h3>
            <p>{t.subtitle}</p>
          </div>

          <div className="nova-quotes-actions">
            <button
              type="button"
              className="nova-quotes-btn"
              onClick={loadQuotations}
              disabled={loading || saving}
            >
              <RefreshCw size={14} /> {t.refresh}
            </button>

            {rfq.status === "issued" && availableInvitations.length > 0 && (
              <button
                type="button"
                className="nova-quotes-btn primary"
                onClick={() => setFormOpen((value) => !value)}
              >
                <Plus size={14} /> {t.add}
              </button>
            )}
          </div>
        </div>

        {error && (
          <div className="nova-quotes-alert error">
            <AlertCircle size={15} /> {error}
          </div>
        )}

        {notice && (
          <div className="nova-quotes-alert success">
            <CheckCircle2 size={15} /> {notice}
          </div>
        )}

        {formOpen && (
          <form onSubmit={submitQuotation}>
            <div className="nova-quotes-form">
              <div className="nova-quotes-field full">
                <label>{t.supplier} *</label>
                <select
                  value={selectedInvitation}
                  onChange={(event) => setSelectedInvitation(event.target.value)}
                  required
                >
                  <option value="">{t.selectSupplier}</option>
                  {availableInvitations.map((invitation) => {
                    const supplier = supplierById.get(invitation.supplier_id);
                    return (
                      <option key={invitation.id} value={invitation.id}>
                        {supplier?.name || invitation.supplier_id}
                      </option>
                    );
                  })}
                </select>
              </div>

              <div className="nova-quotes-field">
                <label>{t.quotationNo}</label>
                <input
                  value={form.quotation_number}
                  onChange={(event) => updateField("quotation_number", event.target.value)}
                  maxLength={100}
                />
              </div>

              <div className="nova-quotes-field">
                <label>{t.deliveryDays}</label>
                <input
                  type="number"
                  min="0"
                  step="1"
                  value={form.delivery_days}
                  onChange={(event) => updateField("delivery_days", event.target.value)}
                />
              </div>

              <div className="nova-quotes-field">
                <label>{t.paymentTerms}</label>
                <textarea
                  value={form.payment_terms}
                  onChange={(event) => updateField("payment_terms", event.target.value)}
                />
              </div>

              <div className="nova-quotes-field">
                <label>{t.deliveryTerms}</label>
                <textarea
                  value={form.delivery_terms}
                  onChange={(event) => updateField("delivery_terms", event.target.value)}
                />
              </div>

              <div className="nova-quotes-field">
                <label>{t.validity}</label>
                <input
                  type="datetime-local"
                  value={form.validity_until}
                  onChange={(event) => updateField("validity_until", event.target.value)}
                />
              </div>

              <div className="nova-quotes-field">
                <label>{t.tax}</label>
                <input
                  type="number"
                  min="0"
                  step="0.0001"
                  value={form.tax_amount}
                  onChange={(event) => updateField("tax_amount", event.target.value)}
                />
              </div>

              <div className="nova-quotes-field">
                <label>{t.discount}</label>
                <input
                  type="number"
                  min="0"
                  step="0.0001"
                  value={form.discount_amount}
                  onChange={(event) => updateField("discount_amount", event.target.value)}
                />
              </div>

              <div className="nova-quotes-field full">
                <label>{t.notes}</label>
                <textarea
                  value={form.supplier_notes}
                  onChange={(event) => updateField("supplier_notes", event.target.value)}
                />
              </div>
            </div>

            <h4>{t.items}</h4>

            {rfqItems.length === 0 ? (
              <p>{t.noItems}</p>
            ) : (
              <div className="nova-quotes-table-wrap">
                <table className="nova-quotes-table">
                  <thead>
                    <tr>
                      <th>{t.item}</th>
                      <th>{t.quantity}</th>
                      <th>{t.unit}</th>
                      <th>{t.unitPrice} ({rfq.currency})</th>
                      <th>{t.lineTotal}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rfqItems.map((item) => (
                      <tr key={item.id}>
                        <td>
                          <strong>{item.item_description}</strong>
                          {item.specification && <p>{item.specification}</p>}
                        </td>
                        <td>{item.quantity}</td>
                        <td>{item.unit}</td>
                        <td>
                          <input
                            type="number"
                            min="0"
                            step="0.0001"
                            required
                            value={form.prices[item.id] ?? ""}
                            onChange={(event) => updatePrice(item.id, event.target.value)}
                          />
                        </td>
                        <td>
                          {(numberValue(item.quantity) * numberValue(form.prices[item.id])).toFixed(2)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            <div className="nova-quotes-row">
              <span>{t.currency}: {rfq.currency}</span>
              <strong className="nova-quotes-total">
                {t.total}: {calculatedTotal.toFixed(2)} {rfq.currency}
              </strong>
            </div>

            <div className="nova-quotes-actions" style={{ marginTop: 14 }}>
              <button
                type="button"
                className="nova-quotes-btn"
                onClick={resetForm}
              >
                {t.cancel}
              </button>
              <button
                type="submit"
                className="nova-quotes-btn primary"
                disabled={saving || rfqItems.length === 0}
              >
                <Plus size={14} /> {saving ? t.saving : t.save}
              </button>
            </div>
          </form>
        )}

        {loading && <p>{t.loading}</p>}

        {!loading && quotations.length === 0 && (
          <div className="nova-quotes-card">
            <p>{t.noQuotes}</p>
          </div>
        )}

        {quotations.map((quotation) => {
          const invitation = invitations.find(
            (item) => item.id === quotation.rfq_supplier_id
          );
          const supplier = invitation
            ? supplierById.get(invitation.supplier_id)
            : null;

          return (
            <article className="nova-quotes-card" key={quotation.id}>
              <div className="nova-quotes-row">
                <strong>{supplier?.name || t.supplier}</strong>
                <span className="nova-quotes-tag">{t.submitted}</span>
              </div>

              <div className="nova-quotes-row">
                <span>{quotation.quotation_number || "—"}</span>
                <strong className="nova-quotes-total">
                  {numberValue(quotation.total_amount).toFixed(2)} {quotation.currency}
                </strong>
              </div>

              <div className="nova-quotes-row">
                <span>{t.deliveryDays}: {quotation.delivery_days ?? "—"}</span>
                <span>
                  {t.received}:{" "}
                  {quotation.received_at
                    ? new Date(quotation.received_at).toLocaleDateString()
                    : "—"}
                </span>
              </div>

              <details>
                <summary style={{ cursor: "pointer", marginTop: 8 }}>
                  {t.items}
                </summary>
                {(quotation.items || []).map((item) => (
                  <div className="nova-quotes-row" key={item.id}>
                    <span>{item.quoted_description || item.rfq_item_id}</span>
                    <span>
                      {item.quantity} × {numberValue(item.unit_price).toFixed(2)} ={" "}
                      {numberValue(item.line_total).toFixed(2)} {item.currency}
                    </span>
                  </div>
                ))}
              </details>
            </article>
          );
        })}

        {quotations.length > 0 && (
          <>
            <p>{t.comparisonNote}</p>
            <button
              type="button"
              className="nova-quotes-btn primary"
              onClick={handleCompare}
              disabled={saving || quotations.length === 0}
            >
              <Scale size={14} /> {saving ? t.loading : t.compare}
            </button>
          </>
        )}

        {comparison && (
          <div style={{ marginTop: 16 }}>
            <h4>{t.recommendation}</h4>

            {comparison.recommendation && (
              <div className="nova-quotes-result best">
                <strong>{comparison.recommendation.supplier_name}</strong>
                <div>
                  {t.score}: {numberValue(comparison.recommendation.weighted_score).toFixed(2)} / 100
                </div>
                <p>{t.recommendedNote}</p>
              </div>
            )}

            {(comparison.results || []).map((result) => (
              <div
                className={
                  result.rank === 1
                    ? "nova-quotes-result best"
                    : "nova-quotes-result"
                }
                key={result.quotation_id}
              >
                <div className="nova-quotes-row">
                  <strong>
                    {t.rank} {result.rank}: {result.supplier_name}
                  </strong>
                  <span className="nova-quotes-tag">
                    {numberValue(result.weighted_score).toFixed(2)} / 100
                  </span>
                </div>
                <div className="nova-quotes-row">
                  <span>
                    {numberValue(result.total_amount).toFixed(2)} {result.currency}
                  </span>
                  <span>
                    {t.deliveryDays}: {result.delivery_days ?? "—"}
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}

        {rfq.status !== "issued" && quotations.length === 0 && (
          <p>{t.noInvitations}</p>
        )}
      </section>
    </>
  );
}
