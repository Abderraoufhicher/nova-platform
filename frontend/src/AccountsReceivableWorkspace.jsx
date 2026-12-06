import React, { useCallback, useEffect, useState } from "react";
import {
  getARCustomers, createARCustomer, getARInvoices, createARInvoice,
  issueARInvoice, getARPayments, createARPayment, getARAging,
} from "./services/api";

const labels = {
  ar: {
    title:"العملاء والذمم المدينة", subtitle:"إدارة العملاء وفواتير المبيعات والتحصيل وأعمار الديون",
    customers:"العملاء", invoices:"فواتير المبيعات", receipts:"التحصيلات", aging:"أعمار الديون",
    code:"رمز العميل", name:"اسم العميل", email:"البريد الإلكتروني", phone:"الهاتف", addCustomer:"إضافة عميل",
    invoiceNo:"رقم الفاتورة", customer:"العميل", date:"تاريخ الفاتورة", due:"تاريخ الاستحقاق", currency:"العملة",
    description:"وصف البند", qty:"الكمية", unit:"الوحدة", price:"سعر الوحدة", tax:"الضريبة", createInvoice:"إنشاء مسودة فاتورة",
    issue:"إصدار الفاتورة وإنشاء قيد مسودة", amount:"المبلغ", reference:"مرجع التحصيل", record:"تسجيل التحصيل",
    status:"الحالة", total:"الإجمالي", outstanding:"المتبقي", paid:"المدفوع", refresh:"تحديث",
    noCustomers:"لا يوجد عملاء", noInvoices:"لا توجد فواتير", noPayments:"لا توجد تحصيلات",
    draft:"مسودة", pending_post:"بانتظار ترحيل القيد", posted:"مرحّلة", void:"ملغاة",
    current:"غير مستحقة", "1_30":"1–30 يوم", "31_60":"31–60 يوم", "61_90":"61–90 يوم", over_90:"أكثر من 90 يوم",
    glNote:"الإصدار والتحصيل ينشئان قيوداً مسودة. يجب مراجعتها وترحيلها من دفتر الأستاذ العام قبل تحديث رصيد العميل.",
    success:"تم الحفظ", error:"تعذر تنفيذ العملية", chooseCustomer:"اختر العميل", chooseInvoice:"اختر فاتورة مرحلة",
  },
  en: {
    title:"Customers & Receivables", subtitle:"Manage customers, sales invoices, receipts and receivables aging",
    customers:"Customers", invoices:"Sales invoices", receipts:"Receipts", aging:"Receivables aging",
    code:"Customer code", name:"Customer name", email:"Email", phone:"Phone", addCustomer:"Add customer",
    invoiceNo:"Invoice number", customer:"Customer", date:"Invoice date", due:"Due date", currency:"Currency",
    description:"Line description", qty:"Quantity", unit:"Unit", price:"Unit price", tax:"Tax", createInvoice:"Create draft invoice",
    issue:"Issue invoice / create draft journal", amount:"Amount", reference:"Receipt reference", record:"Record receipt",
    status:"Status", total:"Total", outstanding:"Outstanding", paid:"Paid", refresh:"Refresh",
    noCustomers:"No customers", noInvoices:"No invoices", noPayments:"No receipts",
    draft:"Draft", pending_post:"Awaiting journal posting", posted:"Posted", void:"Void",
    current:"Current", "1_30":"1–30 days", "31_60":"31–60 days", "61_90":"61–90 days", over_90:"Over 90 days",
    glNote:"Issuing invoices and recording receipts creates draft journals. Review and post them in General Ledger before customer balances update.",
    success:"Saved", error:"Could not complete the operation", chooseCustomer:"Select customer", chooseInvoice:"Select a posted invoice",
  },
  fr: {
    title:"Clients et comptes clients", subtitle:"Gérer les clients, factures de vente, encaissements et échéances",
    customers:"Clients", invoices:"Factures de vente", receipts:"Encaissements", aging:"Balance âgée",
    code:"Code client", name:"Nom du client", email:"E-mail", phone:"Téléphone", addCustomer:"Ajouter un client",
    invoiceNo:"Numéro de facture", customer:"Client", date:"Date de facture", due:"Échéance", currency:"Devise",
    description:"Désignation", qty:"Quantité", unit:"Unité", price:"Prix unitaire", tax:"Taxe", createInvoice:"Créer un brouillon",
    issue:"Émettre / créer l'écriture brouillon", amount:"Montant", reference:"Référence", record:"Enregistrer",
    status:"Statut", total:"Total", outstanding:"Solde dû", paid:"Payé", refresh:"Actualiser",
    noCustomers:"Aucun client", noInvoices:"Aucune facture", noPayments:"Aucun encaissement",
    draft:"Brouillon", pending_post:"En attente de comptabilisation", posted:"Comptabilisée", void:"Annulée",
    current:"Non échue", "1_30":"1–30 jours", "31_60":"31–60 jours", "61_90":"61–90 jours", over_90:"Plus de 90 jours",
    glNote:"L'émission et l'encaissement créent des écritures brouillon. Elles doivent être vérifiées et comptabilisées dans le grand livre.",
    success:"Enregistré", error:"Opération impossible", chooseCustomer:"Choisir un client", chooseInvoice:"Choisir une facture comptabilisée",
  },
};

