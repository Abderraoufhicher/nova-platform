
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  UserPlus, Users, RefreshCw, UserX, History,
  AlertCircle, CheckCircle2
} from "lucide-react";

import { getCurrentUser } from "./services/api";

import {
  getEmployees,
  addEmployee,
  changeEmployeeRole,
  setEmployeeAwardPermission,
  deactivateEmployee,
  getEmployeePermissionAudit,
} from "./services/employees";

const translations = {
  ar: {
    title: "إدارة الموظفين",
    subtitle: "إدارة أعضاء الشركة وأدوارهم وصلاحيات اعتماد قرارات الترسية.",
    email: "البريد الإلكتروني للموظف",
    role: "الدور الوظيفي",
    add: "إضافة الموظف",
    refresh: "تحديث",
    loading: "جارٍ تحميل الموظفين...",
    empty: "لا يوجد موظفون مسجلون في هذه الشركة.",
    registered: "يجب أن يكون الموظف قد أنشأ حساب NOVA وفعّل بريده الإلكتروني أولاً.",
    roles: {
      procurement_manager: "مدير المشتريات",
      procurement_user: "موظف مشتريات",
      requester: "مقدم طلبات",
      viewer: "مشاهد",
    },
    active: "نشط",
    inactive: "غير نشط",
    approval: "صلاحية اعتماد الترسية",
    grant: "مسموح له باعتماد قرارات الترسية",
    deny: "لا يملك صلاحية اعتماد الترسية",
    saveRole: "حفظ الدور",
    deactivate: "تعطيل العضوية",
    audit: "سجل تغييرات الصلاحيات",
    noAudit: "لا توجد تغييرات مسجلة.",
    actor: "بواسطة",
    target: "الموظف",
    granted: "منح صلاحية الاعتماد",
    revoked: "سحب صلاحية الاعتماد",
    roleChanged: "تغيير الدور",
    successAdd: "تمت إضافة الموظف بنجاح.",
    successUpdate: "تم تحديث بيانات الموظف.",
    confirm: "هل تريد تعطيل عضوية هذا الموظف؟",
    error: "تعذر تنفيذ العملية.",
    self: "حسابك الحالي",
    invitation: "لم يتم إرسال بريد دعوة؛ تتم إضافة حساب مسجل ومفعّل فقط.",
    adminOnly: "إدارة الموظفين متاحة لمدير الشركة ومدير المشتريات فقط.",
    save: "حفظ",
    permissionNote: "يمكن منح هذه الصلاحية لموظف المشتريات فقط.",
  },

  fr: {
    title: "Gestion des employés",
    subtitle: "Gérez les membres, leurs rôles et les autorisations d'approbation.",
    email: "E-mail de l'employé",
    role: "Rôle",
    add: "Ajouter l'employé",
    refresh: "Actualiser",
    loading: "Chargement des employés...",
    empty: "Aucun employé n'est encore enregistré.",
    registered: "L'employé doit d'abord créer un compte NOVA et vérifier son adresse e-mail.",
    roles: {
      procurement_manager: "Responsable des achats",
      procurement_user: "Agent des achats",
      requester: "Demandeur",
      viewer: "Lecteur",
    },
    active: "Actif",
    inactive: "Inactif",
    approval: "Autorisation d'approbation",
    grant: "Autorisé à approuver les décisions d'attribution",
    deny: "Non autorisé à approuver",
    saveRole: "Enregistrer le rôle",
    deactivate: "Désactiver l'adhésion",
    audit: "Historique des autorisations",
    noAudit: "Aucun changement enregistré.",
    actor: "Par",
    target: "Employé",
    granted: "Autorisation accordée",
    revoked: "Autorisation retirée",
    roleChanged: "Rôle modifié",
    successAdd: "Employé ajouté avec succès.",
    successUpdate: "Informations mises à jour.",
    confirm: "Désactiver l'adhésion de cet employé ?",
    error: "Impossible de terminer l'opération.",
    self: "Votre compte",
    invitation: "Aucun e-mail d'invitation n'est envoyé. Seuls les comptes vérifiés peuvent être ajoutés.",
    adminOnly: "Gestion réservée à l'administrateur et au responsable des achats.",
    save: "Enregistrer",
    permissionNote: "Cette autorisation est réservée aux agents des achats.",
  },

  en: {
    title: "Employee management",
    subtitle: "Manage company members, roles and award approval permissions.",
    email: "Employee email",
    role: "Role",
    add: "Add employee",
    refresh: "Refresh",
    loading: "Loading employees...",
    empty: "No employees are registered in this company.",
    registered: "The employee must first register a NOVA account and verify their email.",
    roles: {
      procurement_manager: "Procurement Manager",
      procurement_user: "Procurement User",
      requester: "Requester",
      viewer: "Viewer",
    },
    active: "Active",
    inactive: "Inactive",
    approval: "Award approval permission",
    grant: "Can approve award decisions",
    deny: "Cannot approve award decisions",
    saveRole: "Save role",
    deactivate: "Deactivate membership",
    audit: "Permission change history",
    noAudit: "No changes recorded.",
    actor: "By",
    target: "Employee",
    granted: "Award approval granted",
    revoked: "Award approval revoked",
    roleChanged: "Role changed",
    successAdd: "Employee added successfully.",
    successUpdate: "Employee information updated.",
    confirm: "Deactivate this employee membership?",
    error: "The operation could not be completed.",
    self: "Your account",
    invitation: "No invitation email is sent. Only registered and verified accounts can be added.",
    adminOnly: "Only company admins and procurement managers can manage employees.",
    save: "Save",
    permissionNote: "This permission is available only to procurement users.",
  },
};

