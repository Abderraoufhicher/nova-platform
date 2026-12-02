
import { useCallback, useEffect, useState } from "react";
import {
  getAwardDecisions,
  getPurchaseOrders,
  createPurchaseOrder,
  issuePurchaseOrder,
} from "./services/awards";

const translations = {
  ar: {
    title: "أوامر الشراء",
    subtitle: "إنشاء وإصدار أمر الشراء بناءً على قرار الترسية المعتمد",
    noApproval: "لا يوجد قرار ترسية معتمد لهذا الطلب حتى الآن.",
    create: "إنشاء أمر شراء",
    refresh: "تحديث",
    loading: "جارٍ تحميل أوامر الشراء...",
    saving: "جارٍ تنفيذ العملية...",
    draft: "مسودة",
    issued: "صادر",
    number: "رقم أمر الشراء",
    supplier: "المورد",
    amount: "الإجمالي",
    currency: "العملة",
    created: "تاريخ الإنشاء",
    issuedAt: "تاريخ الإصدار",
    payment: "شروط الدفع",
    delivery: "شروط التسليم",
    deliveryDays: "مدة التوريد",
    days: "يوم",
    location: "موقع التسليم",
    items: "الأصناف",
    description: "الوصف",
    specification: "المواصفات",
    quantity: "الكمية",
    unit: "الوحدة",
    unitPrice: "سعر الوحدة",
    lineTotal: "الإجمالي",
    issue: "إصدار أمر الشراء",
    issueComment: "تعليق الإصدار",
    issueHint: "أدخل سبب أو ملاحظة إصدار أمر الشراء.",
    cancel: "إلغاء",
    successCreate: "تم إنشاء أمر الشراء كمسودة.",
    successIssue: "تم إصدار أمر الشراء بنجاح.",
    error: "تعذر تنفيذ العملية.",
    commentRequired: "يرجى إدخال تعليق لا يقل عن 3 أحرف.",
    noItems: "لا توجد أصناف في أمر الشراء.",
    confirmCreate: "هل تريد إنشاء أمر الشراء من قرار الترسية المعتمد؟",
    confirmIssue: "هل تريد إصدار أمر الشراء؟ بعد الإصدار لن يكون مسودة.",
    noOrders: "لم يتم إنشاء أمر شراء لهذا القرار بعد.",
  },
  fr: {
    title: "Bons de commande",
    subtitle: "Créer et émettre un bon de commande à partir d'une attribution approuvée",
    noApproval: "Aucune décision d'attribution approuvée pour cette RFQ.",
    create: "Créer un bon de commande",
    refresh: "Actualiser",
    loading: "Chargement des bons de commande...",
    saving: "Traitement en cours...",
    draft: "Brouillon",
    issued: "Émis",
    number: "Numéro du bon",
    supplier: "Fournisseur",
    amount: "Total",
    currency: "Devise",
    created: "Date de création",
    issuedAt: "Date d'émission",
    payment: "Conditions de paiement",
    delivery: "Conditions de livraison",
    deliveryDays: "Délai de livraison",
    days: "jours",
    location: "Lieu de livraison",
    items: "Articles",
    description: "Description",
    specification: "Spécifications",
    quantity: "Quantité",
    unit: "Unité",
    unitPrice: "Prix unitaire",
    lineTotal: "Total",
    issue: "Émettre le bon",
    issueComment: "Commentaire d'émission",
    issueHint: "Saisissez une note justifiant l'émission.",
    cancel: "Annuler",
    successCreate: "Le bon de commande a été créé en brouillon.",
    successIssue: "Le bon de commande a été émis.",
    error: "Impossible d'effectuer l'opération.",
    commentRequired: "Le commentaire doit contenir au moins 3 caractères.",
    noItems: "Aucun article dans ce bon de commande.",
    confirmCreate: "Créer un bon de commande à partir de cette attribution approuvée ?",
    confirmIssue: "Émettre ce bon de commande ? Il ne sera plus en brouillon.",
    noOrders: "Aucun bon de commande n'a encore été créé pour cette décision.",
  },
  en: {
    title: "Purchase Orders",
    subtitle: "Create and issue a purchase order from an approved award",
    noApproval: "There is no approved award decision for this RFQ yet.",
    create: "Create purchase order",
    refresh: "Refresh",
    loading: "Loading purchase orders...",
    saving: "Processing...",
    draft: "Draft",
    issued: "Issued",
    number: "Purchase order number",
    supplier: "Supplier",
    amount: "Total",
    currency: "Currency",
    created: "Created",
    issuedAt: "Issued at",
    payment: "Payment terms",
    delivery: "Delivery terms",
    deliveryDays: "Delivery time",
    days: "days",
    location: "Delivery location",
    items: "Items",
    description: "Description",
    specification: "Specification",
    quantity: "Quantity",
    unit: "Unit",
    unitPrice: "Unit price",
    lineTotal: "Line total",
    issue: "Issue purchase order",
    issueComment: "Issue comment",
    issueHint: "Enter a reason or note for issuing this purchase order.",
    cancel: "Cancel",
    successCreate: "Purchase order created as a draft.",
    successIssue: "Purchase order issued successfully.",
    error: "The operation could not be completed.",
    commentRequired: "Enter a comment of at least 3 characters.",
    noItems: "There are no items in this purchase order.",
    confirmCreate: "Create a purchase order from the approved award decision?",
    confirmIssue: "Issue this purchase order? It will no longer be a draft.",
    noOrders: "No purchase order has been created for this award yet.",
  },
};

