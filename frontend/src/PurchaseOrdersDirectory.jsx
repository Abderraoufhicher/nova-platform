
import { useCallback, useEffect, useMemo, useState } from "react";
import { Plus, RefreshCw, FileText, X, Printer, Download } from "lucide-react";

import {
  getPurchaseOrders,
  issuePurchaseOrder,
} from "./services/awards";

import {
  getManualPurchaseOrders,
  issueManualPurchaseOrder,
} from "./services/manualPurchaseOrders";

import ManualPurchaseOrderForm from "./ManualPurchaseOrderForm";

const translations = {
  ar: {
    title: "أوامر الشراء",
    subtitle: "إدارة جميع أوامر الشراء اليدوية والمرتبطة بطلبات عروض الأسعار",
    create: "إنشاء أمر شراء جديد",
    refresh: "تحديث",
    loading: "جارٍ تحميل أوامر الشراء...",
    empty: "لا توجد أوامر شراء حتى الآن.",
    draft: "مسودة",
    issued: "صادر",
    all: "الكل",
    drafts: "المسودات",
    issuedOrders: "الأوامر الصادرة",
    number: "رقم الأمر",
    supplier: "المورد",
    date: "تاريخ الإنشاء",
    issuedAt: "تاريخ الإصدار",
    amount: "الإجمالي",
    currency: "العملة",
    description: "الوصف",
    specification: "المواصفات",
    quantity: "الكمية",
    unit: "الوحدة",
    unitPrice: "سعر الوحدة",
    lineTotal: "الإجمالي",
    payment: "شروط الدفع",
    delivery: "شروط التسليم",
    deliveryDays: "مدة التوريد",
    days: "يوم",
    location: "موقع التسليم",
    issue: "إصدار أمر الشراء",
    comment: "ملاحظة الإصدار",
    commentHint: "أدخل ملاحظة إصدار الأمر",
    cancel: "إلغاء",
    confirm: "هل تريد إصدار أمر الشراء؟ لن يبقى الأمر مسودة بعد الإصدار.",
    commentRequired: "يجب إدخال ملاحظة من 3 أحرف على الأقل.",
    success: "تم إصدار أمر الشراء بنجاح.",
    saving: "جارٍ إصدار الأمر...",
    error: "تعذر تنفيذ العملية.",
    noItems: "لا توجد أصناف.",
    noSupplier: "غير محدد",
    manual: "أمر شراء يدوي",
    rfq: "أمر شراء من RFQ",
    close: "إغلاق",
    print: "طباعة",
    downloadPdf: "تحميل PDF",
  },
  fr: {
    title: "Bons de commande",
    subtitle: "Gérer les bons de commande manuels et ceux issus des demandes de prix",
    create: "Créer un bon de commande",
    refresh: "Actualiser",
    loading: "Chargement des bons de commande...",
    empty: "Aucun bon de commande pour le moment.",
    draft: "Brouillon",
    issued: "Émis",
    all: "Tous",
    drafts: "Brouillons",
    issuedOrders: "Émis",
    number: "Numéro",
    supplier: "Fournisseur",
    date: "Date de création",
    issuedAt: "Date d'émission",
    amount: "Total",
    currency: "Devise",
    description: "Description",
    specification: "Spécifications",
    quantity: "Quantité",
    unit: "Unité",
    unitPrice: "Prix unitaire",
    lineTotal: "Total ligne",
    payment: "Conditions de paiement",
    delivery: "Conditions de livraison",
    deliveryDays: "Délai de livraison",
    days: "jours",
    location: "Lieu de livraison",
    issue: "Émettre le bon",
    comment: "Note d'émission",
    commentHint: "Saisissez une note d'émission",
    cancel: "Annuler",
    confirm: "Émettre ce bon de commande ?",
    commentRequired: "La note doit contenir au moins 3 caractères.",
    success: "Bon de commande émis avec succès.",
    saving: "Émission en cours...",
    error: "Impossible d'effectuer l'opération.",
    noItems: "Aucun article.",
    noSupplier: "Non spécifié",
    manual: "Bon manuel",
    rfq: "Bon issu d'une RFQ",
    close: "Fermer",
    print: "Imprimer",
    downloadPdf: "Télécharger PDF",
  },
  en: {
    title: "Purchase Orders",
    subtitle: "Manage manual purchase orders and orders created from RFQs",
    create: "Create purchase order",
    refresh: "Refresh",
    loading: "Loading purchase orders...",
    empty: "No purchase orders found.",
    draft: "Draft",
    issued: "Issued",
    all: "All",
    drafts: "Drafts",
    issuedOrders: "Issued",
    number: "PO Number",
    supplier: "Supplier",
    date: "Created",
    issuedAt: "Issued at",
    amount: "Total",
    currency: "Currency",
    description: "Description",
    specification: "Specification",
    quantity: "Quantity",
    unit: "Unit",
    unitPrice: "Unit price",
    lineTotal: "Line total",
    payment: "Payment terms",
    delivery: "Delivery terms",
    deliveryDays: "Delivery time",
    days: "days",
    location: "Delivery location",
    issue: "Issue purchase order",
    comment: "Issue note",
    commentHint: "Enter an issue note",
    cancel: "Cancel",
    confirm: "Issue this purchase order?",
    commentRequired: "Enter an issue note with at least 3 characters.",
    success: "Purchase order issued successfully.",
    saving: "Issuing...",
    error: "Could not complete the operation.",
    noItems: "No items.",
    noSupplier: "Not specified",
    manual: "Manual purchase order",
    rfq: "RFQ purchase order",
    close: "Close",
    print: "Print",
    downloadPdf: "Download PDF",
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

function safePrintText(value) {
  return String(value ?? "—").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[character]);
}

function printPurchaseOrder(order, company, language, saveAsPdf = false) {
  const isArabic = language === "ar";
  const isFrench = language === "fr";

  const labels = isArabic
    ? {
        title: "أمر شراء",
        number: "رقم الأمر",
        supplier: "المورد",
        date: "التاريخ",
        status: "الحالة",
        issued: "صادر",
        draft: "مسودة",
        description: "وصف الصنف",
        specification: "المواصفات",
        quantity: "الكمية",
        unit: "الوحدة",
        price: "سعر الوحدة",
        lineTotal: "إجمالي البند",
        total: "الإجمالي النهائي",
        payment: "شروط الدفع",
        delivery: "شروط التسليم",
        days: "مدة التوريد",
        location: "موقع التسليم",
        companySign: "اعتماد الشركة / التوقيع والختم",
        supplierSign: "توقيع المورد",
        manual: "أمر شراء يدوي",
        rfq: "أمر شراء من RFQ",
        print: "طباعة الأمر",
        savePdf: "حفظ كملف PDF",
      }
    : isFrench
      ? {
          title: "Bon de commande",
          number: "Numéro",
          supplier: "Fournisseur",
          date: "Date",
          status: "Statut",
          issued: "Émis",
          draft: "Brouillon",
          description: "Description",
          specification: "Spécifications",
          quantity: "Quantité",
          unit: "Unité",
          price: "Prix unitaire",
          lineTotal: "Total ligne",
          total: "Total final",
          payment: "Conditions de paiement",
          delivery: "Conditions de livraison",
          days: "Délai de livraison",
          location: "Lieu de livraison",
          companySign: "Approbation / signature et cachet",
          supplierSign: "Signature du fournisseur",
          manual: "Bon manuel",
          rfq: "Bon issu d'une RFQ",
          print: "Imprimer le bon",
          savePdf: "Enregistrer en PDF",
        }
      : {
          title: "Purchase Order",
          number: "PO Number",
          supplier: "Supplier",
          date: "Date",
          status: "Status",
          issued: "Issued",
          draft: "Draft",
          description: "Item description",
          specification: "Specification",
          quantity: "Quantity",
          unit: "Unit",
          price: "Unit price",
          lineTotal: "Line total",
          total: "Grand total",
          payment: "Payment terms",
          delivery: "Delivery terms",
          days: "Delivery lead time",
          location: "Delivery location",
          companySign: "Company approval / signature and stamp",
          supplierSign: "Supplier signature",
          manual: "Manual purchase order",
          rfq: "RFQ purchase order",
          print: "Print order",
          savePdf: "Save as PDF",
        };

  const popup = window.open("", "_blank", "width=1050,height=850");

  if (!popup) {
    window.alert(
      isArabic
        ? "يرجى السماح بالنوافذ المنبثقة لهذا الموقع ثم المحاولة مجدداً."
        : "Please allow pop-ups for this website and try again."
    );
    return;
  }

  const currency = order.currency || company?.currency || "";
  const rows = (order.items || [])
    .map(
      (item) => `
        <tr>
          <td>${safePrintText(item.item_description)}</td>
          <td>${safePrintText(item.specification || "—")}</td>
          <td>${safePrintText(item.quantity)}</td>
          <td>${safePrintText(item.unit)}</td>
          <td>${safePrintText(money(item.unit_price))} ${safePrintText(item.currency || currency)}</td>
          <td>${safePrintText(money(item.line_total))} ${safePrintText(item.currency || currency)}</td>
        </tr>
      `
    )
    .join("");

  const companyName = company?.legal_name || company?.name || "NOVA";

  const html = `<!doctype html>
<html lang="${language}" dir="${isArabic ? "rtl" : "ltr"}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>${safePrintText(labels.title)} - ${safePrintText(order.po_number)}</title>
  <style>
    @page { size: A4; margin: 16mm; }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      color: #172033;
      font-family: Arial, "Noto Sans Arabic", sans-serif;
      font-size: 12px;
      line-height: 1.65;
    }
    header {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 20px;
      border-bottom: 3px solid #6752d5;
      padding-bottom: 16px;
      margin-bottom: 20px;
    }
    h1 { margin: 0 0 5px; font-size: 25px; color: #292544; }
    .brand { font-size: 19px; font-weight: 800; color: #6752d5; }
    .meta {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 10px 18px;
      margin: 18px 0;
    }
    .meta div, .term {
      background: #f5f6fa;
      border-radius: 6px;
      padding: 9px;
    }
    .meta strong { display: block; color: #687386; font-size: 10px; }
    table { width: 100%; border-collapse: collapse; margin-top: 12px; }
    th, td {
      border: 1px solid #d9dce5;
      padding: 8px;
      text-align: start;
      vertical-align: top;
    }
    th { background: #292544; color: white; }
    tbody tr:nth-child(even) { background: #f7f8fb; }
    .total {
      margin-top: 15px;
      padding: 13px;
      border: 2px solid #6752d5;
      border-radius: 7px;
      text-align: end;
      font-size: 18px;
      font-weight: 800;
    }
    .terms {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 10px;
      margin-top: 18px;
    }
    .signs {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 35px;
      margin-top: 55px;
    }
    .sign {
      border-top: 1px solid #8790a0;
      text-align: center;
      padding-top: 8px;
      min-height: 55px;
    }
    .toolbar { text-align: center; margin-bottom: 18px; }
    .toolbar button {
      padding: 10px 18px;
      background: #6752d5;
      color: white;
      border: 0;
      border-radius: 6px;
      font-weight: bold;
      cursor: pointer;
    }
    @media print {
      .toolbar { display: none; }
      body { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
    }
  </style>
</head>
<body>
  <div class="toolbar">
    <button id="printButton">${safePrintText(saveAsPdf ? labels.savePdf : labels.print)}</button>
  </div>
  <header>
    <div>
      <div class="brand">${safePrintText(companyName)}</div>
      <div>${safePrintText(company?.country || "")}</div>
    </div>
    <div>
      <h1>${safePrintText(labels.title)}</h1>
      <div>${safePrintText(order.source === "manual" ? labels.manual : labels.rfq)}</div>
    </div>
  </header>
  <section class="meta">
    <div><strong>${safePrintText(labels.number)}</strong>${safePrintText(order.po_number)}</div>
    <div><strong>${safePrintText(labels.status)}</strong>${safePrintText(order.status === "issued" ? labels.issued : labels.draft)}</div>
    <div><strong>${safePrintText(labels.supplier)}</strong>${safePrintText(order.supplier_name_snapshot)}</div>
    <div><strong>${safePrintText(labels.date)}</strong>${safePrintText(dateText(order.created_at))}</div>
    ${order.issued_at
      ? `<div><strong>${safePrintText(labels.issued)}</strong>${safePrintText(dateText(order.issued_at))}</div>`
      : ""}
  </section>
  <table>
    <thead>
      <tr>
        <th>${safePrintText(labels.description)}</th>
        <th>${safePrintText(labels.specification)}</th>
        <th>${safePrintText(labels.quantity)}</th>
        <th>${safePrintText(labels.unit)}</th>
        <th>${safePrintText(labels.price)}</th>
        <th>${safePrintText(labels.lineTotal)}</th>
      </tr>
    </thead>
    <tbody>${rows}</tbody>
  </table>
  <div class="total">
    ${safePrintText(labels.total)}:
    ${safePrintText(money(order.total_amount))} ${safePrintText(currency)}
  </div>
  <section class="terms">
    ${order.payment_terms_snapshot
      ? `<div class="term"><strong>${safePrintText(labels.payment)}</strong><br>${safePrintText(order.payment_terms_snapshot)}</div>`
      : ""}
    ${order.delivery_terms_snapshot
      ? `<div class="term"><strong>${safePrintText(labels.delivery)}</strong><br>${safePrintText(order.delivery_terms_snapshot)}</div>`
      : ""}
    ${order.delivery_days_snapshot != null
      ? `<div class="term"><strong>${safePrintText(labels.days)}</strong><br>${safePrintText(order.delivery_days_snapshot)}</div>`
      : ""}
    ${order.delivery_location_snapshot
      ? `<div class="term"><strong>${safePrintText(labels.location)}</strong><br>${safePrintText(order.delivery_location_snapshot)}</div>`
      : ""}
  </section>
  <section class="signs">
    <div class="sign">${safePrintText(labels.companySign)}</div>
    <div class="sign">${safePrintText(labels.supplierSign)}</div>
  </section>
</body>
</html>`;

  popup.document.open();
  popup.document.write(html);
  popup.document.close();

  setTimeout(() => {
    if (popup.closed) return;

    const printButton = popup.document.getElementById("printButton");

    if (printButton) {
      printButton.addEventListener("click", () => {
        popup.focus();
        popup.print();
      });
    }

    if (saveAsPdf) {
      popup.focus();
      popup.print();
    }
  }, 500);
}

export default function PurchaseOrdersDirectory({
  company,
  language = "ar",
}) {
  const t = translations[language] || translations.ar;
  const rtl = language === "ar";

  const [legacyOrders, setLegacyOrders] = useState([]);
  const [manualOrders, setManualOrders] = useState([]);

  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);

  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [filter, setFilter] = useState("all");
  const [showForm, setShowForm] = useState(false);

  const [issueFormId, setIssueFormId] = useState("");
  const [issueFormSource, setIssueFormSource] = useState("");
  const [issueComment, setIssueComment] = useState("");

  const loadOrders = useCallback(async () => {
    if (!company?.id) {
      setLegacyOrders([]);
      setManualOrders([]);
      return;
    }

    setLoading(true);
    setError("");

    try {
      const results = await Promise.allSettled([
        getPurchaseOrders(company.id),
        getManualPurchaseOrders(company.id),
      ]);

      const legacyResult = results[0];
      const manualResult = results[1];

      if (legacyResult.status === "fulfilled") {
        setLegacyOrders(
          Array.isArray(legacyResult.value)
            ? legacyResult.value.map((order) => ({
                ...order,
                source: order.source || "rfq",
              }))
            : []
        );
      } else {
        setLegacyOrders([]);
      }

      if (manualResult.status === "fulfilled") {
        setManualOrders(
          Array.isArray(manualResult.value)
            ? manualResult.value.map((order) => ({
                ...order,
                source: "manual",
              }))
            : []
        );
      } else {
        setManualOrders([]);
      }

      if (
        legacyResult.status === "rejected" &&
        manualResult.status === "rejected"
      ) {
        throw legacyResult.reason;
      }

      if (
        legacyResult.status === "rejected" ||
        manualResult.status === "rejected"
      ) {
        setError(
          language === "ar"
            ? "تعذر تحميل أحد مصادر أوامر الشراء. تحقق من اتصال الخادم."
            : language === "fr"
              ? "Impossible de charger une source de bons de commande."
              : "One purchase order source could not be loaded."
        );
      }
    } catch (err) {
      setError(err.message || t.error);
    } finally {
      setLoading(false);
    }
  }, [company?.id, language, t.error]);

  useEffect(() => {
    loadOrders();
  }, [loadOrders]);

  const allOrders = useMemo(() => {
    return [...manualOrders, ...legacyOrders].sort((a, b) => {
      const first = new Date(a.created_at || 0).getTime();
      const second = new Date(b.created_at || 0).getTime();
      return second - first;
    });
  }, [manualOrders, legacyOrders]);

  const filteredOrders = allOrders.filter((order) => {
    if (filter === "draft") return order.status === "draft";
    if (filter === "issued") return order.status === "issued";
    return true;
  });

  async function handleIssue(order) {
    setError("");
    setNotice("");

    if (issueComment.trim().length < 3) {
      setError(t.commentRequired);
      return;
    }

    if (!window.confirm(t.confirm)) return;

    setSaving(true);

    try {
      if (order.source === "manual") {
        await issueManualPurchaseOrder(
          company.id,
          order.id,
          issueComment.trim()
        );
      } else {
        await issuePurchaseOrder(
          company.id,
          order.id,
          issueComment.trim()
        );
      }

      setIssueComment("");
      setIssueFormId("");
      setIssueFormSource("");

      await loadOrders();
      setNotice(t.success);
    } catch (err) {
      setError(err.message || t.error);
    } finally {
      setSaving(false);
    }
  }

  async function handleCreated() {
    setShowForm(false);
    setFilter("all");
    await loadOrders();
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
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 7px;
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

    .nova-po-directory-source {
      display: inline-block;
      margin-inline-start: 8px;
      padding: 4px 8px;
      border: 1px solid var(--border-color, rgba(130,130,150,.25));
      border-radius: 7px;
      font-size: 11px;
      opacity: .8;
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

    @media(max-width:600px) {
      .nova-po-directory-head {
        align-items: stretch;
      }

      .nova-po-directory-head > button {
        width: 100%;
      }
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

          <div className="nova-po-directory-actions">
            <button
              type="button"
              className="nova-po-directory-btn"
              onClick={loadOrders}
              disabled={loading || saving}
            >
              <RefreshCw size={15} />
              {t.refresh}
            </button>

            <button
              type="button"
              className="nova-po-directory-btn primary"
              onClick={() => {
                setShowForm((current) => !current);
                setError("");
                setNotice("");
              }}
            >
              {showForm ? <X size={15} /> : <Plus size={15} />}
              {showForm ? t.close : t.create}
            </button>
          </div>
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

        {showForm && (
          <ManualPurchaseOrderForm
            company={company}
            language={language}
            onCreated={handleCreated}
            onCancel={() => setShowForm(false)}
          />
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
            {t.all} ({allOrders.length})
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
            {t.drafts} ({allOrders.filter((order) => order.status === "draft").length})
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
            {t.issuedOrders} ({allOrders.filter((order) => order.status === "issued").length})
          </button>
        </div>

        {loading && <p>{t.loading}</p>}

        {!loading && filteredOrders.length === 0 && (
          <div className="nova-po-directory-empty">
            <FileText size={28} />
            <p>{t.empty}</p>
          </div>
        )}

        {!loading && filteredOrders.map((order) => (
          <article
            className="nova-po-directory-card"
            key={\`\${order.source}-\${order.id}\`}
          >
            <div className="nova-po-directory-head">
              <div>
                <strong>
                  {t.number}: {order.po_number || "—"}
                </strong>

                <span className="nova-po-directory-source">
                  {order.source === "manual" ? t.manual : t.rfq}
                </span>
              </div>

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

            <div className="nova-po-directory-actions">
              <button
                type="button"
                className="nova-po-directory-btn"
                onClick={() => printPurchaseOrder(order, company, language, false)}
              >
                <Printer size={15} />
                {t.print}
              </button>

              <button
                type="button"
                className="nova-po-directory-btn primary"
                onClick={() => printPurchaseOrder(order, company, language, true)}
              >
                <Download size={15} />
                {t.downloadPdf}
              </button>
            </div>

            {order.status === "draft" && (
              <div className="nova-po-directory-issue">
                {issueFormId !== order.id ||
                issueFormSource !== order.source ? (
                  <button
                    type="button"
                    className="nova-po-directory-btn primary"
                    onClick={() => {
                      setIssueFormId(order.id);
                      setIssueFormSource(order.source);
                      setIssueComment("");
                      setError("");
                      setNotice("");
                    }}
                  >
                    {t.issue}
                  </button>
                ) : (
                  <>
                    <label>{t.comment} *</label>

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
                          setIssueFormSource("");
                          setIssueComment("");
                        }}
                        disabled={saving}
                      >
                        {t.cancel}
                      </button>

                      <button
                        type="button"
                        className="nova-po-directory-btn primary"
                        onClick={() => handleIssue(order)}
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
