
import { useEffect, useState } from "react";
import {
  Building2,
  Plus,
  RefreshCw,
  CheckCircle2,
  AlertCircle,
  BriefcaseBusiness,
  ShoppingCart,
  FileText,
  Users,
  Boxes,
  Home,
  ClipboardList,
  Package,
  MoreHorizontal,
  X,
  ChevronDown,
  Warehouse,
  FileCheck,
} from "lucide-react";

import { getCompanies, createCompany } from "./services/api";
import ProcurementWorkspace from "./ProcurementWorkspace";
import RFQWorkspace from "./RFQWorkspace";
import EmployeeManagement from "./EmployeeManagement";
import InventoryWorkspace from "./InventoryWorkspace";
import PurchaseOrdersDirectory from "./PurchaseOrdersDirectory";

const translations = {
  ar: {
    title: "مساحة الشركة",
    subtitle: "إدارة عمليات شركتك من مكان واحد.",
    create: "إنشاء شركة جديدة",
    companyName: "اسم الشركة",
    legalName: "الاسم القانوني (اختياري)",
    country: "الدولة",
    currency: "العملة",
    createButton: "إنشاء مساحة الشركة",
    loading: "جارٍ تحميل الشركات...",
    saving: "جارٍ إنشاء الشركة...",
    empty: "لا توجد شركة مرتبطة بحسابك حتى الآن.",
    emptyHint: "أنشئ مساحة شركتك للبدء في إدارة المشتريات.",
    choose: "اختيار الشركة",
    selected: "الشركة الحالية",
    refresh: "تحديث",
    required: "يرجى إدخال اسم الشركة.",
    success: "تم إنشاء الشركة بنجاح.",
    error: "تعذر تنفيذ العملية. حاول مرة أخرى.",
    welcome: "مرحباً بك في مساحة شركتك",
    workspaceHint: "أدر عمليات المشتريات والموردين وعروض الأسعار من مكان واحد.",
    procurement: "المشتريات",
    rfq: "طلبات عروض الأسعار",
    purchaseOrders: "أوامر الشراء",
    employees: "الموظفون",
    inventory: "المخزون",
    home: "الرئيسية",
    more: "المزيد",
    close: "إغلاق",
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
      ["OT", "دولة أخرى"],
    ],
  },

  fr: {
    title: "Espace entreprise",
    subtitle: "Gérez votre entreprise depuis un seul espace.",
    create: "Créer une entreprise",
    companyName: "Nom de l'entreprise",
    legalName: "Raison sociale (facultatif)",
    country: "Pays",
    currency: "Devise",
    createButton: "Créer l'espace entreprise",
    loading: "Chargement des entreprises...",
    saving: "Création en cours...",
    empty: "Aucune entreprise n'est associée à votre compte.",
    emptyHint: "Créez votre espace pour gérer les achats.",
    choose: "Sélectionner une entreprise",
    selected: "Entreprise actuelle",
    refresh: "Actualiser",
    required: "Veuillez saisir le nom de l'entreprise.",
    success: "Entreprise créée avec succès.",
    error: "Impossible de terminer l'opération. Réessayez.",
    welcome: "Bienvenue dans votre espace entreprise",
    workspaceHint: "Gérez les achats, les fournisseurs et les demandes de prix.",
    procurement: "Achats",
    rfq: "Demandes de prix",
    purchaseOrders: "Bons de commande",
    employees: "Employés",
    inventory: "Stocks",
    home: "Accueil",
    more: "Plus",
    close: "Fermer",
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
      ["OT", "Autre pays"],
    ],
  },

  en: {
    title: "Company workspace",
    subtitle: "Manage your company operations in one place.",
    create: "Create a new company",
    companyName: "Company name",
    legalName: "Legal name (optional)",
    country: "Country",
    currency: "Currency",
    createButton: "Create company workspace",
    loading: "Loading companies...",
    saving: "Creating company...",
    empty: "No company is linked to your account yet.",
    emptyHint: "Create your workspace to manage procurement.",
    choose: "Select company",
    selected: "Current company",
    refresh: "Refresh",
    required: "Please enter the company name.",
    success: "Company created successfully.",
    error: "The operation could not be completed. Please try again.",
    welcome: "Welcome to your company workspace",
    workspaceHint: "Manage procurement, suppliers and quotation requests in one place.",
    procurement: "Procurement",
    rfq: "Requests for Quotation",
    purchaseOrders: "Purchase Orders",
    employees: "Employees",
    inventory: "Inventory",
    home: "Home",
    more: "More",
    close: "Close",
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
      ["OT", "Other country"],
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

const sections = [
  {
    id: "procurement",
    icon: ShoppingCart,
    label: "procurement",
    mobile: true,
  },
  {
    id: "inventory",
    icon: Boxes,
    label: "inventory",
    mobile: true,
  },
  {
    id: "employees",
    icon: Users,
    label: "employees",
    mobile: true,
  },
  {
    id: "rfq",
    icon: FileText,
    label: "rfq",
    mobile: false,
  },
  {
    id: "purchaseOrders",
    icon: FileCheck,
    label: "purchaseOrders",
    mobile: false,
  },
];

export default function CompanyWorkspace({ language = "ar" }) {
  const t = translations[language] || translations.ar;
  const rtl = language === "ar";

  const [companies, setCompanies] = useState([]);
  const [selectedId, setSelectedId] = useState("");
  const [activeSection, setActiveSection] = useState("procurement");
  const [moreOpen, setMoreOpen] = useState(false);

  const [name, setName] = useState("");
  const [legalName, setLegalName] = useState("");
  const [country, setCountry] = useState("AE");
  const [currency, setCurrency] = useState("AED");

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const selectedCompany = companies.find(
    (company) => String(company.id) === String(selectedId)
  );

  async function loadCompanies() {
    setLoading(true);
    setError("");

    try {
      const result = await getCompanies();
      const list = Array.isArray(result) ? result : [];

      setCompanies(list);

      setSelectedId((current) => {
        if (
          current &&
          list.some((company) => String(company.id) === String(current))
        ) {
          return current;
        }

        return list[0]?.id ? String(list[0].id) : "";
      });
    } catch (err) {
      setError(err.message || t.error);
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

    if (name.trim().length < 2) {
      setError(t.required);
      return;
    }

    setSaving(true);

    try {
      const result = await createCompany({
        name: name.trim(),
        legal_name: legalName.trim(),
        country,
        currency,
      });

      const refreshed = await getCompanies();
      const list = Array.isArray(refreshed) ? refreshed : [];

      setCompanies(list);

      const createdId = result?.id;
      const createdExists = list.some(
        (company) => String(company.id) === String(createdId)
      );

      setSelectedId(
        createdExists
          ? String(createdId)
          : list[0]?.id
            ? String(list[0].id)
            : ""
      );

      setActiveSection("procurement");
      setName("");
      setLegalName("");
      setNotice(t.success);
    } catch (err) {
      setError(err.message || t.error);
    } finally {
      setSaving(false);
    }
  }

  function selectSection(section) {
    setActiveSection(section);
    setMoreOpen(false);
  }

  const styles = `
    .nova-company {
      width: min(1440px, calc(100% - 40px));
      margin: 25px auto 45px;
      color: var(--text-primary, var(--text, inherit));
    }

    .nova-company-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 14px;
      flex-wrap: wrap;
      margin-bottom: 22px;
    }

    .nova-company-heading {
      display: flex;
      align-items: center;
      gap: 13px;
      min-width: 0;
    }

    .nova-company-icon {
      width: 43px;
      height: 43px;
      border-radius: 12px;
      display: grid;
      place-items: center;
      background: rgba(103,82,213,.12);
      color: #8977ed;
      flex-shrink: 0;
    }

    .nova-company-heading h1 {
      font-size: 21px;
      margin: 0 0 4px;
    }

    .nova-company-heading p {
      color: var(--muted, #888);
      font-size: 12px;
      margin: 0;
    }

    .nova-company-header-actions {
      display: flex;
      align-items: center;
      gap: 10px;
    }

    .nova-company-picker {
      position: relative;
    }

    .nova-company-picker select {
      min-height: 43px;
      max-width: 260px;
      border: 1px solid var(--border-color, var(--border, rgba(130,130,150,.25)));
      border-radius: 11px;
      background: var(--card-bg, var(--surface, transparent));
      color: inherit;
      padding: 0 12px;
      font: inherit;
      font-size: 12px;
    }

    .nova-company-secondary,
    .nova-company-primary {
      min-height: 43px;
      border-radius: 10px;
      padding: 0 14px;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 8px;
      font: inherit;
      font-size: 12px;
      font-weight: 700;
      cursor: pointer;
      transition: .2s ease;
    }

    .nova-company-secondary {
      background: var(--card-bg, var(--surface, rgba(120,120,140,.06)));
      color: inherit;
      border: 1px solid var(--border-color, var(--border, rgba(130,130,150,.25)));
    }

    .nova-company-primary {
      background: #6752d5;
      color: white;
      border: 1px solid #6752d5;
    }

    .nova-company-primary:disabled,
    .nova-company-secondary:disabled {
      opacity: .6;
      cursor: wait;
    }

    .nova-company-alert {
      padding: 12px 15px;
      border-radius: 11px;
      margin: 14px 0;
      display: flex;
      gap: 10px;
      align-items: flex-start;
      font-size: 13px;
    }

    .nova-company-alert.error {
      background: rgba(220,65,65,.1);
      color: #e36b6b;
    }

    .nova-company-alert.success {
      background: rgba(35,165,110,.1);
      color: #31ae7b;
    }

    .nova-company-layout {
      display: grid;
      grid-template-columns: 225px minmax(0, 1fr);
      gap: 22px;
      align-items: start;
    }

    .nova-company-sidebar {
      position: sticky;
      top: 20px;
      padding: 9px;
      border: 1px solid var(--border-color, var(--border, rgba(130,130,150,.2)));
      border-radius: 14px;
      background: var(--card-bg, var(--surface, rgba(120,120,140,.04)));
    }

    .nova-sidebar-caption {
      padding: 10px 11px 12px;
      color: var(--muted, #888);
      font-size: 10px;
      font-weight: 750;
      letter-spacing: .04em;
    }

    .nova-sidebar-item {
      width: 100%;
      min-height: 45px;
      display: flex;
      align-items: center;
      gap: 11px;
      padding: 0 12px;
      margin-bottom: 4px;
      border: 0;
      border-radius: 9px;
      background: transparent;
      color: inherit;
      text-align: start;
      font: inherit;
      font-size: 12px;
      font-weight: 650;
      cursor: pointer;
      transition: .18s ease;
    }

    .nova-sidebar-item svg {
      flex-shrink: 0;
      color: var(--muted, #888);
    }

    .nova-sidebar-item:hover {
      background: var(--surface-2, rgba(120,120,140,.08));
    }

    .nova-sidebar-item.active {
      color: #8a78ed;
      background: rgba(103,82,213,.12);
      font-weight: 750;
    }

    .nova-sidebar-item.active svg {
      color: #8a78ed;
    }

    .nova-company-content {
      min-width: 0;
    }

    .nova-company-content-heading {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      margin: 0 0 17px;
    }

    .nova-company-content-heading h2 {
      margin: 0;
      font-size: 18px;
      font-weight: 800;
    }

    .nova-company-current-name {
      color: var(--muted, #888);
      font-size: 11px;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    .nova-company-panel {
      border: 1px solid var(--border-color, var(--border, rgba(130,130,150,.22)));
      background: var(--card-bg, var(--surface, rgba(120,120,140,.04)));
      border-radius: 14px;
      padding: 22px;
      margin-bottom: 18px;
    }

    .nova-company-panel h2 {
      font-size: 18px;
      margin: 0 0 17px;
    }

    .nova-company-form {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 15px;
    }

    .nova-company-field {
      display: flex;
      flex-direction: column;
      gap: 8px;
      min-width: 0;
    }

    .nova-company-field label {
      font-size: 12px;
      font-weight: 650;
    }

    .nova-company-field input,
    .nova-company-field select {
      width: 100%;
      min-height: 46px;
      border-radius: 10px;
      border: 1px solid var(--border-color, var(--border, rgba(130,130,150,.3)));
      background: var(--input-bg, transparent);
      color: inherit;
      padding: 0 12px;
      font: inherit;
      font-size: 13px;
      box-sizing: border-box;
    }

    .nova-company-actions {
      display: flex;
      justify-content: flex-start;
      gap: 10px;
      flex-wrap: wrap;
      margin-top: 18px;
    }

    .nova-company-empty {
      text-align: center;
      padding: 28px 14px;
    }

    .nova-company-empty-icon {
      margin: 0 auto 12px;
      width: 55px;
      height: 55px;
      border-radius: 15px;
      display: grid;
      place-items: center;
      background: rgba(110,90,210,.12);
      color: #8b79ed;
    }

    .nova-company-empty h2 {
      margin: 0 0 8px;
      font-size: 18px;
    }

    .nova-company-empty p {
      color: var(--muted, #888);
      font-size: 13px;
      line-height: 1.7;
    }

    .nova-mobile-nav {
      display: none;
    }

    .nova-more-overlay {
      position: fixed;
      inset: 0;
      z-index: 90;
      background: rgba(0,0,0,.42);
      display: flex;
      align-items: flex-end;
    }

    .nova-more-sheet {
      width: 100%;
      padding: 20px 18px calc(22px + env(safe-area-inset-bottom));
      border-radius: 20px 20px 0 0;
      border: 1px solid var(--border-color, var(--border, rgba(130,130,150,.2)));
      background: var(--card-bg, var(--surface, #fff));
      color: inherit;
      box-shadow: 0 -10px 40px rgba(0,0,0,.16);
      animation: nova-sheet-in .2s ease-out;
    }

    @keyframes nova-sheet-in {
      from { transform: translateY(25px); opacity: .5; }
      to { transform: translateY(0); opacity: 1; }
    }

    .nova-more-heading {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 14px;
    }

    .nova-more-heading h3 {
      margin: 0;
      font-size: 17px;
    }

    .nova-more-close {
      width: 38px;
      height: 38px;
      display: grid;
      place-items: center;
      border: 1px solid var(--border-color, var(--border, rgba(130,130,150,.2)));
      border-radius: 10px;
      color: inherit;
      background: transparent;
      cursor: pointer;
    }

    .nova-more-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 9px;
    }

    .nova-more-option {
      min-height: 65px;
      display: flex;
      align-items: center;
      gap: 11px;
      padding: 12px;
      border: 1px solid var(--border-color, var(--border, rgba(130,130,150,.2)));
      border-radius: 11px;
      background: var(--surface-2, rgba(120,120,140,.05));
      color: inherit;
      text-align: start;
      font: inherit;
      font-size: 12px;
      font-weight: 650;
      cursor: pointer;
    }

    .nova-more-option.active {
      border-color: #7965df;
      color: #8a78ed;
      background: rgba(103,82,213,.1);
    }

    .nova-more-option svg {
      flex-shrink: 0;
    }

    @media (max-width: 900px) {
      .nova-company-layout {
        grid-template-columns: 190px minmax(0, 1fr);
        gap: 15px;
      }
    }

    @media (max-width: 700px) {
      .nova-company {
        width: calc(100% - 24px);
        margin: 20px auto 105px;
      }

      .nova-company-header {
        align-items: flex-start;
      }

      .nova-company-heading {
        gap: 10px;
      }

      .nova-company-heading h1 {
        font-size: 18px;
      }

      .nova-company-heading p {
        font-size: 11px;
      }

      .nova-company-icon {
        width: 39px;
        height: 39px;
      }

      .nova-company-header-actions {
        width: 100%;
        justify-content: space-between;
      }

      .nova-company-picker {
        flex: 1;
      }

      .nova-company-picker select {
        width: 100%;
        max-width: none;
      }

      .nova-company-layout {
        display: block;
      }

      .nova-company-sidebar {
        display: none;
      }

      .nova-company-content-heading {
        margin-bottom: 13px;
      }

      .nova-company-panel {
        padding: 16px;
      }

      .nova-company-form {
        grid-template-columns: 1fr;
      }

      .nova-mobile-nav {
        position: fixed;
        z-index: 80;
        inset-inline: 0;
        bottom: 0;
        min-height: 66px;
        padding: 5px 7px calc(5px + env(safe-area-inset-bottom));
        display: grid;
        grid-template-columns: repeat(5, minmax(0, 1fr));
        border-top: 1px solid var(--border-color, var(--border, rgba(130,130,150,.2)));
        background: var(--card-bg, var(--surface, #fff));
        box-shadow: 0 -5px 20px rgba(0,0,0,.07);
      }

      .nova-mobile-item {
        min-width: 0;
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        gap: 4px;
        border: 0;
        border-radius: 9px;
        color: var(--muted, #888);
        background: transparent;
        font: inherit;
        font-size: 10px;
        font-weight: 650;
        cursor: pointer;
      }

      .nova-mobile-item.active {
        color: #8a78ed;
        background: rgba(103,82,213,.09);
      }

      .nova-mobile-item svg {
        flex-shrink: 0;
      }

      .nova-company-content-heading h2 {
        font-size: 16px;
      }
    }

    @media (min-width: 701px) {
      .nova-more-overlay {
        display: none;
      }
    }
  `;

  const currentSection = sections.find(
    (section) => section.id === activeSection
  );

  const mobileItems = [
    { id: "home", label: t.home, icon: Home },
    { id: "procurement", label: t.procurement, icon: ShoppingCart },
    { id: "inventory", label: t.inventory, icon: Boxes },
    { id: "employees", label: t.employees, icon: Users },
    { id: "more", label: t.more, icon: MoreHorizontal },
  ];

  return (
    <>
      <style>{styles}</style>

      <main className="nova-company" dir={rtl ? "rtl" : "ltr"}>
        <header className="nova-company-header">
          <div className="nova-company-heading">
            <div className="nova-company-icon">
              <Building2 size={22} />
            </div>

            <div>
              <h1>{t.title}</h1>
              <p>{t.subtitle}</p>
            </div>
          </div>

          <div className="nova-company-header-actions">
            {companies.length > 1 && (
              <div className="nova-company-picker">
                <select
                  aria-label={t.choose}
                  value={selectedId}
                  onChange={(event) => {
                    setSelectedId(event.target.value);
                    setActiveSection("procurement");
                  }}
                >
                  {companies.map((company) => (
                    <option key={company.id} value={String(company.id)}>
                      {company.name}
                    </option>
                  ))}
                </select>
              </div>
            )}

            <button
              type="button"
              className="nova-company-secondary"
              onClick={loadCompanies}
              disabled={loading}
              aria-label={t.refresh}
              title={t.refresh}
            >
              <RefreshCw size={16} />
              {t.refresh}
            </button>
          </div>
        </header>

        {error && (
          <div className="nova-company-alert error" role="alert">
            <AlertCircle size={18} />
            <span>{error}</span>
          </div>
        )}

        {notice && (
          <div className="nova-company-alert success" role="status">
            <CheckCircle2 size={18} />
            <span>{notice}</span>
          </div>
        )}

        {loading ? (
          <section className="nova-company-panel">
            <p>{t.loading}</p>
          </section>
        ) : !selectedCompany ? (
          <section className="nova-company-panel">
            <div className="nova-company-empty">
              <div className="nova-company-empty-icon">
                <Building2 size={27} />
              </div>

              <h2>{t.empty}</h2>
              <p>{t.emptyHint}</p>
            </div>

            <h2>{t.create}</h2>

            <form onSubmit={handleCreate}>
              <div className="nova-company-form">
                <div className="nova-company-field">
                  <label htmlFor="nova-company-name">
                    {t.companyName}
                  </label>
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
                  <label htmlFor="nova-company-legal">
                    {t.legalName}
                  </label>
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
                </button>
              </div>
            </form>
          </section>
        ) : (
          <>
            <div className="nova-company-layout">
              <aside className="nova-company-sidebar">
                <div className="nova-sidebar-caption">
                  {selectedCompany.name}
                </div>

                {sections.map((section) => {
                  const Icon = section.icon;

                  return (
                    <button
                      type="button"
                      key={section.id}
                      className={
                        activeSection === section.id
                          ? "nova-sidebar-item active"
                          : "nova-sidebar-item"
                      }
                      onClick={() => selectSection(section.id)}
                    >
                      <Icon size={18} />
                      <span>{t[section.label]}</span>
                    </button>
                  );
                })}
              </aside>

              <section className="nova-company-content">
                <div className="nova-company-content-heading">
                  <h2>{t[currentSection?.label || "procurement"]}</h2>
                  <span className="nova-company-current-name">
                    {selectedCompany.name}
                  </span>
                </div>

                {activeSection === "procurement" && (
                  <ProcurementWorkspace
                    company={selectedCompany}
                    language={language}
                  />
                )}

                {activeSection === "rfq" && (
                  <RFQWorkspace
                    company={selectedCompany}
                    language={language}
                  />
                )}

                {activeSection === "purchaseOrders" && (
                  <PurchaseOrdersDirectory
                    company={selectedCompany}
                    language={language}
                  />
                )}

                {activeSection === "employees" && (
                  <EmployeeManagement
                    company={selectedCompany}
                    language={language}
                  />
                )}

                {activeSection === "inventory" && (
                  <InventoryWorkspace
                    company={selectedCompany}
                    language={language}
                  />
                )}
              </section>
            </div>

            <nav className="nova-mobile-nav" aria-label="Main navigation">
              {mobileItems.map((item) => {
                const Icon = item.icon;
                const isMore = item.id === "more";
                const active = isMore
                  ? moreOpen || ["rfq", "purchaseOrders"].includes(activeSection)
                  : item.id === "home"
                    ? false
                    : activeSection === item.id;

                return (
                  <button
                    type="button"
                    key={item.id}
                    className={
                      active ? "nova-mobile-item active" : "nova-mobile-item"
                    }
                    onClick={() => {
                      if (isMore) {
                        setMoreOpen(true);
                      } else if (item.id === "home") {
                        selectSection("procurement");
                      } else {
                        selectSection(item.id);
                      }
                    }}
                  >
                    <Icon size={20} />
                    <span>{item.label}</span>
                  </button>
                );
              })}
            </nav>

            {moreOpen && (
              <div
                className="nova-more-overlay"
                onClick={() => setMoreOpen(false)}
              >
                <section
                  className="nova-more-sheet"
                  role="dialog"
                  aria-modal="true"
                  aria-label={t.more}
                  onClick={(event) => event.stopPropagation()}
                >
                  <div className="nova-more-heading">
                    <h3>{t.more}</h3>
                    <button
                      type="button"
                      className="nova-more-close"
                      onClick={() => setMoreOpen(false)}
                      aria-label={t.close}
                    >
                      <X size={19} />
                    </button>
                  </div>

                  <div className="nova-more-grid">
                    {sections
                      .filter((section) => !section.mobile)
                      .map((section) => {
                        const Icon = section.icon;

                        return (
                          <button
                            type="button"
                            key={section.id}
                            className={
                              activeSection === section.id
                                ? "nova-more-option active"
                                : "nova-more-option"
                            }
                            onClick={() => selectSection(section.id)}
                          >
                            <Icon size={20} />
                            <span>{t[section.label]}</span>
                          </button>
                        );
                      })}
                  </div>
                </section>
              </div>
            )}
          </>
        )}
      </main>
    </>
  );
}
