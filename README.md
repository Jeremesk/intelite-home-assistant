# Intelite pour Home Assistant

<!-- ha-marketplace:exclude-start -->
[![Ouvrir Intelite dans Home Assistant](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Jeremesk&repository=intelite-home-assistant&category=integration)

Le bouton ouvre le dépôt dans Marketplace ou HACS. Le dépôt doit être public sur GitHub pour que ces outils puissent le télécharger.
<!-- ha-marketplace:exclude-end -->

Intégration personnalisée Bluetooth pour la guirlande Intelite **DK-ZD-04(High)**. Elle permet de sélectionner huit effets depuis Home Assistant et de relire le mode indiqué par le contrôleur.

## Fonctionnement

- L’entité `select.intelite_mode` propose Combinaison, Vagues, Séquentiel, SloGo, Clignotement séquentiel, Fondu, Clignotement continu et Fixe couleurs auto.
- Après un accusé de réception GATT, le sélecteur affiche immédiatement la consigne avec l’attribut `assumed_state`. Une lecture est lancée après 2 secondes. Le résultat remplace la consigne, même s’il diffère.
- Une lecture a aussi lieu au démarrage et toutes les 60 secondes. En cas de lecture impossible ou de trame inconnue, l’état devient inconnu.
- Le mode affiché est déduit de la caractéristique Bluetooth. La guirlande ne fournit pas de mesure indépendante de l’effet visuel.
- Les actions `intelite.set_mode`, `intelite.set_waves` et `intelite.get_mode` sont disponibles. L’événement `intelite_available` signale le retour du contrôleur.
- Trois entités de diagnostic rendent les informations essentielles visibles : `binary_sensor.intelite_controleur_detecte`, `sensor.intelite_signal_bluetooth` (dBm) et `sensor.intelite_derniere_communication` (horodatage).
- Le service `intelite.diagnose` conserve les informations détaillées, dont la dernière opération GATT réussie et la dernière erreur. Ces informations sont conservées en mémoire jusqu’au redémarrage ou au rechargement de l’intégration.

## Installation et découverte automatique

1. Vérifier que l’intégration Bluetooth de Home Assistant dispose d’un adaptateur ou proxy capable de se connecter à la guirlande.
2. Copier le dossier `custom_components/intelite` dans le dossier `custom_components` de Home Assistant.
3. Redémarrer Home Assistant et alimenter la guirlande. Fermer Intelite sur le téléphone si elle occupe la connexion.
4. Dans **Paramètres → Appareils et services**, ouvrir la découverte **Intelite**, cliquer sur **Configurer** et confirmer. On peut aussi utiliser **Ajouter une intégration → Intelite** pour choisir un contrôleur détecté.
5. Rechercher **Mode guirlande Intelite** dans les entités et l’ajouter au tableau de bord. Les trois entités de diagnostic sont disponibles dans la même intégration.

L’intégration recherche le service Bluetooth annoncé `00001000-0000-1000-8000-00805f9b34fb` et vérifie le modèle `DK-ZD-04(High)` par une connexion Bluetooth. L’adresse est enregistrée lors de la configuration. Cette version gère un contrôleur par instance. La découverte dépend de la portée et des annonces du contrôleur.

### Migration et configuration YAML

La configuration YAML précédente reste prise en charge. Pour passer à l’interface, retirer le bloc `intelite:` de `configuration.yaml`, redémarrer Home Assistant, puis suivre les étapes ci-dessus. Conserver une sauvegarde avant la migration.

Une configuration manuelle reste possible avec une adresse fictive à remplacer par celle du contrôleur Bluetooth.

~~~yaml
intelite:
  address: "AA:BB:CC:DD:EE:FF"
~~~

Pour retrouver cette adresse, ouvrir **Paramètres → Appareils et services → Bluetooth → Configurer**, puis le **Moniteur d’annonces Bluetooth**. Comparer les annonces en coupant puis en remettant l’alimentation. Ne pas publier l’adresse réelle. Voir la [documentation Bluetooth de Home Assistant](https://www.home-assistant.io/connectivity/bluetooth/).

## Automatisation au rallumage

L’exemple `examples/automation.yaml` applique Vagues au rallumage d’une prise et au retour Bluetooth. Remplacer `switch.your_wemo` par l’entité de la prise. Le délai laisse le temps au contrôleur de démarrer.

## Protocole observé

Le contrôleur expose le service `00001000-0000-1000-8000-00805f9b34fb`. La caractéristique `1001` est lue et écrite avec réponse. Les trames observées font 20 octets et commencent par `54 50`.

Pour les sept effets animés, les octets aux indices 2, 3 et 4 vérifient `octet[2] XOR octet[3] = F9` et `octet[2] XOR octet[4] = 55`. Le XOR des octets 2 et 5 identifie le mode dans les captures étudiées.

| Code hexadécimal | Mode |
| --- | --- |
| 50 | SloGo |
| 51 | Clignotement séquentiel |
| 52 | Fondu |
| 53 | Clignotement continu |
| 55 | Combinaison |
| 56 | Vagues |
| 57 | Séquentiel |

Fixe couleurs auto utilise une signature distincte, vérifiée séparément dans `protocol.py`. Les indices commencent à zéro. Par exemple, Vagues a donné `6C XOR 3A = 56` depuis HA et `2A XOR 7C = 56` depuis l’iPhone. Fondu a donné `6C XOR 3E = 52` depuis l’iPhone.

Ces signatures sont déduites d’essais sur un contrôleur. Les couleurs peuvent modifier les autres octets. Le protocole n’est pas une spécification officielle et d’autres versions peuvent différer. Les trames d’écriture sont des captures utilisées lors des essais visuels.

## Tests

Les tests du décodeur ne nécessitent pas Home Assistant.

~~~sh
python3 -m unittest discover -s tests
~~~

Les essais sur matériel restent nécessaires pour valider le modèle et la portée Bluetooth. Fermer l’application Intelite sur le téléphone si elle occupe la connexion. Si un mode reste inconnu, vérifier l’alimentation, la portée et le modèle.

## Confidentialité

La configuration locale contient l’adresse Bluetooth. Elle ne doit pas être commitée avec vos fichiers Home Assistant, sauvegardes ou secrets.
