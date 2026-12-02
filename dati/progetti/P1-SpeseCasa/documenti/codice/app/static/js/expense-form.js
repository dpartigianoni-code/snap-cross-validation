/* Mostra i campi delle percentuali solo quando servono.
   Senza JavaScript i campi restano visibili e il modulo funziona lo stesso. */
(function () {
  "use strict";

  var group = document.getElementById("field-participants");
  var list = document.getElementById("participants-list");
  if (!group || !list) {
    return;
  }

  function currentSplit() {
    var checked = document.querySelector('input[name="split"]:checked');
    return checked && checked.value === "percent" ? "percent" : "equal";
  }

  function update() {
    group.setAttribute("data-split", currentSplit());
    var items = list.querySelectorAll("li");
    for (var index = 0; index < items.length; index += 1) {
      var box = items[index].querySelector('input[type="checkbox"]');
      items[index].setAttribute("data-selected", box && box.checked ? "true" : "false");
    }
  }

  var radios = document.querySelectorAll('input[name="split"]');
  for (var index = 0; index < radios.length; index += 1) {
    radios[index].addEventListener("change", update);
  }
  list.addEventListener("change", update);
  update();
})();
