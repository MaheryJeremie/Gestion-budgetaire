# Règles de Gestion — Gestion Budgétaire Avancée

## Document de référence

**Module :** Gestion Budgétaire Avancée  
**Version :** 8.0.1.0  
**Date :** 5 décembre 2025  
**Auteur :** mahery

---

## Vue d'ensemble

Ce document présente les **5 règles de gestion fondamentales** du module Gestion Budgétaire Avancée. Ces règles sont **appliquées automatiquement** par le système via des contraintes techniques (SQL et Python) et **ne peuvent pas être contournées**.

---

## Les 5 règles de gestion

### R1 : 1 budget par année

**Énoncé :** Un seul budget est autorisé par année civile.

**Justification métier :**
- Évite les doublons et les incohérences dans le pilotage budgétaire
- Garantit une source unique de vérité pour chaque exercice
- Simplifie le suivi et les analyses annuelles

**Implémentation technique :**
- Validation dans la méthode `create()` de `CrossoveredBudgetExtended`
- Recherche de budgets existants pour l'année avant création
- Contrainte applicative Python (pas SQL car basée sur les dates)

**Message d'erreur :**
```
Un budget existe déjà pour l'année 2025. Impossible d'en créer un autre.
```

**Exemple :**
```python
# ✅ BON
budget_2025 = Budget.create({
    'name': 'Budget 2025',
    'date_from': '2025-01-01',
    'date_to': '2025-12-31'
})

# ❌ MAUVAIS - Erreur R1
budget_2025_bis = Budget.create({
    'name': 'Budget 2025 Bis',
    'date_from': '2025-01-01',
    'date_to': '2025-12-31'
})
# Erreur : "Un budget existe déjà pour l'année 2025"
```

---

### R2 : Période budget obligatoire du 01/01 au 31/12

**Énoncé :** Chaque budget doit couvrir obligatoirement l'année civile complète, du 1er janvier au 31 décembre.

**Justification métier :**
- Facilite les comparaisons inter-annuelles (année N vs année N-1)
- Aligne le budget sur l'exercice comptable standard
- Simplifie les analyses et prévisions de fin d'année
- Garantit la cohérence des indicateurs temporels (mensuel, trimestriel, annuel)

**Implémentation technique :**
- Contrainte `@api.constrains('date_from', 'date_to')` dans `CrossoveredBudgetExtended`
- Validation stricte du jour (1 ou 31), du mois (1 ou 12) et de l'année (identique)
- Triple vérification : date_from = 1er janvier, date_to = 31 décembre, même année

**Messages d'erreur :**
```
La date de début du budget doit être le 1er janvier. Date actuelle: 2025-02-01
La date de fin du budget doit être le 31 décembre. Date actuelle: 2025-11-30
Le budget doit couvrir une seule année. Dates actuelles: 2024-12-01 à 2025-03-31
```

**Exemple :**
```python
# ✅ BON
budget = Budget.create({
    'name': 'Budget 2025',
    'date_from': '2025-01-01',  # 1er janvier
    'date_to': '2025-12-31'      # 31 décembre
})

# ❌ MAUVAIS - Date de début incorrecte
budget = Budget.create({
    'name': 'Budget 2025',
    'date_from': '2025-02-01',  # Pas le 1er janvier
    'date_to': '2025-12-31'
})
# Erreur : "La date de début du budget doit être le 1er janvier"

# ❌ MAUVAIS - Date de fin incorrecte
budget = Budget.create({
    'name': 'Budget 2025',
    'date_from': '2025-01-01',
    'date_to': '2025-11-30'      # Pas le 31 décembre
})
# Erreur : "La date de fin du budget doit être le 31 décembre"

# ❌ MAUVAIS - Période sur 2 années
budget = Budget.create({
    'name': 'Budget 2024-2025',
    'date_from': '2024-12-01',
    'date_to': '2025-03-31'
})
# Erreur : "Le budget doit couvrir une seule année"
```

---

### R3 : 1 ligne de budget par poste budgétaire

