"""Fenêtre principale de l'IHM — poste d'anesthésie virtuel (§ 5, M5.9/M6).

Cette fenêtre assemble **l'intégralité** des briques d'interface construites en
M5 et M6, chacune restant testable sans écran :

* **courbes temps réel** pression/débit/volume en **double tracé
  vérité/mesuré** (M5.10) — l'erreur d'instrument est observable, pas supposée ;
* **noyau dans un fil dédié** publiant des instantanés immuables via
  :class:`~ihm.pont_noyau.PontNoyau` (M6.1) : l'IHM ne détient aucune référence
  mutable vers l'état du noyau et ne peut jamais le bloquer ;
* **commande du temps** (M6.5) : pause, pas unique, pas d'un cycle,
  **défilement arrière** dans le tampon circulaire ;
* **synoptique multicouche généré depuis la topologie** (M6.2/M6.3) : aucune
  position graphique en dur, les couches sont commutables ;
* **inspecteurs** (M6.4) : tout composant expose ports, variables d'état et
  résidu de conservation.

Qt (groupe optionnel ``ihm``) est importé **paresseusement** : le module se
charge toujours, et :func:`construire_donnees_courbes` — la logique testable —
n'exige jamais Qt, de sorte que les portes de vérification restent exécutables
sans écran.

Lancement : ``python -m ihm.application`` (ou ``make demo``).
"""

from __future__ import annotations

import sys
from typing import Any

from ihm.commande_temps import CommandeTemps, CurseurRelecture, ModeTemps
from ihm.inspecteurs.inspecteur import Inspecteur
from ihm.pont_noyau import Commande, PontNoyau
from ihm.synoptique.scene import (
    COUCHES_SYNOPTIQUE,
    GestionnaireCouches,
    ModeleScene,
    construire_scene,
)
from respirateur.dispositif.tranche_verticale import TrancheVerticale
from respirateur.physio.poumon import PoumonRC
from respirateur.references import RACINE_PROJET
from respirateur.simulateur import ReglagesVentilation
from respirateur.topologie.chargeur import charger
from respirateur.unites import (
    cmh2o_vers_pa,
    l_par_min_vers_m3_par_s,
    m3_par_s_vers_l_par_min,
    m3_vers_ml,
    ml_vers_m3,
    pa_vers_cmh2o,
)

#: Topologie par défaut du synoptique (ADR-004 : la topologie est une donnée).
CHEMIN_TOPOLOGIE = RACINE_PROJET / "topologies" / "fabius_gs.yaml"

#: Conversion vers les unités cliniques, par préfixe de nom de grandeur (ADR-001).
_CONVERSIONS = {
    "pression": pa_vers_cmh2o,
    "debit": m3_par_s_vers_l_par_min,
    "volume": m3_vers_ml,
}


def convertir_clinique(nom: str, valeur: float) -> float:
    """Convertit une grandeur SI vers son unité clinique d'affichage.

    La conversion vit à la **frontière d'affichage** (ADR-001) : le noyau ne
    manipule que des unités SI.
    """
    for prefixe, fonction in _CONVERSIONS.items():
        if nom.startswith(prefixe):
            return float(fonction(valeur))
    return valeur


def construire_tranche_demo() -> TrancheVerticale:
    """Construit la tranche verticale de démonstration (poumon adulte nominal)."""
    poumon = PoumonRC(
        compliance=ml_vers_m3(50.0) / cmh2o_vers_pa(1.0),
        resistance=cmh2o_vers_pa(10.0) / l_par_min_vers_m3_par_s(60.0),
    )
    reglages = ReglagesVentilation(
        volume_courant_cible=ml_vers_m3(500.0), frequence=15.0 / 60.0, rapport_ie=0.5
    )
    return TrancheVerticale(poumon=poumon, reglages=reglages, dt=2.0e-3)


def construire_donnees_courbes(nb_cycles: int = 6) -> dict[str, list[tuple[float, float]]]:
    """Exécute la tranche et renvoie les courbes en **unités cliniques**.

    Logique testable de la fenêtre : aucun composant Qt requis. Les pressions
    sont en cmH₂O, les débits en L·min⁻¹, les volumes en mL — conversion à la
    frontière d'affichage (ADR-001).
    """
    tranche = construire_tranche_demo()
    tranche.executer_cycles(nb_cycles)
    brutes = tranche.courbes()
    return {
        nom: [(t, convertir_clinique(nom, v)) for t, v in serie]
        for nom, serie in brutes.items()
    }


def charger_scene_synoptique(chemin: Any = None) -> ModeleScene:
    """Charge la topologie et en **génère** le modèle de scène (G6.1)."""
    return construire_scene(charger(chemin or CHEMIN_TOPOLOGIE))


