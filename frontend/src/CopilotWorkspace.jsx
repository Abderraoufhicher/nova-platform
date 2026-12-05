import { useEffect, useMemo, useState } from "react";
import { Bot, RefreshCw, Send, ShieldCheck, Sparkles } from "lucide-react";
import { chatWithCompanyCopilot, refreshCompanyCopilotKnowledge } from "./services/api";

const copy = {
  ar: { title: "NOVA Intelligence", subtitle: "مركز ذكاء وتحليل مستقل لشركتك", placeholder: "اكتب سؤالك أو اطلب تحليلاً للمشتريات والموردين والمخزون...", send: "إرسال", refresh: "تحديث المعرفة", ready: "المعرفة محدثة", syncing: "يحلل البيانات المصرح بها...", safe: "بيانات شركتك معزولة • قراءة فقط", greeting: "مرحباً بك في NOVA Intelligence. أستطيع تحليل مؤشرات شركتك، واكتشاف نقاط الانتباه، وشرح النتائج بالاستناد إلى سجلاتها الفعلية. لا أنفّذ أي تعديل أو اعتماد دون مسار موافقة مخوّل.", error: "تعذر الاتصال بالمساعد. حاول مرة أخرى.", live: "بيانات مباشرة", ai: "تحليل ذكي", catalog: "معرفة المنصة", restricted: "صلاحيات محدودة", prompts: ["اعرض ملخص المشتريات والمخاطر", "كم عدد الموردين النشطين؟", "حلل طلبات RFQ والعروض", "افحص المخزون والأصناف الحرجة", "حلل الأسعار التاريخية واقترح نقاط التفاوض", "اعرض مستوى استجابة الموردين"] },
  en: { title: "NOVA Intelligence", subtitle: "Your isolated company intelligence center", placeholder: "Ask a question or request procurement, supplier or inventory analysis...", send: "Send", refresh: "Refresh knowledge", ready: "Knowledge is up to date", syncing: "Analyzing authorized company data...", safe: "Company-isolated • Read only", greeting: "Welcome to NOVA Intelligence. I can analyze company indicators, surface attention points and explain findings using your company's actual records. I do not make changes or approvals outside an authorized workflow.", error: "Could not reach Copilot. Please try again.", live: "Live company data", ai: "AI reasoning", catalog: "Platform knowledge", restricted: "Role restricted", prompts: ["Show procurement overview and risks", "How many active suppliers?", "Analyze RFQs and quotations", "Check inventory and critical items", "Analyze historical prices and negotiation options", "Show supplier responsiveness"] },
  fr: { title: "NOVA Intelligence", subtitle: "Centre d'intelligence isolé de votre entreprise", placeholder: "Posez une question ou demandez une analyse des achats, fournisseurs ou stocks...", send: "Envoyer", refresh: "Actualiser les connaissances", ready: "Connaissances à jour", syncing: "Analyse des données autorisées...", safe: "Données isolées • Lecture seule", greeting: "Bienvenue dans NOVA Intelligence. J'analyse les indicateurs, signale les points d'attention et explique les résultats à partir des registres réels de votre entreprise. Aucune modification ni approbation n'est exécutée hors d'un flux autorisé.", error: "Impossible de joindre Copilot. Réessayez.", live: "Données en direct", ai: "Raisonnement IA", catalog: "Connaissances plateforme", restricted: "Accès limité", prompts: ["Afficher la synthèse et les risques", "Combien de fournisseurs actifs ?", "Analyser les RFQ et les offres", "Vérifier le stock et les articles critiques", "Analyser les prix historiques et la négociation", "Afficher la réactivité des fournisseurs"] },
};

