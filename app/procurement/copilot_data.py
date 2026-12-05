"""Role-aware, read-only operational data retrieval for Company Copilot."""
import re
from collections import defaultdict

from sqlalchemy import case, func, select

from app.procurement.models import (
    CompanyMembership,
    ProcurementQuotation,
    ProcurementRFQ,
    ProcurementRFQSupplier,
    ProcurementSupplier,
)


PROCUREMENT_ROLES = {"company_admin", "procurement_manager", "procurement_user"}


def _contains(text: str, terms: tuple[str, ...]) -> bool:
    return any(term in text for term in terms)



def _overview_answer(db, company_id: str, language: str):
    """Build a compact, explainable procurement snapshot from tenant-scoped counts."""
    from app.procurement.purchase_orders import PurchaseOrder
    from app.procurement.inventory_models import InventoryBalance, InventoryItem

    suppliers = int(db.scalar(select(func.count(ProcurementSupplier.id)).where(
        ProcurementSupplier.company_id == company_id, ProcurementSupplier.is_active.is_(True)
    )) or 0)
    rfqs = int(db.scalar(select(func.count(ProcurementRFQ.id)).where(
        ProcurementRFQ.company_id == company_id
    )) or 0)
    quotations = int(db.scalar(
        select(func.count(ProcurementQuotation.id))
        .join(ProcurementRFQSupplier, ProcurementRFQSupplier.id == ProcurementQuotation.rfq_supplier_id)
        .join(ProcurementRFQ, ProcurementRFQ.id == ProcurementRFQSupplier.rfq_id)
        .where(ProcurementRFQ.company_id == company_id)
    ) or 0)
    orders = int(db.scalar(select(func.count(PurchaseOrder.id)).where(
        PurchaseOrder.company_id == company_id
    )) or 0)
    items = db.scalars(select(InventoryItem).where(
        InventoryItem.company_id == company_id, InventoryItem.is_active.is_(True)
    ).order_by(InventoryItem.name.asc()).limit(1000)).all()
    balances = db.execute(select(InventoryBalance.item_id, func.sum(InventoryBalance.quantity))
        .where(InventoryBalance.company_id == company_id)
        .group_by(InventoryBalance.item_id)).all()
    on_hand = {item_id: float(quantity or 0) for item_id, quantity in balances}
    low_items = [item.name for item in items if on_hand.get(item.id, 0.0) <= float(item.minimum_stock or 0)]

    if language == "fr":
        lines = ["Vue d'ensemble des achats — données en lecture seule",
            f"Fournisseurs actifs : {suppliers}", f"Demandes RFQ : {rfqs}",
            f"Offres reçues : {quotations}", f"Bons de commande : {orders}",
            f"Articles de stock actifs : {len(items)}",
            f"Articles au seuil minimum ou en dessous : {len(low_items)}"]
        insights = []
        if suppliers == 0: insights.append("Aucun fournisseur actif : enregistrez et vérifiez des fournisseurs avant les RFQ.")
        if rfqs and quotations == 0: insights.append("Des RFQ existent sans offre enregistrée : vérifiez les invitations et les relances.")
        if low_items: insights.append("Risque de rupture potentiel : contrôlez les articles au seuil minimum.")
        if not insights: insights.append("Aucun signal d'alerte détecté dans les indicateurs disponibles.")
        lines.append("Points d'attention : " + " ".join(insights))
        lines.append("Source : registres de cette entreprise (fournisseurs, RFQ, offres, commandes et stock).")
    elif language == "en":
        lines = ["Procurement overview — live read-only snapshot",
            f"Active suppliers: {suppliers}", f"RFQs: {rfqs}",
            f"Supplier quotations received: {quotations}", f"Purchase orders: {orders}",
            f"Active inventory items: {len(items)}",
            f"Items at or below minimum stock: {len(low_items)}"]
        insights = []
        if suppliers == 0: insights.append("No active suppliers are registered. Register and verify suppliers before issuing RFQs.")
        if rfqs and quotations == 0: insights.append("RFQs exist but no quotations are recorded. Check invitations and supplier follow-ups.")
        if low_items: insights.append("Potential stockout exposure: review items at or below minimum stock.")
        if not insights: insights.append("No warning signal was detected in the available indicators.")
        lines.append("Attention points: " + " ".join(insights))
        lines.append("Source: this company's supplier, RFQ, quotation, purchase-order and inventory registers.")
    else:
        lines = ["نظرة شاملة على المشتريات — بيانات مباشرة للقراءة فقط",
            f"الموردون النشطون: {suppliers}", f"طلبات RFQ: {rfqs}",
            f"عروض الأسعار المستلمة: {quotations}", f"أوامر الشراء: {orders}",
            f"أصناف المخزون النشطة: {len(items)}",
            f"الأصناف عند الحد الأدنى أو دونه: {len(low_items)}"]
        insights = []
        if suppliers == 0: insights.append("لا يوجد موردون نشطون؛ سجّل الموردين وتحقق منهم قبل إرسال طلبات RFQ.")
        if rfqs and quotations == 0: insights.append("توجد طلبات RFQ دون عروض مسجلة؛ راجع الدعوات ومتابعة الموردين.")
        if low_items: insights.append("يوجد احتمال نفاد مخزون؛ راجع الأصناف التي بلغت الحد الأدنى.")
        if not insights: insights.append("لم تظهر إشارة تحذير ضمن المؤشرات المتاحة.")
        lines.append("نقاط تستحق الانتباه: " + " ".join(insights))
        lines.append("المصدر: سجلات الموردين وRFQ والعروض وأوامر الشراء والمخزون الخاصة بهذه الشركة.")
    return {"answer": "\\n".join(lines), "source": "company_procurement_overview"}


