
import { useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  ClipboardList,
  Plus,
  RefreshCw,
  Send,
  Truck,
  Trash2,
} from "lucide-react";
import {
  getSuppliers,
  createSupplier,
  getPurchaseRequests,
  createPurchaseRequest,
} from "./services/api";

const text = {
  ar: {
    title: "إدارة المشتريات", subtitle: "الموردون وطلبات الشراء", suppliers: "الموردون", requests: "طلبات الشراء",
    addSupplier: "إضافة مورد", newRequest: "طلب شراء جديد", name: "اسم المورد", code: "رمز المورد",
    country: "الدولة (رمز من حرفين)", email: "البريد الإلكتروني", phone: "الهاتف", whatsapp: "واتساب",
    address: "العنوان", notes: "ملاحظات", saveSupplier: "حفظ المورد", supplierEmpty: "لا يوجد موردون بعد.",
    supplierHint: "أضف موردي شركتك للبدء في تنظيم قاعدة الموردين.", requestEmpty: "لا توجد طلبات شراء بعد.",
    requestHint: "أنشئ طلب شراء لتوثيق احتياج قسمك.", department: "القسم / المشروع", description: "وصف الطلب",
    priority: "الأولوية", low: "منخفضة", normal: "عادية", high: "عالية", urgent: "عاجلة",
    requiredDate: "تاريخ الحاجة", items: "الأصناف المطلوبة", item: "وصف الصنف", specification: "المواصفات",
    quantity: "الكمية", unit: "الوحدة", unitPrice: "السعر التقديري للوحدة", addItem: "إضافة صنف",
    remove: "حذف", saveRequest: "إنشاء طلب الشراء", status: "الحالة", created: "تاريخ الإنشاء",
    draft: "مسودة", submitted: "مرسل", approved: "معتمد", rejected: "مرفوض", cancelled: "ملغى",
    refresh: "تحديث", loading: "جارٍ تحميل البيانات...", saving: "جارٍ الحفظ...",
    supplierSaved: "تمت إضافة المورد بنجاح.", requestSaved: "تم إنشاء طلب الشراء بنجاح.",
    loadError: "تعذر تحميل البيانات. حاول التحديث.", saveError: "تعذر حفظ البيانات. تحقق من الحقول وحاول مجدداً.",
    supplierRequired: "اسم المورد مطلوب (حرفان على الأقل).", itemsRequired: "أكمل وصف الصنف والكمية والوحدة لكل صنف.",
    itemCount: "عدد الأصناف", active: "نشط", company: "الشركة",
  },
  fr: {
    title: "Gestion des achats", subtitle: "Fournisseurs et demandes d'achat", suppliers: "Fournisseurs", requests: "Demandes d'achat",
    addSupplier: "Ajouter un fournisseur", newRequest: "Nouvelle demande", name: "Nom du fournisseur", code: "Code fournisseur",
    country: "Pays (code à deux lettres)", email: "E-mail", phone: "Téléphone", whatsapp: "WhatsApp",
    address: "Adresse", notes: "Notes", saveSupplier: "Enregistrer", supplierEmpty: "Aucun fournisseur.",
    supplierHint: "Ajoutez les fournisseurs de votre entreprise.", requestEmpty: "Aucune demande d'achat.",
    requestHint: "Créez une demande pour enregistrer un besoin.", department: "Département / Projet", description: "Description",
    priority: "Priorité", low: "Basse", normal: "Normale", high: "Haute", urgent: "Urgente",
    requiredDate: "Date souhaitée", items: "Articles demandés", item: "Description de l'article", specification: "Spécification",
    quantity: "Quantité", unit: "Unité", unitPrice: "Prix unitaire estimé", addItem: "Ajouter un article",
    remove: "Supprimer", saveRequest: "Créer la demande", status: "Statut", created: "Créée le",
    draft: "Brouillon", submitted: "Envoyée", approved: "Approuvée", rejected: "Rejetée", cancelled: "Annulée",
    refresh: "Actualiser", loading: "Chargement...", saving: "Enregistrement...",
    supplierSaved: "Fournisseur ajouté.", requestSaved: "Demande créée.",
    loadError: "Impossible de charger les données. Actualisez la page.", saveError: "Enregistrement impossible. Vérifiez les champs.",
    supplierRequired: "Le nom du fournisseur est obligatoire (2 caractères minimum).", itemsRequired: "Complétez la description, la quantité et l'unité de chaque article.",
    itemCount: "Articles", active: "Actif", company: "Entreprise",
  },
  en: {
    title: "Procurement management", subtitle: "Manage suppliers and purchase requests", suppliers: "Suppliers", requests: "Purchase requests",
    addSupplier: "Add supplier", newRequest: "New purchase request", name: "Supplier name", code: "Supplier code",
    country: "Country (2-letter code)", email: "Email", phone: "Phone", whatsapp: "WhatsApp",
    address: "Address", notes: "Notes", saveSupplier: "Save supplier", supplierEmpty: "No suppliers yet.",
    supplierHint: "Add your company suppliers to build the supplier directory.", requestEmpty: "No purchase requests yet.",
    requestHint: "Create a request to record a department requirement.", department: "Department / Project", description: "Request description",
    priority: "Priority", low: "Low", normal: "Normal", high: "High", urgent: "Urgent",
    requiredDate: "Required date", items: "Requested items", item: "Item description", specification: "Specification",
    quantity: "Quantity", unit: "Unit", unitPrice: "Estimated unit price", addItem: "Add item",
    remove: "Remove", saveRequest: "Create purchase request", status: "Status", created: "Created",
    draft: "Draft", submitted: "Submitted", approved: "Approved", rejected: "Rejected", cancelled: "Cancelled",
    refresh: "Refresh", loading: "Loading data...", saving: "Saving...",
    supplierSaved: "Supplier added successfully.", requestSaved: "Purchase request created successfully.",
    loadError: "Could not load data. Please refresh.", saveError: "Could not save the data. Check the fields and try again.",
    supplierRequired: "Supplier name is required (at least 2 characters).", itemsRequired: "Complete the description, quantity and unit for each item.",
    itemCount: "Items", active: "Active", company: "Company",
  },
};

