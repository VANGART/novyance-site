/* Novyance · formulaires de contact du site statique.
   Remplace le formulaire de contact Shopify : envoie les champs « contact[...] » à la fonction Supabase « contact ».
   Les pages qui gèrent déjà leur envoi (demande d'exemple) appellent preventDefault avant nous : on ne touche à rien. */
(function () {
  var MERCI = {
    "f-call": "ok3"
  };
  [].forEach.call(document.querySelectorAll("form[data-nv-contact]"), function (f) {
    f.addEventListener("submit", function (e) {
      if (e.defaultPrevented) return;
      var piege = f.querySelector('[name="_gotcha"]');
      e.preventDefault();
      if (piege && piege.value) return;
      var champs = {};
      [].forEach.call(f.elements, function (c) {
        var m = c.name && c.name.match(/^contact\[(.+)\]$/);
        if (m && c.value) champs[m[1]] = c.value;
      });
      /* le QG lit « body » : on y met la réponse des formulaires courts (Besoin, Métier, Logiciel, Tâche...) */
      if (!champs.body) champs.body = Object.keys(champs).filter(function (k) { return !/^(email|Demande|Nom|Telephone|Creneau)$/.test(k); })
        .map(function (k) { return k === "Besoin" ? champs[k] : k + " : " + champs[k]; }).join(". ");
      if (!champs.body) delete champs.body;
      var bouton = f.querySelector("button[type=submit],button:not([type])");
      if (bouton) bouton.disabled = true;
      var erreur = f.querySelector("[data-err]");
      if (erreur) erreur.hidden = true;
      /* data-exemple : demande d'exemple de prospection, même circuit que l'accueil (Pilotage, onglet Exemples 24 h) */
      var ex = f.getAttribute("data-exemple");
      fetch(ex ? f.action.replace(/contact$/, "exemple") : f.action, { method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify(ex ? { action: "demande", site: champs.Site, email: champs.email, source: ex, hp: "" }
          : { formulaire: f.id, page: location.pathname, champs: champs }) })
        .then(function (r) { if (!r.ok) throw new Error("erreur"); f.reset(); montrer(f, true); compter("formulaire-" + (ex ? "exemple" : f.id)); })
        .catch(function () { montrer(f, false); })
        .then(function () { if (bouton) bouton.disabled = false; });
    });
  });
  /* mesure sans cookie : un formulaire envoyé ou un clic sur le téléphone compte comme un événement GoatCounter */
  function compter(nom) { try { if (window.goatcounter && window.goatcounter.count) window.goatcounter.count({ path: nom, title: location.pathname, event: true }); } catch (e) {} }
  [].forEach.call(document.querySelectorAll('a[href^="tel:"]'), function (a) { a.addEventListener("click", function () { compter("clic-telephone"); }); });
  function montrer(f, ok) {
    var cible = ok && MERCI[f.id] && document.getElementById(MERCI[f.id]);
    if (cible) { cible.hidden = false; return; }
    var m = f.querySelector(".nv-retour") || f.appendChild(document.createElement("div"));
    m.className = "ok-msg nv-retour" + (ok ? "" : " err");
    m.setAttribute("role", ok ? "status" : "alert");
    m.textContent = ok ? f.getAttribute("data-merci") || "Demande reçue. Aurélien vous répond très vite, par mail."
      : "Une erreur s'est produite. Vérifiez votre adresse email, ou écrivez à contact@novyance.fr.";
  }

  /* « C'est mon cas » : écrit le problème dans la demande, le visiteur complète */
  [].forEach.call(document.querySelectorAll("[data-besoin]"), function (a) {
    a.addEventListener("click", function (e) {
      var c = document.querySelector("textarea[data-demande],.exf textarea");
      if (!c) return;
      e.preventDefault();
      if (!c.value || c.value === c.getAttribute("data-auto")) { c.value = a.getAttribute("data-besoin"); c.setAttribute("data-auto", c.value); }
      c.focus({ preventScroll: true });
      c.form.scrollIntoView({ block: "center", behavior: matchMedia("(prefers-reduced-motion:reduce)").matches ? "auto" : "smooth" });
    });
  });

  /* exemples en onglets */
  [].forEach.call(document.querySelectorAll(".mo"), function (s) {
    var b = [].slice.call(s.querySelectorAll(".mo-b button")), g = [].slice.call(s.querySelectorAll(".mo-g"));
    function voir(n) { b.forEach(function (x, i) { x.setAttribute("aria-pressed", i === n); g[i].hidden = i !== n; }); }
    b.forEach(function (x, i) { x.addEventListener("click", function () { voir(i); }); });
    s.querySelector(".mo-b").hidden = false; voir(0);
  });
  /* calculettes : tout se passe sur l'écran du visiteur */
  [].forEach.call(document.querySelectorAll("[data-calc]"), function (c) {
    var e = function (x) { return x.toLocaleString("fr-FR") + " €"; };
    function maj() {
      var v = {}, r = {};
      [].forEach.call(c.querySelectorAll("input"), function (i) {
        v[i.name] = +i.value;
        i.parentNode.querySelector("output").textContent = i.name === "m" || i.name === "p" ? e(+i.value) : i.value;
      });
      if (c.getAttribute("data-calc") === "devis") { r.dort = e(Math.round(v.n * v.m * v.s / 10 * 12)); r.un = e(v.m * 12) + " par an"; }
      else { r.ca = e(v.n * v.p) + " par mois"; r.cout = "dès " + e(v.n * 390); r.reste = e(v.n * (v.p - 390)) + " par mois"; }
      for (var k in r) c.querySelector('[data-r="' + k + '"]').textContent = r[k];
    }
    c.addEventListener("input", maj); maj();
  });
})();
