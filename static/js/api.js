// TASKFLOW API client with CSRF handling and unified error reporting
export function getCookie(name) {
  const match = document.cookie.match(new RegExp("(^|; )" + name + "=([^;]+)"));
  return match ? decodeURIComponent(match[2]) : "";
}

async function request(url, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  const headers = { ...(options.headers || {}) };
  let body = options.body;

  if (body && !(body instanceof FormData) && typeof body === "object") {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(body);
  }
  if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
    headers["X-CSRFToken"] = getCookie("csrftoken");
  }

  const res = await fetch(url, {
    method,
    headers,
    body,
    credentials: "same-origin",
  });

  if (res.status === 401) {
    window.location.href = `/login/?next=${encodeURIComponent(window.location.pathname + window.location.search)}`;
    throw new Error("Authentication required.");
  }
  if (res.status === 204) return null;

  let data = null;
  const ct = res.headers.get("content-type") || "";
  if (ct.includes("application/json")) {
    data = await res.json();
  }
  if (!res.ok) {
    const err = new Error((data && data.message) || `Request failed (${res.status})`);
    err.status = res.status;
    err.data = data;
    throw err;
  }
  return data;
}

export const api = {
  get: (url) => request(url),
  post: (url, body) => request(url, { method: "POST", body }),
  patch: (url, body) => request(url, { method: "PATCH", body }),
  put: (url, body) => request(url, { method: "PUT", body }),
  del: (url) => request(url, { method: "DELETE" }),
  upload: (url, formData) => request(url, { method: "POST", body: formData }),
};
