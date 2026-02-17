# Guide Utilisateur — Gestion Budgétaire Avancée

## Table des matières

1. [Introduction](#introduction)
2. [Prérequis et Configuration](#prérequis-et-configuration)
3. [Workflow complet](#workflow-complet)
4. [Étape 1 : Configuration initiale](#étape-1--configuration-initiale)
5. [Étape 2 : Création d'un budget](#étape-2--création-dun-budget)
6. [Étape 3 : Révision des lignes budgétaires](#étape-3--révision-des-lignes-budgétaires)
7. [Étape 4 : Analyses budgétaires](#étape-4--analyses-budgétaires)
8. [Étape 5 : Configuration des notifications](#étape-5--configuration-des-notifications)
9. [FAQ et résolution de problèmes](#faq-et-résolution-de-problèmes)

---

## Introduction

Le module **Gestion Budgétaire Avancée** vous permet de :
- ✅ Créer et gérer des budgets annuels
- ✅ Suivre la consommation budgétaire en temps réel
- ✅ Réviser les montants planifiés avec traçabilité
- ✅ Analyser vos budgets sous différents angles
- ✅ Comparer les performances année après année
- ✅ Prévoir et simuler la fin d'année
- ✅ Recevoir des alertes automatiques par email

Ce guide vous accompagne **pas à pas** dans l'utilisation du module, du paramétrage initial jusqu'aux analyses avancées.

### Règles de gestion fondamentales

Le module applique des règles de gestion strictes pour garantir la cohérence des données :

| # | Règle | Description |
|---|-------|-------------|
| **R1** | **1 budget par année** | Un seul budget est autorisé par année civile |
| **R2** | **Période budget : 01/01 au 31/12** | Chaque budget couvre obligatoirement l'année civile complète |
| **R3** | **1 ligne de budget par poste budgétaire** | Une seule ligne de budget par poste budgétaire dans un budget |
| **R4** | **Période ligne budget = période année** | Les dates des lignes sont automatiquement 01/01 au 31/12 |
| **R5** | **1 paramétrage de notification par budget** | Un seul paramétrage de notification est autorisé par budget |

**Ces règles sont appliquées automatiquement par le système et ne peuvent pas être contournées.**

---

## Prérequis et Configuration

### Accès au module et Droits

**Menu principal :** `Gestion Budgétaire`

**Groupes de sécurité :**

Le module définit trois niveaux de droits d'accès :

| Groupe | Droits | Description |
|--------|--------|-------------|
| **👤 Utilisateur Budget** | Lecture seule | Peut consulter les budgets, tableaux de bord et analyses mais ne peut ni créer ni modifier |
| **👔 Manager Budget** | Lecture + Écriture + Création | Peut créer et modifier des budgets, faire des révisions, configurer les notifications et exporter des données. Ne peut pas supprimer les budgets principaux |
| **⚙️ Administrateur Budget** | Tous les droits | A tous les droits : création, modification, suppression et configuration complète du module |

**Attribution des droits :**
- Navigation : `Paramètres → Utilisateurs → Utilisateurs`
- Sélectionner un utilisateur
- Onglet "Droits d'accès"
- Section "Gestion Budgétaire" : cocher le niveau souhaité

```
📁 Gestion Budgétaire
├── 📊 Analyse des Budgets
│   ├── Tableau de bord
│   ├── Analyse Détaillée
│   ├── Comparaison
│   └── Prévision
│       ├── Estimation
│       └── Scénario
├── 📝 Gestion des Budgets
│   ├── Budgets
│   ├── Lignes de Budget
│   └── Révisions de budget
└── ⚙️ Configuration
    ├── Comptes Analytiques
    ├── Postes Budgétaires
    └── Notifications
        ├── Paramètres
        └── Journal
```

### Prérequis techniques

Pour utiliser pleinement le module, vous devez avoir :
- **Groupe "Gestion Budgétaire"** : au minimum "Utilisateur" pour consulter, "Manager" pour créer/modifier, "Administrateur" pour tous les droits
- **Module xlsxwriter installé** sur le serveur (pour les exports Excel)

---

## Workflow complet

Voici le **flux de travail recommandé** pour utiliser le module :

```
┌─────────────────────────────────────────────────────────────────┐
│                   CONFIGURATION INITIALE                        │
│  ► Étape 1.1 : Créer les comptes analytiques                   │
│  ► Étape 1.2 : Définir les postes budgétaires                  │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│                   CRÉATION DU BUDGET                            │
│  ► Étape 2.1 : Créer le budget annuel                          │
│  ► Étape 2.2 : Ajouter les lignes de budget                    │
│  ► Étape 2.3 : Confirmer/Valider le budget                     │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│                   SUIVI ET RÉVISION (optionnel)                 │
│  ► Étape 3.1 : Réviser les montants planifiés                  │
│  ► Étape 3.2 : Consulter l'historique des révisions            │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│                   ANALYSES BUDGÉTAIRES                          │
│  ► Étape 4.1 : Tableau de bord annuel                          │
│  ► Étape 4.2 : Analyse détaillée (Analytique × Comptable)      │
│  ► Étape 4.3 : Comparaison inter-annuelle                      │
│  ► Étape 4.4 : Prévisions et scénarios                         │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│                   NOTIFICATIONS (optionnel)                     │
│  ► Étape 5.1 : Configurer les seuils d'alerte                  │
│  ► Étape 5.2 : Définir les destinataires                       │
│  ► Étape 5.3 : Tester l'envoi manuel                           │
└─────────────────────────────────────────────────────────────────┘
```

---

## Étape 1 : Configuration initiale

Avant de créer votre premier budget, vous devez **configurer les éléments de base**.

### 1.1 Créer les comptes analytiques

**Navigation :** `Gestion Budgétaire → Configuration → Comptes Analytiques`

Les comptes analytiques permettent d'imputer les dépenses à des projets, services ou centres de coûts.

**📋 Étapes :**

1. Cliquez sur **"Créer"**
2. Remplissez le formulaire :

| Champ | Description | Exemple |
|-------|-------------|---------|
| **Nom** *(obligatoire)* | Libellé du compte analytique | `Service Informatique` |
| **Code** *(optionnel)* | Code court unique | `IT-2025` |
| **Type** | Compte vue ou Normal | `Normal` |
| **Société** | Société propriétaire | `Ma Société` |
| **Parent** *(optionnel)* | Compte analytique parent (hiérarchie) | `Direction Technique` |

3. Cliquez sur **"Enregistrer"**

**💡 Conseil :** Créez une structure hiérarchique pour faciliter les analyses :
```
Direction Générale
├── Direction Technique
│   ├── Service Informatique
│   └── Service R&D
└── Direction Commerciale
    ├── Équipe Ventes
    └── Marketing
```

**✅ Résultat :** Vous avez maintenant des comptes analytiques utilisables pour imputer vos dépenses.

---

### 1.2 Définir les postes budgétaires

**Navigation :** `Gestion Budgétaire → Configuration → Postes Budgétaires`

Les postes budgétaires regroupent des comptes comptables par catégorie (Salaires, Fournitures, Déplacements, etc.).

**📋 Étapes :**

1. Cliquez sur **"Créer"**
2. Remplissez le formulaire :

| Champ | Description | Exemple |
|-------|-------------|---------|
| **Nom** *(obligatoire)* | Libellé du poste | `Salaires et Charges` |
| **Code** *(optionnel)* | Code court unique | `SAL` |
| **Société** | Société propriétaire | `Ma Société` |
| **Comptes** *(obligatoire)* | Comptes comptables rattachés | `641*, 645*` (classes de charges) |

3. **Ajoutez les comptes comptables** :
   - Cliquez sur **"Ajouter un élément"**
   - Sélectionnez les comptes (exemple : `641000 - Salaires`, `645000 - Charges sociales`)
   - Répétez pour tous les comptes concernés

4. Cliquez sur **"Enregistrer"**

**💡 Conseil :** Structurez vos postes par grande catégorie :
- `SAL` - Salaires et Charges
- `FRN` - Fournitures de bureau
- `DEP` - Déplacements et missions
- `LOC` - Locations et charges locatives
- `SRV` - Services externes

**✅ Résultat :** Vos postes budgétaires sont prêts à être utilisés dans les lignes de budget.

---

## Étape 2 : Création d'un budget

### 2.1 Créer le budget annuel

**Navigation :** `Gestion Budgétaire → Gestion des Budgets → Budgets`

**📋 Étapes :**

1. Cliquez sur **"Créer"**
2. Remplissez le formulaire :

| Champ | Description | Exemple |
|-------|-------------|---------|
| **Nom** *(obligatoire)* | Libellé du budget | `Budget 2025` |
| **Date de début** *(obligatoire)* | **DOIT être le 1er janvier** | `01/01/2025` |
| **Date de fin** *(obligatoire)* | **DOIT être le 31 décembre** | `31/12/2025` |
| **Responsable** | Gestionnaire du budget | `Jean Dupont` |
| **Société** | Société concernée | `Ma Société` |

3. Cliquez sur **"Enregistrer"**

**⚠️ RÈGLES DE GESTION STRICTES :** 

Le système applique automatiquement les contraintes suivantes conformément aux **règles de gestion fondamentales R1 et R2** :

| Règle | Description | Message d'erreur si non respecté |
|-------|-------------|----------------------------------|
| **R1 : 1 budget = 1 année** | Un seul budget autorisé par année civile | ❌ "Un budget existe déjà pour l'année 2025" |
| **R2 : Date début = 1er janvier** | La date de début doit obligatoirement être le 1er janvier | ❌ "La date de début du budget doit être le 1er janvier" |
| **R2 : Date fin = 31 décembre** | La date de fin doit obligatoirement être le 31 décembre | ❌ "La date de fin du budget doit être le 31 décembre" |
| **R2 : Même année** | Les deux dates doivent être de la même année | ❌ "Le budget doit couvrir une seule année" |

**💡 Pourquoi ces règles ?**
- ✅ Garantit la cohérence des analyses inter-annuelles
- ✅ Simplifie les comparaisons année N vs année N-1
- ✅ Évite les chevauchements de périodes budgétaires
- ✅ Facilite les prévisions de fin d'année
- ✅ Assure l'unicité et la clarté du pilotage budgétaire

**✅ Résultat :** Votre budget annuel est créé avec le statut **"Brouillon"**.

---

### 2.2 Ajouter les lignes de budget

**Dans le formulaire du budget**, onglet **"Lignes de budget"** :

**📋 Étapes :**

1. Cliquez sur **"Ajouter un élément"**
2. Remplissez la ligne :

| Champ | Description | Exemple |
|-------|-------------|---------|
| **Poste Budgétaire** *(obligatoire)* | Catégorie de dépenses | `Salaires et Charges` |
| **Compte Analytique** *(optionnel)* | Imputation analytique | `Service Informatique` |
| **Date de début** | Auto-remplie depuis le budget (01/01) | `01/01/2025` |
| **Date de fin** | Auto-remplie depuis le budget (31/12) | `31/12/2025` |
| **Montant Planifié** *(obligatoire)* | Budget alloué (doit être ≥ 0) | `120 000,00 €` |

3. **Répétez** pour chaque poste budgétaire
4. Cliquez sur **"Enregistrer"**

**⚠️ RÈGLES DE GESTION POUR LES LIGNES :**

Les lignes de budget respectent les **règles de gestion fondamentales R3 et R4** :

| Règle | Description | Message d'erreur si non respecté |
|-------|-------------|----------------------------------|
| **R3 : 1 ligne = 1 poste** | Une seule ligne par poste budgétaire dans un budget | ❌ "Une ligne de budget existe déjà pour le poste 'Salaires et Charges'" |
| **Montant ≥ 0** | Le montant planifié ne peut pas être négatif | ❌ "Le montant planifié ne peut pas être négatif" |
| **R4 : Dates annuelles** | Les dates sont automatiquement 01/01 au 31/12 (héritées du budget) | ❌ "La date de début doit être le 1er janvier" |
| **Poste avec comptes** | Le poste budgétaire doit avoir au moins un compte comptable | ❌ "Le poste budgétaire doit avoir au moins un compte comptable associé" |
| **Date début < Date fin** | La date de début doit être avant la date de fin | ❌ "La date de début doit être antérieure à la date de fin" |

**💡 Astuce :** Les dates sont **automatiquement pré-remplies** avec les dates du budget parent (01/01 → 31/12) conformément à la **règle R4**.

**💡 Exemple de structure complète :**

| Poste Budgétaire | Compte Analytique | Montant Planifié |
|------------------|-------------------|------------------|
| Salaires et Charges | Service Informatique | 120 000 € |
| Fournitures de bureau | Service Informatique | 5 000 € |
| Déplacements et missions | Service Informatique | 8 000 € |
| Salaires et Charges | Service Commercial | 200 000 € |
| Marketing digital | Service Commercial | 30 000 € |

**✅ Résultat :** Votre budget contient maintenant plusieurs lignes avec les montants planifiés.

---

### 2.3 Confirmer/Valider le budget

**Dans le formulaire du budget**, en haut à gauche :

**📋 Étapes :**

1. Cliquez sur le bouton **"Confirmer"**
   - Le statut passe à **"Confirmé"**
   - Les lignes ne peuvent plus être supprimées (mais modifiables)

2. *(Optionnel)* Cliquez sur **"Valider"**
   - Le statut passe à **"Validé"**
   - Le budget est officiellement approuvé

3. *(Si nécessaire)* Vous pouvez **"Annuler"** pour revenir en brouillon

**États du budget :**

| Statut | Description | Actions possibles |
|--------|-------------|-------------------|
| 🟡 **Brouillon** | Budget en cours de création | Tout modifier |
| 🔵 **Confirmé** | Budget finalisé | Réviser les montants |
| 🟢 **Validé** | Budget approuvé | Réviser les montants |
| 🔴 **Terminé** | Budget clôturé | Lecture seule |

**✅ Résultat :** Votre budget est maintenant actif et prêt pour le suivi.

---

## Étape 3 : Révision des lignes budgétaires

Au cours de l'année, vous pouvez **réviser les montants planifiés** en conservant l'historique.

### 3.1 Créer une révision

**Navigation :** `Gestion Budgétaire → Gestion des Budgets → Révisions de budget`

**📋 Méthode 1 : Depuis la liste des révisions**

1. Cliquez sur **"Créer"**
2. Remplissez le formulaire :

| Champ | Description | Exemple |
|-------|-------------|---------|
| **Budget** *(obligatoire)* | Budget concerné | `Budget 2025` |
| **Ligne budget** *(obligatoire)* | Ligne à réviser | `Salaires et Charges - Service IT` |
| **Date** *(obligatoire)* | Date de la révision (dans la période du budget) | `15/06/2025` |
| **Nouveau montant** *(obligatoire)* | Montant révisé (doit être ≥ 0) | `135 000,00 €` |
| **Raison** *(obligatoire)* | Justification | `Embauche de 2 développeurs supplémentaires` |

3. Cliquez sur **"Enregistrer"**

**⚠️ RÈGLES DE GESTION POUR LES RÉVISIONS :**

| Règle | Description | Message d'erreur si non respecté |
|-------|-------------|----------------------------------|
| **Montant ≥ 0** | Le nouveau montant ne peut pas être négatif | ❌ "Le montant de révision ne peut pas être négatif" |
| **Cohérence ligne/budget** | La ligne doit appartenir au budget sélectionné | ❌ "La ligne de budget n'appartient pas au budget" |
| **Date dans période** | La date doit être entre 01/01 et 31/12 du budget | ❌ "La date de révision doit être comprise entre..." |

**📋 Méthode 2 : Depuis une ligne de budget**

1. Ouvrez **Budgets → [Votre Budget] → Onglet "Lignes de budget"**
2. Cliquez sur une ligne
3. En haut à droite, cliquez sur **"Révisions"** (si le bouton existe)
4. Ajoutez une nouvelle révision

**💡 Informations affichées :**
- **Montant précédent** : calculé automatiquement (dernier montant révisé ou montant initial)
- **Variation** : différence entre le nouveau montant et le précédent
- **Utilisateur** : personne ayant effectué la révision (auto-rempli)

**✅ Résultat :** La ligne de budget utilise maintenant le **nouveau montant révisé** pour tous les calculs.

---

### 3.2 Consulter l'historique des révisions

**Navigation :** `Gestion Budgétaire → Gestion des Budgets → Révisions de budget`

**Vue liste des révisions :**

| Date | Budget | Poste | Montant Précédent | Nouveau Montant | Variation | Utilisateur |
|------|--------|-------|-------------------|-----------------|-----------|-------------|
| 15/06/2025 | Budget 2025 | Salaires IT | 120 000 € | 135 000 € | +15 000 € | Jean Dupont |
| 20/08/2025 | Budget 2025 | Salaires IT | 135 000 € | 130 000 € | -5 000 € | Marie Martin |

**Vue formulaire d'une ligne de budget :**

Dans l'onglet **"Révisions"** (si disponible), vous voyez :
- **Nombre de révisions** : ex. `2 révisions`
- **Montant initial** : `120 000 €`
- **Montant planifié (révisé)** : `130 000 €` (dernier montant)
- **Écart vs initial** : `+10 000 €`

**✅ Résultat :** Vous avez une **traçabilité complète** de toutes les modifications budgétaires.

---

## Étape 4 : Analyses budgétaires

Le module offre **4 types d'analyses** complémentaires pour piloter vos budgets.

### 4.1 Tableau de bord annuel

**Navigation :** `Gestion Budgétaire → Analyse des Budgets → Tableau de bord`

Le tableau de bord offre une **vue consolidée** de votre budget annuel.

**📋 Étapes :**

1. Le formulaire s'ouvre automatiquement
2. **Sélectionnez l'année** : `2025`
3. Le tableau de bord se calcule automatiquement

**🎛️ Filtres disponibles :**

| Filtre | Description | Utilisation |
|--------|-------------|-------------|
| **Postes budgétaires** | Restreindre à certains postes | Analyser uniquement les salaires |
| **Comptes comptables** | Filtrer par comptes spécifiques | Voir les comptes 641* uniquement |
| **Comptes analytiques** | Filtrer par projets/services | Focus sur un service |
| **Nb lignes comptes** | Nombre d'éléments affichés | `10`, `20`, `50` |
| **Nb lignes analytiques** | Nombre d'éléments affichés | `10`, `20`, `50` |

**📊 Indicateurs clés (KPIs) :**

| Indicateur | Description |
|------------|-------------|
| **Total Planifié** | Somme des budgets planifiés (révisés si applicable) |
| **Total Réalisé** | Somme des dépenses effectivement engagées |
| **Total Restant** | Budget disponible (Planifié - Réalisé) |
| **Taux d'utilisation** | Pourcentage consommé (Réalisé / Planifié × 100) |
| **Statut** | 🟢 Normal / 🟡 Attention / 🟠 Critique / 🔴 Dépassé |

**📈 Graphiques :**

1. **Réalisé mensuel (N vs N-1)**
   - Compare le réalisé mois par mois entre l'année en cours et l'année précédente
   - Type : Graphique en ligne (Chart.js)

2. **Top 10 — Dépenses par compte analytique**
   - Les 10 comptes analytiques avec le plus de dépenses
   - Type : Graphique en barres

3. **Top 10 — Dépenses par compte comptable**
   - Les 10 comptes comptables avec le plus de dépenses
   - Type : Graphique en barres

**📋 Tableaux détaillés :**

- **Lignes Budgétaires** : vue par poste budgétaire (planifié, réalisé, restant, taux)
- **Résumé Analytique** : top-N comptes analytiques avec pagination (← →)
- **Résumé Comptes** : top-N comptes comptables avec pagination (← →)

**💾 Exportation Excel :**

Cliquez sur **"Exporter Excel"** pour télécharger un fichier `.xlsx` avec **4 onglets** :
1. **Résumé Général** : KPIs et informations globales
2. **Lignes Budgétaires** : toutes les lignes avec leurs indicateurs
3. **Résumé Analytique** : tous les comptes analytiques (sans pagination)
4. **Résumé Comptes** : tous les comptes comptables (sans pagination)

**✅ Résultat :** Vous avez une vision **360° de votre budget annuel** en un seul écran.

---

### 4.2 Analyse détaillée (Analytique × Comptable)

**Navigation :** `Gestion Budgétaire → Analyse des Budgets → Analyse Détaillée`

Cette analyse croise **3 dimensions** : Compte Analytique × Compte Comptable × Poste Budgétaire.

**📋 Étapes :**

1. **Sélectionnez l'année** : `2025`
2. L'analyse se calcule automatiquement

**🎛️ Filtres disponibles :**

| Filtre | Description | Exemple |
|--------|-------------|---------|
| **Poste Budgétaire** | Restreindre à un poste | `Salaires et Charges` |
| **Compte Analytique** | Filtrer par projet/service | `Service Informatique` |
| **Compte Comptable** | Filtrer par compte spécifique | `641000 - Salaires` |
| **Tri** | Ordre d'affichage | Montant décroissant ↓ |
| **Nb lignes** | Résultats par page | `50` |

**📋 Colonnes affichées :**

| Colonne | Description |
|---------|-------------|
| **Compte Analytique** | Projet ou service |
| **Compte Comptable** | Compte de charge (code + libellé) |
| **Codes Postes** | Postes budgétaires rattachés (séparés par `,`) |
| **Descriptions Postes** | Libellés des postes (séparés par `,`) |
| **Montant** | Total des dépenses |
| **Nb Écritures** | Nombre de lignes comptables |
| **% du Compte Analytique** | Part dans le total analytique |
| **% du Compte Comptable** | Part dans le total comptable |

**💡 Exemple de ligne :**

| Compte Analytique | Compte Comptable | Codes Postes | Montant | % Analytique | % Comptable |
|-------------------|------------------|--------------|---------|--------------|-------------|
| Service Informatique | 641000 - Salaires | SAL | 85 000 € | 70,8 % | 42,5 % |

**Interprétation :**
- 70,8% des dépenses du Service IT sont des salaires
- 42,5% du poste "Salaires" global est imputé au Service IT

**🔍 Navigation :**
- **← Précédent / Suivant →** : pagination des résultats
- **Page actuelle** : affichée en haut (ex. `1-50 / 234`)

**💾 Exportation Excel :**

Cliquez sur **"Exporter Excel"** pour télécharger un fichier avec **toutes les lignes** (pas de pagination).

**✅ Résultat :** Vous identifiez précisément **où vont vos dépenses** au niveau le plus fin.

---

### 4.3 Comparaison inter-annuelle

**Navigation :** `Gestion Budgétaire → Analyse des Budgets → Comparaison`

Comparez les performances de **l'année N** vs **l'année de comparaison (Nc)** à date équivalente.

**📋 Étapes :**

1. **Date de référence** : `15/06/2025` (date actuelle par défaut)
2. **Année de comparaison** : `2024` (N-1 par défaut)
3. Cliquez sur **"Calculer"** (ou automatique si onchange actif)

**🎛️ Filtres disponibles :**

| Filtre | Description | Exemple |
|--------|-------------|---------|
| **Postes budgétaires** | Restreindre à certains postes | `Salaires, Marketing` |
| **Variation du taux** | Filtrer par évolution | `Taux en hausse` / `Taux en baisse` |
| **Nb lignes** | Résultats par page | `50` |

**📊 Résumé global :**

| Indicateur | Année N (2025) | Année Nc (2024) |
|------------|----------------|-----------------|
| **Total Planifié** | 500 000 € | 480 000 € |
| **Total Réalisé (à date)** | 280 000 € | 250 000 € |
| **Taux utilisé** | 56,0 % | 52,1 % |
| **Écart de taux** | +3,9 % | — |

**Interprétation :** Le rythme de consommation budgétaire est **plus rapide en 2025** qu'en 2024 à la même date.

**📋 Détails par poste :**

| Poste Budgétaire | Planifié N | Réalisé N | Taux N | Planifié Nc | Réalisé Nc | Taux Nc | Écart taux |
|------------------|------------|-----------|--------|-------------|------------|---------|------------|
| Salaires IT | 135 000 € | 78 000 € | 57,8% | 120 000 € | 62 000 € | 51,7% | **+6,1%** 🔺 |
| Marketing | 30 000 € | 12 000 € | 40,0% | 25 000 € | 11 000 € | 44,0% | **-4,0%** 🔻 |

**💡 Filtres utiles :**
- **Taux en hausse** : postes qui consomment plus vite qu'avant (risque de dépassement)
- **Taux en baisse** : postes mieux maîtrisés ou sous-consommés

**📋 Détails par compte comptable et analytique :**

L'onglet affiche les mêmes informations au niveau **Compte Comptable** et **Compte Analytique** :
- Réalisé N vs Réalisé Nc
- Écart en montant (N - Nc)
- Écart en pourcentage

**💾 Exportation Excel :**

Cliquez sur **"Exporter Excel"** pour obtenir **4 onglets** :
1. **Résumé** : indicateurs globaux
2. **Détails par Poste** : toutes les lignes de comparaison
3. **Comptes Comptables** : comparaison par compte
4. **Comptes Analytiques** : comparaison par analytique

**✅ Résultat :** Vous identifiez les **tendances** et les **écarts de performance** entre années.

---

### 4.4 Prévisions et scénarios

**Navigation :** `Gestion Budgétaire → Analyse des Budgets → Prévision`

Deux outils complémentaires sont disponibles :

#### 4.4.1 Estimation (basée sur l'historique)

**Navigation :** `Gestion Budgétaire → Analyse des Budgets → Prévision → Estimation`

Prévoit la fin d'année en analysant les **3 dernières années**.

**📋 Étapes :**

1. **Date de référence** : `15/11/2025` (date actuelle par défaut)
2. Le calcul se lance automatiquement

**🎛️ Filtres disponibles :**

| Filtre | Description |
|--------|-------------|
| **Postes budgétaires** | Restreindre l'analyse |
| **Filtre statut** | Tous / Normal / Risque de dépassement |

**📊 Résumé global :**

| Indicateur | Valeur |
|------------|--------|
| **Budget Total** | 500 000 € |
| **Réalisé à ce jour** | 420 000 € |
| **Taux de croissance moyen** | +8,5 % *(sur 3 ans)* |
| **Estimation fin d'année** | 515 000 € |
| **Reste à réaliser estimé** | -15 000 € |
| **Taux de consommation estimé** | 103,0 % |
| **Statut prévisionnel** | 🔴 **Dépassé** |

**🔬 Formule de calcul (Historique) :**

```
1. Taux de croissance moyen = Moyenne[(Année N / Année N-1) - 1] sur 3 ans
2. Moyenne quotidienne = Réalisé_à_date / Jours_écoulés
3. Estimation = Moyenne_quotidienne × Jours_année × (1 + Taux_croissance%)
```

**💡 Exemple :**
- Réalisé au 15 nov : 420 000 €
- Jours écoulés : 319 jours
- Moyenne quotidienne : 1 316 €/jour
- Taux de croissance : +8,5%
- Estimation : 1 316 × 365 × 1,085 = **521 000 €**

**📋 Détails par poste :**

| Poste | Budget | Réalisé | Taux croissance | Estimation fin | Reste estimé | Taux estimé | Statut |
|-------|--------|---------|-----------------|----------------|--------------|-------------|--------|
| Salaires IT | 135 000 € | 112 000 € | +10,2% | 138 500 € | -3 500 € | 102,6% | 🔴 Dépassé |
| Marketing | 30 000 € | 18 000 € | +5,0% | 25 200 € | +4 800 € | 84,0% | 🟢 Normal |

**📋 Détails par compte comptable :**

L'onglet affiche les mêmes données mais par **Compte Comptable** pour une vision plus fine.

**💾 Exportation Excel :**

3 onglets :
1. **Résumé Global** : KPIs et méthode de calcul
2. **Détails par Poste** : lignes avec estimations
3. **Comptes Comptables** : détails par compte

**✅ Résultat :** Vous anticipez les **dépassements budgétaires** avant la fin de l'année.

---

#### 4.4.2 Scénario (hypothèses personnalisées)

**Navigation :** `Gestion Budgétaire → Analyse des Budgets → Prévision → Scénario`

Testez différentes **hypothèses** de fin d'année.

**📋 Étapes :**

1. **Date de référence** : `15/11/2025`
2. **Méthode de calcul** : choisissez parmi 3 options
3. **Taux d'ajustement** : (si méthode = Personnalisé)
4. Cliquez sur **"Calculer"**

**🎛️ Méthodes de calcul :**

| Méthode | Formule | Utilisation |
|---------|---------|-------------|
| **Historique (3 ans)** | Même que l'Estimation | Scénario réaliste basé sur les tendances |
| **Projection linéaire** | Réalisé × (365 / Jours_écoulés) | Scénario "rythme constant" |
| **Taux personnalisé** | Projection_linéaire × (1 + Taux%) | Scénario de simulation |

**💡 Exemples de scénarios :**

| Scénario | Méthode | Taux | Interprétation |
|----------|---------|------|----------------|
| **Optimiste** | Taux personnalisé | `-10%` | Réduction de 10% des dépenses |
| **Pessimiste** | Taux personnalisé | `+20%` | Augmentation de 20% (pic d'activité) |
| **Gel budgétaire** | Projection linéaire | — | Maintien du rythme actuel |
| **Réaliste** | Historique | — | Basé sur les 3 dernières années |

**📊 Résumé global :**

| Indicateur | Valeur |
|------------|--------|
| **Budget Total** | 500 000 € |
| **Réalisé à ce jour** | 420 000 € |
| **Scénario fin d'année** | 480 000 € *(avec -10%)* |
| **Reste à réaliser (scénario)** | +20 000 € |
| **Taux de consommation (scénario)** | 96,0 % |
| **Statut du scénario** | 🟢 **Normal** |

**🔍 Explication de la méthode :**

Dans le formulaire, un champ **"Explication de la méthode"** détaille la formule utilisée.

**Exemple pour "Taux personnalisé (-10%)" :**

```
Formule : Estimation = Projection_linéaire × (1 + Taux_personnalisé / 100)
Calcul : (Réalisé_à_date × 365 / Jours_écoulés) × (1 + (-10)/100)
Exemple : Taux = -10% → baisse de 10%
```

**📋 Détails par poste et compte :**

Mêmes tableaux que l'Estimation, mais avec les valeurs du **scénario sélectionné**.

**💾 Exportation Excel :**

3 onglets :
1. **Résumé Global** : KPIs, méthode, taux appliqué
2. **Détails par Poste** : scénarios par ligne
3. **Comptes Comptables** : scénarios par compte

**✅ Résultat :** Vous **simulez différentes hypothèses** pour piloter vos décisions budgétaires.

---

## Étape 5 : Configuration des notifications

Le module peut envoyer des **emails automatiques** lorsque des seuils budgétaires sont atteints.

### 5.1 Créer un paramétrage de notification

**Navigation :** `Gestion Budgétaire → Configuration → Notifications → Paramètres`

**⚠️ Important :** Conformément à la **règle de gestion R5**, **1 seul paramétrage par budget** est autorisé.

**📋 Étapes :**

1. Cliquez sur **"Créer"**
2. Remplissez le formulaire :

| Champ | Description | Exemple |
|-------|-------------|---------|
| **Nom** *(obligatoire)* | Libellé du paramétrage | `Alertes Budget 2025` |
| **Recevoir notifications** | Activer/désactiver | ✅ Coché |
| **Type de notification** *(obligatoire)* | Périmètre | `Les deux` *(budget global + postes)* |
| **Budget ciblé** *(obligatoire)* | Budget surveillé | `Budget 2025` |
| **Destinataires (contacts)** | Partenaires Odoo | `Jean Dupont, Marie Martin` |
| **Autres emails** | Emails séparés par `,` | `responsable@societe.fr, comptable@societe.fr` |

3. **Ajoutez des seuils** dans l'onglet **"Seuils"** (voir 5.2)
4. Cliquez sur **"Enregistrer"**

**💡 Types de notification :**

| Type | Description |
|------|-------------|
| **Budget global** | Alerte quand le budget total atteint un seuil |
| **Postes budgétaires** | Alerte quand une ligne atteint un seuil |
| **Les deux** | Combine les deux types *(recommandé)* |

**✅ Résultat :** Le paramétrage est créé mais **inactif** tant qu'aucun seuil n'est défini.

---

### 5.2 Définir les seuils d'alerte

**Dans le formulaire du paramétrage**, onglet **"Seuils"** :

**📋 Étapes :**

1. Cliquez sur **"Ajouter un élément"**
2. Remplissez le seuil :

| Champ | Description | Exemple |
|-------|-------------|---------|
| **S'applique à** *(obligatoire)* | Budget global ou Poste | `Budget global` |
| **Seuil (%)** *(obligatoire)* | Taux de consommation | `75` *(alerte à 75%)* |
| **Poste (optionnel)** | Si type = Poste | `Salaires et Charges` |

3. **Répétez** pour ajouter plusieurs seuils
4. Cliquez sur **"Enregistrer"**

**💡 Exemple de configuration :**

| S'applique à | Seuil (%) | Poste | Libellé généré |
|--------------|-----------|-------|----------------|
| Budget global | 75 % | — | `Budget ≥ 75%` |
| Budget global | 90 % | — | `Budget ≥ 90%` |
| Budget global | 100 % | — | `Budget ≥ 100%` |
| Poste budgétaire | 80 % | Salaires IT | `Poste Salaires IT ≥ 80%` |
| Poste budgétaire | 90 % | — | `Tout poste ≥ 90%` *(tous les postes)* |

**⚠️ Important :**
- **Si "Poste" est vide** : le seuil s'applique à **tous les postes** du budget
- **Si "Poste" est renseigné** : le seuil s'applique **uniquement à ce poste**

**✅ Résultat :** Les seuils sont prêts à déclencher des notifications.

---

### 5.3 Tester l'envoi manuel

**Dans le formulaire du paramétrage**, en haut :

**📋 Étapes :**

1. Cliquez sur le bouton **"Vérifier et notifier maintenant"**
2. Le système :
   - ✅ Évalue tous les seuils
   - ✅ Génère l'email HTML
   - ✅ Envoie immédiatement (même si déjà envoyé)
3. Vérifiez votre boîte email

**📧 Contenu de l'email :**

**Objet :** `Notification budget — Budget 2025`

**Corps (HTML) :**

```
┌─────────────────────────────────────────────────────────────┐
│ Notification budget — Budget 2025                           │
│ Budget: Budget 2025 — Période: 01/01/2025 → 31/12/2025     │
└─────────────────────────────────────────────────────────────┘

📊 Budget global: seuil(s) atteint(s) (90%, 100%)

┌─────────────────────────────────────────────────────────────┐
│ Taux       │ Planifié    │ Réalisé     │ Restant           │
├────────────┼─────────────┼─────────────┼───────────────────┤
│ 102.50%    │ 500 000 €   │ 512 500 €   │ -12 500 €         │
└─────────────────────────────────────────────────────────────┘

[Voir le budget dans Odoo →]

📋 Postes budgétaires:

┌────────────────────────────────────────────────────────────────────────┐
│ Code  │ Poste              │ Seuil │ Taux    │ Planifié  │ Réalisé    │
├───────┼────────────────────┼───────┼─────────┼───────────┼────────────┤
│ SAL   │ Salaires IT        │ 90%   │ 95.50%  │ 135 000 € │ 128 925 €  │
│ DEP   │ Déplacements       │ 90%   │ 105.00% │ 8 000 €   │ 8 400 €    │
└────────────────────────────────────────────────────────────────────────┘

Cet email a été généré automatiquement par Odoo.
```

**💡 Liens cliquables :**
- Lien vers le budget (ouvre le formulaire dans Odoo)
- Liens vers chaque ligne de budget

**✅ Résultat :** Vous testez le bon fonctionnement avant l'activation automatique.

---

### 5.4 Activation automatique (Cron)

**Navigation :** `Paramètres → Technique → Planification → Actions planifiées`

Recherchez : **"Vérification des seuils budgétaires"**

| Champ | Valeur |
|-------|--------|
| **Nom** | Vérification des seuils budgétaires |
| **Modèle** | `budget.notification.setting` |
| **Fonction** | `cron_check_budget_notifications` |
| **Intervalle** | Jours : `1` |
| **Heure d'exécution** | `08:00` *(configurable)* |
| **Actif** | ✅ Coché |

**⚠️ Important : Envoi unique par seuil**

Le module utilise un **journal des notifications** pour éviter les doublons :
- Une fois qu'un seuil est franchi et notifié, **aucun autre email ne sera envoyé** pour ce seuil
- Pour recevoir une nouvelle notification, le taux doit descendre sous le seuil puis le re-franchir

**📋 Consulter le journal :**

**Navigation :** `Gestion Budgétaire → Configuration → Notifications → Journal`

| Date notification | Budget | Seuil | Ligne (si applicable) |
|-------------------|--------|-------|-----------------------|
| 15/11/2025 08:00 | Budget 2025 | Budget ≥ 90% | — |
| 15/11/2025 08:00 | Budget 2025 | Poste SAL ≥ 90% | Salaires IT |

**✅ Résultat :** Les notifications sont envoyées **automatiquement chaque jour** à l'heure programmée.

---

## FAQ et résolution de problèmes

### ❓ Questions fréquentes

#### **Q1 : Puis-je créer plusieurs budgets pour la même année ?**

**R :** Non, la **règle de gestion R1** impose **1 budget = 1 année civile** (01/01 → 31/12). Si vous tentez de créer un second budget pour la même année, un message d'erreur s'affichera.

**🚫 Erreur affichée :**
```
Un budget existe déjà pour l'année 2025. Impossible d'en créer un autre.
```

**Solution :** Créez des **lignes de budget distinctes** avec différents comptes analytiques pour séparer les enveloppes.

---

#### **Q1 bis : Puis-je créer un budget sur une période différente de l'année civile ?**

**R :** Non, la **règle de gestion R2** impose strictement les dates **01/01/YYYY → 31/12/YYYY**.

**🚫 Erreurs possibles :**
```
- La date de début du budget doit être le 1er janvier. Date actuelle: 01/02/2025
- La date de fin du budget doit être le 31 décembre. Date actuelle: 30/11/2025
- Le budget doit couvrir une seule année. Dates actuelles: 01/12/2024 à 31/01/2025
```

**Raison :** Cette contrainte garantit :
- La cohérence des analyses inter-annuelles
- La simplicité des comparaisons N vs N-1
- L'absence de chevauchements de périodes

---

#### **Q1 ter : Puis-je avoir plusieurs lignes pour le même poste budgétaire ?**

**R :** Non, la **règle de gestion R3** impose **1 ligne = 1 poste budgétaire** par budget.

**🚫 Erreur affichée :**
```
Une ligne de budget existe déjà pour le poste budgétaire 'Salaires et Charges' dans ce budget. 
Vous ne pouvez avoir qu'une seule ligne par poste budgétaire.
```

**Solution :** Utilisez les **comptes analytiques** pour distinguer les enveloppes :
- Ligne 1 : `Salaires et Charges` → Compte analytique : `Service Informatique` → Montant : 120 000 €
- Ligne 2 : `Salaires et Charges` → Compte analytique : `Service Commercial` → Montant : 200 000 €

Cette approche vous permet d'avoir plusieurs enveloppes budgétaires pour un même poste, différenciées par le compte analytique.

**💡 Exemple pratique complet :**

| Ligne | Poste Budgétaire | Compte Analytique | Montant |
|-------|------------------|-------------------|---------|
| 1 | Salaires et Charges | Service Informatique | 120 000 € |
| 2 | Salaires et Charges | Service Commercial | 200 000 € |
| 3 | Salaires et Charges | Service RH | 80 000 € |
| 4 | Fournitures | Service Informatique | 5 000 € |
| 5 | Fournitures | Service Commercial | 8 000 € |
| 6 | Déplacements | Service Commercial | 15 000 € |

**Résultat :** Vous avez plusieurs lignes pour les postes "Salaires et Charges" et "Fournitures", chacune ventilée par service grâce aux comptes analytiques. Cela respecte la règle R3 tout en permettant une gestion fine par service/projet.

---

#### **Q2 : Comment corriger une ligne de budget sans perdre l'historique ?**

**R :** Utilisez le système de **révisions** :
1. Ne modifiez **jamais directement** le champ "Montant Planifié"
2. Créez une **révision** avec le nouveau montant et la justification
3. L'historique complet sera conservé

---

#### **Q3 : Pourquoi mes graphiques sont vides ?**

**R :** Plusieurs causes possibles :
- ✅ **Aucune écriture comptable** pour l'année sélectionnée
- ✅ **Comptes comptables mal rattachés** aux postes budgétaires
- ✅ **Filtres trop restrictifs** (désactivez tous les filtres pour tester)
- ✅ **Dates des lignes** ne couvrent pas la période analysée

**Solution :** Vérifiez que :
1. Des écritures comptables existent pour la période
2. Les comptes sont bien rattachés aux postes budgétaires (Configuration → Postes Budgétaires)
3. Les écritures ont un **compte analytique** renseigné (pour certaines analyses)

---

#### **Q4 : Je n'ai pas les droits pour créer un budget**

**R :** Vérifiez que vous appartenez au groupe approprié :
1. Navigation : `Paramètres → Utilisateurs → Utilisateurs`
2. Ouvrez votre fiche utilisateur
3. Onglet "Droits d'accès"
4. Section "Gestion Budgétaire" : vous devez avoir au minimum **"Manager Budget"** pour créer

**Solution :** Demandez à un administrateur de vous attribuer le groupe approprié.

---

#### **Q5 : L'analyse détaillée ne renvoie aucune donnée**

**R :** L'analyse détaillée nécessite des **écritures analytiques** :
- Source prioritaire : `account.analytic.line` (champ `general_account_id`)
- Fallback : `account.move.line` (champ `analytic_account_id`)

**Solution :**
1. Vérifiez que vos écritures comptables ont un **compte analytique** renseigné
2. Si vous utilisez un plan comptable français, assurez-vous que les comptes de classe 6 (charges) sont bien imputés

---

#### **Q6 : Je ne reçois pas les notifications par email**

**R :** Vérifiez :
1. ✅ **Serveur SMTP configuré** (Paramètres → Technique → Email → Serveurs de courrier sortant)
2. ✅ **Paramétrage activé** (champ "Recevoir notifications" coché)
3. ✅ **Destinataires renseignés** (contacts ou emails)
4. ✅ **Seuils définis** (au moins 1 seuil dans l'onglet "Seuils")
5. ✅ **Seuils atteints** (vérifiez les taux de consommation actuels)
6. ✅ **Pas déjà notifié** (consultez le Journal des notifications)

**Test :** Cliquez sur **"Vérifier et notifier maintenant"** pour forcer un envoi immédiat.

---

#### **Q7 : Les exports Excel ne fonctionnent pas**

**R :** Le module nécessite la bibliothèque **xlsxwriter**.

**Solution :**
```bash
# Sur le serveur Odoo
pip install xlsxwriter

# Puis redémarrer Odoo
sudo service odoo restart
```

---

#### **Q8 : Comment désactiver temporairement les notifications ?**

**R :** Dans le paramétrage de notification :
1. Décochez **"Recevoir notifications"**
2. Enregistrez
3. Les notifications sont suspendues (mais les seuils restent configurés)

Pour réactiver : recochez la case.

---

#### **Q9 : Puis-je exporter seulement certaines lignes du dashboard ?**

**R :** Oui, utilisez les **filtres** avant l'export :
1. Sélectionnez les postes budgétaires souhaités
2. Ajoutez les filtres analytiques/comptables
3. Cliquez sur **"Exporter Excel"**
4. Le fichier contiendra **toutes les données** (même hors pagination) mais **filtrées**

---

#### **Q10 : Comment interpréter le taux de croissance dans les prévisions ?**

**R :** Le taux de croissance moyen est calculé sur **3 ans** :

**Exemple :**
- 2022 : 100 000 € (au 15 novembre)
- 2023 : 110 000 € (au 15 novembre) → +10%
- 2024 : 115 500 € (au 15 novembre) → +5%
- **Taux moyen : (10% + 5%) / 2 = +7,5%**

Ce taux est appliqué à la projection linéaire pour estimer la fin d'année.

---

#### **Q11 : Puis-je personnaliser les emails de notification ?**

**R :** Oui, mais cela nécessite une **modification du code** (voir DEVELOPER_GUIDE.md, section "Points d'extension → Personnaliser les emails").

Options :
- Modifier le template HTML dans `budget_notification.py`
- Ajouter un logo d'entreprise
- Changer la mise en forme (couleurs, polices)

---

### 🔧 Résolution de problèmes

#### **Problème : "Un budget existe déjà pour l'année 2025"**

**Cause :** Tentative de créer un second budget pour la même année (règle : **1 budget = 1 année**).

**Solution :**
1. Supprimez le budget existant (si c'était une erreur)
2. Ou modifiez le budget existant
3. Ou utilisez des **comptes analytiques** pour séparer les enveloppes dans le même budget

---

#### **Problème : "La date de début du budget doit être le 1er janvier"**

**Cause :** Tentative de créer un budget avec une date de début différente du 1er janvier.

**Solution :**
1. Modifiez la date de début pour qu'elle soit exactement `01/01/YYYY`
2. Le système n'accepte **aucune autre date** pour le début

**Exemple valide :** `01/01/2025`  
**Exemples invalides :** `01/02/2025`, `15/01/2025`, `01/07/2024`

---

#### **Problème : "Une ligne de budget existe déjà pour le poste budgétaire 'XXX'"**

**Cause :** Tentative de créer une seconde ligne pour le même poste budgétaire (règle : **1 ligne = 1 poste**).

**Solution :**
1. Si vous souhaitez distinguer plusieurs enveloppes pour le même poste, utilisez les **comptes analytiques**
2. Exemple :
   - Ligne 1 : `Salaires et Charges` → Compte analytique : `Service IT`
   - Ligne 2 : `Salaires et Charges` → Compte analytique : `Service RH`
3. Ne créez **qu'une seule ligne sans compte analytique** si vous voulez un budget global pour ce poste

---

#### **Problème : "Le montant planifié ne peut pas être négatif"**

**Cause :** Tentative de saisir un montant négatif dans une ligne de budget ou une révision.

**Solution :**
1. Saisissez toujours un montant **positif ou nul**
2. Si vous souhaitez réduire un budget, créez une **révision** avec un montant inférieur (mais toujours ≥ 0)

**Exemple valide :** `120 000,00 €`  
**Exemples invalides :** `-50 000,00 €`, `-10,50 €`

---

#### **Problème : "Le Budget 'XXX' has no accounts!"**

**Cause :** Le poste budgétaire n'a **aucun compte comptable** rattaché.

**Solution :**
1. Allez dans `Configuration → Postes Budgétaires`
2. Ouvrez le poste concerné
3. Ajoutez des comptes comptables dans l'onglet "Comptes"
4. Enregistrez

---

#### **Problème : Les montants réalisés sont à 0**

**Cause :** Aucune écriture comptable ne correspond aux critères.

**Solution :**
1. Vérifiez que des écritures existent pour la période
2. Contrôlez que les comptes comptables sont bien rattachés aux postes
3. Pour les analyses analytiques, vérifiez que le champ **Compte Analytique** est renseigné sur les écritures

---

#### **Problème : Erreur "xlsxwriter module not found"**

**Cause :** Bibliothèque Python manquante.

**Solution :**
```bash
pip install xlsxwriter
sudo service odoo restart
```

---

#### **Problème : Les révisions ne sont pas prises en compte**

**Cause :** Le calcul utilise encore l'ancien montant.

**Solution :**
1. Rafraîchissez la page (F5)
2. Ou rouvrez le budget
3. Les champs calculés (`revised_planned_amount`) se mettent à jour automatiquement

---

#### **Problème : Impossible de supprimer un budget**

**Cause :** Le budget a des **lignes** ou des **notifications** liées.

**Solution :**
1. Supprimez d'abord les **révisions** liées (si applicable)
2. Supprimez les **paramètrages de notification** liés
3. Supprimez les **lignes de budget**
4. Enfin, supprimez le budget

---

## 📚 Ressources complémentaires

- **Règles de Gestion** : `REGLES_DE_GESTION.md` (référence complète des 5 règles fondamentales R1-R5)
- **Guide Développeur** : `DEVELOPER_GUIDE.md` (pour personnaliser le module)
- **README** : `README.md` (vue d'ensemble et installation)
- **Documentation Odoo 8** : https://www.odoo.com/documentation/8.0/

---

## 🎯 Conclusion

Vous maîtrisez maintenant **l'ensemble du module** :

✅ **Configuration** → Comptes analytiques et postes budgétaires  
✅ **Création** → Budgets annuels avec lignes détaillées  
✅ **Révision** → Traçabilité des modifications  
✅ **Analyses** → 4 outils complémentaires (dashboard, détails, comparaison, prévisions)  
✅ **Notifications** → Alertes automatiques par email  

**Bonnes pratiques :**
1. 📅 Créez vos budgets en **début d'année** (janvier)
2. 🔍 Consultez le **dashboard** régulièrement (hebdomadaire/mensuel)
3. 📧 Configurez les **notifications** pour anticiper les dépassements
4. 📊 Utilisez les **comparaisons** pour identifier les tendances
5. 🔮 Lancez des **prévisions** à partir du T3 pour ajuster si nécessaire

**Support :** Pour toute question, contactez l'administrateur système ou consultez le guide développeur.

---

**Auteur :** mahery  
**Version module :** 8.0.1.0  
**Date dernière mise à jour :** 5 décembre 2025

---

## 🔒 Annexe : Gestion des droits d'accès

### Structure des groupes de sécurité

Le module implémente une hiérarchie de groupes avec héritage :

```
📊 Gestion Budgétaire
├── 👤 Utilisateur Budget (base)
│   ├── Consultation budgets
│   ├── Vue tableaux de bord
│   └── Accès analyses
├── 👔 Manager Budget (hérite Utilisateur)
│   ├── Création budgets
│   ├── Modification budgets
│   ├── Révisions
│   ├── Configuration notifications
│   └── Exports Excel
└── ⚙️ Administrateur Budget (hérite Manager)
    ├── Suppression budgets
    ├── Suppression révisions
    ├── Suppression notifications
    └── Configuration avancée
```

### Matrice des droits par objet

| Objet | Utilisateur | Manager | Admin |
|-------|-------------|---------|-------|
| **Budgets** | R | R, W, C | R, W, C, D |
| **Lignes de budget** | R | R, W, C | R, W, C, D |
| **Postes budgétaires** | R | R, W, C | R, W, C, D |
| **Révisions** | R | R, W, C | R, W, C, D |
| **Notifications (config)** | R | R, W, C | R, W, C, D |
| **Notifications (log)** | R | R | R, W, C, D |
| **Dashboard** | R, W, C | R, W, C | R, W, C, D |
| **Analyses** | R | R, W, C | R, W, C, D |
| **Comparaisons** | R | R, W, C | R, W, C, D |
| **Prévisions** | R | R, W, C | R, W, C, D |

**Légende :** R = Lecture, W = Écriture, C = Création, D = Suppression

### Attribution des droits (Administrateur système)

1. **Navigation :** `Paramètres → Utilisateurs → Utilisateurs`
2. Sélectionner un utilisateur
3. Onglet **"Droits d'accès"**
4. Section **"Gestion Budgétaire"** : cocher le niveau approprié
5. Enregistrer

### Règles d'or

✅ **Utilisateur** : Personnel consultatif (direction, auditeurs)  
✅ **Manager** : Gestionnaires budgétaires (contrôleurs de gestion, comptables)  
✅ **Administrateur** : Responsables fonctionnels du module (DAF, IT)

### Fichiers de sécurité

Les droits sont définis dans :
- `security/budget_security.xml` : Définition des groupes
- `security/ir.model.access.csv` : Droits par modèle (CRUD)

---

## 📋 Résumé des règles de gestion

### Règles fondamentales

| # | Règle | Description |
|---|-------|-------------|
| **R1** | **1 budget par année** | Un seul budget est autorisé par année civile |
| **R2** | **Période budget : 01/01 au 31/12** | Chaque budget couvre obligatoirement l'année civile complète |
| **R3** | **1 ligne de budget par poste budgétaire** | Une seule ligne de budget par poste budgétaire dans un budget |
| **R4** | **Période ligne budget = période année** | Les dates des lignes sont automatiquement 01/01 au 31/12 |
| **R5** | **1 paramétrage de notification par budget** | Un seul paramétrage de notification est autorisé par budget |

### Détail des contraintes par objet

| Objet | Règle | Contrainte système |
|-------|-------|-------------------|
| **Budget** | R1 : 1 budget par année | Erreur si doublon pour la même année |
| **Budget** | R2 : Date début = 1er janvier | Validation stricte (01/01/YYYY) |
| **Budget** | R2 : Date fin = 31 décembre | Validation stricte (31/12/YYYY) |
| **Budget** | R2 : Année unique | date_from et date_to doivent être de la même année |
| **Ligne de budget** | R3 : 1 ligne par poste | Erreur si doublon (budget + poste) |
| **Ligne de budget** | Montant ≥ 0 | Validation stricte (pas de négatif) |
| **Ligne de budget** | R4 : Dates annuelles | Automatiquement 01/01 → 31/12 (héritées du budget) |
| **Ligne de budget** | Poste avec comptes | Le poste doit avoir au moins 1 compte comptable |
| **Ligne de budget** | Cohérence dates | date_from < date_to |
| **Révision** | Montant ≥ 0 | Validation stricte (pas de négatif) |
| **Révision** | Cohérence | La ligne doit appartenir au budget |
| **Révision** | Date dans période | Date entre date_from et date_to du budget |
| **Notification** | R5 : 1 paramétrage par budget | Erreur si doublon pour le même budget |

Ces règles sont **appliquées automatiquement** par le système et **ne peuvent pas être contournées**.