function money(value) {
  const amount = Number(value);
  return Number.isFinite(amount)
    ? amount.toLocaleString(undefined, {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
      })
    : "—";
}

function dateText(value) {
  if (!value) return "—";

  const date = new Date(value);

  return Number.isNaN(date.getTime())
    ? "—"
    : date.toLocaleString();
}

export default function PurchaseOrdersWorkspace({
  company,
  rfq,
  language = "ar",
}) {
  const t = translations[language] || translations.ar;
  const rtl = language === "ar";

  const [decisions, setDecisions] = useState([]);
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [issueFormId, setIssueFormId] = useState("");
  const [issueComment, setIssueComment] = useState("");

  const approvedDecision = decisions.find(
    (decision) => decision.status === "approved"
  );

  const currentOrder = approvedDecision
    ? orders.find(
        (order) =>
          order.award_decision_id === approvedDecision.id
      )
    : null;

  const loadData = useCallback(async () => {
    if (!company?.id || !rfq?.id) return;

    setLoading(true);
    setError("");

    try {
      const [decisionData, orderData] = await Promise.all([
        getAwardDecisions(company.id, rfq.id),
        getPurchaseOrders(company.id),
      ]);

      setDecisions(
        Array.isArray(decisionData) ? decisionData : []
      );

      setOrders(
        Array.isArray(orderData)
          ? orderData.filter(
              (order) => order.rfq_id === rfq.id
            )
          : []
      );
    } catch (err) {
      setError(err.message || t.error);
    } finally {
      setLoading(false);
    }
  }, [company?.id, rfq?.id, t.error]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  async function handleCreate() {
    if (!approvedDecision) {
      setError(t.noApproval);
      return;
    }

    if (!window.confirm(t.confirmCreate)) return;

    setSaving(true);
    setError("");
    setNotice("");

    try {
      await createPurchaseOrder(
        company.id,
        rfq.id,
        approvedDecision.id
      );

      await loadData();
      setNotice(t.successCreate);
    } catch (err) {
      setError(err.message || t.error);
    } finally {
      setSaving(false);
    }
  }

  async function handleIssue(orderId) {
    setError("");
    setNotice("");

    if (issueComment.trim().length < 3) {
      setError(t.commentRequired);
      return;
    }

    if (!window.confirm(t.confirmIssue)) return;

    setSaving(true);

    try {
      await issuePurchaseOrder(
        company.id,
        orderId,
        issueComment.trim()
      );

      setIssueComment("");
      setIssueFormId("");
      await loadData();

      setNotice(t.successIssue);
    } catch (err) {
      setError(err.message || t.error);
    } finally {
      setSaving(false);
    }
  }

  const styles = `
    .nova-po{
      margin:18px 0;
      padding:17px;
      border:1px solid var(--border-color,rgba(130,130,150,.22));
      border-radius:14px;
      background:var(--card-bg,rgba(120,120,140,.035))
    }

    .nova-po-head,
    .nova-po-row,
    .nova-po-actions{
      display:flex;
      justify-content:space-between;
      align-items:center;
      gap:10px;
      flex-wrap:wrap
    }

    .nova-po h3{
      margin:0 0 6px;
      font-size:16px
    }

    .nova-po p{
      font-size:12px;
      line-height:1.7;
      opacity:.78
    }

    .nova-po-card{
      margin:13px 0;
      padding:14px;
      border:1px solid var(--border-color,rgba(130,130,150,.22));
      border-radius:11px
    }

    .nova-po-meta{
      display:flex;
      gap:12px;
      flex-wrap:wrap;
      margin:11px 0;
      font-size:12px;
      opacity:.8
    }

    .nova-po-tag{
      padding:5px 9px;
      border-radius:20px;
      background:rgba(103,82,213,.13);
      font-size:11px;
      font-weight:700
    }

    .nova-po-btn{
      padding:9px 12px;
      border:1px solid var(--border-color,rgba(130,130,150,.3));
      border-radius:9px;
      background:var(--input-bg,transparent);
      color:inherit;
      font:inherit;
      font-size:12px;
      font-weight:700;
      cursor:pointer
    }

    .nova-po-btn.primary{
      background:#6752d5;
      color:#fff;
      border-color:#6752d5
    }

    .nova-po-btn:disabled{
      opacity:.5;
      cursor:wait
    }

    .nova-po-field{
      display:flex;
      flex-direction:column;
      gap:6px;
      margin:12px 0
    }

    .nova-po-field label{
      font-size:12px;
      font-weight:700
    }

    .nova-po-field textarea{
      box-sizing:border-box;
      width:100%;
      min-height:75px;
      padding:10px;
      border:1px solid var(--border-color,rgba(130,130,150,.3));
      border-radius:9px;
      background:var(--input-bg,transparent);
      color:inherit;
      font:inherit;
      font-size:13px
    }

    .nova-po-table-wrap{
      overflow-x:auto;
      margin:12px 0
    }

    .nova-po table{
      width:100%;
      min-width:560px;
      border-collapse:collapse;
      font-size:12px
    }

    .nova-po th,
    .nova-po td{
      padding:9px;
      border-bottom:1px solid var(--border-color,rgba(130,130,150,.2));
      text-align:start;
      vertical-align:top
    }

    .nova-po-alert{
      padding:10px 12px;
      border-radius:9px;
      margin:11px 0;
      font-size:12px
    }

    .nova-po-alert.error{
      background:rgba(220,65,65,.1);
      color:#dc6868
    }

    .nova-po-alert.success{
      background:rgba(35,165,110,.1);
      color:#31ae7b
    }

    .nova-po-total{
      font-size:17px;
      font-weight:800
    }
  `;

  return (
    <>
      <style>{styles}</style>

      <section className="nova-po" dir={rtl ? "rtl" : "ltr"}>
        <div className="nova-po-head">
          <div>
            <h3>{t.title}</h3>
            <p>{t.subtitle}</p>
          </div>

          <button
            type="button"
            className="nova-po-btn"
            onClick={loadData}
            disabled={loading || saving}
          >
            {t.refresh}
          </button>
        </div>

        {error && (
          <div className="nova-po-alert error">
            {error}
          </div>
        )}

        {notice && (
          <div className="nova-po-alert success">
            {notice}
          </div>
        )}

        {loading && <p>{t.loading}</p>}

        {!loading && !approvedDecision && (
          <p>{t.noApproval}</p>
        )}

        {!loading && approvedDecision && !currentOrder && (
          <div className="nova-po-card">
            <p>{t.noOrders}</p>

            <button
              type="button"
              className="nova-po-btn primary"
              onClick={handleCreate}
              disabled={saving}
            >
              {saving ? t.saving : t.create}
            </button>
          </div>
        )}

        {!loading && currentOrder && (
          <article className="nova-po-card">
            <div className="nova-po-head">
              <strong>{currentOrder.po_number}</strong>

              <span className="nova-po-tag">
                {currentOrder.status === "issued"
                  ? t.issued
                  : t.draft}
              </span>
            </div>

            <div className="nova-po-meta">
              <span>
                {t.supplier}: {currentOrder.supplier_name_snapshot}
              </span>

              <span>
                {t.created}: {dateText(currentOrder.created_at)}
              </span>

              {currentOrder.issued_at && (
                <span>
                  {t.issuedAt}: {dateText(currentOrder.issued_at)}
                </span>
              )}
            </div>

            <div className="nova-po-meta">
              <span>
                {t.payment}:{" "}
                {currentOrder.payment_terms_snapshot || "—"}
              </span>

              <span>
                {t.delivery}:{" "}
                {currentOrder.delivery_terms_snapshot || "—"}
              </span>

              <span>
                {t.deliveryDays}:{" "}
                {currentOrder.delivery_days_snapshot ?? "—"}{" "}
                {t.days}
              </span>
            </div>

            {currentOrder.delivery_location_snapshot && (
              <p>
                {t.location}: {currentOrder.delivery_location_snapshot}
              </p>
            )}

            <div className="nova-po-table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>{t.description}</th>
                    <th>{t.specification}</th>
                    <th>{t.quantity}</th>
                    <th>{t.unit}</th>
                    <th>{t.unitPrice}</th>
                    <th>{t.lineTotal}</th>
                  </tr>
                </thead>

                <tbody>
                  {(currentOrder.items || []).map((item) => (
                    <tr key={item.id}>
                      <td>{item.item_description}</td>
                      <td>{item.specification || "—"}</td>
                      <td>{item.quantity}</td>
                      <td>{item.unit}</td>
                      <td>
                        {money(item.unit_price)} {item.currency}
                      </td>
                      <td>
                        {money(item.line_total)} {item.currency}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>

              {(currentOrder.items || []).length === 0 && (
                <p>{t.noItems}</p>
              )}
            </div>

            <div className="nova-po-row">
              <span>{t.amount}</span>

              <strong className="nova-po-total">
                {money(currentOrder.total_amount)}{" "}
                {currentOrder.currency}
              </strong>
            </div>

            {currentOrder.status === "draft" && (
              <div className="nova-po-card">
                {issueFormId !== currentOrder.id ? (
                  <button
                    type="button"
                    className="nova-po-btn primary"
                    onClick={() => setIssueFormId(currentOrder.id)}
                  >
                    {t.issue}
                  </button>
                ) : (
                  <>
                    <div className="nova-po-field">
                      <label>{t.issueComment} *</label>

                      <textarea
                        value={issueComment}
                        onChange={(event) =>
                          setIssueComment(event.target.value)
                        }
                        placeholder={t.issueHint}
                        minLength={3}
                        maxLength={2000}
                      />
                    </div>

                    <div className="nova-po-actions">
                      <button
                        type="button"
                        className="nova-po-btn"
                        onClick={() => {
                          setIssueFormId("");
                          setIssueComment("");
                        }}
                      >
                        {t.cancel}
                      </button>

                      <button
                        type="button"
                        className="nova-po-btn primary"
                        onClick={() => handleIssue(currentOrder.id)}
                        disabled={saving}
                      >
                        {saving ? t.saving : t.issue}
                      </button>
                    </div>
                  </>
                )}
              </div>
            )}
          </article>
        )}
      </section>
    </>
  );
}
