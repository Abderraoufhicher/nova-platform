
import { useEffect, useState } from "react";
import {
  Building2,
  Plus,
  RefreshCw,
  CheckCircle2,
  AlertCircle,
  ArrowRight,
  BriefcaseBusiness,
  Globe,
  Wallet,
} from "lucide-react";

import { getCompanies, createCompany } from "./services/api";

const content = {
  ar: {
    title: "مساحة الشركة",
    subtitle: "أنشئ مساحة عمل شركتك أو اختر إحدى الشركات المرتبطة بحسابك.",
    create: "إنشاء شركة جديدة",
    companyName: "اسم الشركة",
    legalName: "الاسم القانوني (اختياري)",
    country: "الدولة",
    currency: "العملة",
    createButton: "إنشاء مساحة الشركة",
    loading: "جارٍ تحميل الشركات...",
    saving: "جارٍ إنشاء الشركة...",
    empty: "لا توجد شركة مرتبطة بحسابك حتى الآن.",
    emptyHint: "أنشئ مساحة شركتك للبدء في إدارة المشتريات والموردين والمخزون.",
    choose: "اختيار الشركة",
    selected: "الشركة الحالية",
    refresh: "تحديث",
    required: "يرجى إدخال اسم الشركة.",
    success: "تم إنشاء الشركة بنجاح.",
    error: "تعذر تنفيذ العملية. حاول مرة أخرى.",
    workspace: "لوحة الشركة",
    welcome: "مرحباً بك في مساحة شركتك",
    workspaceHint: "ستكون هذه نقطة التحكم في عمليات شركتك.",
    procurement: "المشتريات",
    suppliers: "الموردون",
    inventory: "المخزون",
    employees: "الموظفون",
    comingSoon: "سيتم تفعيل هذه الوحدة في المرحلة التالية.",
    countries: [
      ["AE", "الإمارات العربية المتحدة"],
      ["DZ", "الجزائر"],
      ["SA", "المملكة العربية السعودية"],
      ["QA", "قطر"],
      ["OM", "عُمان"],
      ["KW", "الكويت"],
      ["BH", "البحرين"],
      ["EG", "مصر"],
      ["FR", "فرنسا"],
      ["GB", "المملكة المتحدة"],
      ["US", "الولايات المتحدة"],
      ["OTHER", "دولة أخرى"],
    ],
  },
  fr: {
    title: "Espace entreprise",
    subtitle: "Créez votre espace entreprise ou choisissez une entreprise associée à votre compte.",
    create: "Créer une entreprise",
    companyName: "Nom de l'entreprise",
    legalName: "Raison sociale (facultatif)",
    country: "Pays",
    currency: "Devise",
    createButton: "Créer l'espace entreprise",
    loading: "Chargement des entreprises...",
    saving: "Création en cours...",
    empty: "Aucune entreprise n'est encore associée à votre compte.",
    emptyHint: "Créez votre espace pour commencer à gérer les achats, les fournisseurs et les stocks.",
    choose: "Sélectionner",
    selected: "Entreprise actuelle",
    refresh: "Actualiser",
    required: "Veuillez saisir le nom de l'entreprise.",
    success: "Entreprise créée avec succès.",
    error: "Impossible de terminer l'opération. Réessayez.",
    workspace: "Tableau de bord entreprise",
    welcome: "Bienvenue dans votre espace entreprise",
    workspaceHint: "Votre espace central pour gérer les opérations de l'entreprise.",
    procurement: "Achats",
    suppliers: "Fournisseurs",
    inventory: "Stocks",
    employees: "Employés",
    comingSoon: "Ce module sera activé dans la prochaine étape.",
    countries: [
      ["AE", "Émirats arabes unis"],
      ["DZ", "Algérie"],
      ["SA", "Arabie saoudite"],
      ["QA", "Qatar"],
      ["OM", "Oman"],
      ["KW", "Koweït"],
      ["BH", "Bahreïn"],
      ["EG", "Égypte"],
      ["FR", "France"],
      ["GB", "Royaume-Uni"],
      ["US", "États-Unis"],
      ["OTHER", "Autre pays"],
    ],
  },
  en: {
    title: "Company workspace",
    subtitle: "Create your company workspace or select a company linked to your account.",
    create: "Create a new company",
    companyName: "Company name",
    legalName: "Legal name (optional)",
    country: "Country",
    currency: "Currency",
    createButton: "Create company workspace",
    loading: "Loading companies...",
    saving: "Creating company...",
    empty: "No company is linked to your account yet.",
    emptyHint: "Create your company workspace to start managing procurement, suppliers and inventory.",
    choose: "Select company",
    selected: "Current company",
    refresh: "Refresh",
    required: "Please enter the company name.",
    success: "Company created successfully.",
    error: "The operation could not be completed. Please try again.",
    workspace: "Company dashboard",
    welcome: "Welcome to your company workspace",
    workspaceHint: "Your central workspace for managing company operations.",
    procurement: "Procurement",
    suppliers: "Suppliers",
    inventory: "Inventory",
    employees: "Employees",
    comingSoon: "This module will be activated in the next stage.",
    countries: [
      ["AE", "United Arab Emirates"],
      ["DZ", "Algeria"],
      ["SA", "Saudi Arabia"],
      ["QA", "Qatar"],
      ["OM", "Oman"],
      ["KW", "Kuwait"],
      ["BH", "Bahrain"],
      ["EG", "Egypt"],
      ["FR", "France"],
      ["GB", "United Kingdom"],
      ["US", "United States"],
      ["OTHER", "Other country"],
    ],
  },
};

