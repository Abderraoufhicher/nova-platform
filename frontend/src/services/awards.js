
const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL ||
  "https://nova-api-xpv0.onrender.com"
).replace(/\/+$/, "");

const TOKEN_KEY = "nova_access_token";

function getHeaders(json = false) {
  const headers = {
    Accept: "application/json",
  };

  if (json) {
    headers["Content-Type"] = "application/json";
  }

  const token = sessionStorage.getItem(TOKEN_KEY);

  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  return headers;
}

async function request(path, options = {}) {
  let response;

  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers: {
        ...getHeaders(Boolean(options.body)),
        ...(options.headers || {}),
      },
    });
  } catch {
    throw new Error(
      "Unable to connect to NOVA server. Check your internet connection."
    );
  }

  const contentType = response.headers.get("content-type") || "";
  let data = null;

  try {
    if (contentType.includes("application/json")) {
      const responseText = await response.text();
      data = responseText ? JSON.parse(responseText) : null;
    } else {
      data = await response.text();
    }
  } catch {
    data = null;
  }

  if (!response.ok) {
    let detail = data;

    if (data && typeof data === "object") {
      detail = data.detail || data.message;
    }

    if (Array.isArray(detail)) {
      detail = detail
        .map((item) => item.msg || String(item))
        .join(" | ");
    }

    throw new Error(
      `${detail || "The server could not complete your request."} (HTTP ${response.status})`
    );
  }

  return data;
}

function postJson(path, payload) {
  return request(path, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

function basePath(companyId, rfqId) {
  return (
    `/procurement/companies/${encodeURIComponent(companyId)}` +
    `/rfqs/${encodeURIComponent(rfqId)}`
  );
}

// Retrieve submitted supplier quotations for an RFQ.
export async function getAwardQuotations(companyId, rfqId) {
  return request(`${basePath(companyId, rfqId)}/quotations`);
}

// Retrieve award decisions for an RFQ.
export async function getAwardDecisions(companyId, rfqId) {
  return request(`${basePath(companyId, rfqId)}/award-decisions`);
}

// Create a new supplier award decision.
export async function createAwardDecision(
  companyId,
  rfqId,
  payload
) {
  return postJson(
    `${basePath(companyId, rfqId)}/award-decisions`,
    {
      quotation_id: payload.quotation_id,
      selection_reason: payload.selection_reason,
      decision_notes: payload.decision_notes || null,
      comparison_snapshot: payload.comparison_snapshot || null,
    }
  );
}

// Resubmit a rejected award decision.
export async function resubmitAwardDecision(
  companyId,
  rfqId,
  decisionId,
  payload
) {
  return postJson(
    `${basePath(companyId, rfqId)}/award-decisions/${encodeURIComponent(decisionId)}/resubmit`,
    {
      quotation_id: payload.quotation_id,
      selection_reason: payload.selection_reason,
      decision_notes: payload.decision_notes || null,
      comparison_snapshot: payload.comparison_snapshot || null,
    }
  );
}

// Approve a pending award decision.
export async function approveAwardDecision(
  companyId,
  rfqId,
  decisionId,
  comment
) {
  return postJson(
    `${basePath(companyId, rfqId)}/award-decisions/${encodeURIComponent(decisionId)}/approve`,
    { comment }
  );
}

// Reject a pending award decision.
export async function rejectAwardDecision(
  companyId,
  rfqId,
  decisionId,
  comment
) {
  return postJson(
    `${basePath(companyId, rfqId)}/award-decisions/${encodeURIComponent(decisionId)}/reject`,
    { comment }
  );
}

// Retrieve the audit history of an award decision.
export async function getAwardAudit(
  companyId,
  rfqId,
  decisionId
) {
  return request(
    `${basePath(companyId, rfqId)}/award-decisions/${encodeURIComponent(decisionId)}/audit`
  );
}