**Énoncé :** Une seule ligne de budget est autorisée par poste budgétaire dans un budget donné.

**Justification métier :**
- Évite les doublons de saisie et les incohérences
- Simplifie l'agrégation et le reporting par poste
- Facilite le suivi de la consommation par catégorie budgétaire
- Force l'utilisation des comptes analytiques pour la ventilation fine

**Implémentation technique :**
- Contrainte SQL `unique(crossovered_budget_id, general_budget_id)`
- Validation applicative dans la méthode `create()` de `crossovered_budget_lines_extension`
- Double protection : base de données ET application

**Message d'erreur :**
```
Une seule ligne de budget est autorisée par poste budgétaire dans un budget !
Une ligne de budget existe déjà pour le poste budgétaire 'Salaires et Charges' dans ce budget.
```

**Solution recommandée :** Utiliser les **comptes analytiques** pour ventiler un même poste par service/projet.

**Exemple :**
```python
budget_id = budget.id
poste_salaires_id = poste_salaires.id

# ✅ BON - Une seule ligne par poste
line1 = BudgetLine.create({
    'crossovered_budget_id': budget_id,
    'general_budget_id': poste_salaires_id,
    'analytic_account_id': service_it.id,
    'planned_amount': 120000.0
})

# ❌ MAUVAIS - Même poste, même budget
line2 = BudgetLine.create({
    'crossovered_budget_id': budget_id,
    'general_budget_id': poste_salaires_id,  # Même poste !
    'analytic_account_id': service_rh.id,
    'planned_amount': 80000.0
})
# Erreur R3 : "Une ligne de budget existe déjà pour le poste 'Salaires et Charges'"

# ✅ SOLUTION - Utiliser les comptes analytiques dans la MÊME ligne
# Créer plutôt plusieurs lignes avec des postes DIFFÉRENTS
line1 = BudgetLine.create({
    'crossovered_budget_id': budget_id,
    'general_budget_id': poste_salaires_id,
    'analytic_account_id': service_it.id,
    'planned_amount': 120000.0
})

line2 = BudgetLine.create({
    'crossovered_budget_id': budget_id,
    'general_budget_id': poste_fournitures_id,  # Poste différent
    'analytic_account_id': service_it.id,
    'planned_amount': 5000.0
})
```

