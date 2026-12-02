import { useEffect, useMemo, useState } from "react";
import {
  Boxes,
  Warehouse,
  RefreshCw,
  Plus,
  AlertCircle,
  CheckCircle2,
  ArrowDownToLine,
  History,
  Package,
  ArrowLeftRight,
  ClipboardCheck,
} from "lucide-react";

import {
  getWarehouses,
  createWarehouse,
  getInventoryItems,
  createInventoryItem,
  getInventoryBalances,
  getInventoryMovements,
  receivePurchaseOrder,
  getPurchaseOrderReceivedQuantities,
} from "./services/inventory";

import InventoryOperations from "./InventoryOperations";
import InventoryAdjustment from "./InventoryAdjustment";
import { getPurchaseOrders } from "./services/awards";

const words = {
  ar: {
    title: "إدارة المخزون",
    subtitle: "المستودعات والأصناف والاستلام وحركة المخزون",
    overview: "الأرصدة",
    warehouses: "المستودعات",
    items: "الأصناف",
    movements: "حركة المخزون",
    receiving: "استلام المشتريات",
    operations: "الصرف والتحويل",
    adjustments: "الجرد والتسويات",
    addWarehouse: "إضافة مستودع",
    addItem: "إضافة صنف",
    warehouseCode: "رمز المستودع",
    warehouseName: "اسم المستودع",
    location: "الموقع",
    description: "الوصف",
    sku: "رمز الصنف SKU",
    itemName: "اسم الصنف",
    specification: "المواصفات",
    category: "الفئة",
    unit: "الوحدة",
    minimum: "الحد الأدنى للمخزون",
    warehouse: "المستودع",
    allWarehouses: "جميع المستودعات",
    quantity: "الكمية",
    available: "الرصيد الحالي",
    below: "أقل من الحد الأدنى",
    normal: "طبيعي",
    noWarehouses: "لا توجد مستودعات. أضف مستودعاً أولاً.",
    noItems: "لا توجد أصناف مسجلة.",
    noBalances: "لا توجد أرصدة مخزون حالياً.",
    noMovements: "لا توجد حركات مسجلة.",
    refresh: "تحديث",
    save: "حفظ",
    cancel: "إلغاء",
    loading: "جارٍ تحميل البيانات...",
    saving: "جارٍ الحفظ...",
    successWarehouse: "تم إنشاء المستودع بنجاح.",
    successItem: "تم إنشاء الصنف بنجاح.",
    successReceipt: "تم تسجيل استلام المواد وتحديث المخزون.",
    error: "تعذر تنفيذ العملية.",
    required: "يرجى إكمال الحقول المطلوبة.",
    receipt: "تسجيل استلام",
    purchaseOrder: "أمر الشراء",
    selectOrder: "اختر أمر شراء صادر",
    receiptNumber: "رقم سند الاستلام",
    deliveryNote: "رقم إشعار تسليم المورد",
    notes: "ملاحظات",
    inventoryItem: "الصنف في المخزون",
    ordered: "الكمية المطلوبة",
    receivedPreviously: "المستلم سابقاً",
    remaining: "الكمية المتبقية",
    fullyReceived: "اكتمل الاستلام",
    receiveNow: "الكمية المستلمة الآن",
    submitReceipt: "تأكيد الاستلام",
    noOrders: "لا توجد أوامر شراء صادرة.",
    chooseWarehouse: "اختر المستودع",
    movementType: "نوع الحركة",
    movementQuantity: "الكمية",
    movementDate: "التاريخ",
    stockStatus: "حالة المخزون",
    totalItems: "عدد الأصناف",
    totalWarehouses: "عدد المستودعات",
    receiptHelp: "يمكن تسجيل استلام جزئي. لا يمكن تجاوز الكمية المتبقية في أمر الشراء.",
    selectItem: "اختر الصنف",
    selectWarehouse: "اختر مستودعاً",
  },

  fr: {
    title: "Gestion des stocks",
    subtitle: "Entrepôts, articles, réceptions et mouvements",
    overview: "Stocks",
    warehouses: "Entrepôts",
    items: "Articles",
    movements: "Mouvements",
    receiving: "Réception",
    operations: "Sorties et transferts",
    adjustments: "Inventaire et ajustements",
    addWarehouse: "Ajouter un entrepôt",
    addItem: "Ajouter un article",
    warehouseCode: "Code entrepôt",
    warehouseName: "Nom de l'entrepôt",
    location: "Emplacement",
    description: "Description",
    sku: "Code SKU",
    itemName: "Nom de l'article",
    specification: "Spécification",
    category: "Catégorie",
    unit: "Unité",
    minimum: "Stock minimum",
    warehouse: "Entrepôt",
    allWarehouses: "Tous les entrepôts",
    quantity: "Quantité",
    available: "Stock actuel",
    below: "Sous le minimum",
    normal: "Normal",
    noWarehouses: "Aucun entrepôt. Ajoutez-en un d'abord.",
    noItems: "Aucun article enregistré.",
    noBalances: "Aucun stock disponible.",
    noMovements: "Aucun mouvement enregistré.",
    refresh: "Actualiser",
    save: "Enregistrer",
    cancel: "Annuler",
    loading: "Chargement...",
    saving: "Enregistrement...",
    successWarehouse: "Entrepôt créé.",
    successItem: "Article créé.",
    successReceipt: "Réception enregistrée et stock mis à jour.",
    error: "Impossible d'effectuer l'opération.",
    required: "Veuillez remplir les champs obligatoires.",
    receipt: "Enregistrer une réception",
    purchaseOrder: "Bon de commande",
    selectOrder: "Choisir un bon émis",
    receiptNumber: "Numéro de réception",
    deliveryNote: "Bon de livraison fournisseur",
    notes: "Notes",
    inventoryItem: "Article en stock",
    ordered: "Quantité commandée",
    receivedPreviously: "Déjà reçue",
    remaining: "Quantité restante",
    fullyReceived: "Réception complète",
    receiveNow: "Quantité reçue",
    submitReceipt: "Confirmer la réception",
    noOrders: "Aucun bon de commande émis.",
    chooseWarehouse: "Choisir un entrepôt",
    movementType: "Type de mouvement",
    movementQuantity: "Quantité",
    movementDate: "Date",
    stockStatus: "État du stock",
    totalItems: "Articles",
    totalWarehouses: "Entrepôts",
    receiptHelp: "La réception partielle est autorisée, sans dépasser le reste du bon.",
    selectItem: "Choisir un article",
    selectWarehouse: "Choisir un entrepôt",
  },

  en: {
    title: "Inventory management",
    subtitle: "Warehouses, items, receipts and stock movements",
    overview: "Balances",
    warehouses: "Warehouses",
    items: "Items",
    movements: "Movements",
    receiving: "Receiving",
    operations: "Issues and transfers",
    adjustments: "Stock count and adjustments",
    addWarehouse: "Add warehouse",
    addItem: "Add item",
    warehouseCode: "Warehouse code",
    warehouseName: "Warehouse name",
    location: "Location",
    description: "Description",
    sku: "Item SKU",
    itemName: "Item name",
    specification: "Specification",
    category: "Category",
    unit: "Unit",
    minimum: "Minimum stock",
    warehouse: "Warehouse",
    allWarehouses: "All warehouses",
    quantity: "Quantity",
    available: "Current balance",
    below: "Below minimum",
    normal: "Normal",
    noWarehouses: "No warehouses. Create one first.",
    noItems: "No inventory items registered.",
    noBalances: "No stock balances available.",
    noMovements: "No movements recorded.",
    refresh: "Refresh",
    save: "Save",
    cancel: "Cancel",
    loading: "Loading data...",
    saving: "Saving...",
    successWarehouse: "Warehouse created successfully.",
    successItem: "Inventory item created successfully.",
    successReceipt: "Receipt posted and stock updated.",
    error: "The operation could not be completed.",
    required: "Please complete the required fields.",
    receipt: "Record receipt",
    purchaseOrder: "Purchase order",
    selectOrder: "Select an issued purchase order",
    receiptNumber: "Receipt number",
    deliveryNote: "Supplier delivery note",
    notes: "Notes",
    inventoryItem: "Inventory item",
    ordered: "Ordered quantity",
    receivedPreviously: "Previously received",
    remaining: "Remaining quantity",
    fullyReceived: "Fully received",
    receiveNow: "Quantity received now",
    submitReceipt: "Confirm the receipt",
    noOrders: "No issued purchase orders.",
    chooseWarehouse: "Choose warehouse",
    movementType: "Movement type",
    movementQuantity: "Quantity",
    movementDate: "Date",
    stockStatus: "Stock status",
    totalItems: "Items",
    totalWarehouses: "Warehouses",
    receiptHelp: "Partial receipts are supported. The remaining PO quantity cannot be exceeded.",
    selectItem: "Select item",
    selectWarehouse: "Choose warehouse",
  },
};

