// Auto-escaping HTML templates. Scenario files, saved games and news are untrusted:
// build markup only with markup`...` and insert it only with setMarkup().

class SafeMarkup {
  constructor(value) {
    this.value = value;
  }
  toString() {
    return this.value;
  }
}

const ESCAPES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;", "`": "&#96;" };

function render(value) {
  if (value instanceof SafeMarkup) return value.value;
  if (Array.isArray(value)) return value.map(render).join("");
  if (value === null || value === undefined) return "";
  return String(value).replace(/[&<>"'`]/g, (ch) => ESCAPES[ch]);
}

/** Template tag: escapes every interpolated value except nested markup`...`. */
export function markup(strings, ...values) {
  return new SafeMarkup(strings.reduce((out, part, i) => out + render(values[i - 1]) + part));
}

/** Replace an element's content. Plain strings are shown as text, never parsed as HTML. */
export function setMarkup(element, content) {
  element.innerHTML = render(content);
}

/** A value as a JavaScript literal, for arguments inside inline on* handlers. */
export function jsArg(value) {
  return JSON.stringify(String(value));
}

/** A plain CSS color, or a neutral fallback, so data cannot add other style rules. */
export function cssColor(value) {
  const color = String(value).trim();
  return /^(?:#[0-9a-f]{3,8}|[a-z]+|(?:rgb|hsl)a?\([\d\s.,%/]+\))$/i.test(color) ? color : "#64748b";
}
