import { useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  ClipboardList,
  Plus,
  RefreshCw,
  Send,
  Truck,
  Trash2,
  Search,
  CalendarDays,
  Package,
  ChevronLeft,
  X,
  Eye,
} from "lucide-react";
import {
  getSuppliers,
  createSupplier,
  getPurchaseRequests,
  createPurchaseRequest,
} from "./services/api";

const text = {
  ar: {
    title: "إدارة المشتريات", subtitle: "الموردون وطلبات الشراء",
    suppliers: "الموردون", requests: "طلبات الشراء",
    addSupplier: "إضافة مورد", newRequest: "طلب شراء جديد",
    name: "اسم المورد", code: "رمز المورد",
    country: "الدولة (رمز من حرفين)", email: "البريد الإلكتروني",
    phone: "الهاتف", whatsapp: "واتساب", address: "العنوان",
    notes: "ملاحظات", saveSupplier: "حفظ المورد",
    supplierEmpty: "لا يوجد موردون بعد.",
    supplierHint: "أضف موردي شركتك للبدء في تنظيم قاعدة الموردين.",
    requestEmpty: "لا توجد طلبات شراء بعد.",
    requestHint: "أنشئ طلب شراء لتوثيق احتياج قسمك.",
    department: "القسم / المشروع", description: "وصف الطلب",
    priority: "الأولوية", low: "منخفضة", normal: "عادية",
    high: "عالية", urgent: "عاجلة",
    requiredDate: "تاريخ الحاجة", items: "الأصناف المطلوبة",
    item: "وصف الصنف", specification: "المواصفات",
    quantity: "الكمية", unit: "الوحدة",
    unitPrice: "السعر التقديري للوحدة", addItem: "إضافة صنف",
    remove: "حذف", saveRequest: "إنشاء طلب الشراء",
    status: "الحالة", created: "تاريخ الإنشاء",
    draft: "مسودة", submitted: "مرسل", approved: "معتمد",
    rejected: "مرفوض", cancelled: "ملغى",
    refresh: "تحديث", loading: "جارٍ تحميل البيانات...",
    saving: "جارٍ الحفظ...", supplierSaved: "تمت إضافة المورد بنجاح.",
    requestSaved: "تم إنشاء طلب الشراء بنجاح.",
    loadError: "تعذر تحميل البيانات. حاول التحديث.",
    saveError: "تعذر حفظ البيانات. تحقق من الحقول وحاول مجدداً.",
    supplierRequired: "اسم المورد مطلوب (حرفان على الأقل).",
    itemsRequired: "أكمل وصف الصنف والكمية والوحدة لكل صنف.",
    itemCount: "عدد الأصناف", active: "نشط", company: "الشركة",
    search: "ابحث برقم الطلب أو القسم أو الوصف...",
    allStatuses: "جميع الحالات", noResults: "لا توجد نتائج مطابقة.",
    clearSearch: "مسح البحث", showing: "الطلبات المعروضة",
    requestNumber: "رقم الطلب", details: "تفاصيل الطلب",
    noDepartment: "غير محدد", currency: "العملة",
    cancel: "إلغاء", close: "إغلاق",
    preview: "معاينة", supplierDetails: "تفاصيل المورد", requestDetails: "تفاصيل طلب الشراء", supplierInfo: "بيانات المورد", itemDetails: "تفاصيل الأصناف", requiredBy: "تاريخ الحاجة",
  },
  fr: {
    title: "Gestion des achats", subtitle: "Fournisseurs et demandes d'achat",
    suppliers: "Fournisseurs", requests: "Demandes d'achat",
    addSupplier: "Ajouter un fournisseur", newRequest: "Nouvelle demande",
    name: "Nom du fournisseur", code: "Code fournisseur",
    country: "Pays (code à deux lettres)", email: "E-mail",
    phone: "Téléphone", whatsapp: "WhatsApp", address: "Adresse",
    notes: "Notes", saveSupplier: "Enregistrer",
    supplierEmpty: "Aucun fournisseur.",
    supplierHint: "Ajoutez les fournisseurs de votre entreprise.",
    requestEmpty: "Aucune demande d'achat.",
    requestHint: "Créez une demande pour enregistrer un besoin.",
    department: "Département / Projet", description: "Description",
    priority: "Priorité", low: "Basse", normal: "Normale",
    high: "Haute", urgent: "Urgente",
    requiredDate: "Date souhaitée", items: "Articles demandés",
    item: "Description de l'article", specification: "Spécification",
    quantity: "Quantité", unit: "Unité",
    unitPrice: "Prix unitaire estimé", addItem: "Ajouter un article",
    remove: "Supprimer", saveRequest: "Créer la demande",
    status: "Statut", created: "Créée le",
    draft: "Brouillon", submitted: "Envoyée", approved: "Approuvée",
    rejected: "Rejetée", cancelled: "Annulée",
    refresh: "Actualiser", loading: "Chargement...",
    saving: "Enregistrement...", supplierSaved: "Fournisseur ajouté.",
    requestSaved: "Demande créée.",
    loadError: "Impossible de charger les données. Actualisez la page.",
    saveError: "Enregistrement impossible. Vérifiez les champs.",
    supplierRequired: "Le nom du fournisseur est obligatoire (2 caractères minimum).",
    itemsRequired: "Complétez la description, la quantité et l'unité de chaque article.",
    itemCount: "Articles", active: "Actif", company: "Entreprise",
    search: "Rechercher par numéro, département ou description...",
    allStatuses: "Tous les statuts", noResults: "Aucun résultat correspondant.",
    clearSearch: "Effacer", showing: "Demandes affichées",
    requestNumber: "Numéro", details: "Détails",
    noDepartment: "Non défini", currency: "Devise",
    cancel: "Annuler", close: "Fermer",
    preview: "Aperçu", supplierDetails: "Détails du fournisseur", requestDetails: "Détails de la demande", supplierInfo: "Informations fournisseur", itemDetails: "Détails des articles", requiredBy: "Date souhaitée",
  },
  en: {
    title: "Procurement management", subtitle: "Manage suppliers and purchase requests",
    suppliers: "Suppliers", requests: "Purchase requests",
    addSupplier: "Add supplier", newRequest: "New purchase request",
    name: "Supplier name", code: "Supplier code",
    country: "Country (2-letter code)", email: "Email",
    phone: "Phone", whatsapp: "WhatsApp", address: "Address",
    notes: "Notes", saveSupplier: "Save supplier",
    supplierEmpty: "No suppliers yet.",
    supplierHint: "Add your company suppliers to build the supplier directory.",
    requestEmpty: "No purchase requests yet.",
    requestHint: "Create a request to record a department requirement.",
    department: "Department / Project", description: "Request description",
    priority: "Priority", low: "Low", normal: "Normal",
    high: "High", urgent: "Urgent",
    requiredDate: "Required date", items: "Requested items",
    item: "Item description", specification: "Specification",
    quantity: "Quantity", unit: "Unit",
    unitPrice: "Estimated unit price", addItem: "Add item",
    remove: "Remove", saveRequest: "Create purchase request",
    status: "Status", created: "Created",
    draft: "Draft", submitted: "Submitted", approved: "Approved",
    rejected: "Rejected", cancelled: "Cancelled",
    refresh: "Refresh", loading: "Loading data...",
    saving: "Saving...", supplierSaved: "Supplier added successfully.",
    requestSaved: "Purchase request created successfully.",
    loadError: "Could not load data. Please refresh.",
    saveError: "Could not save the data. Check the fields and try again.",
    supplierRequired: "Supplier name is required (at least 2 characters).",
    itemsRequired: "Complete the description, quantity and unit for each item.",
    itemCount: "Items", active: "Active", company: "Company",
    search: "Search by request number, department or description...",
    allStatuses: "All statuses", noResults: "No matching results.",
    clearSearch: "Clear search", showing: "Requests shown",
    requestNumber: "Request number", details: "Request details",
    noDepartment: "Not specified", currency: "Currency",
    cancel: "Cancel", close: "Close",
    preview: "Preview", supplierDetails: "Supplier details", requestDetails: "Purchase request details", supplierInfo: "Supplier information", itemDetails: "Item details", requiredBy: "Required by",
  },
};

