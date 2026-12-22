"""Interface RouteAssist. Lancement : streamlit run app.py"""
import hashlib
import logging

import streamlit as st
from streamlit_folium import st_folium
from streamlit_geolocation import streamlit_geolocation

from routeassist import (carte, comprehension, geocodage, instructions, itineraire, lexique,
                         pipeline, synthese, transcription)
from routeassist.comprehension import COURT, RAPIDE, Demande
from routeassist.erreurs import ErreurRouteAssist
from routeassist.geocodage import Lieu

MA_POSITION = "Ma position"
PREFERENCES = {RAPIDE: "Plus rapide", COURT: "Plus court"}
etat = st.session_state


@st.cache_resource
def demarrer():
    pipeline.prechauffer()


def tenter(action, *args):
    """Exécute une action ; en cas d'échec, affiche un message clair et renvoie None."""
    try:
        return action(*args)
    except ErreurRouteAssist as e:
        st.error(str(e))
    except Exception:
        logging.exception("Erreur inattendue")
        st.error("Une erreur inattendue est survenue. Le détail est dans le terminal.")
    return None


def traiter_phrase(texte: str, vocal: bool = False):
    """Comprend la phrase, remplit le formulaire et lance la recherche si possible.
    Si un trajet est déjà complet, la phrase peut n'en modifier qu'une partie."""
    etat.phrase = texte
    en_cours = Demande(etat.depart, etat.destination, etat.preference)
    suite = bool(etat.depart.strip() and etat.destination.strip())
    with st.spinner("Analyse de la demande…"):
        nouvelle = (tenter(comprehension.comprendre_suite, texte, en_cours) if suite
                    else tenter(comprehension.comprendre, texte))
    if nouvelle is None:
        return
    if vocal:  # Whisper déforme parfois les noms de lieux
        entendue, nouvelle = nouvelle, lexique.corriger(nouvelle)
        for avant, apres in ((entendue.depart, nouvelle.depart),
                             (entendue.destination, nouvelle.destination)):
            if avant != apres:
                st.info(f"« {avant} » a été interprété comme « {apres} ». "
                        "Corrigez ci-dessous si besoin.")
    demande = tenter(pipeline.fusionner, nouvelle, etat.depart, etat.destination, etat.preference)
    if demande is None:
        return
    etat.depart, etat.destination = demande.depart or "", demande.destination or ""
    etat.preference = demande.preference
    if suite:
        annoncer_changements(en_cours, demande)
    elif not nouvelle.preference:
        st.info(f"Aucune préférence exprimée : « {PREFERENCES[demande.preference]} » est utilisé.")
    if not etat.depart:
        st.warning("Il manque le départ. Indiquez-le ci-dessous ou utilisez votre position.")
    elif not etat.destination:
        st.warning("Il manque la destination. Indiquez-la ci-dessous.")
    else:
        localiser()


def annoncer_changements(avant: Demande, apres: Demande):
    lignes = [f"{titre} : {a} → {b}" for titre, a, b in (
        ("Départ", avant.depart, apres.depart),
        ("Destination", avant.destination, apres.destination),
        ("Préférence", PREFERENCES[avant.preference], PREFERENCES[apres.preference])) if a != b]
    st.info("Trajet modifié. " + " ; ".join(lignes) if lignes
            else "Le trajet affiché correspond déjà à cette demande.")


def candidats(nom: str) -> list[Lieu]:
    if nom == MA_POSITION and etat.position:
        return [etat.position]
    return geocodage.chercher(nom)


def localiser():
    anciens, etat.lieux = etat.lieux or {}, None
    if not etat.depart.strip() or not etat.destination.strip():
        st.warning("Indiquez un départ et une destination.")
        return
    with st.spinner("Recherche des lieux…"):
        departs = tenter(candidats, etat.depart)
        arrivees = tenter(candidats, etat.destination) if departs else None
    if departs and arrivees:
        etat.lieux = {"departs": departs, "arrivees": arrivees, "nom": etat.destination}
        # Le choix fait entre homonymes reste valable pour un lieu qui n'a pas changé.
        for cle, liste in (("choix_depart", "departs"), ("choix_arrivee", "arrivees")):
            if anciens.get(liste) != etat.lieux[liste]:
                etat[cle] = 0  # effacer la clé laisserait l'ancien choix affiché dans le navigateur
        etat.choix_trajet = 0


def choisir_lieu(titre: str, lieux: list[Lieu], cle: str) -> Lieu:
    if len(lieux) == 1:
        st.caption(f"{titre} : {lieux[0].adresse}")
        return lieux[0]
    i = st.selectbox(f"{titre} : plusieurs lieux possibles, vérifiez le choix",
                     range(len(lieux)), format_func=lambda i: lieux[i].adresse, key=cle)
    return lieux[i]


@st.cache_data(show_spinner=False, max_entries=20)
def lire(texte: str) -> bytes:
    return synthese.synthetiser(texte)


