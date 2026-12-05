import { NOVA_COMMON_TRANSLATIONS, NOVA_MODULE_TITLES } from "./i18n/common.js";
import { useEffect, useMemo, useState } from "react";
import { ArrowUpRight, RefreshCw, ShoppingCart, Bot, Boxes, FileText, Plus, AlertCircle } from "lucide-react";
import { getAgentControl, getAccountsInvoices } from "./services/api";
import { getManualPurchaseOrders } from "./services/manualPurchaseOrders";

const copy = {
  ar: { title:"نظرة عامة", subtitle:"ملخص حي لعمليات المشتريات في شركتك", orders:"أوامر الشراء", agents:"حالة الوكلاء", inventory:"المخزون", payables:"فواتير الحسابات", quick:"إجراءات سريعة", newPO:"إنشاء أمر شراء", tasks:"إدارة الموظفين", upload:"إدارة المخزون", show:"عرض الكل", loading:"جارٍ تحميل بيانات الشركة…", empty:"لا توجد سجلات حالياً", retry:"تحديث", error:"تعذر تحميل بعض بيانات اللوحة", due:"تاريخ الاحتياج", supplier:"المورد", status:"الحالة", request:"الطلب", count:"سجل", noData:"لا توجد بيانات متاحة" },
  en: { title:"Dashboard", subtitle:"Live overview of your company's procurement operations", orders:"Purchase orders", agents:"Agent status", inventory:"Inventory", payables:"Accounts payable", quick:"Quick actions", newPO:"Create purchase order", tasks:"Manage employees", upload:"Open inventory", show:"Show all", loading:"Loading company data…", empty:"No records yet", retry:"Refresh", error:"Some dashboard data could not be loaded", due:"Required date", supplier:"Supplier", status:"Status", request:"Request", count:"records", noData:"No data available" },
  fr: { title:"Tableau de bord", subtitle:"Vue en direct des achats de votre entreprise", orders:"Bons de commande", agents:"État des agents", inventory:"Stocks", payables:"Comptabilité fournisseurs", quick:"Actions rapides", newPO:"Créer un bon de commande", tasks:"Gérer les employés", upload:"Ouvrir le stock", show:"Tout afficher", loading:"Chargement des données…", empty:"Aucun enregistrement", retry:"Actualiser", error:"Certaines données n'ont pas pu être chargées", due:"Date requise", supplier:"Fournisseur", status:"Statut", request:"Demande", count:"enregistrements", noData:"Aucune donnée" }
};

function rows(value) { return Array.isArray(value) ? value : Array.isArray(value?.items) ? value.items : Array.isArray(value?.data) ? value.data : []; }
function label(value) { return value ?? "—"; }
function statusText(item) { return item?.status || item?.request_status || item?.po_status || item?.approval_status || "—"; }

