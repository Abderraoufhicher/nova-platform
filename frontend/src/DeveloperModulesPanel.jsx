import { useCallback, useEffect, useState } from "react";
import { Code2, Plus, RefreshCw } from "lucide-react";
import {
  getCompanyDeveloperModules, createCompanyDeveloperModule,
  getCompanyDeveloperRecords, createCompanyDeveloperRecord,
} from "./services/api";

export default function DeveloperModulesPanel({ company, language = "ar" }) {
  const ar = language === "ar";
  const fr = language === "fr";
  const t = ar ? {
    title:"وحدات الشركة المخصصة", name:"اسم الوحدة", desc:"وصف مختصر",
    fields:"تعريف الحقول بصيغة JSON", create:"إنشاء وحدة", records:"السجلات",
    empty:"لا توجد وحدات بعد", open:"فتح", record:"بيانات سجل بصيغة JSON",
    add:"إضافة سجل", saved:"تم إنشاء الوحدة", error:"تعذر تنفيذ العملية",
    hint:"أنواع الحقول: text, number, date, boolean, select"
  } : fr ? {
    title:"Modules personnalisés", name:"Nom du module", desc:"Description",
    fields:"Définition des champs JSON", create:"Créer le module", records:"Enregistrements",
    empty:"Aucun module", open:"Ouvrir", record:"Données JSON",
    add:"Ajouter", saved:"Module créé", error:"Opération impossible",
    hint:"Types: text, number, date, boolean, select"
  } : {
    title:"Custom company modules", name:"Module name", desc:"Short description",
    fields:"Field definitions (JSON)", create:"Create module", records:"Records",
    empty:"No custom modules yet", open:"Open", record:"Record data (JSON)",
    add:"Add record", saved:"Module created", error:"Operation failed",
    hint:"Field types: text, number, date, boolean, select"
  };
  const [modules,setModules]=useState([]);
  const [name,setName]=useState("");
  const [description,setDescription]=useState("");
  const [fields,setFields]=useState('[{"key":"title","label":"Title","type":"text","required":true}]');
  const [selected,setSelected]=useState("");
  const [records,setRecords]=useState([]);
  const [record,setRecord]=useState('{"title":"New item"}');
  const [busy,setBusy]=useState(false);
  const [message,setMessage]=useState("");
  const [error,setError]=useState("");

  const load=useCallback(async()=>{
    if(!company?.id)return;
    try{const data=await getCompanyDeveloperModules(company.id);setModules(Array.isArray(data)?data:[]);}
    catch(e){setError(e.message||t.error);}
  },[company?.id,t.error]);
  useEffect(()=>{load();},[load]);

  async function create(event){
    event.preventDefault();setBusy(true);setError("");setMessage("");
    try{
      const schema=JSON.parse(fields);
      if(!Array.isArray(schema))throw new Error(t.error);
      await createCompanyDeveloperModule(company.id,{name,description:description||null,fields:schema});
      setName("");setDescription("");setMessage(t.saved);await load();
    }catch(e){setError(e.message||t.error);}finally{setBusy(false);}
  }
  async function open(id){
    setSelected(id);setError("");
    try{const data=await getCompanyDeveloperRecords(company.id,id);setRecords(Array.isArray(data)?data:[]);}
    catch(e){setError(e.message||t.error);}
  }
  async function add(event){
    event.preventDefault();setBusy(true);setError("");
    try{await createCompanyDeveloperRecord(company.id,selected,JSON.parse(record));await open(selected);}
    catch(e){setError(e.message||t.error);}finally{setBusy(false);}
  }

  return <section className="nova-developer-card" style={{display:"grid",gap:12}}>
    <div className="nova-developer-head"><h3><Code2 size={16} style={{verticalAlign:"middle",marginInlineEnd:6}}/>{t.title}</h3><button type="button" onClick={load}><RefreshCw size={14}/></button></div>
    <form onSubmit={create} style={{display:"grid",gap:8}}>
      <input required minLength={2} maxLength={120} value={name} onChange={e=>setName(e.target.value)} aria-label={t.name} placeholder={t.name}/>
      <input maxLength={1000} value={description} onChange={e=>setDescription(e.target.value)} placeholder={t.desc}/>
      <textarea value={fields} onChange={e=>setFields(e.target.value)} aria-label={t.fields} style={{minHeight:100}}/>
      <small>{t.hint}</small>
      <button className="primary" type="submit" disabled={busy||!company?.id}><Plus size={14}/>{t.create}</button>
    </form>
    {error&&<p className="nova-developer-error">{error}</p>}
    {message&&<p className="nova-developer-success">{message}</p>}
    <div className="nova-developer-list">
      {modules.length===0?<p>{t.empty}</p>:modules.map(m=><article className="nova-developer-request" key={m.id}>
        <div className="nova-developer-request-top"><strong>{m.name}</strong><button type="button" onClick={()=>open(m.id)}>{t.open}</button></div>
        {m.description&&<p>{m.description}</p>}
        <small>{(m.fields||[]).map(f=>f.label).join(" · ")}</small>
      </article>)}
    </div>
    {selected&&<div style={{display:"grid",gap:8}}>
      <h4>{t.records}</h4>
      <form onSubmit={add} style={{display:"grid",gap:8}}>
        <textarea value={record} onChange={e=>setRecord(e.target.value)} aria-label={t.record} style={{minHeight:80}}/>
        <button className="primary" type="submit" disabled={busy}>{t.add}</button>
      </form>
      {records.map(r=><pre key={r.id} style={{whiteSpace:"pre-wrap",overflowWrap:"anywhere",padding:10,border:"1px solid var(--border,rgba(130,130,150,.2))",borderRadius:8}}>{JSON.stringify(r.data,null,2)}</pre>)}
    </div>}
  </section>;
}
