# Changelog

## 1.10.0
- **Capacité mesurée** de la batterie, en kWh, avec sa part du neuf si vous avez indiqué la capacité dans les réglages avancés. Elle compare l'énergie entrée dans la batterie au niveau gagné, pendant une charge partie de 40 % ou moins et allée jusqu'à 100 %, même en plusieurs fois. C'est une estimation, indépendante de la santé annoncée par la voiture ; la carte dit pourquoi une charge n'a pas servi. Il faut le niveau et la puissance (ou la tension et le courant) de la voiture. / Measured battery capacity in kWh, and its share of new if the capacity is set. It compares the energy that entered the battery with the level gained, during a charge from 40% or less up to 100%, even in several steps. An estimate, independent of the health reported by the car; the card says why a charge was not used.
- **« Santé annoncée par la voiture »** remplace « Santé (SOH) » : cette valeur vient de la voiture, son calcul dépend du constructeur. / “Health reported by the car” replaces “Health (SOH)”.
- **Recharge de la 12 V** : une nouvelle case dans **Voiture connectée** dit que la 12 V est relevée pendant sa recharge ; la carte l'écrit alors clairement. / New checkbox: the 12 V battery is read while being recharged, and the card says so.
- **Fenêtre « Détails batterie »** : une touche Retour bleue en bas remplace la croix. / A blue Back button at the bottom replaces the cross.
- **Lecture plus stable** : seul ce qui change est redessiné, la page ne bouge plus quand une mesure arrive. / Only what changed is redrawn, the page no longer moves when a reading arrives.
- Ménage : si la puissance de la voiture est retirée des réglages, le capteur « Capacité mesurée » et ses mesures sont supprimés ; à la suppression de l'intégration, tout est effacé. / Cleanup: when the car's power is removed from the settings, the “Measured capacity” sensor and its measurements are deleted; removing the integration deletes everything.

## 1.9.0
- **Batterie 12 V** : la carte affiche la dernière tension relevée et sa date. Un nouveau réglage facultatif dans **Voiture connectée**, avec un ou plusieurs capteurs ; le relevé le plus récent est montré. La date reste celle du relevé, même si la voiture ou son boîtier renvoie la même valeur en se reconnectant. Sans ce réglage, rien ne change. / 12 V battery: the card shows the latest voltage and its date. New optional setting under Connected car, with one or more sensors; the date stays that of the reading, even when the car reconnects and sends the same value again.
- **Nouvelle icône** de l'intégration : une petite voiture électrique bleue sur fond vert, lisible en thème clair et sombre (d'après une image générée par IA). / New integration icon, readable in light and dark themes (based on an AI-generated picture).
- Ménage : si le réglage de la batterie 12 V est retiré, son dernier relevé est effacé. / Cleanup: when the 12 V battery setting is removed, its last reading is deleted.

## 1.8.0
- **Puissance « Manuelle » ou « Gérée par SEE »** : avec [SEE](https://github.com/JVmaisGpeur/ha-chef-orchestre-energie) 1.8.0 ou plus récent, la carte propose de charger avec le **surplus solaire seulement**, ou avec le **solaire et les batteries** de la maison. Elle montre la demande en cours (attente du soleil, puissance, aide des batteries), à modifier ou annuler sur place. Le choix vaut pour une charge. Sans SEE, rien ne change. / “Manual” or “Managed by SEE” power: with SEE 1.8.0 or later, the card can charge from the solar surplus only, or from solar and the home batteries, and shows the running request. The choice applies to one charge. Without SEE nothing changes.
- **Niveau d'arrêt hors de chez vous** : si votre voiture (ou son boîtier) garde un niveau d'arrêt, la carte l'affiche, permet de le changer et montre si l'arrêt automatique est actif. Les choix faits à la maison ne le modifient jamais. Deux réglages facultatifs dans **Voiture connectée**. / Stop level away from home: if the car or its board keeps one, the card shows it, lets you change it and shows whether the automatic stop is active. Two optional settings under Connected car.
- Ménage : rien à nettoyer ; un réglage retiré disparaît de la carte. / Cleanup: nothing to clean; a removed setting disappears from the card.

## 1.7.0
- **Arrêt en douceur** : si votre voiture sait arrêter sa charge, choisissez son bouton dans **Voiture connectée**. La voiture s'arrête d'abord, la prise n'est coupée qu'une fois la fin de charge confirmée. Si elle n'obéit pas, la prise est coupée au bout de 30 secondes. Vaut pour le niveau voulu, l'heure de fin, le bouton de la carte et une charge programmée. / Soft stop: if the car can stop its own charge, pick its button under Connected car. The car stops first and the plug is only turned off once the end is confirmed, or after 30 seconds if the car does not obey.
- **Puissance de charge** : si votre voiture sait la régler, la carte propose plusieurs puissances, **comptées à la prise**. L'écart entre le réglage de la voiture et la prise est appris pendant les charges. Le choix vaut pour une charge, puis le réglage de la voiture revient comme avant. / Charging power: if the car can set it, the card offers power levels counted at the plug. The gap between the car's setting and the plug is learned while charging; the choice applies to one charge, then the car's setting is restored.
- Nouvelles actions `stop_charge` et `set_charge_power`, champ `power` de `start_charge`, attributs `stopping`, `last_stop`, `charge_powers`, `power_limit` et `power_followed` du capteur « En charge ». / New actions, field and attributes.
- **Changement** : si un niveau était voulu et que la charge se termine d'elle-même avant, la prise est maintenant coupée. Après une charge complète, elle reste allumée. / Change: when a level was wanted and charging ends by itself earlier, the plug is now turned off. After a full charge it stays on.
- Sans ces deux réglages, la prise est coupée directement, comme avant. / Without these two settings the plug is turned off directly, as before.
- Ménage : l'écart appris est effacé si la limite de puissance est retirée des réglages ; à la suppression de l'intégration, le réglage de la voiture est remis comme avant et toutes les données sont effacées. / Cleanup: the learned gap is deleted when the power limit is removed from the settings; when the integration is removed, the car's setting is restored and all data deleted.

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
