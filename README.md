# Intelite pour Home Assistant

<!-- ha-marketplace:exclude-start -->
[![Ouvrir Intelite dans Home Assistant](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Jeremesk&repository=intelite-home-assistant&category=integration)

Ce bouton ouvre ce dépôt dans le Marketplace de Home Assistant ou dans HACS. Le dépôt doit être public sur GitHub.
<!-- ha-marketplace:exclude-end -->

Intégration Bluetooth personnalisée pour le contrôleur de guirlande Intelite **DK-ZD-04(High)**. Elle fournit un sélecteur d’effets, relit le mode signalé par le contrôleur et expose des diagnostics Bluetooth.

## Fonctionnalités

- L’entité `select.intelite_mode` propose huit effets : Combinaison, Vagues, Séquentiel, SloGo, Clignotement séquentiel, Fondu, Clignotement continu et Couleurs fixes automatiques.
- Après une écriture GATT réussie, le sélecteur affiche immédiatement la consigne acceptée avec l’attribut `assumed_state`. Une relecture est effectuée après 2 secondes; la valeur signalée par le contrôleur remplace la consigne, même si elle est différente.
- Le mode courant est également relu au démarrage et toutes les 60 secondes. Si la lecture échoue ou si la trame reçue est inconnue, l’état devient inconnu.
- Le mode affiché est décodé à partir de la caractéristique Bluetooth. Le contrôleur ne confirme pas indépendamment l’effet visuel.
- Actions disponibles : `intelite.set_mode`, `intelite.set_waves` et `intelite.get_mode`. L’événement `intelite_available` signale le retour du contrôleur.
- Trois entités de diagnostic décrivent l’état du contrôleur : `binary_sensor.intelite_controller_detected` (un échange GATT a réussi au cours des deux dernières minutes; la connexion est vérifiée toutes les 30 secondes), `sensor.intelite_bluetooth_signal` (dBm) et `sensor.intelite_last_communication` (horodatage).
- Le service `intelite.diagnose` fournit des informations détaillées, dont la dernière opération GATT réussie et l’erreur la plus récente. L’historique de diagnostic reste en mémoire jusqu’au redémarrage de Home Assistant ou au rechargement de l’intégration.

Les installations existantes conservent leurs identifiants d’entité enregistrés. Les noms affichés dans Home Assistant sont traduits selon la langue choisie.

## Installation et découverte automatique

1. Vérifiez que Bluetooth dans Home Assistant dispose d’un adaptateur ou d’un proxy capable de joindre la guirlande.
2. Installez l’intégration avec HACS, ou copiez `custom_components/intelite` dans le dossier `custom_components` de Home Assistant.
3. Redémarrez Home Assistant et allumez la guirlande. Fermez l’application mobile Intelite si elle occupe la connexion Bluetooth.
4. Ouvrez **Paramètres → Appareils et services**, puis la notification de découverte **Intelite**. Choisissez **Configurer** et confirmez. Vous pouvez aussi utiliser **Ajouter une intégration → Intelite** pour sélectionner un contrôleur découvert.
5. Ajoutez l’entité **Mode d’effet** à votre tableau de bord. Les trois entités de diagnostic sont disponibles sur le même appareil d’intégration.

L’intégration recherche le service Bluetooth annoncé `00001000-0000-1000-8000-00805f9b34fb` et vérifie le modèle `DK-ZD-04(High)` au moyen d’une connexion Bluetooth. L’adresse du contrôleur est enregistrée pendant la configuration. Une seule guirlande par instance de l’intégration est prise en charge. La découverte dépend de la portée Bluetooth et des annonces du contrôleur.

### Configuration YAML et migration

La configuration YAML existante reste prise en charge. Pour migrer vers l’interface, retirez le bloc `intelite:` de `configuration.yaml`, redémarrez Home Assistant, puis suivez les étapes ci-dessus. Faites une sauvegarde avant la migration.

La configuration manuelle est également possible :

~~~yaml
intelite:
  address: "AA:BB:CC:DD:EE:FF"
~~~

Remplacez l’adresse d’exemple par l’adresse Bluetooth du contrôleur. Pour la trouver, ouvrez **Paramètres → Appareils et services → Bluetooth → Configurer**, puis utilisez le **Moniteur des annonces Bluetooth**. Comparez les annonces en éteignant puis en rallumant le contrôleur. Ne publiez pas son adresse réelle. Consultez la [documentation Bluetooth de Home Assistant](https://www.home-assistant.io/connectivity/bluetooth/).

## Automatisation au rallumage

L’exemple dans `examples/automation.yaml` applique l’effet Vagues lorsqu’une prise connectée s’allume et lorsque le contrôleur redevient disponible en Bluetooth. Remplacez `switch.your_wemo` par l’identifiant de votre prise. Le délai laisse le temps au contrôleur de démarrer.

## Protocole observé

Le contrôleur annonce le service `00001000-0000-1000-8000-00805f9b34fb`. La caractéristique `1001` est lue et écrite avec réponse. Les trames observées font 20 octets et commencent par `54 50`.

Pour les sept effets animés, les octets aux indices 2, 3 et 4 vérifient `byte[2] XOR byte[3] = F9` et `byte[2] XOR byte[4] = 55`. Le XOR des octets 2 et 5 identifie le mode dans les captures étudiées.

| Code hexadécimal | Effet |
| --- | --- |
| 50 | SloGo |
| 51 | Clignotement séquentiel |
| 52 | Fondu |
| 53 | Clignotement continu |
| 55 | Combinaison |
| 56 | Vagues |
| 57 | Séquentiel |

Le mode Couleurs fixes automatiques utilise une signature distincte, validée séparément dans `protocol.py`. Les indices commencent à zéro. Par exemple, Vagues a produit `6C XOR 3A = 56` depuis Home Assistant et `2A XOR 7C = 56` depuis l’iPhone. Fondu a produit `6C XOR 3E = 52` depuis l’iPhone.

Ces signatures ont été déduites de tests effectués sur un seul contrôleur. Les couleurs peuvent modifier d’autres octets. Il ne s’agit pas d’une spécification officielle du protocole, et d’autres versions matérielles peuvent différer. Les trames d’écriture sont des captures réalisées pendant les essais visuels.

## Tests

Les tests du décodeur ne nécessitent pas Home Assistant.

~~~sh
python3 -m unittest discover -s tests
~~~

Des essais sur le matériel restent nécessaires pour valider le modèle du contrôleur et la portée Bluetooth. Fermez l’application mobile Intelite si elle occupe la connexion. Si le mode reste inconnu, vérifiez l’alimentation, la portée Bluetooth et le modèle du contrôleur.

## Confidentialité

La configuration locale contient l’adresse Bluetooth. Ne la publiez pas dans le dépôt de configuration Home Assistant, dans des sauvegardes ni dans des secrets.
