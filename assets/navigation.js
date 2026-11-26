const drawer = document.querySelector("#__drawer");
const openDrawer = document.querySelector("header label[for='__drawer']");
const closeDrawer = document.querySelector(".docs-nav__close");
const mobile = matchMedia("(max-width: 76.234375em)");

openDrawer.tabIndex = 0;
openDrawer.setAttribute("role", "button");
openDrawer.setAttribute("aria-label", "Open navigation");
openDrawer.setAttribute("aria-controls", "docs-navigation");
openDrawer.setAttribute("aria-expanded", "false");

openDrawer.addEventListener("keydown", (event) => {
  if (event.key === "Enter" || event.key === " ") {
    event.preventDefault();
    openDrawer.click();
  }
});

drawer.addEventListener("change", () => {
  openDrawer.setAttribute("aria-expanded", String(drawer.checked));
  if (mobile.matches && drawer.checked) closeDrawer.focus();
});

function dismissDrawer(restoreFocus) {
  if (!drawer.checked) return;
  drawer.click();
  if (restoreFocus) openDrawer.focus();
}

closeDrawer.addEventListener("click", () => dismissDrawer(true));
document.querySelector(".docs-nav__contents")?.addEventListener("click", (event) => {
  if (event.target.closest("a")) dismissDrawer(false);
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && mobile.matches) dismissDrawer(true);
});
