# Guide de Développement — Gestion Budgétaire Avancée

## Table des matières

1. [Vue d'ensemble](#vue-densemble)
2. [Architecture du module](#architecture-du-module)
3. [Structure des fichiers](#structure-des-fichiers)
4. [Modèles et leur rôle](#modèles-et-leur-rôle)
5. [Règles de gestion métier](#règles-de-gestion-métier)
6. [Points d'extension](#points-dextension)
7. [Optimisations et performances](#optimisations-et-performances)
8. [Développement de nouvelles fonctionnalités](#développement-de-nouvelles-fonctionnalités)
9. [Débogage et tests](#débogage-et-tests)
10. [Bonnes pratiques](#bonnes-pratiques)

---

## Vue d'ensemble

### Objectif du module

Le module **Gestion Budgétaire Avancée** enrichit le module natif `account_budget` d'Odoo 8 pour offrir :
- Un tableau de bord budgétaire annuel complet avec KPIs, graphiques et exports Excel
- Des analyses croisées Analytique × Comptable × Poste Budgétaire
- Des comparaisons inter-annuelles (année N vs année de référence)
- Des prévisions budgétaires basées sur l'historique ou des scénarios personnalisés
- Un système de révision des lignes budgétaires avec traçabilité
- Des notifications email automatiques sur dépassement de seuils

### Technologies et dépendances

**Stack technique :**
- **Python 2.7.2** (compatibilité Odoo 8)
- **PostgreSQL** pour la base de données
- **Odoo 8 ORM** (API new-style et old-style mixés)
- **Chart.js 2.9.4** (CDN) pour les graphiques
- **xlsxwriter** pour les exports Excel

**Dépendances Odoo :**
```python
'depends': ['base', 'mail', 'account', 'account_budget', 'analytic']
```

**Dépendances Python externes :**
```bash
pip install xlsxwriter
```

---

## Architecture du module

### Principe de conception

Le module suit une architecture **modulaire** où chaque fonctionnalité majeure est encapsulée dans un modèle `TransientModel` (wizard) ou un modèle persistant :

```
┌─────────────────────────────────────────────────────────────┐
│                    crossovered.budget                        │
│                  (Modèle natif étendu)                       │
└──────────────────────┬──────────────────────────────────────┘
                       │
       ┌───────────────┼───────────────┐
       │               │               │
       ▼               ▼               ▼
┌──────────────┐ ┌──────────────┐ ┌──────────────────┐
│  Dashboard   │ │ Comparaison  │ │   Prévisions     │
│  (Wizard)    │ │  (Wizard)    │ │   (Wizard)       │
└──────────────┘ └──────────────┘ └──────────────────┘
       │
       ▼
┌──────────────────────────────────────────────┐
│         Analyse Détaillée (Wizard)           │
│   Croisement Analytique × Comptable × Poste  │
└──────────────────────────────────────────────┘
       │
       ▼
┌──────────────────────────────────────────────┐
│  Révisions (Persistant) + Notifications      │
└──────────────────────────────────────────────┘
```

### Pattern TransientModel

Les assistants (wizards) utilisent `models.TransientModel` pour :
- **Calculs à la volée** : les données sont recalculées à chaque action
- **Pas de persistance** : les enregistrements sont temporaires (supprimés automatiquement après quelques jours)
- **Performance** : évite de surcharger la base avec des données redondantes

---

## Structure des fichiers

```
gestion_budgetaire/
├── __init__.py                        # Point d'entrée module
├── __openerp__.py                     # Manifeste (métadonnées)
├── README.md                          # Documentation utilisateur
├── DEVELOPER_GUIDE.md                 # Ce fichier
├── USER_GUIDE.md                      # Guide utilisateur détaillé
│
├── security/                          # Droits d'accès
│   ├── budget_security.xml            # Groupes de sécurité
│   └── ir.model.access.csv            # Droits CRUD par modèle
│
├── models/                            # Logique métier (Python)
│   ├── __init__.py                    # Import des modèles
│   ├── budget_extended.py             # Extension crossovered.budget
│   ├── budget_dashboard.py            # Tableau de bord annuel
│   ├── budget_comparison.py           # Comparaison N vs Nc
│   ├── budget_forecast.py             # Prévisions et scénarios
│   ├── budget_detailed_analysis.py    # Analyse croisée
│   ├── budget_revision.py             # Révisions des lignes
│   └── budget_notification.py         # Notifications email
│
├── views/                             # Interfaces utilisateur (XML)
│   ├── assets.xml                     # Chargement JS/CSS
│   ├── budget_extended_view.xml       # Vue budget étendu
│   ├── budget_dashboard_view.xml      # Vue dashboard
│   ├── budget_comparison_view.xml     # Vue comparaison
│   ├── budget_forecast_view.xml       # Vue prévisions
│   ├── budget_detailed_analysis_view.xml
│   ├── budget_revision_views.xml
│   ├── budget_notification_views.xml
│   └── menus.xml                      # Structure des menus
│
├── data/                              # Données initiales
│   └── ir_cron_budget_notification.xml # Action programmée (cron)
│
└── static/                            # Assets front-end
    ├── description/
    │   └── README.txt                 # Description Odoo Apps
    └── src/
        ├── css/
        │   └── budget.css             # Styles personnalisés
        ├── js/
        │   └── chart.min.js           # Chart.js 2.9.4
        └── xml/
```

---

## Modèles et leur rôle

### 1. `budget_extended.py`

**Modèles :**
- `CrossoveredBudgetExtended` (inherit `crossovered.budget`)
- `crossovered_budget_lines_extension` (inherit `crossovered.budget.lines`)

**Rôle :**
- **Contrainte métier** : Un seul budget par année civile (1er janvier → 31 décembre)
- **Calculs en temps réel** : statut budget, taux de consommation, montants totaux
- **Optimisation** : méthode `_prac_amt` surcharge pour requêtes SQL groupées

**Points clés :**

```python
@api.model
def create(self, vals):
    # Vérifie qu'un budget n'existe pas déjà pour l'année
    date_from = vals.get('date_from')
    date_to = vals.get('date_to')
    if date_from and date_to:
        year = fields.Date.from_string(date_from).year
        budgets = self.search([
            ('date_from', '>=', '%s-01-01' % year),
            ('date_to', '<=', '%s-12-31' % year)
        ])
        if budgets:
            raise Warning(u"Un budget existe déjà pour l'année %s.")
```

**Champs calculés :**
- `total_planned_amount` : somme des montants planifiés (révisés si applicable)
- `total_practical_amount` : somme des montants réalisés
- `consumption_rate` : (réalisé / planifié) × 100
- `budget_status` : `normal | warning | critical | exceeded`

---

### 2. `budget_dashboard.py`

**Modèles :**
- `BudgetDashboard` (wizard principal)
- `BudgetDashboardLine` (lignes par poste)
- `BudgetDashboardAnalytic` (résumé analytique)
- `BudgetDashboardAccount` (résumé comptable)

**Rôle :**
- Tableau de bord budgétaire **par année**
- Filtres dynamiques : postes, comptes comptables, comptes analytiques
- Pagination sur les top-N analytiques et comptables
- Graphiques Chart.js (réalisé mensuel, top 10 analytiques/comptables)
- Export Excel complet

**Méthodes importantes :**

| Méthode | Description |
|---------|-------------|
| `_compute_dashboard_data()` | Point d'entrée : calcule tous les indicateurs |
| `_compute_totals()` | Calcule les totaux planifiés/réalisés et taux global |
| `_compute_budget_lines()` | Génère les lignes par poste budgétaire |
| `_compute_analytic_summary()` | Top-N comptes analytiques avec pagination |
| `_compute_account_summary()` | Top-N comptes comptables avec pagination |
| `_get_yearly_planned_amount()` | Proratise le planifié sur l'année si dates différentes |
| `_get_yearly_practical_amount()` | Récupère le réalisé avec cache optimisé |
| `_build_practical_cache_for_year()` | **Optimisation** : cache les montants réalisés en une seule requête |
| `export_dashboard_to_excel()` | Export 4 onglets : résumé, lignes, analytique, comptes |

**Optimisation majeure : Cache des montants réalisés**

Pour éviter des requêtes répétées par ligne budgétaire, le dashboard utilise un **cache d'agrégation** :

```python
def _build_practical_cache_for_year(self, budget):
    # Si toutes les lignes du budget partagent la même plage de dates,
    # une seule requête SQL groupe tous les comptes + analytiques
    rg = self.env['account.move.line'].read_group(
        domain,
        ['debit', 'credit', 'account_id', 'analytic_account_id'],
        ['account_id', 'analytic_account_id']
    )
    # Stocke dans self._bd_prac_cache
```

Résultat : **Gain de performance de 80-90%** pour un budget de 50+ lignes.

---

### 3. `budget_comparison.py`

**Modèles :**
- `BudgetComparison` (wizard principal)
- `BudgetComparisonLine` (lignes par poste)
- `BudgetComparisonAccountDetail` (détails par compte comptable)
- `BudgetComparisonAnalyticDetail` (détails par compte analytique)

**Rôle :**
- Compare **année N** vs **année de comparaison (Nc)** à date équivalente
- Calcule les écarts de taux de consommation (N - Nc)
- Filtre par postes et variation du taux (hausse/baisse)
- Export Excel avec 4 onglets

**Logique de comparaison :**

```python
# Année N : 2025 → période 1er janvier 2025 - 15 juin 2025
# Année Nc : 2024 → période 1er janvier 2024 - 15 juin 2024
# Compare le "réalisé à date" vs "planifié annuel"

def _compute_comparison(self):
    # 1. Trouve les budgets N et Nc
    budget_current = self._find_year_budget(year_current)
    budget_compare = self._find_year_budget(year_compare)
    
    # 2. Agrège par poste (planifié annuel vs réalisé à date)
    for post in budget.crossovered_budget_line:
        planned_current = sum(lignes planifiées pour l'année)
        practical_current = sum(écritures du 01/01 à date_reference)
        percent_current = (practical / planned) * 100
    
    # 3. Calcule l'écart de taux
    difference_percent = percent_current - percent_compare
```

**Optimisation : Requêtes groupées par poste**

Les méthodes `_compute_account_details()` et `_compute_analytic_details()` utilisent des **read_group** massifs pour éviter les N+1 queries :

```python
# Mauvais (N queries)
for line in budget_lines:
    for account in line.account_ids:
        amount = _get_realized_for_account(account)  # ❌ 1 requête SQL

# Bon (1 query)
all_accounts = [acc.id for line in budget_lines for acc in line.account_ids]
rg = aal.read_group(domain + [('general_account_id', 'in', all_accounts)], ...)
# Puis dispatch par (poste, compte)
```

---

### 4. `budget_forecast.py`

**Modèles :**
- `BudgetForecastEstimation` (prévision historique)
- `BudgetForecastScenario` (scénarios personnalisés)
- Lignes et détails associés

**Rôle :**
- **Estimation** : prévoit la fin d'année basée sur la **croissance historique** (3 ans)
- **Scénarios** : teste des hypothèses (projection linéaire, taux personnalisé)
- Export Excel avec méthode de calcul expliquée

**Formules de calcul :**

#### 1. Prévision Historique

```python
# Taux de croissance moyen sur 3 ans
growth_rates = []
for i in range(3):
    year_n = realized[year_current - i]
    year_n1 = realized[year_current - i - 1]
    growth_rates.append(((year_n - year_n1) / year_n1) * 100)

average_growth_rate = sum(growth_rates) / len(growth_rates)

# Estimation fin d'année
daily_average = realized_to_date / days_elapsed
estimated = daily_average * days_in_year * (1 + growth_rate/100)
```

#### 2. Scénario Personnalisé

```python
# Projection linéaire de base
linear_projection = realized_to_date * (365 / days_elapsed)

# Application du taux d'ajustement
if method == 'custom':
    estimation = linear_projection * (1 + custom_rate/100)
    # custom_rate = +15% → hausse de 15%
    # custom_rate = -8%  → baisse de 8%
```

---

### 5. `budget_detailed_analysis.py`

**Modèles :**
- `BudgetDetailedAnalysis` (wizard)
- `BudgetDetailedAnalysisLine` (lignes croisées)

**Rôle :**
- Analyse **Analytique × Comptable × Poste Budgétaire**
- Source de données : `account.analytic.line` (priorité) ou `account.move.line` (fallback)
- Calcul des pourcentages relatifs
- Export Excel avec 4 colonnes supplémentaires : codes/descriptions postes

**Stratégie de requêtage en cascade :**

```python
def _get_detailed_analysis_data(self):
    # 1. Essai : account.analytic.line (champ general_account_id)
    rg = self.env['account.analytic.line'].read_group(
        domain,
        ['amount', 'account_id', 'general_account_id'],
        ['account_id', 'general_account_id']
    )
    
    # 2. Fallback : account.move.line (champ analytic_account_id)
    if not rg:
        rg = self.env['account.move.line'].read_group(...)
    
    # 3. Fallback SQL : requête brute (cas extrême)
    if not rg:
        cr.execute("SELECT account_id, general_account_id, SUM(amount) ...")
    
    return detail_data
```

**Calcul des pourcentages :**

```python
# Pour chaque croisement (Analytique, Comptable)
totals_by_analytic[analytic_id] += abs(amount)
totals_by_account[account_id] += abs(amount)

# Pourcentage relatif
percentage_analytic = (amount / total_analytique) * 100
percentage_account = (amount / total_comptable) * 100
```

---

### 6. `budget_revision.py`

**Modèles :**
- `BudgetLineRevision` (historique des révisions)
- `CrossoveredBudgetLinesRevisionMixin` (extension lignes)

**Rôle :**
- Traçabilité des modifications du planifié
- Calcul automatique des écarts (delta vs initial)
- Sauvegarde du montant initial à la première révision

**Workflow de révision :**

```python
# Création d'une révision
revision = BudgetLineRevision.create({
    'line_id': line.id,
    'amount_new': 12000.0,
    'reason': "Ajustement suite à..."
})

# Mise à jour automatique de la ligne
line.revised_planned_amount  # Retourne 12000.0 (dernier montant révisé)
line.planned_delta           # Écart vs initial
line.revision_count          # Nombre de révisions
```

**Champs calculés (`compute`) :**

```python
@api.depends('planned_amount', 'revision_ids.amount_new', 'revision_ids.date')
def _compute_revised_amount(self):
    # Cherche la dernière révision par date
    last_rev = self.env['budget.line.revision'].search(
        [('line_id', '=', self.id)],
        limit=1, order='date desc, id desc'
    )
    self.revised_planned_amount = last_rev.amount_new or self.planned_amount
    self.planned_delta = revised - self.initial_planned_amount
```

---

### 7. `budget_notification.py`

**Modèles :**
- `BudgetNotificationSetting` (paramétrage par budget)
- `BudgetNotificationThreshold` (seuils de notification)
- `BudgetNotificationLog` (journal d'envoi)

**Rôle :**
- Notifications email automatiques sur dépassement de seuils
- Envoi unique par seuil (idempotence via log)
- Bouton d'envoi manuel pour tests
- Action programmée (cron) quotidienne

**Configuration d'une notification :**

1. **Paramétrage** : 1 par budget
   - `receive_notif` : activation on/off
   - `notify_scope` : budget global, postes, ou les deux
   - `recipient_partner_ids` : contacts Odoo
   - `extra_emails` : emails additionnels

2. **Seuils** : multiples par paramétrage
   - `apply_to` : budget ou ligne
   - `percent` : taux de consommation (ex. 75%, 90%, 100%)
   - `budget_post_id` : poste spécifique (optionnel)

3. **Journal** : enregistrement de chaque envoi
   - Contrainte unique : `(setting, threshold, budget, line)` → empêche les doublons

**Logique d'évaluation :**

```python
def _run_notifications(self, force=False):
    for setting in self:
        # 1. Évalue les seuils budget global
        stats = self._compute_budget_consumption(budget)
        if stats['rate'] >= threshold.percent:
            if not Log.exists_for(threshold, budget):
                budget_hits.append((threshold, stats))
        
        # 2. Évalue les seuils par poste
        for line in budget.crossovered_budget_line:
            planned, practical, rate = self._compute_line_consumption(line)
            if rate >= threshold.percent:
                if not Log.exists_for(threshold, budget, line):
                    line_hits.append((threshold, line, ...))
        
        # 3. Génère et envoie l'email HTML
        mail = Mail.create({
            'subject': "Notification budget — ...",
            'body_html': rendered_html,
            'email_to': ','.join(recipients)
        })
        mail.send()
        
        # 4. Enregistre les logs
        for hit in budget_hits + line_hits:
            Log.create({...})
```

**Email HTML généré :**
- Tableau budget global (si seuil atteint)
- Tableau postes budgétaires avec liens Odoo
- Footer automatique

---

## Règles de gestion métier

### Vue d'ensemble des règles de gestion

Le module **Gestion Budgétaire Avancée** applique des règles de gestion strictes pour garantir la cohérence et l'intégrité des données budgétaires. Ces règles sont fondamentales au bon fonctionnement du système.

#### Règles métier principales

| # | Règle | Description |
|---|-------|-------------|
| **R1** | **1 budget par année** | Un seul budget est autorisé par année civile |
| **R2** | **Période budget : 01/01 au 31/12** | Chaque budget couvre obligatoirement l'année civile complète du 1er janvier au 31 décembre |
| **R3** | **1 ligne de budget par poste budgétaire** | Une seule ligne de budget est autorisée par poste budgétaire dans un budget donné |
| **R4** | **Période ligne budget = période année** | Les lignes de budget héritent automatiquement des dates du budget (01/01 au 31/12) |
| **R5** | **1 paramétrage de notification par budget** | Un seul paramétrage de notification est autorisé par budget |

### Règles de base (contraintes strictes)

Ces règles sont **appliquées automatiquement** par le système via des `@api.constrains` et des validations dans les méthodes `create()`.

| Règle | Description | Implémentation | Message d'erreur |
|-------|-------------|----------------|------------------|
| **1 budget = 1 année** | Un seul budget par année civile | `budget_extended.py` : contrainte dans `create()` | "Un budget existe déjà pour l'année 2025" |
| **Dates budget = 01/01 → 31/12** | Le budget doit couvrir l'année civile complète (1er janvier au 31 décembre) | `@api.constrains('date_from', 'date_to')` dans `CrossoveredBudgetExtended` | "La date de début doit être le 1er janvier" |
| **Budget = année unique** | date_from et date_to doivent être de la même année | `@api.constrains('date_from', 'date_to')` dans `CrossoveredBudgetExtended` | "Le budget doit couvrir une seule année" |
| **1 ligne = 1 poste** | Une seule ligne par poste budgétaire dans un budget | Contrainte SQL unique + validation dans `create()` | "Une ligne de budget existe déjà pour le poste..." |
| **Montant ligne ≥ 0** | Le montant planifié ne peut pas être négatif | `@api.constrains('planned_amount')` | "Le montant planifié ne peut pas être négatif" |
| **Dates lignes = 01/01 → 31/12** | Les lignes doivent couvrir l'année complète (automatique) | `@api.constrains('date_from', 'date_to')` dans `crossovered_budget_lines_extension` | "La date de début de la ligne doit être le 1er janvier" |
| **Poste avec comptes** | Le poste budgétaire doit avoir au moins un compte comptable | `@api.constrains('general_budget_id')` | "Le poste budgétaire doit avoir au moins un compte comptable associé" |
| **Cohérence dates** | date_from < date_to | `@api.constrains('date_from', 'date_to')` | "La date de début doit être antérieure à la date de fin" |
| **Montant révision ≥ 0** | Le nouveau montant de révision ne peut pas être négatif | `@api.constrains('amount_new')` dans `BudgetLineRevision` | "Le montant de révision ne peut pas être négatif" |
| **Cohérence révision** | La ligne doit appartenir au budget sélectionné | `@api.constrains('line_id', 'budget_id')` | "La ligne de budget n'appartient pas au budget" |
| **Date révision valide** | La date doit être dans la période du budget | `@api.constrains('date', 'line_id')` | "La date de révision doit être comprise entre..." |
| **1 paramétrage notif par budget** | Un seul paramétrage de notification par budget | Contrainte SQL `uniq_setting_per_budget` dans `BudgetNotificationSetting` | "Un seul paramétrage de notification est autorisé par budget" |
| **Dates automatiques** | Les lignes héritent des dates du budget | `default_get()` et `_onchange_crossovered_budget_id()` | — |
| **Montant révisé prioritaire** | Si révisions existent, utiliser `revised_planned_amount` | `getattr(line, 'revised_planned_amount', line.planned_amount)` | — |
| **Cache invalidé par révision** | Recalculer dashboard après modification | `@api.depends('crossovered_budget_line.revised_planned_amount')` | — |

### Implémentation des contraintes

#### 1. Contrainte budget unique par année

```python
# models/budget_extended.py
class CrossoveredBudgetExtended(models.Model):
    _inherit = 'crossovered.budget'
    
    @api.model
    def create(self, vals):
        date_from = vals.get('date_from')
        date_to = vals.get('date_to')
        if date_from and date_to:
            year = fields.Date.from_string(date_from).year
            budgets = self.search([
                ('date_from', '>=', '%s-01-01' % year),
                ('date_to', '<=', '%s-12-31' % year)
            ])
            if budgets:
                raise Warning(u"Un budget existe déjà pour l'année %s. Impossible d'en créer un autre." % year)
        return super(CrossoveredBudgetExtended, self).create(vals)
```

#### 2. Contraintes de dates pour budget

```python
# models/budget_extended.py
@api.constrains('date_from', 'date_to')
def _check_annual_budget_dates(self):
    """Vérifier que le budget est annuel (1er janvier au 31 décembre)."""
    for budget in self:
        if budget.date_from and budget.date_to:
            date_from = fields.Date.from_string(budget.date_from)
            date_to = fields.Date.from_string(budget.date_to)
            
            # Vérification 1er janvier
            if date_from.month != 1 or date_from.day != 1:
                raise ValidationError(
                    u"La date de début du budget doit être le 1er janvier. "
                    u"Date actuelle: %s" % budget.date_from
                )
            
            # Vérification 31 décembre
            if date_to.month != 12 or date_to.day != 31:
                raise ValidationError(
                    u"La date de fin du budget doit être le 31 décembre. "
                    u"Date actuelle: %s" % budget.date_to
                )
            
            # Vérification même année
            if date_from.year != date_to.year:
                raise ValidationError(
                    u"Le budget doit couvrir une seule année. "
                    u"Dates actuelles: %s à %s" % (budget.date_from, budget.date_to)
                )
```

#### 3. Contrainte ligne unique par poste

```python
# models/budget_extended.py
class crossovered_budget_lines_extension(models.Model):
    _inherit = "crossovered.budget.lines"
    
    # Contrainte SQL pour garantir l'unicité au niveau base de données
    _sql_constraints = [
        ('unique_budget_post_per_budget', 
         'unique(crossovered_budget_id, general_budget_id)',
         u'Une seule ligne de budget est autorisée par poste budgétaire dans un budget !')
    ]
    
    @api.model
    def create(self, vals):
        # Vérification applicative avant création
        if vals.get('crossovered_budget_id') and vals.get('general_budget_id'):
            existing_line = self.search([
                ('crossovered_budget_id', '=', vals['crossovered_budget_id']),
                ('general_budget_id', '=', vals['general_budget_id'])
            ], limit=1)
            if existing_line:
                budget_post = self.env['account.budget.post'].browse(vals['general_budget_id'])
                raise ValidationError(
                    u"Une ligne de budget existe déjà pour le poste budgétaire '%s' dans ce budget. "
                    u"Vous ne pouvez avoir qu'une seule ligne par poste budgétaire." % (budget_post.name or '')
                )
        return super(crossovered_budget_lines_extension, self).create(vals)
```

#### 4. Contraintes montants et dates pour lignes

```python
# models/budget_extended.py
@api.constrains('planned_amount')
def _check_planned_amount(self):
    """Vérifier que le montant planifié n'est pas négatif."""
    for line in self:
        if line.planned_amount < 0:
            raise ValidationError(u"Le montant planifié ne peut pas être négatif.")

@api.constrains('general_budget_id')
def _check_budget_post_has_accounts(self):
    """Vérifier que le poste budgétaire a au moins un compte comptable associé."""
    for line in self:
        if line.general_budget_id and not line.general_budget_id.account_ids:
            raise ValidationError(
                u"Le poste budgétaire '%s' doit avoir au moins un compte comptable associé." 
                % (line.general_budget_id.name or '')
            )

@api.constrains('date_from', 'date_to')
def _check_dates(self):
    """Vérifier que les dates couvrent l'année entière."""
    for line in self:
        if line.date_from and line.date_to:
            if line.date_from > line.date_to:
                raise ValidationError(u"La date de début doit être antérieure à la date de fin.")
            
            date_from = fields.Date.from_string(line.date_from)
            date_to = fields.Date.from_string(line.date_to)
            
            if date_from.month != 1 or date_from.day != 1:
                raise ValidationError(
                    u"La date de début de la ligne de budget doit être le 1er janvier. "
                    u"Date actuelle: %s" % line.date_from
                )
            
            if date_to.month != 12 or date_to.day != 31:
                raise ValidationError(
                    u"La date de fin de la ligne de budget doit être le 31 décembre. "
                    u"Date actuelle: %s" % line.date_to
                )
            
            if date_from.year != date_to.year:
                raise ValidationError(
                    u"La ligne de budget doit couvrir une seule année. "
                    u"Dates actuelles: %s à %s" % (line.date_from, line.date_to)
                )
```

#### 5. Contraintes pour les révisions

```python
# models/budget_revision.py
@api.constrains('amount_new')
def _check_amount_new(self):
    """Vérifier que le nouveau montant n'est pas négatif."""
    for revision in self:
        if revision.amount_new < 0:
            raise ValidationError(u"Le montant de révision ne peut pas être négatif.")

@api.constrains('line_id', 'budget_id')
def _check_line_budget_coherence(self):
    """Vérifier que la ligne de budget appartient bien au budget sélectionné."""
    for revision in self:
        if revision.line_id and revision.budget_id:
            if revision.line_id.crossovered_budget_id.id != revision.budget_id.id:
                raise ValidationError(
                    u"La ligne de budget sélectionnée n'appartient pas au budget '%s'." 
                    % (revision.budget_id.name or '')
                )

@api.constrains('date', 'line_id')
def _check_revision_date(self):
    """Vérifier que la date de révision est dans la période du budget."""
    for revision in self:
        if revision.line_id and revision.date:
            budget = revision.line_id.crossovered_budget_id
            if budget and budget.date_from and budget.date_to:
                if revision.date < budget.date_from or revision.date > budget.date_to:
                    raise ValidationError(
                        u"La date de révision doit être comprise entre %s et %s (période du budget)." 
                        % (budget.date_from, budget.date_to)
                    )
```

#### 6. Contrainte pour les notifications (Règle R5)

```python
# models/budget_notification.py
class BudgetNotificationSetting(models.Model):
    _name = 'budget.notification.setting'
    _description = u"Paramètres de notifications budgétaires"

    # Contrainte SQL pour garantir l'unicité au niveau base de données
    _sql_constraints = [
        ('uniq_setting_per_budget', 'unique(budget_id)',
         u"Un seul paramétrage de notification est autorisé par budget."),
    ]
    
    budget_id = fields.Many2one('crossovered.budget', string='Budget ciblé', required=True,
                                help=u"Obligatoire. Paramétrage spécifique à un budget (1 paramétrage par budget).")
    
    @api.constrains('receive_notif', 'threshold_ids', 'recipient_partner_ids', 'extra_emails', 'budget_id')
    def _check_configuration(self):
        """Vérifier la cohérence de la configuration de notification."""
        for rec in self:
            if not rec.budget_id:
                raise Warning(u"Veuillez sélectionner un budget pour ce paramétrage.")
            if rec.receive_notif:
                if not rec.threshold_ids:
                    raise Warning(u"Ajoutez au moins un seuil pour activer les notifications.")
                recipients = rec._collect_recipients()
                if not recipients:
                    raise Warning(u"Aucun destinataire: ajoutez des contacts ou des emails.")
```

**Note :** La règle R5 garantit qu'un budget ne peut avoir qu'un seul paramétrage de notification, évitant ainsi les envois multiples et les conflits de configuration.

### Justification métier des règles de gestion

Chaque règle de gestion a été définie pour répondre à un besoin métier précis :

| Règle | Justification métier | Impact technique |
|-------|---------------------|------------------|
| **R1 : 1 budget par année** | - Évite les doublons et les incohérences<br>- Simplifie le pilotage annuel<br>- Garantit une source unique de vérité | - Contrainte `create()` au niveau applicatif<br>- Recherche de budgets existants pour l'année<br>- Message d'erreur explicite |
| **R2 : Période 01/01-31/12** | - Facilite les comparaisons inter-annuelles (N vs N-1)<br>- Aligne sur l'exercice comptable standard<br>- Simplifie les analyses et prévisions de fin d'année<br>- Cohérence avec les pratiques budgétaires | - Contrainte `@api.constrains` sur dates<br>- Validation stricte jour/mois/année<br>- Garantit la cohérence des analyses temporelles |
| **R3 : 1 ligne par poste** | - Évite les doublons de saisie<br>- Simplifie l'agrégation des données<br>- Facilite le suivi par poste budgétaire<br>- Permet d'utiliser les comptes analytiques pour la ventilation | - Contrainte SQL `unique(budget_id, poste_id)`<br>- Validation applicative dans `create()`<br>- Garantit l'intégrité au niveau base de données |
| **R4 : Dates lignes = dates budget** | - Cohérence automatique des périodes<br>- Réduit les erreurs de saisie<br>- Simplifie la création de lignes<br>- Garantit l'alignement avec la période budgétaire | - Pré-remplissage automatique via `default_get()`<br>- Validation via `@api.constrains`<br>- Synchronisation avec le budget parent |
| **R5 : 1 paramétrage par budget** | - Évite les envois multiples de notifications<br>- Centralise la configuration des alertes<br>- Simplifie la gestion des destinataires<br>- Garantit la cohérence des seuils | - Contrainte SQL `unique(budget_id)`<br>- Validation dans `@api.constrains`<br>- Empêche les configurations conflictuelles |

### Application pratique dans le code

#### Exemple 1 : Création d'un budget (R1 et R2)

```python
# ✅ BON : Budget valide pour 2025
budget_vals = {
    'name': 'Budget 2025',
    'date_from': '2025-01-01',
    'date_to': '2025-12-31'
}
budget = self.env['crossovered.budget'].create(budget_vals)

# ❌ MAUVAIS : Tentative de créer un second budget 2025
budget_vals_2 = {
    'name': 'Budget 2025 Bis',
    'date_from': '2025-01-01',
    'date_to': '2025-12-31'
}
# Erreur : "Un budget existe déjà pour l'année 2025"

# ❌ MAUVAIS : Dates hors période civile
budget_vals_3 = {
    'name': 'Budget 2025',
    'date_from': '2025-02-01',  # Pas le 1er janvier
    'date_to': '2025-12-31'
}
# Erreur : "La date de début du budget doit être le 1er janvier"
```

#### Exemple 2 : Création de lignes de budget (R3 et R4)

```python
# ✅ BON : Ligne avec poste unique
line_vals = {
    'crossovered_budget_id': budget.id,
    'general_budget_id': poste_salaires.id,
    'analytic_account_id': service_it.id,
    'planned_amount': 120000.0
    # date_from et date_to sont automatiquement remplies (R4)
}
line = self.env['crossovered.budget.lines'].create(line_vals)

# ✅ BON : Seconde ligne avec même poste mais analytique différent
line_vals_2 = {
    'crossovered_budget_id': budget.id,
    'general_budget_id': poste_salaires.id,  # Même poste
    'analytic_account_id': service_rh.id,     # Analytique différent → OK !
    'planned_amount': 80000.0
}
# Erreur : R3 interdit plusieurs lignes pour le même poste

# ❌ MAUVAIS : Même poste, même budget
# Pour distinguer, utilisez des comptes analytiques différents
# ou créez des postes budgétaires plus fins
```

#### Exemple 3 : Paramétrage des notifications (R5)

```python
# ✅ BON : Premier paramétrage pour un budget
notif_vals = {
    'name': 'Alertes Budget 2025',
    'budget_id': budget.id,
    'receive_notif': True,
    'notify_scope': 'both'
}
notif_setting = self.env['budget.notification.setting'].create(notif_vals)

# ❌ MAUVAIS : Tentative de créer un second paramétrage
notif_vals_2 = {
    'name': 'Alertes Budget 2025 Bis',
    'budget_id': budget.id,  # Même budget
    'receive_notif': True
}
# Erreur : "Un seul paramétrage de notification est autorisé par budget"
```

### Règles avancées

#### Proratisation des montants

Quand les dates d'une ligne budgétaire ne coïncident pas avec l'année civile :

```python
# Exemple : budget du 01/03/2025 au 30/11/2025, montant = 12000
# Année civile : 01/01/2025 au 31/12/2025

total_days = (budget_end - budget_start).days + 1  # 274 jours
year_days = (period_end - period_start).days + 1   # 274 jours (même chose ici)
ratio = year_days / total_days                     # 1.0
amount = planned * ratio                           # 12000
```

#### Conversion Débit/Crédit → Montant

```python
# account.move.line (débits et crédits séparés)
amount = (credit - debit)  # Positif = crédit (dépense)

# account.analytic.line (montant signé)
amount = -sum(amount)  # Inverser le signe pour avoir des dépenses positives
```

#### Filtrage des comptes de charges

Pour limiter aux comptes de classe 6 (charges) :

```python
# Option 1 : Domaine ORM
domain.append(('account_id.code', 'like', '6%'))

# Option 2 : Récupération puis filtrage
expense_accounts = self.env['account.account'].search([('code', 'like', '6%')])
domain.append(('account_id', 'in', expense_accounts.ids))
```

---

## Points d'extension

### 1. Ajouter un nouveau graphique

**Étape 1 : Créer le champ compute dans le modèle**

```python
# models/budget_dashboard.py
class BudgetDashboard(models.TransientModel):
    _inherit = 'budget.dashboard'
    
    chart_custom = fields.Text('Mon Graphique', compute='_compute_chart_custom')
    
    @api.depends('year', 'budget_id')
    def _compute_chart_custom(self):
        for rec in self:
            # Récupérer les données
            data = rec._get_custom_data()
            
            # Formater en JSON Chart.js
            rec.chart_custom = json.dumps({
                'type': 'bar',  # ou 'line', 'pie', 'doughnut'
                'data': {
                    'labels': ['Label 1', 'Label 2'],
                    'datasets': [{
                        'label': 'Mon Dataset',
                        'data': [123, 456],
                        'backgroundColor': '#1f77b4'
                    }]
                },
                'options': {
                    'responsive': True,
                    'title': {'display': True, 'text': 'Mon Titre'}
                }
            })
```

**Étape 2 : Ajouter le widget dans la vue XML**

```xml
<!-- views/budget_dashboard_view.xml -->
<field name="chart_custom" widget="budget_chart" nolabel="1" 
       style="height:400px;width:100%"/>
```

---

### 2. Ajouter un nouveau filtre

**Étape 1 : Créer le champ dans le wizard**

```python
# models/budget_dashboard.py
class BudgetDashboard(models.TransientModel):
    _inherit = 'budget.dashboard'
    
    filter_user_id = fields.Many2one('res.users', 'Filtrer par utilisateur')
    
    @api.onchange('filter_user_id')
    def _onchange_filter_user(self):
        self._compute_dashboard_data()
```

**Étape 2 : Appliquer le filtre dans les requêtes**

```python
def _get_move_line_domain(self, budget):
    domain = super()._get_move_line_domain(budget)
    if self.filter_user_id:
        domain.append(('create_uid', '=', self.filter_user_id.id))
    return domain
```

**Étape 3 : Ajouter dans la vue**

```xml
<field name="filter_user_id" domain="[('active', '=', True)]"/>
```

---

### 3. Personnaliser les emails de notification

**Méthode 1 : Modifier le template HTML dans le code**

```python
# models/budget_notification.py
def _run_notifications(self, force=False):
    # ...
    
    # Personnaliser le header
    company_logo = company.logo if company else None
    header = u"""
    <div style='text-align:center;padding:20px'>
        <img src='data:image/png;base64,%s' style='max-height:60px'/>
        <h2>%s</h2>
    </div>
    """ % (company_logo, subject)
    
    body_html = header + budget_block + lines_block + footer
```

**Méthode 2 : Utiliser un template Qweb**

```python
# 1. Créer le template views/email_template.xml
<template id="budget_notification_email">
    <div style="...">
        <t t-esc="subject"/>
        <!-- ... -->
    </div>
</template>

# 2. Rendre le template
body_html = self.env['ir.ui.view'].render_template(
    'gestion_budgetaire.budget_notification_email',
    {'subject': subject, 'budget': budget, ...}
)
```

---

### 4. Ajouter un nouvel export (PDF, CSV, etc.)

**Exemple : Export CSV**

```python
# models/budget_dashboard.py
import csv

@api.multi
def export_dashboard_to_csv(self):
    self.ensure_one()
    output = io.BytesIO()
    
    # Python 2 compatible
    writer = csv.writer(output)
    writer.writerow(['Poste', 'Planifié', 'Réalisé', 'Taux'])
    
    for line in self.budget_line_ids:
        writer.writerow([
            line.budget_position_id.name.encode('utf-8'),
            line.planned_amount,
            line.practical_amount,
            line.consumption_rate
        ])
    
    output.seek(0)
    file_data = output.read()
    
    attachment = self.env['ir.attachment'].create({
        'name': 'dashboard_%s.csv' % self.year,
        'datas': base64.b64encode(file_data),
        'datas_fname': 'dashboard_%s.csv' % self.year,
        'type': 'binary',
        'mimetype': 'text/csv'
    })
    
    return {
        'type': 'ir.actions.act_url',
        'url': '/web/binary/saveas?model=ir.attachment&field=datas&id=%s' % attachment.id,
        'target': 'self'
    }
```

---

## Optimisations et performances

### 1. Stratégie de cache (Dashboard)

**Problème :** Le calcul ligne par ligne du réalisé fait N requêtes SQL.

**Solution :** Si toutes les lignes partagent la même période, faire **1 seule requête groupée** :

```python
def _build_practical_cache_for_year(self, budget):
    # Vérifier l'uniformité des périodes
    line_periods = {(l.date_from, l.date_to) for l in budget.crossovered_budget_line}
    if len(line_periods) != 1:
        return  # Cache non applicable
    
    # Grouper par (account_id, analytic_account_id)
    rg = self.env['account.move.line'].read_group(
        domain,
        ['debit', 'credit', 'account_id', 'analytic_account_id'],
        ['account_id', 'analytic_account_id']
    )
    
    # Stocker dans un dict
    self._bd_prac_cache = {
        'by_account': {acc_id: amount, ...},
        'by_account_aa': {(acc_id, aa_id): amount, ...}
    }
```

**Utilisation :**

```python
def _get_yearly_practical_amount(self, budget_line):
    if hasattr(self, '_bd_prac_cache') and self._bd_prac_cache['active']:
        # Lookup dans le cache
        return self._bd_prac_cache['by_account'].get(account_id, 0.0)
    else:
        # Requête classique
        return self.env['account.move.line'].read_group(...)
```

**Gain mesuré :** 0.8s → 0.1s pour un budget de 60 lignes.

---

### 2. Index PostgreSQL recommandés

Pour accélérer les requêtes fréquentes :

```sql
-- account.move.line
CREATE INDEX idx_aml_date ON account_move_line(date);
CREATE INDEX idx_aml_account ON account_move_line(account_id);
CREATE INDEX idx_aml_analytic ON account_move_line(analytic_account_id);
CREATE INDEX idx_aml_date_account ON account_move_line(date, account_id);

-- account.analytic.line
CREATE INDEX idx_aal_date ON account_analytic_line(date);
CREATE INDEX idx_aal_account ON account_analytic_line(account_id);
CREATE INDEX idx_aal_general_account ON account_analytic_line(general_account_id);
CREATE INDEX idx_aal_date_account ON account_analytic_line(date, account_id, general_account_id);

-- crossovered.budget.lines
CREATE INDEX idx_cbl_budget ON crossovered_budget_lines(crossovered_budget_id);
CREATE INDEX idx_cbl_position ON crossovered_budget_lines(general_budget_id);
```

---

### 3. Éviter les N+1 queries

**Anti-pattern (N+1) :**

```python
# ❌ Mauvais
for line in budget.crossovered_budget_line:
    for account in line.general_budget_id.account_ids:
        amount = self._get_amount_for_account(account.id)  # N queries
```

**Bonne pratique (1 query) :**

```python
# ✅ Bon
all_account_ids = []
for line in budget.crossovered_budget_line:
    all_account_ids.extend([a.id for a in line.general_budget_id.account_ids])

# Une seule requête groupée
rg = self.env['account.move.line'].read_group(
    [('account_id', 'in', all_account_ids), ...],
    ['account_id', 'debit', 'credit'],
    ['account_id']
)

# Dispatcher les résultats
amounts_by_account = {r['account_id'][0]: r['credit'] - r['debit'] for r in rg}
```

---

### 4. Limiter la taille des résultats

**Pagination côté serveur :**

```python
# Limiter à 50 résultats
line_limit = 50
line_offset = 0

lines_data = sorted_data[line_offset:line_offset + line_limit]
```

**Pagination côté ORM :**

```python
lines = self.env['budget.line'].search(domain, limit=50, offset=0, order='amount desc')
```

---

## Développement de nouvelles fonctionnalités

### Workflow recommandé

1. **Analyse des besoins**
   - Identifier les données sources (account.move.line, account.analytic.line, etc.)
   - Définir les filtres et les agrégations nécessaires
   - Esquisser les vues (tree, form, graphiques)

2. **Création du modèle**
   - TransientModel pour les analyses temporaires
   - Model pour les données persistantes (historique, logs)
   - Définir les champs calculés (`@api.depends`)

3. **Logique métier**
   - Méthodes privées pour les calculs (`_compute_...`)
   - Méthodes publiques pour les actions boutons (`action_...`)
   - Optimiser avec `read_group` au lieu de boucles

4. **Interface utilisateur**
   - Vue form avec sections (`<group>`, `<page>`)
   - Boutons d'action (`<button>`)
   - Widgets spécialisés (`widget="budget_chart"`)

5. **Tests et débogage**
   - Activer le mode développeur
   - Utiliser `_logger.info()` pour tracer l'exécution
   - Tester avec différents volumes de données

6. **Documentation**
   - Docstrings Python
   - Commentaires XML
   - Mise à jour du README.md et DEVELOPER_GUIDE.md

---

### Exemple : Créer une analyse par trimestre

**Étape 1 : Modèle**

```python
# models/budget_quarterly_analysis.py
# -*- coding: utf-8 -*-
from openerp import models, fields, api
from datetime import datetime
import calendar

class BudgetQuarterlyAnalysis(models.TransientModel):
    _name = 'budget.quarterly.analysis'
    _description = 'Analyse Trimestrielle Budget'
    
    year = fields.Integer('Année', required=True, default=lambda self: datetime.now().year)
    budget_id = fields.Many2one('crossovered.budget', 'Budget', readonly=True)
    line_ids = fields.One2many('budget.quarterly.analysis.line', 'analysis_id', 'Lignes')
    
    @api.onchange('year')
    def _onchange_year(self):
        self._compute_quarterly_data()
    
    @api.multi
    def _compute_quarterly_data(self):
        for rec in self:
            # Trouver le budget de l'année
            budget = self.env['crossovered.budget'].search([
                ('date_from', '>=', '%s-01-01' % rec.year),
                ('date_to', '<=', '%s-12-31' % rec.year)
            ], limit=1)
            rec.budget_id = budget
            
            if not budget:
                continue
            
            # Calculer par trimestre
            quarters = [
                ('Q1', 1, 3),   # Janvier - Mars
                ('Q2', 4, 6),   # Avril - Juin
                ('Q3', 7, 9),   # Juillet - Septembre
                ('Q4', 10, 12)  # Octobre - Décembre
            ]
            
            lines_vals = []
            for quarter_name, start_month, end_month in quarters:
                # Date de début et fin du trimestre
                start_date = datetime(rec.year, start_month, 1).date()
                _, last_day = calendar.monthrange(rec.year, end_month)
                end_date = datetime(rec.year, end_month, last_day).date()
                
                # Calculer le réalisé du trimestre
                amount = rec._get_realized_for_period(budget, start_date, end_date)
                
                lines_vals.append((0, 0, {
                    'analysis_id': rec.id,
                    'quarter': quarter_name,
                    'date_from': start_date,
                    'date_to': end_date,
                    'amount': amount
                }))
            
            rec.line_ids = lines_vals
    
    def _get_realized_for_period(self, budget, date_from, date_to):
        account_ids = []
        for line in budget.crossovered_budget_line:
            account_ids.extend([a.id for a in line.general_budget_id.account_ids])
        
        domain = [
            ('account_id', 'in', account_ids),
            ('date', '>=', fields.Date.to_string(date_from)),
            ('date', '<=', fields.Date.to_string(date_to))
        ]
        
        rg = self.env['account.move.line'].read_group(
            domain,
            ['debit', 'credit'],
            []
        )
        
        if not rg:
            return 0.0
        
        return sum([(r.get('credit', 0.0) - r.get('debit', 0.0)) for r in rg])

class BudgetQuarterlyAnalysisLine(models.TransientModel):
    _name = 'budget.quarterly.analysis.line'
    _description = 'Ligne Analyse Trimestrielle'
    
    analysis_id = fields.Many2one('budget.quarterly.analysis', 'Analyse')
    quarter = fields.Char('Trimestre')
    date_from = fields.Date('Date début')
    date_to = fields.Date('Date fin')
    amount = fields.Float('Montant réalisé')
```

**Étape 2 : Vue**

```xml
<!-- views/budget_quarterly_analysis_view.xml -->
<?xml version="1.0" encoding="utf-8"?>
<openerp>
    <data>
        <record id="view_budget_quarterly_analysis_form" model="ir.ui.view">
            <field name="name">budget.quarterly.analysis.form</field>
            <field name="model">budget.quarterly.analysis</field>
            <field name="arch" type="xml">
                <form string="Analyse Trimestrielle">
                    <sheet>
                        <group>
                            <field name="year"/>
                            <field name="budget_id" readonly="1"/>
                        </group>
                        <notebook>
                            <page string="Résultats par trimestre">
                                <field name="line_ids">
                                    <tree>
                                        <field name="quarter"/>
                                        <field name="date_from"/>
                                        <field name="date_to"/>
                                        <field name="amount" sum="Total"/>
                                    </tree>
                                </field>
                            </page>
                        </notebook>
                    </sheet>
                </form>
            </field>
        </record>
        
        <record id="action_budget_quarterly_analysis" model="ir.actions.act_window">
            <field name="name">Analyse Trimestrielle</field>
            <field name="res_model">budget.quarterly.analysis</field>
            <field name="view_type">form</field>
            <field name="view_mode">form</field>
            <field name="target">current</field>
        </record>
    </data>
</openerp>
```

**Étape 3 : Import et menu**

```python
# models/__init__.py
import budget_quarterly_analysis
```

```xml
<!-- views/menus.xml -->
<menuitem id="menu_budget_quarterly_analysis"
          name="Analyse Trimestrielle"
          parent="account_budget.menu_budget"
          action="action_budget_quarterly_analysis"
          sequence="30"/>
```

---

## Débogage et tests

### 1. Activer le mode debug

```bash
# URL
http://localhost:8069/web?debug=1

# Ou dans l'interface : Paramètres → Activer le mode développeur
```

### 2. Logs Python

```python
import logging
_logger = logging.getLogger(__name__)

class MyModel(models.Model):
    _name = 'my.model'
    
    def my_method(self):
        _logger.info("Début calcul...")
        _logger.debug("Valeur: %s", my_value)
        _logger.warning("Attention : %s", message)
        _logger.error("Erreur : %s", error)
```

**Visualiser les logs :**

```bash
# Fichier de log Odoo
tail -f /var/log/odoo/odoo-server.log

# Ou dans le terminal si lancé en console
python odoo.py --log-level=debug
```

---

### 3. Tests unitaires (optionnel)

```python
# tests/__init__.py
from . import test_budget_dashboard

# tests/test_budget_dashboard.py
# -*- coding: utf-8 -*-
from openerp.tests.common import TransactionCase

class TestBudgetDashboard(TransactionCase):
    
    def setUp(self):
        super(TestBudgetDashboard, self).setUp()
        self.Budget = self.env['crossovered.budget']
        self.Dashboard = self.env['budget.dashboard']
    
    def test_compute_totals(self):
        # Créer un budget de test
        budget = self.Budget.create({
            'name': 'Test Budget 2025',
            'date_from': '2025-01-01',
            'date_to': '2025-12-31',
        })
        
        # Créer le dashboard
        dashboard = self.Dashboard.create({'year': 2025})
        dashboard._compute_dashboard_data()
        
        # Vérifier les totaux
        self.assertTrue(dashboard.total_planned >= 0)
        self.assertTrue(dashboard.total_practical >= 0)
```

**Lancer les tests :**

```bash
python odoo.py -d my_database -u gestion_budgetaire --test-enable --stop-after-init
```

---

### 4. Profileur de performance

```python
import cProfile
import pstats

def profile_method(self):
    profiler = cProfile.Profile()
    profiler.enable()
    
    # Code à profiler
    self._compute_dashboard_data()
    
    profiler.disable()
    stats = pstats.Stats(profiler)
    stats.sort_stats('cumulative')
    stats.print_stats(20)  # Top 20 fonctions
```

---

### 5. Déboguer une requête SQL

```python
# Afficher la requête générée par l'ORM
domain = [('date', '>=', '2025-01-01')]
self.env['account.move.line']._where_calc(domain)

# Exécuter une requête brute avec logging
cr = self.env.cr
sql = "SELECT COUNT(*) FROM account_move_line WHERE date >= %s"
_logger.info("SQL: %s, params: %s", sql, ['2025-01-01'])
cr.execute(sql, ['2025-01-01'])
result = cr.fetchone()
```

---

## Bonnes pratiques

### 1. Conventions de nommage

| Élément | Convention | Exemple |
|---------|------------|---------|
| Modèle | `snake_case` | `budget_dashboard` |
| Champ | `snake_case` | `total_planned_amount` |
| Méthode publique | `action_` ou `compute_` | `action_compute()` |
| Méthode privée | `_prefixe` | `_get_yearly_data()` |
| Vue XML | `view_<model>_<type>` | `view_budget_dashboard_form` |
| Menu XML | `menu_<nom>` | `menu_budget_dashboard` |
| Action XML | `action_<nom>` | `action_budget_dashboard` |

---

### 2. Gestion des erreurs

```python
from openerp.exceptions import Warning, ValidationError

class MyModel(models.Model):
    
    @api.multi
    def my_method(self):
        if not self.field_required:
            raise Warning(u"Le champ X est obligatoire.")
        
        try:
            result = self._risky_operation()
        except Exception as e:
            _logger.error("Erreur dans my_method: %s", e)
            raise Warning(u"Une erreur est survenue : %s" % e)
        
        return result
    
    @api.constrains('field_name')
    def _check_field(self):
        for rec in self:
            if rec.field_name < 0:
                raise ValidationError(u"La valeur doit être positive.")
```

---

### 3. Encodage Unicode (Python 2)

```python
# Toujours préfixer les chaînes Unicode avec u""
message = u"Budget dépassé de 15%"

# Encoder pour l'affichage console
print message.encode('utf-8')

# Décoder les entrées
user_input = some_string.decode('utf-8')
```

---

### 4. Sécurité ORM

```python
# ✅ Bon : utiliser l'ORM
records = self.env['my.model'].search([('id', 'in', ids)])

# ❌ Mauvais : SQL brut avec interpolation
cr.execute("SELECT * FROM my_model WHERE id IN (%s)" % ','.join(map(str, ids)))

# ✅ Bon : SQL brut avec paramètres
cr.execute("SELECT * FROM my_model WHERE id = ANY(%s)", (ids,))
```

---

### 5. Gestion des droits d'accès

Le module implémente un système de sécurité à 3 niveaux :

#### Groupes de sécurité (`security/budget_security.xml`)

```xml
<!-- Catégorie de module -->
<record id="module_category_budget_management" model="ir.module.category">
    <field name="name">Gestion Budgétaire</field>
    <field name="sequence">15</field>
</record>

<!-- Utilisateur : Lecture seule -->
<record id="group_budget_user" model="res.groups">
    <field name="name">Utilisateur Budget</field>
    <field name="category_id" ref="module_category_budget_management"/>
    <field name="comment">Peut consulter les budgets et analyses</field>
</record>

<!-- Manager : Création et modification -->
<record id="group_budget_manager" model="res.groups">
    <field name="name">Manager Budget</field>
    <field name="implied_ids" eval="[(4, ref('group_budget_user'))]"/>
    <field name="comment">Peut créer et modifier des budgets, pas supprimer</field>
</record>

<!-- Administrateur : Tous les droits -->
<record id="group_budget_admin" model="res.groups">
    <field name="name">Administrateur Budget</field>
    <field name="implied_ids" eval="[(4, ref('group_budget_manager'))]"/>
    <field name="comment">Tous les droits incluant la suppression</field>
</record>
```

#### Droits CRUD par modèle (`security/ir.model.access.csv`)

```csv
id,name,model_id:id,group_id:id,perm_read,perm_write,perm_create,perm_unlink
access_crossovered_budget_admin,crossovered.budget.admin,account_budget.model_crossovered_budget,group_budget_admin,1,1,1,1
access_crossovered_budget_manager,crossovered.budget.manager,account_budget.model_crossovered_budget,group_budget_manager,1,1,1,0
access_crossovered_budget_user,crossovered.budget.user,account_budget.model_crossovered_budget,group_budget_user,1,0,0,0
```

**Matrice des droits :**

| Groupe | Lecture | Écriture | Création | Suppression |
|--------|---------|----------|----------|-------------|
| Utilisateur | ✅ | ❌ | ❌ | ❌ |
| Manager | ✅ | ✅ | ✅ | ❌ |
| Administrateur | ✅ | ✅ | ✅ | ✅ |

#### Règles d'enregistrement (record rules) - Optionnel

Pour limiter l'accès aux budgets créés par l'utilisateur :

```xml
<!-- security/budget_security.xml -->
<record id="rule_budget_user_own" model="ir.rule">
    <field name="name">Budget: Utilisateur voit ses propres budgets</field>
    <field name="model_id" ref="account_budget.model_crossovered_budget"/>
    <field name="domain_force">[('create_uid', '=', user.id)]</field>
    <field name="groups" eval="[(4, ref('group_budget_user'))]"/>
</record>
```

---

### 6. Traductions

```python
# Dans le code Python
from openerp.tools.translate import _

message = _("Budget exceeded by %s%%") % rate

# Générer le fichier .pot
python odoo.py -d my_db -u gestion_budgetaire --i18n-export=gestion_budgetaire.pot

# Traduire dans i18n/fr.po
msgid "Budget exceeded by %s%%"
msgstr "Budget dépassé de %s%%"
```

---

### 7. Documenter le code

```python
class BudgetDashboard(models.TransientModel):
    """
    Tableau de bord budgétaire annuel offrant une vue consolidée des budgets
    avec indicateurs clés, graphiques et exports Excel.
    
    Fonctionnalités:
    - KPIs: total planifié/réalisé, taux de consommation, statut
    - Filtres: postes budgétaires, comptes comptables/analytiques
    - Graphiques: réalisé mensuel (N vs N-1), top 10 analytiques/comptables
    - Pagination: top-N configurable sur analytiques et comptables
    - Export: 4 onglets Excel (résumé, lignes, analytiques, comptables)
    
    Optimisations:
    - Cache d'agrégation pour les montants réalisés (gain 80-90%)
    - Read_group au lieu de boucles pour minimiser les requêtes SQL
    """
    _name = 'budget.dashboard'
    
    def _compute_dashboard_data(self):
        """
        Point d'entrée principal : calcule tous les indicateurs du dashboard.
        
        Workflow:
        1. Recherche du budget de l'année sélectionnée
        2. Calcul des totaux (planifié, réalisé, taux, statut)
        3. Génération des lignes par poste budgétaire
        4. Calcul du top-N analytique avec pagination
        5. Calcul du top-N comptable avec pagination
        
        Note: Utilise _build_practical_cache_for_year() si applicable.
        """
        pass
```

---

## Conclusion

Ce guide couvre les aspects essentiels du développement sur le module **Gestion Budgétaire Avancée**. Pour toute question ou demande d'amélioration, consultez le code source ou contactez l'équipe de développement.

**Ressources complémentaires :**
- [REGLES_DE_GESTION.md](REGLES_DE_GESTION.md) — Document de référence des règles de gestion (R1-R5)
- [USER_GUIDE.md](USER_GUIDE.md) — Guide utilisateur détaillé
- [Documentation Odoo 8](https://www.odoo.com/documentation/8.0/)
- [Chart.js Documentation](https://www.chartjs.org/docs/2.9.4/)
- [xlsxwriter Documentation](https://xlsxwriter.readthedocs.io/)

**Auteur :** mahery  
**Version module :** 8.0.1.0  
**Date dernière mise à jour :** 5 décembre 2025

---

## 📝 Changelog récent

### Version 8.0.1.0 (5 décembre 2025)

**Documentation :**
- ✅ Clarification et formalisation des règles de gestion (R1 à R5)
- ✅ Mise à jour complète du DEVELOPER_GUIDE.md avec références aux règles
- ✅ Mise à jour complète du USER_GUIDE.md avec références aux règles
- ✅ Ajout d'une section dédiée aux règles de gestion dans l'introduction
- ✅ Référencement systématique des règles dans toute la documentation

**Règles de gestion formalisées :**
- R1 : 1 budget par année
- R2 : Période budget obligatoire du 01/01 au 31/12
- R3 : 1 ligne de budget par poste budgétaire
- R4 : Période ligne budget = période année (automatique)
- R5 : 1 paramétrage de notification par budget

---

## 📝 Changelog précédent

### Version 8.0.1.0 (2 décembre 2025)

**Corrections :**
- ✅ Prévisions : Le "Réalisé estimé fin d'année" ne peut plus être inférieur au "Réalisé à ce jour"
- ✅ Labels uniformisés : "Réalisé estimé fin d'année" et "Restant estimé fin d'année" partout
- ✅ Export Excel : Correction des en-têtes pour cohérence avec l'interface
- ✅ Comptes comptables : Affichage corrigé dans l'export Excel (récupération directe des valeurs)
- ✅ Optimisation : Filtrage des comptes sans transactions dans les détails

**Nouvelles fonctionnalités :**
- ✅ Système de sécurité à 3 niveaux (Utilisateur, Manager, Administrateur)
- ✅ Groupes de sécurité avec héritage
- ✅ Droits CRUD par modèle configurables
- ✅ Documentation complète des droits d'accès

**Technique :**
- Ajout de `max()` dans `_estimate_year_end()` et `_calculate_scenario_value()`
- Ajout de filtrage `if realized == 0: continue` dans `_compute_account_details()`
- Clé unique étendue : `(post.id, account.id, analytic_account_id)`
- Fichiers : `security/budget_security.xml` et `security/ir.model.access.csv`

---

## Résumé des règles de gestion pour développeurs

Lors du développement de nouvelles fonctionnalités, **respectez toujours ces règles** :

### ✅ À faire

1. **Utiliser les montants révisés** : `getattr(line, 'revised_planned_amount', line.planned_amount)`
2. **Valider les montants** : Toujours vérifier ≥ 0 avant création/modification
3. **Respecter les dates** : 01/01 → 31/12 pour budgets et lignes
4. **Éviter les doublons** : Vérifier l'unicité budget/année et ligne/poste avant création
5. **Grouper les requêtes SQL** : Utiliser `read_group()` au lieu de boucles
6. **Logger les opérations critiques** : `_logger.info()` pour traçabilité
7. **Valider dans `create()` ET `@api.constrains`** : Double protection
8. **Gérer Unicode en Python 2** : Préfixer avec `u""` les chaînes françaises

### ❌ À éviter

1. **Ne pas contourner les contraintes** : Les règles sont là pour garantir la cohérence
2. **Ne pas modifier directement `planned_amount`** : Utiliser le système de révisions
3. **Ne pas créer de budgets hors année civile** : Respecter 01/01 → 31/12
4. **Ne pas faire de N+1 queries** : Toujours optimiser avec cache ou read_group
5. **Ne pas ignorer les erreurs silencieusement** : Toujours logger et lever des exceptions
6. **Ne pas oublier les traductions** : Utiliser `_()` pour les messages utilisateur
7. **Ne pas exposer de failles SQL** : Toujours paramétrer les requêtes
8. **Ne pas documenter insuffisamment** : Docstrings et commentaires essentiels
