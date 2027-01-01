// The hover texts of the usage and tournament pages: what an element's
// data-tooltip says, shown in #tooltip next to the mouse.
(function () {
  var tooltip = document.getElementById("tooltip");

  // Below and right of the mouse, as far as the window has room for it.
  function place(event) {
    var view = document.documentElement;
    var left = Math.min(event.clientX + 10, view.clientWidth - tooltip.offsetWidth - 5);
    var top = event.clientY + 10;
    if (top + tooltip.offsetHeight > view.clientHeight) top = event.clientY - 10 - tooltip.offsetHeight;
    tooltip.style.left = Math.max(left, 0) + window.pageXOffset + "px";
    tooltip.style.top = Math.max(top, 0) + window.pageYOffset + "px";
  }

  // On the document, so elements the page adds later have theirs too.
  document.addEventListener("mouseover", function (event) {
    var owner = event.target.closest(".has-tooltip");
    var text = owner && owner.getAttribute("data-tooltip");
    if (!text) return;
    // Measured from the corner: where the last one was, a longer text could
    // stick out of the page, and a phone zooms out and scrolls to fit it.
    tooltip.style.left = tooltip.style.top = "0px";
    tooltip.textContent = text;
    tooltip.style.display = "block";
    place(event);
  });
  document.addEventListener("mousemove", function (event) {
    if (tooltip.style.display === "block") place(event);
  });
  document.addEventListener("mouseout", function (event) {
    var owner = event.target.closest(".has-tooltip");
    if (owner && !owner.contains(event.relatedTarget)) tooltip.style.display = "none";
  });
})();
