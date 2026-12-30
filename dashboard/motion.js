/* Movement of the interface. It follows what really happens: a value received, a request in progress, a result saved.
   Nothing moves when the person asked the system for less motion, and every number ends on the exact received value. */
import {el} from "./core.js";

export const calm = matchMedia("(prefers-reduced-motion: reduce)");

/* Count from the value already shown to the one just received. The exact text is given to screen readers at once. */
const shown = new WeakMap();
export function countTo(node, value, format = String, key = node) {
  const from = shown.get(key) ?? 0, end = format(value);
  shown.set(key, value);
  if (calm.matches || document.hidden || from === value) {
    node.textContent = end;
    return node;
  }
  const started = performance.now(), last = 900;
  node.textContent = format(from);
  node.setAttribute("aria-label", end);
  const tick = (now) => {
    const part = Math.min((now - started) / last, 1), eased = 1 - (1 - part) ** 4;
    if (part === 1 || shown.get(key) !== value) {
      node.textContent = end;
      node.removeAttribute("aria-label");
      return;
    }
    node.textContent = format(Number.isInteger(value) && Number.isInteger(from) ? Math.round(from + (value - from) * eased) : from + (value - from) * eased);
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
  return node;
}

/* A press leaves a short wave where the pointer was. */
document.addEventListener("pointerdown", (event) => {
  const control = event.target.closest?.("button, .button");
  if (!control || control.disabled || calm.matches || control.classList.contains("link-button")) return;
  const box = control.getBoundingClientRect(), wave = el("i", undefined, "wave");
  wave.style.left = event.clientX - box.left + "px";
  wave.style.top = event.clientY - box.top + "px";
  wave.addEventListener("animationend", () => wave.remove());
  control.append(wave);
});

/* The marker of the menu slides to the page that is open. */
const rail = document.querySelector(".rail nav"), marker = el("i", undefined, "rail-marker");
rail.prepend(marker);
function follow() {
  const item = rail.querySelector("[aria-current]");
  marker.hidden = !item;
  if (!item) return;
  marker.style.transform = "translateY(" + item.offsetTop + "px)";
  marker.style.height = item.offsetHeight + "px";
}
window.addEventListener("page-shown", follow);
new ResizeObserver(follow).observe(rail);
