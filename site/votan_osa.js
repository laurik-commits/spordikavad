// „Võtan osa“: kliendipoolsed filtrid. Filter näitab ainult üritusi, mille väärtus on teada „jah“ (data-* = "1"); teadmata ("") jääb välja.
(function () {
  var list = document.getElementById("vo-list");
  if (!list) return;
  var sport = document.getElementById("vo-sport"), region = document.getElementById("vo-region");
  var flags = {beginner: document.getElementById("vo-beginner"), license: document.getElementById("vo-license"), kids: document.getElementById("vo-kids")};
  var rows = list.querySelectorAll("li[data-sport]");
  var empty = document.getElementById("vo-empty"), count = document.getElementById("vo-count");
  var today = "";
  try { today = new Intl.DateTimeFormat("sv-SE", {timeZone: "Europe/Tallinn"}).format(new Date()); } catch (e) {}
  function days(a, b) { return Math.round((Date.parse(b) - Date.parse(a)) / 86400000); }

  // registreerimise tähtaeg: esile, kui see on lähema 7 päeva sees (arvutatakse lehe avamisel, et see ei vananeks)
  if (today) rows.forEach(function (li) {
    var d = li.dataset.deadline, el = li.querySelector(".vo-deadline");
    if (!d || !el) return;
    var left = days(today, d);
    el.classList.toggle("soon", left >= 0 && left <= 7);
    el.classList.toggle("past", left < 0);
  });

  function apply() {
    var shown = 0;
    rows.forEach(function (li) {
      var ok = (!sport.value || (sport.value.indexOf("g:") === 0 ? li.dataset.group === sport.value.slice(2) : li.dataset.sport === sport.value)) && (!region.value || li.dataset.region === region.value);
      Object.keys(flags).forEach(function (k) {
        // „sobib algajale“, „litsentsi pole vaja“ (= teada, et litsentsi ei vaja: data-license "0") ja „lastele“
        if (flags[k] && flags[k].checked) ok = ok && li.dataset[k] === (k === "license" ? "0" : "1");
      });
      li.hidden = !ok;
      if (ok) shown++;
    });
    document.querySelectorAll(".vo-week").forEach(function (h) {
      var ol = h.nextElementSibling;
      h.hidden = ol.querySelectorAll("li:not([hidden])").length === 0;
      ol.hidden = h.hidden;
    });
    document.querySelectorAll(".vo-month").forEach(function (h) {
      var sec = h.parentElement;
      h.hidden = sec.querySelectorAll("li:not([hidden])").length === 0;
    });
    if (empty) empty.hidden = shown > 0;
    if (count) count.textContent = shown;
    try { var q = []; if (sport.value) q.push("ala=" + sport.value); if (region.value) q.push("maakond=" + encodeURIComponent(region.value));
      Object.keys(flags).forEach(function (k) { if (flags[k] && flags[k].checked) q.push(k + "=1"); });
      history.replaceState(null, "", location.pathname + (q.length ? "?" + q.join("&") : "")); } catch (e) {}
  }
  [sport, region].concat(Object.keys(flags).map(function (k) { return flags[k]; })).forEach(function (el) { if (el) el.addEventListener("change", apply); });
  try {
    var p = new URLSearchParams(location.search);
    if (p.get("ala")) sport.value = p.get("ala");
    if (p.get("maakond")) region.value = p.get("maakond");
    Object.keys(flags).forEach(function (k) { if (flags[k] && p.get(k) === "1") flags[k].checked = true; });
  } catch (e) {}
  apply();
})();
