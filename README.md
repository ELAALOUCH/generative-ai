# README — Choix des techniques de raisonnement

## Pourquoi Tree of Thoughts + ReAct

J'ai choisi de combiner ces deux techniques parce qu'elles couvrent deux besoins différents que ni l'une ni l'autre ne peut couvrir seule.

**Tree of Thoughts** sert à comprendre le problème avant d'agir. Avant d'écrire une seule ligne de code, l'agent explore plusieurs pistes de résolution, les évalue indépendamment, et élimine les mauvaises. Sans cette étape, le LLM partirait sur la première idée qui lui vient.

**ReAct** sert à exécuter. Une fois la stratégie choisie par ToT, l'agent génère le code, lance les tests réels, lit les vrais résultats, et corrige les erreurs en boucle. La clé ici est que l'observation est réelle, c'est le vrai stdout/stderr qui est injecté dans la pensée suivante, pas une simulation.

---

## Architecture

Le pipeline se déroule en deux stages.

### Stage 1 - Tree of Thoughts

L'exploration se fait sur 4 niveaux successifs. À chaque niveau, 3 candidats sont générés, chacun est scoré par un appel LLM séparé, et les moins bons sont élagués avant de passer au niveau suivant.

```
Niveau 1 - Type de problème
    3 hypothèses générées → scorées → la meilleure gardée

Niveau 2 - Choix de l'algorithme
    3 algorithmes générés → scorés → sous-optimal éliminé (score ≤ 0.45)

Niveau 3 - Structures de données
    3 combinaisons → scorées → celle qui préserve la complexité cible

Niveau 4 - Cas limites
    Liste exhaustive des cas qui peuvent faire échouer le code
```

Le résultat est un plan structuré transmis à ReAct comme contrainte.

Si ReAct échoue sur tous ses essais, le pipeline **revient au niveau 2** avec le contexte des erreurs injecté — forçant l'exploration d'un algorithme différent. C'est le backtracking.

### Stage 2 — ReAct

La boucle suit le schéma Pensée → Action → Observation, avec retour possible vers la pensée.

```
Thought  - planifie en utilisant le plan ToT comme contrainte dure
Act      - génère le code et les tests unitaires
Observe  - exécute les tests et lit le vrai stdout/stderr
    │
    ├── tests passent → terminé
    └── tests échouent → la prochaine Thought reçoit les vraies erreurs
              └── après 3 échecs → retour au Stage 1 (backtracking)
```
