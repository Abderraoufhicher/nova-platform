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
