
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  getAwardQuotations,
  getAwardDecisions,
  getAwardAudit,
  createAwardDecision,
  resubmitAwardDecision,
  approveAwardDecision,
  rejectAwardDecision,
} from "./services/awards";

const translations = {
  ar: {
    title: "قرار الترسية",
    subtitle: "اختيار المورد وإرسال القرار للاعتماد",
    quotations: "العروض المستلمة",
    noQuotations: "لا توجد عروض أسعار مستلمة حتى الآن.",
    supplier: "المورد",
    quotation: "رقم العرض",
    amount: "القيمة الإجمالية",
    delivery: "مدة التوريد",
    days: "يوم",
    received: "تاريخ الاستلام",
    select: "اختيار هذا العرض",
    selected: "العرض المختار",
    reason: "سبب اختيار المورد",
    reasonHint: "اشرح أسباب اختيار هذا المورد (10 أحرف على الأقل).",
    notes: "ملاحظات إضافية",
    create: "إرسال قرار الترسية للاعتماد",
    resubmit: "إعادة إرسال القرار للاعتماد",
    decision: "قرار الترسية الحالي",
    status: "الحالة",
    pending: "بانتظار الاعتماد",
    approved: "تمت الموافقة",
    rejected: "مرفوض",
    amountAwarded: "قيمة الترسية",
    reasonLabel: "سبب الاختيار",
    reviewerComment: "تعليق المراجع",
    reviewComment: "تعليق الاعتماد أو الرفض",
    approve: "اعتماد القرار",
    reject: "رفض القرار",
    audit: "سجل الإجراءات",
    hideAudit: "إخفاء السجل",
    noAudit: "لا توجد إجراءات مسجلة.",
    refresh: "تحديث",
    loading: "جارٍ تحميل البيانات...",
    saving: "جارٍ تنفيذ العملية...",
    success: "تم تنفيذ العملية بنجاح.",
    error: "تعذر تنفيذ العملية.",
    closedOnly: "يجب إغلاق طلب عروض الأسعار قبل إنشاء قرار الترسية.",
    noSelection: "اختر عرض سعر أولاً.",
    reasonRequired: "يرجى إدخال سبب اختيار واضح (10 أحرف على الأقل).",
    commentRequired: "يرجى إدخال تعليق لا يقل عن 3 أحرف.",
    noDecision: "لم يتم إنشاء قرار ترسية لهذا الطلب بعد.",
    auditCreated: "إنشاء القرار",
    auditApproved: "اعتماد القرار",
    auditRejected: "رفض القرار",
    auditResubmitted: "إعادة تقديم القرار",
    currency: "العملة",
    validity: "صلاحية العرض",
    payment: "شروط الدفع",
    deliveryTerms: "شروط التسليم",
    notAvailable: "غير محدد",
  },
  fr: {
    title: "Décision d'attribution",
    subtitle: "Sélectionner le fournisseur et soumettre la décision",
    quotations: "Offres reçues",
    noQuotations: "Aucune offre reçue pour le moment.",
    supplier: "Fournisseur",
    quotation: "N° de l'offre",
    amount: "Montant total",
    delivery: "Délai de livraison",
    days: "jours",
    received: "Date de réception",
    select: "Sélectionner cette offre",
    selected: "Offre sélectionnée",
    reason: "Motif du choix du fournisseur",
    reasonHint: "Expliquez le choix du fournisseur (10 caractères minimum).",
    notes: "Notes complémentaires",
    create: "Soumettre pour approbation",
    resubmit: "Soumettre à nouveau",
    decision: "Décision actuelle",
    status: "Statut",
    pending: "En attente d'approbation",
    approved: "Approuvée",
    rejected: "Rejetée",
    amountAwarded: "Montant attribué",
    reasonLabel: "Motif de sélection",
    reviewerComment: "Commentaire du réviseur",
    reviewComment: "Commentaire d'approbation ou de rejet",
    approve: "Approuver",
    reject: "Rejeter",
    audit: "Historique des actions",
    hideAudit: "Masquer l'historique",
    noAudit: "Aucune action enregistrée.",
    refresh: "Actualiser",
    loading: "Chargement...",
    saving: "Traitement en cours...",
    success: "Opération effectuée avec succès.",
    error: "Impossible d'effectuer l'opération.",
    closedOnly: "La RFQ doit être clôturée avant de créer une décision.",
    noSelection: "Sélectionnez d'abord une offre.",
    reasonRequired: "Veuillez saisir un motif d'au moins 10 caractères.",
    commentRequired: "Le commentaire doit contenir au moins 3 caractères.",
    noDecision: "Aucune décision n'a encore été créée.",
    auditCreated: "Décision créée",
    auditApproved: "Décision approuvée",
    auditRejected: "Décision rejetée",
    auditResubmitted: "Décision soumise à nouveau",
    currency: "Devise",
    validity: "Validité de l'offre",
    payment: "Conditions de paiement",
    deliveryTerms: "Conditions de livraison",
    notAvailable: "Non spécifié",
  },
  en: {
    title: "Award Decision",
    subtitle: "Select a supplier and submit the award for approval",
    quotations: "Received quotations",
    noQuotations: "No quotations have been received yet.",
    supplier: "Supplier",
    quotation: "Quotation number",
    amount: "Total amount",
    delivery: "Delivery time",
    days: "days",
    received: "Received",
    select: "Select this quotation",
    selected: "Selected quotation",
    reason: "Supplier selection reason",
    reasonHint: "Explain why this supplier was selected (minimum 10 characters).",
    notes: "Additional notes",
    create: "Submit award for approval",
    resubmit: "Resubmit award for approval",
    decision: "Current award decision",
    status: "Status",
    pending: "Pending approval",
    approved: "Approved",
    rejected: "Rejected",
    amountAwarded: "Awarded amount",
    reasonLabel: "Selection reason",
    reviewerComment: "Reviewer comment",
    reviewComment: "Approval or rejection comment",
    approve: "Approve decision",
    reject: "Reject decision",
    audit: "Action history",
    hideAudit: "Hide history",
    noAudit: "No actions recorded.",
    refresh: "Refresh",
    loading: "Loading...",
    saving: "Processing...",
    success: "Operation completed successfully.",
    error: "The operation could not be completed.",
    closedOnly: "The RFQ must be closed before creating an award decision.",
    noSelection: "Select a quotation first.",
    reasonRequired: "Enter a selection reason of at least 10 characters.",
    commentRequired: "Enter a comment of at least 3 characters.",
    noDecision: "No award decision has been created yet.",
    auditCreated: "Decision created",
    auditApproved: "Decision approved",
    auditRejected: "Decision rejected",
    auditResubmitted: "Decision resubmitted",
    currency: "Currency",
    validity: "Quotation validity",
    payment: "Payment terms",
    deliveryTerms: "Delivery terms",
    notAvailable: "Not specified",
  },
};

