import React, { useCallback, useEffect, useState } from "react";
import {
  getBankAccounts, createBankAccount, getBankStatements, createBankStatement,
  getBankMatchCandidates, matchBankStatementLine, reconcileBankStatement,
  getLedgerAccounts,
} from "./services/api";

const copy = {
  ar:{title:"الحسابات البنكية والتسوية",sub:"ربط الحسابات البنكية بدفتر الأستاذ ومطابقة كشوف البنك مع القيود المرحلة",accounts:"الحسابات البنكية",addAccount:"إضافة حساب بنكي",code:"رمز الحساب",bank:"اسم البنك",display:"اسم تعريفي",last4:"آخر 4 أرقام (اختياري)",currency:"العملة",ledger:"حساب الأستاذ المرتبط",statements:"كشوف الحساب",newStatement:"إنشاء كشف بنكي",number:"رقم الكشف",start:"من تاريخ",end:"إلى تاريخ",opening:"الرصيد الافتتاحي",closing:"الرصيد الختامي",line:"معاملات كشف البنك",addLine:"إضافة معاملة",removeLine:"حذف",date:"تاريخ المعاملة",description:"الوصف",reference:"المرجع البنكي",direction:"الاتجاه",inflow:"إيداع / وارد",outflow:"سحب / صادر",amount:"المبلغ",create:"إنشاء",refresh:"تحديث",reconcile:"إتمام التسوية",match:"مطابقة",candidates:"القيود المتاحة للمطابقة",unmatched:"غير مطابق",matched:"مطابق",open:"مفتوح",reconciled:"تمت التسوية",noAccounts:"لا توجد حسابات بنكية",noStatements:"لا توجد كشوف",select:"اختر",success:"تم الحفظ",error:"تعذر تنفيذ العملية",currencyNote:"الإصدار الحالي يدعم الحسابات البنكية بعملة الشركة الأساسية فقط. لا يخزن رقم الحساب كاملاً، بل آخر أربعة أرقام فقط.",matchNote:"المطابقة تتم فقط مع قيود دفتر أستاذ مرحلة وبنفس المبلغ والاتجاه. لا تنشئ التسوية قيوداً محاسبية تلقائياً.",chooseStatement:"اختر كشفاً",ledgerEmpty:"لا توجد حسابات أصول مدينة نشطة."},
  en:{title:"Banking & Reconciliation",sub:"Link bank accounts to the general ledger and reconcile statements against posted entries",accounts:"Bank accounts",addAccount:"Add bank account",code:"Account code",bank:"Bank name",display:"Display name",last4:"Last 4 digits (optional)",currency:"Currency",ledger:"Linked GL account",statements:"Statements",newStatement:"Create bank statement",number:"Statement number",start:"Period start",end:"Period end",opening:"Opening balance",closing:"Closing balance",line:"Statement transactions",addLine:"Add transaction",removeLine:"Remove",date:"Transaction date",description:"Description",reference:"Bank reference",direction:"Direction",inflow:"Inflow / deposit",outflow:"Outflow / withdrawal",amount:"Amount",create:"Create",refresh:"Refresh",reconcile:"Complete reconciliation",match:"Match",candidates:"Available ledger matches",unmatched:"Unmatched",matched:"Matched",open:"Open",reconciled:"Reconciled",noAccounts:"No bank accounts",noStatements:"No statements",select:"Select",success:"Saved",error:"Could not complete operation",currencyNote:"This release supports bank accounts in the company's base currency only. Full account numbers are not stored; only the last four digits are retained.",matchNote:"Matching is limited to posted GL entries with the exact amount and direction. Reconciliation does not create accounting journals.",chooseStatement:"Choose a statement",ledgerEmpty:"No active debit-balance asset accounts."},
  fr:{title:"Banques et rapprochement",sub:"Lier les comptes bancaires au grand livre et rapprocher les relevés des écritures comptabilisées",accounts:"Comptes bancaires",addAccount:"Ajouter un compte",code:"Code du compte",bank:"Banque",display:"Nom d'affichage",last4:"4 derniers chiffres (facultatif)",currency:"Devise",ledger:"Compte du grand livre",statements:"Relevés",newStatement:"Créer un relevé",number:"Numéro du relevé",start:"Début",end:"Fin",opening:"Solde initial",closing:"Solde final",line:"Transactions du relevé",addLine:"Ajouter une transaction",removeLine:"Supprimer",date:"Date",description:"Description",reference:"Référence bancaire",direction:"Sens",inflow:"Entrée / dépôt",outflow:"Sortie / retrait",amount:"Montant",create:"Créer",refresh:"Actualiser",reconcile:"Terminer le rapprochement",match:"Rapprocher",candidates:"Écritures disponibles",unmatched:"Non rapproché",matched:"Rapproché",open:"Ouvert",reconciled:"Rapproché",noAccounts:"Aucun compte bancaire",noStatements:"Aucun relevé",select:"Choisir",success:"Enregistré",error:"Opération impossible",currencyNote:"Cette version prend en charge uniquement la devise de base de l'entreprise. Seuls les quatre derniers chiffres du compte sont conservés.",matchNote:"Le rapprochement utilise uniquement des écritures comptabilisées avec montant et sens exacts. Aucun journal n'est créé automatiquement.",chooseStatement:"Choisir un relevé",ledgerEmpty:"Aucun compte d'actif débiteur actif."}
};