export default function CopilotWorkspace({ company, language = "ar" }) {
  const t = copy[language] || copy.en;
  const [messages, setMessages] = useState([{ role: "assistant", content: t.greeting }]);
  const [draft, setDraft] = useState("");
  const [conversationId, setConversationId] = useState("");
  const [knowledge, setKnowledge] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    setMessages([{ role: "assistant", content: t.greeting }]);
    setConversationId("");
    setKnowledge(null);
    setError("");
    refreshCompanyCopilotKnowledge(company.id).then(result => {
      if (active) setKnowledge(result);
    }).catch(err => {
      if (active) setError(err.message || t.error);
    });
    return () => { active = false; };
  }, [company.id, language]);

  async function refresh() {
    setBusy(true);
    setError("");
    try {
      const result = await refreshCompanyCopilotKnowledge(company.id);
      setKnowledge(result);
    } catch (err) {
      setError(err.message || t.error);
    } finally {
      setBusy(false);
    }
  }

  async function send(event) {
    event?.preventDefault();
    const message = draft.trim();
    if (!message || busy) return;
    setMessages(current => [...current, { role: "user", content: message }]);
    setDraft("");
    setBusy(true);
    setError("");
    try {
      const result = await chatWithCompanyCopilot(company.id, message, conversationId || null, language);
      setConversationId(result.conversation_id);
      setMessages(current => [...current, { role: "assistant", content: result.answer, mode: result.mode, source: result.data_source }]);
      setKnowledge(current => current ? { ...current, version: result.knowledge_version } : current);
    } catch (err) {
      setError(err.message || t.error);
    } finally {
      setBusy(false);
    }
  }

  const styles = useMemo(() => `
    .nova-copilot { display:flex; flex-direction:column; gap:14px; min-height: min(680px, calc(100vh - 190px)); color:var(--text-primary,var(--text,inherit)); }
    .nova-copilot-head { display:flex; align-items:center; justify-content:space-between; gap:12px; padding:16px 18px; border:1px solid var(--border,rgba(130,130,150,.2)); border-radius:13px; background:var(--surface,transparent); }
    .nova-copilot-brand { display:flex; align-items:center; gap:12px; min-width:0; }
    .nova-copilot-logo { width:42px; height:42px; display:grid; place-items:center; border-radius:12px; color:#fff; background:#1e2a38; flex-shrink:0; }
    .nova-copilot h2 { margin:0 0 3px; font-size:16px; }
    .nova-copilot-muted { color:var(--muted,#888); font-size:11px; }
    .nova-copilot-refresh { display:flex; align-items:center; gap:7px; border:1px solid var(--border,rgba(130,130,150,.25)); border-radius:8px; padding:9px 11px; color:var(--text,inherit); background:var(--surface-2,transparent); cursor:pointer; }
    .nova-copilot-chat { display:flex; flex:1; flex-direction:column; gap:12px; min-height:360px; max-height:calc(100vh - 340px); overflow:auto; padding:16px; border:1px solid var(--border,rgba(130,130,150,.2)); border-radius:13px; background:var(--surface,transparent); }
    .nova-copilot-msg { max-width:min(82%,760px); white-space:pre-wrap; line-height:1.7; font-size:13px; padding:11px 14px; border-radius:12px; }
    .nova-copilot-msg.assistant { align-self:flex-start; background:var(--surface-2,rgba(120,120,140,.08)); border:1px solid var(--border,rgba(130,130,150,.16)); }
    .nova-copilot-msg.user { align-self:flex-end; color:#fff; background:#1e2a38; }
    .nova-copilot-compose { display:flex; align-items:flex-end; gap:9px; padding:10px; border:1px solid var(--border,rgba(130,130,150,.25)); border-radius:12px; background:var(--surface,transparent); }
    .nova-copilot-compose textarea { flex:1; min-height:44px; max-height:130px; resize:vertical; border:0; outline:0; color:var(--text,inherit); background:transparent; font:inherit; font-size:13px; padding:10px; }
    .nova-copilot-send { display:grid; place-items:center; width:42px; height:42px; border:0; border-radius:9px; color:#fff; background:#1e2a38; cursor:pointer; }
    .nova-copilot-send:disabled,.nova-copilot-refresh:disabled { opacity:.5; cursor:wait; }
    .nova-copilot-status { display:flex; align-items:center; gap:7px; font-size:11px; color:var(--muted,#888); }
    .nova-copilot-prompts { display:flex; flex-wrap:wrap; gap:7px; }
    .nova-copilot-prompt { border:1px solid var(--border,rgba(130,130,150,.22)); border-radius:999px; padding:7px 11px; color:var(--text,inherit); background:var(--surface,transparent); font-size:11px; cursor:pointer; }
    .nova-copilot-prompt:hover { border-color:#64748b; background:var(--surface-2,rgba(120,120,140,.08)); }
    .nova-copilot-source { display:block; margin-top:7px; color:var(--muted,#888); font-size:10px; }
    .nova-copilot-error { color:#c34b4b; font-size:12px; }
    @media(max-width:640px) { .nova-copilot-head { align-items:flex-start; } .nova-copilot-refresh span { display:none; } .nova-copilot-msg { max-width:94%; } }
  `, []);

  return <section className="nova-copilot" dir={language === "ar" || language === "fa" || language === "ur" || language === "ps" || language === "he" ? "rtl" : "ltr"}>
    <style>{styles}</style>
    <header className="nova-copilot-head">
      <div className="nova-copilot-brand">
        <div className="nova-copilot-logo"><Bot size={23} /></div>
        <div><h2>{t.title}</h2><div className="nova-copilot-muted">{company.name} · {t.subtitle}</div></div>
      </div>
      <button className="nova-copilot-refresh" type="button" onClick={refresh} disabled={busy}><RefreshCw size={15}/><span>{t.refresh}</span></button>
    </header>
    <div className="nova-copilot-status"><ShieldCheck size={14}/>{t.safe}{knowledge ? ` · v${knowledge.version || 1}` : ` · ${t.syncing}`}</div>
    <div className="nova-copilot-prompts">
      {t.prompts.map(prompt => <button key={prompt} type="button" className="nova-copilot-prompt" onClick={() => setDraft(prompt)}>{prompt}</button>)}
    </div>
    <div className="nova-copilot-chat" aria-live="polite">
      {messages.map((item,index) => <div key={index} className={`nova-copilot-msg ${item.role}`}>{item.content}{item.role === "assistant" && item.mode && <span className="nova-copilot-source">{item.mode === "live_data_read_only" ? t.live : item.mode === "configured_llm" ? t.ai : item.mode === "role_restricted" ? t.restricted : t.catalog}</span>}</div>)}
      {busy && <div className="nova-copilot-muted"><Sparkles size={13} style={{display:"inline",verticalAlign:"middle"}}/> {t.syncing}</div>}
    </div>
    {error && <div className="nova-copilot-error">{error}</div>}
    <form className="nova-copilot-compose" onSubmit={send}>
      <textarea value={draft} onChange={e=>setDraft(e.target.value)} placeholder={t.placeholder} maxLength={4000} onKeyDown={e=>{if(e.key==="Enter"&&!e.shiftKey){e.preventDefault();send(e);}}}/>
      <button className="nova-copilot-send" type="submit" disabled={busy || !draft.trim()} aria-label={t.send}><Send size={17}/></button>
    </form>
  </section>;
}