**Note importante :** La règle R3 impose une ligne par poste, mais vous pouvez avoir plusieurs lignes avec le même compte analytique (si les postes sont différents) ou plusieurs lignes avec le même poste (si les comptes analytiques sont différents... sauf que R3 l'interdit !). En réalité, pour ventiler un poste par plusieurs services, il faut créer des sous-postes budgétaires plus fins (ex: "Salaires IT", "Salaires RH") ou accepter une agrégation au niveau du poste.

**Correction de la note :** La contrainte technique empêche strictement d'avoir plusieurs lignes pour le même poste dans le même budget, même avec des comptes analytiques différents. La solution est de créer des postes budgétaires plus granulaires si nécessaire.

---

### R4 : Période ligne budget = période année

**Énoncé :** Les lignes de budget héritent automatiquement des dates du budget parent (01/01 au 31/12).

**Justification métier :**
- Garantit la cohérence automatique des périodes
- Réduit les erreurs de saisie manuelle
- Simplifie la création de lignes de budget
- Assure l'alignement avec la période budgétaire globale

**Implémentation technique :**
- Pré-remplissage automatique via `default_get()` dans `crossovered_budget_lines_extension`
- Récupération des dates depuis le budget parent via `_onchange_crossovered_budget_id()`
- Validation via `@api.constrains('date_from', 'date_to')` (mêmes règles que R2)

**Messages d'erreur :**
```
La date de début de la ligne de budget doit être le 1er janvier. Date actuelle: 2025-03-01
La date de fin de la ligne de budget doit être le 31 décembre. Date actuelle: 2025-10-31
La ligne de budget doit couvrir une seule année. Dates actuelles: 2024-06-01 à 2025-06-01
```

**Exemple :**
```python
# ✅ BON - Dates automatiques
line = BudgetLine.create({
    'crossovered_budget_id': budget.id,
    'general_budget_id': poste_salaires.id,
    'planned_amount': 120000.0
    # date_from et date_to sont automatiquement remplies
    # avec les dates du budget (2025-01-01, 2025-12-31)
})

# ✅ VÉRIFICATION
print(line.date_from)  # 2025-01-01
print(line.date_to)    # 2025-12-31

# ❌ TENTATIVE DE MODIFICATION - Sera rejetée par les contraintes
line.write({
    'date_from': '2025-03-01'  # Pas le 1er janvier
})
# Erreur : "La date de début de la ligne doit être le 1er janvier"
```

---

### R5 : 1 paramétrage de notification par budget

**Énoncé :** Un seul paramétrage de notification est autorisé par budget.

**Justification métier :**
- Évite les envois multiples de notifications pour un même événement
- Centralise la configuration des alertes budgétaires
- Simplifie la gestion des destinataires et des seuils
- Garantit la cohérence de la stratégie d'alerte

**Implémentation technique :**
- Contrainte SQL `unique(budget_id)` dans `BudgetNotificationSetting`
- Validation dans `@api.constrains('budget_id')` pour message explicite
- Protection au niveau base de données ET application

**Message d'erreur :**
```
Un seul paramétrage de notification est autorisé par budget.
```

**Exemple :**
```python
# ✅ BON - Premier paramétrage pour le budget
notif = NotificationSetting.create({
    'name': 'Alertes Budget 2025',
    'budget_id': budget.id,
    'receive_notif': True,
    'notify_scope': 'both',
    'recipient_partner_ids': [(6, 0, [partner1.id, partner2.id])]
})

# ❌ MAUVAIS - Tentative de créer un second paramétrage
notif2 = NotificationSetting.create({
    'name': 'Alertes Budget 2025 - Urgence',
    'budget_id': budget.id,  # Même budget !
    'receive_notif': True,
    'notify_scope': 'budget'
})
# Erreur R5 : "Un seul paramétrage de notification est autorisé par budget"

# ✅ SOLUTION - Modifier le paramétrage existant
notif.write({
    'name': 'Alertes Budget 2025 - Configuration mise à jour',
    'notify_scope': 'both'
})
```

---

## Tableau récapitulatif

| # | Règle | Contrainte | Type | Contournement possible ? |
|---|-------|-----------|------|-------------------------|
| **R1** | 1 budget par année | Validation Python `create()` | Applicative | ❌ Non |
| **R2** | Période 01/01-31/12 | `@api.constrains` dates | Applicative | ❌ Non |
| **R3** | 1 ligne par poste | `unique(budget_id, poste_id)` | SQL + Applicative | ❌ Non (mais utiliser analytiques) |
| **R4** | Dates lignes = dates budget | `default_get()` + `@api.constrains` | Applicative | ❌ Non |
| **R5** | 1 paramétrage par budget | `unique(budget_id)` | SQL + Applicative | ❌ Non |

---

## Impact sur le développement

### Pour les développeurs

Lors du développement de nouvelles fonctionnalités, **respectez toujours ces règles** :

1. **Ne jamais contourner les contraintes** : Les règles garantissent la cohérence des données
2. **Utiliser les montants révisés** : `getattr(line, 'revised_planned_amount', line.planned_amount)`
3. **Valider les données** : Vérifier la conformité aux règles avant les opérations
4. **Tester les contraintes** : Vérifier que les erreurs sont bien levées en cas de violation
5. **Documenter les règles** : Référencer les règles (R1-R5) dans les commentaires du code

### Pour les utilisateurs

Ces règles vous garantissent :

- ✅ **Cohérence** : Les données budgétaires sont toujours cohérentes et exploitables
- ✅ **Simplicité** : Les analyses et comparaisons sont simplifiées
- ✅ **Fiabilité** : Les indicateurs sont calculés sur des bases solides
- ✅ **Traçabilité** : Les modifications sont encadrées et traçables

### En cas de besoin métier non couvert

Si ces règles sont trop restrictives pour votre cas d'usage :

1. **Évaluer les alternatives** : Y a-t-il une autre façon de modéliser le besoin ?
2. **Utiliser les fonctionnalités existantes** : Comptes analytiques, postes budgétaires fins, révisions
3. **Consulter l'équipe technique** : Une adaptation peut nécessiter une évolution du module
4. **Documenter le besoin** : Expliquer pourquoi la règle pose problème et proposer une solution

---

## Exemples pratiques complets

### Exemple 1 : Création d'un budget annuel complet

```python
# 1. Créer le budget (R1, R2)
budget = self.env['crossovered.budget'].create({
    'name': 'Budget 2025',
    'date_from': '2025-01-01',  # R2 : obligatoire
    'date_to': '2025-12-31',    # R2 : obligatoire
    'user_id': self.env.uid
})

# 2. Créer les lignes de budget (R3, R4)
lignes = [
    # Ligne 1 : Salaires IT
    {
        'crossovered_budget_id': budget.id,
        'general_budget_id': poste_salaires.id,
        'analytic_account_id': service_it.id,
        'planned_amount': 120000.0
        # R4 : date_from et date_to automatiques
    },
    # Ligne 2 : Fournitures IT
    {
        'crossovered_budget_id': budget.id,
        'general_budget_id': poste_fournitures.id,
        'analytic_account_id': service_it.id,
        'planned_amount': 5000.0
    },
    # Ligne 3 : Déplacements Commercial
    {
        'crossovered_budget_id': budget.id,
        'general_budget_id': poste_deplacements.id,
        'analytic_account_id': service_commercial.id,
        'planned_amount': 15000.0
    }
]

for ligne_vals in lignes:
    self.env['crossovered.budget.lines'].create(ligne_vals)

# 3. Configurer les notifications (R5)
notification = self.env['budget.notification.setting'].create({
    'name': 'Alertes Budget 2025',
    'budget_id': budget.id,  # R5 : un seul paramétrage
    'receive_notif': True,
    'notify_scope': 'both',
    'recipient_partner_ids': [(6, 0, [partner1.id, partner2.id])],
    'extra_emails': 'finance@societe.fr,direction@societe.fr'
})

# 4. Ajouter des seuils
seuils = [
    {'setting_id': notification.id, 'apply_to': 'budget', 'percent': 75.0},
    {'setting_id': notification.id, 'apply_to': 'budget', 'percent': 90.0},
    {'setting_id': notification.id, 'apply_to': 'budget', 'percent': 100.0},
    {'setting_id': notification.id, 'apply_to': 'line', 'percent': 90.0}
]

for seuil_vals in seuils:
    self.env['budget.notification.threshold'].create(seuil_vals)
```

### Exemple 2 : Révision d'une ligne de budget

```python
# Récupérer la ligne à réviser
line = budget.crossovered_budget_line.filtered(
    lambda l: l.general_budget_id.id == poste_salaires.id
)[0]

# Créer une révision
revision = self.env['budget.line.revision'].create({
    'budget_id': budget.id,
    'line_id': line.id,
    'date': '2025-06-15',
    'amount_new': 135000.0,  # Augmentation de 120k à 135k
    'reason': u"Embauche de 2 développeurs supplémentaires suite à nouveau projet"
})

# Vérifier que le montant révisé est bien pris en compte
print(line.revised_planned_amount)  # 135000.0 (nouveau montant)
print(line.planned_amount)          # 120000.0 (montant initial conservé)
print(line.planned_delta)           # 15000.0 (écart)
```

---

## Références

- **DEVELOPER_GUIDE.md** : Documentation technique complète
- **USER_GUIDE.md** : Guide utilisateur avec exemples pratiques
- **README.md** : Vue d'ensemble du module
- **Code source** : `models/budget_extended.py`, `models/budget_notification.py`, `models/budget_revision.py`

---

**Document maintenu par :** mahery  
**Dernière mise à jour :** 5 décembre 2025  
**Version module :** 8.0.1.0