export default function BankingWorkspace({company,language="en"}){
 const t=copy[language]||copy.en;
 const [accounts,setAccounts]=useState([]),[statements,setStatements]=useState([]),[ledger,setLedger]=useState([]),[selected,setSelected]=useState("");
 const [current,setCurrent]=useState(null),[candidates,setCandidates]=useState([]);
 const [account,setAccount]=useState({account_code:"",bank_name:"",display_name:"",account_last4:"",currency:company?.currency||"AED",ledger_account_id:""});
 const [statement,setStatement]=useState({bank_account_id:"",statement_number:"",period_start:new Date().toISOString().slice(0,10),period_end:new Date().toISOString().slice(0,10),opening_balance:"0",closing_balance:"0",lines:[{transaction_date:new Date().toISOString().slice(0,10),description:"",external_reference:"",direction:"inflow",amount:""}]});
 const [busy,setBusy]=useState(false),[error,setError]=useState(""),[notice,setNotice]=useState("");
 const refresh=useCallback(async()=>{
  if(!company?.id)return;setBusy(true);setError("");
  try{const [a,s,l]=await Promise.all([getBankAccounts(company.id),getBankStatements(company.id),getLedgerAccounts(company.id)]);setAccounts(a||[]);setStatements(s||[]);setLedger((l||[]).filter(x=>x.account_type==="asset"&&x.normal_balance==="debit"&&x.is_active));}
  catch(e){setError(e.message||t.error)}finally{setBusy(false)}
 },[company?.id,t.error]);
 useEffect(()=>{refresh()},[refresh]);
 const loadStatement=async id=>{
  setSelected(id);setError("");setNotice("");
  try{const [s,c]=await Promise.all([getBankStatements(company.id),getBankMatchCandidates(company.id,id)]);setCurrent((s||[]).find(x=>x.id===id)||null);setCandidates(c||[]);}
  catch(e){setError(e.message||t.error)}
 };
 const run=async fn=>{setBusy(true);setError("");setNotice("");try{const r=await fn();setNotice(r?.message||t.success);await refresh();return r}catch(e){setError(e.message||t.error);return null}finally{setBusy(false)}};
 const match=async(line,id)=>{const r=await run(()=>matchBankStatementLine(company.id,selected,line,id));if(r)await loadStatement(selected)};
 return <section className="nova-module-card" style={{display:"grid",gap:16}}>
  <header style={{display:"flex",justifyContent:"space-between",alignItems:"center",gap:12,flexWrap:"wrap"}}><div><h2>{t.title}</h2><p>{t.sub}</p></div><button type="button" disabled={busy} onClick={refresh}>{t.refresh}</button></header>
  <p className="nova-muted" style={{padding:12,borderRadius:10,background:"var(--surface-muted,rgba(120,120,120,.08))"}}>{t.currencyNote}<br/>{t.matchNote}</p>
  {error&&<p role="alert" style={{color:"var(--danger,#b42318)"}}>{error}</p>}{notice&&<p role="status">{notice}</p>}
  <div className="nova-card" style={{padding:16,display:"grid",gap:12}}>
   <h3>{t.accounts}</h3>
   <form onSubmit={e=>{e.preventDefault();run(()=>createBankAccount(company.id,account)).then(r=>{if(r)setAccount(v=>({...v,account_code:"",bank_name:"",display_name:"",account_last4:"",ledger_account_id:""}))})}} style={{display:"grid",gridTemplateColumns:"repeat(auto-fit,minmax(155px,1fr))",gap:8}}>
    <input required placeholder={t.code} value={account.account_code} onChange={e=>setAccount(v=>({...v,account_code:e.target.value}))}/>
    <input required placeholder={t.bank} value={account.bank_name} onChange={e=>setAccount(v=>({...v,bank_name:e.target.value}))}/>
    <input required placeholder={t.display} value={account.display_name} onChange={e=>setAccount(v=>({...v,display_name:e.target.value}))}/>
    <input inputMode="numeric" maxLength={4} pattern="[0-9]{4}" placeholder={t.last4} value={account.account_last4} onChange={e=>setAccount(v=>({...v,account_last4:e.target.value}))}/>
    <input required maxLength={3} placeholder={t.currency} value={account.currency} onChange={e=>setAccount(v=>({...v,currency:e.target.value.toUpperCase()}))}/>
    <select required value={account.ledger_account_id} onChange={e=>setAccount(v=>({...v,ledger_account_id:e.target.value}))}><option value="">{t.ledger}</option>{ledger.map(x=><option key={x.id} value={x.id}>{x.code} — {x.name}</option>)}</select>
    <button type="submit" disabled={busy||!ledger.length}>{t.addAccount}</button>
   </form>
   {!ledger.length&&<p>{t.ledgerEmpty}</p>}
   <div style={{overflowX:"auto"}}><table style={{width:"100%"}}><thead><tr><th>{t.code}</th><th>{t.bank}</th><th>{t.display}</th><th>{t.last4}</th><th>{t.currency}</th></tr></thead><tbody>{accounts.map(x=><tr key={x.id}><td>{x.account_code}</td><td>{x.bank_name}</td><td>{x.display_name}</td><td>{x.account_last4||"—"}</td><td>{x.currency}</td></tr>)}{!accounts.length&&<tr><td colSpan="5">{t.noAccounts}</td></tr>}</tbody></table></div>
  </div>
  <div className="nova-card" style={{padding:16,display:"grid",gap:12}}>
   <h3>{t.newStatement}</h3>
   <form onSubmit={e=>{e.preventDefault();run(()=>createBankStatement(company.id,{bank_account_id:statement.bank_account_id,statement_number:statement.statement_number,period_start:statement.period_start,period_end:statement.period_end,opening_balance:statement.opening_balance,closing_balance:statement.closing_balance,lines:statement.lines.filter(x=>x.description.trim()&&x.amount).map(x=>({...x,external_reference:x.external_reference||null}))})).then(r=>{if(r){setStatement(v=>({...v,statement_number:"",lines:[{transaction_date:v.period_start,description:"",external_reference:"",direction:"inflow",amount:""}]}));loadStatement(r.id)}})}} style={{display:"grid",gridTemplateColumns:"repeat(auto-fit,minmax(160px,1fr))",gap:8}}>
    <select required value={statement.bank_account_id} onChange={e=>setStatement(v=>({...v,bank_account_id:e.target.value}))}><option value="">{t.accounts}</option>{accounts.map(x=><option key={x.id} value={x.id}>{x.display_name} ({x.currency})</option>)}</select>
    <input required placeholder={t.number} value={statement.statement_number} onChange={e=>setStatement(v=>({...v,statement_number:e.target.value}))}/>
    <label>{t.start}<input required type="date" value={statement.period_start} onChange={e=>setStatement(v=>({...v,period_start:e.target.value}))}/></label>
    <label>{t.end}<input required type="date" value={statement.period_end} onChange={e=>setStatement(v=>({...v,period_end:e.target.value}))}/></label>
    <input required type="number" step="0.0001" placeholder={t.opening} value={statement.opening_balance} onChange={e=>setStatement(v=>({...v,opening_balance:e.target.value}))}/>
    <input required type="number" step="0.0001" placeholder={t.closing} value={statement.closing_balance} onChange={e=>setStatement(v=>({...v,closing_balance:e.target.value}))}/>
    <h4 style={{gridColumn:"1/-1",margin:"8px 0 0"}}>{t.line}</h4>
    {statement.lines.map((line,index)=><React.Fragment key={index}>
      <input type="date" aria-label={t.date} value={line.transaction_date} onChange={e=>setStatement(v=>({...v,lines:v.lines.map((x,i)=>i===index?{...x,transaction_date:e.target.value}:x)}))}/>
      <input placeholder={t.description} value={line.description} onChange={e=>setStatement(v=>({...v,lines:v.lines.map((x,i)=>i===index?{...x,description:e.target.value}:x)}))}/>
      <input placeholder={t.reference} value={line.external_reference} onChange={e=>setStatement(v=>({...v,lines:v.lines.map((x,i)=>i===index?{...x,external_reference:e.target.value}:x)}))}/>
      <select value={line.direction} onChange={e=>setStatement(v=>({...v,lines:v.lines.map((x,i)=>i===index?{...x,direction:e.target.value}:x)}))}><option value="inflow">{t.inflow}</option><option value="outflow">{t.outflow}</option></select>
      <input type="number" min="0.0001" step="0.0001" placeholder={t.amount} value={line.amount} onChange={e=>setStatement(v=>({...v,lines:v.lines.map((x,i)=>i===index?{...x,amount:e.target.value}:x)}))}/>
      <button type="button" disabled={statement.lines.length===1} onClick={()=>setStatement(v=>({...v,lines:v.lines.filter((_,i)=>i!==index)}))}>{t.removeLine}</button>
    </React.Fragment>)}
    <button type="button" onClick={()=>setStatement(v=>({...v,lines:[...v.lines,{transaction_date:v.period_start,description:"",external_reference:"",direction:"inflow",amount:""}]}))}>{t.addLine}</button>
    <button type="submit" disabled={busy||!accounts.length}>{t.create}</button>
   </form>
   <h3>{t.statements}</h3>
   <div style={{display:"flex",gap:8,flexWrap:"wrap"}}>{statements.map(x=><button key={x.id} type="button" className={selected===x.id?"active":""} onClick={()=>loadStatement(x.id)}>{x.statement_number} · {x.status==="reconciled"?t.reconciled:t.open}</button>)}</div>
   {!statements.length&&<p>{t.noStatements}</p>}
  </div>
  {current&&<div className="nova-card" style={{padding:16,display:"grid",gap:12}}>
   <div style={{display:"flex",justifyContent:"space-between",gap:12,flexWrap:"wrap"}}><div><h3>{current.statement_number}</h3><p>{current.period_start} — {current.period_end} · {current.opening_balance} → {current.closing_balance}</p></div><strong>{current.status==="reconciled"?t.reconciled:t.open}</strong></div>
   <div style={{overflowX:"auto"}}><table style={{width:"100%"}}><thead><tr><th>{t.date}</th><th>{t.description}</th><th>{t.direction}</th><th>{t.amount}</th><th>{t.match}</th></tr></thead><tbody>{current.lines.map(x=><tr key={x.id}><td>{x.transaction_date}</td><td>{x.description}</td><td>{x.direction==="inflow"?t.inflow:t.outflow}</td><td>{x.amount}</td><td>{x.status==="matched"?t.matched:<select disabled={busy||current.status!=="open"} defaultValue="" onChange={e=>e.target.value&&match(x.id,e.target.value)}><option value="">{t.candidates}</option>{candidates.filter(c=>c.direction===x.direction&&Number(c.amount)===Number(x.amount)).map(c=><option key={c.journal_line_id} value={c.journal_line_id}>{c.entry_number} · {c.entry_date} · {c.amount}</option>)}</select>}</td></tr>)}</tbody></table></div>
   <p>{t.matched}: {current.matched_count} · {t.unmatched}: {current.unmatched_count}</p>
   <button type="button" disabled={busy||current.status==="reconciled"||current.unmatched_count>0} onClick={()=>run(()=>reconcileBankStatement(company.id,current.id)).then(r=>r&&loadStatement(current.id))}>{t.reconcile}</button>
  </div>}
 </section>
}
