{
    'name': "Gestion Budgétaire Avancée",
    'version': '8.0.1.0',
    'category': 'Accounting/Budget',
    'author': "mahery",
    'summary': "Pilotage budgétaire: dashboard annuel, analyses croisées, comparaisons, prévisions, notifications email sur seuils et exports Excel",
    'description': """
    Module de gestion budgétaire avancée pour Odoo 8.0, offrant des outils complets pour le pilotage et l'analyse des budgets annuels.

    Fonctionnalités principales:\n
    - Tableau de bord budgétaire par année (KPIs, listes, graphiques)
    - Analyse détaillée croisée Analytique × Comptable × Poste (export Excel)
    - Comparaison de budgets (année N vs année de comparaison à date, export Excel)
    - Prévisions budgétaires (réel à date, projection fin d’année) + scénarios avec taux d’ajustement
    - Révisions des lignes de budget (traçabilité du planifié révisé et des écarts)
    - Notifications email automatiques sur seuils (budget global et/ou postes),
      paramétrage par budget (seuils, destinataires, activation), envoi unique par seuil (journal),
      bouton d’envoi manuel pour tests et planification via action programmée (cron)

    Regles de gestion:\n
    R1 - 1 budget par annee : Un seul budget autorise par annee civile
    R2 - Periode budget : 01/01 au 31/12 (annee civile complete obligatoire)
    R3 - 1 ligne de budget par poste budgetaire dans un budget
    R4 - Periode ligne budget = periode annee (dates automatiques 01/01 au 31/12)
    R5 - 1 parametrage de notification par budget

    Technologies:\n
    - Python 2.7.2
    - Xml, Javascript,CSS

    Dependances:\n
    - XlsWriter (pour les exports Excel)
    - Chart.js 2.9.4 pour le rendu des graphiques
    """,
    'depends': ['base', 'mail', 'account', 'account_budget', 'analytic'],
    'data': [
        'security/budget_security.xml',
        'security/ir.model.access.csv',
        'views/assets.xml',
        'views/budget_extended_view.xml',
        'views/budget_dashboard_view.xml',
        'views/budget_detailed_analysis_view.xml',
        'views/budget_comparison_view.xml',
        'views/budget_forecast_view.xml',
        'views/budget_revision_views.xml',
        'views/budget_notification_views.xml',
        'views/menus.xml',
        'data/ir_cron_budget_notification.xml',
    ],
    'installable': True,
    'auto_install': False,
    'application': True,
    'images': ['static/description/icon.png'],
}