def _is_overview_request(message: str) -> bool:
    q = (message or "").casefold()
    return _contains(q, (
        "overview", "executive summary", "procurement summary", "procurement health",
        "dashboard", "overall status", "risk overview", "تحليل شامل", "ملخص المشتريات",
        "نظرة عامة", "حالة المشتريات", "تقرير المشتريات", "ملخص شامل",
        "vue d'ensemble", "synthèse des achats", "tableau de bord", "état des achats",
    ))



def _price_intelligence_answer(db, company_id: str, message: str, language: str):
    """Compare only recorded quote lines, scoped to this tenant and same unit/currency."""
    from app.procurement.models import ProcurementQuotationItem, ProcurementRFQItem
    rows = db.execute(
        select(ProcurementQuotationItem, ProcurementQuotation, ProcurementRFQItem, ProcurementSupplier)
        .join(ProcurementQuotation, ProcurementQuotation.id == ProcurementQuotationItem.quotation_id)
        .join(ProcurementRFQSupplier, ProcurementRFQSupplier.id == ProcurementQuotation.rfq_supplier_id)
        .join(ProcurementRFQ, ProcurementRFQ.id == ProcurementRFQSupplier.rfq_id)
        .join(ProcurementSupplier, ProcurementSupplier.id == ProcurementRFQSupplier.supplier_id)
        .where(ProcurementRFQ.company_id == company_id)
        .order_by(ProcurementQuotation.received_at.desc()).limit(500)
    ).all()
    stop = {"the","for","and","show","compare","historical","history","prices","price","benchmark","negotiate","negotiation","analyse","analyze","our","latest","supplier","suppliers","سعر","الأسعار","السعر","تاريخية","التاريخية","قارن","تحليل","حلل","تفاوض","الموردين","المورد","prix","historiques","historique","comparer","analyse","négocier"}
    tokens = [t for t in re.findall(r"[a-zA-Z0-9\u0600-\u06FF]+", (message or "").casefold()) if len(t)>2 and t not in stop]
    grouped = defaultdict(list)
    for line, quote, rfq_item, supplier in rows:
        desc = (line.quoted_description or rfq_item.item_description or "").strip()
        if tokens and not any(t in desc.casefold() for t in tokens): continue
        key = (re.sub(r"\\s+", " ", desc.casefold()), (line.unit or "").casefold(), (line.currency or quote.currency or "").upper())
        grouped[key].append((float(line.unit_price), supplier.name, quote.received_at, desc))
    if not grouped:
        msg = ("No matching historical unit-price records were found. No benchmark was invented." if language=="en" else "Aucun historique de prix correspondant n'est enregistré ; aucun prix de référence n'a été inventé." if language=="fr" else "لا توجد سجلات أسعار تاريخية مطابقة؛ لم يتم اختلاق أي سعر مرجعي.")
        return {"answer": msg, "source":"company_quotation_history"}
    chosen = sorted(grouped.values(), key=lambda x:(len(x),max((r[2] for r in x if r[2]),default=datetime.min)), reverse=True)[:5]
    out = []
    for values in chosen:
        prices=sorted(v[0] for v in values); n=len(prices)
        median=prices[n//2] if n%2 else (prices[n//2-1]+prices[n//2])/2
        old=min(values,key=lambda v:v[2] or datetime.min); new=max(values,key=lambda v:v[2] or datetime.min)
        delta=((new[0]-old[0])/old[0]*100) if old[0] else None
        desc=new[3]; unit=next((k[1] for k,v in grouped.items() if v is values),"")
        currency=next((k[2] for k,v in grouped.items() if v is values),"")
        if language=="en":
            out.append(f"{desc} ({currency}/{unit}): {n} observations; low {prices[0]:g}, median {median:g}, high {prices[-1]:g}; latest {new[0]:g} from {new[1]}." + (f" Change oldest-to-newest: {delta:+.1f}%." if delta is not None and n>1 else ""))
        elif language=="fr":
            out.append(f"{desc} ({currency}/{unit}) : {n} observations ; min. {prices[0]:g}, médiane {median:g}, max. {prices[-1]:g} ; dernière offre {new[0]:g} de {new[1]}." + (f" Variation : {delta:+.1f}%." if delta is not None and n>1 else ""))
        else:
            out.append(f"{desc} ({currency}/{unit}): عدد الملاحظات {n}؛ الأدنى {prices[0]:g}، الوسيط {median:g}، الأعلى {prices[-1]:g}؛ أحدث سعر {new[0]:g} من {new[1]}." + (f" التغير من الأقدم للأحدث: {delta:+.1f}%." if delta is not None and n>1 else ""))
    advice = ("Use the median as a discussion reference; verify specifications, quantity, dates and delivery terms before negotiating." if language=="en" else "Utilisez la médiane comme repère et vérifiez les spécifications, quantités et conditions avant négociation." if language=="fr" else "استخدم السعر الوسيط كمرجع تفاوضي، وتحقق من تطابق المواصفات والكميات وشروط التسليم أولاً.")
    out.append(advice)
    out.append("Source: company quotation line-item history." if language=="en" else "Source : historique des lignes de devis de cette entreprise." if language=="fr" else "المصدر: سجل بنود عروض الأسعار الخاص بهذه الشركة.")
    return {"answer":"\\n".join(out),"source":"company_quotation_history"}


def _supplier_responsiveness_answer(db, company_id: str, language: str):
    """Report invitation response metrics, not unsupported quality/delivery ratings."""
    rows=db.execute(
        select(ProcurementSupplier.name, func.count(ProcurementRFQSupplier.id),
               func.sum(case((ProcurementRFQSupplier.responded_at.is_not(None),1),else_=0)),
               func.count(ProcurementQuotation.id), func.avg(ProcurementQuotation.delivery_days))
        .join(ProcurementRFQSupplier,ProcurementRFQSupplier.supplier_id==ProcurementSupplier.id)
        .join(ProcurementRFQ,ProcurementRFQ.id==ProcurementRFQSupplier.rfq_id)
        .outerjoin(ProcurementQuotation,ProcurementQuotation.rfq_supplier_id==ProcurementRFQSupplier.id)
        .where(ProcurementSupplier.company_id==company_id,ProcurementRFQ.company_id==company_id)
        .group_by(ProcurementSupplier.id,ProcurementSupplier.name).order_by(ProcurementSupplier.name).limit(100)
    ).all()
    if not rows:
        return {"answer":"No supplier invitation history is recorded." if language=="en" else "Aucun historique d'invitation fournisseur n'est enregistré." if language=="fr" else "لا توجد سجلات تاريخية لدعوات الموردين.","source":"company_supplier_responsiveness"}
    rows=sorted(rows,key=lambda r:((int(r[2] or 0)/int(r[1])) if r[1] else 0,int(r[3] or 0)),reverse=True)
    out=["RFQ invitation responsiveness only — this is not a product-quality or on-time-delivery score." if language=="en" else "Réactivité aux invitations RFQ uniquement — ce n'est pas une note de qualité ni de ponctualité." if language=="fr" else "مؤشر استجابة لدعوات RFQ فقط — وليس تقييماً لجودة المنتج أو الالتزام الفعلي بالتسليم."]
    for name,invited,responded,quotes,avg_days in rows[:10]:
        rate=(int(responded or 0)/int(invited)*100) if invited else 0
        out.append(f"{name}: {int(responded or 0)}/{int(invited)} responses ({rate:.0f}%), {int(quotes or 0)} quotations; " + (f"stated average lead time {float(avg_days):.1f} days." if avg_days is not None else "lead time not recorded."))
    out.append("Source: company RFQ invitation and quotation records.")
    return {"answer":"\\n".join(out),"source":"company_supplier_responsiveness"}

def operational_answer(db, company_id: str, role: str, message: str, language: str):
    """Answer only supported operational intents using tenant-filtered ORM queries.

    Returns None for non-operational questions. This function never accepts SQL,
    model names, table names, or arbitrary filters from the caller.
    """
    q = (message or "").casefold()
    price_terms = ("historical price", "price history", "price benchmark", "compare prices", "negotiate", "negotiation", "historical prices", "تحليل الأسعار", "الأسعار التاريخية", "قارن الأسعار", "تفاوض", "التفاوض", "prix historique", "prix historiques", "comparer les prix", "négociation")
    supplier_terms = ("supplier performance", "supplier responsiveness", "supplier response rate", "supplier score", "أداء الموردين", "تقييم الموردين", "استجابة الموردين", "performance fournisseur", "réactivité fournisseur")
    if _contains(q, price_terms):
        if role not in PROCUREMENT_ROLES:
            return {"answer": "Not authorized." if language == "en" else "Accès non autorisé." if language == "fr" else "غير مصرح لك بالاطلاع على هذه البيانات.", "source": "role_policy"}
        return _price_intelligence_answer(db, company_id, message, language)
    if _contains(q, supplier_terms):
        if role not in PROCUREMENT_ROLES:
            return {"answer": "Not authorized." if language == "en" else "Accès non autorisé." if language == "fr" else "غير مصرح لك بالاطلاع على هذه البيانات.", "source": "role_policy"}
        return _supplier_responsiveness_answer(db, company_id, language)

    if _is_overview_request(q):
        if role not in PROCUREMENT_ROLES:
            if language == "fr":
                return {"answer": "Votre rôle ne permet pas de consulter les indicateurs opérationnels des achats.", "source": "role_policy"}
            if language == "en":
                return {"answer": "Your role is not authorized to view procurement operational metrics.", "source": "role_policy"}
            return {"answer": "دورك لا يسمح بالاطلاع على المؤشرات التشغيلية للمشتريات.", "source": "role_policy"}
        return _overview_answer(db, company_id, language)
    supplier_terms = ("supplier", "suppliers", "vendor", "vendors", "مورد", "الموردين", "المورد", "fournisseur", "fournisseurs")
    rfq_terms = ("rfq", "request for quotation", "requests for quotation", "طلب عرض", "طلبات عروض", "appel d'offres")
    quotation_terms = ("quotation", "quotations", "quote", "quotes", "عرض سعر", "عروض الأسعار", "devis")
    po_terms = ("purchase order", "purchase orders", " po ", "أمر شراء", "أوامر الشراء", "bon de commande")
    stock_terms = ("inventory", "stock", "warehouse", "المخزون", "المستودع", "المستودعات", "stock")

    intent = None
    if _contains(q, po_terms):
        intent = "purchase_orders"
    elif _contains(q, rfq_terms):
        intent = "rfqs"
    elif _contains(q, quotation_terms):
        intent = "quotations"
    elif _contains(q, supplier_terms):
        intent = "suppliers"
    elif _contains(q, stock_terms):
        intent = "inventory"
    if intent is None:
        return None

    if role not in PROCUREMENT_ROLES:
        if language == "fr":
            return {"answer": "Votre rôle actuel ne permet pas de consulter les données opérationnelles des achats. Contactez le responsable des achats.", "source": "role_policy"}
        if language == "en":
            return {"answer": "Your current role is not authorized to view procurement operational data. Contact your procurement manager.", "source": "role_policy"}
        return {"answer": "دورك الحالي لا يسمح بالاطلاع على البيانات التشغيلية للمشتريات. يرجى التواصل مع مدير المشتريات.", "source": "role_policy"}

    if intent == "suppliers":
        total = db.scalar(select(func.count(ProcurementSupplier.id)).where(
            ProcurementSupplier.company_id == company_id,
            ProcurementSupplier.is_active.is_(True),
        )) or 0
        if language == "fr":
            answer = f"Fournisseurs actifs enregistrés : {total}. Source : registre des fournisseurs de cette entreprise."
        elif language == "en":
            answer = f"Active suppliers registered: {total}. Source: this company's supplier register."
        else:
            answer = f"عدد الموردين النشطين المسجلين: {total}. المصدر: سجل الموردين الخاص بهذه الشركة."
        return {"answer": answer, "source": "procurement_suppliers"}

    if intent == "rfqs":
        rows = db.execute(select(ProcurementRFQ.status, func.count(ProcurementRFQ.id))
            .where(ProcurementRFQ.company_id == company_id)
            .group_by(ProcurementRFQ.status)).all()
        counts = {str(status or "unknown"): int(count) for status, count in rows}
        total = sum(counts.values())
        details = ", ".join(f"{key}: {value}" for key, value in sorted(counts.items())) or "none"
        if language == "fr":
            answer = f"Demandes de prix (RFQ) : {total} au total. Répartition par statut : {details}. Source : registre RFQ de cette entreprise."
        elif language == "en":
            answer = f"RFQs: {total} total. Status breakdown: {details}. Source: this company's RFQ register."
        else:
            answer = f"طلبات عروض الأسعار (RFQ): {total} إجمالاً. التوزيع حسب الحالة: {details}. المصدر: سجل RFQ الخاص بهذه الشركة."
        return {"answer": answer, "source": "procurement_rfqs"}

    if intent == "quotations":
        total = db.scalar(
            select(func.count(ProcurementQuotation.id))
            .join(ProcurementRFQSupplier, ProcurementRFQSupplier.id == ProcurementQuotation.rfq_supplier_id)
            .join(ProcurementRFQ, ProcurementRFQ.id == ProcurementRFQSupplier.rfq_id)
            .where(ProcurementRFQ.company_id == company_id)
        ) or 0
        if language == "fr":
            answer = f"Offres fournisseurs reçues : {total}. Le décompte est limité aux RFQ de cette entreprise. Source : registre des offres."
        elif language == "en":
            answer = f"Supplier quotations received: {total}. The count is limited to this company's RFQs. Source: quotation register."
        else:
            answer = f"عدد عروض الأسعار المستلمة: {total}. تم حصر العدد في طلبات RFQ التابعة لهذه الشركة. المصدر: سجل عروض الأسعار."
        return {"answer": answer, "source": "procurement_quotations"}

    if intent == "purchase_orders":
        # Importing this module also registers the PO models with SQLAlchemy metadata.
        from app.procurement.purchase_orders import PurchaseOrder
        rows = db.execute(select(PurchaseOrder.status, func.count(PurchaseOrder.id))
            .where(PurchaseOrder.company_id == company_id)
            .group_by(PurchaseOrder.status)).all()
        counts = {str(status or "unknown"): int(count) for status, count in rows}
        total = sum(counts.values())
        details = ", ".join(f"{key}: {value}" for key, value in sorted(counts.items())) or "none"
        if language == "fr":
            answer = f"Bons de commande : {total} au total. Répartition par statut : {details}. Source : registre des bons de commande de cette entreprise."
        elif language == "en":
            answer = f"Purchase orders: {total} total. Status breakdown: {details}. Source: this company's purchase-order register."
        else:
            answer = f"أوامر الشراء: {total} إجمالاً. التوزيع حسب الحالة: {details}. المصدر: سجل أوامر الشراء الخاص بهذه الشركة."
        return {"answer": answer, "source": "procurement_purchase_orders"}

    if intent == "inventory":
        from app.procurement.inventory_models import InventoryBalance, InventoryItem
        items = db.scalars(select(InventoryItem).where(
            InventoryItem.company_id == company_id,
            InventoryItem.is_active.is_(True),
        ).order_by(InventoryItem.name.asc()).limit(1000)).all()
        balances = db.execute(select(InventoryBalance.item_id, func.sum(InventoryBalance.quantity))
            .where(InventoryBalance.company_id == company_id)
            .group_by(InventoryBalance.item_id)).all()
        quantity_by_item = {item_id: float(quantity or 0) for item_id, quantity in balances}
        low = []
        for item in items:
            on_hand = quantity_by_item.get(item.id, 0.0)
            minimum = float(item.minimum_stock or 0)
            if on_hand <= minimum:
                low.append((item.name, on_hand, minimum, item.unit))
        if language == "fr":
            answer = f"Articles actifs en stock : {len(items)}. Articles au seuil minimum ou en dessous : {len(low)}. Source : articles et soldes d'inventaire de cette entreprise."
        elif language == "en":
            answer = f"Active inventory items: {len(items)}. Items at or below minimum stock: {len(low)}. Source: this company's inventory items and balances."
        else:
            answer = f"عدد أصناف المخزون النشطة: {len(items)}. الأصناف عند الحد الأدنى أو دونه: {len(low)}. المصدر: أصناف وأرصدة مخزون هذه الشركة."
        if low:
            sample = "; ".join(f"{name}: {qty:g} {unit} (minimum {minimum:g})" for name, qty, minimum, unit in low[:8])
            answer += (" Articles concernés : " if language == "fr" else " Affected items: " if language == "en" else " الأصناف المعنية: ") + sample
        return {"answer": answer, "source": "inventory_items_and_balances"}

    return None