const emptyWarehouse = {
  warehouse_code: "",
  name: "",
  location: "",
  description: "",
};

const emptyItem = {
  sku: "",
  name: "",
  description: "",
  specification: "",
  category: "",
  unit: "",
  minimum_stock: "0",
};

const css = `
.nova-inventory { color: var(--text-primary, inherit); }
.nova-inventory * { box-sizing: border-box; }
.nova-inventory .inv-panel {
  border: 1px solid var(--border-color, rgba(130,130,150,.2));
  background: var(--card-bg, rgba(120,120,140,.05));
  border-radius: 17px;
  padding: 20px;
  margin-bottom: 17px;
}
.nova-inventory .inv-head {
  display:flex; align-items:center; justify-content:space-between;
  gap:12px; flex-wrap:wrap; margin-bottom:18px;
}
.nova-inventory h2 { font-size:19px; margin:0 0 7px; }
.nova-inventory p { line-height:1.7; opacity:.75; margin:0; }
.nova-inventory .inv-tabs {
  display:flex; flex-wrap:wrap; gap:8px; padding:7px;
  border:1px solid var(--border-color, rgba(130,130,150,.2));
  border-radius:14px; margin:18px 0;
  background:var(--card-bg, rgba(120,120,140,.04));
}
.nova-inventory button, .nova-inventory input,
.nova-inventory select, .nova-inventory textarea { font:inherit; }
.nova-inventory .inv-tab, .nova-inventory .inv-btn {
  display:inline-flex; align-items:center; justify-content:center; gap:8px;
  border:1px solid var(--border-color, rgba(130,130,150,.25));
  border-radius:10px; padding:10px 14px; cursor:pointer;
  background:var(--card-bg, rgba(120,120,140,.08)); color:inherit;
}
.nova-inventory .inv-tab.active, .nova-inventory .inv-primary {
  background:#6752d5; color:white; border-color:#6752d5;
}
.nova-inventory button:disabled { opacity:.55; cursor:not-allowed; }
.nova-inventory .inv-form {
  display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:13px;
}
.nova-inventory .inv-field { display:flex; flex-direction:column; gap:7px; min-width:0; }
.nova-inventory .inv-field.full { grid-column:1/-1; }
.nova-inventory label { font-size:13px; font-weight:700; }
.nova-inventory input, .nova-inventory select, .nova-inventory textarea {
  width:100%; min-height:43px; padding:9px 11px;
  border:1px solid var(--border-color, rgba(130,130,150,.3));
  border-radius:9px; background:var(--input-bg, transparent); color:inherit;
}
.nova-inventory textarea { min-height:75px; resize:vertical; }
.nova-inventory .inv-actions { display:flex; gap:9px; flex-wrap:wrap; margin-top:15px; }
.nova-inventory .inv-table-wrap { overflow-x:auto; }
.nova-inventory table { width:100%; border-collapse:collapse; min-width:600px; }
.nova-inventory th, .nova-inventory td {
  padding:12px 10px; text-align:start;
  border-bottom:1px solid var(--border-color, rgba(130,130,150,.15));
  font-size:13px; vertical-align:middle;
}
.nova-inventory th { opacity:.7; font-weight:700; }
.nova-inventory .inv-stats {
  display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:12px; margin-bottom:17px;
}
.nova-inventory .inv-stat {
  padding:17px; border:1px solid var(--border-color, rgba(130,130,150,.2));
  border-radius:14px; background:var(--card-bg, rgba(120,120,140,.05));
}
.nova-inventory .inv-stat strong { display:block; font-size:25px; margin-top:7px; }
.nova-inventory .inv-muted { opacity:.65; font-size:12px; }
.nova-inventory .inv-alert {
  padding:12px 14px; border-radius:10px; margin:12px 0;
  background:rgba(220,65,65,.1); color:#df7373; font-size:13px;
}
.nova-inventory .inv-success {
  background:rgba(35,165,110,.1); color:#32ad7b;
}
.nova-inventory .inv-low { color:#e19a38; font-weight:700; }
.nova-inventory .inv-ok { color:#2cad83; font-weight:700; }
.nova-inventory .inv-empty { text-align:center; padding:24px 10px; opacity:.7; }
.nova-inventory .inv-line {
  border:1px solid var(--border-color, rgba(130,130,150,.2));
  border-radius:12px; padding:13px; margin:12px 0;
}
@media(max-width:700px) {
  .nova-inventory .inv-form, .nova-inventory .inv-stats { grid-template-columns:1fr; }
  .nova-inventory .inv-panel { padding:15px; }
  .nova-inventory .inv-tab { flex:1 1 45%; }
}
`;

