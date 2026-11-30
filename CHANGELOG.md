# Changelog

## 1.4.0
- **Voiture connectée** (facultatif) : niveau, SOH, tension, courant, puissance, températures, écart entre modules, autonomie et compteur sur la carte ; dernier relevé gardé quand la voiture dort. / Connected car (optional): battery readings on the card, last reading kept while the car sleeps.
- **Niveau de charge voulu** : la prise est coupée au niveau choisi, en plus de l'heure de fin ; niveau estimé si la voiture se tait pendant la charge. / Wanted charge level, estimated if the car goes silent.
- **Charges partielles** comptées, charge à 100 % conseillée selon des seuils réglables. / Partial charges counted, 100% charge advised with adjustable thresholds.
- **Niveau de départ et d'arrivée**, **rendement du chargeur**, énergie et durée restantes. / Start and end levels, charger efficiency, remaining energy and time.
- **Branchement** : `binary_sensor…_branchee`, actions `set_plugged` et `start_charge`, évènement `not_charging`. / Plugged-in state, actions and event.
- **Notifications** intégrées, au choix : Home Assistant, téléphone, SMS… / Built-in notifications: Home Assistant, phone, SMS…
- Boutons « i » sur la carte, réglages non indispensables repliés. / "i" buttons, collapsed settings.
- Correctif : une heure de fin programmée prise coupée n'est plus effacée par un simple changement d'attribut de la prise. / Fix: a stop time set while the plug is off survives attribute updates.
