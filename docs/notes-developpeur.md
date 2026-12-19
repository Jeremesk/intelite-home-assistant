# Notes de développement

## Identification du mode

La lecture GATT de la caractéristique 1001 renvoie une trame de 20 octets. Les essais ont montré que certaines valeurs varient avec les couleurs. Une comparaison des octets bruts ne suffit donc pas à reconnaître un effet.

Pour les effets animés observés, le XOR de l’octet 2 avec les octets 3 et 4 donne respectivement F9 et 55. Le XOR des octets 2 et 5 donne le code du mode. Par exemple, les lectures Vagues depuis Home Assistant et depuis l’iPhone donnent toutes deux 56 malgré des couleurs différentes.

Fixe couleurs auto présente une signature différente. Le décodeur vérifie cette signature avant de renvoyer le mode. Les trames non reconnues produisent un état inconnu.

Les codes et trames proviennent d’essais sur un seul contrôleur. Les effets ont été vérifiés visuellement pendant les essais, avec une confirmation plus hésitante pour Séquentiel et sans confirmation visuelle définitive pour Combinaison. Il reste utile de les vérifier sur chaque variante matérielle.

## État et commandes

Une écriture GATT avec réponse confirme la réception de la trame. Le sélecteur affiche alors la consigne comme état supposé. Une lecture après deux secondes confirme ou corrige cet état. Une lecture périodique toutes les 60 secondes permet de détecter les changements externes.

L’intégration sérialise les connexions. Une lecture en échec renvoie un mode inconnu. Le mode décodé représente ce que rapporte le contrôleur, sans observation directe des LED.

## Dépannage

- Si le contrôleur est introuvable, vérifier son alimentation, son adresse et la portée Bluetooth. L’application mobile peut occuper la connexion.
- Si l’état reste inconnu, vérifier que la trame correspond à la signature documentée. Une autre version du contrôleur peut utiliser un protocole différent.
- Si la prise coupe l’alimentation, attendre le retour Bluetooth avant d’envoyer un effet. L’exemple d’automatisation illustre cette séquence.
- La configuration Wemo dépend du réseau local. Si la découverte échoue, consulter la documentation officielle de l’intégration Wemo pour les adresses statiques et réserver les adresses dans le routeur si nécessaire.
