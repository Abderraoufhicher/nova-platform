import { useCallback, useEffect, useState } from "react";
import { Activity, Bot, BrainCircuit, RefreshCw, Save, FileText, ShieldCheck, AlertTriangle } from "lucide-react";
import { getAgentControl, getAgentReports, updateAgentInstructions, submitAgentTask } from "./services/api";

const labels = {
  ar: {
    title: "مركز التحكم بالوكلاء", subtitle: "متابعة الوكلاء الستة وتقاريرهم وتوجيهاتهم التشغيلية",
    refresh: "تحديث", agents: "فريق المشتريات", reports: "التقارير والنشاط الأخير",
    instructions: "التعليمات التشغيلية", save: "حفظ التعليمات", saved: "تم الحفظ على المنصة",
    notReported: "لم يصل تقرير حالة بعد", notConfigured: "الجسر غير مربوط",
    configured: "بيانات الربط موجودة — الاتصال غير مختبر", warning: "تنبيه مهم",
    warningText: "حفظ التعليمات هنا يخزنها في NOVA فقط. لن تتغير طريقة عمل الوكيل الفعلي حتى ربط جسر uAgents وتأكيد مزامنة التعليمات. هذه ليست عملية تدريب للنموذج.",
    sync: "بانتظار ربط الجسر", noReports: "لا توجد تقارير مسجلة بعد",
    report: "التقرير", agent: "الوكيل", time: "الوقت", status: "الحالة",
    noAccess: "تحتاج صلاحية مدير الشركة أو مدير المشتريات لتعديل التعليمات.",
    error: "تعذر تحميل مركز التحكم.", saveError: "تعذر حفظ التعليمات."
  },
  fr: {
    title: "Centre de contrôle des agents", subtitle: "Suivi des six agents, rapports et consignes opérationnelles",
    refresh: "Actualiser", agents: "Équipe achats", reports: "Rapports et activité récente",
    instructions: "Consignes opérationnelles", save: "Enregistrer", saved: "Enregistré sur la plateforme",
    notReported: "Aucun état reçu", notConfigured: "Pont non connecté",
    configured: "Identifiants présents — connexion non testée", warning: "Important",
    warningText: "Les consignes sont stockées dans NOVA uniquement. Elles ne modifient pas les agents actifs tant que le pont uAgents et la synchronisation ne sont pas confirmés. Ce n'est pas un réentraînement du modèle.",
    sync: "Synchronisation en attente", noReports: "Aucun rapport enregistré",
    report: "Rapport", agent: "Agent", time: "Date", status: "État",
    noAccess: "Le rôle administrateur ou responsable achats est requis pour modifier les consignes.",
    error: "Impossible de charger le centre.", saveError: "Impossible d'enregistrer."
  },
  en: {
    title: "Agent Control Center", subtitle: "Monitor the six agents, reports and operating instructions",
    refresh: "Refresh", agents: "Procurement team", reports: "Reports and recent activity",
    instructions: "Operating instructions", save: "Save instructions", saved: "Saved in NOVA",
    notReported: "No status report received", notConfigured: "Bridge not connected",
    configured: "Credentials present — connection not tested", warning: "Important",
    warningText: "Instructions are stored in NOVA only. They do not change running agents until the uAgents bridge is connected and synchronization is confirmed. This is not model fine-tuning.",
    sync: "Waiting for bridge connection", noReports: "No reports recorded yet",
    report: "Report", agent: "Agent", time: "Time", status: "Status",
    noAccess: "Company Admin or Procurement Manager permission is required to edit instructions.",
    error: "Could not load the control center.", saveError: "Could not save instructions."
  }
};

function formatDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : date.toLocaleString();
}

function eventSummary(event) {
  const p = event?.payload || {};
  return p.summary || p.result_summary || p.detail || p.message || p.explanation || JSON.stringify(p);
}

