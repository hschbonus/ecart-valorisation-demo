# Diagnostic d'écart de valorisation

**Démonstration technique.** Les données d'exemple (valorisations, relevés, dossiers,
réponse du LLM enregistrée) sont fictives. La saisie manuelle accepte vos propres valeurs.

Le point de départ est un écart de valorisation signalé entre les vues Patrimoine et Investir de Finary. L’équipe support l’explique par des sources et des dates de mise à jour différentes. [Réponse du support, 5 août 2026](https://community.finary.com/t/patrimoine-investir-valorisations-differentes-entre-les-deux-ecrans/38805/2).

Application Flask qui explique l'écart entre deux valorisations d'un même compte (deux
sources, deux dates). Elle produit une fiche qui sépare :

- la part expliquée par des **mouvements** du relevé fourni (retrait, rachat...) ;
- la part expliquée par une **correction** du relevé, retrouvée par un appel LLM optionnel ;
- la part **inexpliquée**, avec la pièce à demander.

## Mise en route

Python 3.12 ou plus.

```bash
pip install -r requirements-dev.txt   # requirements.txt suffit pour lancer l'application
python run.py                         # http://127.0.0.1:5000
docker compose up --build             # ou avec Docker, même adresse
```

Sur la page d'accueil, choisir un dossier d'exemple ou remplir la saisie manuelle (deux
sources, deux dates, deux montants, relevé CSV facultatif). La saisie manuelle peut sélectionner l'un des relevés CSV fournis,
sans import de fichier. La fiche s'affiche et se
télécharge en HTML autonome. `/eval` rejoue les trois dossiers, `/health` renvoie
`{"status": "ok"}`.

## Principe

1. Écart = montant de la source B moins montant de la source A.
2. Des règles déterministes cherchent, parmi les lignes `mouvement` du relevé, le
   sous-ensemble dont la somme se rapproche le plus de l'écart (en centimes, même signe,
   jamais au-delà de l'écart).
3. S'il reste un résidu et qu'un relevé est fourni, un appel LLM peut citer des lignes du
   relevé. Le code contrôle chaque citation avant de la retenir.
4. Le reste est affiché comme inexpliqué, avec la pièce à demander.
5. Une somme de contrôle vérifie que les composantes redonnent l'écart à 0,01 € près.

Exemple (cas 2) : « Patrimoine » vaut 182 000,00 € au 2026-10-31 et « Investir »
164 000,00 € au 2026-11-15, soit un écart de -18 000,00 €. Les règles
retrouvent le retrait de -3 000,00 €. Il reste -15 000,00 €, que la réponse LLM enregistrée
rattache à la ligne 3 du relevé (régularisation de solde).

## Les trois cas

| Cas | Relevé | Écart | Résultat |
|---|---|---|---|
| 1. La règle seule suffit | `releve_mouvements.csv` | -8 500,00 € | Deux mouvements (-3 000,00 € et -5 500,00 €). Aucun appel LLM. |
| 2. Avec la pièce | `releve_apres.csv` | -18 000,00 € | Un mouvement (-3 000,00 €) et une correction citée, ligne 3 (-15 000,00 €). |
| 3. Sans la pièce | `releve_avant.csv` | -18 000,00 € | Un mouvement (-3 000,00 €). Le relevé s'arrête avant la correction : -15 000,00 € restent inexpliqués et la pièce à demander est indiquée. |

## Modes LLM

- `LLM_MODE=auto` (défaut) : API Anthropic si `ANTHROPIC_API_KEY` est définie, sinon fixture.
- `LLM_MODE=fixture` impose la fixture, `api` impose l'API (sans clé, aucun appel), `off`
  désactive le LLM. `EVAL_LLM_MODE` règle le mode de `/eval`.
- La **fixture** (`app/data/fixtures/reponse_llm.json`) est une réponse enregistrée, rejouée
  quand le résidu vaut -15 000,00 € (à 0,01 € près). Pour tout autre résidu, elle ne
  renvoie aucune citation. Ni réseau ni clé dans ce mode.
- Si l'appel à l'API échoue, l'application se replie sur la fixture et l'indique dans la fiche.
- Une clé de développement est utilisée par défaut. La variable SECRET_KEY permet de la remplacer.

## Vérification des citations : portée

Pour chaque citation (API ou fixture), le code vérifie que le numéro de ligne existe dans le
relevé, que la ligne n'a pas déjà servi de mouvement et que le montant cité correspond à
celui de la ligne (à 0,01 € près). Une citation qui échoue est écartée : c'est ce qui
produit le cas 3, la ligne 3 n'existant pas dans `releve_avant.csv`.

Cette vérification ne contrôle ni que la ligne explique réellement le résidu, ni sa nature,
ni que les citations retenues totalisent le résidu. La somme de contrôle ne le détecte pas
non plus : le résidu étant calculé par différence, elle contrôle surtout l'arithmétique.

## Coût, temps et rapprochement

- Le coût affiché est une **estimation** : tokens (ceux de la fixture ou ceux renvoyés par
  l'API) multipliés par un prix supposé de 3 USD (entrée) et 15 USD (sortie) par million de
  tokens, défini dans `app/llm.py`. Ce n'est pas un coût facturé.
- La durée du diagnostic affichée couvre le diagnostic complet, y compris l'appel réseau si
  l'API est activée. Elle est purement locale en mode fixture et varie selon la machine.
- Le sous-ensemble est cherché de façon exhaustive (2^n) jusqu'à 20 lignes de mouvement.
  Au-delà, un repli glouton déterministe prend les plus gros montants d'abord : il peut
  manquer la meilleure combinaison.
- Les fiches sont gardées en mémoire du processus : elles disparaissent au redémarrage et
  un lien expiré renvoie une 404. Le téléchargement HTML reste utilisable.

## Tests

```bash
python -m pytest -q          # règles, rapprochement, fixture, fiches, routes, évaluation
flake8 app tests run.py conftest.py
python -m app.eval_runner    # rejeu des 3 dossiers, résultat en JSON
```

L'évaluation compare, pour chaque dossier, l'attribution, le résidu et la pièce à demander
aux valeurs attendues écrites dans le JSON du dossier. Elle porte sur 3 dossiers fictifs :
elle vérifie la cohérence du moteur, pas sa performance sur des données réelles. La CI
lance flake8 et pytest, valide `docker compose config` et construit l'image.

## Limites

- Un seul relevé CSV par diagnostic, pas de rapprochement multi-comptes. Si les deux
  sources ont des dates différentes, la fiche le signale sans rien corriger.
- La fixture ne couvre qu'un résidu (-15 000,00 €). Sans clé API, tout autre résidu reste
  « inexpliqué » avec la pièce à demander.
- Le chemin API réel est écrit mais non testé automatiquement.
- Pas de circuit de validation : la fiche doit être relue par une personne.
- `run.py` lance le serveur de développement de Flask, pas un serveur de production.