const blankSupplier = () => ({
  supplier_code: "", name: "", country: "", email: "",
  phone: "", whatsapp: "", address: "", notes: "",
});

const blankItem = () => ({
  item_description: "", specification: "", quantity: "1",
  unit: "pcs", estimated_unit_price: "", notes: "",
});

const formatDate = (value, language) => {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  const locale = language === "ar" ? "ar" : language === "fr" ? "fr-FR" : "en";
  return new Intl.DateTimeFormat(locale, { dateStyle: "medium" }).format(date);
};

const statusClass = (status) => {
  const map = {
    draft: "draft",
    submitted: "submitted",
    approved: "approved",
    rejected: "rejected",
    cancelled: "cancelled",
  };
  return map[String(status || "").toLowerCase()] || "draft";
};

const priorityClass = (priority) => {
  const map = {
    low: "low",
    normal: "normal",
    high: "high",
    urgent: "urgent",
  };
  return map[String(priority || "").toLowerCase()] || "normal";
};

export default function ProcurementWorkspace({ company, language = "ar" }) {
  const t = text[language] || text.ar;
  const rtl = language === "ar";

  const [tab, setTab] = useState("requests");
  const [suppliers, setSuppliers] = useState([]);
  const [requests, setRequests] = useState([]);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [supplierFormOpen, setSupplierFormOpen] = useState(false);
  const [requestFormOpen, setRequestFormOpen] = useState(false);
  const [supplier, setSupplier] = useState(blankSupplier);
  const [searchTerm, setSearchTerm] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [previewRecord, setPreviewRecord] = useState(null);

  const [request, setRequest] = useState({
    department: "",
    description: "",
    priority: "normal",
    required_date: "",
  });

  const [items, setItems] = useState([blankItem()]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function loadCurrentTab() {
    if (!company?.id) return;

    setLoading(true);
    setError("");

    try {
      if (tab === "suppliers") {
        const result = await getSuppliers(company.id);
        setSuppliers(Array.isArray(result) ? result : []);
      } else {
        const result = await getPurchaseRequests(company.id);
        setRequests(Array.isArray(result) ? result : []);
      }
    } catch {
      setError(t.loadError);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadCurrentTab();
  }, [company?.id, tab]);

  const filteredRequests = useMemo(() => {
    const term = searchTerm.trim().toLowerCase();

    return requests.filter((item) => {
      const matchesStatus =
        statusFilter === "all" ||
        String(item.status || "").toLowerCase() === statusFilter;

      const searchable = [
        item.request_number,
        item.department,
        item.description,
        item.priority,
        ...(item.items || []).map((line) => line.item_description),
      ].filter(Boolean).join(" ").toLowerCase();

      return matchesStatus && (!term || searchable.includes(term));
    });
  }, [requests, searchTerm, statusFilter]);

  function setSupplierField(field, value) {
    setSupplier((current) => ({ ...current, [field]: value }));
  }

  function setRequestField(field, value) {
    setRequest((current) => ({ ...current, [field]: value }));
  }

  function setItemField(index, field, value) {
    setItems((current) =>
      current.map((item, i) =>
        i === index ? { ...item, [field]: value } : item
      )
    );
  }

  function resetSupplierForm() {
    setSupplier(blankSupplier());
    setSupplierFormOpen(false);
  }

  function resetRequestForm() {
    setRequest({
      department: "",
