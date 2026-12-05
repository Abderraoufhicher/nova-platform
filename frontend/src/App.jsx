import { useEffect, useRef, useState } from "react";
import {
  ArrowRight,
  ArrowLeft,
  Eye,
  EyeOff,
  Globe,
  LockKeyhole,
  Mail,
  Moon,
  Sun,
  UserRound,
  ShieldCheck,
  RefreshCw,
  LogOut,
  Package,
  Building2,
  CheckCircle2,
  AlertCircle,
  ChevronDown,
  Palette,
  RotateCcw,
  X,
} from "lucide-react";

import CompanyWorkspace from "./CompanyWorkspace";
import { NOVA_LANGUAGES, normalizeNovaLanguage, novaLanguageLabel } from "./i18n/languages";

import {
  login,
  getCurrentUser,
  logout,
  getToken,
  verifyEmail,
  resendVerification,
  forgotPassword,
  resetPassword,
  getUserUIPreferences,
  saveUserUIPreferences,
  requestCompanyRegistration,
  approveCompanyRegistration,
} from "./services/api";


// Storage access can throw in restricted/private browser contexts. Keep startup resilient.
function safeStorageGet(storageName, key, fallback = null) {
  try { return window[storageName]?.getItem(key) ?? fallback; } catch { return fallback; }
}
function safeStorageSet(storageName, key, value) {
  try { window[storageName]?.setItem(key, value); } catch { /* Storage is optional; the app must still render. */ }
}
function safeStorageRemove(storageName, key) {
  try { window[storageName]?.removeItem(key); } catch { /* Storage is optional; the app must still render. */ }
}