const statusText = (status, t) => {
  if (status === "pending_approval") return t.pending;
  if (status === "approved") return t.approved;
  if (status === "rejected") return t.rejected;
  return status || "—";
};

const auditText = (action, t) => {
  if (action === "decision_created") return t.auditCreated;
  if (action === "decision_approved") return t.auditApproved;
  if (action === "decision_rejected") return t.auditRejected;
  if (action === "decision_resubmitted") return t.auditResubmitted;
  return action;
};

const money = (value) => {
  if (value === null || value === undefined) return "—";
  const number = Number(value);
  return Number.isFinite(number)
    ? number.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })
    : String(value);
};

export default function AwardWorkspace({
  company,
  rfq,
  suppliers = [],
  language = "ar",
}) {
  const t = translations[language] || translations.ar;
  const rtl = language === "ar";

  const [quotations, setQuotations] = useState([]);
  const [decisions, setDecisions] = useState([]);
  const [audit, setAudit] = useState([]);
  const [selectedQuotation, setSelectedQuotation] = useState("");
  const [reason, setReason] = useState("");
  const [notes, setNotes] = useState("");
  const [reviewComment, setReviewComment] = useState("");
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [showAudit, setShowAudit] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const supplierById = useMemo(
    () => new Map(suppliers.map((supplier) => [supplier.id, supplier])),
    [suppliers]
  );

  const invitationById = useMemo(
    () => new Map((rfq?.suppliers || []).map((item) => [item.id, item])),
    [rfq?.suppliers]
  );

  const currentDecision = decisions[0] || null;

  const selectedQuotationData = quotations.find(
    (item) => item.id === selectedQuotation
  );

  const getSupplierName = useCallback((quotation) => {
    const invitation = invitationById.get(quotation.rfq_supplier_id);
    const supplier = invitation
      ? supplierById.get(invitation.supplier_id)
      : null;

    return supplier?.name || t.notAvailable;
  }, [invitationById, supplierById, t.notAvailable]);

  const loadData = useCallback(async () => {
    if (!company?.id || !rfq?.id) return;

    setLoading(true);
    setError("");

    try {
      const [quotationData, decisionData] = await Promise.all([
        getAwardQuotations(company.id, rfq.id),
        getAwardDecisions(company.id, rfq.id),
      ]);

      const quotationList = Array.isArray(quotationData)
        ? quotationData
        : [];
      const decisionList = Array.isArray(decisionData)
        ? decisionData
        : [];

      setQuotations(quotationList);
      setDecisions(decisionList);

      if (decisionList[0]) {
        setSelectedQuotation(decisionList[0].quotation_id || "");
      } else {
        setSelectedQuotation((current) =>
          quotationList.some((item) => item.id === current)
            ? current
            : ""
        );
      }
    } catch (err) {
      setError(err.message || t.error);
    } finally {
      setLoading(false);
    }
  }, [company?.id, rfq?.id, t.error]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  async function loadAudit(decisionId) {
    if (!decisionId) return;

    try {
      const result = await getAwardAudit(company.id, rfq.id, decisionId);
      setAudit(Array.isArray(result) ? result : []);
      setShowAudit(true);
    } catch (err) {
      setError(err.message || t.error);
    }
  }

  async function submitDecision(event) {
    event.preventDefault();
    setError("");
    setNotice("");

    if (!selectedQuotation) {
      setError(t.noSelection);
      return;
    }

    if (reason.trim().length < 10) {
      setError(t.reasonRequired);
      return;
    }

    setSaving(true);

    try {
      const payload = {
        quotation_id: selectedQuotation,
        selection_reason: reason.trim(),
        decision_notes: notes.trim() || null,
        comparison_snapshot: null,
      };

      if (currentDecision?.status === "rejected") {
        await resubmitAwardDecision(
          company.id,
          rfq.id,
          currentDecision.id,
          payload
        );
      } else {
        await createAwardDecision(company.id, rfq.id, payload);
      }

      setReason("");
      setNotes("");
      await loadData();
      setNotice(t.success);
    } catch (err) {
      setError(err.message || t.error);
    } finally {
      setSaving(false);
    }
  }

  async function reviewDecision(action) {
    setError("");
    setNotice("");

    if (reviewComment.trim().length < 3) {
      setError(t.commentRequired);
      return;
    }

    if (!currentDecision) return;

    setSaving(true);

    try {
      if (action === "approve") {
        await approveAwardDecision(
          company.id,
          rfq.id,
          currentDecision.id,
          reviewComment.trim()
        );
      } else {
        await rejectAwardDecision(
          company.id,
          rfq.id,
          currentDecision.id,
          reviewComment.trim()
        );
      }

      setReviewComment("");
      await loadData();
      setNotice(t.success);
    } catch (err) {
      setError(err.message || t.error);
    } finally {
      setSaving(false);
    }
  }

  const submittedQuotations = quotations.filter(
    (quotation) => quotation.status === "submitted"
  );

  const canCreate =
    rfq?.status === "closed" &&
    (!currentDecision || currentDecision.status === "rejected");

  const canReview =
    currentDecision?.status === "pending_approval";

  const styles = `
    .nova-award{margin:18px 0;padding:17px;border:1px solid var(--border-color,rgba(130,130,150,.22));border-radius:14px;background:var(--card-bg,rgba(120,120,140,.035))}
    .nova-award-head,.nova-award-actions,.nova-award-row{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
    .nova-award h3{font-size:16px;margin:0 0 7px}
    .nova-award p{font-size:12px;line-height:1.7;opacity:.78}
    .nova-award-card{padding:13px;margin:11px 0;border:1px solid var(--border-color,rgba(130,130,150,.22));border-radius:11px}
    .nova-award-card.selected{border:2px solid #6752d5;background:rgba(103,82,213,.055)}
    .nova-award-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:9px;margin:12px 0}
    .nova-award-field{display:flex;flex-direction:column;gap:6px;min-width:0}
    .nova-award-field.full{grid-column:1/-1}
    .nova-award-field label{font-size:12px;font-weight:700}
    .nova-award-field input,.nova-award-field textarea{box-sizing:border-box;width:100%;padding:10px;border:1px solid var(--border-color,rgba(130,130,150,.3));border-radius:9px;background:var(--input-bg,transparent);color:inherit;font:inherit;font-size:13px}
    .nova-award-field textarea{min-height:75px;resize:vertical}
    .nova-award-btn{border:1px solid var(--border-color,rgba(130,130,150,.3));border-radius:9px;padding:9px 12px;background:var(--input-bg,transparent);color:inherit;font:inherit;font-size:12px;font-weight:700;cursor:pointer}
    .nova-award-btn.primary{background:#6752d5;border-color:#6752d5;color:white}
    .nova-award-btn.approve{background:#16845b;border-color:#16845b;color:white}
    .nova-award-btn.reject{background:#b64242;border-color:#b64242;color:white}
    .nova-award-btn:disabled{opacity:.5;cursor:not-allowed}
    .nova-award-status{font-size:11px;font-weight:700;padding:5px 9px;border-radius:20px;background:rgba(103,82,213,.13)}
    .nova-award-meta{display:flex;gap:12px;flex-wrap:wrap;font-size:12px;opacity:.8;margin:9px 0}
    .nova-award-alert{padding:10px 12px;border-radius:9px;margin:11px 0;font-size:12px}
    .nova-award-alert.error{background:rgba(220,65,65,.1);color:#dc6868}
    .nova-award-alert.success{background:rgba(35,165,110,.1);color:#31ae7b}
    .nova-award-section{margin-top:17px;padding-top:15px;border-top:1px solid var(--border-color,rgba(130,130,150,.2))}
    .nova-award-audit{border-inline-start:2px solid rgba(103,82,213,.4);padding:4px 12px;margin:10px 0}
    @media(max-width:600px){.nova-award-grid{grid-template-columns:1fr}.nova-award-field.full{grid-column:auto}}
  `;

  return (
    <>
      <style>{styles}</style>

      <section className="nova-award" dir={rtl ? "rtl" : "ltr"}>
        <div className="nova-award-head">
          <div>
            <h3>{t.title}</h3>
            <p>{t.subtitle}</p>
          </div>

          <button
            type="button"
            className="nova-award-btn"
            onClick={loadData}
            disabled={loading || saving}
          >
            {t.refresh}
          </button>
        </div>

        {error && (
          <div className="nova-award-alert error">{error}</div>
        )}

        {notice && (
          <div className="nova-award-alert success">{notice}</div>
        )}

        {loading && <p>{t.loading}</p>}

        {!loading && (
          <>
            <div className="nova-award-section">
              <h3>{t.quotations}</h3>

              {submittedQuotations.length === 0 && (
                <p>{t.noQuotations}</p>
              )}

              {submittedQuotations.map((quotation) => {
                const isSelected = selectedQuotation === quotation.id;

                return (
                  <article
                    className={`nova-award-card ${isSelected ? "selected" : ""}`}
                    key={quotation.id}
                  >
                    <div className="nova-award-row">
                      <strong>{getSupplierName(quotation)}</strong>
                      {isSelected && (
                        <span className="nova-award-status">
                          {t.selected}
                        </span>
                      )}
                    </div>

                    <div className="nova-award-meta">
                      <span>
                        {t.quotation}: {quotation.quotation_number || "—"}
                      </span>
                      <span>
                        {t.amount}: {money(quotation.total_amount)} {quotation.currency}
                      </span>
                      <span>
                        {t.delivery}: {quotation.delivery_days ?? "—"} {t.days}
                      </span>
                    </div>

                    <div className="nova-award-meta">
                      <span>
                        {t.payment}: {quotation.payment_terms || t.notAvailable}
                      </span>
                      <span>
                        {t.deliveryTerms}: {quotation.delivery_terms || t.notAvailable}
                      </span>
                    </div>

                    <div className="nova-award-meta">
                      <span>
                        {t.validity}:{" "}
                        {quotation.validity_until
                          ? new Date(quotation.validity_until).toLocaleDateString()
                          : t.notAvailable}
                      </span>
                      <span>
                        {t.received}:{" "}
                        {quotation.received_at
                          ? new Date(quotation.received_at).toLocaleDateString()
                          : "—"}
                      </span>
                    </div>

                    {canCreate && (
                      <button
                        type="button"
                        className={`nova-award-btn ${isSelected ? "primary" : ""}`}
                        onClick={() => setSelectedQuotation(quotation.id)}
                      >
                        {isSelected ? t.selected : t.select}
                      </button>
                    )}
                  </article>
                );
              })}
            </div>

            {currentDecision && (
              <div className="nova-award-section">
                <div className="nova-award-head">
                  <h3>{t.decision}</h3>
                  <span className="nova-award-status">
                    {statusText(currentDecision.status, t)}
                  </span>
                </div>

                <div className="nova-award-meta">
                  <span>
                    {t.amountAwarded}:{" "}
                    {money(currentDecision.awarded_amount)} {currentDecision.currency}
                  </span>
                  <span>
                    {t.supplier}:{" "}
                    {currentDecision.decision_snapshot?.supplier_name || "—"}
                  </span>
                </div>

                <p>
                  <strong>{t.reasonLabel}: </strong>
                  {currentDecision.selection_reason}
                </p>

                {currentDecision.review_comment && (
                  <p>
                    <strong>{t.reviewerComment}: </strong>
                    {currentDecision.review_comment}
                  </p>
                )}

                <button
                  type="button"
                  className="nova-award-btn"
                  onClick={() => loadAudit(currentDecision.id)}
                >
                  {t.audit}
                </button>

                {showAudit && (
                  <div className="nova-award-section">
                    <div className="nova-award-head">
                      <strong>{t.audit}</strong>
                      <button
                        type="button"
                        className="nova-award-btn"
                        onClick={() => setShowAudit(false)}
                      >
                        {t.hideAudit}
                      </button>
                    </div>

                    {audit.length === 0 && <p>{t.noAudit}</p>}

                    {audit.map((event) => (
                      <div className="nova-award-audit" key={event.id}>
                        <strong>{auditText(event.action, t)}</strong>
                        <p>{event.reason}</p>
                        <small>
                          {event.created_at
                            ? new Date(event.created_at).toLocaleString()
                            : ""}
                        </small>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {canCreate && (
              <form
                className="nova-award-section"
                onSubmit={submitDecision}
              >
                <h3>
                  {currentDecision ? t.resubmit : t.create}
                </h3>

                <div className="nova-award-field">
                  <label>{t.reason} *</label>
                  <textarea
                    value={reason}
                    onChange={(event) => setReason(event.target.value)}
                    placeholder={t.reasonHint}
                    minLength={10}
                    maxLength={5000}
                    required
                  />
                </div>

                <div className="nova-award-field" style={{ marginTop: 10 }}>
                  <label>{t.notes}</label>
                  <textarea
                    value={notes}
                    onChange={(event) => setNotes(event.target.value)}
                    maxLength={5000}
                  />
                </div>

                <div className="nova-award-actions" style={{ marginTop: 12 }}>
                  <button
                    type="submit"
                    className="nova-award-btn primary"
                    disabled={saving || !selectedQuotation || submittedQuotations.length === 0}
                  >
                    {saving ? t.saving : currentDecision ? t.resubmit : t.create}
                  </button>
                </div>
              </form>
            )}

            {canReview && (
              <div className="nova-award-section">
                <h3>{t.reviewComment} *</h3>

                <div className="nova-award-field">
                  <textarea
                    value={reviewComment}
                    onChange={(event) => setReviewComment(event.target.value)}
                    minLength={3}
                    maxLength={5000}
                    required
                  />
                </div>

                <div className="nova-award-actions" style={{ marginTop: 12 }}>
                  <button
                    type="button"
                    className="nova-award-btn approve"
                    onClick={() => reviewDecision("approve")}
                    disabled={saving}
                  >
                    {saving ? t.saving : t.approve}
                  </button>

                  <button
                    type="button"
                    className="nova-award-btn reject"
                    onClick={() => reviewDecision("reject")}
                    disabled={saving}
                  >
                    {saving ? t.saving : t.reject}
                  </button>
                </div>
              </div>
            )}

            {rfq?.status !== "closed" && !currentDecision && (
              <div className="nova-award-alert">
                {t.closedOnly}
              </div>
            )}
          </>
        )}
      </section>
    </>
  );
}