export default function AgentControlCenter({ company, language = "ar" }) {
  const t = labels[language] || labels.ar;
  const rtl = language === "ar";
  const [control, setControl] = useState(null);
  const [reports, setReports] = useState([]);
  const [drafts, setDrafts] = useState({});
  const [loading, setLoading] = useState(true);
  const [savingKey, setSavingKey] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [commandTask, setCommandTask] = useState("quotes");
  const [commandJson, setCommandJson] = useState('{\n  "request_id": "NOVA-TEST-001"\n}');
  const [commandBusy, setCommandBusy] = useState(false);
  const [commandResult, setCommandResult] = useState(null);

  const load = useCallback(async () => {
    if (!company?.id) return;
    setLoading(true); setError("");
    try {
      const [snapshot, history] = await Promise.all([
        getAgentControl(company.id),
        getAgentReports(company.id, 100)
      ]);
      setControl(snapshot);
      setReports(Array.isArray(history) ? history : []);
      setDrafts(Object.fromEntries((snapshot.agents || []).map(a => [a.agent_key, a.instructions || ""])));
    } catch (e) {
      setError(e.message || t.error);
    } finally {
      setLoading(false);
    }
  }, [company?.id, t.error]);

  useEffect(() => { load(); }, [load]);

  async function save(agentKey) {
    setSavingKey(agentKey); setError(""); setNotice("");
    try {
      const result = await updateAgentInstructions(company.id, agentKey, drafts[agentKey] || "");
      setNotice(result?.message || t.saved);
      await load();
    } catch (e) {
      setError(e.message || t.saveError);
    } finally {
      setSavingKey("");
    }
  }


  async function runCommand() {
    setError(""); setNotice(""); setCommandResult(null);
    let payload;
    try { payload = JSON.parse(commandJson); }
    catch { setError("Invalid JSON"); return; }
    setCommandBusy(true);
    try {
      const result = await submitAgentTask(company.id, commandTask, payload);
      setCommandResult(result);
      setNotice(language === "ar" ? "تم تنفيذ المهمة عبر الجسر." : "Task completed through the bridge.");
      await load();
    } catch (e) { setError(e.message || t.error); }
    finally { setCommandBusy(false); }
  }

  const statusLabel = (status) => {
    const known = {
      active: language === "ar" ? "نشط" : language === "fr" ? "Actif" : "Active",
      waiting_for_quotes: language === "ar" ? "بانتظار عروض الأسعار" : "Waiting for quotations",
      waiting_for_analysis: language === "ar" ? "بانتظار التحليل" : "Waiting for analysis",
      waiting_for_human_award: language === "ar" ? "بانتظار اعتماد بشري" : "Waiting for human award",
      waiting_for_po: language === "ar" ? "بانتظار أمر الشراء" : "Waiting for PO",
      waiting_for_stock_data: language === "ar" ? "بانتظار بيانات المخزون" : "Waiting for stock data",
      not_reported: t.notReported
    };
    return known[status] || status || t.notReported;
  };

  return (
    <div className="nova-agent-control" dir={rtl ? "rtl" : "ltr"}>
      <style>{`
        .nova-agent-control{color:var(--text-primary,var(--text,inherit));font-size:12px}
        .nova-agent-head{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:14px}
        .nova-agent-head h2{font-size:17px;margin:0 0 4px}.nova-agent-head p{font-size:11px;color:var(--muted,#888);margin:0}
        .nova-agent-btn{border:1px solid var(--border,rgba(130,130,150,.25));background:var(--surface,transparent);color:inherit;border-radius:8px;padding:8px 11px;display:inline-flex;align-items:center;gap:7px;cursor:pointer;font-size:11px}
        .nova-agent-runtime,.nova-agent-warning{padding:11px 13px;border-radius:9px;margin:10px 0 14px;background:var(--surface-2,rgba(130,130,150,.07));line-height:1.6}
        .nova-agent-warning{border:1px solid rgba(210,155,45,.35);background:rgba(210,155,45,.08)}
        .nova-agent-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px;margin:12px 0 20px}
        .nova-agent-card{border:1px solid var(--border,rgba(130,130,150,.2));border-radius:10px;padding:12px;background:var(--surface,transparent);min-width:0}
        .nova-agent-card h3{font-size:13px;margin:0 0 8px}.nova-agent-meta{color:var(--muted,#888);font-size:10px;line-height:1.6}
        .nova-agent-status{display:inline-block;padding:3px 7px;border-radius:6px;background:var(--surface-2,rgba(130,130,150,.1));font-size:10px;margin-bottom:8px}
        .nova-agent-card textarea{width:100%;min-height:84px;resize:vertical;margin-top:8px;padding:9px;border:1px solid var(--border,rgba(130,130,150,.25));border-radius:8px;background:var(--surface,transparent);color:inherit;font:inherit;line-height:1.6}
        .nova-agent-card button:disabled{opacity:.5;cursor:wait}
        .nova-agent-section-title{font-size:14px;margin:18px 0 10px}
        .nova-agent-report{border-bottom:1px solid var(--border,rgba(130,130,150,.15));padding:10px 0;display:grid;gap:4px}
        .nova-agent-report:last-child{border-bottom:0}
        .nova-agent-report small{color:var(--muted,#888);font-size:10px}
        .nova-agent-alert{padding:9px 11px;border-radius:8px;margin:8px 0;background:rgba(200,70,70,.08);color:var(--danger,#c44)}
        @media(max-width:600px){.nova-agent-grid{grid-template-columns:1fr}}
      `}</style>

      <div className="nova-agent-head">
        <div><h2>{t.title}</h2><p>{t.subtitle}</p></div>
        <button className="nova-agent-btn" onClick={load} disabled={loading}><RefreshCw size={14}/>{t.refresh}</button>
      </div>

      {error && <div className="nova-agent-alert">{error}</div>}
      {notice && <div className="nova-agent-runtime">{notice}</div>}

      <div className="nova-agent-runtime">
        <strong>{control?.runtime?.status === "not_configured" ? t.notConfigured : t.configured}</strong>
        <div className="nova-agent-meta">{control?.runtime?.message || t.sync}</div>
      </div>

      <div className="nova-agent-warning">
        <strong><AlertTriangle size={13} style={{display:"inline",verticalAlign:"middle"}}/> {t.warning}</strong>
        <div>{t.warningText}</div>
      </div>

      <h3 className="nova-agent-section-title">{t.agents}</h3>
      {loading && !control ? <div>{language === "ar" ? "جارٍ التحميل..." : "Loading..."}</div> : (
        <div className="nova-agent-grid">
          {(control?.agents || []).map(agent => (
            <article className="nova-agent-card" key={agent.agent_key}>
              <h3><Bot size={15} style={{display:"inline",verticalAlign:"middle"}}/> {agent.name}</h3>
              <div className="nova-agent-status">{statusLabel(agent.status)}</div>
              <div className="nova-agent-meta">{agent.status_detail || t.notReported}</div>
              <div className="nova-agent-meta">{formatDate(agent.last_seen_at)}</div>
              <label className="nova-agent-meta" htmlFor={`agent-instruction-${agent.agent_key}`}>{t.instructions}</label>
              <textarea id={`agent-instruction-${agent.agent_key}`} value={drafts[agent.agent_key] || ""} disabled={!control?.can_manage} onChange={e => setDrafts(current => ({...current,[agent.agent_key]:e.target.value}))} placeholder={language === "ar" ? "أدخل التوجيهات التشغيلية..." : "Enter operating instructions..."}/>
              {control?.can_manage ? <button className="nova-agent-btn" onClick={() => save(agent.agent_key)} disabled={savingKey === agent.agent_key || !(drafts[agent.agent_key] || "").trim()}><Save size={13}/>{savingKey === agent.agent_key ? "…" : t.save}</button> : <div className="nova-agent-meta">{t.noAccess}</div>}
            </article>
          ))}
        </div>
      )}


      <h3 className="nova-agent-section-title">{language === "ar" ? "إصدار أمر للوكيل" : "Issue an agent command"}</h3>
      <section className="nova-agent-card">
        <div className="nova-agent-meta">{language === "ar" ? "تُرسل المهام عبر مدير المشتريات إلى الوكيل المختص. أوامر الشراء تنشئ مسودة فقط، ولا يتم إرسال رسائل للموردين." : "Tasks are routed through the Procurement Manager. Purchase-order tasks create drafts only; no supplier emails are sent."}</div>
        <select className="nova-agent-btn" value={commandTask} onChange={e => setCommandTask(e.target.value)} style={{marginTop:10}}>
          <option value="rfq_team_start">Procurement Manager — Start team</option>
          <option value="quotes">Quotation Analysis</option>
          <option value="negotiation">Negotiation</option>
          <option value="po">Purchase Orders — Draft only</option>
          <option value="followup">Supplier Follow-up</option>
          <option value="inventory">Inventory</option>
          <option value="forecast">Demand Forecasting</option>
        </select>
        <label className="nova-agent-meta" style={{display:"block",marginTop:10}}>{language === "ar" ? "بيانات الأمر بصيغة JSON" : "Task data (JSON)"}</label>
        <textarea value={commandJson} onChange={e => setCommandJson(e.target.value)} style={{minHeight:120,fontFamily:"monospace"}} />
        <button className="nova-agent-btn" onClick={runCommand} disabled={commandBusy || !control?.runtime?.configured}><Activity size={13}/>{commandBusy ? "…" : (language === "ar" ? "تنفيذ الأمر" : "Run task")}</button>
        {!control?.runtime?.configured && <div className="nova-agent-meta" style={{marginTop:8}}>{t.notConfigured}</div>}
        {commandResult && <pre style={{whiteSpace:"pre-wrap",overflowWrap:"anywhere",fontSize:10,marginTop:10}}>{JSON.stringify(commandResult,null,2)}</pre>}
      </section>

      <h3 className="nova-agent-section-title">{t.reports}</h3>
      <section className="nova-agent-card">
        {!reports.length ? <div className="nova-agent-meta">{t.noReports}</div> : reports.map(event => (
          <div className="nova-agent-report" key={event.id}>
            <strong>{event.source_agent} — {event.event_type}</strong>
            <small>{t.time}: {formatDate(event.created_at)} · {t.status}: {event.payload?.status || "—"} · {t.report}: {event.request_id}</small>
            <div>{String(eventSummary(event) || "").slice(0,1200)}</div>
          </div>
        ))}
      </section>
    </div>
  );
}
