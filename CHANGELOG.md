# Changelog

## 1.6.0
- **Fenêtre « Détails batterie »** sur la carte : tension de chaque cellule, plus basse, plus haute et écart, température de chaque module. Le dernier relevé reste affiché quand la voiture dort. / “Battery details” window on the card: voltage of each cell, lowest, highest and gap, temperature of each module. The last reading stays displayed while the car sleeps.
- Deux réglages facultatifs dans **Voiture connectée** : tensions des cellules et températures des modules. Sans eux, le bouton n'apparaît pas et rien ne change. / Two optional settings under Connected car; without them the button stays hidden and nothing changes.
- Rien d'autre à installer : la fenêtre fait partie de la carte. / Nothing else to install: the window is part of the card.
- Ménage : quand un capteur de cellule ou de module est retiré des réglages, son dernier relevé est effacé. / Cleanup: when a cell or module sensor is removed from the settings, its last reading is deleted.

## 1.5.1
- **Heures creuses lues dans Tarifs électricité**, si cette intégration est installée : le bouton « Heures creuses » apparaît sans réglage et suit votre contrat (plusieurs plages, week-end, jours fériés, changement d'offre). Les réglages avancés servent seulement sans elle. Le « i » de la carte dit d'où viennent les heures. / Off-peak hours read from the Tarifs électricité integration when installed; the advanced settings are only used without it.
- Attribut `offpeak_source` (`tariff`, `settings` ou vide) à côté de `next_offpeak`. / New `offpeak_source` attribute.

## 1.5.0
- **Heure de début facultative** dans la fenêtre « Démarrer la charge » : maintenant, heures creuses, +1 h, +2 h ou heure précise, avec son bouton « i ». La prise reste coupée jusque-là, puis la charge démarre avec le niveau et l'heure de fin choisis. / Optional start time in the start window: the plug stays off until then, then charging starts with the chosen level and end time.
- **Charge programmée sur la carte**, avec « Modifier » et « Annuler la programmation ». / Scheduled charge shown on the card, with Edit and Cancel.
- Programmation **gardée après un redémarrage** ; départ manqué rattrapé au retour, sauf si l'heure de fin est passée. Prise allumée à la main pendant l'attente : la charge démarre avec les mêmes limites. / Survives restarts; missed start caught up unless the end time has passed.
- **Heures creuses** facultatives dans les réglages avancés (début, fin, tout le week-end), pour le raccourci de la carte. / Optional off-peak hours for the card shortcut.
- Action `start_charge` : champ `start_time` ; nouvelle action `cancel_scheduled_start` ; capteur `depart_programme` ; évènement `ev_charge_tracker_scheduled_start`. / New field, action, sensor and event for energy managers.
- Avec une heure de début, l'heure de fin est la première occurrence **après le début**. / With a start time, the end time is the first occurrence after the start.
- **README en anglais**. / English README.

## 1.4.0
- **Voiture connectée** (facultatif) : niveau, SOH, tension, courant, puissance, températures, écart entre modules, autonomie et compteur sur la carte ; dernier relevé gardé quand la voiture dort. / Connected car (optional): battery readings on the card, last reading kept while the car sleeps.
- **Niveau de charge voulu** : la prise est coupée au niveau choisi, en plus de l'heure de fin ; niveau estimé si la voiture se tait pendant la charge. / Wanted charge level, estimated if the car goes silent.
- **Charges partielles** comptées, charge à 100 % conseillée selon des seuils réglables. / Partial charges counted, 100% charge advised with adjustable thresholds.
- **Niveau de départ et d'arrivée**, **rendement du chargeur**, énergie et durée restantes. / Start and end levels, charger efficiency, remaining energy and time.
- **Branchement** : `binary_sensor…_branchee`, actions `set_plugged` et `start_charge`, évènement `not_charging`. / Plugged-in state, actions and event.
- **Notifications** intégrées, au choix : Home Assistant, téléphone, SMS… / Built-in notifications: Home Assistant, phone, SMS…
- Boutons « i » sur la carte, réglages non indispensables repliés. / "i" buttons, collapsed settings.
- Correctif : une heure de fin programmée prise coupée n'est plus effacée par un simple changement d'attribut de la prise. / Fix: a stop time set while the plug is off survives attribute updates.
