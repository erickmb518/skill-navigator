// navigator_core/browser/snapshot.js - Text snapshot of the page for the model, with a ref per interactive element.
//
// Runs inside the page (page.evaluate). Walks the DOM (open shadow roots included) in document order and writes one
// line per visible interactive element ("[12] button \"Buscar\"") and per piece of visible text, headings marked.
// Each interactive element gets the attribute data-nav-ref so the plugin finds it again by ref. Refs restart at 1 on
// every snapshot. Values of password fields are never written. Returns {url, title, lines}.
(() => {
  const INTERACTIVE_TAGS = new Set(["A", "BUTTON", "INPUT", "SELECT", "TEXTAREA", "SUMMARY", "OPTION"]);
  const INTERACTIVE_ROLES = new Set([
    "button", "link", "checkbox", "radio", "tab", "menuitem", "menuitemcheckbox", "menuitemradio", "option",
    "switch", "combobox", "textbox", "searchbox", "slider", "spinbutton", "treeitem",
  ]);
  const SKIP_TAGS = new Set(["SCRIPT", "STYLE", "NOSCRIPT", "TEMPLATE", "SVG", "CANVAS", "IFRAME", "HEAD", "META", "LINK"]);
  const MAX_TEXT = 300;
  const lines = [];
  let ref = 0;

  for (const old of document.querySelectorAll("[data-nav-ref]")) old.removeAttribute("data-nav-ref");

  const clean = (text, max) => {
    const value = (text || "").replace(/\s+/g, " ").trim();
    return value.length > max ? value.slice(0, max) + "…" : value;
  };

  const visible = (el) => {
    const style = window.getComputedStyle(el);
    if (style.display === "none" || style.visibility === "hidden" || style.opacity === "0") return false;
    if (el.getAttribute("aria-hidden") === "true") return false;
    const rect = el.getBoundingClientRect();
    return rect.width > 0 || rect.height > 0 || el.tagName === "OPTION";
  };

  const roleOf = (el) => {
    const explicit = (el.getAttribute("role") || "").toLowerCase();
    if (explicit) return explicit;
    const tag = el.tagName;
    if (tag === "A") return el.hasAttribute("href") ? "link" : "";
    if (tag === "BUTTON" || tag === "SUMMARY") return "button";
    if (tag === "SELECT") return "combobox";
    if (tag === "TEXTAREA") return "textbox";
    if (tag === "OPTION") return "option";
    if (tag === "INPUT") {
      const type = (el.getAttribute("type") || "text").toLowerCase();
      if (["button", "submit", "reset", "image"].includes(type)) return "button";
      if (type === "checkbox" || type === "radio") return type;
      if (type === "range") return "slider";
      if (type === "hidden") return "";
      return type === "search" ? "searchbox" : "textbox";
    }
    if (el.isContentEditable) return "textbox";
    if (el.hasAttribute("onclick") || el.getAttribute("tabindex") === "0") return "button";
    return "";
  };

  const labelText = (el) => {
    const id = el.getAttribute("id");
    if (id) {
      const label = document.querySelector(`label[for="${CSS.escape(id)}"]`);
      if (label) return label.innerText;
    }
    const parentLabel = el.closest("label");
    return parentLabel ? parentLabel.innerText : "";
  };

  const nameOf = (el) => {
    const labelledby = el.getAttribute("aria-labelledby");
    if (labelledby) {
      const text = labelledby.split(/\s+/).map((id) => document.getElementById(id)?.innerText || "").join(" ");
      if (text.trim()) return text;
    }
    return el.getAttribute("aria-label") || labelText(el) || el.getAttribute("alt") || el.getAttribute("title")
      || (["INPUT", "TEXTAREA", "SELECT"].includes(el.tagName) ? "" : el.innerText)
      || el.getAttribute("value") || el.getAttribute("placeholder") || el.getAttribute("name") || "";
  };

  const details = (el, role) => {
    const parts = [];
    const tag = el.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA") {
      const type = (el.getAttribute("type") || "text").toLowerCase();
      if (tag === "INPUT" && !["text", "button", "submit"].includes(type)) parts.push(`type=${type}`);
      if (el.placeholder) parts.push(`placeholder="${clean(el.placeholder, 80)}"`);
      if (type === "password") parts.push("value=<oculto>");
      else if (["checkbox", "radio"].includes(type)) parts.push(el.checked ? "marcado" : "desmarcado");
      else if (el.value && !["button", "submit"].includes(type)) parts.push(`value="${clean(el.value, 80)}"`);
      if (type === "submit") parts.push("envia_formulario");
    }
    if (tag === "BUTTON" && (el.getAttribute("type") || "submit").toLowerCase() === "submit" && el.form) {
      parts.push("envia_formulario");
    }
    if (tag === "SELECT") {
      const chosen = el.selectedOptions[0];
      if (chosen) parts.push(`escolhido="${clean(chosen.innerText, 60)}"`);
      const options = Array.from(el.options).slice(0, 15).map((o) => `"${clean(o.innerText, 40)}"`);
      parts.push(`opcoes=[${options.join(", ")}${el.options.length > 15 ? ", …" : ""}]`);
    }
    if (role === "link") {
      const href = el.getAttribute("href") || "";
      if (href && !href.startsWith("javascript:")) parts.push(`href="${clean(href, 120)}"`);
    }
    if (el.disabled || el.getAttribute("aria-disabled") === "true") parts.push("desabilitado");
    if (el.getAttribute("aria-expanded")) parts.push(`expandido=${el.getAttribute("aria-expanded")}`);
    return parts.join(" ");
  };

  const interactive = (el) => {
    if (el.tagName === "OPTION" && el.parentElement?.tagName === "SELECT") return "";
    const role = roleOf(el);
    if (!role) return "";
    if (INTERACTIVE_TAGS.has(el.tagName) || INTERACTIVE_ROLES.has(role) || el.isContentEditable) return role;
    return "";
  };

  const walk = (root) => {
    for (const node of root.childNodes) {
      if (node.nodeType === Node.TEXT_NODE) {
        const text = clean(node.textContent, MAX_TEXT);
        if (text && node.parentElement && visible(node.parentElement)) lines.push(text);
        continue;
      }
      if (node.nodeType !== Node.ELEMENT_NODE) continue;
      const el = node;
      if (SKIP_TAGS.has(el.tagName) || !visible(el)) continue;
      const role = interactive(el);
      if (role) {
        ref += 1;
        el.setAttribute("data-nav-ref", String(ref));
        const name = clean(nameOf(el), 120);
        const extra = details(el, role);
        lines.push(`[${ref}] ${role}${name ? ` "${name}"` : ""}${extra ? " " + extra : ""}`);
        if (el.tagName === "SELECT" || el.tagName === "TEXTAREA" || el.tagName === "INPUT") continue;
        if (role === "button" || role === "link") {
          if (el.shadowRoot) walk(el.shadowRoot);
          continue;
        }
      }
      const heading = /^H[1-6]$/.test(el.tagName) ? el.tagName[1] : "";
      if (heading) {
        lines.push(`${"#".repeat(Number(heading))} ${clean(el.innerText, MAX_TEXT)}`);
        continue;
      }
      if (el.shadowRoot) walk(el.shadowRoot);
      walk(el);
    }
  };

  walk(document.body || document.documentElement);
  const merged = [];
  for (const line of lines) {
    if (merged.length && merged[merged.length - 1] === line) continue;
    merged.push(line);
  }
  return { url: location.href, title: document.title || "", lines: merged };
})()
