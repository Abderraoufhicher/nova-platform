
import { useEffect, useRef, useState } from "react";
import {
  Building2,
  Plus,
  RefreshCw,
  CheckCircle2,
  AlertCircle,
  FileText,
  FileSpreadsheet,
  Users,
  Boxes,
  MoreHorizontal,
  X,
  FileCheck,
  Calculator,
  Banknote,
  Code2,
  Mail,
  Bot,
  LayoutDashboard,
  BarChart3,
  Menu,
  Minus,
  Maximize2,
  Minimize2,
} from "lucide-react";

import { getCompanies, createCompany } from "./services/api";
import EmployeeManagement from "./EmployeeManagement";
import InventoryWorkspace from "./InventoryWorkspace";
import PurchaseOrdersDirectory from "./PurchaseOrdersDirectory";
import AccountsWorkspace from "./AccountsWorkspace";
import VendorsDirectory from "./VendorsDirectory";
import EmailSendersWorkspace from "./EmailSendersWorkspace";
import AgentControlCenter from "./AgentControlCenter";
import AgentReportsWorkspace from "./AgentReportsWorkspace";
import DeveloperWorkspace from "./DeveloperWorkspace";
import CopilotWorkspace from "./CopilotWorkspace";
import DeveloperModulesPanel from "./DeveloperModulesPanel";
import EmployeeRequestsPanel from "./EmployeeRequestsPanel";
import DashboardOverview from "./DashboardOverview";
import ItemsManagement from "./ItemsManagement";
import ChequeRequestsWorkspace from "./ChequeRequestsWorkspace";
import PaymentTermsWorkspace from "./PaymentTermsWorkspace";
import ProcurementReports from "./ProcurementReports";
import SupplierQuotationsDirectory from "./SupplierQuotationsDirectory";

