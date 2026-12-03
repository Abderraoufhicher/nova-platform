import { useEffect, useMemo, useState } from "react";
import { getSuppliers, updateSupplier, createSupplier, deactivateSupplier, reactivateSupplier } from "./services/api";
import { RefreshCw, Search, Plus, Trash2, ChevronDown } from "lucide-react";

const copy = {
  ar: {
    save:"حفظ", new:"جديد", del:"حذف", tabs:["المورد","المشتريات","الفاتورة","عام","خيارات"],
    groups:[["الصيانة",["إيقاف المورد ▾"]],["نسخ",["إضافة المورد إلى كيان قانوني آخر ▾"]],["الإعداد",["جهات الاتصال","الحسابات البنكية","تحديث الملخص","الشهادات","مرشحات المنتجات"]],["المعاملات",["المعاملات","المعاملات العامة","الفواتير"]],["معلومات ذات صلة",["طلبات الموردين","بحث الموردين"]],["التسجيل",["معرفات التسجيل","بحث معرف التسجيل","بحث الرقم الضريبي"]]],
    all:"كل الموردين",view:"عرضي",filter:"تصفية",account:"حساب المورد",name:"الاسم",org:"رقم المؤسسة",hold:"إيقاف المورد",phone:"الهاتف",email:"البريد الإلكتروني",country:"الدولة",address:"العنوان",contacts:"جهات الاتصال",loading:"جارٍ تحميل الموردين...",empty:"لا يوجد موردون.",noCode:"—",note:"إدارة الحسابات البنكية والشهادات والإجراءات المتقدمة غير متاحة للحفظ حالياً.",notReady:"هذه العملية غير مفعّلة بعد."
  },
  en: {
    save:"Save",new:"New",del:"Delete",tabs:["Vendor","Procurement","Invoice","General","Options"],
    groups:[["Maintain",["On hold ▾"]],["Copy",["Add vendor to another legal entity ▾"]],["Set up",["Contacts","Bank accounts","Summary update","Certifications","Product filters"]],["Transactions",["Transactions","Global transactions","Invoices"]],["Related information",["Vendor requests","Vendor search"]],["Registration",["Registration IDs","Registration ID search","Tax exempt number search"]]],
    all:"All vendors",view:"My view",filter:"Filter",account:"Vendor account",name:"Name",org:"Organization number",hold:"Vendor hold",phone:"Phone",email:"Email",country:"Country",address:"Address",contacts:"Contacts",loading:"Loading vendors...",empty:"No vendors found.",noCode:"—",note:"Bank accounts, certifications and advanced actions are not yet persistently supported.",notReady:"This operation is not enabled yet."
  },
  fr: {
    save:"Enregistrer",new:"Nouveau",del:"Supprimer",tabs:["Fournisseur","Achats","Facture","Général","Options"],
    groups:[["Gestion",["Mise en attente ▾"]],["Copier",["Ajouter à une autre entité juridique ▾"]],["Configuration",["Contacts","Comptes bancaires","Mise à jour du résumé","Certifications","Filtres produits"]],["Transactions",["Transactions","Transactions globales","Factures"]],["Informations associées",["Demandes fournisseur","Recherche fournisseur"]],["Enregistrement",["Identifiants","Recherche d’identifiant","Recherche numéro d’exonération"]]],
    all:"Tous les fournisseurs",view:"Ma vue",filter:"Filtrer",account:"Compte fournisseur",name:"Nom",org:"Numéro d’organisation",hold:"Blocage fournisseur",phone:"Téléphone",email:"E-mail",country:"Pays",address:"Adresse",contacts:"Contacts",loading:"Chargement des fournisseurs...",empty:"Aucun fournisseur.",noCode:"—",note:"Les comptes bancaires, certifications et actions avancées ne sont pas encore enregistrés.",notReady:"Cette opération n’est pas encore activée."
  }
};