const currencies = [
  ["AED", "AED — UAE Dirham"],
  ["DZD", "DZD — Algerian Dinar"],
  ["SAR", "SAR — Saudi Riyal"],
  ["QAR", "QAR — Qatari Riyal"],
  ["OMR", "OMR — Omani Rial"],
  ["KWD", "KWD — Kuwaiti Dinar"],
  ["BHD", "BHD — Bahraini Dinar"],
  ["EGP", "EGP — Egyptian Pound"],
  ["EUR", "EUR — Euro"],
  ["GBP", "GBP — British Pound"],
  ["USD", "USD — US Dollar"],
];

export default function CompanyWorkspace({ language = "ar" }) {
  const t = content[language] || content.ar;
  const rtl = language === "ar";

  const [companies, setCompanies] = useState([]);
  const [selectedId, setSelectedId] = useState("");
  const [name, setName] = useState("");
  const [legalName, setLegalName] = useState("");
  const [country, setCountry] = useState("AE");
  const [currency, setCurrency] = useState("AED");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const selectedCompany = companies.find(
    (company) => company.id === selectedId
  );

  async function loadCompanies() {
    setLoading(true);
    setError("");

    try {
      const result = await getCompanies();
      const list = Array.isArray(result) ? result : [];
      setCompanies(list);

      setSelectedId((current) => {
        if (current && list.some((company) => company.id === current)) {
          return current;
        }
        return list[0]?.id || "";
      });
    } catch {
      setError(t.error);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadCompanies();
  }, []);

  async function handleCreate(event) {
    event.preventDefault();
    setError("");
    setNotice("");

    if (!name.trim()) {
      setError(t.required);
      return;
    }

    setSaving(true);

    try {
      const result = await createCompany({
        name,
        legal_name: legalName,
        country,
        currency,
      });

      const refreshed = await getCompanies();
      const list = Array.isArray(refreshed) ? refreshed : [];

      setCompanies(list);
      setSelectedId(result.id);
      setName("");
      setLegalName("");
      setNotice(t.success);
    } catch (err) {
      setError(err.message || t.error);
    } finally {
      setSaving(false);
    }
  }

  const styles = `
    .nova-company {
      width: min(1120px, calc(100% - 36px));
      margin: 42px auto;
      color: var(--text-primary, inherit);
    }
    .nova-company-header {
      display:flex;
      align-items:center;
      justify-content:space-between;
      gap:16px;
      flex-wrap:wrap;
      margin-bottom:28px;
    }
    .nova-company-heading {
      display:flex;
      align-items:center;
      gap:14px;
    }
    .nova-company-icon {
      width:52px;height:52px;border-radius:16px;
      display:grid;place-items:center;
      background:linear-gradient(135deg,#7558df,#3b82c4);
      color:white;
    }
    .nova-company h1 {font-size:clamp(24px,4vw,32px);margin:0 0 7px;}
    .nova-company p {line-height:1.7;opacity:.75;margin:0;}
    .nova-company-panel {
      border:1px solid var(--border-color,rgba(130,130,150,.22));
      background:var(--card-bg,rgba(120,120,140,.06));
      border-radius:20px;padding:25px;margin-bottom:22px;
    }
    .nova-company-panel h2 {font-size:19px;margin:0 0 20px;}
    .nova-company-form {
      display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:17px;
    }
    .nova-company-field {display:flex;flex-direction:column;gap:8px;}
    .nova-company-field.full {grid-column:1/-1;}
    .nova-company-field label {font-size:13px;font-weight:650;}
    .nova-company-field input,.nova-company-field select {
      width:100%;min-height:47px;border-radius:11px;
      border:1px solid var(--border-color,rgba(130,130,150,.3));
      background:var(--input-bg,transparent);
      color:inherit;padding:0 13px;font:inherit;box-sizing:border-box;
    }
    .nova-company-primary,.nova-company-secondary {
      border:0;border-radius:11px;padding:13px 18px;
      display:inline-flex;align-items:center;justify-content:center;
      gap:9px;font:inherit;font-weight:700;cursor:pointer;
    }
    .nova-company-primary {background:#6752d5;color:white;}
    .nova-company-secondary {
      background:var(--card-bg,rgba(120,120,140,.1));
      color:inherit;border:1px solid var(--border-color,rgba(130,130,150,.25));
    }
    .nova-company-primary:disabled {opacity:.6;cursor:wait;}
    .nova-company-actions {display:flex;justify-content:flex-start;gap:10px;flex-wrap:wrap;margin-top:20px;}
    .nova-company-list {display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:13px;}
    .nova-company-choice {
      text-align:start;padding:17px;border-radius:15px;
      border:1px solid var(--border-color,rgba(130,130,150,.25));
      background:var(--card-bg,rgba(120,120,140,.06));
      color:inherit;cursor:pointer;display:flex;align-items:center;gap:13px;
      min-height:78px;
    }
    .nova-company-choice.active {border-color:#7965df;box-shadow:0 0 0 2px rgba(121,101,223,.14);}
    .nova-company-choice strong {display:block;margin-bottom:5px;}
    .nova-company-choice small {opacity:.7;}
    .nova-company-alert {padding:13px 15px;border-radius:12px;margin:15px 0;display:flex;gap:10px;align-items:flex-start;font-size:14px;}
    .nova-company-alert.error {background:rgba(220,65,65,.1);color:#e36b6b;}
    .nova-company-alert.success {background:rgba(35,165,110,.1);color:#31ae7b;}
    .nova-company-empty {text-align:center;padding:22px 10px;}
    .nova-company-empty-icon {margin:0 auto 12px;width:54px;height:54px;border-radius:16px;display:grid;place-items:center;background:rgba(110,90,210,.12);color:#8b79ed;}
    .nova-company-current {display:flex;align-items:center;gap:13px;margin-bottom:20px;}
    .nova-company-current h2 {margin:0 0 5px;font-size:22px;}
    .nova-company-modules {display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px;margin-top:20px;}
    .nova-company-module {padding:19px;border:1px solid var(--border-color,rgba(130,130,150,.22));border-radius:16px;background:var(--card-bg,rgba(120,120,140,.06));}
    .nova-company-module-icon {width:40px;height:40px;border-radius:12px;background:rgba(110,90,210,.12);color:#8b79ed;display:grid;place-items:center;margin-bottom:13px;}
    .nova-company-module h3 {font-size:15px;margin:0 0 7px;}
    .nova-company-module p {font-size:12px;line-height:1.6;}
    @media(max-width:700px) {
      .nova-company {width:calc(100% - 24px);margin:25px auto;}
      .nova-company-panel {padding:18px;}
      .nova-company-form {grid-template-columns:1fr;}
      .nova-company-field.full {grid-column:auto;}
      .nova-company-modules {grid-template-columns:repeat(2,minmax(0,1fr));}
    }
  `;

  return (
    <>
      <style>{styles}</style>
      <main className="nova-company" dir={rtl ? "rtl" : "ltr"}>
        <header className="nova-company-header">
          <div className="nova-company-heading">
            <div className="nova-company-icon">
              <Building2 size={25} />
            </div>
            <div>
              <h1>{t.title}</h1>
              <p>{t.subtitle}</p>
            </div>
          </div>

          <button
            type="button"
            className="nova-company-secondary"
            onClick={loadCompanies}
            disabled={loading}
          >
            <RefreshCw size={16} />
            {t.refresh}
          </button>
        </header>

        {error && (
          <div className="nova-company-alert error">
            <AlertCircle size={18} />
            <span>{error}</span>
          </div>
        )}

        {notice && (
          <div className="nova-company-alert success">
            <CheckCircle2 size={18} />
            <span>{notice}</span>
          </div>
        )}

        {loading ? (
          <section className="nova-company-panel">
            <p>{t.loading}</p>
          </section>
        ) : (
          <>
            {companies.length > 0 && (
              <section className="nova-company-panel">
                <h2>{t.choose}</h2>
                <div className="nova-company-list">
                  {companies.map((company) => (
                    <button
                      type="button"
                      key={company.id}
                      className={
                        selectedId === company.id
                          ? "nova-company-choice active"
                          : "nova-company-choice"
                      }
                      onClick={() => setSelectedId(company.id)}
                    >
                      <Building2 size={23} />
                      <span>
                        <strong>{company.name}</strong>
                        <small>
                          {company.country} · {company.currency}
                        </small>
                      </span>
                    </button>
                  ))}
                </div>
              </section>
            )}

            {!selectedCompany && (
              <section className="nova-company-panel">
                <div className="nova-company-empty">
                  <div className="nova-company-empty-icon">
                    <Building2 size={27} />
                  </div>
                  <h2>{t.empty}</h2>
                  <p>{t.emptyHint}</p>
                </div>
              </section>
            )}

            {selectedCompany && (
              <section className="nova-company-panel">
                <div className="nova-company-current">
                  <div className="nova-company-icon">
                    <BriefcaseBusiness size={24} />
                  </div>
                  <div>
                    <p>{t.selected}</p>
                    <h2>{selectedCompany.name}</h2>
                    <small>
                      {selectedCompany.country} · {selectedCompany.currency}
                    </small>
                  </div>
                </div>

                <p>{t.welcome}</p>
                <p>{t.workspaceHint}</p>

                <div className="nova-company-modules">
                  {[
                    [BriefcaseBusiness, t.procurement],
                    [Building2, t.suppliers],
                    [Wallet, t.inventory],
                    [Globe, t.employees],
                  ].map(([Icon, label]) => (
                    <article className="nova-company-module" key={label}>
                      <div className="nova-company-module-icon">
                        <Icon size={21} />
                      </div>
                      <h3>{label}</h3>
                      <p>{t.comingSoon}</p>
                    </article>
                  ))}
                </div>
              </section>
            )}

            <section className="nova-company-panel">
              <h2>{t.create}</h2>

              <form onSubmit={handleCreate}>
                <div className="nova-company-form">
                  <div className="nova-company-field">
                    <label htmlFor="nova-company-name">{t.companyName}</label>
                    <input
                      id="nova-company-name"
                      value={name}
                      onChange={(event) => setName(event.target.value)}
                      minLength={2}
                      maxLength={200}
                      required
                    />
                  </div>

                  <div className="nova-company-field">
                    <label htmlFor="nova-company-legal">{t.legalName}</label>
                    <input
                      id="nova-company-legal"
                      value={legalName}
                      onChange={(event) => setLegalName(event.target.value)}
                      maxLength={250}
                    />
                  </div>

                  <div className="nova-company-field">
                    <label htmlFor="nova-company-country">{t.country}</label>
                    <select
                      id="nova-company-country"
                      value={country}
                      onChange={(event) => setCountry(event.target.value)}
                    >
                      {t.countries.map(([code, label]) => (
                        <option key={code} value={code}>
                          {label}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="nova-company-field">
                    <label htmlFor="nova-company-currency">{t.currency}</label>
                    <select
                      id="nova-company-currency"
                      value={currency}
                      onChange={(event) => setCurrency(event.target.value)}
                    >
                      {currencies.map(([code, label]) => (
                        <option key={code} value={code}>
                          {label}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                <div className="nova-company-actions">
                  <button
                    className="nova-company-primary"
                    type="submit"
                    disabled={saving}
                  >
                    <Plus size={18} />
                    {saving ? t.saving : t.createButton}
                    <ArrowRight size={17} />
                  </button>
                </div>
              </form>
            </section>
          </>
        )}
      </main>
    </>
  );
}