const translations = {
  ar: {
    title: "مساحة العمل",
    subtitle: "إدارة عمليات الشركة من مكان واحد",
    create: "إنشاء شركة جديدة",
    companyName: "اسم الشركة",
    legalName: "الاسم القانوني (اختياري)",
    country: "الدولة",
    currency: "العملة",
    createButton: "إنشاء مساحة الشركة",
    loading: "جارٍ تحميل الشركات...",
    saving: "جارٍ إنشاء الشركة...",
    empty: "لا توجد شركة مرتبطة بحسابك حتى الآن",
    emptyHint: "أنشئ مساحة شركتك للبدء في إدارة المشتريات والمخزون.",
    choose: "اختيار الشركة",
    refresh: "تحديث البيانات",
    required: "يرجى إدخال اسم الشركة.",
    success: "تم إنشاء الشركة وتجهيز أدوار الوكلاء الستة المشتركة. أضف الموردين والمواد والموظفين لبدء التشغيل.",
    error: "تعذر تنفيذ العملية. حاول مرة أخرى.",
    procurement: "المشتريات",
    purchaseOrders: "أوامر الشراء",
    supplierQuotations: "عروض أسعار الموردين",
    vendors: "الموردون",
    accounts: "الحسابات",
    chequeRequests: "طلبات الشيكات",
    email: "إعدادات البريد الإلكتروني",
    agents: "مركز التحكم بالوكلاء",
    copilot: "مساعد الشركة الذكي",
    developer: "مطور الشركة الذكي",
    agentReports: "تقارير الوكلاء",
    dashboard: "لوحة التحكم",
    employees: "الموظفون",
    humanResources: "الموارد البشرية",
    inventory: "المخزون",
    items: "المواد",
    procurementReports: "تقارير المشتريات",
    paymentTerms: "شروط الدفع",
    paymentTerm: "شرط الدفع",
    more: "المزيد",
    close: "إغلاق",
    modules: "وحدات النظام",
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
    title: "Espace de travail",
    subtitle: "Gérez les opérations de votre entreprise au même endroit",
    create: "Créer une entreprise",
    companyName: "Nom de l'entreprise",
    legalName: "Raison sociale (facultatif)",
    country: "Pays",
    currency: "Devise",
    createButton: "Créer l'espace entreprise",
    loading: "Chargement des entreprises...",
    saving: "Création en cours...",
    empty: "Aucune entreprise n'est associée à votre compte",
    emptyHint: "Créez votre espace pour commencer à gérer les achats et les stocks.",
    choose: "Sélectionner une entreprise",
    refresh: "Actualiser les données",
    required: "Veuillez saisir le nom de l'entreprise.",
    success: "Entreprise créée et six rôles d’agents NOVA provisionnés. Ajoutez vos fournisseurs, articles et employés pour commencer.",
    error: "Impossible de terminer l'opération. Réessayez.",
    procurement: "Achats",
    purchaseOrders: "Bons de commande",
    supplierQuotations: "Offres des fournisseurs",
    vendors: "Fournisseurs",
    accounts: "Comptabilité",
    chequeRequests: "Demandes de chèques",
    email: "Paramètres e-mail",
    agents: "Centre de contrôle des agents",
    copilot: "Copilot de l’entreprise",
    developer: "Développeur IA de l’entreprise",
    agentReports: "Rapports des agents",
    dashboard: "Tableau de bord",
    employees: "Employés",
    humanResources: "Ressources humaines",
    inventory: "Stocks",
    items: "Articles",
    procurementReports: "Rapports des achats",
    paymentTerms: "Conditions de paiement",
    paymentTerm: "Condition de paiement",
    more: "Plus",
    close: "Fermer",
    modules: "Modules",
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
    title: "Workspace",
    subtitle: "Manage your company operations in one place",
    create: "Create a new company",
    companyName: "Company name",
    legalName: "Legal name (optional)",
    country: "Country",
    currency: "Currency",
    createButton: "Create company workspace",
    loading: "Loading companies...",
    saving: "Creating company...",
    empty: "No company is linked to your account yet",
    emptyHint: "Create your workspace to start managing procurement and inventory.",
    choose: "Select company",
    refresh: "Refresh data",
    required: "Please enter the company name.",
    success: "Company created and the six shared NOVA agent roles provisioned. Add suppliers, items and employees to start using the workflows.",
    error: "The operation could not be completed. Please try again.",
    procurement: "Procurement",
    purchaseOrders: "Purchase Orders",
    supplierQuotations: "Supplier Quotations",
    vendors: "Vendors",
    accounts: "Accounts",
    chequeRequests: "Cheque Requests",
    email: "Email Settings",
    agents: "Agent Control Center",
    copilot: "Company Copilot",
    developer: "Company AI Developer",
    agentReports: "Agent Report",
    dashboard: "Dashboard",
    employees: "Employees",
    humanResources: "Human Resources",
    inventory: "Inventory",
    items: "Items",
    procurementReports: "Procurement Reports",
    paymentTerms: "Payment Terms",
    paymentTerm: "Payment Term",
    more: "More",
    close: "Close",
    modules: "Modules",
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
  { id: "dashboard", icon: LayoutDashboard, label: "dashboard", mobile: true },
  { id: "copilot", icon: Bot, label: "copilot", mobile: true },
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
    id: "humanResources",
    icon: Users,
    label: "humanResources",
    mobile: true,
  },
  {
    id: "vendors",
    icon: Users,
    label: "vendors",
    mobile: false,
  },
  {
    id: "supplierQuotations",
    icon: FileSpreadsheet,
    label: "supplierQuotations",
    mobile: false,
  },
  {
    id: "purchaseOrders",
    icon: FileCheck,
    label: "purchaseOrders",
    mobile: false,
  },
  {
    id: "items",
    icon: Boxes,
    label: "items",
    mobile: false,
  },
  { id: "procurementReports", icon: BarChart3, label: "procurementReports", mobile: false },
  { id: "agentReports", icon: BarChart3, label: "agentReports", mobile: false },
  { id: "paymentTerms", icon: FileText, label: "paymentTerms", mobile: false },
  {
    id: "accounts",
    icon: Calculator,
    label: "accounts",
    mobile: false,
  },
  {
    id: "chequeRequests",
    icon: Banknote,
    label: "chequeRequests",
    mobile: false,
  },
  {
    id: "email",
    icon: Mail,
    label: "email",
    mobile: false,
  },
  {
    id: "agents",
    icon: Bot,
    label: "agents",
    mobile: false,
  },
  {
    id: "developer",
    icon: Code2,
    label: "developer",
    mobile: false,
  },
];

