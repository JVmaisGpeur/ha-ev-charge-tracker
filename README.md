# 🔌 Suivi de recharge VE — Home Assistant

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/)
![Version](https://img.shields.io/badge/version-1.4.0-blue)
![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2025.1%2B-41BDF5)

Suivez chaque recharge de votre véhicule électrique branché sur une **prise connectée** :
d'où vient l'énergie (**réseau**, **panneaux solaires**, **batteries domestiques**), combien elle a **coûté**
et combien vous avez **économisé** — session par session, et jour par jour, mois par mois, année par année.

Pensé pour les petits véhicules rechargés sur une prise classique (Renault Twizy, voiturette, scooter, vélo…),
il fonctionne avec n'importe quel véhicule dont la recharge passe par une prise qui mesure sa consommation.

<p align="center"><img src="docs/carte.png" alt="Carte Suivi de recharge VE" width="480"></p>

---

## ✨ Fonctionnalités

- **Détection automatique des recharges** : seuil de puissance et temporisations de début / fin réglables (pas de fausse session au moindre pic).
- **Répartition des sources en temps réel** : la puissance de la prise est partagée au prorata entre réseau, solaire et batteries.
- **Coût et économie** : l'énergie tirée du réseau est valorisée au tarif en cours (heures creuses / pleines…), l'énergie solaire et batteries est comptée comme économisée.
- **Session en cours ou dernière session** : début, fin, durée, énergie, part de chaque source, coût, économie.
- **Historique** compatible avec les statistiques long terme de Home Assistant (tableau Énergie, graphiques…).
- **Carte Lovelace incluse**, chargée automatiquement :
  - photo de votre véhicule (animée pendant la charge) et son nom ;
  - bouton **Démarrer / Arrêter la charge** avec **demande de confirmation** ;
  - **heure de fin facultative** au démarrage (+1 h, +2 h, +4 h ou heure précise) pour couper la charge avant son terme, modifiable pendant la charge ;
  - camembert des sources, coût, économie ;
  - historique : aujourd'hui, hier, ce mois, mois dernier, cette année, année dernière.
- **Voiture connectée (facultatif)** : niveau, santé, tension, courant et températures de la batterie sur la carte, **arrêt à un niveau choisi** (80 % par exemple), niveau de départ et d'arrivée, rendement du chargeur, **compteur de charges partielles** et conseil de charge à 100 %.
- **Événements** de début et de fin de session pour vos automatisations (SMS, notification…).
- Configuration **100 % depuis l'interface**, carte et assistant **en français et en anglais** (suivant la langue de Home Assistant), montants dans **la monnaie de votre installation**. Plusieurs véhicules possibles.

---

## 📋 Ce qu'il vous faut

| | Capteur | Obligatoire | Exemple |
|---|---|:---:|---|
| 🔌 | **Puissance de la prise** du véhicule (W ou kW) | ✅ | `sensor.prise_garage_puissance` (Shelly Plug, Meross, Tuya…) |
| 🔌 | **Énergie cumulée de la prise** (Wh ou kWh, compteur qui ne se remet pas à zéro) | ✅ | `sensor.prise_garage_energie` |
| 🔌 | **Interrupteur de la prise** | ➖ | `switch.prise_garage` — active le bouton de la carte |
| 🏠 | **Puissance réseau** (W ou kW) | ✅ | `sensor.shelly_em_phase_a_puissance`, compteur Linky (TIC)… |
| ☀️ | **Puissance solaire** (W ou kW) | ➖ | onduleur, micro-onduleurs, Shelly sur la ligne PV… |
| 🔋 | **Puissance des batteries domestiques** (W ou kW) | ➖ | Zendure, Marstek, Victron… |
| 💶 | **Prix actuel du kWh** (dans votre monnaie) | ✅ | `input_number.prix_kwh`, capteur Tempo / EDF… |
| 🚗 | **Capteurs de la voiture** (niveau de batterie, SOH, tension, courant, températures…) | ➖ | boîtier OBD / CAN sous ESPHome, intégration du constructeur… |

Sans solaire ni batteries, toute l'énergie est simplement comptée comme venant du réseau.

### Convention de signe

| Capteur | Doit être **positif** quand… | Sinon |
|---|---|---|
| Réseau | vous **soutirez** du réseau | cocher « Inverser le signe du réseau » |
| Solaire | les panneaux **produisent** | cocher « Inverser le signe du solaire » |
| Batteries | les batteries **se déchargent** vers la maison | cocher « Inverser le signe des batteries » |

Les valeurs négatives (injection, charge des batteries, veille de l'onduleur la nuit) sont ramenées à 0.

### Un prix en heures creuses / heures pleines ?

L'intégration lit **un seul** prix : celui en vigueur. Exemple avec deux aides `input_number.prix_kwh_hc`,
`input_number.prix_kwh_hp`, un `input_number.prix_kwh` et un capteur binaire `binary_sensor.heures_creuses` :

```yaml
alias: Tarif électricité
triggers:
  - trigger: state
    entity_id: [binary_sensor.heures_creuses, input_number.prix_kwh_hc, input_number.prix_kwh_hp]
actions:
  - action: input_number.set_value
    target: { entity_id: input_number.prix_kwh }
    data:
      value: >
        {{ states('input_number.prix_kwh_hc') if is_state('binary_sensor.heures_creuses', 'on')
           else states('input_number.prix_kwh_hp') }}
```

---

## 📦 Installation

### Via HACS (recommandé)

[![Ouvrir dans HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=JVmaisGpeur&repository=ha-ev-charge-tracker&category=integration)

1. HACS → menu ⋮ → **Dépôts personnalisés** → ajouter `https://github.com/JVmaisGpeur/ha-ev-charge-tracker`, catégorie **Intégration**.
2. Rechercher **Suivi de recharge VE** → **Télécharger**.
3. Redémarrer Home Assistant.

### Manuellement

1. Copier `custom_components/ev_charge_tracker` dans `/config/custom_components/`.
2. Redémarrer Home Assistant.

---

## ⚙️ Configuration

**Paramètres → Appareils et services → Ajouter une intégration → Suivi de recharge VE**

| Champ | Description | Défaut |
|---|---|---|
| Nom du véhicule | Sert aussi de **préfixe des entités** (« Zoé » → `sensor.zoe_session_energie`). Le préfixe n'est plus modifiable ensuite. | Ma voiture |
| Photo du véhicule | Envoyez une photo ou choisissez-la dans vos médias (PNG détouré conseillé). | silhouette de voiture |
| Capteurs | Voir [Ce qu'il vous faut](#-ce-quil-vous-faut). | |
| Seuil de détection | Puissance au-dessus de laquelle la prise est « en charge ». | 50 W |
| Délai avant début | Temps au-dessus du seuil avant d'ouvrir une session. | 30 s |
| Délai avant fin | Temps sous le seuil avant de clôturer la session. | 300 s |

Tout est modifiable ensuite via **Configurer** : **nom affiché**, **photo**, capteurs et réglages.

---

## 📊 Entités créées

Exemple pour un véhicule nommé « Zoé » (préfixe `zoe`) :

| Entité | Description |
|---|---|
| `binary_sensor.zoe_en_charge` | Recharge en cours |
| `sensor.zoe_source_reseau` / `_solaire` / `_batterie` | Puissance disponible par source (W) |
| `sensor.zoe_p_reseau` / `_solaire` / `_batterie` | Part de la puissance de la prise fournie par chaque source (W) |
| `sensor.zoe_kwh_reseau` / `_solaire` / `_batterie` | Énergie cumulée par source (kWh, statistiques long terme) |
| `sensor.zoe_cout_reseau` | Coût cumulé de l'énergie réseau (€) |
| `sensor.zoe_economie` | Économie cumulée solaire + batteries (€) |
| `sensor.zoe_session_debut` / `_fin` / `_duree` | Horaires et durée de la session |
| `sensor.zoe_session_energie` | Énergie de la session (kWh, lue sur le compteur de la prise) |
| `sensor.zoe_session_reseau` / `_solaire` / `_batterie` | Énergie de la session par source (kWh) |
| `sensor.zoe_session_cout` / `_economie` | Coût et économie de la session (€) |
| `sensor.zoe_arret_programme` | Heure de coupure programmée de la prise (vide si aucune) |

Pendant une charge, les capteurs `session_*` évoluent en direct ; ensuite ils gardent le bilan de la dernière session.

---

Avec un capteur de niveau de batterie :

| Entité | Description |
|---|---|
| `sensor.zoe_niveau_batterie` | Dernier niveau connu, gardé quand la voiture dort (attributs `measured_at`, `estimated`, `readings`) |
| `sensor.zoe_niveau_vise` | Niveau auquel la prise sera coupée (vide si aucun) |
| `sensor.zoe_session_niveau_debut` / `_fin` | Niveau au début et à la fin de la charge |
| `sensor.zoe_session_energie_batterie`, `sensor.zoe_rendement_chargeur` | Énergie entrée dans la batterie et rendement (si la voiture a répondu au moins 90 % de la charge) |
| `sensor.zoe_charges_partielles` | Charges partielles depuis la dernière complète |
| `sensor.zoe_charges_partielles_total`, `sensor.zoe_charges_completes` | Compteurs depuis l'installation |
| `sensor.zoe_derniere_charge_complete` | Date de la dernière charge à 100 % |
| `sensor.zoe_energie_restante` / `_duree_restante` | Énergie à la prise et durée jusqu'au niveau visé, apprises sur vos charges |
| `binary_sensor.zoe_charge_complete_conseillee` | Une charge à 100 % est conseillée (attribut `reasons`) |

`binary_sensor.zoe_branchee` existe toujours : branchement confirmé par vous ou par une charge, oublié quand la voiture roule.

---

## 🖼️ Carte

La carte est chargée automatiquement, rien à ajouter dans les ressources.
Ajoutez-la depuis l'éditeur (**Suivi de recharge VE**) ou en YAML :

```yaml
type: custom:ev-charge-card
entity: binary_sensor.zoe_en_charge
# title: Zoé            # par défaut : nom affiché de l'intégration
# image: /local/ma.png  # par défaut : photo choisie dans l'intégration
# show_battery: true    # batterie de la voiture
# show_history: true    # historique par période
# confirm: true         # confirmation avant d'arrêter la charge (le démarrage passe toujours par le choix de l'heure de fin)
```

---

## ⏱️ Heure de fin de charge

En confirmant **Démarrer la charge**, la carte propose une heure de fin facultative.
C'est l'intégration qui coupe la prise à l'heure prévue : cela fonctionne même navigateur fermé
et survit à un redémarrage (si l'heure est passée pendant l'arrêt, la prise est coupée au redémarrage).
L'arrêt programmé est annulé si la prise est coupée avant, ou quand la charge se termine d'elle-même.

Deux services permettent aussi de le piloter depuis vos automatisations :

```yaml
action: ev_charge_tracker.set_end_time
data:
  entity_id: binary_sensor.zoe_en_charge
  end_time: "06:30"          # aujourd'hui, ou demain si l'heure est passée
```

```yaml
action: ev_charge_tracker.cancel_end_time
data:
  entity_id: binary_sensor.zoe_en_charge
```

## 🔋 Voiture connectée

Dans **Configurer → Voiture connectée**, choisissez les capteurs que votre voiture fournit. Seul le **niveau de batterie** est nécessaire pour les fonctions ci-dessous.

- **Niveau voulu** : la prise est coupée quand il est atteint. Avec une heure de fin, le premier atteint arrête la charge. À 100 %, la voiture finit d'elle-même.
- **Voiture qui dort** : ses capteurs peuvent devenir indisponibles, le dernier relevé reste affiché avec son heure. Si elle se tait plus de 3 minutes en pleine charge, le niveau est **estimé** avec l'énergie de la prise (indiquez la capacité dans les réglages avancés ; sinon elle est apprise après une charge de 10 % ou plus). Sans capacité connue, la charge ne peut pas s'arrêter au niveau voulu tant que la voiture ne répond pas.
- **Charge à 100 % conseillée** : après 10 charges partielles ou 30 jours, au choix. Ces seuils sont **indicatifs**, ce n'est pas une consigne de constructeur : suivez d'abord la notice de votre véhicule.

```yaml
action: ev_charge_tracker.start_charge
data:
  entity_id: binary_sensor.zoe_en_charge
  target_soc: 80             # facultatif, 100 = charge complète
  end_time: "06:30"          # facultatif
  require_plugged: true      # facultatif : refuse si le branchement n'est pas confirmé
```

Autres actions : `set_target_soc`, `cancel_target_soc`, `set_plugged` (réponse à « la voiture est-elle branchée ? »).
Ces entités et actions forment un contrat stable pour un gestionnaire d'énergie ou vos automatisations.

## 📣 Notifications

Dans **Configurer → Notifications**, choisissez où les envoyer (panneau de Home Assistant, téléphone, SMS… plusieurs choix possibles) et quand : début de charge, fin avec le bilan, charge à 100 % conseillée, charge qui n'a pas démarré.
Une mise à jour depuis la 1.3 n'active rien tant que vous n'avez pas enregistré ce choix.

## 🔔 Événements

| Événement | Données |
|---|---|
| `ev_charge_tracker_session_started` | `name`, `start`, `power`, `sources` (W par source) |
| `ev_charge_tracker_session_ended` | `name`, `start`, `end`, `duration` (min), `energy`, `reseau`, `solaire`, `batterie` (kWh), `cout`, `economie` (€), `soc_start`, `soc_end`, `efficiency` (%), `battery_energy` (kWh), `charge_type` (`full`, `partial` ou vide) |
| `ev_charge_tracker_target_reached` | `name`, `target`, `level`, `estimated` — la prise vient d'être coupée au niveau voulu |
| `ev_charge_tracker_not_charging` | `name` — prise allumée, mais rien ne charge après 3 minutes |
| `ev_charge_tracker_end_time_reached` | `name`, `end_time` — la prise vient d'être coupée à l'heure programmée |

Exemple : notification de fin de charge.

```yaml
alias: Bilan de recharge
triggers:
  - trigger: event
    event_type: ev_charge_tracker_session_ended
actions:
  - action: notify.mobile_app_mon_telephone
    data:
      title: "✅ {{ trigger.event.data.name }} : charge terminée"
      message: >
        {{ trigger.event.data.energy }} kWh en {{ trigger.event.data.duration }} min —
        ☀️ {{ trigger.event.data.solaire }} · 🔋 {{ trigger.event.data.batterie }} ·
        réseau {{ trigger.event.data.reseau }} kWh.
        Coût {{ trigger.event.data.cout }} €, économisé {{ trigger.event.data.economie }} €.
```

---

## ❓ Questions fréquentes

**Une session démarre au moindre pic de consommation ?** Augmentez le seuil ou le délai avant début.

**La session se coupe en fin de charge (ralentissement) ?** Augmentez le délai avant fin.

**Le solaire est compté la nuit / le réseau reste à 0 ?** Vérifiez la convention de signe et cochez « Inverser » si besoin.

**Les données survivent-elles à un redémarrage ?** Oui : cumuls et sessions sont enregistrés et restaurés, et une charge en cours au moment du redémarrage continue.

**Je passe d'un package YAML aux mêmes noms d'entités ?** Supprimez d'abord le package et ses entités orphelines, puis ajoutez l'intégration avec le même nom :
les identifiants, l'historique et les statistiques sont conservés, et les derniers cumuls sont repris automatiquement.

---

## 📄 Licence

[MIT](LICENSE) © JVmaisGpeur

Un souci, une idée ? [Ouvrez une issue](https://github.com/JVmaisGpeur/ha-ev-charge-tracker/issues).