export default function InventoryWorkspace({ company, language = "ar" }) {
  const t = words[language] || words.ar;
  const rtl = language === "ar";

  const [section, setSection] = useState("overview");
  const [warehouses, setWarehouses] = useState([]);
  const [items, setItems] = useState([]);
  const [balances, setBalances] = useState([]);
  const [movements, setMovements] = useState([]);
  const [orders, setOrders] = useState([]);
  const [warehouseFilter, setWarehouseFilter] = useState("");
  const [selectedOrder, setSelectedOrder] = useState("");
  const [receiptWarehouse, setReceiptWarehouse] = useState("");
  const [receiptNumber, setReceiptNumber] = useState("");
  const [deliveryNote, setDeliveryNote] = useState("");
  const [receiptNotes, setReceiptNotes] = useState("");
  const [receiptLines, setReceiptLines] = useState({});
  const [receiptProgress, setReceiptProgress] = useState({});
  const [receiptProgressLoading, setReceiptProgressLoading] = useState(false);
  const [warehouseForm, setWarehouseForm] = useState(emptyWarehouse);
  const [itemForm, setItemForm] = useState(emptyItem);
  const [showWarehouseForm, setShowWarehouseForm] = useState(false);
  const [showItemForm, setShowItemForm] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const issuedOrders = useMemo(
    () => orders.filter((order) => order.status === "issued"),
    [orders]
  );

  const currentOrder = issuedOrders.find(
    (order) => String(order.id) === String(selectedOrder)
  );

  async function loadData() {
    setLoading(true);
    setError("");

    try {
      const [warehouseData, itemData, balanceData, movementData, orderData] =
        await Promise.all([
          getWarehouses(company.id),
          getInventoryItems(company.id),
          getInventoryBalances(company.id, warehouseFilter),
          getInventoryMovements(company.id, warehouseFilter),
          getPurchaseOrders(company.id),
        ]);

      setWarehouses(Array.isArray(warehouseData) ? warehouseData : []);
      setItems(Array.isArray(itemData) ? itemData : []);
      setBalances(Array.isArray(balanceData) ? balanceData : []);
      setMovements(Array.isArray(movementData) ? movementData : []);
      setOrders(Array.isArray(orderData) ? orderData : []);
    } catch (err) {
      setError(err.message || t.error);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadData();
  }, [company.id, warehouseFilter]);

  useEffect(() => {
    if (!receiptWarehouse && warehouses.length) {
      setReceiptWarehouse(String(warehouses[0].id));
    }
  }, [warehouses, receiptWarehouse]);

  useEffect(() => {
    if (!selectedOrder && issuedOrders.length) {
      setSelectedOrder(String(issuedOrders[0].id));
    }
  }, [issuedOrders, selectedOrder]);

  useEffect(() => {
    if (!currentOrder) {
      setReceiptLines({});
      return;
    }

    const next = {};

    (currentOrder.items || []).forEach((line) => {
      const match = items.find((item) =>
        line.item_description?.toLowerCase().includes(item.name.toLowerCase()) ||
        item.name.toLowerCase().includes(
          line.item_description?.toLowerCase() || "###"
        )
      );

      next[line.id] = {
        purchase_order_item_id: line.id,
        item_id: match?.id || "",
        quantity: "",
        notes: "",
      };
    });

    setReceiptLines(next);
  }, [selectedOrder, items, orders]);

  async function loadReceiptProgress(orderId = selectedOrder) {
    if (!orderId) {
      setReceiptProgress({});
      return;
    }

    setReceiptProgressLoading(true);

    try {
      const result = await getPurchaseOrderReceivedQuantities(
        company.id,
        orderId
      );

      const next = {};

      (result?.lines || []).forEach((line) => {
        next[String(line.purchase_order_item_id)] = {
          ordered_quantity: Number(line.ordered_quantity || 0),
          received_quantity: Number(line.received_quantity || 0),
          remaining_quantity: Number(line.remaining_quantity || 0),
        };
      });

      setReceiptProgress(next);
    } catch (err) {
      setError(err.message || t.error);
      setReceiptProgress({});
    } finally {
      setReceiptProgressLoading(false);
    }
  }

  useEffect(() => {
    setReceiptProgress({});

    if (selectedOrder) {
      loadReceiptProgress(selectedOrder);
    }
  }, [company.id, selectedOrder]);

  async function handleCreateWarehouse(event) {
    event.preventDefault();
    setError("");
    setNotice("");

    if (
      !warehouseForm.warehouse_code.trim() ||
      warehouseForm.name.trim().length < 2
    ) {
      setError(t.required);
      return;
    }

    setSaving(true);

    try {
      await createWarehouse(company.id, {
        ...warehouseForm,
        warehouse_code: warehouseForm.warehouse_code.trim(),
        name: warehouseForm.name.trim(),
      });

      setWarehouseForm(emptyWarehouse);
      setShowWarehouseForm(false);
      setNotice(t.successWarehouse);
      await loadData();
    } catch (err) {
      setError(err.message || t.error);
    } finally {
      setSaving(false);
    }
  }

  async function handleCreateItem(event) {
    event.preventDefault();
    setError("");
    setNotice("");

    if (
      !itemForm.sku.trim() ||
      itemForm.name.trim().length < 2 ||
      !itemForm.unit.trim()
    ) {
      setError(t.required);
      return;
    }

    setSaving(true);

    try {
      await createInventoryItem(company.id, {
        ...itemForm,
        sku: itemForm.sku.trim(),
        name: itemForm.name.trim(),
        unit: itemForm.unit.trim(),
        minimum_stock: Number(itemForm.minimum_stock || 0),
      });

      setItemForm(emptyItem);
      setShowItemForm(false);
      setNotice(t.successItem);
      await loadData();
    } catch (err) {
      setError(err.message || t.error);
    } finally {
      setSaving(false);
    }
  }

  function updateReceiptLine(lineId, field, value) {
    setReceiptLines((current) => ({
      ...current,
      [lineId]: {
        ...current[lineId],
        [field]: value,
      },
    }));
  }

  async function handleReceipt(event) {
    event.preventDefault();
    setError("");
    setNotice("");

    if (!receiptWarehouse || !selectedOrder || !receiptNumber.trim()) {
      setError(t.required);
      return;
    }

    const lines = Object.values(receiptLines)
      .filter((line) => Number(line.quantity) > 0)
      .map((line) => ({
        purchase_order_item_id: line.purchase_order_item_id,
        item_id: line.item_id,
        quantity: Number(line.quantity),
        notes: line.notes || null,
      }));

    if (!lines.length || lines.some((line) => !line.item_id)) {
      setError(t.required);
      return;
    }

    setSaving(true);

    try {
      await receivePurchaseOrder(company.id, {
        warehouse_id: receiptWarehouse,
        purchase_order_id: selectedOrder,
        receipt_number: receiptNumber.trim(),
        supplier_delivery_note: deliveryNote.trim() || null,
        notes: receiptNotes.trim() || null,
        lines,
      });

      await loadReceiptProgress(selectedOrder);

      setReceiptNumber("");
      setDeliveryNote("");
      setReceiptNotes("");
      setReceiptLines({});
      setNotice(t.successReceipt);
      await loadData();
    } catch (err) {
      setError(err.message || t.error);
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <style>{css}</style>

      <section className="nova-inventory" dir={rtl ? "rtl" : "ltr"}>
        <header className="inv-head">
          <div>
            <h2>{t.title}</h2>
            <p>{t.subtitle}</p>
          </div>

          <button className="inv-btn" onClick={loadData} disabled={loading}>
            <RefreshCw size={16} /> {t.refresh}
          </button>
        </header>

        {error && (
          <div className="inv-alert">
            <AlertCircle size={16} /> {error}
          </div>
        )}

        {notice && (
          <div className="inv-alert inv-success">
            <CheckCircle2 size={16} /> {notice}
          </div>
        )}

        <nav className="inv-tabs">
          <button
            className={`inv-tab ${section === "overview" ? "active" : ""}`}
            onClick={() => setSection("overview")}
          >
            <Boxes size={16} /> {t.overview}
          </button>

          <button
            className={`inv-tab ${section === "warehouses" ? "active" : ""}`}
            onClick={() => setSection("warehouses")}
          >
            <Warehouse size={16} /> {t.warehouses}
          </button>

          <button
            className={`inv-tab ${section === "items" ? "active" : ""}`}
            onClick={() => setSection("items")}
          >
            <Package size={16} /> {t.items}
          </button>

          <button
            className={`inv-tab ${section === "receiving" ? "active" : ""}`}
            onClick={() => setSection("receiving")}
          >
            <ArrowDownToLine size={16} /> {t.receiving}
          </button>

          <button
            className={`inv-tab ${section === "movements" ? "active" : ""}`}
            onClick={() => setSection("movements")}
          >
            <History size={16} /> {t.movements}
          </button>

          <button
            className={`inv-tab ${section === "operations" ? "active" : ""}`}
            onClick={() => setSection("operations")}
          >
            <ArrowLeftRight size={16} /> {t.operations}
          </button>

          <button
            className={`inv-tab ${section === "adjustments" ? "active" : ""}`}
            onClick={() => setSection("adjustments")}
          >
            <ClipboardCheck size={16} /> {t.adjustments}
          </button>
        </nav>

        {loading ? (
          <div className="inv-panel inv-empty">{t.loading}</div>
        ) : (
          <>
            {section === "overview" && (
              <>
                <div className="inv-stats">
                  <div className="inv-stat">
                    <span>{t.totalItems}</span>
                    <strong>{items.length}</strong>
                  </div>

                  <div className="inv-stat">
                    <span>{t.totalWarehouses}</span>
                    <strong>{warehouses.length}</strong>
                  </div>

                  <div className="inv-stat">
                    <span>{t.stockStatus}</span>
                    <strong>
                      {balances.filter((row) => row.below_minimum).length}
                    </strong>
                    <span className="inv-muted">{t.below}</span>
                  </div>
                </div>

                <div className="inv-panel">
                  <div className="inv-head">
                    <h2>{t.overview}</h2>

                    <select
                      value={warehouseFilter}
                      onChange={(e) => setWarehouseFilter(e.target.value)}
                    >
                      <option value="">{t.allWarehouses}</option>

                      {warehouses.map((warehouse) => (
                        <option key={warehouse.id} value={warehouse.id}>
                          {warehouse.name}
                        </option>
                      ))}
                    </select>
                  </div>

                  {balances.length === 0 ? (
                    <div className="inv-empty">{t.noBalances}</div>
                  ) : (
                    <div className="inv-table-wrap">
                      <table>
                        <thead>
                          <tr>
                            <th>{t.sku}</th>
                            <th>{t.itemName}</th>
                            <th>{t.warehouse}</th>
                            <th>{t.available}</th>
                            <th>{t.minimum}</th>
                            <th>{t.stockStatus}</th>
                          </tr>
                        </thead>

                        <tbody>
                          {balances.map((row) => (
                            <tr key={`${row.warehouse_id}-${row.item_id}`}>
                              <td>{row.sku}</td>
                              <td>{row.item_name}</td>
                              <td>{row.warehouse_name}</td>
                              <td>{Number(row.quantity).toLocaleString()}</td>
                              <td>
                                {Number(row.minimum_stock).toLocaleString()}{" "}
                                {row.unit}
                              </td>
                              <td
                                className={
                                  row.below_minimum ? "inv-low" : "inv-ok"
                                }
                              >
                                {row.below_minimum ? t.below : t.normal}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              </>
            )}

            {section === "warehouses" && (
              <div className="inv-panel">
                <div className="inv-head">
                  <h2>{t.warehouses}</h2>

                  <button
                    className="inv-btn inv-primary"
                    onClick={() => setShowWarehouseForm((v) => !v)}
                  >
                    <Plus size={16} /> {t.addWarehouse}
                  </button>
                </div>

                {showWarehouseForm && (
                  <form onSubmit={handleCreateWarehouse}>
                    <div className="inv-form">
                      <div className="inv-field">
                        <label>{t.warehouseCode}</label>
                        <input
                          required
                          maxLength={60}
                          value={warehouseForm.warehouse_code}
                          onChange={(e) =>
                            setWarehouseForm({
                              ...warehouseForm,
                              warehouse_code: e.target.value,
                            })
                          }
                        />
                      </div>

                      <div className="inv-field">
                        <label>{t.warehouseName}</label>
                        <input
                          required
                          minLength={2}
                          maxLength={200}
                          value={warehouseForm.name}
                          onChange={(e) =>
                            setWarehouseForm({
                              ...warehouseForm,
                              name: e.target.value,
                            })
                          }
                        />
                      </div>

                      <div className="inv-field">
                        <label>{t.location}</label>
                        <input
                          value={warehouseForm.location}
                          onChange={(e) =>
                            setWarehouseForm({
                              ...warehouseForm,
                              location: e.target.value,
                            })
                          }
                        />
                      </div>

                      <div className="inv-field">
                        <label>{t.description}</label>
                        <input
                          value={warehouseForm.description}
                          onChange={(e) =>
                            setWarehouseForm({
                              ...warehouseForm,
                              description: e.target.value,
                            })
                          }
                        />
                      </div>
                    </div>

                    <div className="inv-actions">
                      <button
                        className="inv-btn inv-primary"
                        disabled={saving}
                      >
                        {saving ? t.saving : t.save}
                      </button>

                      <button
                        type="button"
                        className="inv-btn"
                        onClick={() => setShowWarehouseForm(false)}
                      >
                        {t.cancel}
                      </button>
                    </div>
                  </form>
                )}

                {warehouses.length === 0 ? (
                  <div className="inv-empty">{t.noWarehouses}</div>
                ) : (
                  <div className="inv-table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th>{t.warehouseCode}</th>
                          <th>{t.warehouseName}</th>
                          <th>{t.location}</th>
                        </tr>
                      </thead>

                      <tbody>
                        {warehouses.map((w) => (
                          <tr key={w.id}>
                            <td>{w.warehouse_code}</td>
                            <td>{w.name}</td>
                            <td>{w.location || "—"}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            )}

            {section === "items" && (
              <div className="inv-panel">
                <div className="inv-head">
                  <h2>{t.items}</h2>

                  <button
                    className="inv-btn inv-primary"
                    onClick={() => setShowItemForm((v) => !v)}
                  >
                    <Plus size={16} /> {t.addItem}
                  </button>
                </div>

                {showItemForm && (
                  <form onSubmit={handleCreateItem}>
                    <div className="inv-form">
                      <div className="inv-field">
                        <label>{t.sku}</label>
                        <input
                          required
                          maxLength={80}
                          value={itemForm.sku}
                          onChange={(e) =>
                            setItemForm({
                              ...itemForm,
                              sku: e.target.value,
                            })
                          }
                        />
                      </div>

                      <div className="inv-field">
                        <label>{t.itemName}</label>
                        <input
                          required
                          minLength={2}
                          maxLength={250}
                          value={itemForm.name}
                          onChange={(e) =>
                            setItemForm({
                              ...itemForm,
                              name: e.target.value,
                            })
                          }
                        />
                      </div>

                      <div className="inv-field">
                        <label>{t.category}</label>
                        <input
                          value={itemForm.category}
                          onChange={(e) =>
                            setItemForm({
                              ...itemForm,
                              category: e.target.value,
                            })
                          }
                        />
                      </div>

                      <div className="inv-field">
                        <label>{t.unit}</label>
                        <input
                          required
                          maxLength={30}
                          placeholder="pcs, kg, m, ton..."
                          value={itemForm.unit}
                          onChange={(e) =>
                            setItemForm({
                              ...itemForm,
                              unit: e.target.value,
                            })
                          }
                        />
                      </div>

                      <div className="inv-field">
                        <label>{t.minimum}</label>
                        <input
                          type="number"
                          min="0"
                          step="0.0001"
                          value={itemForm.minimum_stock}
                          onChange={(e) =>
                            setItemForm({
                              ...itemForm,
                              minimum_stock: e.target.value,
                            })
                          }
                        />
                      </div>

                      <div className="inv-field">
                        <label>{t.specification}</label>
                        <input
                          value={itemForm.specification}
                          onChange={(e) =>
                            setItemForm({
                              ...itemForm,
                              specification: e.target.value,
                            })
                          }
                        />
                      </div>

                      <div className="inv-field full">
                        <label>{t.description}</label>
                        <textarea
                          value={itemForm.description}
                          onChange={(e) =>
                            setItemForm({
                              ...itemForm,
                              description: e.target.value,
                            })
                          }
                        />
                      </div>
                    </div>

                    <div className="inv-actions">
                      <button
                        className="inv-btn inv-primary"
                        disabled={saving}
                      >
                        {saving ? t.saving : t.save}
                      </button>

                      <button
                        type="button"
                        className="inv-btn"
                        onClick={() => setShowItemForm(false)}
                      >
                        {t.cancel}
                      </button>
                    </div>
                  </form>
                )}

                {items.length === 0 ? (
                  <div className="inv-empty">{t.noItems}</div>
                ) : (
                  <div className="inv-table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th>{t.sku}</th>
                          <th>{t.itemName}</th>
                          <th>{t.category}</th>
                          <th>{t.unit}</th>
                          <th>{t.minimum}</th>
                        </tr>
                      </thead>

                      <tbody>
                        {items.map((item) => (
                          <tr key={item.id}>
                            <td>{item.sku}</td>
                            <td>{item.name}</td>
                            <td>{item.category || "—"}</td>
                            <td>{item.unit}</td>
                            <td>
                              {Number(item.minimum_stock).toLocaleString()}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            )}

            {section === "receiving" && (
              <div className="inv-panel">
                <div className="inv-head">
                  <h2>{t.receipt}</h2>
                </div>

                {warehouses.length === 0 || items.length === 0 ? (
                  <div className="inv-empty">
                    {warehouses.length === 0 ? t.noWarehouses : t.noItems}
                  </div>
                ) : issuedOrders.length === 0 ? (
                  <div className="inv-empty">{t.noOrders}</div>
                ) : (
                  <form onSubmit={handleReceipt}>
                    <p>{t.receiptHelp}</p>

                    <div className="inv-form" style={{ marginTop: 14 }}>
                      <div className="inv-field">
                        <label>{t.purchaseOrder}</label>
                        <select
                          value={selectedOrder}
                          onChange={(e) => setSelectedOrder(e.target.value)}
                        >
                          <option value="">{t.selectOrder}</option>

                          {issuedOrders.map((order) => (
                            <option key={order.id} value={order.id}>
                              {order.po_number} — {order.supplier_name_snapshot}
                            </option>
                          ))}
                        </select>
                      </div>

                      <div className="inv-field">
                        <label>{t.warehouse}</label>
                        <select
                          value={receiptWarehouse}
                          onChange={(e) => setReceiptWarehouse(e.target.value)}
                        >
                          <option value="">{t.selectWarehouse}</option>

                          {warehouses.map((w) => (
                            <option key={w.id} value={w.id}>
                              {w.name}
                            </option>
                          ))}
                        </select>
                      </div>

                      <div className="inv-field">
                        <label>{t.receiptNumber}</label>
                        <input
                          required
                          value={receiptNumber}
                          onChange={(e) => setReceiptNumber(e.target.value)}
                        />
                      </div>

                      <div className="inv-field">
                        <label>{t.deliveryNote}</label>
                        <input
                          value={deliveryNote}
                          onChange={(e) => setDeliveryNote(e.target.value)}
                        />
                      </div>

                      <div className="inv-field full">
                        <label>{t.notes}</label>
                        <textarea
                          value={receiptNotes}
                          onChange={(e) => setReceiptNotes(e.target.value)}
                        />
                      </div>
                    </div>

                    {currentOrder?.items?.map((line) => {
                      const state = receiptLines[line.id] || {};

                      const progress = receiptProgress[String(line.id)];

                      const orderedQuantity = Number(
                        progress?.ordered_quantity ?? line.quantity ?? 0
                      );

                      const receivedQuantity = Number(
                        progress?.received_quantity ?? 0
                      );

                      const remainingQuantity = Math.max(
                        0,
                        Number(
                          progress?.remaining_quantity ??
                            orderedQuantity - receivedQuantity
                        )
                      );

                      const isFullyReceived = remainingQuantity <= 0;

                      return (
                        <div className="inv-line" key={line.id}>
                          <strong>{line.item_description}</strong>

                          <p>
                            {t.ordered}:{" "}
                            {orderedQuantity.toLocaleString()} {line.unit}
                          </p>

                          <p>
                            {t.receivedPreviously}:{" "}
                            {receivedQuantity.toLocaleString()} {line.unit}
                          </p>

                          <p>
                            {t.remaining}:{" "}
                            {remainingQuantity.toLocaleString()} {line.unit}
                          </p>

                          {isFullyReceived && (
                            <p className="inv-ok">{t.fullyReceived}</p>
                          )}

                          <div
                            className="inv-form"
                            style={{ marginTop: 10 }}
                          >
                            <div className="inv-field">
                              <label>{t.inventoryItem}</label>

                              <select
                                required={Number(state.quantity) > 0}
                                value={state.item_id || ""}
                                disabled={isFullyReceived}
                                onChange={(e) =>
                                  updateReceiptLine(
                                    line.id,
                                    "item_id",
                                    e.target.value
                                  )
                                }
                              >
                                <option value="">{t.selectItem}</option>

                                {items
                                  .filter(
                                    (item) =>
                                      item.unit.trim().toLowerCase() ===
                                      line.unit.trim().toLowerCase()
                                  )
                                  .map((item) => (
                                    <option key={item.id} value={item.id}>
                                      {item.sku} — {item.name}
                                    </option>
                                  ))}
                              </select>
                            </div>

                            <div className="inv-field">
                              <label>{t.receiveNow}</label>

                              <input
                                type="number"
                                min="0"
                                max={remainingQuantity}
                                step="0.0001"
                                value={state.quantity || ""}
                                disabled={
                                  saving ||
                                  receiptProgressLoading ||
                                  isFullyReceived
                                }
                                onChange={(e) => {
                                  const entered = e.target.value;

                                  if (entered === "") {
                                    updateReceiptLine(
                                      line.id,
                                      "quantity",
                                      ""
                                    );
                                    return;
                                  }

                                  const numericValue = Number(entered);

                                  if (
                                    Number.isFinite(numericValue) &&
                                    numericValue >= 0 &&
                                    numericValue <= remainingQuantity
                                  ) {
                                    updateReceiptLine(
                                      line.id,
                                      "quantity",
                                      entered
                                    );
                                  }
                                }}
                              />
                            </div>

                            <div className="inv-field full">
                              <label>{t.notes}</label>

                              <input
                                value={state.notes || ""}
                                onChange={(e) =>
                                  updateReceiptLine(
                                    line.id,
                                    "notes",
                                    e.target.value
                                  )
                                }
                              />
                            </div>
                          </div>
                        </div>
                      );
                    })}

                    <div className="inv-actions">
                      <button
                        className="inv-btn inv-primary"
                        disabled={
                          saving ||
                          receiptProgressLoading ||
                          !currentOrder ||
                          !Object.values(receiptLines).some(
                            (line) => Number(line.quantity) > 0
                          )
                        }
                      >
                        {saving ? t.saving : t.submitReceipt}
                      </button>
                    </div>
                  </form>
                )}
              </div>
            )}

            {section === "operations" && (
              <InventoryOperations
                company={company}
                warehouses={warehouses}
                items={items}
                language={language}
                onSuccess={loadData}
              />
            )}

            {section === "adjustments" && (
              <InventoryAdjustment
                company={company}
                warehouses={warehouses}
                items={items}
                balances={balances}
                language={language}
                onSuccess={loadData}
              />
            )}

            {section === "movements" && (
              <div className="inv-panel">
                <div className="inv-head">
                  <h2>{t.movements}</h2>

                  <select
                    value={warehouseFilter}
                    onChange={(e) => setWarehouseFilter(e.target.value)}
                  >
                    <option value="">{t.allWarehouses}</option>

                    {warehouses.map((w) => (
                      <option key={w.id} value={w.id}>
                        {w.name}
                      </option>
                    ))}
                  </select>
                </div>

                {movements.length === 0 ? (
                  <div className="inv-empty">{t.noMovements}</div>
                ) : (
                  <div className="inv-table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th>{t.itemName}</th>
                          <th>{t.warehouse}</th>
                          <th>{t.movementType}</th>
                          <th>{t.movementQuantity}</th>
                          <th>{t.movementDate}</th>
                        </tr>
                      </thead>

                      <tbody>
                        {movements.map((m) => {
                          const item = items.find((x) => x.id === m.item_id);

                          const warehouse = warehouses.find(
                            (x) => x.id === m.warehouse_id
                          );

                          return (
                            <tr key={m.id}>
                              <td>{item?.name || m.item_id}</td>
                              <td>{warehouse?.name || m.warehouse_id}</td>
                              <td>{m.movement_type}</td>
                              <td>{Number(m.quantity).toLocaleString()}</td>
                              <td>
                                {m.created_at
                                  ? new Date(m.created_at).toLocaleString()
                                  : "—"}
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            )}
          </>
        )}
      </section>
    </>
  );
}