export default function AccountsReceivableWorkspace({ company, language = "en" }) {
  const t = labels[language] || labels.en;
  const [customers, setCustomers] = useState([]);
  const [invoices, setInvoices] = useState([]);
  const [payments, setPayments] = useState([]);
  const [aging, setAging] = useState({ totals: [], invoices: [] });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [customer, setCustomer] = useState({ customer_code:"", name:"", email:"", phone:"" });
  const [invoice, setInvoice] = useState({
    customer_id:"", invoice_number:"", invoice_date:new Date().toISOString().slice(0,10),
    due_date:"", currency:company?.currency || "AED", exchange_rate:"1",
    notes:"", lines:[{ description:"", quantity:"1", unit:"pcs", unit_price:"0", tax_amount:"0" }],
  });
  const [payment, setPayment] = useState({ customer_id:"", invoice_id:"", payment_reference:"", payment_date:new Date().toISOString().slice(0,10), currency:company?.currency || "AED", exchange_rate:"1", amount:"" });

  const refresh = useCallback(async () => {
    if (!company?.id) return;
    setBusy(true); setError("");
    try {
      const [c, i, p, a] = await Promise.all([
        getARCustomers(company.id), getARInvoices(company.id), getARPayments(company.id), getARAging(company.id),
      ]);
      setCustomers(c || []); setInvoices(i || []); setPayments(p || []); setAging(a || {totals:[],invoices:[]});
    } catch (e) { setError(e.message || t.error); }
    finally { setBusy(false); }
  }, [company?.id, t.error]);

  useEffect(() => { refresh(); }, [refresh]);

  const run = async (fn) => {
    setBusy(true); setError(""); setNotice("");
    try { const result = await fn(); setNotice(result?.message || t.success); await refresh(); return result; }
    catch (e) { setError(e.message || t.error); return null; }
    finally { setBusy(false); }
  };

  const updateLine = (key, value) => setInvoice(v => ({...v, lines:v.lines.map((line,i)=>i===0?{...line,[key]:value}:line)}));

  return (
    <section className="nova-module-card" style={{display:"grid",gap:18}}>
      <header style={{display:"flex",justifyContent:"space-between",gap:12,alignItems:"center",flexWrap:"wrap"}}>
        <div><h2>{t.title}</h2><p>{t.subtitle}</p></div>
        <button type="button" onClick={refresh} disabled={busy}>{t.refresh}</button>
      </header>
      <p className="nova-muted" style={{padding:12,borderRadius:10,background:"var(--surface-muted,rgba(120,120,120,.08))"}}>{t.glNote}</p>
      {error && <p role="alert" style={{color:"var(--danger,#b42318)"}}>{error}</p>}
      {notice && <p role="status" style={{color:"var(--success,#16803c)"}}>{notice}</p>}

      <div className="nova-card" style={{padding:16}}>
        <h3>{t.customers}</h3>
        <form onSubmit={e=>{e.preventDefault();run(()=>createARCustomer(company.id,customer)).then(r=>{if(r)setCustomer({customer_code:"",name:"",email:"",phone:""});});}} style={{display:"grid",gridTemplateColumns:"repeat(auto-fit,minmax(150px,1fr))",gap:8}}>
          <input required placeholder={t.code} value={customer.customer_code} onChange={e=>setCustomer(v=>({...v,customer_code:e.target.value}))}/>
          <input required placeholder={t.name} value={customer.name} onChange={e=>setCustomer(v=>({...v,name:e.target.value}))}/>
          <input type="email" placeholder={t.email} value={customer.email} onChange={e=>setCustomer(v=>({...v,email:e.target.value}))}/>
          <input placeholder={t.phone} value={customer.phone} onChange={e=>setCustomer(v=>({...v,phone:e.target.value}))}/>
          <button disabled={busy} type="submit">{t.addCustomer}</button>
        </form>
        <div style={{overflowX:"auto",marginTop:12}}><table style={{width:"100%"}}><thead><tr><th>{t.code}</th><th>{t.name}</th><th>{t.email}</th><th>{t.phone}</th></tr></thead><tbody>
          {customers.map(x=><tr key={x.id}><td>{x.customer_code}</td><td>{x.name}</td><td>{x.email || "—"}</td><td>{x.phone || "—"}</td></tr>)}
          {!customers.length && <tr><td colSpan="4">{t.noCustomers}</td></tr>}
        </tbody></table></div>
      </div>

      <div className="nova-card" style={{padding:16}}>
        <h3>{t.invoices}</h3>
        <form onSubmit={e=>{e.preventDefault();run(()=>createARInvoice(company.id,invoice)).then(r=>{if(r)setInvoice(v=>({...v,invoice_number:"",notes:"",lines:[{description:"",quantity:"1",unit:"pcs",unit_price:"0",tax_amount:"0"}]}));});}} style={{display:"grid",gridTemplateColumns:"repeat(auto-fit,minmax(150px,1fr))",gap:8}}>
          <select required value={invoice.customer_id} onChange={e=>setInvoice(v=>({...v,customer_id:e.target.value}))}><option value="">{t.chooseCustomer}</option>{customers.filter(x=>x.status==="active").map(x=><option key={x.id} value={x.id}>{x.customer_code} — {x.name}</option>)}</select>
          <input required placeholder={t.invoiceNo} value={invoice.invoice_number} onChange={e=>setInvoice(v=>({...v,invoice_number:e.target.value}))}/>
          <input required type="date" aria-label={t.date} value={invoice.invoice_date} onChange={e=>setInvoice(v=>({...v,invoice_date:e.target.value}))}/>
          <input type="date" aria-label={t.due} value={invoice.due_date} onChange={e=>setInvoice(v=>({...v,due_date:e.target.value}))}/>
          <input required maxLength="3" placeholder={t.currency} value={invoice.currency} onChange={e=>setInvoice(v=>({...v,currency:e.target.value.toUpperCase()}))}/>
          <input required placeholder={t.description} value={invoice.lines[0].description} onChange={e=>updateLine("description",e.target.value)}/>
          <input required type="number" min="0.0001" step="0.0001" aria-label={t.qty} value={invoice.lines[0].quantity} onChange={e=>updateLine("quantity",e.target.value)}/>
          <input required placeholder={t.unit} value={invoice.lines[0].unit} onChange={e=>updateLine("unit",e.target.value)}/>
          <input required type="number" min="0" step="0.0001" aria-label={t.price} value={invoice.lines[0].unit_price} onChange={e=>updateLine("unit_price",e.target.value)}/>
          <input type="number" min="0" step="0.0001" aria-label={t.tax} value={invoice.lines[0].tax_amount} onChange={e=>updateLine("tax_amount",e.target.value)}/>
          <button type="submit" disabled={busy || !customers.length}>{t.createInvoice}</button>
        </form>
        <div style={{overflowX:"auto",marginTop:12}}><table style={{width:"100%"}}><thead><tr><th>{t.invoiceNo}</th><th>{t.customer}</th><th>{t.date}</th><th>{t.total}</th><th>{t.outstanding}</th><th>{t.status}</th><th></th></tr></thead><tbody>
          {invoices.map(x=><tr key={x.id}><td>{x.invoice_number}</td><td>{customers.find(c=>c.id===x.customer_id)?.name || "—"}</td><td>{x.invoice_date}</td><td>{x.total_amount} {x.currency}</td><td>{x.outstanding_amount} {x.currency}</td><td>{t[x.status] || x.status}</td><td>{x.status==="draft" && <button type="button" disabled={busy} onClick={()=>run(()=>issueARInvoice(company.id,x.id))}>{t.issue}</button>}</td></tr>)}
          {!invoices.length && <tr><td colSpan="7">{t.noInvoices}</td></tr>}
        </tbody></table></div>
      </div>

      <div className="nova-card" style={{padding:16}}>
        <h3>{t.receipts}</h3>
        <form onSubmit={e=>{e.preventDefault();run(()=>createARPayment(company.id,{payment_reference:payment.payment_reference,customer_id:payment.customer_id,payment_date:payment.payment_date,currency:payment.currency,exchange_rate:payment.exchange_rate,amount:payment.amount,allocations:[{invoice_id:payment.invoice_id,amount:payment.amount}]})).then(r=>{if(r)setPayment(v=>({...v,payment_reference:"",amount:""}));});}} style={{display:"grid",gridTemplateColumns:"repeat(auto-fit,minmax(150px,1fr))",gap:8}}>
          <select required value={payment.customer_id} onChange={e=>setPayment(v=>({...v,customer_id:e.target.value,invoice_id:""}))}><option value="">{t.chooseCustomer}</option>{customers.map(x=><option key={x.id} value={x.id}>{x.name}</option>)}</select>
          <select required value={payment.invoice_id} onChange={e=>{const x=invoices.find(i=>i.id===e.target.value);setPayment(v=>({...v,invoice_id:e.target.value,currency:x?.currency || v.currency,exchange_rate:x?.exchange_rate || "1",amount:x?.outstanding_amount || ""}));}}><option value="">{t.chooseInvoice}</option>{invoices.filter(x=>x.status==="posted" && x.customer_id===payment.customer_id && Number(x.outstanding_amount)>0).map(x=><option key={x.id} value={x.id}>{x.invoice_number} — {x.outstanding_amount} {x.currency}</option>)}</select>
          <input required placeholder={t.reference} value={payment.payment_reference} onChange={e=>setPayment(v=>({...v,payment_reference:e.target.value}))}/>
          <input required type="date" value={payment.payment_date} onChange={e=>setPayment(v=>({...v,payment_date:e.target.value}))}/>
          <input required type="number" min="0.0001" step="0.0001" placeholder={t.amount} value={payment.amount} onChange={e=>setPayment(v=>({...v,amount:e.target.value}))}/>
          <button type="submit" disabled={busy || !payment.invoice_id}>{t.record}</button>
        </form>
        <div style={{overflowX:"auto",marginTop:12}}><table style={{width:"100%"}}><thead><tr><th>{t.reference}</th><th>{t.date}</th><th>{t.amount}</th><th>{t.status}</th></tr></thead><tbody>
          {payments.map(x=><tr key={x.id}><td>{x.payment_reference}</td><td>{x.payment_date}</td><td>{x.amount} {x.currency}</td><td>{t[x.status] || x.status}</td></tr>)}
          {!payments.length && <tr><td colSpan="4">{t.noPayments}</td></tr>}
        </tbody></table></div>
      </div>

      <div className="nova-card" style={{padding:16}}>
        <h3>{t.aging}</h3>
        <div style={{display:"flex",gap:12,flexWrap:"wrap"}}>{aging.totals?.map(x=><div key={x.currency+x.bucket} style={{padding:10,border:"1px solid var(--border, #ddd)",borderRadius:10}}><strong>{t[x.bucket] || x.bucket}</strong><div>{x.amount} {x.currency}</div></div>)}</div>
        <div style={{overflowX:"auto",marginTop:12}}><table style={{width:"100%"}}><thead><tr><th>{t.invoiceNo}</th><th>{t.customer}</th><th>{t.due}</th><th>{t.outstanding}</th><th>{t.status}</th></tr></thead><tbody>
          {(aging.invoices || []).map(x=><tr key={x.invoice_id}><td>{x.invoice_number}</td><td>{x.customer_name}</td><td>{x.due_date}</td><td>{x.outstanding} {x.currency}</td><td>{t[x.bucket] || x.bucket}</td></tr>)}
        </tbody></table></div>
      </div>
    </section>
  );
}