# ---------------------------------------------------------------------------
# Modèle de la fenêtre — sans Qt, donc entièrement vérifiable sans écran.
# ---------------------------------------------------------------------------
#: Panneaux de courbes : (titre affiché, grandeur vraie, grandeur mesurée).
PANNEAUX = (
    ("Pression (cmH₂O)", "pression_vraie", "pression_mesuree"),
    ("Débit (L·min⁻¹)", "debit_vrai", "debit_mesure"),
    ("Volume (mL)", "volume_vrai", "volume_mesure"),
)

#: Fenêtre glissante affichée (s) — au-delà, les courbes défilent.
FENETRE_AFFICHAGE = 12.0


class ModeleFenetre:
    """État de la fenêtre interactive, indépendant de Qt.

    Détient la tranche verticale (noyau), la commande du temps, le curseur de
    relecture et les séries à tracer. La vue Qt ne fait que lire ce modèle :
    toute la logique d'interaction est ici, donc testable sans écran.
    """

    def __init__(self, tranche: TrancheVerticale | None = None) -> None:
        self.tranche = tranche or construire_tranche_demo()
        self.pont = PontNoyau()
        self.commande = CommandeTemps()
        self.curseur = CurseurRelecture(tampon=self.tranche.tampon)
        self.couches = GestionnaireCouches()
        self.scene = charger_scene_synoptique()
        self.series: dict[str, list[tuple[float, float]]] = {
            nom: [] for _titre, vrai, mesure in PANNEAUX for nom in (vrai, mesure)
        }
        self._t_simule = 0.0
        self._pas_dans_cycle = 0
        self._vt_min = 0.0
        self._vt_max = 0.0

    # -- Noyau ---------------------------------------------------------
    def pas_noyau(self, pont: PontNoyau, _temps: float) -> dict[str, float]:
        """Un pas du noyau, appelé par le fil dédié (jamais par l'IHM).

        Applique d'abord les commandes poussées par l'IHM, puis n'avance la
        physique que si la commande du temps l'autorise (pause / pas unique /
        pas de cycle). Les grandeurs publiées sont en SI ; la conversion
        clinique se fait à l'affichage.

        À chaque frontière de cycle, la correction cycle à cycle du contrôleur
        de volume est appliquée sur le VT **vrai** observé — exactement comme
        dans :meth:`TrancheVerticale.executer_cycles`, afin que le mode
        interactif et le mode scripté convergent de façon identique.
        """
        for commande in pont.drainer_commandes():
            self.appliquer_commande(commande)
        if not self.commande.doit_avancer():
            dernier = self.tranche.tampon.dernier()
            return dernier.en_dict() if dernier is not None else {}
        grandeurs = self.tranche.avancer_un_pas()
        self._t_simule = self.tranche.tampon.tous()[-1].temps

        volume = grandeurs["volume_vrai"]
        if self._pas_dans_cycle == 0:
            self._vt_min = self._vt_max = volume
        else:
            self._vt_min = min(self._vt_min, volume)
            self._vt_max = max(self._vt_max, volume)
        self._pas_dans_cycle += 1
        if self._pas_dans_cycle >= self.tranche.pas_par_cycle():
            self.tranche.corriger_cycle(self._vt_max - self._vt_min)
            self._pas_dans_cycle = 0
        return grandeurs

    def appliquer_commande(self, commande: Commande) -> bool:
        """Applique une commande d'IHM côté noyau. Retourne True si reconnue."""
        arguments = dict(commande.arguments)
        if commande.nom == "pause":
            self.commande.pause()
        elif commande.nom == "reprendre":
            self.commande.reprendre()
        elif commande.nom == "pas_unique":
            self.commande.pas_unique()
        elif commande.nom == "pas_cycle":
            self.commande.pas_cycle(self.tranche.pas_par_cycle())
        elif commande.nom == "reculer":
            self.curseur.reculer(int(arguments.get("n", 1)))
        elif commande.nom == "avancer":
            self.curseur.avancer(int(arguments.get("n", 1)))
        elif commande.nom == "au_present":
            self.curseur.au_present()
        elif commande.nom == "basculer_couche":
            self.couches.basculer(str(arguments["couche"]))
        else:
            return False
        return True

    # -- IHM -----------------------------------------------------------
    def rafraichir_series(self) -> dict[str, list[tuple[float, float]]]:
        """Met à jour les séries tracées depuis le dernier instantané publié.

        L'IHM lit une **référence immuable** (M6.1) : elle ne peut ni muter
        l'état du noyau ni le bloquer. En relecture (curseur reculé), les
        courbes restent figées sur l'historique consulté.
        """
        instantane = self.pont.dernier_instantane()
        if instantane is None:
            return self.series
        grandeurs = instantane.en_dict()
        for nom in self.series:
            if nom not in grandeurs:
                continue
            self.series[nom].append(
                (instantane.temps, convertir_clinique(nom, grandeurs[nom]))
            )
            # Fenêtre glissante : on ne conserve que l'horizon affiché.
            limite = instantane.temps - FENETRE_AFFICHAGE
            serie = self.series[nom]
            while serie and serie[0][0] < limite:
                serie.pop(0)
        return self.series

    def echantillon_relecture(self) -> dict[str, float]:
        """Grandeurs cliniques de l'échantillon pointé par le curseur (G6.4)."""
        if len(self.tranche.tampon) == 0:
            return {}
        echantillon = self.curseur.courant()
        return {
            nom: convertir_clinique(nom, valeur)
            for nom, valeur in echantillon.en_dict().items()
        }

    def texte_etat(self) -> str:
        """Ligne d'état : mode du temps, position du curseur, alarmes actives."""
        mode = "en pause" if self.commande.mode is ModeTemps.EN_PAUSE else "en marche"
        annoncees = self.tranche.alarmes.alarmes_annoncees()
        alarme = f"{len(annoncees)} alarme(s)" if annoncees else "aucune alarme"
        position = (
            "présent"
            if self.curseur.decalage == 0
            else f"−{self.curseur.decalage} échantillons"
        )
        return f"t = {self._t_simule:6.2f} s · {mode} · {position} · {alarme}"

    def inspecter(self, identifiant: str) -> dict[str, Any]:
        """Vue d'inspection d'un composant du synoptique (M6.4).

        Le synoptique est généré depuis la topologie : l'inspection expose donc
        le nœud de scène et, si le composant est instancié dans le noyau, ses
        variables d'état et son résidu de conservation.
        """
        noeud = self.scene.noeud(identifiant)
        vue: dict[str, Any] = {
            "identifiant": noeud.identifiant,
            "type": noeud.type,
            "couche": noeud.couche,
            "ports": list(noeud.ports),
        }
        composant = getattr(self.tranche, "composants", {}).get(identifiant)
        if composant is not None:
            inspecteur = Inspecteur(composant=composant)
            vue["variables_etat"] = inspecteur.variables_etat()
            vue["residu_conservation_max"] = inspecteur.residu_conservation_max()
        return vue


