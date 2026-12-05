import { useEffect, useMemo, useState } from "react";
import { Bot, RefreshCw, Send, ShieldCheck, Sparkles } from "lucide-react";
import { chatWithCompanyCopilot, refreshCompanyCopilotKnowledge } from "./services/api";

const copy = {
  ar: { title: "Copilot الشركة", subtitle: "مساعد ذكي مستقل لمساحة شركتك", placeholder: "اسأل عن الموردين أو عروض الأسعار أو RFQ أو أوامر الشراء أو المخزون...", send: "إرسال", refresh: "تحديث المعرفة", ready: "المعرفة محدثة", syncing: "يفحص المعرفة والبيانات المصرح بها...", safe: "بيانات شركتك معزولة • قراءة فقط", greeting: "مرحباً! أستطيع شرح أقسام NOVA والإجابة عن أسئلة الموردين وطلبات عروض الأسعار والعروض وأوامر الشراء والمخزون وفق صلاحيات دورك. لا أنفّذ أي تعديل أو اعتماد.", error: "تعذر الاتصال بالمساعد. حاول مرة أخرى." },
  en: { title: "Company Copilot", subtitle: "An isolated assistant for your company workspace", placeholder: "Ask about suppliers, quotations, RFQs, purchase orders or inventory...", send: "Send", refresh: "Refresh knowledge", ready: "Knowledge is up to date", syncing: "Checking knowledge and authorized data...", safe: "Company-isolated • Read only", greeting: "Hello! I can explain NOVA modules and answer questions about suppliers, RFQs, quotations, purchase orders and inventory according to your role. I cannot make changes or approvals.", error: "Could not reach Copilot. Please try again." },
  fr: { title: "Copilot de l'entreprise", subtitle: "Un assistant isolé pour votre espace", placeholder: "Interrogez les fournisseurs, devis, RFQ, bons de commande ou stocks...", send: "Envoyer", refresh: "Actualiser les connaissances", ready: "Connaissances à jour", syncing: "Vérification des connaissances et données autorisées...", safe: "Données isolées • Lecture seule", greeting: "Bonjour ! Je peux expliquer les modules NOVA et répondre aux questions sur les fournisseurs, RFQ, offres, bons de commande et stocks selon votre rôle. Je ne réalise aucune modification ni approbation.", error: "Impossible de joindre Copilot. Réessayez." },
};

export default function CopilotWorkspace({ company, language = "ar" }) {
  const t = copy[language] || copy.ar;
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
      setMessages(current => [...current, { role: "assistant", content: result.answer, mode: result.mode }]);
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
    .nova-copilot-error { color:#c34b4b; font-size:12px; }
    @media(max-width:640px) { .nova-copilot-head { align-items:flex-start; } .nova-copilot-refresh span { display:none; } .nova-copilot-msg { max-width:94%; } }
  `, []);

  return <section className="nova-copilot" dir={language === "ar" ? "rtl" : "ltr"}>
    <style>{styles}</style>
    <header className="nova-copilot-head">
      <div className="nova-copilot-brand">
        <div className="nova-copilot-logo"><Bot size={23} /></div>
        <div><h2>{t.title}</h2><div className="nova-copilot-muted">{company.name} · {t.subtitle}</div></div>
      </div>
      <button className="nova-copilot-refresh" type="button" onClick={refresh} disabled={busy}><RefreshCw size={15}/><span>{t.refresh}</span></button>
    </header>
    <div className="nova-copilot-status"><ShieldCheck size={14}/>{t.safe}{knowledge ? ` · v${knowledge.version || 1}` : ` · ${t.syncing}`}</div>
    <div className="nova-copilot-chat" aria-live="polite">
      {messages.map((item,index) => <div key={index} className={`nova-copilot-msg ${item.role}`}>{item.content}</div>)}
      {busy && <div className="nova-copilot-muted"><Sparkles size={13} style={{display:"inline",verticalAlign:"middle"}}/> {t.syncing}</div>}
    </div>
    {error && <div className="nova-copilot-error">{error}</div>}
    <form className="nova-copilot-compose" onSubmit={send}>
      <textarea value={draft} onChange={e=>setDraft(e.target.value)} placeholder={t.placeholder} maxLength={4000} onKeyDown={e=>{if(e.key==="Enter"&&!e.shiftKey){e.preventDefault();send(e);}}}/>
      <button className="nova-copilot-send" type="submit" disabled={busy || !draft.trim()} aria-label={t.send}><Send size={17}/></button>
    </form>
  </section>;
}