export default function VendorsDirectory({ company, language = "en" }) {
  const t = copy[language] || copy.en;
  const rtl = language === "ar";
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(false);
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState([]);
  const [active, setActive] = useState(0);
  const [view, setView] = useState("all");
  const [detail, setDetail] = useState(null);
  const [editingOrgId, setEditingOrgId] = useState("");
  const [organizationDraft, setOrganizationDraft] = useState("");
  const [savingOrg, setSavingOrg] = useState(false);
  const [showNew, setShowNew] = useState(false);
  const [newDraft, setNewDraft] = useState({ name: "", supplier_code: "", organization_number: "", phone: "", email: "" });
  const [error, setError] = useState("");

  async function load() {
    if (!company?.id) return;
    setLoading(true);
    setError("");
    try {
      const data = await getSuppliers(company.id, view !== "active");
      setRows(Array.isArray(data) ? data : Array.isArray(data?.items) ? data.items : []);
    } catch {
      setError(t.notReady);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { load(); }, [company?.id, view]);

  async function saveOrganizationNumber(supplier) {
    if (!company?.id || !supplier?.id || savingOrg) return;
    setSavingOrg(true);
    setError("");
    try {
      const updated = await updateSupplier(company.id, supplier.id, {
        organization_number: organizationDraft,
      });
      setRows((current) => current.map((row) => row.id === supplier.id ? { ...row, ...updated } : row));
      setEditingOrgId("");
      setOrganizationDraft("");
    } catch (err) {
      setError(err.message || t.notReady);
    } finally {
      setSavingOrg(false);
    }
  }

  async function createNewSupplier() {
    if (!company?.id || !newDraft.name.trim() || savingOrg) return;
    setSavingOrg(true);
    setError("");
    try {
      await createSupplier(company.id, newDraft);
      setNewDraft({ name: "", supplier_code: "", organization_number: "", phone: "", email: "" });
      setShowNew(false);
      await load();
    } catch (err) {
      setError(err.message || t.notReady);
    } finally {
      setSavingOrg(false);
    }
  }

  async function reactivateVendor(supplier) {
    if (!company?.id || !supplier?.id || savingOrg) return;
    setSavingOrg(true);
    setError("");
    try {
      const updated = await reactivateSupplier(company.id, supplier.id);
      setRows((current) => current.map((row) => row.id === supplier.id ? { ...row, ...updated } : row));
      setDetail(updated);
    } catch (err) {
      setError(err.message || t.notReady);
    } finally {
      setSavingOrg(false);
    }
  }

  async function deactivateSelectedSuppliers() {
    if (!company?.id || !selected.length || savingOrg) return;
    const confirmed = window.confirm(rtl ? "سيتم إيقاف الموردين المحددين دون حذف سجلاتهم. هل تريد المتابعة؟" : language === "fr" ? "Les fournisseurs sélectionnés seront bloqués sans supprimer leurs dossiers. Continuer ?" : "Selected vendors will be put on hold without deleting their records. Continue?");
    if (!confirmed) return;
    setSavingOrg(true);
    setError("");
    try {
      for (const supplierId of selected) {
        await deactivateSupplier(company.id, supplierId);
      }
      setSelected([]);
      await load();
    } catch (err) {
      setError(err.message || t.notReady);
      await load();
    } finally {
      setSavingOrg(false);
    }
  }

  const filtered = useMemo(() => rows.filter((x) => {
    const matches = [x.supplier_code, x.name, x.phone, x.email, x.country, x.address]
      .some((v) => String(v || "").toLowerCase().includes(query.toLowerCase()));
    const activeMatch = view === "active" ? x.is_active !== false : view === "hold" ? x.is_active === false : true;
    return matches && activeMatch;
  }), [rows, query, view]);

  const groups = t.groups;
  const styles = `.nova-vendors{font-size:12px;margin:14px 0;color:var(--text-primary,inherit)}.nova-vendors *{box-sizing:border-box}.nv-command,.nv-groups,.nv-title{display:flex;gap:8px;flex-wrap:wrap;align-items:center}.nv-command{padding:8px;border:1px solid var(--border-color,rgba(130,130,150,.25));border-radius:8px}.nv-command button,.nv-command select{padding:7px 9px;border:1px solid var(--border-color,rgba(130,130,150,.22));border-radius:6px;background:transparent;color:inherit;font:inherit;display:inline-flex;align-items:center;gap:5px}.nv-spacer{flex:1}.nv-groups{gap:18px;padding:12px 8px;border-bottom:1px solid var(--border-color,rgba(130,130,150,.2))}.nv-group strong{display:block;font-size:10px;opacity:.65;margin-bottom:6px}.nv-group button{display:block;border:0;background:transparent;color:inherit;padding:4px 0;text-align:start;cursor:pointer;font:inherit}.nv-title{margin:16px 0 8px}.nv-title h2{font-size:17px;margin:0}.nv-filter{width:100%;padding:9px;border:1px solid var(--border-color,rgba(130,130,150,.3));border-radius:7px;background:transparent;color:inherit}.nv-table-wrap{overflow:auto;max-height:65vh;margin-top:12px}.nv-table{width:100%;min-width:1100px;border-collapse:separate;border-spacing:0}.nv-table th{position:sticky;top:0;background:#292544;color:#fff;z-index:2;white-space:nowrap}.nv-table th,.nv-table td{padding:9px;border-bottom:1px solid var(--border-color,rgba(130,130,150,.2));text-align:start;white-space:nowrap}.nv-table tbody tr.selected{background:rgba(65,125,190,.18)}.nv-link{border:0;background:transparent;color:#8d7ce2;text-decoration:underline;cursor:pointer;font:inherit}.nv-detail{margin:12px 0;padding:12px;border:1px solid var(--border-color,rgba(130,130,150,.25));border-radius:8px}.nv-note{opacity:.7;font-size:11px;margin-top:10px}`;
  return <section className="nova-vendors" dir={rtl ? "rtl" : "ltr"}>
    <style>{styles}</style>
    <div className="nv-command" role="toolbar" aria-label="Vendor commands">
      <button type="button" disabled={savingOrg || (!editingOrgId && !showNew)} onClick={() => { if (showNew) createNewSupplier(); else { const row = rows.find((item) => item.id === editingOrgId); if (row) saveOrganizationNumber(row); } }}>{t.save}</button>
      <button type="button" disabled={savingOrg} onClick={() => { setShowNew((value) => !value); setEditingOrgId(""); }}>{<Plus size={13}/>}{t.new}</button>
      <button type="button" disabled={savingOrg || !selected.length} onClick={deactivateSelectedSuppliers}><Trash2 size={13}/>{t.del}</button>
      {t.tabs.map((name, i) => <button type="button" key={name} onClick={() => setActive(i)} aria-pressed={active === i}>{name}<ChevronDown size={11}/></button>)}
      <span className="nv-spacer"/>
      <button type="button" onClick={() => document.getElementById("nv-filter")?.focus()} aria-label={t.filter}><Search size={14}/></button>
      <button type="button" onClick={load} disabled={loading} aria-label={t.loading}><RefreshCw size={14}/></button>
    </div>
    {showNew && <div className="nv-detail">
      <strong>{rtl ? "إضافة مورد جديد" : language === "fr" ? "Ajouter un fournisseur" : "New vendor"}</strong>
      <div className="nv-command" style={{marginTop:8}}>
        <input placeholder={t.name} value={newDraft.name} onChange={e=>setNewDraft(v=>({...v,name:e.target.value}))}/>
        <input placeholder={t.account} value={newDraft.supplier_code} onChange={e=>setNewDraft(v=>({...v,supplier_code:e.target.value}))}/>\n        <input placeholder={t.org} value={newDraft.organization_number} onChange={e=>setNewDraft(v=>({...v,organization_number:e.target.value}))}/>
        <input placeholder={t.phone} value={newDraft.phone} onChange={e=>setNewDraft(v=>({...v,phone:e.target.value}))}/>
        <input placeholder={t.email} value={newDraft.email} onChange={e=>setNewDraft(v=>({...v,email:e.target.value}))}/>
        <button type="button" onClick={createNewSupplier} disabled={savingOrg || !newDraft.name.trim()}>{t.save}</button>
        <button type="button" onClick={()=>setShowNew(false)} disabled={savingOrg}>{rtl ? "إلغاء" : language === "fr" ? "Annuler" : "Cancel"}</button>
      </div>
    </div>}
    {active === 0 && <div className="nv-groups">{groups.map(([group, items]) => <div className="nv-group" key={group}><strong>{group}</strong>{items.map(item => <button type="button" key={item} onClick={() => setDetail({ action: item })}>{item}</button>)}</div>)}</div>}
    <div className="nv-title"><h2>{t.all}</h2><select value={view} onChange={e => setView(e.target.value)}><option value="all">{t.view}</option><option value="active">{rtl ? "نشط" : language === "fr" ? "Actifs" : "Active vendors"}</option><option value="hold">{rtl ? "موقوف" : language === "fr" ? "Bloqués" : "On hold"}</option></select></div>
    <input id="nv-filter" className="nv-filter" placeholder={t.filter} value={query} onChange={e => setQuery(e.target.value)}/>
    {error && <p role="alert">{error}</p>}
    {loading ? <p>{t.loading}</p> : <div className="nv-table-wrap"><table className="nv-table"><thead><tr>
      <th><input type="checkbox" checked={filtered.length > 0 && selected.length === filtered.length} onChange={e => setSelected(e.target.checked ? filtered.map(x => x.id) : [])}/></th>
      {[t.account,t.name,t.org,t.hold,t.phone,t.email,t.country,t.address,t.contacts].map(x => <th key={x}>{x}</th>)}
    </tr></thead><tbody>{filtered.map(x => <tr key={x.id} className={selected.includes(x.id) ? "selected" : ""}>
      <td><input type="checkbox" checked={selected.includes(x.id)} onChange={e => setSelected(v => e.target.checked ? [...v,x.id] : v.filter(id => id !== x.id))}/></td>
      <td><button className="nv-link" type="button" onClick={() => setDetail(x)}>{x.supplier_code || t.noCode}</button></td>
      <td>{x.name || t.noCode}</td><td>{editingOrgId === x.id ? <span style={{display:"inline-flex",gap:4,alignItems:"center"}}><input aria-label={t.org} value={organizationDraft} onChange={e=>setOrganizationDraft(e.target.value)} maxLength={100} style={{width:130}} onKeyDown={e=>{if(e.key==="Enter")saveOrganizationNumber(x);if(e.key==="Escape")setEditingOrgId("");}}/><button type="button" disabled={savingOrg} onClick={()=>saveOrganizationNumber(x)}>{savingOrg?"…":t.save}</button><button type="button" disabled={savingOrg} onClick={()=>setEditingOrgId("")}>×</button></span> : <button type="button" className="nv-link" onClick={()=>{setEditingOrgId(x.id);setOrganizationDraft(x.organization_number||"");}} title={rtl?"انقر لتعديل رقم المؤسسة":language==="fr"?"Cliquer pour modifier":"Click to edit"}>{x.organization_number || t.noCode}</button>}</td><td>{x.is_active === false ? (rtl ? "موقوف" : language === "fr" ? "Bloqué" : "On hold") : (rtl ? "لا" : language === "fr" ? "Non" : "No")}</td>
      <td>{x.phone || t.noCode}</td><td>{x.email || t.noCode}</td><td>{x.country || t.noCode}</td><td>{x.address || t.noCode}</td><td>{t.noCode}</td>
    </tr>)}</tbody></table></div>}
    {!loading && !filtered.length && <p>{t.empty}</p>}
    {detail && <div className="nv-detail"><button className="nv-link" type="button" onClick={() => setDetail(null)}>{rtl ? "إغلاق" : language === "fr" ? "Fermer" : "Close"}</button><h3>{detail.name || detail.action || (rtl ? "تفاصيل المورد" : language === "fr" ? "Détails fournisseur" : "Vendor details")}</h3>{detail.id && <p>{detail.supplier_code || t.noCode} · {detail.name} · {detail.email || t.noCode} · {detail.phone || t.noCode}</p>}<p className="nv-note">{t.note}</p>{detail.id && detail.is_active === false && <button type="button" disabled={savingOrg} onClick={()=>reactivateVendor(detail)}>{rtl ? "إلغاء الإيقاف وإعادة التفعيل" : language === "fr" ? "Réactiver le fournisseur" : "Reactivate vendor"}</button>}</div>}
  </section>;
}
