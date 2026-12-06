import { NOVA_COMMON_TRANSLATIONS, NOVA_MODULE_TITLES } from "./i18n/common.js";
import React, { useCallback, useEffect, useState } from "react";
import { FileUp, RefreshCw, Check, X, Download, AlertTriangle } from "lucide-react";
import { getToken, getSuppliers, getAccountsInvoices, uploadAccountsInvoice, reviewAccountsInvoice, getAccountsInvoiceFile, getInvoiceInstallments, scheduleInvoiceInstallments, recordInvoiceInstallmentPayment, getLedgerAccounts, getLedgerPeriods, getAccountsInvoiceLines, prepareAccountsInvoiceLedgerPosting, prepareAccountsInstallmentLedgerPayment } from "./services/api";
import { getPurchaseOrders } from "./services/awards";
import { getManualPurchaseOrders } from "./services/manualPurchaseOrders";
import DocumentActionBar from "./DocumentActionBar";

const copy = {
  ar: { title:"الحسابات والفواتير", subtitle:"رفع فواتير الموردين وربطها بأوامر الشراء ومراجعتها", upload:"رفع فاتورة", invoiceNo:"رقم الفاتورة", supplier:"المورد", supplierSearch:"ابحث عن المورد بالاسم...", noSuppliers:"لا توجد نتائج مطابقة", po:"أمر الشراء", poSearch:"ابحث برقم أمر الشراء...", noPOs:"لا توجد أوامر شراء مطابقة", poType:"نوع الأمر", manual:"يدوي", award:"ناتج عن RFQ", currency:"العملة", subtotal:"قبل الضريبة", tax:"الضريبة", total:"الإجمالي", file:"ملف PDF أو صورة", submit:"حفظ وإرسال للمراجعة", refresh:"تحديث", loading:"جارٍ التحميل...", empty:"لا توجد فواتير بعد", status:"الحالة", pending:"بانتظار المراجعة", approved:"معتمدة", rejected:"مرفوضة", match:"المطابقة", matched:"مطابقة", exception:"تحتاج مراجعة", approve:"اعتماد", reject:"رفض", download:"فتح الملف", note:"ملاحظة المراجعة", error:"تعذر تنفيذ العملية", success:"تم رفع الفاتورة", required:"يرجى استكمال جميع البيانات واختيار الملف", clerk:"يمكن لموظف الحسابات رفع الفواتير، ويقتصر الاعتماد على مدير الحسابات.", awaiting_receipt:"بانتظار سند الاستلام", po_only:"مطابقة أمر شراء فقط - تتطلب ملاحظة المدير", invoiceLines:"بنود الفاتورة ومطابقتها مع أمر الشراء", description:"وصف البند", qty:"الكمية المفوترة", unitPrice:"سعر الوحدة الصافي", lineTax:"ضريبة البند", removeLine:"حذف البند", schedule:"جدولة الدفعات", dueDate:"تاريخ الاستحقاق", amount:"المبلغ", addInstallment:"إضافة دفعة", saveSchedule:"حفظ الجدول", installments:"الدفعات", planned:"مجدولة", paid:"مدفوعة", paymentReference:"مرجع التحويل الخارجي", recordPayment:"تسجيل السداد", scheduleSaved:"تم حفظ جدول الدفعات", ledgerPost:"إنشاء قيد في دفتر الأستاذ", ledgerPeriod:"الفترة المالية", payableAccount:"حساب الدائنين", taxAccount:"حساب ضريبة المدخلات", costAccount:"حساب التكلفة أو المخزون", exchangeRate:"سعر الصرف (عملة الشركة لكل وحدة)", preparePosting:"إنشاء مسودة القيد", postingPrepared:"تم إنشاء مسودة القيد. راجعها ورحّلها من دفتر الأستاذ.", paymentLedgerPost:"إعداد قيد سداد", paymentCashAccount:"حساب النقدية أو البنك", paymentJournalPrepared:"تم إنشاء مسودة قيد السداد. راجعها ورحّلها من دفتر الأستاذ.", grniInfo:"إذا كان بند الفاتورة قد استُلم إلى المخزون، فسيقوم NOVA بتسوية GRNI تلقائياً وتسجيل فرق السعر في حساب فروقات أسعار الشراء. الحساب المختار أدناه يُستخدم للبنود غير المخزنية." },
  fr: { title:"Comptabilité et factures", subtitle:"Téléverser les factures fournisseurs, les lier aux bons et les contrôler", upload:"Téléverser une facture", invoiceNo:"N° de facture", supplier:"Fournisseur", supplierSearch:"Rechercher un fournisseur par nom...", noSuppliers:"Aucun fournisseur correspondant", po:"Bon de commande", poSearch:"Rechercher par numéro de bon...", noPOs:"Aucun bon de commande correspondant", poType:"Type de bon", manual:"Manuel", award:"Issu d'une RFQ", currency:"Devise", subtotal:"Sous-total", tax:"Taxe", total:"Total", file:"PDF ou image", submit:"Envoyer pour vérification", refresh:"Actualiser", loading:"Chargement...", empty:"Aucune facture", status:"Statut", pending:"À vérifier", approved:"Approuvée", rejected:"Rejetée", match:"Rapprochement", matched:"Conforme", exception:"À contrôler", approve:"Approuver", reject:"Rejeter", download:"Ouvrir le fichier", note:"Note de vérification", error:"Opération impossible", success:"Facture téléversée", required:"Veuillez remplir les champs et choisir un fichier", clerk:"Le comptable peut déposer les factures ; seul le responsable comptable peut les approuver.", awaiting_receipt:"En attente du bon de réception", po_only:"Bon uniquement - note du responsable requise", invoiceLines:"Lignes de facture à rapprocher du bon", description:"Désignation", qty:"Quantité facturée", unitPrice:"Prix unitaire net", lineTax:"Taxe de ligne", removeLine:"Supprimer", schedule:"Planifier les échéances", dueDate:"Date d’échéance", amount:"Montant", addInstallment:"Ajouter une échéance", saveSchedule:"Enregistrer l’échéancier", installments:"Échéances", planned:"Planifiée", paid:"Payée", paymentReference:"Référence de paiement externe", recordPayment:"Enregistrer le paiement", scheduleSaved:"Échéancier enregistré", ledgerPost:"Créer une écriture au grand livre", ledgerPeriod:"Période fiscale", payableAccount:"Compte fournisseurs", taxAccount:"Compte de taxe déductible", costAccount:"Compte de coût ou stock", exchangeRate:"Taux (devise société par unité de devise de transaction)", preparePosting:"Créer le brouillon", postingPrepared:"Brouillon créé. Vérifiez-le et comptabilisez-le depuis le grand livre.", paymentLedgerPost:"Préparer l’écriture de paiement", paymentCashAccount:"Compte de caisse ou banque", paymentJournalPrepared:"Brouillon de paiement créé. Vérifiez-le et comptabilisez-le depuis le grand livre.", grniInfo:"Pour les lignes déjà reçues en stock, NOVA solde automatiquement le GRNI et comptabilise l’écart de prix. Le compte choisi ci-dessous ne s’applique qu’aux lignes hors stock." },
  en: { title:"Accounts & Invoices", subtitle:"Upload supplier invoices, link them to purchase orders and review them", upload:"Upload invoice", invoiceNo:"Invoice number", supplier:"Supplier", supplierSearch:"Search suppliers by name...", noSuppliers:"No matching suppliers", po:"Purchase order", poSearch:"Search by purchase order number...", noPOs:"No matching purchase orders", poType:"PO type", manual:"Manual", award:"From RFQ", currency:"Currency", subtotal:"Subtotal", tax:"Tax", total:"Total", file:"PDF or image", submit:"Save for review", refresh:"Refresh", loading:"Loading...", empty:"No invoices yet", status:"Status", pending:"Pending review", approved:"Approved", rejected:"Rejected", match:"Matching", matched:"Matched", exception:"Needs review", approve:"Approve", reject:"Reject", download:"Open file", note:"Review note", error:"Could not complete the operation", success:"Invoice uploaded", required:"Complete all fields and select a file", clerk:"Accounts clerks can upload invoices; only accounts managers can approve them.", awaiting_receipt:"Awaiting goods receipt", po_only:"PO-only match - manager note required", invoiceLines:"Invoice lines matched to purchase order", description:"PO line", qty:"Invoiced quantity", unitPrice:"Net unit price", lineTax:"Line tax", removeLine:"Remove line", schedule:"Schedule installments", dueDate:"Due date", amount:"Amount", addInstallment:"Add installment", saveSchedule:"Save schedule", installments:"Installments", planned:"Planned", paid:"Paid", paymentReference:"External payment reference", recordPayment:"Record payment", scheduleSaved:"Payment schedule saved", ledgerPost:"Create ledger journal", ledgerPeriod:"Fiscal period", payableAccount:"Accounts payable account", taxAccount:"Input tax account", costAccount:"Cost or inventory account", exchangeRate:"Exchange rate (base currency per 1 transaction-currency unit)", preparePosting:"Create journal draft", postingPrepared:"Journal draft created. Review and post it from General Ledger.", paymentLedgerPost:"Prepare payment journal", paymentCashAccount:"Cash or bank account", paymentJournalPrepared:"Payment journal draft created. Review and post it from General Ledger.", grniInfo:"For invoice lines already received into inventory, NOVA automatically clears GRNI and records any purchase-price variance. The selected cost account below is used only for non-inventory lines." },
};