const translations = {
  ar: {
    tagline: "منصة المشتريات الذكية للشركات",
    welcome: "مرحباً بك في NOVA",
    subtitle: "منصة موحدة لإدارة المشتريات والموردين والمخزون وعمليات شركتك.",
    login: "تسجيل الدخول",
    register: "إنشاء حساب",
    createCompanyEntry: "إنشاء شركة جديدة",
    companyRequestTitle: "طلب إنشاء شركة",
    companyRequestSubtitle: "أدخل بيانات الشركة وبياناتك الشخصية كمدير. سيُرسل الطلب إلى إدارة NOVA للمراجعة والموافقة.",
    companyName: "اسم الشركة",
    legalName: "الاسم القانوني للشركة (اختياري)",
    countryCode: "رمز الدولة (مثال AE)",
    currencyCode: "رمز العملة (مثال AED)",
    submitCompanyRequest: "إرسال طلب إنشاء الشركة",
    companyRequestSubmitted: "تم استلام طلبك بنجاح. سيُراجع من إدارة NOVA، ولن تتمكن من الدخول أو استخدام الوكلاء قبل الموافقة والتحقق من بريدك.",
    companyApprovalTitle: "مراجعة طلب إنشاء شركة",
    companyApprovalSubtitle: "اضغط على زر الموافقة لتفعيل الشركة وحساب مديرها. لن يتم تفعيل الحساب قبل هذه الخطوة.",
    approveCompany: "الموافقة وتفعيل الشركة",
    companyApproved: "تمت الموافقة على الشركة. أُرسل إلى مقدم الطلب رابط التحقق من بريده الإلكتروني؛ ويمكنه الدخول بعد التحقق.",
    createCompanyLoginHint: "سجّل الدخول أولاً، وبعدها ستظهر لك استمارة إنشاء الشركة.",
    createTitle: "أنشئ حسابك",
    loginTitle: "مرحباً بعودتك",
    loginSubtitle: "أدخل بياناتك للوصول إلى منصة NOVA.",
    name: "الاسم الكامل",
    email: "البريد الإلكتروني",
    password: "كلمة المرور",
    confirmPassword: "تأكيد كلمة المرور",
    phone: "رقم الهاتف (اختياري)",
    loginButton: "دخول إلى حسابي",
    registerButton: "إنشاء الحساب",
    forgot: "نسيت كلمة المرور؟",
    noAccount: "ليس لديك حساب؟",
    haveAccount: "لديك حساب بالفعل؟",
    createNow: "أنشئ حسابك",
    loginNow: "سجل الدخول",
    forgotTitle: "استعادة كلمة المرور",
    forgotSubtitle: "أدخل بريدك الإلكتروني لاستلام تعليمات الاستعادة.",
    sendReset: "إرسال رابط الاستعادة",
    resend: "إعادة إرسال رسالة التفعيل",
    resendTitle: "تفعيل البريد الإلكتروني",
    resendSubtitle: "أدخل بريدك الإلكتروني لإعادة إرسال رابط التفعيل.",
    verifyTitle: "التحقق من البريد الإلكتروني",
    verifying: "جارٍ التحقق من بريدك الإلكتروني...",
    resetTitle: "تعيين كلمة مرور جديدة",
    resetButton: "حفظ كلمة المرور الجديدة",
    passwordHint: "8 أحرف على الأقل، مع حرف كبير وصغير ورقم.",
    secure: "حماية وأمان لحسابك",
    verified: "تم التحقق من بريدك الإلكتروني بنجاح. يمكنك تسجيل الدخول الآن.",
    resetSuccess: "تم تغيير كلمة المرور بنجاح. يمكنك تسجيل الدخول.",
    emailSent: "إذا كان الحساب موجوداً، فستصلك رسالة بالتعليمات المطلوبة.",
    resendSent: "إذا كان الحساب يحتاج إلى التفعيل، فستصلك رسالة جديدة.",
    accountCreated: "تم إنشاء الحساب، لكن تعذر إرسال رسالة التفعيل. يمكنك طلب إرسالها مجدداً بعد إعداد خدمة البريد.",
    dashboard: "لوحة التحكم",
    signedIn: "تم تسجيل الدخول بنجاح",
    accountInfo: "معلومات الحساب",
    status: "حالة البريد الإلكتروني",
    confirmed: "مؤكد",
    pending: "بانتظار التفعيل",
    logout: "تسجيل الخروج",
    dashboardSubtitle: "إدارة المشتريات والموردين والمخزون وعمليات الشركة من مكان واحد.",
    errorGeneric: "حدث خطأ. يرجى المحاولة مرة أخرى.",
    passwordMismatch: "كلمتا المرور غير متطابقتين.",
    required: "يرجى ملء جميع الحقول المطلوبة.",
    invalidLink: "الرابط غير صالح أو انتهت صلاحيته.",
    back: "العودة إلى تسجيل الدخول",
    language: "اللغة",
    theme: "المظهر",
    light: "الوضع الفاتح",
    dark: "الوضع الداكن",
    footer: "NOVA Procurement Platform",
    rights: "جميع الحقوق محفوظة.",
    account: "الحساب",
    loginSuccess: "مرحباً بك، تم تسجيل الدخول بنجاح.",
  },

  fr: {
    tagline: "La plateforme intelligente des achats d'entreprise",
    welcome: "Bienvenue sur NOVA",
    subtitle: "Une plateforme unifiée pour gérer les achats, les fournisseurs, les stocks et les opérations de votre entreprise.",
    login: "Connexion",
    register: "Créer un compte",
    createCompanyEntry: "Créer une entreprise",
    companyRequestTitle: "Demande de création d’entreprise",
    companyRequestSubtitle: "Saisissez les informations de l’entreprise et vos coordonnées en tant qu’administrateur. La demande sera envoyée à NOVA pour approbation.",
    companyName: "Nom de l’entreprise",
    legalName: "Raison sociale (facultatif)",
    countryCode: "Code pays (ex. AE)",
    currencyCode: "Devise (ex. AED)",
    submitCompanyRequest: "Envoyer la demande",
    companyRequestSubmitted: "Votre demande a été reçue. Elle sera examinée par NOVA. Aucun accès à l’entreprise ou aux agents ne sera possible avant l’approbation et la vérification de votre e-mail.",
    companyApprovalTitle: "Examen de la demande d’entreprise",
    companyApprovalSubtitle: "Confirmez l’approbation pour activer l’entreprise et le compte de son administrateur.",
    approveCompany: "Approuver et activer l’entreprise",
    companyApproved: "Entreprise approuvée. Un lien de vérification a été envoyé au demandeur. Il pourra se connecter après vérification.",
    createCompanyLoginHint: "Connectez-vous d’abord pour accéder au formulaire de création de l’entreprise.",
    createTitle: "Créez votre compte",
    loginTitle: "Heureux de vous revoir",
    loginSubtitle: "Entrez vos identifiants pour accéder à NOVA.",
    name: "Nom complet",
    email: "Adresse e-mail",
    password: "Mot de passe",
    confirmPassword: "Confirmer le mot de passe",
    phone: "Téléphone (facultatif)",
    loginButton: "Se connecter",
    registerButton: "Créer mon compte",
    forgot: "Mot de passe oublié ?",
    noAccount: "Vous n'avez pas de compte ?",
    haveAccount: "Vous avez déjà un compte ?",
    createNow: "Créer un compte",
    loginNow: "Se connecter",
    forgotTitle: "Récupération du mot de passe",
    forgotSubtitle: "Saisissez votre e-mail pour recevoir les instructions.",
    sendReset: "Envoyer le lien de récupération",
    resend: "Renvoyer l'e-mail de vérification",
    resendTitle: "Vérification de l'e-mail",
    resendSubtitle: "Saisissez votre e-mail pour recevoir un nouveau lien.",
    verifyTitle: "Vérification de l'e-mail",
    verifying: "Vérification de votre adresse e-mail...",
    resetTitle: "Nouveau mot de passe",
    resetButton: "Enregistrer le nouveau mot de passe",
    passwordHint: "8 caractères minimum, avec majuscule, minuscule et chiffre.",
    secure: "Votre compte est protégé",
    verified: "Votre adresse e-mail est vérifiée. Vous pouvez vous connecter.",
    resetSuccess: "Mot de passe modifié avec succès. Vous pouvez vous connecter.",
    emailSent: "Si le compte existe, vous recevrez les instructions nécessaires.",
    resendSent: "Si le compte nécessite une vérification, un nouvel e-mail sera envoyé.",
    accountCreated: "Votre compte a été créé, mais l'e-mail de vérification n'a pas pu être envoyé. Vous pourrez demander un nouvel envoi après la configuration du service e-mail.",
    dashboard: "Tableau de bord",
    signedIn: "Connexion réussie",
    accountInfo: "Informations du compte",
    status: "Statut de l'e-mail",
    confirmed: "Vérifié",
    pending: "En attente",
    logout: "Déconnexion",
    dashboardSubtitle: "Gérez les achats, les fournisseurs et les stocks depuis un seul espace.",
    errorGeneric: "Une erreur est survenue. Veuillez réessayer.",
    passwordMismatch: "Les mots de passe ne correspondent pas.",
    required: "Veuillez remplir tous les champs obligatoires.",
    invalidLink: "Le lien est invalide ou a expiré.",
    back: "Retour à la connexion",
    language: "Langue",
    theme: "Apparence",
    light: "Mode clair",
    dark: "Mode sombre",
    footer: "NOVA Procurement Platform",
    rights: "Tous droits réservés.",
    account: "Compte",
    loginSuccess: "Bienvenue, connexion réussie.",
  },

  en: {
    tagline: "The intelligent enterprise procurement platform",
    welcome: "Welcome to NOVA",
    subtitle: "One platform to manage company procurement, suppliers, inventory and operations.",
    login: "Sign in",
    register: "Create account",
    createCompanyEntry: "Create a company",
    companyRequestTitle: "Company registration request",
    companyRequestSubtitle: "Enter the company details and your details as its administrator. NOVA will review the request before activation.",
    companyName: "Company name",
    legalName: "Legal company name (optional)",
    countryCode: "Country code (e.g. AE)",
    currencyCode: "Currency code (e.g. AED)",
    submitCompanyRequest: "Submit company request",
    companyRequestSubmitted: "Your request has been received and is awaiting NOVA approval. You cannot access the company or its agents until approval and email verification are complete.",
    companyApprovalTitle: "Review company registration",
    companyApprovalSubtitle: "Confirm approval to activate this company and its administrator account.",
    approveCompany: "Approve and activate company",
    companyApproved: "Company approved. A verification link has been sent to the applicant. They can sign in after verifying their email.",
    createCompanyLoginHint: "Sign in first, then the company creation form will open.",
    createTitle: "Create your account",
    loginTitle: "Welcome back",
    loginSubtitle: "Enter your details to access NOVA.",
    name: "Full name",
    email: "Email address",
    password: "Password",
    confirmPassword: "Confirm password",
    phone: "Phone number (optional)",
    loginButton: "Sign in to my account",
    registerButton: "Create account",
    forgot: "Forgot password?",
    noAccount: "Don't have an account?",
    haveAccount: "Already have an account?",
    createNow: "Create your account",
    loginNow: "Sign in",
    forgotTitle: "Reset your password",
    forgotSubtitle: "Enter your email address to receive recovery instructions.",
    sendReset: "Send recovery link",
    resend: "Resend verification email",
    resendTitle: "Email verification",
    resendSubtitle: "Enter your email address to receive a new verification link.",
    verifyTitle: "Verify your email",
    verifying: "Verifying your email address...",
    resetTitle: "Set a new password",
    resetButton: "Save new password",
    passwordHint: "At least 8 characters, including uppercase, lowercase and a number.",
    secure: "Your account is protected",
    verified: "Your email has been successfully verified. You can now sign in.",
    resetSuccess: "Your password has been changed successfully. You can now sign in.",
    emailSent: "If the account exists, you will receive an email with the required instructions.",
    resendSent: "If the account requires verification, a new email will be sent.",
    accountCreated: "Your account was created, but the verification email could not be sent. You can request another email after configuring the email service.",
    dashboard: "Dashboard",
    signedIn: "Successfully signed in",
    accountInfo: "Account information",
    status: "Email status",
    confirmed: "Verified",
    pending: "Pending verification",
    logout: "Sign out",
    dashboardSubtitle: "Manage procurement, suppliers and inventory from one workspace.",
    errorGeneric: "Something went wrong. Please try again.",
    passwordMismatch: "The passwords do not match.",
    required: "Please complete all required fields.",
    invalidLink: "The link is invalid or has expired.",
    back: "Back to sign in",
    language: "Language",
    theme: "Appearance",
    light: "Light mode",
    dark: "Dark mode",
    footer: "NOVA Procurement Platform",
    rights: "All rights reserved.",
    account: "Account",
    loginSuccess: "Welcome, you have successfully signed in.",
  },
};

