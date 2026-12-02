
import { useCallback, useEffect, useState } from "react";
import {
  getPurchaseOrders,
  issuePurchaseOrder,
} from "./services/awards";

const translations = {
  ar: {
    title: "أوامر الشراء",
    subtitle: "عرض ومتابعة جميع أوامر الشراء الخاصة بالشركة",
    refresh: "تحديث",
    loading: "جارٍ تحميل أوامر الشراء...",
    empty: "لا توجد أوامر شراء لهذه الشركة حتى الآن.",
    error: "تعذر تحميل أوامر الشراء.",
    draft: "مسودة",
    issued: "صادر",
    number: "رقم الأمر",
    supplier: "المورد",
    date: "تاريخ الإنشاء",
    issuedAt: "تاريخ الإصدار",
    amount: "الإجمالي",
    payment: "شروط الدفع",
    delivery: "شروط التسليم",
    deliveryDays: "مدة التوريد",
    days: "يوم",
    location: "موقع التسليم",
    description: "الوصف",
    specification: "المواصفات",
    quantity: "الكمية",
    unit: "الوحدة",
    unitPrice: "سعر الوحدة",
    lineTotal: "إجمالي السطر",
    issue: "إصدار أمر الشراء",
    comment: "ملاحظة الإصدار",
    commentHint: "اكتب سبب أو ملاحظة إصدار الأمر",
    cancel: "إلغاء",
    confirm: "هل تريد إصدار أمر الشراء؟ بعد الإصدار لن يبقى مسودة.",
    commentRequired: "يجب إدخال ملاحظة من 3 أحرف على الأقل.",
    success: "تم إصدار أمر الشراء بنجاح.",
    saving: "جارٍ الإصدار...",
    noItems: "لا توجد أصناف.",
    all: "الكل",
    drafts: "المسودات",
    issuedOrders: "الأوامر الصادرة",
    noSupplier: "غير محدد",
  },
  fr: {
    title: "Bons de commande",
    subtitle: "Consulter et suivre tous les bons de commande",
    refresh: "Actualiser",
    loading: "Chargement des bons de commande...",
    empty: "Aucun bon de commande pour cette entreprise.",
    error: "Impossible de charger les bons de commande.",
    draft: "Brouillon",
    issued: "Émis",
    number: "Numéro",
    supplier: "Fournisseur",
    date: "Date de création",
    issuedAt: "Date d'émission",
    amount: "Total",
    payment: "Conditions de paiement",
    delivery: "Conditions de livraison",
    deliveryDays: "Délai de livraison",
    days: "jours",
    location: "Lieu de livraison",
    description: "Description",
    specification: "Spécifications",
    quantity: "Quantité",
    unit: "Unité",
    unitPrice: "Prix unitaire",
    lineTotal: "Total ligne",
    issue: "Émettre le bon",
    comment: "Note d'émission",
    commentHint: "Saisissez une note d'émission",
    cancel: "Annuler",
    confirm: "Émettre ce bon de commande ? Il ne sera plus en brouillon.",
    commentRequired: "La note doit contenir au moins 3 caractères.",
    success: "Bon de commande émis avec succès.",
    saving: "Émission en cours...",
    noItems: "Aucun article.",
    all: "Tous",
    drafts: "Brouillons",
    issuedOrders: "Émis",
    noSupplier: "Non spécifié",
  },
  en: {
    title: "Purchase Orders",
    subtitle: "View and track all company purchase orders",
    refresh: "Refresh",
    loading: "Loading purchase orders...",
    empty: "No purchase orders found for this company.",
    error: "Could not load purchase orders.",
    draft: "Draft",
    issued: "Issued",
    number: "PO Number",
    supplier: "Supplier",
    date: "Created",
    issuedAt: "Issued at",
    amount: "Total",
    payment: "Payment terms",
    delivery: "Delivery terms",
    deliveryDays: "Delivery time",
    days: "days",
    location: "Delivery location",
    description: "Description",
    specification: "Specification",
    quantity: "Quantity",
    unit: "Unit",
    unitPrice: "Unit price",
    lineTotal: "Line total",
    issue: "Issue purchase order",
    comment: "Issue note",
    commentHint: "Enter a reason or note for issuing this order",
    cancel: "Cancel",
    confirm: "Issue this purchase order? It will no longer be a draft.",
    commentRequired: "Enter an issue note with at least 3 characters.",
    success: "Purchase order issued successfully.",
    saving: "Issuing...",
    noItems: "No items.",
    all: "All",
    drafts: "Drafts",
    issuedOrders: "Issued",
    noSupplier: "Not specified",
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

export default function PurchaseOrdersDirectory({
  company,
  language = "ar",
}) {
  const t = translations[language] || translations.ar;
  const rtl = language === "ar";

  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [filter, setFilter] = useState("all");
  const [issueFormId, setIssueFormId] = useState("");
  const [issueComment, setIssueComment] = useState("");

  const loadOrders = useCallback(async () => {
    if (!company?.id) {
      setOrders([]);
      return;
    }

    setLoading(true);
    setError("");

    try {
      const result = await getPurchaseOrders(company.id);
      setOrders(Array.isArray(result) ? result : []);
    } catch (err) {
      setError(err.message || t.error);
    } finally {
      setLoading(false);
    }
  }, [company?.id, t.error]);

  useEffect(() => {
    loadOrders();
  }, [loadOrders]);

  const filteredOrders = orders.filter((order) => {
    if (filter === "draft") return order.status === "draft";
    if (filter === "issued") return order.status === "issued";
    return true;
  });

  async function handleIssue(orderId) {
    setError("");
    setNotice("");

    if (issueComment.trim().length < 3) {
      setError(t.commentRequired);
      return;
    }

    if (!window.confirm(t.confirm)) return;

    setSaving(true);

    try {
      await issuePurchaseOrder(
        company.id,
        orderId,
        issueComment.trim()
      );

      setIssueComment("");
      setIssueFormId("");
      await loadOrders();
      setNotice(t.success);
    } catch (err) {
      setError(err.message || t.error);
    } finally {
      setSaving(false);
    }
  }

  const styles = `
    .nova-po-directory {
      margin: 20px 0;
      color: var(--text-primary, inherit);
    }

    .nova-po-directory-head,
    .nova-po-directory-actions,
    .nova-po-directory-meta {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      flex-wrap: wrap;
    }

    .nova-po-directory-head {
      margin-bottom: 18px;
    }

    .nova-po-directory h2 {
      margin: 0 0 7px;
      font-size: 22px;
    }

    .nova-po-directory p {
      line-height: 1.7;
    }

    .nova-po-directory button {
      font: inherit;
      cursor: pointer;
    }

    .nova-po-directory-btn {
      border: 1px solid var(--border-color, rgba(130,130,150,.3));
      background: var(--card-bg, rgba(120,120,140,.06));
      color: inherit;
      border-radius: 10px;
      padding: 9px 13px;
      font-size: 13px;
      font-weight: 700;
    }

    .nova-po-directory-btn.primary,
    .nova-po-directory-btn.active {
      background: #6752d5;
      color: #fff;
      border-color: #6752d5;
    }

    .nova-po-directory-btn:disabled {
      opacity: .55;
      cursor: wait;
    }

    .nova-po-directory-filters {
      display: flex;
      flex-wrap: wrap;
      gap: 9px;
      margin: 16px 0;
    }

    .nova-po-directory-card {
      padding: 17px;
      margin: 13px 0;
      border: 1px solid var(--border-color, rgba(130,130,150,.22));
      border-radius: 15px;
      background: var(--card-bg, rgba(120,120,140,.04));
    }

    .nova-po-directory-meta {
      justify-content: flex-start;
      margin: 12px 0;
      font-size: 13px;
      opacity: .82;
    }

    .nova-po-directory-tag {
      display: inline-block;
      padding: 5px 10px;
      border-radius: 20px;
      background: rgba(103,82,213,.13);
      font-size: 12px;
      font-weight: 750;
    }

    .nova-po-directory-table-wrap {
      overflow-x: auto;
      margin-top: 15px;
    }

    .nova-po-directory table {
      width: 100%;
      border-collapse: collapse;
      min-width: 650px;
      font-size: 13px;
    }

    .nova-po-directory th,
    .nova-po-directory td {
      padding: 10px;
      border-bottom: 1px solid var(--border-color, rgba(130,130,150,.2));
      text-align: start;
      vertical-align: top;
    }

    .nova-po-directory-total {
      margin-top: 15px;
      font-size: 18px;
      font-weight: 800;
    }

    .nova-po-directory textarea {
      display: block;
      width: 100%;
      min-height: 80px;
      margin: 9px 0;
      padding: 11px;
      box-sizing: border-box;
      border: 1px solid var(--border-color, rgba(130,130,150,.3));
      border-radius: 10px;
      background: var(--input-bg, transparent);
      color: inherit;
      font: inherit;
    }

    .nova-po-directory-alert {
      padding: 12px 14px;
      margin: 12px 0;
      border-radius: 10px;
      font-size: 13px;
    }

    .nova-po-directory-alert.error {
      background: rgba(220,65,65,.1);
      color: #dc6868;
    }

    .nova-po-directory-alert.success {
      background: rgba(35,165,110,.1);
      color: #31ae7b;
    }

    .nova-po-directory-empty {
      padding: 25px;
      text-align: center;
      border: 1px dashed var(--border-color, rgba(130,130,150,.3));
      border-radius: 14px;
    }

    .nova-po-directory-issue {
      margin-top: 16px;
      padding: 14px;
      border: 1px dashed var(--border-color, rgba(130,130,150,.3));
      border-radius: 12px;
    }
  `;

  return (
    <>
      <style>{styles}</style>

      <section
        className="nova-po-directory"
        dir={rtl ? "rtl" : "ltr"}
      >
        <div className="nova-po-directory-head">
          <div>
            <h2>{t.title}</h2>
            <p>{t.subtitle}</p>
          </div>

          <button
            type="button"
            className="nova-po-directory-btn"
            onClick={loadOrders}
            disabled={loading || saving}
          >
            {t.refresh}
          </button>
        </div>

        {error && (
          <div className="nova-po-directory-alert error">
            {error}
          </div>
        )}

        {notice && (
          <div className="nova-po-directory-alert success">
            {notice}
          </div>
        )}

        <div className="nova-po-directory-filters">
          <button
            type="button"
            className={
              filter === "all"
                ? "nova-po-directory-btn active"
                : "nova-po-directory-btn"
            }
            onClick={() => setFilter("all")}
          >
            {t.all} ({orders.length})
          </button>

          <button
            type="button"
            className={
              filter === "draft"
                ? "nova-po-directory-btn active"
                : "nova-po-directory-btn"
            }
            onClick={() => setFilter("draft")}
          >
            {t.drafts} ({orders.filter((order) => order.status === "draft").length})
          </button>

          <button
            type="button"
            className={
              filter === "issued"
                ? "nova-po-directory-btn active"
                : "nova-po-directory-btn"
            }
            onClick={() => setFilter("issued")}
          >
            {t.issuedOrders} ({orders.filter((order) => order.status === "issued").length})
          </button>
        </div>

        {loading && <p>{t.loading}</p>}

        {!loading && filteredOrders.length === 0 && (
          <div className="nova-po-directory-empty">
            {t.empty}
          </div>
        )}

        {!loading && filteredOrders.map((order) => (
          <article
            className="nova-po-directory-card"
            key={order.id}
          >
            <div className="nova-po-directory-head">
              <strong>
                {t.number}: {order.po_number || "—"}
              </strong>

              <span className="nova-po-directory-tag">
                {order.status === "issued" ? t.issued : t.draft}
              </span>
            </div>

            <div className="nova-po-directory-meta">
              <span>
                <strong>{t.supplier}:</strong>{" "}
                {order.supplier_name_snapshot || t.noSupplier}
              </span>

              <span>
                <strong>{t.date}:</strong>{" "}
                {dateText(order.created_at)}
              </span>

              {order.issued_at && (
                <span>
                  <strong>{t.issuedAt}:</strong>{" "}
                  {dateText(order.issued_at)}
                </span>
              )}
            </div>

            <div className="nova-po-directory-meta">
              {order.payment_terms_snapshot && (
                <span>
                  <strong>{t.payment}:</strong>{" "}
                  {order.payment_terms_snapshot}
                </span>
              )}

              {order.delivery_terms_snapshot && (
                <span>
                  <strong>{t.delivery}:</strong>{" "}
                  {order.delivery_terms_snapshot}
                </span>
              )}

              {order.delivery_days_snapshot != null && (
                <span>
                  <strong>{t.deliveryDays}:</strong>{" "}
                  {order.delivery_days_snapshot} {t.days}
                </span>
              )}

              {order.delivery_location_snapshot && (
                <span>
                  <strong>{t.location}:</strong>{" "}
                  {order.delivery_location_snapshot}
                </span>
              )}
            </div>

            <div className="nova-po-directory-table-wrap">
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
                  {(order.items || []).map((item) => (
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

              {(order.items || []).length === 0 && (
                <p>{t.noItems}</p>
              )}
            </div>

            <div className="nova-po-directory-total">
              {t.amount}: {money(order.total_amount)} {order.currency}
            </div>

            {order.status === "draft" && (
              <div className="nova-po-directory-issue">
                {issueFormId !== order.id ? (
                  <button
                    type="button"
                    className="nova-po-directory-btn primary"
                    onClick={() => {
                      setIssueFormId(order.id);
                      setIssueComment("");
                      setError("");
                      setNotice("");
                    }}
                  >
                    {t.issue}
                  </button>
                ) : (
                  <>
                    <label>{t.comment}</label>

                    <textarea
                      value={issueComment}
                      onChange={(event) =>
                        setIssueComment(event.target.value)
                      }
                      placeholder={t.commentHint}
                      minLength={3}
                      maxLength={2000}
                    />

                    <div className="nova-po-directory-actions">
                      <button
                        type="button"
                        className="nova-po-directory-btn"
                        onClick={() => {
                          setIssueFormId("");
                          setIssueComment("");
                        }}
                        disabled={saving}
                      >
                        {t.cancel}
                      </button>

                      <button
                        type="button"
                        className="nova-po-directory-btn primary"
                        onClick={() => handleIssue(order.id)}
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
        ))}
      </section>
    </>
  );
}
