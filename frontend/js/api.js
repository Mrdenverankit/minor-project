// Shared fetch helper: talks to the Flask API with cookies and the CSRF header.
const API_BASE = "";

async function apiRequest(path, { method = "GET", body = null } = {}) {
  const options = {
    method,
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      "X-Requested-With": "HMS-Frontend",
    },
  };
  if (body !== null) options.body = JSON.stringify(body);

  let response;
  try {
    response = await fetch(API_BASE + path, options);
  } catch (networkError) {
    return { success: false, error: "Cannot reach the server. Is the Flask app running?" };
  }

  let payload = {};
  try {
    payload = await response.json();
  } catch (parseError) {
    payload = { success: false, error: "Unexpected response from server." };
  }
  return payload;
}

function showAlert(el, message, type) {
  el.textContent = message;
  el.className = "alert show " + (type === "success" ? "alert-success" : "alert-error");
}

function hideAlert(el) {
  el.className = "alert";
  el.textContent = "";
}

function setLoading(button, loading, idleText) {
  button.disabled = loading;
  button.innerHTML = loading
    ? '<span class="spinner"></span>Please wait...'
    : idleText;
}
