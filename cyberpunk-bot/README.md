# Night City Alerts — bot Discord Cyberpunk TCG

Vérifie toutes les heures les tournois Cyberpunk TCG sur Melee.gg autour de Mulhouse
et poste les nouveaux sur Discord. Tourne gratuitement sur GitHub Actions : rien sur ton PC.

## Installation (10 minutes)

1. **Webhook Discord** : sur ton serveur, *Paramètres du salon → Intégrations → Webhooks →
   Nouveau webhook → Copier l'URL*. Ne la partage avec personne.

2. **Dépôt GitHub** : crée un compte sur github.com si besoin, puis *New repository*.
   Mets-le en **Public** (minutes Actions illimitées ; le webhook reste secret, voir étape 3).
   Clique *uploading an existing file* et glisse **tout le contenu** du dossier dézippé,
   y compris le dossier `.github` (s'il n'apparaît pas, active l'affichage des fichiers cachés
   dans l'explorateur Windows : *Affichage → Afficher → Éléments masqués*).

3. **Secret** : dans le dépôt, *Settings → Secrets and variables → Actions → New repository secret*.
   Nom : `DISCORD_WEBHOOK_URL`, valeur : l'URL du webhook.

4. **Premier test** : onglet *Actions* → *Alerte Cyberpunk TCG* → *Run workflow*.
   Au bout de 2-3 minutes, tu dois recevoir sur Discord un message
   « Bot activé : X tournoi(s) trouvé(s) ». Ensuite, il ne t'enverra que les **nouveaux**.

## Réglages (facultatifs)

Dans *Settings → Secrets and variables → Actions → onglet Variables* :

| Variable    | Rôle                                                        | Exemple                          |
|-------------|-------------------------------------------------------------|----------------------------------|
| `LATITUDE`  | Position simulée (défaut : Mulhouse)                        | `47.7508`                        |
| `LONGITUDE` |                                                             | `7.3359`                         |
| `KEYWORDS`  | Ne garder que les tournois dont la fiche contient ces mots  | `France,Mulhouse,Colmar,Basel`   |

## Si ça ne marche pas

- Ouvre le dernier run dans l'onglet *Actions*, télécharge l'artefact **debug** :
  `page.png` montre ce que le bot a vu, `events.json` ce qu'il a extrait.
- Pour renvoyer tous les tournois depuis zéro : remplace le contenu de `seen.json` par `{}`.
- GitHub met en pause les tâches planifiées d'un dépôt public sans activité depuis 60 jours.
  Tu reçois alors un mail : un clic sur *Enable workflow* suffit à le relancer.
