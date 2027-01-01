// What a click does when its data does not arrive. The pages that load data in
// place (usage, tournaments, damage calc) leave everything as it was and say so
// in one notice at the top of the screen, with a button that tries again.
(function () {
  var t = window.msT || function (s) { return s; };
  var notice = null;
  var retries = [];

  // fetch + JSON. What it throws carries a `reason`: "offline" when no whole
  // answer came back, "missing" for a 404, "late" for a 503, which is what the
  // site answers while the stats are still on their way, "server" for any other
  // refusal.
  window.msFetchJson = async function (url) {
    var res, reason = "offline";
    try {
      res = await fetch(url);
      if (res.ok) return await res.json();
      reason = { 404: "missing", 503: "late" }[res.status] || "server";
    } catch (e) { /* no answer, or it was cut off */ }
    var error = new Error("Could not load " + url + (res ? " (HTTP " + res.status + ")" : ""));
    error.reason = reason;
    throw error;
  };

  // Shows the notice and returns its text. An error without a reason is a bug
  // in the page, not in the request; visitors get the "problem on the site" text.
  // Two loads that fail together (both sides of the calculator) share a notice,
  // and its button tries both.
  window.msLoadError = function (error, retry) {
    console.error(error);
    var reason = error && error.reason;
    var text = reason === "offline" ? t("That did not load. Check your connection and try again.")
      : reason === "missing" ? t("No stats could be found for that choice.")
      : reason === "late" ? t("This is taking longer than usual. Try again in a moment.")
      : t("That did not load because of a problem on the site. Try again in a moment.");
    retries.push(retry);
    if (!notice) {
      notice = document.createElement("div");
      notice.className = "load-error";
      notice.setAttribute("role", "alert");
      notice.innerHTML = '<span></span><button type="button" class="load-error-retry"></button>' +
        '<button type="button" class="load-error-close">&times;</button>';
      var buttons = notice.querySelectorAll("button");
      buttons[0].textContent = t("Try again");
      buttons[0].addEventListener("click", function () {
        var again = retries;
        window.msClearLoadError();
        again.forEach(function (run) { run(); });
      });
      buttons[1].setAttribute("aria-label", t("Close"));
      buttons[1].addEventListener("click", window.msClearLoadError);
    }
    notice.firstChild.textContent = text;
    document.body.appendChild(notice);
    return text;
  };

  // Called when a new load starts: the old failure no longer matters.
  window.msClearLoadError = function () {
    retries = [];
    if (notice) notice.remove();
  };
})();