# ---------------------------------------------------------------------------
# Vue Qt.
# ---------------------------------------------------------------------------
def lancer(duree: float = 600.0) -> int:
    """Lance la fenêtre Qt interactive. Retourne un code de sortie.

    Si PySide6/pyqtgraph sont absents, affiche un message explicite et renvoie
    un code non nul, sans lever — l'IHM est optionnelle (groupe ``ihm``).
    """
    try:
        import pyqtgraph as pg  # type: ignore[import-untyped]
        from PySide6 import QtCore, QtWidgets  # type: ignore[import-not-found]
    except ImportError:
        print(
            "IHM indisponible : installez le groupe « ihm » "
            "(uv sync --extra ihm) pour lancer la fenêtre.",
            file=sys.stderr,
        )
        return 2

    from ihm.pont_noyau import FilNoyau
    from ihm.synoptique.vue_qt import construire_scene_qt

    modele = ModeleFenetre()
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)

    fenetre = QtWidgets.QMainWindow()
    fenetre.setWindowTitle("Poste d'anesthésie virtuel — temps réel (M6)")
    central = QtWidgets.QWidget()
    disposition = QtWidgets.QVBoxLayout(central)

    # -- Barre de commande du temps (M6.5) -----------------------------
    barre = QtWidgets.QHBoxLayout()

    def pousser(nom: str, **arguments: Any) -> None:
        """Pousse une commande vers le noyau (non bloquant, M6.1)."""
        modele.pont.pousser_commande(
            Commande(nom=nom, arguments=tuple(arguments.items()))
        )

    for etiquette, nom_commande, infobulle in (
        ("⏸ Pause", "pause", "Suspendre la simulation"),
        ("▶ Reprendre", "reprendre", "Reprendre la marche continue"),
        ("⏭ Pas", "pas_unique", "Avancer d'un seul pas de base"),
        ("⏭ Cycle", "pas_cycle", "Avancer d'un cycle respiratoire complet"),
        ("⏪ Reculer", "reculer", "Défiler en arrière dans le tampon (G6.4)"),
        ("⏩ Avancer", "avancer", "Défiler vers le présent"),
        ("⏮ Présent", "au_present", "Revenir au présent"),
    ):
        bouton = QtWidgets.QPushButton(etiquette)
        bouton.setToolTip(infobulle)
        if nom_commande in ("reculer", "avancer"):
            bouton.clicked.connect(
                lambda _=False, n=nom_commande: pousser(n, n_pas=50)
            )
        else:
            bouton.clicked.connect(lambda _=False, n=nom_commande: pousser(n))
        barre.addWidget(bouton)
    barre.addStretch(1)
    disposition.addLayout(barre)

    # -- Commutateurs de couches du synoptique (M6.3, G6.7) ------------
    barre_couches = QtWidgets.QHBoxLayout()
    barre_couches.addWidget(QtWidgets.QLabel("Couches :"))
    for couche in COUCHES_SYNOPTIQUE:
        case = QtWidgets.QCheckBox(couche)
        case.setChecked(modele.couches.est_active(couche))
        case.stateChanged.connect(
            lambda _etat=0, c=couche: pousser("basculer_couche", couche=c)
        )
        barre_couches.addWidget(case)
    barre_couches.addStretch(1)
    disposition.addLayout(barre_couches)

    onglets = QtWidgets.QTabWidget()

    # -- Onglet « Courbes » : double tracé vérité/mesuré (M5.10) -------
    panneau_courbes = QtWidgets.QWidget()
    disposition_courbes = QtWidgets.QVBoxLayout(panneau_courbes)
    traces: dict[str, Any] = {}
    for titre, cle_vraie, cle_mesuree in PANNEAUX:
        graphique = pg.PlotWidget(title=titre)
        graphique.showGrid(x=True, y=True, alpha=0.2)
        graphique.setLabel("bottom", "temps", units="s")
        # La légende DOIT être ajoutée **avant** les courbes : pyqtgraph
        # n'enregistre que les tracés créés après elle.
        graphique.addLegend(offset=(-10, 10))
        for cle, couleur, nom in (
            (cle_vraie, (0, 200, 0), "vérité"),
            (cle_mesuree, (255, 140, 0), "mesuré"),
        ):
            traces[cle] = graphique.plot(
                [], [], pen=pg.mkPen(couleur, width=2), name=nom
            )
        disposition_courbes.addWidget(graphique)
    onglets.addTab(panneau_courbes, "Courbes")

    # -- Onglet « Synoptique » : généré depuis la topologie (M6.2) ------
    vue_synoptique = QtWidgets.QGraphicsView()
    vue_synoptique.setScene(construire_scene_qt(modele.scene, modele.couches))
    vue_synoptique.setToolTip(
        f"Synoptique généré depuis {CHEMIN_TOPOLOGIE.name} "
        f"({len(modele.scene.noeuds)} composants) — aucune position en dur"
    )
    onglets.addTab(vue_synoptique, "Synoptique")

    # -- Onglet « Relecture » : valeurs de l'échantillon pointé (G6.4) --
    table = QtWidgets.QTableWidget(0, 2)
    table.setHorizontalHeaderLabels(["grandeur", "valeur (unité clinique)"])
    table.horizontalHeader().setStretchLastSection(True)
    onglets.addTab(table, "Relecture")

    disposition.addWidget(onglets)

    etat = QtWidgets.QLabel("")
    disposition.addWidget(etat)

    fenetre.setCentralWidget(central)
    fenetre.resize(1100, 820)
    fenetre.show()

    # -- Noyau dans son fil dédié, cadencé en temps réel (M6.1) --------
    fil = FilNoyau(
        pont=modele.pont,
        pas=modele.pas_noyau,
        dt=modele.tranche.dt,
        facteur_temps_reel=1.0,
    )
    fil.demarrer(duree)

    def rafraichir() -> None:
        """Rafraîchissement de l'IHM à 60 Hz — lecture seule du pont."""
        series = modele.rafraichir_series()
        for cle, courbe in traces.items():
            serie = series.get(cle, [])
            courbe.setData([t for t, _ in serie], [v for _, v in serie])
        # Recomposer la scène si les couches actives ont changé.
        vue_synoptique.setScene(construire_scene_qt(modele.scene, modele.couches))
        echantillon = modele.echantillon_relecture()
        table.setRowCount(len(echantillon))
        for ligne, (nom, valeur) in enumerate(sorted(echantillon.items())):
            table.setItem(ligne, 0, QtWidgets.QTableWidgetItem(nom))
            table.setItem(ligne, 1, QtWidgets.QTableWidgetItem(f"{valeur:.3f}"))
        etat.setText(modele.texte_etat())

    minuteur = QtCore.QTimer()
    minuteur.timeout.connect(rafraichir)
    minuteur.start(int(1000 / 60))

    app.aboutToQuit.connect(fil.arreter)
    code = int(app.exec())
    fil.arreter()
    return code


def main() -> None:
    """Point d'entrée ``python -m ihm.application``."""
    raise SystemExit(lancer())


if __name__ == "__main__":
    main()