const roleValues = [
  "procurement_manager",
  "procurement_user",
  "requester",
  "viewer",
];

export default function EmployeeManagement({
  company,
  language = "ar",
}) {
  const t = translations[language] || translations.ar;
  const rtl = language === "ar";

  const [members, setMembers] = useState([]);
  const [audit, setAudit] = useState([]);
  const [currentUser, setCurrentUser] = useState(null);

  const [email, setEmail] = useState("");
  const [newRole, setNewRole] = useState("procurement_user");

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [draftRoles, setDraftRoles] = useState({});

  const companyId = company?.id;

  const ownMembership = useMemo(
    () =>
      members.find(
        (member) =>
          String(member.user_id) === String(currentUser?.id)
      ),
    [members, currentUser]
  );

  const isAdmin = ownMembership?.role === "company_admin";

  const canManage =
    isAdmin ||
    ownMembership?.role === "procurement_manager";

  const load = useCallback(async () => {
    if (!companyId) return;

    setLoading(true);
    setError("");

    try {
      const [memberRows, user] = await Promise.all([
        getEmployees(companyId),
        getCurrentUser(),
      ]);

      setMembers(Array.isArray(memberRows) ? memberRows : []);
      setCurrentUser(user);

      try {
        const rows = await getEmployeePermissionAudit(companyId);
        setAudit(Array.isArray(rows) ? rows : []);
      } catch {
        setAudit([]);
      }
    } catch (err) {
      setError(err.message || t.error);
    } finally {
      setLoading(false);
    }
  }, [companyId, t.error]);

  useEffect(() => {
    load();
  }, [load]);

  async function handleAdd(event) {
    event.preventDefault();

    setError("");
    setNotice("");

    if (!email.trim()) return;

    setSaving(true);

    try {
      await addEmployee(companyId, {
        email: email.trim().toLowerCase(),
        role: newRole,
        can_approve_awards: false,
      });

      setEmail("");
      setNotice(t.successAdd);

      await load();
    } catch (err) {
      setError(err.message || t.error);
    } finally {
      setSaving(false);
    }
  }

  async function handleRoleSave(member) {
    const role = draftRoles[member.id];

    if (!role || role === member.role) return;

    setError("");
    setNotice("");
    setSaving(true);

    try {
      await changeEmployeeRole(
        companyId,
        member.id,
        role
      );

      setNotice(t.successUpdate);

      setDraftRoles((old) => {
        const next = { ...old };
        delete next[member.id];
        return next;
      });

      await load();
    } catch (err) {
      setError(err.message || t.error);
    } finally {
      setSaving(false);
    }
  }

  async function handlePermission(member, value) {
    setError("");
    setNotice("");
    setSaving(true);

    try {
      await setEmployeeAwardPermission(
        companyId,
        member.id,
        value
      );

      setNotice(t.successUpdate);
      await load();
    } catch (err) {
      setError(err.message || t.error);
    } finally {
      setSaving(false);
    }
  }

  async function handleDeactivate(member) {
    if (!window.confirm(t.confirm)) return;

    setError("");
    setNotice("");
    setSaving(true);

    try {
      await deactivateEmployee(companyId, member.id);

      setNotice(t.successUpdate);
      await load();
    } catch (err) {
      setError(err.message || t.error);
    } finally {
      setSaving(false);
    }
  }

  const styles = `
    .nova-employees {
      color: var(--text-primary, inherit);
    }

    .nova-emp-panel {
      border: 1px solid var(--border-color, rgba(130,130,150,.22));
      background: var(--card-bg, rgba(120,120,140,.05));
      border-radius: 18px;
      padding: 20px;
      margin: 16px 0;
    }

    .nova-emp-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      flex-wrap: wrap;
    }

    .nova-emp-head h2 {
      margin: 0 0 6px;
      font-size: 21px;
    }

    .nova-emp-head p,
    .nova-emp-muted {
      opacity: .72;
      line-height: 1.65;
      margin: 0;
    }

    .nova-emp-form {
      display: grid;
      grid-template-columns: minmax(0,1fr) minmax(180px,.5fr) auto;
      gap: 12px;
      align-items: end;
      margin-top: 18px;
    }

    .nova-emp-field {
      display: flex;
      flex-direction: column;
      gap: 7px;
      min-width: 0;
    }

    .nova-emp-field label {
      font-size: 13px;
      font-weight: 650;
    }

    .nova-emp-field input,
    .nova-emp-field select,
    .nova-emp-select {
      min-height: 43px;
      width: 100%;
      box-sizing: border-box;
      border: 1px solid var(--border-color, rgba(130,130,150,.3));
      border-radius: 10px;
      background: var(--input-bg, transparent);
      color: inherit;
      padding: 0 11px;
      font: inherit;
    }

    .nova-emp-btn {
      border: 1px solid var(--border-color, rgba(130,130,150,.3));
      border-radius: 10px;
      padding: 10px 13px;
      background: var(--card-bg, rgba(120,120,140,.1));
      color: inherit;
      font: inherit;
      font-weight: 650;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 7px;
      cursor: pointer;
    }

    .nova-emp-btn.primary {
      background: #6752d5;
      border-color: #6752d5;
      color: white;
    }

    .nova-emp-btn.danger {
      color: #dc6666;
    }

    .nova-emp-btn:disabled {
      opacity: .55;
      cursor: wait;
    }

    .nova-emp-row {
      display: grid;
      grid-template-columns: minmax(180px,1fr) minmax(150px,.7fr) minmax(210px,1fr) auto;
      gap: 14px;
      align-items: center;
      padding: 15px 0;
      border-top: 1px solid var(--border-color, rgba(130,130,150,.16));
    }

    .nova-emp-name {
      font-weight: 750;
    }

    .nova-emp-small {
      font-size: 12px;
      opacity: .7;
      margin-top: 4px;
      overflow-wrap: anywhere;
    }

    .nova-emp-permission {
      display: flex;
      align-items: flex-start;
      gap: 9px;
      font-size: 13px;
      line-height: 1.5;
    }

    .nova-emp-permission input {
      margin-top: 3px;
      accent-color: #6752d5;
    }

    .nova-emp-status {
      font-size: 11px;
      border-radius: 20px;
      padding: 4px 8px;
      background: rgba(40,160,110,.12);
      color: #28a06e;
      display: inline-block;
      margin-inline-start: 7px;
    }

    .nova-emp-status.off {
      background: rgba(210,90,90,.12);
      color: #d65c5c;
    }

    .nova-emp-actions {
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
      align-items: center;
    }

    .nova-emp-alert {
      padding: 11px 13px;
      border-radius: 10px;
      margin: 12px 0;
      font-size: 13px;
      display: flex;
      gap: 8px;
      align-items: flex-start;
    }

    .nova-emp-alert.error {
      background: rgba(220,65,65,.1);
      color: #dc6666;
    }

    .nova-emp-alert.success {
      background: rgba(35,165,110,.1);
      color: #28a06e;
    }

    .nova-emp-audit {
      font-size: 13px;
      display: grid;
      grid-template-columns: 1fr 1fr 1.5fr;
      gap: 10px;
      padding: 10px 0;
      border-top: 1px solid var(--border-color, rgba(130,130,150,.16));
    }

    @media(max-width:760px) {
      .nova-emp-form,
      .nova-emp-row,
      .nova-emp-audit {
        grid-template-columns: 1fr;
      }

      .nova-emp-actions {
        width: 100%;
      }
    }
  `;

  if (!companyId) return null;

  return (
    <section
      className="nova-employees"
      dir={rtl ? "rtl" : "ltr"}
    >
      <style>{styles}</style>

      <div className="nova-emp-panel">
        <div className="nova-emp-head">
          <div>
            <h2>
              <Users
                size={21}
                style={{
                  verticalAlign: "middle",
                  marginInlineEnd: 8,
                }}
              />
              {t.title}
            </h2>
            <p>{t.subtitle}</p>
          </div>

          <button
            className="nova-emp-btn"
            type="button"
            onClick={load}
            disabled={loading}
          >
            <RefreshCw size={15} />
            {t.refresh}
          </button>
        </div>

        {error && (
          <div className="nova-emp-alert error">
            <AlertCircle size={17} />
            {error}
          </div>
        )}

        {notice && (
          <div className="nova-emp-alert success">
            <CheckCircle2 size={17} />
            {notice}
          </div>
        )}

        {loading ? (
          <p className="nova-emp-muted">{t.loading}</p>
        ) : !canManage ? (
          <p className="nova-emp-muted">{t.adminOnly}</p>
        ) : (
          <>
            <form
              className="nova-emp-form"
              onSubmit={handleAdd}
            >
              <div className="nova-emp-field">
                <label htmlFor="nova-employee-email">
                  {t.email}
                </label>

                <input
                  id="nova-employee-email"
                  type="email"
                  required
                  value={email}
                  onChange={(event) =>
                    setEmail(event.target.value)
                  }
                  placeholder="employee@company.com"
                />
              </div>

              <div className="nova-emp-field">
                <label htmlFor="nova-employee-role">
                  {t.role}
                </label>

                <select
                  id="nova-employee-role"
                  value={newRole}
                  onChange={(event) =>
                    setNewRole(event.target.value)
                  }
                >
                  {roleValues
                    .filter(
                      (role) =>
                        isAdmin ||
                        role !== "procurement_manager"
                    )
                    .map((role) => (
                      <option key={role} value={role}>
                        {t.roles[role]}
                      </option>
                    ))}
                </select>
              </div>

              <button
                className="nova-emp-btn primary"
                type="submit"
                disabled={saving}
              >
                <UserPlus size={16} />
                {t.add}
              </button>
            </form>

            <p
              className="nova-emp-muted"
              style={{ fontSize: 12, marginTop: 10 }}
            >
              {t.registered} {t.invitation}
            </p>

            <div style={{ marginTop: 22 }}>
              {members.length === 0 ? (
                <p className="nova-emp-muted">{t.empty}</p>
              ) : (
                members.map((member) => {
                  const isSelf =
                    String(member.user_id) ===
                    String(currentUser?.id);

                  const canEdit =
                    !isSelf &&
                    member.is_active &&
                    (isAdmin ||
                      member.role !== "company_admin");

                  const selectedRole =
                    draftRoles[member.id] || member.role;

                  const canToggleApproval =
                    isAdmin ||
                    ownMembership?.role ===
                      "procurement_manager";

                  return (
                    <div
                      className="nova-emp-row"
                      key={member.id}
                    >
                      <div>
                        <div className="nova-emp-name">
                          {member.full_name ||
                            member.email ||
                            `User #${member.user_id}`}

                          {isSelf && (
                            <span className="nova-emp-status">
                              {t.self}
                            </span>
                          )}
                        </div>

                        <div className="nova-emp-small">
                          {member.email}
                        </div>

                        <span
                          className={
                            member.is_active
                              ? "nova-emp-status"
                              : "nova-emp-status off"
                          }
                        >
                          {member.is_active
                            ? t.active
                            : t.inactive}
                        </span>
                      </div>

                      <div className="nova-emp-field">
                        <label>{t.role}</label>

                        <select
                          className="nova-emp-select"
                          value={selectedRole}
                          disabled={!canEdit || saving}
                          onChange={(event) =>
                            setDraftRoles((old) => ({
                              ...old,
                              [member.id]: event.target.value,
                            }))
                          }
                        >
                          {roleValues
                            .filter(
                              (role) =>
                                isAdmin ||
                                role !== "procurement_manager"
                            )
                            .map((role) => (
                              <option key={role} value={role}>
                                {t.roles[role]}
                              </option>
                            ))}
                        </select>

                        {selectedRole !== member.role && (
                          <button
                            className="nova-emp-btn"
                            type="button"
                            disabled={saving}
                            onClick={() =>
                              handleRoleSave(member)
                            }
                          >
                            {t.saveRole}
                          </button>
                        )}
                      </div>

                      <div>
                        <label className="nova-emp-permission">
                          <input
                            type="checkbox"
                            checked={!!member.can_approve_awards}
                            disabled={
                              !canEdit ||
                              member.role !== "procurement_user" ||
                              !canToggleApproval ||
                              saving
                            }
                            onChange={(event) =>
                              handlePermission(
                                member,
                                event.target.checked
                              )
                            }
                          />

                          <span>
                            {t.approval}
                            <br />
                            <span className="nova-emp-small">
                              {member.can_approve_awards
                                ? t.grant
                                : t.deny}
                            </span>
                          </span>
                        </label>

                        <div className="nova-emp-small">
                          {t.permissionNote}
                        </div>
                      </div>

                      <div className="nova-emp-actions">
                        {!isSelf &&
                          member.is_active &&
                          isAdmin && (
                            <button
                              className="nova-emp-btn danger"
                              type="button"
                              disabled={saving}
                              onClick={() =>
                                handleDeactivate(member)
                              }
                            >
                              <UserX size={15} />
                              {t.deactivate}
                            </button>
                          )}
                      </div>
                    </div>
                  );
                })
              )}
            </div>
          </>
        )}
      </div>

      {canManage && (
        <div className="nova-emp-panel">
          <h3 style={{ marginTop: 0 }}>
            <History
              size={18}
              style={{
                verticalAlign: "middle",
                marginInlineEnd: 7,
              }}
            />
            {t.audit}
          </h3>

          {audit.length === 0 ? (
            <p className="nova-emp-muted">{t.noAudit}</p>
          ) : (
            audit.map((item) => (
              <div className="nova-emp-audit" key={item.id}>
                <span>
                  {new Date(item.created_at).toLocaleString(
                    language === "ar" ? "ar" : "en-GB"
                  )}
                </span>

                <span>
                  {item.action === "award_approval_granted"
                    ? t.granted
                    : item.action.startsWith(
                        "award_approval_revoked"
                      )
                    ? t.revoked
                    : item.action.includes("role")
                    ? t.roleChanged
                    : item.action}
                </span>

                <span>
                  {t.target}: #{item.target_user_id}
                  {" · "}
                  {t.actor}: #{item.actor_id}
                </span>
              </div>
            ))
          )}
        </div>
      )}
    </section>
  );
}
