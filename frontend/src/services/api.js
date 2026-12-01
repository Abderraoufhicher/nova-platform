
const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL ||
  "https://nova-api-xpv0.onrender.com"
).replace(/\/+$/, "");

const TOKEN_KEY = "nova_access_token";

export function getToken() {
  return sessionStorage.getItem(TOKEN_KEY);
}

export function saveToken(token) {
  sessionStorage.setItem(TOKEN_KEY, token);
}

export function clearToken() {
  sessionStorage.removeItem(TOKEN_KEY);
}

async function request(path, options = {}) {
  const headers = {
    Accept: "application/json",
    ...(options.headers || {}),
  };

  const token = getToken();

  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  });

  const contentType = response.headers.get("content-type") || "";

  const data = contentType.includes("application/json")
    ? await response.json()
    : await response.text();

  if (!response.ok) {
    const message =
      typeof data === "object" && data !== null
        ? data.detail || data.message
        : data;

    throw new Error(
      message || `Request failed (${response.status})`
    );
  }

  return data;
}

function postJson(path, body) {
  return request(path, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(body),
  });
}

export async function register(data) {
  return postJson("/auth/register", {
    email: data.email.trim().toLowerCase(),
    full_name: data.full_name.trim(),
    password: data.password,
    phone: data.phone?.trim() || null,
    role: data.role || "client",
  });
}

export async function login(email, password) {
  const body = new URLSearchParams();

  body.set("username", email.trim().toLowerCase());
  body.set("password", password);

  const result = await request("/auth/login", {
    method: "POST",
    headers: {
      "Content-Type": "application/x-www-form-urlencoded",
    },
    body: body.toString(),
  });

  if (result.access_token) {
    saveToken(result.access_token);
  }

  return result;
}

export async function getCurrentUser() {
  return request("/auth/me");
}

export async function logout() {
  clearToken();
}

export async function verifyEmail(token) {
  return postJson("/auth/verify-email", { token });
}

export async function resendVerification(email) {
  return postJson("/auth/resend-verification", {
    email: email.trim().toLowerCase(),
  });
}

export async function forgotPassword(email) {
  return postJson("/auth/forgot-password", {
    email: email.trim().toLowerCase(),
  });
}

export async function resetPassword(token, newPassword) {
  return postJson("/auth/reset-password", {
    token,
    new_password: newPassword,
  });
}
