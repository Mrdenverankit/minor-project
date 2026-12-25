function addSupportShortcut(role) {
  const supportPage = role === "admin" ? "admin-support.html" : "patient-support.html";
  const link = document.createElement("a");
  link.className = "support-shortcut";
  link.href = supportPage;
  link.setAttribute("aria-label", "Open customer support");
  link.innerHTML = '<span class="support-shortcut-icon" aria-hidden="true">?</span><span>Customer Support</span>';
  document.body.appendChild(link);
}