const blankSupplier = () => ({
  supplier_code: "",
  name: "",
  country: "",
  email: "",
  phone: "",
  whatsapp: "",
  address: "",
  notes: "",
});

const blankItem = () => ({
  item_description: "",
  specification: "",
  quantity: "1",
  unit: "pcs",
  estimated_unit_price: "",
  notes: "",
});

const formatDate = (value, language) => {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  const locale = language === "ar" ? "ar" : language === "fr" ? "fr-FR" : "en";
  return new Intl.DateTimeFormat(locale, { dateStyle: "medium" }).format(date);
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
      description: "",
      priority: "normal",
      required_date: "",
    });
    setItems([blankItem()]);
    setRequestFormOpen(false);
  }

  async function submitSupplier(event) {
    event.preventDefault();
    setError("");
    setNotice("");

    if (supplier.name.trim().length < 2) {
      setError(t.supplierRequired);
      return;
    }

    setSaving(true);

    try {
      await createSupplier(company.id, supplier);
      resetSupplierForm();
      await loadCurrentTab();
      setNotice(t.supplierSaved);
    } catch (err) {
      setError(err.message || t.saveError);
    } finally {
      setSaving(false);
    }
  }

  async function submitRequest(event) {
    event.preventDefault();
    setError("");
    setNotice("");

    const valid =
      items.length > 0 &&
      items.every(
        (item) =>
          item.item_description.trim().length >= 2 &&
          Number(item.quantity) > 0 &&
          item.unit.trim().length > 0 &&
          (item.estimated_unit_price === "" ||
            Number(item.estimated_unit_price) >= 0)
      );

    if (!valid) {
      setError(t.itemsRequired);
      return;
    }

    setSaving(true);

    try {
      await createPurchaseRequest(company.id, {
        ...request,
        items: items.map((item) => ({
          ...item,
          quantity: Number(item.quantity),
          currency: company.currency || "AED",
        })),
      });

      resetRequestForm();
      await loadCurrentTab();
      setNotice(t.requestSaved);
    } catch (err) {
      setError(err.message || t.saveError);
    } finally {
      setSaving(false);
    }
  }

  const styles = `
    .nova-proc{margin:28px 0 24px}
    .nova-proc-head{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:15px}
    .nova-proc-head h2{font-size:21px;margin:0 0 5px}
    .nova-proc-head p{font-size:13px;opacity:.72;margin:0;line-height:1.6}
    .nova-proc-tabs,.nova-proc-actions{display:flex;gap:8px;flex-wrap:wrap}
    .nova-proc-tabs{margin:16px 0}
    .nova-proc-btn{border:1px solid var(--border-color,rgba(130,130,150,.25));border-radius:10px;padding:10px 14px;background:var(--card-bg,rgba(120,120,140,.06));color:inherit;font:inherit;font-size:13px;font-weight:700;display:inline-flex;align-items:center;gap:7px;cursor:pointer}
    .nova-proc-btn.active,.nova-proc-btn.primary{background:#6752d5;color:white;border-color:#6752d5}
    .nova-proc-btn:disabled{opacity:.55;cursor:wait}
    .nova-proc-panel,.nova-proc-card{border:1px solid var(--border-color,rgba(130,130,150,.22));background:var(--card-bg,rgba(120,120,140,.04));border-radius:15px;padding:17px;margin:12px 0}
    .nova-proc-panel h3{font-size:16px;margin:0 0 14px}
    .nova-proc-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
    .nova-proc-field{display:flex;flex-direction:column;gap:6px;min-width:0}
    .nova-proc-field.full{grid-column:1/-1}
    .nova-proc-field label{font-size:12px;font-weight:700}
    .nova-proc-field input,.nova-proc-field textarea,.nova-proc-field select{width:100%;box-sizing:border-box;padding:10px 11px;border:1px solid var(--border-color,rgba(130,130,150,.3));border-radius:9px;background:var(--input-bg,transparent);color:inherit;font:inherit;font-size:13px}
    .nova-proc-field textarea{min-height:65px;resize:vertical}
    .nova-proc-bar{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin:12px 0}
    .nova-proc-muted{font-size:12px;opacity:.72;line-height:1.6}
    .nova-proc-card strong{display:block;font-size:14px;margin-bottom:4px}
    .nova-proc-card-top{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}
    .nova-proc-tag{display:inline-flex;background:rgba(103,82,213,.13);color:#a99bf4;padding:4px 9px;border-radius:20px;font-size:11px;font-weight:700}
    .nova-proc-meta{display:flex;gap:12px;flex-wrap:wrap;margin-top:9px}
    .nova-proc-empty{text-align:center;padding:28px 12px}
    .nova-proc-empty h3{margin:8px 0}
    .nova-proc-alert{display:flex;gap:8px;padding:11px 13px;border-radius:10px;margin:12px 0;font-size:13px;line-height:1.6}
    .nova-proc-alert.error{color:#e36b6b;background:rgba(220,65,65,.1)}
    .nova-proc-alert.success{color:#31ae7b;background:rgba(35,165,110,.1)}
    .nova-proc-item{border:1px dashed var(--border-color,rgba(130,130,150,.3));border-radius:11px;padding:12px;margin:12px 0}
    .nova-proc-item-grid{display:grid;grid-template-columns:2fr 1fr 1fr 1fr;gap:9px}
    .nova-proc-item-head{display:flex;justify-content:space-between;align-items:center;gap:8px;font-size:13px;font-weight:700;margin-bottom:10px}
    .nova-proc-delete{border:0;background:transparent;color:#e36b6b;font:inherit;font-size:12px;cursor:pointer}
    @media(max-width:700px){.nova-proc-grid{grid-template-columns:1fr}.nova-proc-field.full{grid-column:auto}.nova-proc-item-grid{grid-template-columns:1fr 1fr}}
    @media(max-width:430px){.nova-proc-item-grid{grid-template-columns:1fr}}
  `;

  return (
    <>
      <style>{styles}</style>

      <section className="nova-proc" dir={rtl ? "rtl" : "ltr"}>
        <div className="nova-proc-head">
          <div>
            <h2>{t.title}</h2>
            <p>{t.subtitle} · {company.name}</p>
          </div>

          <button
            type="button"
            className="nova-proc-btn"
            onClick={loadCurrentTab}
            disabled={loading}
          >
            <RefreshCw size={15} />
            {t.refresh}
          </button>
        </div>

        <div className="nova-proc-tabs">
          <button
            type="button"
            className={`nova-proc-btn ${tab === "requests" ? "active" : ""}`}
            onClick={() => {
              setTab("requests");
              setError("");
              setNotice("");
            }}
          >
            <ClipboardList size={15} />
            {t.requests}
          </button>

          <button
            type="button"
            className={`nova-proc-btn ${tab === "suppliers" ? "active" : ""}`}
            onClick={() => {
              setTab("suppliers");
              setError("");
              setNotice("");
            }}
          >
            <Truck size={15} />
            {t.suppliers}
          </button>
        </div>

        {error && (
          <div className="nova-proc-alert error">
            <AlertCircle size={17} />
            <span>{error}</span>
          </div>
        )}

        {notice && (
          <div className="nova-proc-alert success">
            <CheckCircle2 size={17} />
            <span>{notice}</span>
          </div>
        )}

        {tab === "suppliers" ? (
          <>
            <div className="nova-proc-bar">
              <span className="nova-proc-muted">
                {suppliers.length} · {t.suppliers}
              </span>

              <button
                type="button"
                className="nova-proc-btn primary"
                onClick={() => setSupplierFormOpen((value) => !value)}
              >
                <Plus size={15} />
                {t.addSupplier}
              </button>
            </div>

            {supplierFormOpen && (
              <form className="nova-proc-panel" onSubmit={submitSupplier}>
                <h3>{t.addSupplier}</h3>

                <div className="nova-proc-grid">
                  <div className="nova-proc-field">
                    <label>{t.name} *</label>
                    <input
                      value={supplier.name}
                      onChange={(event) =>
                        setSupplierField("name", event.target.value)
                      }
                      minLength={2}
                      maxLength={200}
                      required
                    />
                  </div>

                  <div className="nova-proc-field">
                    <label>{t.code}</label>
                    <input
                      value={supplier.supplier_code}
                      onChange={(event) =>
                        setSupplierField("supplier_code", event.target.value)
                      }
                      maxLength={60}
                    />
                  </div>

                  <div className="nova-proc-field">
                    <label>{t.country}</label>
                    <input
                      value={supplier.country}
                      onChange={(event) =>
                        setSupplierField("country", event.target.value.toUpperCase())
                      }
                      maxLength={2}
                      placeholder="AE"
                    />
                  </div>

                  <div className="nova-proc-field">
                    <label>{t.email}</label>
                    <input
                      type="email"
                      value={supplier.email}
                      onChange={(event) =>
                        setSupplierField("email", event.target.value)
                      }
                      maxLength={254}
                    />
                  </div>

                  <div className="nova-proc-field">
                    <label>{t.phone}</label>
                    <input
                      type="tel"
                      value={supplier.phone}
                      onChange={(event) =>
                        setSupplierField("phone", event.target.value)
                      }
                      maxLength={40}
                    />
                  </div>

                  <div className="nova-proc-field">
                    <label>{t.whatsapp}</label>
                    <input
                      type="tel"
                      value={supplier.whatsapp}
                      onChange={(event) =>
                        setSupplierField("whatsapp", event.target.value)
                      }
                      maxLength={40}
                    />
                  </div>

                  <div className="nova-proc-field full">
                    <label>{t.address}</label>
                    <input
                      value={supplier.address}
                      onChange={(event) =>
                        setSupplierField("address", event.target.value)
                      }
                    />
                  </div>

                  <div className="nova-proc-field full">
                    <label>{t.notes}</label>
                    <textarea
                      value={supplier.notes}
                      onChange={(event) =>
                        setSupplierField("notes", event.target.value)
                      }
                    />
                  </div>
                </div>

                <div className="nova-proc-bar">
                  <button
                    type="button"
                    className="nova-proc-btn"
                    onClick={resetSupplierForm}
                  >
                    {t.remove}
                  </button>

                  <button
                    type="submit"
                    className="nova-proc-btn primary"
                    disabled={saving}
                  >
                    <Plus size={15} />
                    {saving ? t.saving : t.saveSupplier}
                  </button>
                </div>
              </form>
            )}

            {loading ? (
              <div className="nova-proc-panel nova-proc-empty">
                {t.loading}
              </div>
            ) : suppliers.length === 0 ? (
              <div className="nova-proc-panel nova-proc-empty">
                <Truck size={25} />
                <h3>{t.supplierEmpty}</h3>
                <p className="nova-proc-muted">{t.supplierHint}</p>
              </div>
            ) : (
              <div>
                {suppliers.map((item) => (
                  <article className="nova-proc-card" key={item.id}>
                    <div className="nova-proc-card-top">
                      <div>
                        <strong>{item.name}</strong>
                        <span className="nova-proc-muted">
                          {item.supplier_code || "—"} · {item.country || "—"}
                        </span>
                      </div>

                      <span className="nova-proc-tag">
                        {item.is_active ? t.active : t.cancelled}
                      </span>
                    </div>

                    <div className="nova-proc-meta nova-proc-muted">
                      {item.email && <span>{item.email}</span>}
                      {item.phone && <span>{item.phone}</span>}
                      {item.whatsapp && <span>WhatsApp: {item.whatsapp}</span>}
                      {item.address && <span>{item.address}</span>}
                    </div>
                  </article>
                ))}
              </div>
            )}
          </>
        ) : (
          <>
            <div className="nova-proc-bar">
              <span className="nova-proc-muted">
                {requests.length} · {t.requests}
              </span>

              <button
                type="button"
                className="nova-proc-btn primary"
                onClick={() => setRequestFormOpen((value) => !value)}
              >
                <Plus size={15} />
                {t.newRequest}
              </button>
            </div>

            {requestFormOpen && (
              <form className="nova-proc-panel" onSubmit={submitRequest}>
                <h3>{t.newRequest}</h3>

                <div className="nova-proc-grid">
                  <div className="nova-proc-field">
                    <label>{t.department}</label>
                    <input
                      value={request.department}
                      onChange={(event) =>
                        setRequestField("department", event.target.value)
                      }
                      maxLength={120}
                    />
                  </div>

                  <div className="nova-proc-field">
                    <label>{t.priority}</label>
                    <select
                      value={request.priority}
                      onChange={(event) =>
                        setRequestField("priority", event.target.value)
                      }
                    >
                      <option value="low">{t.low}</option>
                      <option value="normal">{t.normal}</option>
                      <option value="high">{t.high}</option>
                      <option value="urgent">{t.urgent}</option>
                    </select>
                  </div>

                  <div className="nova-proc-field">
                    <label>{t.requiredDate}</label>
                    <input
                      type="date"
                      value={request.required_date.slice(0, 10)}
                      onChange={(event) =>
                        setRequestField(
                          "required_date",
                          event.target.value
                            ? `${event.target.value}T00:00:00`
                            : ""
                        )
                      }
                    />
                  </div>

                  <div className="nova-proc-field">
                    <label>{t.description}</label>
                    <input
                      value={request.description}
                      onChange={(event) =>
                        setRequestField("description", event.target.value)
                      }
                    />
                  </div>
                </div>

                <div className="nova-proc-bar">
                  <strong>{t.items}</strong>

                  <button
                    type="button"
                    className="nova-proc-btn"
                    onClick={() =>
                      setItems((current) => [...current, blankItem()])
                    }
                  >
                    <Plus size={14} />
                    {t.addItem}
                  </button>
                </div>

                {items.map((item, index) => (
                  <div className="nova-proc-item" key={index}>
                    <div className="nova-proc-item-head">
                      <span>{t.items} #{index + 1}</span>

                      {items.length > 1 && (
                        <button
                          type="button"
                          className="nova-proc-delete"
                          onClick={() =>
                            setItems((current) =>
                              current.filter((_, i) => i !== index)
                            )
                          }
                        >
                          <Trash2 size={13} /> {t.remove}
                        </button>
                      )}
                    </div>

                    <div className="nova-proc-item-grid">
                      <div className="nova-proc-field">
                        <label>{t.item} *</label>
                        <input
                          value={item.item_description}
                          onChange={(event) =>
                            setItemField(index, "item_description", event.target.value)
                          }
                          minLength={2}
                          required
                        />
                      </div>

                      <div className="nova-proc-field">
                        <label>{t.quantity} *</label>
                        <input
                          type="number"
                          min="0.0001"
                          step="0.0001"
                          value={item.quantity}
                          onChange={(event) =>
                            setItemField(index, "quantity", event.target.value)
                          }
                          required
                        />
                      </div>

                      <div className="nova-proc-field">
                        <label>{t.unit} *</label>
                        <input
                          value={item.unit}
                          onChange={(event) =>
                            setItemField(index, "unit", event.target.value)
                          }
                          maxLength={30}
                          required
                        />
                      </div>

                      <div className="nova-proc-field">
                        <label>{t.unitPrice}</label>
                        <input
                          type="number"
                          min="0"
                          step="0.0001"
                          value={item.estimated_unit_price}
                          onChange={(event) =>
                            setItemField(index, "estimated_unit_price", event.target.value)
                          }
                        />
                      </div>
                    </div>

                    <div className="nova-proc-field" style={{ marginTop: 9 }}>
                      <label>{t.specification}</label>
                      <input
                        value={item.specification}
                        onChange={(event) =>
                          setItemField(index, "specification", event.target.value)
                        }
                      />
                    </div>
                  </div>
                ))}

                <div className="nova-proc-bar">
                  <button
                    type="button"
                    className="nova-proc-btn"
                    onClick={resetRequestForm}
                  >
                    {t.remove}
                  </button>

                  <button
                    type="submit"
                    className="nova-proc-btn primary"
                    disabled={saving}
                  >
                    <Send size={14} />
                    {saving ? t.saving : t.saveRequest}
                  </button>
                </div>
              </form>
            )}

            {loading ? (
              <div className="nova-proc-panel nova-proc-empty">
                {t.loading}
              </div>
            ) : requests.length === 0 ? (
              <div className="nova-proc-panel nova-proc-empty">
                <ClipboardList size={25} />
                <h3>{t.requestEmpty}</h3>
                <p className="nova-proc-muted">{t.requestHint}</p>
              </div>
            ) : (
              <div>
                {requests.map((item) => (
                  <article className="nova-proc-card" key={item.id}>
                    <div className="nova-proc-card-top">
                      <div>
                        <strong>{item.request_number}</strong>
                        <span className="nova-proc-muted">
                          {item.department || "—"} · {formatDate(item.created_at, language)}
                        </span>
                      </div>

                      <span className="nova-proc-tag">
                        {t[item.status] || item.status}
                      </span>
                    </div>

                    {item.description && (
                      <p className="nova-proc-muted">{item.description}</p>
                    )}

                    <div className="nova-proc-meta nova-proc-muted">
                      <span>
                        {t.priority}: {t[item.priority] || item.priority}
                      </span>
                      <span>
                        {t.itemCount}: {item.items?.length || 0}
                      </span>
                      {item.required_date && (
                        <span>
                          {t.requiredDate}: {formatDate(item.required_date, language)}
                        </span>
                      )}
                    </div>

                    {item.items?.length > 0 && (
                      <div className="nova-proc-meta nova-proc-muted">
                        {item.items.map((line) => (
                          <span key={line.id}>
                            {line.item_description} — {line.quantity} {line.unit}
                          </span>
                        ))}
                      </div>
                    )}
                  </article>
                ))}
              </div>
            )}
          </>
        )}
      </section>
    </>
  );
}
