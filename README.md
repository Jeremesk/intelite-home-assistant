# Intelite pour Home Assistant

Intégration personnalisée Bluetooth pour la guirlande Intelite **DK-ZD-04(High)**. Elle permet de sélectionner huit effets depuis Home Assistant et de relire le mode indiqué par le contrôleur.

## Fonctionnement

- L’entité `select.intelite_mode` propose Combinaison, Vagues, Séquentiel, SloGo, Clignotement séquentiel, Fondu, Clignotement continu et Fixe couleurs auto.
- Après un accusé de réception GATT, le sélecteur affiche immédiatement la consigne avec l’attribut `assumed_state`. Une lecture est lancée après 2 secondes. Le résultat remplace la consigne, même s’il diffère.
- Une lecture a aussi lieu au démarrage et toutes les 60 secondes. En cas de lecture impossible ou de trame inconnue, l’état devient inconnu.
- Le mode affiché est déduit de la caractéristique Bluetooth. La guirlande ne fournit pas de mesure indépendante de l’effet visuel.
- Les actions `intelite.set_mode`, `intelite.set_waves` et `intelite.get_mode` sont disponibles. L’événement `intelite_available` signale le retour du contrôleur.

## Trouver l’adresse Bluetooth

1. Alimenter la guirlande et fermer l’application Intelite sur le téléphone.
2. Dans Home Assistant, ouvrir **Paramètres → Appareils et services → Bluetooth**, puis **Configurer** sur un adaptateur ou proxy. Ouvrir le **Moniteur d’annonces Bluetooth**. Selon la version, le chemin direct sur votre instance est `/config/bluetooth/advertisement-monitor`.
3. Repérer le contrôleur, qui peut apparaître sous le nom `Light`. Couper puis remettre son alimentation et comparer les annonces récentes et leur signal pour identifier la bonne entrée. Le service observé sur notre modèle est `00001000-0000-1000-8000-00805f9b34fb`.
4. Copier son adresse Bluetooth dans `intelite.address` dans la configuration ci-dessous. Utiliser l’adresse du contrôleur, pas celle de la prise connectée.

Un adaptateur ou proxy Bluetooth doit être à portée. Si aucune annonce n’apparaît, vérifier l’intégration Bluetooth et rapprocher le récepteur. Certains appareils utilisent des adresses changeantes, ce qui peut limiter cette intégration à adresse fixe. Voir aussi la [documentation Bluetooth de Home Assistant](https://www.home-assistant.io/connectivity/bluetooth/).

## Installation manuelle

1. Vérifier que l’intégration Bluetooth de Home Assistant dispose d’un adaptateur ou proxy capable de se connecter à la guirlande.
2. Copier le dossier `custom_components/intelite` dans le dossier `custom_components` de Home Assistant.
3. Ajouter la configuration ci-dessous dans `configuration.yaml`, en remplaçant l’adresse d’exemple par l’adresse Bluetooth du contrôleur vue par Home Assistant.
4. Vérifier la configuration, puis redémarrer Home Assistant.
5. Rechercher **Mode guirlande Intelite** dans les entités et l’ajouter au tableau de bord.

~~~yaml
intelite:
  address: "AA:BB:CC:DD:EE:FF"
~~~

L’adresse d’exemple est fictive. Ne pas publier l’adresse réelle. Cette version gère un contrôleur par instance.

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
