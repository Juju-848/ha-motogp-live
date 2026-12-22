# MotoGP Live pour Home Assistant

Intégration qui lit l'**API officielle de motogp.com** (`api.motogp.pulselive.com`), celle que le site utilise lui‑même : calendrier, horaires des sessions, pilotes et classements. Pas de clé, pas de compte.

## Installation (Marketplace)

1. Dans Home Assistant, ouvre le **Marketplace**, puis le menu ⋮ → **Ajouter grâce à un lien GitHub**.
2. Colle `https://github.com/Juju-848/ha-motogp-live` et valide.
3. Ouvre **MotoGP Live** dans le Marketplace et clique sur **Télécharger**.
4. **Redémarre** Home Assistant (Paramètres → ⋮ → Redémarrer).
5. **Paramètres → Appareils et services → Ajouter une intégration → MotoGP Live**, puis choisis la catégorie (MotoGP par défaut). Tu peux ajouter l'intégration une 2ᵉ et une 3ᵉ fois pour Moto2 et Moto3 (préfixes `moto2_` / `moto3_`).

Les mises à jour apparaissent ensuite dans **Paramètres → Mises à jour**, comme pour les autres éléments du Marketplace.

L'icône de l'intégration s'affiche à partir de Home Assistant 2026.3.

<details><summary>Installation manuelle (sans Marketplace)</summary>

Copie le dossier `custom_components/motogp_live` dans `/config/custom_components/` (via Samba ou Studio Code Server), redémarre, puis fais l'étape 5 ci-dessus.
</details>

## Entités créées (catégorie MotoGP)

| Entité | État | Attributs utiles |
|---|---|---|
| `calendar.motogp_grands_prix` | GP en cours/suivant | un évènement par week‑end |
| `calendar.motogp_sessions` | session suivante | EL1, Practice, Q1/Q2, Sprint, Warm‑up, Course |
| `sensor.motogp_prochain_gp` | ex. « GP Thailand » | manche, circuit, pays, debut, fin, jours_restants, en_cours, horaires_publies, sessions, trace, trace_detaille, drapeau, image_fond, longueur_m, virages_gauche, virages_droite, ligne_droite_m, largeur_m |
| `sensor.motogp_prochaine_session` | horodatage | session, code, grand_prix, circuit |
| `sensor.motogp_prochaine_course` | horodatage de la course du dimanche | |
| `sensor.motogp_prochain_sprint` | horodatage du sprint | |
| `sensor.motogp_manches_restantes` | nombre | calendrier (liste complète) |
| `sensor.motogp_classement_pilotes` | leader | saison, saison_precedente, classement (position, numéro, pilote, pays, équipe, points, écart, victoires, podiums, photo…) |
| `sensor.motogp_classement_equipes` | équipe en tête | classement |
| `sensor.motogp_classement_constructeurs` | constructeur en tête | classement |
| `sensor.motogp_pilote_<numéro>` | position au championnat | points, équipe, constructeur, pays, victoires, podiums, photo |
| `image.motogp_trace_circuit` | date de mise à jour | tracé du prochain circuit, rogné pour remplir les cartes |
| `select.motogp_pilote_suivi_1` à `_3` | pilote choisi ou « Aucun » | pilotes ajoutés à la carte du classement |

### Bon à savoir
- **Avant la 1ʳᵉ course de la saison**, les classements affichent ceux de la saison précédente (`saison_precedente: true`) et les capteurs par pilote restent à « inconnu » (position) / 0 point.
- Les **horaires des sessions** apparaissent dès que motogp.com les publie (en général quelques semaines avant chaque GP). En attendant, le calendrier contient le week‑end entier.
- Mise à jour toutes les heures, toutes les 10 min pendant un week‑end de course.
- Les courses sont publiées sans heure de fin : durée estimée à 50 min (course) et 25 min (sprint).

## Cartes de tableau de bord

L'intégration installe elle-même 3 cartes (aucune ressource à ajouter) : **Modifier le tableau de bord → Ajouter une carte**, puis cherche « MotoGP ». Chacune a un éditeur visuel, s'adapte au thème clair ou sombre et à la largeur de l'écran.

| Carte | Contenu |
|---|---|
| `custom:motogp-circuit-card` | GP à venir ou en cours : drapeau, tracé du circuit, compte à rebours, longueur, virages, ligne droite, séances (barrées une fois terminées, « Direct » pendant la séance) |
| `custom:motogp-standings-card` | Podium avec photos et couleurs d'équipe, pilotes des pays choisis (France par défaut) et pilotes suivis, bouton « classement complet ». Clic sur un pilote : victoires, podiums, sprints |
| `custom:motogp-calendar-card` | Prochaines manches, la suivante mise en avant ; clic sur une manche : horaires du sprint et de la course |

Options communes :

```yaml
type: custom:motogp-circuit-card
categorie: motogp        # motogp, moto2 ou moto3
affichage: complet       # complet ou compact (version simple, une ligne)
on_click: deplier        # deplier, plus_d_infos (fiche de l'entité) ou aucun
```

Options propres à chaque carte :

```yaml
# Circuit
trace: blanc             # blanc, original ou detaille (tracé annoté de motogp.com)
image_fond: true
caracteristiques: true
seances: replie         # replie (clic pour déplier), deplie ou masque
# Classement
nationalites: [FR]
pilotes: [Pedro Acosta, Marco Bezzecchi]
podium: true
bouton_tout: true
# Calendrier
nombre: 5
afficher_passes: false
```

Couleur d'accent : variable de thème `motogp-accent-color` (rouge par défaut). Les photos, tracés et drapeaux sont chargés depuis motogp.com et flagcdn.com.

Le dossier [`dashboard/`](dashboard/) contient aussi des cartes Markdown, sans JavaScript.

## Exemples

Notification 30 min avant la course :

```yaml
automation:
  - alias: MotoGP – course dans 30 min
    triggers:
      - trigger: calendar
        event: start
        entity_id: calendar.motogp_sessions
        offset: "-00:30:00"
    conditions:
      - condition: template
        value_template: "{{ 'Course' in trigger.calendar_event.summary }}"
    actions:
      - action: notify.notify
        data:
          title: "🏁 MotoGP"
          message: "{{ trigger.calendar_event.summary }} dans 30 minutes"
```

Carte Markdown du classement :

```yaml
type: markdown
content: |
  ### Championnat {{ state_attr('sensor.motogp_classement_pilotes','saison') }}
  | Pos | Pilote | Équipe | Pts |
  |---|---|---|---|
  {% for r in state_attr('sensor.motogp_classement_pilotes','classement')[:10] -%}
  | {{ r.position }} | #{{ r.numero }} {{ r.pilote }} | {{ r.equipe }} | {{ r.points }} |
  {% endfor %}
```

## Tests

```bash
pip install -r requirements_test.txt
pytest
```