function App() {
  const [preferencesReady, setPreferencesReady] = useState(false);
  const [language, setLanguage] = useState(() => {
    const saved = safeStorageGet("localStorage", "nova_language");
    return normalizeNovaLanguage(saved, "ar");
  });

  const [dark, setDark] = useState(() => {
    const saved = safeStorageGet("localStorage", "nova_theme");
    if (saved === "dark") return true;
    if (saved === "light") return false;
    return window.matchMedia?.("(prefers-color-scheme: dark)")?.matches ?? false;
  });

  const defaultPalette = {
    primary: "#3B82F6", primaryDark: "#2563EB", primarySoft: "#EAF2FF",
    background: "#F8F9FA", surface: "#FFFFFF", surfaceAlt: "#F4F7FB",
    surfaceRaised: "#EAF0F8", text: "#1F2937", muted: "#6B7280",
    border: "#DEE2E6", success: "#258B63", danger: "#C65D6A",
    sidebarActive: "#2B3A4D",
  };
  const [paletteColors, setPaletteColors] = useState(() => {
    try {
      const saved = JSON.parse(safeStorageGet("localStorage", "nova_custom_palette", "null") || "null");
      return saved && typeof saved === "object" ? { ...defaultPalette, ...saved } : defaultPalette;
    } catch { return defaultPalette; }
  });
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [palettePanelPosition, setPalettePanelPosition] = useState(null);
  const [paletteDragging, setPaletteDragging] = useState(false);
  const palettePanelRef = useRef(null);
  const paletteDragOffset = useRef(null);
  const paletteLabels = {
    ar: { title: "ألوان الواجهة", primary: "اللون الأساسي", primaryDark: "الأساسي الداكن", primarySoft: "الأساسي الفاتح", background: "خلفية الصفحة", surface: "البطاقات", surfaceAlt: "خلفية الحقول", surfaceRaised: "السطح الثانوي", text: "النصوص", muted: "النص الثانوي", border: "الحدود", success: "النجاح", danger: "الخطر", sidebarActive: "القائمة النشطة", reset: "استعادة الافتراضي", close: "إغلاق لوحة الألوان" },
    en: { title: "Interface colors", primary: "Primary", primaryDark: "Primary dark", primarySoft: "Primary soft", background: "Page background", surface: "Cards", surfaceAlt: "Input background", surfaceRaised: "Secondary surface", text: "Text", muted: "Muted text", border: "Borders", success: "Success", danger: "Danger", sidebarActive: "Active navigation", reset: "Reset defaults", close: "Close color panel" },
    fr: { title: "Couleurs de l’interface", primary: "Principale", primaryDark: "Principale foncée", primarySoft: "Principale douce", background: "Fond de page", surface: "Cartes", surfaceAlt: "Fond des champs", surfaceRaised: "Surface secondaire", text: "Texte", muted: "Texte secondaire", border: "Bordures", success: "Succès", danger: "Danger", sidebarActive: "Navigation active", reset: "Réinitialiser", close: "Fermer la palette" },
  };
  const paletteText = paletteLabels[language] || paletteLabels.en;

  useEffect(() => {
    if (preferencesReady && getToken()) saveUserUIPreferences({ palette: paletteColors }).catch(() => {});
  }, [paletteColors, preferencesReady]);

  useEffect(() => {
    if (!paletteDragging) return;
    const handleMove = (event) => {
      const drag = paletteDragOffset.current;
      const panel = palettePanelRef.current;
      if (!drag || !panel || event.pointerId !== drag.pointerId) return;
      const maxX = Math.max(8, window.innerWidth - panel.offsetWidth - 8);
      const maxY = Math.max(8, window.innerHeight - panel.offsetHeight - 8);
      setPalettePanelPosition({
        x: Math.min(maxX, Math.max(8, event.clientX - drag.x)),
        y: Math.min(maxY, Math.max(8, event.clientY - drag.y)),
      });
    };
    const handleEnd = (event) => {
      if (paletteDragOffset.current?.pointerId !== event.pointerId) return;
      paletteDragOffset.current = null;
      setPaletteDragging(false);
    };
    window.addEventListener("pointermove", handleMove);
    window.addEventListener("pointerup", handleEnd);
    window.addEventListener("pointercancel", handleEnd);
    return () => {
      window.removeEventListener("pointermove", handleMove);
      window.removeEventListener("pointerup", handleEnd);
      window.removeEventListener("pointercancel", handleEnd);
    };
  }, [paletteDragging]);
  const paletteStyle = {
    "--accent": paletteColors.primary, "--accent-strong": paletteColors.primaryDark,
    "--accent-soft": paletteColors.primarySoft, "--nova-blue": paletteColors.primary,
    "--nova-green": paletteColors.primary, "--nova-active": paletteColors.sidebarActive,
    "--bg": paletteColors.background, "--nova-page": paletteColors.background,
    "--surface": paletteColors.surface, "--surface-2": paletteColors.surfaceAlt,
    "--surface-3": paletteColors.surfaceRaised, "--text": paletteColors.text,
    "--nova-text": paletteColors.text, "--muted": paletteColors.muted,
    "--nova-muted": paletteColors.muted, "--border": paletteColors.border,
    "--nova-line": paletteColors.border, "--success": paletteColors.success,
    "--danger": paletteColors.danger,
  };
  function updatePaletteColor(key, value) {
    setPaletteColors((current) => {
      const next = { ...current, [key]: value };
      safeStorageSet("localStorage", "nova_custom_palette", JSON.stringify(next));
      return next;
    });
  }
  function resetPalette() {
    setPaletteColors(defaultPalette);
    safeStorageRemove("localStorage", "nova_custom_palette");
  }

  const [mode, setMode] = useState("login");
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(false);
  const [initializing, setInitializing] = useState(true);
  const [showPassword, setShowPassword] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [companyName, setCompanyName] = useState("");
  const [legalName, setLegalName] = useState("");
  const [countryCode, setCountryCode] = useState("AE");
  const [currencyCode, setCurrencyCode] = useState("AED");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [actionToken, setActionToken] = useState("");
  const [toast, setToast] = useState("");
  const [openCreateCompanyAfterLogin, setOpenCreateCompanyAfterLogin] = useState(false);

  const t = translations[language] || translations.en;
  const isArabic = ["ar", "fa", "ur", "ps", "he"].includes(language);

  useEffect(() => {
    safeStorageSet("localStorage", "nova_language", language);
    if (preferencesReady && getToken()) saveUserUIPreferences({ language }).catch(() => {});
    document.documentElement.lang = language;
    document.documentElement.dir = isArabic ? "rtl" : "ltr";
  }, [language, isArabic, preferencesReady]);

  useEffect(() => {
    safeStorageSet("localStorage", "nova_theme", dark ? "dark" : "light");
    if (preferencesReady && getToken()) saveUserUIPreferences({ theme: dark ? "dark" : "light" }).catch(() => {});
    document.documentElement.dataset.novaTheme = dark ? "dark" : "light";
    document.documentElement.style.colorScheme = dark ? "dark" : "light";
  }, [dark, preferencesReady]);

  useEffect(() => {
    if (!toast) return;

    const timer = window.setTimeout(() => {
      setToast("");
    }, 3000);

    return () => window.clearTimeout(timer);
  }, [toast]);

  useEffect(() => {
    const onSessionExpired = () => {
      setUser(null);
      setMode("login");
      setToast("");
    };
    window.addEventListener("nova:session-expired", onSessionExpired);
    return () => window.removeEventListener("nova:session-expired", onSessionExpired);
  }, []);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const token = params.get("token");
    const companyApprovalToken = params.get("company_approval_token");
    const path = window.location.pathname;

    if (companyApprovalToken) {
      setActionToken(companyApprovalToken);
      setMode("company-approval");
    } else if (token && path.includes("reset-password")) {
      setActionToken(token);
      setMode("reset");
    } else if (token && path.includes("verify-email")) {
      setActionToken(token);
      setMode("verify");
    }

    if (getToken() && !companyApprovalToken) {
      getCurrentUser()
        .then(async (currentUser) => {
          setUser(currentUser);
          try {
            const preferences = await getUserUIPreferences();
            if (preferences?.language) setLanguage(normalizeNovaLanguage(preferences.language, "en"));
            if (preferences?.theme) setDark(preferences.theme === "dark");
            if (preferences?.palette && typeof preferences.palette === "object") {
              setPaletteColors({ ...defaultPalette, ...preferences.palette });
            } else {
              await saveUserUIPreferences({
                language: safeStorageGet("localStorage", "nova_language") || "ar",
                theme: safeStorageGet("localStorage", "nova_theme") || (dark ? "dark" : "light"),
                palette: paletteColors,
              });
            }
          } catch {}
        })
        .catch(() => logout())
        .finally(() => { setPreferencesReady(true); setInitializing(false); });
    } else {
      setPreferencesReady(true);
      setInitializing(false);
    }
  }, []);

  useEffect(() => {
    if (mode !== "verify" || !actionToken) return;

    let active = true;

    verifyEmail(actionToken)
      .then((result) => {
        if (!active) return;

        setNotice(result.message || t.verified);
        setError("");
        setMode("login");
        window.history.replaceState({}, "", "/");
      })
      .catch(() => {
        if (!active) return;

        setError(t.invalidLink);
        setMode("login");
        window.history.replaceState({}, "", "/");
      });

    return () => {
      active = false;
    };
  }, [mode, actionToken]);

  function startCompanyCreation() {
    safeStorageRemove("sessionStorage", "nova_open_create_company_after_login");
    setOpenCreateCompanyAfterLogin(false);
    clearMessages();
    setMode("company-request");
  }

  function clearMessages() {
    setNotice("");
    setError("");
  }

  function changeMode(nextMode) {
    clearMessages();
    setMode(nextMode);
    setPassword("");
    setConfirm("");
  }

  function changeLanguage() {
    const languages = NOVA_LANGUAGES.map(({ code }) => code);
    setLanguage(
      languages[(languages.indexOf(language) + 1) % languages.length]
    );
  }

  const languageLabels = Object.fromEntries(NOVA_LANGUAGES.map(({ code }) => [code, novaLanguageLabel(code)]));

  async function handleLogin(event) {
    event.preventDefault();
    clearMessages();

    if (!email.trim() || !password) {
      setError(t.required);
      return;
    }

    setLoading(true);

    try {
      await login(email, password);
      const currentUser = await getCurrentUser();
      setUser(currentUser);
      try {
        const preferences = await getUserUIPreferences();
        if (preferences?.language) setLanguage(normalizeNovaLanguage(preferences.language, "en"));
        if (preferences?.theme) setDark(preferences.theme === "dark");
        if (preferences?.palette && typeof preferences.palette === "object") {
          setPaletteColors({ ...defaultPalette, ...preferences.palette });
        } else {
          await saveUserUIPreferences({
            language: safeStorageGet("localStorage", "nova_language") || language,
            theme: safeStorageGet("localStorage", "nova_theme") || (dark ? "dark" : "light"),
            palette: paletteColors,
          });
        }
      } catch {}
      setPreferencesReady(true);
      setToast(t.loginSuccess);
    } catch (err) {
      setError(err.message || t.errorGeneric);
    } finally {
      setLoading(false);
    }
  }

  async function handleCompanyRequest(event) {
    event.preventDefault();
    clearMessages();
    if (!companyName.trim() || !fullName.trim() || !email.trim() || !password || !confirm) {
      setError(t.required);
      return;
    }
    if (password !== confirm) {
      setError(t.passwordMismatch);
      return;
    }
    setLoading(true);
    try {
      await requestCompanyRegistration({
        company_name: companyName, legal_name: legalName,
        country: countryCode, currency: currencyCode,
        full_name: fullName, email, phone, password,
      });
      setNotice(t.companyRequestSubmitted);
      setMode("login");
      setPassword("");
      setConfirm("");
      setCompanyName("");
      setLegalName("");
    } catch (err) {
      setError(err.message || t.errorGeneric);
    } finally {
      setLoading(false);
    }
  }

  async function handleCompanyApproval(event) {
    event.preventDefault();
    clearMessages();
    setLoading(true);
    try {
      await approveCompanyRegistration(actionToken);
      setNotice(t.companyApproved);
      setMode("login");
      setActionToken("");
      window.history.replaceState({}, "", "/");
    } catch (err) {
      setError(err.message || t.invalidLink);
    } finally {
      setLoading(false);
    }
  }

  async function handleForgot(event) {
    event.preventDefault();
    clearMessages();

    if (!email.trim()) {
      setError(t.required);
      return;
    }

    setLoading(true);

    try {
      await forgotPassword(email);
      setNotice(t.emailSent);
    } catch (err) {
      setError(err.message || t.errorGeneric);
    } finally {
      setLoading(false);
    }
  }

  async function handleResend(event) {
    event.preventDefault();
    clearMessages();

    if (!email.trim()) {
      setError(t.required);
      return;
    }

    setLoading(true);

    try {
      await resendVerification(email);
      setNotice(t.resendSent);
    } catch (err) {
      setError(err.message || t.errorGeneric);
    } finally {
      setLoading(false);
    }
  }

  async function handleReset(event) {
    event.preventDefault();
    clearMessages();

    if (!password || !confirm) {
      setError(t.required);
      return;
    }

    if (password !== confirm) {
      setError(t.passwordMismatch);
      return;
    }

    setLoading(true);

    try {
      const result = await resetPassword(actionToken, password);
      setNotice(result.message || t.resetSuccess);
      setMode("login");
      setPassword("");
      setConfirm("");
      window.history.replaceState({}, "", "/");
    } catch (err) {
      setError(err.message || t.invalidLink);
    } finally {
      setLoading(false);
    }
  }

  async function handleLogout() {
    await logout();
    setPreferencesReady(false);
    setUser(null);
    setToast("");
    setEmail("");
    setPassword("");
    changeMode("login");
  }

  if (initializing) {
    return (
      <div className={`app-shell ${dark ? "dark" : "light"}`} style={paletteStyle}>
        <div className="loading-screen">
          <div className="nova-mark">N</div>
          <span>NOVA</span>
        </div>
      </div>
    );
  }

  return (
    <div className={`app-shell ${dark ? "dark" : "light"}`} style={paletteStyle}>
      <style>{`
        .nova-user-menu {
          position: relative;
          display: flex;
          align-items: center;
        }

        .nova-user-trigger {
          min-height: 44px;
          display: flex;
          align-items: center;
          gap: 10px;
          padding: 5px 12px;
          border: 1px solid var(--border);
          border-radius: 13px;
          color: var(--text);
          background: var(--surface-2);
          cursor: pointer;
          list-style: none;
        }

        .nova-user-trigger::-webkit-details-marker {
          display: none;
        }

        .nova-user-avatar {
          width: 33px;
          height: 33px;
          display: grid;
          place-items: center;
          border-radius: 50%;
          color: #08252c;
          background: linear-gradient(135deg, #5be5cf, #75a9ff);
          font-weight: 800;
        }

        .nova-user-name {
          max-width: 150px;
          overflow: hidden;
          text-overflow: ellipsis;
          white-space: nowrap;
          font-size: 13px;
          font-weight: 700;
        }

        .nova-user-dropdown {
          position: absolute;
          top: calc(100% + 10px);
          inset-inline-end: 0;
          z-index: 30;
          width: 250px;
          padding: 10px;
          border: 1px solid var(--border);
          border-radius: 15px;
          background: var(--surface);
          box-shadow: var(--shadow);
        }

        .nova-user-details {
          padding: 10px 9px 13px;
          border-bottom: 1px solid var(--border);
          margin-bottom: 7px;
          overflow: hidden;
        }

        .nova-user-details strong,
        .nova-user-details span {
          display: block;
          overflow: hidden;
          text-overflow: ellipsis;
          white-space: nowrap;
        }

        .nova-user-details strong {
          font-size: 13px;
          margin-bottom: 5px;
        }

        .nova-user-details span {
          color: var(--muted);
          font-size: 11px;
        }

        .nova-menu-action {
          width: 100%;
          min-height: 43px;
          display: flex;
          align-items: center;
          gap: 11px;
          padding: 0 10px;
          border: 0;
          border-radius: 9px;
          color: var(--text);
          background: transparent;
          text-align: start;
          font-size: 12px;
          font-weight: 650;
          cursor: pointer;
        }

        .nova-menu-action:hover {
          background: var(--surface-2);
        }

        .nova-menu-action svg {
          color: var(--muted);
          flex-shrink: 0;
        }

        .nova-menu-logout {
          color: var(--danger);
        }

        .nova-menu-logout svg {
          color: var(--danger);
        }

        .nova-dashboard-heading {
          display: flex;
          flex-direction: column;
          gap: 5px;
        }

        .nova-dashboard-heading h1 {
          margin: 0;
          font-size: clamp(23px, 3vw, 30px);
          font-weight: 800;
        }

        .nova-dashboard-heading p {
          margin: 0;
          color: var(--muted);
          font-size: 13px;
          line-height: 1.8;
        }

        .nova-toast {
          position: fixed;
          top: 88px;
          inset-inline-end: 22px;
          z-index: 100;
          max-width: min(420px, calc(100% - 32px));
          display: flex;
          align-items: center;
          gap: 10px;
          padding: 13px 17px;
          border: 1px solid rgba(42, 201, 154, .25);
          border-radius: 12px;
          color: var(--success);
          background: var(--surface);
          box-shadow: var(--shadow);
          font-size: 13px;
          font-weight: 650;
          animation: nova-toast-in .2s ease-out;
        }

        @keyframes nova-toast-in {
          from {
            opacity: 0;
            transform: translateY(-8px);
          }
          to {
            opacity: 1;
            transform: translateY(0);
          }
        }

        .auth-panel.has-company-entry {
          flex-direction: column;
          gap: 18px;
        }

        .nova-create-company-entry {
          width: 100%;
          max-width: 450px;
          min-height: 50px;
          display: flex;
          align-items: center;
          justify-content: center;
          gap: 9px;
          margin: 0 auto;
          padding: 0 18px;
          border: 0;
          border-radius: 12px;
          color: #07242b;
          background: linear-gradient(110deg, #52dfc8, #70d8ed);
          box-shadow: 0 9px 24px rgba(54, 214, 194, 0.14);
          font: inherit;
          font-size: 14px;
          font-weight: 800;
          cursor: pointer;
          transition: 0.2s ease;
        }
        .nova-create-company-entry:hover {
          transform: translateY(-2px);
          box-shadow: 0 13px 30px rgba(54, 214, 194, 0.23);
        }
        .nova-create-company-entry:focus-visible {
          outline: 3px solid var(--accent-soft);
          outline-offset: 3px;
        }

        .nova-auth-top-actions {
          display: flex;
          align-items: center;
          gap: 9px;
        }

        @media (max-width: 600px) {
          .nova-user-name {
            max-width: 95px;
          }

          .nova-user-dropdown {
            width: min(250px, calc(100vw - 28px));
          }

          .nova-dashboard-heading h1 {
            font-size: 23px;
          }

          .nova-toast {
            top: 75px;
            inset-inline-end: 12px;
          }
        }
      `}</style>
      <style>{".app-shell .nova-brand-cluster{display:flex;align-items:center;gap:14px;direction:ltr;flex:0 0 auto}.app-shell .nova-color-tools{position:relative;z-index:121;display:flex;flex-direction:column;align-items:flex-start;gap:8px;flex:0 0 auto}\n.app-shell .nova-color-tools-trigger{width:36px;height:36px;display:grid;place-items:center;border:1px solid var(--border);border-radius:10px;color:var(--accent);background:var(--surface);box-shadow:0 2px 8px rgba(0,0,0,.08);cursor:pointer}\n.app-shell .nova-color-tools-trigger:hover{color:var(--accent-strong);border-color:var(--accent);background:var(--surface-2)}\n.app-shell .nova-color-panel{position:relative;width:min(260px,calc(100vw - 24px));max-height:min(62vh,470px);overflow:auto;padding:10px;border:1px solid var(--border);border-radius:12px;color:var(--text);background:var(--surface);box-shadow:0 8px 28px rgba(0,0,0,.14);z-index:1000;cursor:grab;user-select:none;touch-action:none}.app-shell .nova-color-panel:active{cursor:grabbing}.app-shell .nova-color-panel input,.app-shell .nova-color-panel button{cursor:pointer;user-select:auto;touch-action: manipulation}\n.app-shell .nova-color-panel-heading{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:10px;font-size:13px}\n.app-shell .nova-color-panel-heading button{width:26px;height:26px;display:grid;place-items:center;border:0;border-radius:7px;color:var(--muted);background:var(--surface-2);cursor:pointer}\n.app-shell .nova-color-grid{display:grid;grid-template-columns:1fr 1fr;gap:5px}\n.app-shell .nova-color-option{min-width:0;display:flex;align-items:center;justify-content:space-between;gap:4px;padding:5px 6px;border:1px solid var(--border);border-radius:8px;background:var(--surface-2);font-size:10px}\n.app-shell .nova-color-option span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}\n.app-shell .nova-color-option input[type=color]{flex:0 0 24px;width:24px;height:22px;padding:2px;border:1px solid var(--border);border-radius:6px;background:var(--surface);cursor:pointer}\n.app-shell .nova-color-reset{width:100%;min-height:34px;display:flex;align-items:center;justify-content:center;gap:7px;margin-top:10px;border:1px solid var(--border);border-radius:8px;color:var(--accent);background:var(--surface);font-size:11px;cursor:pointer}\n.app-shell .nova-color-reset:hover{background:var(--accent-soft);border-color:var(--accent)}\n@media(max-width:520px){.app-shell .nova-brand-cluster{gap:9px}.app-shell .nova-color-panel{max-height:68vh}}"}</style>

      <header className="topbar">
        <div className="nova-brand-cluster">
        <a
          className="brand"
          href="/"
          onClick={(event) => {
            event.preventDefault();

            if (!user) {
              changeMode("login");
            }
          }}
        >
          <span className="brand-symbol">N</span>
          <span className="brand-name">NOVA</span>
        </a>
        <div className="nova-color-tools">
          <button type="button" className="nova-color-tools-trigger" aria-label={paletteText.title} title={paletteText.title} aria-expanded={paletteOpen} onClick={() => setPaletteOpen((open) => !open)}>
            {paletteOpen ? <X size={17} /> : <Palette size={17} />}
          </button>
          {paletteOpen && (
            <section
              ref={palettePanelRef}
              className="nova-color-panel"
              aria-label={paletteText.title}
              style={palettePanelPosition ? { position: "fixed", left: palettePanelPosition.x, top: palettePanelPosition.y, right: "auto", zIndex: 1300 } : undefined}
              onPointerDown={(event) => {
                if (event.target.closest("input, button")) return;
                const rect = event.currentTarget.getBoundingClientRect();
                paletteDragOffset.current = { x: event.clientX - rect.left, y: event.clientY - rect.top, pointerId: event.pointerId };
                setPalettePanelPosition({ x: rect.left, y: rect.top });
                setPaletteDragging(true);
                event.preventDefault();
              }}
            >
              <div className="nova-color-panel-heading">
                <strong>{paletteText.title}</strong>
                <button type="button" onPointerDown={(event) => event.stopPropagation()} onClick={() => setPaletteOpen(false)} aria-label={paletteText.close} title={paletteText.close}>
                  <X size={15}/><span>{language === "ar" ? "إغلاق" : language === "fr" ? "Fermer" : "Close"}</span>
                </button>
              </div>
              <div className="nova-color-grid">
                {Object.entries(defaultPalette).map(([key]) => (
                  <label className="nova-color-option" key={key}>
                    <span>{paletteText[key]}</span>
                    <input type="color" value={paletteColors[key]} onChange={(event) => updatePaletteColor(key, event.target.value)} />
                  </label>
                ))}
              </div>
              <button type="button" className="nova-color-reset" onClick={resetPalette}><RotateCcw size={14}/>{paletteText.reset}</button>
            </section>
          )}
        </div>
        </div>

        {user ? (
          <details className="nova-user-menu">
            <summary className="nova-user-trigger">
              <span className="nova-user-avatar">
                {(user.full_name || user.email || "N").charAt(0).toUpperCase()}
              </span>

              <span className="nova-user-name">
                {user.full_name || user.email}
              </span>

              <ChevronDown size={16} />
            </summary>

            <div className="nova-user-dropdown">
              <div className="nova-user-details">
                <strong>{user.full_name || t.account}</strong>
                <span>{user.email}</span>
              </div>

              <label className="nova-menu-action" style={{display:"flex",alignItems:"center",gap:8}}>
                <Globe size={17} />
                <span>{t.language}</span>
                <select value={language} onChange={(event) => setLanguage(normalizeNovaLanguage(event.target.value, "en"))} aria-label={t.language} style={{maxWidth:180,background:"transparent",color:"inherit",border:0,font:"inherit"}}>
                  {NOVA_LANGUAGES.map(({code,label}) => <option key={code} value={code}>{label}</option>)}
                </select>
              </label>

              <button
                className="nova-menu-action"
                type="button"
                onClick={() => setDark((value) => !value)}
              >
                {dark ? <Sun size={17} /> : <Moon size={17} />}
                <span>{dark ? t.light : t.dark}</span>
              </button>

              <button
                className="nova-menu-action nova-menu-logout"
                type="button"
                onClick={handleLogout}
              >
                <LogOut size={17} />
                <span>{t.logout}</span>
              </button>
            </div>
          </details>
        ) : (
          <div className="top-actions nova-auth-top-actions">
            <button
              className="icon-button"
              type="button"
              title={t.theme}
              aria-label={t.theme}
              onClick={() => setDark((value) => !value)}
            >
              {dark ? <Sun size={18} /> : <Moon size={18} />}
            </button>

            <label className="language-button" title={t.language} style={{display:"inline-flex",alignItems:"center",gap:6}}>
              <Globe size={16} />
              <select value={language} onChange={(event) => setLanguage(normalizeNovaLanguage(event.target.value, "en"))} aria-label={t.language} style={{maxWidth:145,background:"transparent",color:"inherit",border:0,font:"inherit"}}>
                {NOVA_LANGUAGES.map(({code,label}) => <option key={code} value={code}>{label}</option>)}
              </select>
            </label>
          </div>
        )}
      </header>

      {toast && (
        <div className="nova-toast" role="status" aria-live="polite">
          <CheckCircle2 size={18} />
          <span>{toast}</span>
        </div>
      )}

      {user ? (
        <main className="dashboard-page">
          <section className="dashboard-welcome">
            <div className="nova-dashboard-heading">
              <h1>{t.dashboard}</h1>
              <p>{t.dashboardSubtitle}</p>
            </div>
          </section>

          <CompanyWorkspace language={language} openCreateOnMount={openCreateCompanyAfterLogin} onCreateFormOpened={() => { safeStorageRemove("sessionStorage", "nova_open_create_company_after_login"); setOpenCreateCompanyAfterLogin(false); }} />
        </main>
      ) : (
        <main className="auth-layout">
          <section className="intro-panel">
            <div className="intro-content">
              <div className="intro-badge">
                <ShieldCheck size={15} />
                {t.secure}
              </div>

              <div className="intro-heading">
                <span className="intro-kicker">NOVA PROCUREMENT</span>
                <h1>{t.welcome}</h1>
                <p>{t.subtitle}</p>
              </div>

              <div className="intro-visual">
                <div className="visual-orbit orbit-one"></div>
                <div className="visual-orbit orbit-two"></div>
                <div className="visual-core">
                  <span>N</span>
                </div>
                <div className="floating-tile tile-one">
                  <Building2 size={22} />
                </div>
                <div className="floating-tile tile-two">
                  <Package size={22} />
                </div>
                <div className="floating-tile tile-three">
                  <ShieldCheck size={22} />
                </div>
              </div>

              <div className="intro-bottom">
                <span className="intro-line"></span>
                <span>{t.tagline}</span>
              </div>
            </div>
          </section>

          <section className={`auth-panel${mode === "login" ? " has-company-entry" : ""}`}>
            <div className="auth-card">
              <div className="form-heading">
                <span className="form-icon">
                  {mode === "company-request" || mode === "company-approval" ? (
                    <Building2 size={21} />
                  ) : mode === "reset" ? (
                    <LockKeyhole size={21} />
                  ) : mode === "forgot" ? (
                    <Mail size={21} />
                  ) : mode === "resend" ? (
                    <RefreshCw size={21} />
                  ) : (
                    <ShieldCheck size={21} />
                  )}
                </span>

                <h2>
                  {mode === "company-request"
                    ? t.companyRequestTitle
                    : mode === "forgot"
                      ? t.forgotTitle
                      : mode === "resend"
                        ? t.resendTitle
                        : mode === "reset"
                          ? t.resetTitle
                          : mode === "company-approval"
                            ? t.companyApprovalTitle
                            : mode === "verify"
                              ? t.verifyTitle
                            : t.loginTitle}
                </h2>

                <p>
                  {mode === "login"
                    ? t.loginSubtitle
                    : mode === "company-request"
                      ? t.companyRequestSubtitle
                      : mode === "forgot"
                        ? t.forgotSubtitle
                        : mode === "resend"
                          ? t.resendSubtitle
                          : mode === "company-approval"
                              ? t.companyApprovalSubtitle
                              : mode === "verify"
                                ? t.verifying
                                : t.passwordHint}
                </p>
              </div>

              {notice && (
                <div className="message success-message">
                  <CheckCircle2 size={18} />
                  <span>{notice}</span>
                </div>
              )}

              {error && (
                <div className="message error-message">
                  <AlertCircle size={18} />
                  <span>{error}</span>
                </div>
              )}

              {mode === "verify" ? (
                <div className="verify-wait">
                  <div className="spinner"></div>
                  <p>{t.verifying}</p>
                </div>
              ) : (
                <form
                  className="auth-form"
                  onSubmit={
                    mode === "login"
                      ? handleLogin
                      : mode === "company-request"
                        ? handleCompanyRequest
                        : mode === "company-approval"
                          ? handleCompanyApproval
                          : mode === "forgot"
                          ? handleForgot
                          : mode === "resend"
                            ? handleResend
                            : handleReset
                  }
                >
                  {mode === "company-request" && (
                    <>
                      <div className="field-group">
                        <label htmlFor="companyName">{t.companyName}</label>
                        <div className="input-wrap">
                          <Building2 size={18} />
                          <input id="companyName" type="text" value={companyName}
                            onChange={(event) => setCompanyName(event.target.value)}
                            maxLength={200} required />
                        </div>
                      </div>
                      <div className="field-group">
                        <label htmlFor="legalName">{t.legalName}</label>
                        <div className="input-wrap">
                          <Building2 size={18} />
                          <input id="legalName" type="text" value={legalName}
                            onChange={(event) => setLegalName(event.target.value)}
                            maxLength={250} />
                        </div>
                      </div>
                      <div className="field-group">
                        <label htmlFor="countryCode">{t.countryCode}</label>
                        <div className="input-wrap">
                          <input id="countryCode" type="text" value={countryCode}
                            onChange={(event) => setCountryCode(event.target.value.toUpperCase())}
                            minLength={2} maxLength={2} required />
                        </div>
                      </div>
                      <div className="field-group">
                        <label htmlFor="currencyCode">{t.currencyCode}</label>
                        <div className="input-wrap">
                          <input id="currencyCode" type="text" value={currencyCode}
                            onChange={(event) => setCurrencyCode(event.target.value.toUpperCase())}
                            minLength={3} maxLength={3} required />
                        </div>
                      </div>
                      <div className="field-group">
                        <label htmlFor="fullName">{t.name}</label>
                        <div className="input-wrap">
                          <UserRound size={18} />
                          <input id="fullName" type="text" value={fullName}
                            onChange={(event) => setFullName(event.target.value)}
                            autoComplete="name" maxLength={120} required />
                        </div>
                      </div>
                      <div className="field-group">
                        <label htmlFor="phone">{t.phone}</label>
                        <div className="input-wrap">
                          <UserRound size={18} />
                          <input id="phone" type="tel" value={phone}
                            onChange={(event) => setPhone(event.target.value)}
                            autoComplete="tel" maxLength={20} />
                        </div>
                      </div>
                    </>
                  )}

                  {(mode === "login" ||
                    mode === "company-request" ||
                    mode === "forgot" ||
                    mode === "resend") && (
                    <div className="field-group">
                      <label htmlFor="email">{t.email}</label>

                      <div className="input-wrap">
                        <Mail size={18} />
                        <input
                          id="email"
                          type="email"
                          value={email}
                          onChange={(event) => setEmail(event.target.value)}
                          placeholder="name@example.com"
                          autoComplete="email"
                          required
                        />
                      </div>
                    </div>
                  )}

                  {mode === "company-request" && (
                    <>
                      <div className="field-group">
                        <label htmlFor="fullName">{t.name}</label>

                        <div className="input-wrap">
                          <UserRound size={18} />
                          <input
                            id="fullName"
                            type="text"
                            value={fullName}
                            onChange={(event) =>
                              setFullName(event.target.value)
                            }
                            placeholder={t.name}
                            autoComplete="name"
                            maxLength={120}
                            required
                          />
                        </div>
                      </div>

                      <div className="field-group">
                        <label htmlFor="phone">{t.phone}</label>

                        <div className="input-wrap">
                          <UserRound size={18} />
                          <input
                            id="phone"
                            type="tel"
                            value={phone}
                            onChange={(event) => setPhone(event.target.value)}
                            placeholder="+971..."
                            autoComplete="tel"
                            maxLength={20}
                          />
                        </div>
                      </div>
                    </>
                  )}

                  {(mode === "login" ||
                    mode === "company-request" ||
                    mode === "reset") && (
                    <div className="field-group">
                      <label htmlFor="password">{t.password}</label>

                      <div className="input-wrap">
                        <LockKeyhole size={18} />
                        <input
                          id="password"
                          type={showPassword ? "text" : "password"}
                          value={password}
                          onChange={(event) =>
                            setPassword(event.target.value)
                          }
                          placeholder="••••••••"
                          autoComplete={
                            mode === "login"
                              ? "current-password"
                              : "new-password"
                          }
                          minLength={8}
                          maxLength={72}
                          required
                        />

                        <button
                          className="password-toggle"
                          type="button"
                          onClick={() =>
                            setShowPassword((value) => !value)
                          }
                          aria-label="Toggle password visibility"
                        >
                          {showPassword ? (
                            <EyeOff size={17} />
                          ) : (
                            <Eye size={17} />
                          )}
                        </button>
                      </div>

                      {mode !== "login" && (
                        <span className="field-hint">{t.passwordHint}</span>
                      )}
                    </div>
                  )}

                  {(mode === "company-request" || mode === "reset") && (
                    <div className="field-group">
                      <label htmlFor="confirm">{t.confirmPassword}</label>

                      <div className="input-wrap">
                        <LockKeyhole size={18} />
                        <input
                          id="confirm"
                          type="password"
                          value={confirm}
                          onChange={(event) =>
                            setConfirm(event.target.value)
                          }
                          placeholder="••••••••"
                          autoComplete="new-password"
                          minLength={8}
                          maxLength={72}
                          required
                        />
                      </div>
                    </div>
                  )}

                  {mode === "login" && (
                    <div
                      className="forgot-row"
                      style={{
                        justifyContent: "space-between",
                        gap: "12px",
                        flexWrap: "wrap",
                      }}
                    >
                      <button
                        type="button"
                        onClick={() => changeMode("resend")}
                      >
                        {t.resend}
                      </button>

                      <button
                        type="button"
                        onClick={() => changeMode("forgot")}
                      >
                        {t.forgot}
                      </button>
                    </div>
                  )}

                  <button
                    className="submit-button"
                    type="submit"
                    disabled={loading}
                  >
                    {loading ? (
                      <span className="button-spinner"></span>
                    ) : (
                      <>
                        {mode === "login"
                          ? t.loginButton
                          : mode === "company-request"
                            ? t.submitCompanyRequest
                            : mode === "company-approval"
                              ? t.approveCompany
                              : mode === "forgot"
                              ? t.sendReset
                              : mode === "resend"
                                ? t.resend
                                : t.resetButton}

                        {isArabic ? (
                          <ArrowLeft size={18} />
                        ) : (
                          <ArrowRight size={18} />
                        )}
                      </>
                    )}
                  </button>
                </form>
              )}

              {(mode === "forgot" ||
                mode === "resend" ||
                mode === "reset" ||
                mode === "verify" ||
                mode === "company-request" ||
                mode === "company-approval") && (
                <button
                  type="button"
                  className="back-link"
                  onClick={() => changeMode("login")}
                >
                  {isArabic ? (
                    <ArrowRight size={16} />
                  ) : (
                    <ArrowLeft size={16} />
                  )}
                  {t.back}
                </button>
              )}

              <div className="form-security">
                <ShieldCheck size={15} />
                <span>{t.secure}</span>
              </div>
            </div>
            {mode === "login" && (
              <button type="button" className="nova-create-company-entry" onClick={startCompanyCreation}>
                <Building2 size={18} />
                {t.createCompanyEntry}
              </button>
            )}
          </section>
        </main>
      )}

      <footer className="site-footer">
        <span>
          {t.footer} © {new Date().getFullYear()}
        </span>
        <span>{t.rights}</span>
      </footer>
    </div>
  );
}

export default App;