def km(trajet) -> str:
    return f"{trajet.distance / 1000:.1f} km".replace(".", ",")


def nom_trajet(resultat, i: int) -> str:
    if i == resultat.rapide:
        return "Plus rapide et plus court" if i == resultat.court else "Plus rapide"
    return "Plus court" if i == resultat.court else f"Itinéraire {i + 1}"


def afficher_trajet():
    depart = choisir_lieu("Départ", etat.lieux["departs"], "choix_depart")
    arrivee = choisir_lieu("Destination", etat.lieux["arrivees"], "choix_arrivee")
    cle = (depart, arrivee, etat.preference)
    if etat.calcul is None or etat.calcul[0] != cle:
        with st.spinner("Calcul de l'itinéraire…"):
            resultat = tenter(itineraire.comparer, *cle)
        etat.choix_trajet = 0
        etat.calcul = (cle, resultat) if resultat else None
    if etat.calcul is None:
        return
    resultat = etat.calcul[1]
    if resultat.avertissement:
        st.warning(resultat.avertissement)
    trajets = resultat.trajets
    choisi = 0
    if len(trajets) > 1:
        choisi = st.radio(
            "Itinéraire", range(len(trajets)), key="choix_trajet", horizontal=True,
            format_func=lambda i: f"{nom_trajet(resultat, i)} : {km(trajets[i])}, "
                                  f"{instructions.duree_lisible(trajets[i].duree)}")
    trajet = trajets[choisi]
    a, b, c = st.columns([2, 4, 2])
    a.metric("Distance", km(trajet))
    b.metric("Durée estimée", instructions.duree_lisible(trajet.duree))
    c.metric("Préférence", PREFERENCES[resultat.preference])
    st.caption("Durée calculée sans le trafic en temps réel.")

    ecart = instructions.texte_ecart(resultat)
    if ecart:
        st.markdown(f"**{ecart}**")
    st_folium(carte.creer_carte(depart, arrivee, trajets, choisi, resultat.rapide, resultat.court),
              height=450, use_container_width=True, returned_objects=[], key="carte")
    if ecart and resultat.rapide != resultat.court:
        st.caption("Trait bleu : plus rapide. Pointillé orange : plus court."
                   + (" Gris : autres itinéraires." if len(trajets) > 2 else ""))

    if st.button("Écouter les instructions", icon=":material/volume_up:"):
        with st.spinner("Préparation de la voix…"):
            son = tenter(lire, instructions.texte_a_lire(trajet, etat.lieux["nom"]))
        if son:
            st.audio(son, format="audio/wav", autoplay=True)
    with st.expander("Instructions écrites", expanded=True):
        st.markdown("\n".join(f"{i}. {p}" for i, p in enumerate(instructions.phrases(trajet), 1)))


def main():
    st.set_page_config(page_title="RouteAssist", page_icon=":material/route:")
    demarrer()
    for cle, valeur in dict(depart="", destination="", preference=RAPIDE, phrase="", position=None,
                            lieux=None, calcul=None, dernier_audio=None).items():
        etat.setdefault(cle, valeur)

    st.title("RouteAssist")
    st.write("Dites où vous voulez aller, par exemple : « Je veux aller de Sahloul à la gare "
             "de Sousse par le chemin le plus rapide. »")

    st.caption("Ensuite, modifiez le trajet de la même façon : « par le plus court », "
               "« plutôt à Monastir », « je pars de Msaken ».")

    audio = st.audio_input("Demande vocale")
    with st.form("texte", border=False):
        ecrit = st.text_input("Ou écrivez votre demande", key="ecrit")
        envoyer = st.form_submit_button("Analyser la demande")
    if audio is not None:
        contenu = audio.getvalue()
        empreinte = hashlib.sha256(contenu).hexdigest()
        if empreinte != etat.dernier_audio:  # Streamlit relance le script à chaque clic
            etat.dernier_audio = empreinte
            with st.spinner("Transcription…"):
                texte = tenter(transcription.transcrire, contenu)
            if texte:
                traiter_phrase(texte, vocal=True)
    if envoyer and ecrit.strip():
        traiter_phrase(ecrit)
    if etat.phrase:
        st.markdown("**Demande entendue :**")
        st.text(etat.phrase)

    st.subheader("Trajet")
    st.caption("Pour partir de votre position, cliquez sur l'icône puis autorisez le navigateur.")
    p = streamlit_geolocation() or {}
    if p.get("latitude") is not None:
        position = Lieu(MA_POSITION, MA_POSITION, p["latitude"], p["longitude"])
        if position != etat.position:
            etat.position, etat.depart = position, MA_POSITION

    with st.form("trajet"):
        st.text_input("Départ", key="depart")
        st.text_input("Destination", key="destination")
        st.radio("Préférence", list(PREFERENCES), format_func=PREFERENCES.get, key="preference",
                 horizontal=True)
        if st.form_submit_button("Calculer l'itinéraire", type="primary"):
            localiser()
    if etat.lieux:
        afficher_trajet()


main()