export default function AccountsWorkspace({ company, language = "ar", userRole = "viewer" }) {
  const t = { ...copy.en, ...(NOVA_COMMON_TRANSLATIONS[language] || {}), ...(copy[language] || {}) };
  const canPostLedger = ["company_admin", "accounts_manager"].includes(userRole);
  const [invoices, setInvoices] = useState([]);
  const [suppliers, setSuppliers] = useState([]);
  const [supplierSearch, setSupplierSearch] = useState("");
  const [poSearch, setPoSearch] = useState("");
  const [showSupplierOptions, setShowSupplierOptions] = useState(false);
  const [showPOOptions, setShowPOOptions] = useState(false);
  const [orders, setOrders] = useState([]);
  const [manualOrders, setManualOrders] = useState([]);
  const [form, setForm] = useState({ invoice_number:"", supplier_id:"", purchase_order_id:"", currency:company?.currency || "AED", subtotal:"", tax_amount:"0", total_amount:"", invoice_date:"" });
  const [file, setFile] = useState(null);
  const [invoiceLines, setInvoiceLines] = useState([]);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [activeInvoiceId, setActiveInvoiceId] = useState("");
  const [selectedInvoiceId, setSelectedInvoiceId] = useState("");
  const [installments, setInstallments] = useState([]);
  const [draftInstallments, setDraftInstallments] = useState([{ amount:"", due_date:"" }]);
  const [paymentReferences, setPaymentReferences] = useState({});
  const [ledgerAccounts, setLedgerAccounts] = useState([]);
  const [ledgerPeriods, setLedgerPeriods] = useState([]);
  const [ledgerInvoiceId, setLedgerInvoiceId] = useState("");
  const [ledgerPosting, setLedgerPosting] = useState({ period_id:"", payable_account_id:"", tax_account_id:"", exchange_rate:"1", allocations:[] });
  const [paymentLedgerContext, setPaymentLedgerContext] = useState(null);
  const [paymentLedgerForm, setPaymentLedgerForm] = useState({ period_id:"", payable_account_id:"", cash_account_id:"", exchange_rate:"1" });

  const load = useCallback(async () => {
    if (!company?.id) return;
    setLoading(true); setError("");
    try {
      const [inv, sup, awardPO, manualPO, ledgerAccountsResult, ledgerPeriodsResult] = await Promise.all([
        getAccountsInvoices(company.id), getSuppliers(company.id),
        getPurchaseOrders(company.id), getManualPurchaseOrders(company.id),
        getLedgerAccounts(company.id), getLedgerPeriods(company.id),
      ]);
      setInvoices(Array.isArray(inv) ? inv : []);
      setSuppliers(Array.isArray(sup) ? sup : []);
      setOrders(Array.isArray(awardPO) ? awardPO.map(order => ({ ...order, source: "award" })) : []);
      setManualOrders(Array.isArray(manualPO) ? manualPO.map(order => ({ ...order, source: "manual" })) : []);
      setLedgerAccounts(Array.isArray(ledgerAccountsResult) ? ledgerAccountsResult : []);
      setLedgerPeriods(Array.isArray(ledgerPeriodsResult) ? ledgerPeriodsResult : []);
    } catch (e) { setError(e.message || t.error); }
    finally { setLoading(false); }
  }, [company?.id, t.error]);

  useEffect(() => { load(); }, [load]);
  useEffect(() => { setForm(v => ({...v, currency: company?.currency || "AED"})); }, [company?.id, company?.currency]);

  const normalizeSearch = value => String(value ?? "").normalize("NFD").replace(/[\\u0300-\\u036f]/g, "").toLocaleLowerCase().trim();
  const normalizedSupplierSearch = normalizeSearch(supplierSearch);
  const filteredSuppliers = suppliers.filter(s => {
    const haystack = normalizeSearch([s.name, s.supplier_code, s.email, s.phone].filter(Boolean).join(" "));
    return !normalizedSupplierSearch || haystack.includes(normalizedSupplierSearch);
  });
  const normalizedPOSearch = normalizeSearch(poSearch);
  const allOrdersForType = [...manualOrders, ...orders];
  const issuedOrders = allOrdersForType.filter(o => normalizeSearch(o.status) === "issued");
  const availableOrders = issuedOrders.filter(o =>
    (!form.supplier_id || String(o.supplier_id) === String(form.supplier_id)) &&
    (!normalizedPOSearch || normalizeSearch([o.po_number, o.supplier_name_snapshot, o.supplier_name, o.project_name].filter(Boolean).join(" ")).includes(normalizedPOSearch))
  );
  const selectedPO = allOrdersForType.find(o => String(o.id) === String(form.purchase_order_id));
  const update = (key, value) => setForm(v => ({...v, [key]:value}));

  function calculateInvoiceLines(lines) {
    const subtotal = lines.reduce((sum, line) => sum + (Number(line.quantity || 0) * Number(line.unit_price || 0)), 0);
    const tax = lines.reduce((sum, line) => sum + Number(line.tax_amount || 0), 0);
    setForm(v => ({
      ...v,
      subtotal: subtotal.toFixed(4),
      tax_amount: tax.toFixed(4),
      total_amount: (subtotal + tax).toFixed(4),
    }));
  }

  function selectPurchaseOrder(order) {
    const source = order.source;
    const poSubtotal = Number(order.subtotal || 0);
    const poDiscount = Number(order.discount_amount || 0);
    const netPoSubtotal = poSubtotal - poDiscount;
    const discountFactor = poSubtotal > 0 && netPoSubtotal > 0 ? netPoSubtotal / poSubtotal : 1;
    const taxRate = netPoSubtotal > 0 ? Number(order.tax_amount || 0) / netPoSubtotal : 0;
    const mapped = (Array.isArray(order.items) ? order.items : []).map(item => {
      const quantity = Number(item.quantity ?? 0);
      const netUnitPrice = Number(item.unit_price ?? 0) * discountFactor;
      return {
        purchase_order_item_id: source === "award" ? item.id : null,
        manual_purchase_order_item_id: source === "manual" ? item.id : null,
        description: item.item_description || item.description || item.name || "",
        quantity: String(item.quantity ?? ""),
        unit: item.unit || "",
        unit_price: netUnitPrice.toFixed(4),
        tax_amount: (quantity * netUnitPrice * taxRate).toFixed(4),
      };
    });
    setInvoiceLines(mapped);
    calculateInvoiceLines(mapped);
    setForm(v => ({...v, purchase_order_id:String(order.id), currency:order.currency || v.currency}));
    setPoSearch(order.po_number || "");
    setShowPOOptions(false);
  }

  function updateInvoiceLine(index, key, value) {
    const poSubtotal = Number(selectedPO?.subtotal || 0);
    const netPoSubtotal = poSubtotal - Number(selectedPO?.discount_amount || 0);
    const taxRate = netPoSubtotal > 0 ? Number(selectedPO?.tax_amount || 0) / netPoSubtotal : 0;
    const next = invoiceLines.map((line, i) => {
      if (i !== index) return line;
      const updated = {...line, [key]:value};
      if (key === "quantity" || key === "unit_price") {
        updated.tax_amount = (
          Number(updated.quantity || 0) * Number(updated.unit_price || 0) * taxRate
        ).toFixed(4);
      }
      return updated;
    });
    setInvoiceLines(next);
    calculateInvoiceLines(next);
  }

  function removeInvoiceLine(index) {
    const next = invoiceLines.filter((_, i) => i !== index);
    setInvoiceLines(next);
    calculateInvoiceLines(next);
  }

  async function submit(event) {
    event.preventDefault(); setError(""); setNotice("");
    if (!form.invoice_number || !form.supplier_id || !form.purchase_order_id || !form.subtotal || !form.total_amount || !file || !invoiceLines.length) {
      setError(t.required); return;
    }
    setBusy(true);
    try {
      if (!selectedPO) { setError(t.required); return; }
      await uploadAccountsInvoice(company.id, {
        ...form,
        purchase_order_type:selectedPO.source,
        file,
        lines_json: JSON.stringify(invoiceLines.map(({description, ...line}) => line)),
      });
      setForm(v => ({...v, invoice_number:"", purchase_order_id:"", subtotal:"", tax_amount:"0", total_amount:""}));
      setInvoiceLines([]);
      setFile(null); event.target.reset(); setNotice(t.success); await load();
    } catch(e) { setError(e.message || t.error); }
    finally { setBusy(false); }
  }

  async function review(invoice, decision) {
    setBusy(true); setError("");
    try { await reviewAccountsInvoice(company.id, invoice.id, decision, note); setNote(""); await load(); }
    catch(e) { setError(e.message || t.error); }
    finally { setBusy(false); }
  }

  async function toggleInstallments(invoice) {
    setError(""); setActiveInvoiceId(invoice.id);
    try {
      const rows = await getInvoiceInstallments(company.id, invoice.id);
      setInstallments(rows || []);
      setDraftInstallments([{ amount:String(invoice.total_amount), due_date:"" }]);
    } catch(e) { setError(e.message || t.error); }
  }

  async function saveSchedule(invoice) {
    setBusy(true); setError(""); setNotice("");
    try {
      const rows = await scheduleInvoiceInstallments(company.id, invoice.id, draftInstallments.map(x=>({amount:x.amount,due_date:x.due_date})));
      setInstallments(rows || []); setNotice(t.scheduleSaved); await load();
    } catch(e) { setError(e.message || t.error); }
    finally { setBusy(false); }
  }

  async function recordPayment(invoice, installment) {
    const reference = paymentReferences[installment.id]?.trim();
    if (!reference) { setError(t.paymentReference); return; }
    setBusy(true); setError("");
    try {
      await recordInvoiceInstallmentPayment(company.id, invoice.id, installment.id, reference);
      setPaymentReferences(v=>({...v,[installment.id]:""}));
      const rows = await getInvoiceInstallments(company.id, invoice.id);
      setInstallments(rows || []);
    } catch(e) { setError(e.message || t.error); }
    finally { setBusy(false); }
  }

  async function startLedgerPosting(invoice) {
    setError(""); setNotice(""); setBusy(true);
    try {
      const invoiceLines = await getAccountsInvoiceLines(company.id, invoice.id);
      const invoiceDate = String(invoice.invoice_date || new Date().toISOString()).slice(0, 10);
      const period = ledgerPeriods.find(p => p.status === "open" && p.start_date <= invoiceDate && p.end_date >= invoiceDate);
      const payable = ledgerAccounts.find(a => a.system_key === "accounts_payable");
      const tax = ledgerAccounts.find(a => a.system_key === "vat_input");
      const positiveLines = (invoiceLines || []).filter(line => Number(line.line_subtotal || 0) > 0);
      const inventoryAccount = ledgerAccounts.find(a => a.system_key === "inventory" && a.is_active);
      const allocations = positiveLines.length
        ? positiveLines.map(line => ({ invoice_line_id: line.id, account_id: inventoryAccount?.id || "", amount: String(line.line_subtotal), description: line.description }))
        : [{ invoice_line_id: null, account_id: "", amount: String(invoice.subtotal), description: invoice.invoice_number }];
      setLedgerPosting({
        period_id: period?.id || "",
        payable_account_id: payable?.id || "",
        tax_account_id: Number(invoice.tax_amount || 0) > 0 ? (tax?.id || "") : "",
        exchange_rate: "1",
        allocations,
      });
      setLedgerInvoiceId(invoice.id);
    } catch(e) { setError(e.message || t.error); }
    finally { setBusy(false); }
  }

  function updateLedgerPosting(key, value) {
    setLedgerPosting(current => ({ ...current, [key]: value }));
  }

  function updateLedgerAllocation(index, key, value) {
    setLedgerPosting(current => ({
      ...current,
      allocations: current.allocations.map((item, i) => i === index ? { ...item, [key]: value } : item),
    }));
  }

  async function startPaymentLedger(invoice, installment) {
    setError(""); setNotice("");
    const paidDate = String(installment.paid_at || new Date().toISOString()).slice(0, 10);
    const period = ledgerPeriods.find(p => p.status === "open" && p.start_date <= paidDate && p.end_date >= paidDate);
    const payable = ledgerAccounts.find(a => a.system_key === "accounts_payable");
    const cash = ledgerAccounts.find(a => a.system_key === "bank") || ledgerAccounts.find(a => a.system_key === "cash");
    setPaymentLedgerContext({ invoice, installment });
    setPaymentLedgerForm({
      period_id: period?.id || "",
      payable_account_id: payable?.id || "",
      cash_account_id: cash?.id || "",
      exchange_rate: "1",
    });
  }

  async function submitPaymentLedger(event) {
    event.preventDefault();
    if (!paymentLedgerContext || busy) return;
    const { invoice, installment } = paymentLedgerContext;
    setBusy(true); setError(""); setNotice("");
    try {
      const result = await prepareAccountsInstallmentLedgerPayment(company.id, invoice.id, installment.id, paymentLedgerForm);
      setPaymentLedgerContext(null);
      setNotice(result.message || t.paymentJournalPrepared);
      await load();
      const rows = await getInvoiceInstallments(company.id, invoice.id);
      setInstallments(rows || []);
    } catch(e) { setError(e.message || t.error); }
    finally { setBusy(false); }
  }

  async function submitLedgerPosting(event) {
    event.preventDefault();
    const invoice = invoices.find(item => String(item.id) === String(ledgerInvoiceId));
    if (!invoice) return;
    setBusy(true); setError(""); setNotice("");
    try {
      const result = await prepareAccountsInvoiceLedgerPosting(company.id, invoice.id, {
        period_id: ledgerPosting.period_id,
        payable_account_id: ledgerPosting.payable_account_id,
        tax_account_id: Number(invoice.tax_amount || 0) > 0 ? ledgerPosting.tax_account_id : null,
        exchange_rate: ledgerPosting.exchange_rate,
        allocations: ledgerPosting.allocations.map(({ invoice_line_id, account_id, amount }) => ({
          invoice_line_id, account_id, amount,
        })),
      });
      setLedgerInvoiceId("");
      setNotice(result.message || t.postingPrepared);
      await load();
    } catch(e) { setError(e.message || t.error); }
    finally { setBusy(false); }
  }

  async function openFile(invoice, mode = "view") {
    const popup = mode === "download" ? null : window.open("about:blank", "_blank");
    if (mode !== "download" && !popup) {
      setError(language === "ar" ? "يرجى السماح بالنوافذ المنبثقة لعرض الفاتورة." : "Please allow pop-ups to view the invoice.");
      return;
    }
    try {
      const blob = await getAccountsInvoiceFile(company.id, invoice.id);
      const url = URL.createObjectURL(blob);
      if (mode === "download") {
        const link = document.createElement("a");
        link.href = url;
        link.download = invoice.original_filename || (invoice.invoice_number + ".pdf");
        document.body.appendChild(link);
        link.click();
        link.remove();
      } else if (popup) {
        popup.location.href = url;
        if (mode === "print") popup.onload = () => popup.print();
      }
      window.setTimeout(() => URL.revokeObjectURL(url), 60000);
    } catch(e) {
      if (popup && !popup.closed) popup.close();
      setError(e.message || t.error);
    }
  }

  const selectedInvoice = invoices.find((invoice) => String(invoice.id) === String(selectedInvoiceId));

  return <section className="nova-accounts" dir={["ar", "fa", "ur", "ps", "he"].includes(language) ? "rtl" : "ltr"}>
    <style>{`
      .nova-accounts{display:grid;gap:18px;color:var(--text-primary,var(--text,inherit));min-width:0}
      .nova-accounts-head{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}
      .nova-accounts h2{font-size:18px;margin:0 0 5px}.nova-accounts p{font-size:12px;color:var(--muted,#888);margin:0;line-height:1.7}
      .nova-accounts-panel{border:1px solid var(--border,rgba(130,130,150,.22));border-radius:13px;padding:16px;background:var(--surface,transparent)}
      .nova-accounts-form{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin-top:14px}
      .nova-accounts-field{display:grid;gap:6px;font-size:12px}.nova-accounts-field input,.nova-accounts-field select{width:100%;min-height:39px;padding:8px 10px;border:1px solid var(--border,rgba(130,130,150,.25));border-radius:8px;background:var(--surface-2,transparent);color:inherit;font:inherit;box-sizing:border-box}
      .nova-accounts-actions{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:14px}
      .nova-invoice-lines{display:grid;gap:9px;margin-top:14px;padding:12px;border:1px solid var(--border,rgba(130,130,150,.2));border-radius:10px}
      .nova-invoice-line{display:grid;grid-template-columns:minmax(150px,1.5fr) repeat(3,minmax(90px,1fr)) auto;gap:8px;align-items:end}
      .nova-invoice-line label{display:grid;gap:4px;font-size:11px}
      .nova-invoice-line input{width:100%;min-width:0;min-height:35px;padding:6px 8px;border:1px solid var(--border,rgba(130,130,150,.25));border-radius:7px;background:var(--surface-2,transparent);color:inherit;box-sizing:border-box}
      .nova-invoice-line-name{font-size:12px;align-self:center}
      .nova-search-picker{position:relative;display:grid;gap:6px}
      .nova-search-results{position:relative;z-index:5;display:grid;gap:2px;max-height:220px;overflow:auto;border:1px solid var(--border,rgba(130,130,150,.25));border-radius:8px;background:var(--surface,var(--surface-2,#fff));padding:4px}
      .nova-search-results button{display:block;width:100%;text-align:start;border:0;border-radius:6px;padding:9px;background:transparent}
      .nova-search-results button:hover,.nova-search-results button:focus{background:var(--surface-2,rgba(120,120,140,.12));outline:none}
      .nova-search-empty{padding:9px;color:var(--muted,#888);font-size:12px}
      .nova-accounts button{border:1px solid var(--border,rgba(130,130,150,.25));border-radius:8px;padding:9px 12px;background:var(--surface-2,transparent);color:inherit;font:inherit;font-size:12px;cursor:pointer}
      .nova-accounts button:disabled{opacity:.55;cursor:wait}.nova-accounts .primary{background:var(--accent,#7865dc);color:white;border-color:transparent}
      .nova-accounts-table{width:100%;border-collapse:collapse;font-size:12px}.nova-accounts-table th,.nova-accounts-table td{padding:11px 8px;border-bottom:1px solid var(--border,rgba(130,130,150,.18));text-align:start;vertical-align:top}
      .nova-accounts-table th{color:var(--muted,#888);font-weight:700}.nova-accounts-tag{display:inline-block;border-radius:20px;padding:4px 8px;background:var(--surface-2,rgba(120,120,140,.1));font-size:11px}
      .nova-accounts-alert{padding:10px 12px;border-radius:8px;background:rgba(210,60,60,.09);color:var(--danger,#c44);font-size:12px}
      @media(max-width:760px){.nova-accounts-form{grid-template-columns:1fr 1fr}.nova-accounts-table{min-width:720px}.nova-accounts-list{overflow-x:auto}.nova-invoice-line{grid-template-columns:1fr 1fr}.nova-invoice-line-name{grid-column:1/-1}}
      @media(max-width:480px){.nova-accounts-form{grid-template-columns:1fr}}
    `}</style>
    <div className="nova-accounts-head"><div><h2>{(NOVA_MODULE_TITLES[language]?.accounts || t.title)}</h2><p>{t.subtitle}</p></div><button onClick={load} disabled={loading}><RefreshCw size={14}/> {t.refresh}</button></div>
    <DocumentActionBar language={language} selectedLabel={selectedInvoice ? (t.invoiceNo + ": " + selectedInvoice.invoice_number) : ""} onView={selectedInvoice ? () => openFile(selectedInvoice, "view") : undefined} onDownload={selectedInvoice ? () => openFile(selectedInvoice, "download") : undefined} onPrint={selectedInvoice ? () => openFile(selectedInvoice, "print") : undefined} />
    {error && <div className="nova-accounts-alert">{error}</div>}
    {notice && <div className="nova-accounts-alert" style={{color:"var(--success,#239c70)",background:"rgba(35,165,110,.09)"}}>{notice}</div>}
    <div className="nova-accounts-panel">
      <strong style={{fontSize:14}}><FileUp size={15} style={{verticalAlign:"middle"}}/> {t.upload}</strong>
      <p style={{marginTop:5}}>{t.clerk}</p>
      <form onSubmit={submit}>
        <div className="nova-accounts-form">
          <label className="nova-accounts-field">{t.invoiceNo}<input value={form.invoice_number} onChange={e=>update("invoice_number",e.target.value)} maxLength={100} required/></label>
          <label className="nova-accounts-field">{t.supplier}
            <div className="nova-search-picker">
              <input type="search" value={supplierSearch} onFocus={()=>setShowSupplierOptions(true)} onChange={e=>{setSupplierSearch(e.target.value);setForm(v=>({...v,supplier_id:"",purchase_order_id:""}));setPoSearch("");setShowSupplierOptions(true);}} placeholder={t.supplierSearch} aria-label={t.supplierSearch} autoComplete="off"/>
              {showSupplierOptions && <div className="nova-search-results" role="listbox">
                {filteredSuppliers.length ? filteredSuppliers.map(s=><button type="button" role="option" aria-selected={String(form.supplier_id)===String(s.id)} key={s.id} onClick={()=>{setForm(v=>({...v,supplier_id:String(s.id),purchase_order_id:""}));setInvoiceLines([]);setSupplierSearch(s.name || "");setPoSearch("");setShowSupplierOptions(false);}}>{s.name}{s.supplier_code ? " · "+s.supplier_code : ""}</button>) : <div className="nova-search-empty">{t.noSuppliers}</div>}
              </div>}
            </div>
          </label>
          <label className="nova-accounts-field">{t.po}
            <div className="nova-search-picker">
              <input type="search" value={poSearch} onFocus={()=>setShowPOOptions(true)} onChange={e=>{setPoSearch(e.target.value);setForm(v=>({...v,purchase_order_id:""}));setInvoiceLines([]);setShowPOOptions(true);}} placeholder={t.poSearch} aria-label={t.poSearch} autoComplete="off"/>
              {showPOOptions && <div className="nova-search-results" role="listbox">
                {availableOrders.length ? availableOrders.map(o=><button type="button" role="option" aria-selected={String(form.purchase_order_id)===String(o.id)} key={o.id} onClick={()=>selectPurchaseOrder(o)}>{o.po_number} · {o.supplier_name_snapshot || o.supplier_name || ""} · {o.total_amount} {o.currency}</button>) : <div className="nova-search-empty">{t.noPOs}</div>}
              </div>}
            </div>
          </label>
          <label className="nova-accounts-field">{t.currency}<input value={form.currency} onChange={e=>update("currency",e.target.value.toUpperCase())} maxLength={3} required/></label>
          <label className="nova-accounts-field">{t.subtotal}<input type="number" min="0.0001" step="0.0001" value={form.subtotal} onChange={e=>update("subtotal",e.target.value)} required/></label>
          <label className="nova-accounts-field">{t.tax}<input type="number" min="0" step="0.0001" value={form.tax_amount} onChange={e=>update("tax_amount",e.target.value)} required/></label>
          <label className="nova-accounts-field">{t.total}<input type="number" min="0.0001" step="0.0001" value={form.total_amount} onChange={e=>update("total_amount",e.target.value)} required/></label>
          <label className="nova-accounts-field">{t.file}<input type="file" capture="environment" accept=".pdf,.jpg,.jpeg,.png,.webp,application/pdf,image/jpeg,image/png,image/webp" onChange={e=>setFile(e.target.files?.[0] || null)} required/></label>
        </div>
        {selectedPO && <p style={{marginTop:10}}>{t.po}: {selectedPO.po_number} · {selectedPO.total_amount} {selectedPO.currency}</p>}
        {selectedPO && <div className="nova-invoice-lines">
          <strong>{t.invoiceLines}</strong>
          {invoiceLines.length === 0 ? <p>{t.noPOs}</p> : invoiceLines.map((line,index)=><div className="nova-invoice-line" key={line.purchase_order_item_id || line.manual_purchase_order_item_id}>
            <span className="nova-invoice-line-name">{line.description} · {line.unit}</span>
            <label>{t.qty}<input type="number" min="0.0001" step="0.0001" value={line.quantity} onChange={e=>updateInvoiceLine(index,"quantity",e.target.value)}/></label>
            <label>{t.unitPrice}<input type="number" min="0" step="0.0001" value={line.unit_price} onChange={e=>updateInvoiceLine(index,"unit_price",e.target.value)}/></label>
            <label>{t.lineTax}<input type="number" min="0" step="0.0001" value={line.tax_amount} onChange={e=>updateInvoiceLine(index,"tax_amount",e.target.value)}/></label>
            <button type="button" onClick={()=>removeInvoiceLine(index)}>{t.removeLine}</button>
          </div>)}
        </div>}
        <div className="nova-accounts-actions"><button className="primary" type="submit" disabled={busy}><FileUp size={14}/> {busy ? t.loading : t.submit}</button></div>
      </form>
    </div>
    <div className="nova-accounts-panel">
      <strong style={{fontSize:14}}>{(NOVA_MODULE_TITLES[language]?.accounts || t.title)}</strong>
      <label className="nova-accounts-field" style={{maxWidth:420,marginTop:10}}>{t.note}<input value={note} onChange={e=>setNote(e.target.value)} maxLength={2000} placeholder={t.note}/></label>
      {loading ? <p style={{padding:14}}>{t.loading}</p> : invoices.length === 0 ? <p style={{padding:14}}>{t.empty}</p> :
        <div className="nova-accounts-list"><table className="nova-accounts-table"><thead><tr><th></th><th>{t.invoiceNo}</th><th>{t.total}</th><th>{t.status}</th><th>{t.match}</th><th></th></tr></thead><tbody>
          {invoices.map(inv=><React.Fragment key={inv.id}><tr><td><input type="checkbox" aria-label={inv.invoice_number} checked={String(selectedInvoiceId) === String(inv.id)} onChange={(event) => setSelectedInvoiceId(event.target.checked ? inv.id : "")}/></td><td><strong>{inv.invoice_number}</strong><div style={{color:"var(--muted,#888)",marginTop:4}}>{inv.original_filename}</div></td><td>{Number(inv.total_amount).toLocaleString()} {inv.currency}</td><td><span className="nova-accounts-tag">{t[inv.status === "pending_review" ? "pending" : inv.status] || inv.status}</span></td><td><span className="nova-accounts-tag">{t[inv.match_status] || inv.match_status}</span><div style={{color:"var(--muted,#888)",marginTop:4}}>{inv.match_notes}</div></td><td><div className="nova-accounts-actions" style={{margin:0}}>{inv.status==="pending_review" && <><button disabled={busy || !["matched","po_only"].includes(inv.match_status)} onClick={()=>review(inv,"approve")}><Check size={13}/> {t.approve}</button><button disabled={busy} onClick={()=>review(inv,"reject")}><X size={13}/> {t.reject}</button></>}{inv.status==="approved" && <button onClick={()=>toggleInstallments(inv)}>{t.schedule}</button>}{inv.status==="approved" && canPostLedger && <button disabled={busy || Boolean(ledgerInvoiceId)} onClick={()=>startLedgerPosting(inv)}>{t.ledgerPost}</button>}</div></td></tr>{activeInvoiceId===inv.id && <tr><td colSpan="6"><div style={{display:"grid",gap:10,padding:8}}><strong>{t.installments}</strong>{installments.length>0 ? installments.map(item=><div key={item.id} className="nova-accounts-actions" style={{margin:0}}><span>{item.due_date} · {Number(item.amount).toLocaleString()} {inv.currency} · {t[item.status] || item.status}</span>{item.status!=="paid" && <><input style={{minWidth:180,padding:8,borderRadius:8,border:"1px solid var(--border, #888)",background:"transparent",color:"inherit"}} placeholder={t.paymentReference} value={paymentReferences[item.id] || ""} onChange={e=>setPaymentReferences(v=>({...v,[item.id]:e.target.value}))}/><button disabled={busy} onClick={()=>recordPayment(inv,item)}>{t.recordPayment}</button></>}{item.external_payment_reference && <small>{item.external_payment_reference}</small>}{item.status==="paid" && canPostLedger && <button disabled={busy} onClick={()=>startPaymentLedger(inv,item)}>{t.paymentLedgerPost}</button>}</div>) : <><div style={{display:"grid",gap:8}}>{draftInstallments.map((item,i)=><div key={i} className="nova-accounts-actions" style={{margin:0}}><input type="number" min="0.0001" step="0.0001" placeholder={t.amount} value={item.amount} onChange={e=>setDraftInstallments(v=>v.map((x,j)=>j===i?{...x,amount:e.target.value}:x))}/><input type="date" value={item.due_date} onChange={e=>setDraftInstallments(v=>v.map((x,j)=>j===i?{...x,due_date:e.target.value}:x))}/>{draftInstallments.length>1 && <button onClick={()=>setDraftInstallments(v=>v.filter((_,j)=>j!==i))}><X size={13}/></button>}</div>)}</div><div className="nova-accounts-actions"><button onClick={()=>setDraftInstallments(v=>[...v,{amount:"",due_date:""}])}>{t.addInstallment}</button><button className="primary" disabled={busy || draftInstallments.some(x=>!x.amount || !x.due_date)} onClick={()=>saveSchedule(inv)}>{t.saveSchedule}</button></div></>}</div></td></tr>}</React.Fragment>)}
        </tbody></table></div>}
      {ledgerInvoiceId && (() => {
        const invoice = invoices.find(item => String(item.id) === String(ledgerInvoiceId));
        if (!invoice) return null;
        const debitAccounts = ledgerAccounts.filter(a => a.is_active && ["asset", "expense"].includes(a.account_type));
        return <div className="nova-invoice-lines">
          <strong>{t.ledgerPost} · {invoice.invoice_number}</strong>
          <form onSubmit={submitLedgerPosting} style={{display:"grid",gap:10}}>
            <p className="nova-muted">{t.grniInfo}</p>
            <div className="nova-accounts-form">
              <label className="nova-accounts-field">{t.ledgerPeriod}<select value={ledgerPosting.period_id} onChange={e=>updateLedgerPosting("period_id",e.target.value)} required>
                <option value="">—</option>{ledgerPeriods.filter(p=>p.status==="open").map(p=><option key={p.id} value={p.id}>{p.name} ({p.start_date} — {p.end_date})</option>)}
              </select></label>
              <label className="nova-accounts-field">{t.payableAccount}<select value={ledgerPosting.payable_account_id} onChange={e=>updateLedgerPosting("payable_account_id",e.target.value)} required>
                <option value="">—</option>{ledgerAccounts.filter(a=>a.system_key==="accounts_payable" && a.is_active).map(a=><option key={a.id} value={a.id}>{a.code} · {a.name}</option>)}
              </select></label>
              {Number(invoice.tax_amount || 0) > 0 && <label className="nova-accounts-field">{t.taxAccount}<select value={ledgerPosting.tax_account_id} onChange={e=>updateLedgerPosting("tax_account_id",e.target.value)} required>
                <option value="">—</option>{ledgerAccounts.filter(a=>a.system_key==="vat_input" && a.is_active).map(a=><option key={a.id} value={a.id}>{a.code} · {a.name}</option>)}
              </select></label>}
              <label className="nova-accounts-field">{t.exchangeRate}<input type="number" min="0.00000001" step="0.00000001" value={ledgerPosting.exchange_rate} onChange={e=>updateLedgerPosting("exchange_rate",e.target.value)} required/></label>
            </div>
            {ledgerPosting.allocations.map((allocation,index)=><div className="nova-invoice-line" key={allocation.invoice_line_id || index}>
              <span className="nova-invoice-line-name">{allocation.description}</span>
              <label>{t.costAccount}<select value={allocation.account_id} onChange={e=>updateLedgerAllocation(index,"account_id",e.target.value)} required>
                <option value="">—</option>{debitAccounts.map(a=><option key={a.id} value={a.id}>{a.code} · {a.name}</option>)}
              </select></label>
              <label>{t.amount}<input type="number" min="0.0001" step="0.0001" value={allocation.amount} onChange={e=>updateLedgerAllocation(index,"amount",e.target.value)} required/></label>
            </div>)}
            <div className="nova-accounts-actions">
              <button type="button" onClick={()=>setLedgerInvoiceId("")}>{t.close || "Close"}</button>
              <button className="primary" type="submit" disabled={busy || !ledgerPosting.period_id || !ledgerPosting.payable_account_id || ledgerPosting.allocations.some(a=>!a.account_id) || (Number(invoice.tax_amount || 0)>0 && !ledgerPosting.tax_account_id)}>{t.preparePosting}</button>
            </div>
          </form>
        </div>;
      })()}
      {paymentLedgerContext && <div className="nova-invoice-lines">
        <strong>{t.paymentLedgerPost} · {paymentLedgerContext.invoice.invoice_number}</strong>
        <form onSubmit={submitPaymentLedger} style={{display:"grid",gap:10}}>
          <div className="nova-accounts-form">
            <label className="nova-accounts-field">{t.ledgerPeriod}<select value={paymentLedgerForm.period_id} onChange={e=>setPaymentLedgerForm(v=>({...v,period_id:e.target.value}))} required>
              <option value="">—</option>{ledgerPeriods.filter(p=>p.status==="open").map(p=><option key={p.id} value={p.id}>{p.name} ({p.start_date} — {p.end_date})</option>)}
            </select></label>
            <label className="nova-accounts-field">{t.payableAccount}<select value={paymentLedgerForm.payable_account_id} onChange={e=>setPaymentLedgerForm(v=>({...v,payable_account_id:e.target.value}))} required>
              <option value="">—</option>{ledgerAccounts.filter(a=>a.system_key==="accounts_payable" && a.is_active).map(a=><option key={a.id} value={a.id}>{a.code} · {a.name}</option>)}
            </select></label>
            <label className="nova-accounts-field">{t.paymentCashAccount}<select value={paymentLedgerForm.cash_account_id} onChange={e=>setPaymentLedgerForm(v=>({...v,cash_account_id:e.target.value}))} required>
              <option value="">—</option>{ledgerAccounts.filter(a=>["cash","bank"].includes(a.system_key) && a.is_active).map(a=><option key={a.id} value={a.id}>{a.code} · {a.name}</option>)}
            </select></label>
            <label className="nova-accounts-field">{t.exchangeRate}<input type="number" min="0.00000001" step="0.00000001" value={paymentLedgerForm.exchange_rate} onChange={e=>setPaymentLedgerForm(v=>({...v,exchange_rate:e.target.value}))} required/></label>
          </div>
          <div className="nova-accounts-actions">
            <button type="button" onClick={()=>setPaymentLedgerContext(null)}>{t.close || "Close"}</button>
            <button className="primary" type="submit" disabled={busy || !paymentLedgerForm.period_id || !paymentLedgerForm.payable_account_id || !paymentLedgerForm.cash_account_id}>{t.paymentLedgerPost}</button>
          </div>
        </form>
      </div>}
    </div>
  </section>;
}