export default function CompanyWorkspace({ language = "ar", openCreateOnMount = false, onCreateFormOpened }) {
  const t = translations[language] || translations.ar;
  const rtl = ["ar", "fa", "ur", "ps", "he"].includes(language);

  const [companies, setCompanies] = useState([]);
  const [selectedId, setSelectedId] = useState("");
  const [activeSection, setActiveSection] = useState("dashboard");
  const [moreOpen, setMoreOpen] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [floatingWindowSection, setFloatingWindowSection] = useState("");
  const [floatingWindowMinimized, setFloatingWindowMinimized] = useState(false);
  const [floatingWindowMaximized, setFloatingWindowMaximized] = useState(false);
  const [floatingWindowPosition, setFloatingWindowPosition] = useState(null);
  const floatingWindowRef = useRef(null);
  const floatingWindowDrag = useRef(null);

  useEffect(() => {
    const moveWindow = (event) => {
      const drag = floatingWindowDrag.current;
      const panel = floatingWindowRef.current;
      if (!drag || !panel || event.pointerId !== drag.pointerId) return;
      const maxX = Math.max(8, window.innerWidth - panel.offsetWidth - 8);
      const maxY = Math.max(8, window.innerHeight - panel.offsetHeight - 8);
      setFloatingWindowPosition({
        x: Math.min(maxX, Math.max(8, event.clientX - drag.offsetX)),
        y: Math.min(maxY, Math.max(8, event.clientY - drag.offsetY)),
      });
    };
    const stopWindowDrag = (event) => {
      if (floatingWindowDrag.current?.pointerId !== event.pointerId) return;
      floatingWindowDrag.current = null;
    };
    window.addEventListener("pointermove", moveWindow);
    window.addEventListener("pointerup", stopWindowDrag);
    window.addEventListener("pointercancel", stopWindowDrag);
    return () => {
      window.removeEventListener("pointermove", moveWindow);
      window.removeEventListener("pointerup", stopWindowDrag);
      window.removeEventListener("pointercancel", stopWindowDrag);
    };
  }, []);

  function openFloatingWindow(sectionId = activeSection) {
    if (!sectionId || !selectedCompany) return;
    setFloatingWindowSection(sectionId);
    if (!floatingWindowPosition) {
      setFloatingWindowPosition({
        x: Math.max(8, Math.round((window.innerWidth - Math.min(900, window.innerWidth - 32)) / 2)),
        y: Math.max(8, Math.round((window.innerHeight - Math.min(window.innerHeight * 0.78, window.innerHeight - 32)) / 2)),
      });
    }
    setFloatingWindowMinimized(false);
    setFloatingWindowMaximized(false);
  }

  function startFloatingWindowDrag(event) {
    if (event.target.closest("button, a, input, select, textarea")) return;
    if (floatingWindowMaximized) return;
    const rect = event.currentTarget.parentElement.getBoundingClientRect();
    floatingWindowDrag.current = {
      offsetX: event.clientX - rect.left,
      offsetY: event.clientY - rect.top,
      pointerId: event.pointerId,
    };
    setFloatingWindowPosition({ x: rect.left, y: rect.top });
    event.preventDefault();
  }

  const [name, setName] = useState("");
  const [legalName, setLegalName] = useState("");
  const [country, setCountry] = useState("AE");
  const [currency, setCurrency] = useState("AED");

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [showCreateForm, setShowCreateForm] = useState(Boolean(openCreateOnMount));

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

  useEffect(() => {
    if (!openCreateOnMount) return;
    setShowCreateForm(true);
    onCreateFormOpened?.();
  }, [openCreateOnMount, onCreateFormOpened]);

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

      setActiveSection("agents");
      setShowCreateForm(false);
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
    setSidebarOpen(false);
  }

  function renderSectionContent(sectionId) {
    switch (sectionId) {
      case "dashboard": return <DashboardOverview company={selectedCompany} language={language} onNavigate={selectSection} />;
      case "copilot": return <CopilotWorkspace company={selectedCompany} language={language} />;
      case "vendors": return <VendorsDirectory company={selectedCompany} language={language} onOpenAccounts={() => setActiveSection("accounts")} onOpenPurchaseOrders={() => setActiveSection("purchaseOrders")} />;
      case "items": return <ItemsManagement company={selectedCompany} language={language} />;
      case "procurementReports": return <ProcurementReports company={selectedCompany} language={language} />;
      case "paymentTerms": return <PaymentTermsWorkspace company={selectedCompany} language={language} variant="terms" />;
      case "paymentTerm": return <PaymentTermsWorkspace company={selectedCompany} language={language} variant="term" />;
      case "supplierQuotations": return <SupplierQuotationsDirectory company={selectedCompany} language={language} />;
      case "purchaseOrders": return <PurchaseOrdersDirectory company={selectedCompany} language={language} onOpenAccounts={() => setActiveSection("accounts")} onOpenInventory={() => setActiveSection("inventory")} />;
      case "accounts": return <AccountsWorkspace company={selectedCompany} language={language} />;
      case "chequeRequests": return <ChequeRequestsWorkspace company={selectedCompany} language={language} />;
      case "email": return <EmailSendersWorkspace company={selectedCompany} language={language} />;
      case "agents": return <AgentControlCenter company={selectedCompany} language={language} onNavigate={selectSection} />;
      case "developer": return <DeveloperWorkspace company={selectedCompany} language={language} />;
      case "agentReports": return <AgentReportsWorkspace company={selectedCompany} language={language} />;
      case "employees": return <><EmployeeRequestsPanel company={selectedCompany} language={language} /><EmployeeManagement company={selectedCompany} language={language} /></>;
      case "humanResources": return <DeveloperModulesPanel company={selectedCompany} language={language} titleOverride={t.humanResources} />;
      case "inventory": return <InventoryWorkspace company={selectedCompany} language={language} />;
      default: return null;
    }
  }

  const mobileItems = [
    { id: "dashboard", label: t.dashboard, icon: LayoutDashboard },
    { id: "copilot", label: t.copilot, icon: Bot },
    { id: "purchaseOrders", label: t.purchaseOrders, icon: FileCheck },
    { id: "agents", label: t.agents, icon: Bot },
    { id: "more", label: t.more, icon: MoreHorizontal },
  ];

  const styles = `
    .nova-company {
      width: min(1500px, calc(100% - 48px));
      margin: 22px auto 48px;
      color: var(--text-primary, var(--text, inherit));
      min-width: 0;
    }

    .nova-company-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
      flex-wrap: wrap;
      margin-bottom: 22px;
    }

    .nova-company-heading {
      display: flex;
      align-items: center;
      gap: 12px;
      min-width: 0;
    }

    .nova-company-icon {
      width: 44px;
      height: 44px;
      flex-shrink: 0;
      display: grid;
      place-items: center;
      border-radius: 13px;
      color: var(--accent, #7865dc);
      background: var(--accent-soft, rgba(103,82,213,.12));
    }

    .nova-company-heading h2 {
      margin: 0 0 4px;
      font-size: 17px;
      font-weight: 800;
    }

    .nova-company-heading p {
      margin: 0;
      color: var(--muted, #888);
      font-size: 12px;
      line-height: 1.6;
    }

    .nova-company-header-actions {
      display: flex;
      align-items: center;
      gap: 10px;
    }

    .nova-company-picker select {
      min-height: 40px;
      max-width: 250px;
      padding: 0 12px;
      border: 1px solid var(--border, rgba(130,130,150,.25));
      border-radius: 9px;
      color: inherit;
      background: var(--surface, transparent);
      font: inherit;
      font-size: 12px;
    }

    .nova-company-refresh {
      width: 40px;
      height: 40px;
      display: grid;
      place-items: center;
      border: 1px solid var(--border, rgba(130,130,150,.25));
      border-radius: 9px;
      color: var(--muted, #888);
      background: var(--surface, transparent);
      cursor: pointer;
    }

    .nova-company-refresh:hover {
      color: var(--accent, #7865dc);
      background: var(--accent-soft, rgba(103,82,213,.08));
    }

    .nova-company-refresh:disabled {
      opacity: .55;
      cursor: wait;
    }

    .nova-company-alert {
      display: flex;
      align-items: flex-start;
      gap: 10px;
      padding: 11px 13px;
      margin: 12px 0;
      border-radius: 9px;
      font-size: 12px;
      line-height: 1.6;
    }

    .nova-company-alert.error {
      color: var(--danger, #d84b4b);
      background: rgba(220,65,65,.09);
    }

    .nova-company-alert.success {
      color: var(--success, #239c70);
      background: rgba(35,165,110,.09);
    }

    .nova-company-layout {
      display: grid;
      grid-template-columns: 220px minmax(0, 1fr);
      gap: 20px;
      align-items: start;
    }

    .nova-company-sidebar {
      position: sticky;
      top: 20px;
      padding: 7px;
      border: 1px solid var(--border, rgba(130,130,150,.2));
      border-radius: 12px;
      background: var(--surface, transparent);
    }

    .nova-sidebar-caption {
      padding: 10px 10px;
      color: var(--muted, #888);
      font-size: 10px;
      font-weight: 750;
      text-transform: uppercase;
      letter-spacing: .04em;
    }

    .nova-sidebar-item {
      width: 100%;
      min-height: 42px;
      display: flex;
      align-items: center;
      gap: 10px;
      padding: 0 11px;
      margin-bottom: 3px;
      border: 0;
      border-radius: 8px;
      color: var(--text, inherit);
      background: transparent;
      text-align: start;
      font: inherit;
      font-size: 12px;
      font-weight: 650;
      cursor: pointer;
      transition: background .15s ease, color .15s ease;
    }

    .nova-sidebar-item svg {
      flex-shrink: 0;
      color: var(--muted, #888);
    }

    .nova-sidebar-item:hover {
      background: var(--surface-2, rgba(120,120,140,.07));
    }

    .nova-sidebar-item.active {
      color: var(--accent, #7865dc);
      background: var(--accent-soft, rgba(103,82,213,.12));
      font-weight: 750;
    }

    .nova-sidebar-item.active svg {
      color: var(--accent, #7865dc);
    }

    .nova-company-content {
      min-width: 0;
      font-size: 12px;
      line-height: 1.55;
    }

    /* Unified typography for every module displayed inside the workspace */
    .nova-company-content h1 {
      font-size: 18px !important;
      line-height: 1.4 !important;
    }

    .nova-company-content h2 {
      font-size: 16px !important;
      line-height: 1.45 !important;
    }

    .nova-company-content h3 {
      font-size: 14px !important;
      line-height: 1.45 !important;
    }

    .nova-company-content h4,
    .nova-company-content h5,
    .nova-company-content h6 {
      font-size: 13px !important;
      line-height: 1.45 !important;
    }

    .nova-company-content p,
    .nova-company-content label,
    .nova-company-content li,
    .nova-company-content td,
    .nova-company-content th,
    .nova-company-content legend,
    .nova-company-content dt,
    .nova-company-content dd {
      font-size: 12px !important;
      line-height: 1.6;
    }

    .nova-company-content small,
    .nova-company-content .muted,
    .nova-company-content .nova-proc-muted,
    .nova-company-content .nova-rfq-meta,
    .nova-company-content .nova-rfq-reference {
      font-size: 11px !important;
    }

    .nova-company-content button,
    .nova-company-content input,
    .nova-company-content select,
    .nova-company-content textarea {
      font-size: 12px !important;
    }

    .nova-company-content table {
      font-size: 12px !important;
    }

    .nova-company-content th,
    .nova-company-content td {
      padding-top: 8px;
      padding-bottom: 8px;
    }

    .nova-company-panel {
      padding: 20px;
      border: 1px solid var(--border, rgba(130,130,150,.2));
      border-radius: 12px;
      background: var(--surface, transparent);
    }

    .nova-company-form-heading {
      display: flex;
      align-items: center;
      gap: 12px;
      margin-bottom: 18px;
    }

    .nova-company-form-heading h2 {
      margin: 0 0 5px;
      font-size: 16px;
    }

    .nova-company-form-heading p {
      margin: 0;
      color: var(--muted, #888);
      font-size: 12px;
      line-height: 1.6;
    }

    .nova-company-empty-icon {
      width: 46px;
      height: 46px;
      display: grid;
      place-items: center;
      flex-shrink: 0;
      border-radius: 12px;
      color: var(--accent, #7865dc);
      background: var(--accent-soft, rgba(103,82,213,.12));
    }

    .nova-company-form {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 14px;
    }

    .nova-company-field {
      display: flex;
      flex-direction: column;
      gap: 7px;
      min-width: 0;
    }

    .nova-company-field label {
      font-size: 12px;
      font-weight: 700;
    }

    .nova-company-field input,
    .nova-company-field select {
      width: 100%;
      min-height: 42px;
      box-sizing: border-box;
      padding: 0 11px;
      border: 1px solid var(--border, rgba(130,130,150,.3));
      border-radius: 8px;
      color: inherit;
      background: var(--input-bg, transparent);
      font: inherit;
      font-size: 12px;
    }

    .nova-company-field input:focus,
    .nova-company-field select:focus {
      outline: 2px solid var(--accent, #7865dc);
      outline-offset: 1px;
    }

    .nova-company-actions {
      display: flex;
      gap: 10px;
      margin-top: 18px;
    }

    .nova-company-primary {
      min-height: 42px;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 8px;
      padding: 0 15px;
      border: 0;
      border-radius: 8px;
      color: white;
      background: var(--accent, #6752d5);
      font: inherit;
      font-size: 12px;
      font-weight: 750;
      cursor: pointer;
    }

    .nova-company-primary:disabled {
      opacity: .6;
      cursor: wait;
    }

    .nova-company-loading {
      padding: 24px 18px;
      border: 1px solid var(--border, rgba(130,130,150,.2));
      border-radius: 11px;
      color: var(--muted, #888);
      background: var(--surface, transparent);
      font-size: 12px;
    }

    .nova-floating-window-launch {
      min-height: 40px;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 8px;
      padding: 0 12px;
      border: 1px solid var(--accent, #3B82F6);
      border-radius: 9px;
      color: var(--accent, #3B82F6);
      background: var(--accent-soft, rgba(59,130,246,.1));
      font: inherit;
      font-size: 12px;
      font-weight: 750;
      cursor: pointer;
      white-space: nowrap;
    }

    .nova-floating-window {
      position: fixed;
      z-index: 1400;
      display: flex;
      flex-direction: column;
      width: min(900px, calc(100vw - 32px));
      height: min(78vh, calc(100vh - 32px));
      min-width: min(360px, calc(100vw - 16px));
      min-height: 260px;
      max-width: calc(100vw - 16px);
      max-height: calc(100vh - 16px);
      overflow: auto;
      resize: both;
      border: 1px solid var(--border, rgba(130,130,150,.25));
      border-radius: 13px;
      color: var(--text, inherit);
      background: var(--surface, #fff);
      box-shadow: 0 22px 70px rgba(0,0,0,.28);
    }

    .nova-floating-window.maximized {
      inset: 8px !important;
      width: auto !important;
      height: auto !important;
      max-width: none;
      max-height: none;
      resize: none;
    }

    .nova-floating-window.minimized {
      height: 52px !important;
      min-height: 52px;
      resize: none;
      overflow: hidden;
    }

    .nova-floating-window-bar {
      min-height: 50px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding: 0 12px;
      border-bottom: 1px solid var(--border, rgba(130,130,150,.2));
      background: var(--surface-2, rgba(120,120,140,.06));
      cursor: grab;
      user-select: none;
      touch-action: none;
      flex: 0 0 auto;
    }

    .nova-floating-window-bar:active { cursor: grabbing; }

    .nova-floating-window-title {
      display: flex;
      align-items: center;
      gap: 9px;
      min-width: 0;
      font-size: 13px;
      font-weight: 800;
    }

    .nova-floating-window-controls {
      display: flex;
      align-items: center;
      gap: 5px;
      flex: 0 0 auto;
    }

    .nova-floating-window-controls button {
      width: 31px;
      height: 31px;
      display: grid;
      place-items: center;
      border: 1px solid var(--border, rgba(130,130,150,.2));
      border-radius: 7px;
      color: inherit;
      background: var(--surface, #fff);
      cursor: pointer;
    }

    .nova-floating-window-body {
      min-height: 0;
      flex: 1 1 auto;
      overflow: auto;
      padding: 12px;
    }

    .nova-floating-window-body > * { min-width: 0; }

    .nova-mobile-nav {
      display: none;
    }

    .nova-more-overlay {
      position: fixed;
      inset: 0;
      z-index: 100;
      display: flex;
      align-items: flex-end;
      background: rgba(0,0,0,.42);
    }

    .nova-more-sheet {
      width: 100%;
      box-sizing: border-box;
      padding: 18px 17px calc(20px + env(safe-area-inset-bottom));
      border: 1px solid var(--border, rgba(130,130,150,.2));
      border-radius: 18px 18px 0 0;
      color: var(--text, inherit);
      background: var(--surface, #fff);
      box-shadow: 0 -10px 40px rgba(0,0,0,.16);
      animation: nova-sheet-in .2s ease-out;
    }

    @keyframes nova-sheet-in {
      from { transform: translateY(22px); opacity: .5; }
      to { transform: translateY(0); opacity: 1; }
    }

    .nova-more-heading {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 13px;
    }

    .nova-more-heading h3 {
      margin: 0;
      font-size: 15px;
    }

    .nova-more-close {
      width: 38px;
      height: 38px;
      display: grid;
      place-items: center;
      border: 1px solid var(--border, rgba(130,130,150,.2));
      border-radius: 9px;
      color: inherit;
      background: transparent;
      cursor: pointer;
    }

    .nova-more-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 8px;
    }

    .nova-more-option {
      min-height: 58px;
      display: flex;
      align-items: center;
      gap: 10px;
      padding: 10px;
      border: 1px solid var(--border, rgba(130,130,150,.2));
      border-radius: 9px;
      color: inherit;
      background: var(--surface-2, rgba(120,120,140,.05));
      text-align: start;
      font: inherit;
      font-size: 12px;
      font-weight: 650;
      cursor: pointer;
    }

    .nova-more-option.active {
      border-color: var(--accent, #7865dc);
      color: var(--accent, #7865dc);
      background: var(--accent-soft, rgba(103,82,213,.1));
    }

    @media (max-width: 900px) {
      .nova-company-layout {
        grid-template-columns: 195px minmax(0, 1fr);
        gap: 15px;
      }
    }

    @media (max-width: 700px) {
      .nova-company {
        width: calc(100% - 24px);
        margin: 16px auto 105px;
      }

      .nova-company-header {
        align-items: flex-start;
      }

      .nova-company-heading h2 {
        font-size: 16px;
      }

      .nova-company-heading p {
        font-size: 11px;
      }

      .nova-company-icon {
        width: 40px;
        height: 40px;
      }

      .nova-company-header-actions {
        width: 100%;
        flex-wrap: wrap;
      }

      .nova-floating-window {
        inset: 8px !important;
        width: auto !important;
        height: auto !important;
        min-width: 0;
        min-height: 0;
        max-width: none;
        max-height: none;
        resize: none;
      }

      .nova-floating-window-body { padding: 8px; }

      .nova-company-picker {
        flex: 1;
        min-width: 0;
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

      .nova-company-panel {
        padding: 16px;
      }

      .nova-company-form {
        grid-template-columns: 1fr;
        gap: 12px;
      }

      .nova-company-actions {
        position: sticky;
        bottom: 75px;
        padding: 9px 0;
        background: var(--surface, transparent);
      }

      .nova-company-primary {
        width: 100%;
        min-height: 43px;
      }

      .nova-mobile-nav {
        position: fixed;
        z-index: 80;
        inset-inline: 0;
        bottom: 0;
        min-height: 64px;
        padding: 5px 7px calc(5px + env(safe-area-inset-bottom));
        display: grid;
        grid-template-columns: repeat(4, minmax(0, 1fr));
        border-top: 1px solid var(--border, rgba(130,130,150,.2));
        background: var(--surface, #fff);
        box-shadow: 0 -5px 20px rgba(0,0,0,.07);
      }

      .nova-mobile-item {
        min-width: 0;
        min-height: 50px;
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        gap: 4px;
        border: 0;
        border-radius: 8px;
        color: var(--muted, #888);
        background: transparent;
        font: inherit;
        font-size: 10px;
        font-weight: 650;
        cursor: pointer;
      }

      .nova-mobile-item.active {
        color: var(--accent, #7865dc);
        background: var(--accent-soft, rgba(103,82,213,.09));
      }

      .nova-mobile-item svg {
        flex-shrink: 0;
      }
    }

    @media (min-width: 701px) {
      .nova-more-overlay {
        display: none;
      }
    }

    @media (prefers-reduced-motion: reduce) {
      .nova-more-sheet {
        animation: none;
      }

      .nova-sidebar-item {
        transition: none;
      }
    }
  `;

  return (
    <>
      <style>{styles}</style>

      <main className="nova-company" dir={rtl ? "rtl" : "ltr"}>
        <header className="nova-company-header">
          <button type="button" className="nova-sidebar-toggle" aria-label="Open navigation" aria-expanded={sidebarOpen} onClick={() => setSidebarOpen(v => !v)}><Menu size={19}/></button>
          <div className="nova-company-heading">
            <div className="nova-company-icon">
              <Building2 size={21} />
            </div>

            <div>
              <h2>{selectedCompany?.name || t.title}</h2>
              <p>{t.subtitle}</p>
            </div>
          </div>

          <div className="nova-company-header-actions">
            {selectedCompany && (
              <button
                type="button"
                className="nova-floating-window-launch"
                onClick={() => openFloatingWindow(activeSection)}
                title={language === "ar" ? "فتح القسم الحالي في نافذة عائمة" : language === "fr" ? "Ouvrir le module actuel dans une fenêtre" : "Open current section in a floating window"}
              >
                {(() => { const ActiveIcon = sections.find((item) => item.id === activeSection)?.icon || LayoutDashboard; return <ActiveIcon size={16} />; })()}
                {language === "ar" ? "فتح القسم كنافذة" : language === "fr" ? "Ouvrir en fenêtre" : "Open section in window"}
              </button>
            )}
            {companies.length > 1 && (
              <div className="nova-company-picker">
                <select
                  aria-label={t.choose}
                  value={selectedId}
                  onChange={(event) => {
                    setSelectedId(event.target.value);
                    setActiveSection("purchaseOrders");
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
              className="nova-company-refresh"
              onClick={loadCompanies}
              disabled={loading}
              aria-label={t.refresh}
              title={t.refresh}
            >
              <RefreshCw size={16} />
            </button>
          </div>
        </header>

        {error && (
          <div className="nova-company-alert error" role="alert">
            <AlertCircle size={17} />
            <span>{error}</span>
          </div>
        )}

        {notice && (
          <div className="nova-company-alert success" role="status">
            <CheckCircle2 size={17} />
            <span>{notice}</span>
          </div>
        )}

        {showCreateForm && selectedCompany && !loading && (
          <section className="nova-company-panel" style={{ marginBottom: 18 }}>
            <div className="nova-company-form-heading">
              <div className="nova-company-empty-icon"><Building2 size={23} /></div>
              <div>
                <h2>{t.create}</h2>
                <p>{t.emptyHint}</p>
              </div>
            </div>
            <form onSubmit={handleCreate}>
              <div className="nova-company-form">
                <div className="nova-company-field">
                  <label htmlFor="nova-company-name-new">{t.companyName}</label>
                  <input id="nova-company-name-new" value={name} onChange={(event) => setName(event.target.value)} minLength={2} maxLength={200} required />
                </div>
                <div className="nova-company-field">
                  <label htmlFor="nova-company-legal-new">{t.legalName}</label>
                  <input id="nova-company-legal-new" value={legalName} onChange={(event) => setLegalName(event.target.value)} maxLength={250} />
                </div>
                <div className="nova-company-field">
                  <label htmlFor="nova-company-country-new">{t.country}</label>
                  <select id="nova-company-country-new" value={country} onChange={(event) => setCountry(event.target.value)}>
                    {t.countries.map(([code, label]) => <option key={code} value={code}>{label}</option>)}
                  </select>
                </div>
                <div className="nova-company-field">
                  <label htmlFor="nova-company-currency-new">{t.currency}</label>
                  <select id="nova-company-currency-new" value={currency} onChange={(event) => setCurrency(event.target.value)}>
                    {currencies.map(([code, label]) => <option key={code} value={code}>{label}</option>)}
                  </select>
                </div>
              </div>
              <div className="nova-company-actions">
                <button className="nova-company-primary" type="submit" disabled={saving}>
                  <Plus size={16} />{saving ? t.saving : t.createButton}
                </button>
                <button type="button" className="nova-company-refresh" onClick={() => setShowCreateForm(false)} aria-label={t.close} title={t.close}><X size={16}/></button>
              </div>
            </form>
          </section>
        )}

        {loading ? (
          <section className="nova-company-loading" aria-live="polite">
            {t.loading}
          </section>
        ) : !selectedCompany ? (
          <section className="nova-company-panel">
            <div className="nova-company-form-heading">
              <div className="nova-company-empty-icon">
                <Building2 size={23} />
              </div>

              <div>
                <h2>{t.empty}</h2>
                <p>{t.emptyHint}</p>
              </div>
            </div>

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
                  <Plus size={16} />
                  {saving ? t.saving : t.createButton}
                </button>
              </div>
            </form>
          </section>
        ) : (
          <>
            <div className="nova-company-layout">
              {sidebarOpen && <button className="nova-sidebar-backdrop" aria-label="Close navigation" onClick={() => setSidebarOpen(false)} />}
              <aside className={sidebarOpen ? "nova-company-sidebar is-open" : "nova-company-sidebar"}>
                
                <div className="nova-sidebar-caption">
                  {t.modules}
                </div>

                {sections.map((section) => {
                  const Icon = section.icon;

                  return (
                    <button
                      type="button"
                      key={section.id}
                      className={
                        activeSection === (section.target || section.id)
                          ? "nova-sidebar-item active"
                          : "nova-sidebar-item"
                      }
                      onClick={() => selectSection(section.target || section.id)}
                    >
                      <Icon size={17} />
                      <span>{t[section.label]}</span>
                    </button>
                  );
                })}
              </aside>

              <section className="nova-company-content">
                {renderSectionContent(activeSection)}
              </section>
            </div>

            <nav className="nova-mobile-nav" aria-label={t.modules}>
              {mobileItems.map((item) => {
                const Icon = item.icon;
                const isMore = item.id === "more";

                const active = isMore
                  ? moreOpen || activeSection === "purchaseOrders" || activeSection === "items" || activeSection === "chequeRequests"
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
                      } else {
                        selectSection(item.id);
                      }
                    }}
                  >
                    <Icon size={19} />
                    <span>{item.label}</span>
                  </button>
                );
              })}
            </nav>

            {floatingWindowSection && selectedCompany && (
              <section
                ref={floatingWindowRef}
                className={`nova-floating-window${floatingWindowMaximized ? " maximized" : ""}${floatingWindowMinimized ? " minimized" : ""}`}
                style={!floatingWindowMaximized ? { left: floatingWindowPosition?.x ?? 24, top: floatingWindowPosition?.y ?? 24 } : undefined}
                role="dialog"
                aria-label={t[sections.find((item) => item.id === floatingWindowSection)?.label] || t.title}
              >
                <header className="nova-floating-window-bar" onPointerDown={startFloatingWindowDrag}>
                  <div className="nova-floating-window-title">
                    {(() => { const WindowIcon = sections.find((item) => item.id === floatingWindowSection)?.icon || LayoutDashboard; return <WindowIcon size={17} />; })()}
                    <span>{t[sections.find((item) => item.id === floatingWindowSection)?.label] || t.title}</span>
                  </div>
                  <div className="nova-floating-window-controls">
                    <button type="button" title={language === "ar" ? "تصغير" : "Minimize"} aria-label={language === "ar" ? "تصغير" : "Minimize"} onPointerDown={(event) => event.stopPropagation()} onClick={() => setFloatingWindowMinimized(v => !v)}>
                      {floatingWindowMinimized ? <Maximize2 size={15} /> : <Minus size={15} />}
                    </button>
                    <button type="button" title={floatingWindowMaximized ? (language === "ar" ? "استعادة الحجم" : "Restore") : (language === "ar" ? "تكبير" : "Maximize")} aria-label={floatingWindowMaximized ? "Restore" : "Maximize"} onPointerDown={(event) => event.stopPropagation()} onClick={() => setFloatingWindowMaximized(v => !v)}>
                      {floatingWindowMaximized ? <Minimize2 size={15} /> : <Maximize2 size={15} />}
                    </button>
                    <button type="button" title={t.close} aria-label={t.close} onPointerDown={(event) => event.stopPropagation()} onClick={() => setFloatingWindowSection("")}><X size={15} /></button>
                  </div>
                </header>
                {!floatingWindowMinimized && (
                  <div className="nova-floating-window-body" dir={rtl ? "rtl" : "ltr"}>
                    {renderSectionContent(floatingWindowSection)}
                  </div>
                )}
              </section>
            )}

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
                      <X size={18} />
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
                            <Icon size={19} />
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