export default function DashboardOverview({ company, language="ar", onNavigate }) {
  const t = { ...copy.en, ...(NOVA_COMMON_TRANSLATIONS[language] || {}), ...(copy[language] || {}) };
  const rtl = ["ar", "fa", "ur", "ps", "he"].includes(language);
  const [data,setData] = useState({orders:[],agents:[],invoices:[]});
  const [loading,setLoading] = useState(true);
  const [error,setError] = useState("");
  async function load() {
    if (!company?.id) return;
    setLoading(true); setError("");
    const results = await Promise.allSettled([
      getManualPurchaseOrders(company.id),
      getAgentControl(company.id),
      getAccountsInvoices(company.id)
    ]);
    setData({
      orders: results[0].status==="fulfilled" ? rows(results[0].value) : [],
      agents: results[1].status==="fulfilled" ? rows(results[1].value?.agents) : [],
      invoices: results[2].status==="fulfilled" ? rows(results[2].value) : []
    });
    if (results.some(x=>x.status==="rejected")) setError(t.error);
    setLoading(false);
  }
  useEffect(()=>{load();},[company?.id]);
  const total = useMemo(()=>data.orders.reduce((sum,x)=>sum+Number(x.total_amount||x.total||x.grand_total||0),0),[data.orders]);
  const agentActive = data.agents.filter(x=>!["not_reported","not_run","not_configured"].includes(x.status)).length;
  const overdue = data.invoices.filter(x=>String(x.status||"").toLowerCase().includes("overdue")).length;
  const dateOf = x => x.required_date || x.delivery_date || x.expected_delivery_date || x.created_at;
  const orderNo = x => x.po_number || x.order_number || x.reference || x.id;
  const supplier = x => x.supplier_name || x.supplier?.name || x.vendor_name || x.supplier || "—";
  return <div className="nova-dashboard" dir={rtl?"rtl":"ltr"}>
    <div className="nova-dash-heading"><div><h1>{(NOVA_MODULE_TITLES[language]?.dashboard || t.title)}</h1><p>{t.subtitle}</p></div><button className="nova-dash-refresh" onClick={load} disabled={loading}><RefreshCw size={15}/>{t.retry}</button></div>
    {error && <div className="nova-dash-error" role="status"><AlertCircle size={16}/>{t.error}</div>}
    {loading ? <div className="nova-dash-loading"><span className="nova-dash-spinner"/>{t.loading}</div> : <>
      <div className="nova-dash-grid">
        <section className="nova-dash-card nova-dash-main-card"><div className="nova-dash-card-head"><span>{t.orders}</span><ShoppingCart size={18}/></div><strong className="nova-dash-total">{total.toLocaleString(undefined,{maximumFractionDigits:2})} {company.currency||"AED"}</strong><div className="nova-dash-sub">{data.orders.length} {t.count}</div><div className="nova-dash-list-head"><b>{t.due}</b><b>PO #</b><b>{t.supplier}</b><b>{t.status}</b></div>{data.orders.slice(0,10).map((x,i)=><div className="nova-dash-row" key={x.id||i}><span>{label(dateOf(x))=== "—" ? "—" : new Date(dateOf(x)).toLocaleDateString()}</span><button className="nova-dash-link" onClick={()=>onNavigate("purchaseOrders")}>{label(orderNo(x))}</button><span>{supplier(x)}</span><em>{statusText(x)}</em></div>)}{!data.orders.length&&<p className="nova-dash-empty">{t.empty}</p>}<button className="nova-dash-show" onClick={()=>onNavigate("purchaseOrders")}>{t.show} <ArrowUpRight size={14}/></button></section>
        
        <section className="nova-dash-card"><div className="nova-dash-card-head"><span>{t.agents}</span><Bot size={18}/></div><strong className="nova-dash-total">{agentActive}/6</strong><div className="nova-dash-sub">{t.agents}</div><div className="nova-dash-agent-list">{data.agents.map(a=><div key={a.agent_key}><span>{a.name}</span><em>{a.status_detail||a.status||t.noData}</em></div>)}</div><button className="nova-dash-show" onClick={()=>onNavigate("agents")}>{t.show} <ArrowUpRight size={14}/></button></section>
        <section className="nova-dash-card"><div className="nova-dash-card-head"><span>{t.payables}</span><FileText size={18}/></div><strong className="nova-dash-total">{data.invoices.length}</strong><div className="nova-dash-sub">{overdue} overdue</div><button className="nova-dash-show" onClick={()=>onNavigate("accounts")}>{t.show} <ArrowUpRight size={14}/></button></section>
      </div>
      <aside className="nova-dash-quick"><h3>{t.quick}</h3><button onClick={()=>onNavigate("purchaseOrders")}><Plus size={16}/>{t.newPO}</button><button onClick={()=>onNavigate("employees")}><Plus size={16}/>{t.tasks}</button><button onClick={()=>onNavigate("inventory")}><Boxes size={16}/>{t.upload}</button></aside>
    </>}
  </div>;
}
