# MotoGP Live pour Home Assistant

Intégration qui lit l'**API officielle de motogp.com** (`api.motogp.pulselive.com`), celle que le site utilise lui‑même : calendrier, horaires des sessions, pilotes et classements. Pas de clé, pas de compte.

## Installation

1. Copie le dossier `custom_components/motogp_live` dans `/config/custom_components/` (via le partage **Samba** ou **Studio Code Server**).
2. Redémarre Home Assistant.
3. **Paramètres → Appareils et services → Ajouter une intégration → MotoGP Live**, puis choisis la catégorie (MotoGP par défaut). Tu peux ajouter l'intégration une 2ᵉ et une 3ᵉ fois pour Moto2 et Moto3 (préfixes `moto2_` / `moto3_`).

## Entités créées (catégorie MotoGP)

| Entité | État | Attributs utiles |
|---|---|---|
| `calendar.motogp_grands_prix` | GP en cours/suivant | un évènement par week‑end |
| `calendar.motogp_sessions` | session suivante | EL1, Practice, Q1/Q2, Sprint, Warm‑up, Course |
| `sensor.motogp_prochain_gp` | ex. « GP Thailand » | manche, circuit, pays, debut, fin, jours_restants, en_cours, horaires_publies, sessions |
| `sensor.motogp_prochaine_session` | horodatage | session, code, grand_prix, circuit |
| `sensor.motogp_prochaine_course` | horodatage de la course du dimanche | |
| `sensor.motogp_prochain_sprint` | horodatage du sprint | |
| `sensor.motogp_manches_restantes` | nombre | calendrier (liste complète) |
| `sensor.motogp_classement_pilotes` | leader | saison, saison_precedente, classement (position, numéro, pilote, équipe, constructeur, points, écart, victoires, podiums…) |
| `sensor.motogp_classement_equipes` | équipe en tête | classement |
| `sensor.motogp_classement_constructeurs` | constructeur en tête | classement |
| `sensor.motogp_pilote_<numéro>` | position au championnat | points, équipe, constructeur, pays, victoires, podiums, photo |

### Bon à savoir
- **Avant la 1ʳᵉ course de la saison**, les classements affichent ceux de la saison précédente (`saison_precedente: true`) et les capteurs par pilote restent à « inconnu » (position) / 0 point.
- Les **horaires des sessions** apparaissent dès que motogp.com les publie (en général quelques semaines avant chaque GP). En attendant, le calendrier contient le week‑end entier.
- Mise à jour toutes les heures, toutes les 10 min pendant un week‑end de course.
- Les courses sont publiées sans heure de fin : durée estimée à 50 min (course) et 25 min (sprint).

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
