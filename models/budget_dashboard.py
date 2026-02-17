# -*- coding: utf-8 -*-
from openerp import models, fields, api
from openerp.tools import ustr
from datetime import datetime
import calendar
import base64
import io
import json
import locale


class BudgetDashboard(models.TransientModel):
    _name = 'budget.dashboard'
    _description = 'Dashboard Budget'
    
    year = fields.Integer('Année', default=lambda self: datetime.now().year, required=True)
    budget_id = fields.Many2one('crossovered.budget', 'Budget', readonly=True)
    budget_position_ids = fields.Many2many('account.budget.post', string='Postes budgétaires (filtre)')
    account_ids = fields.Many2many('account.account', string='Comptes comptables (filtre)')
    analytic_account_ids = fields.Many2many('account.analytic.account', string='Comptes analytiques (filtre)')
    account_limit = fields.Integer('Nb lignes comptes', default=10)
    account_offset = fields.Integer('Décalage comptes', default=0)
    analytic_limit = fields.Integer('Nb lignes analytiques', default=10)
    analytic_offset = fields.Integer('Décalage analytiques', default=0)
    top_analytic_limit = fields.Integer('Nb éléments top analytiques', default=10)
    top_account_limit = fields.Integer('Nb éléments top comptes', default=10)
    
    currency_id = fields.Many2one('res.currency', string='Devise', readonly=True, compute='_compute_currency')
    currency_symbol = fields.Char(string='Symbole Devise', readonly=True, compute='_compute_currency')
    
    total_planned = fields.Float('Total Planifié', readonly=True)
    total_practical = fields.Float('Total Réalisé', readonly=True)
    total_remaining = fields.Float('Total Restant', readonly=True)
    consumption_rate = fields.Float('Taux d\'utilisation (%)', readonly=True)
    consumption_progress = fields.Float('Progression (%)', readonly=True)
    
    total_planned_fmt = fields.Char('Total Planifié (formaté)', readonly=True, compute='_compute_formatted_amounts')
    total_practical_fmt = fields.Char('Total Réalisé (formaté)', readonly=True, compute='_compute_formatted_amounts')
    total_remaining_fmt = fields.Char('Total Restant (formaté)', readonly=True, compute='_compute_formatted_amounts')
    budget_status = fields.Selection([
        ('normal', 'Normal'),
        ('warning', 'Attention'), 
        ('critical', 'Critique'),
        ('exceeded', 'Dépassé')
    ], string='Statut', readonly=True)
    
    budget_line_ids = fields.One2many('budget.dashboard.line', 'dashboard_id', 'Lignes Budget')
    analytic_summary_ids = fields.One2many('budget.dashboard.analytic', 'dashboard_id', 'Résumé Analytique')
    account_summary_ids = fields.One2many('budget.dashboard.account', 'dashboard_id', 'Résumé Comptes')
    analytic_total_items = fields.Integer('Total analytiques', readonly=True)
    account_total_items = fields.Integer('Total comptes', readonly=True)
    analytic_page_info = fields.Char('Page analytiques', readonly=True)
    account_page_info = fields.Char('Page comptes', readonly=True)
    chart_realised_budget = fields.Text('Structure du Budget', compute='_compute_chart_monthly_realized_line')
    chart_analytic_donut = fields.Text('Graphique Analytique', compute='_compute_chart_analytic_top10_bar')
    chart_account_polar = fields.Text('Graphique Comptable', compute='_compute_chart_account_top10_bar')

    @api.depends('budget_id')
    def _compute_currency(self):
        """Récupérer la devise depuis le budget ou la société"""
        for rec in self:
            if rec.budget_id and rec.budget_id.company_id:
                rec.currency_id = rec.budget_id.company_id.currency_id
                rec.currency_symbol = rec.currency_id.symbol or rec.currency_id.name or ''
            else:
                company = self.env.user.company_id
                rec.currency_id = company.currency_id
                rec.currency_symbol = company.currency_id.symbol or company.currency_id.name or ''
    
    @api.depends('total_planned', 'total_practical', 'total_remaining', 'currency_symbol')
    def _compute_formatted_amounts(self):
        """Formater les montants au format français avec devise"""
        for rec in self:
            currency_symbol = rec.currency_symbol or ''
            rec.total_planned_fmt = rec._format_amount(rec.total_planned, currency_symbol)
            rec.total_practical_fmt = rec._format_amount(rec.total_practical, currency_symbol)
            rec.total_remaining_fmt = rec._format_amount(rec.total_remaining, currency_symbol)
    
    def _format_amount(self, amount, currency_symbol=''):
        """Formater un montant au format français (séparateur de milliers) avec devise"""
        try:
            formatted = u'{:,.2f}'.format(amount or 0.0).replace(',', ' ').replace('.', ',')
            if currency_symbol:
                return u'{} {}'.format(formatted, currency_symbol)
            return formatted
        except:
            return u'%.2f %s' % (amount or 0.0, currency_symbol)

    @api.depends('year', 'budget_id')
    def _compute_chart_monthly_realized_line(self):
        for rec in self:
            month_labels = [u'Jan', u'Fév', u'Mar', u'Avr', u'Mai', u'Juin', u'Juil', u'Aoû', u'Sep', u'Oct', u'Nov', u'Déc']
            year = rec.year or datetime.now().year
            year_prev = (year - 1)

            if rec.budget_id:
                current_series = rec._get_monthly_realized_series(year, rec.budget_id, ignore_filters=True, use_budget_dates=False)
                previous_series = rec._get_monthly_realized_series(year_prev, rec.budget_id, ignore_filters=True, use_budget_dates=False)
            else:
                current_series = [0.0] * 12
                previous_series = [0.0] * 12

            rec.chart_realised_budget = json.dumps({
                'type': 'line',
                'data': {
                    'labels': month_labels,
                    'datasets': [
                        {
                            'label': u'Réalisé %s' % year,
                            'data': current_series,
                            'borderColor': '#1f77b4',
                            'backgroundColor': 'rgba(31, 119, 180, 0.15)',
                            'fill': False,
                            'lineTension': 0.2,
                            'pointRadius': 3,
                        },
                        {
                            'label': u'Réalisé %s' % year_prev,
                            'data': previous_series,
                            'borderColor': '#ff7f0e',
                            'backgroundColor': 'rgba(255, 127, 14, 0.15)',
                            'fill': False,
                            'lineTension': 0.2,
                            'pointRadius': 3,
                        }
                    ]
                },
                'options': {
                    'responsive': True,
                    'title': {'display': True, 'text': u'Réalisé mensuel — %s vs %s' % (year, year_prev)},
                    'legend': {'position': 'bottom'},
                    'scales': {
                        'yAxes': [{'ticks': {'beginAtZero': True}}]
                    },
                    'tooltips': {
                        'mode': 'index',
                        'intersect': False
                    },
                    'hover': {
                        'mode': 'nearest',
                        'intersect': True
                    }
                }
            })

    def _get_monthly_realized_series(self, year, budget, ignore_filters=False, use_budget_dates=True):
        """Retourne une liste de 12 montants réalisés (positifs) par mois pour une année donnée,
        restreints aux comptes du budget et aux filtres éventuels (comptes / analytiques).
        """
        account_ids = set()
        budget_lines = budget.crossovered_budget_line
        if not ignore_filters and self.budget_position_ids:
            budget_lines = budget_lines.filtered(lambda l: l.general_budget_id.id in self.budget_position_ids.ids)
        for line in budget_lines:
            account_ids.update([acc.id for acc in line.general_budget_id.account_ids])

        if not account_ids:
            return [0.0] * 12

        year_start = datetime(year, 1, 1).date()
        year_end = datetime(year, 12, 31).date()

        if use_budget_dates:
            b_from = budget.date_from and datetime.strptime(budget.date_from, '%Y-%m-%d').date() or year_start
            b_to = budget.date_to and datetime.strptime(budget.date_to, '%Y-%m-%d').date() or year_end
            overall_from = max(year_start, b_from)
            overall_to = min(year_end, b_to)
        else:
            overall_from = year_start
            overall_to = year_end

        if overall_from > overall_to:
            return [0.0] * 12

        series = []
        AML = self.env['account.move.line']
        for m in range(1, 13):
            last_day = calendar.monthrange(year, m)[1]
            m_from = datetime(year, m, 1).date()
            m_to = datetime(year, m, last_day).date()

            sub_from = max(m_from, overall_from)
            sub_to = min(m_to, overall_to)

            if sub_from > sub_to:
                series.append(0.0)
                continue

            # Utiliser la période comptable au lieu de la date pour éviter les erreurs
            # quand une écriture est datée dans une mauvaise année
            cr = self.env.cr
            str_from = sub_from.strftime('%Y-%m-%d')
            str_to = sub_to.strftime('%Y-%m-%d')
            
            where_clauses = [
                "aml.account_id = ANY(%s)",
                "aa.code LIKE '6%%'",
                """(
                    (ap.date_start BETWEEN %s AND %s)
                    OR (ap.date_stop BETWEEN %s AND %s)
                    OR (ap.date_start <= %s AND ap.date_stop >= %s)
                )"""
            ]
            params = [list(account_ids), str_from, str_to, str_from, str_to, str_from, str_to]
            
            if not ignore_filters and self.account_ids:
                where_clauses.append("aml.account_id = ANY(%s)")
                params.append(self.account_ids.ids)
            if not ignore_filters and self.analytic_account_ids:
                where_clauses.append("aml.analytic_account_id = ANY(%s)")
                params.append(self.analytic_account_ids.ids)
            
            sql = """
                SELECT SUM(aml.credit - aml.debit) AS total
                FROM account_move_line aml
                JOIN account_account aa ON aml.account_id = aa.id
                LEFT JOIN account_period ap ON aml.period_id = ap.id
                WHERE %s
            """ % ' AND '.join(where_clauses)
            
            cr.execute(sql, params)
            result = cr.fetchone()
            total = result[0] if result and result[0] else 0.0
            series.append(abs(total or 0.0))

        return series

    @api.depends('year', 'budget_id', 'top_analytic_limit')
    def _compute_chart_analytic_top10_bar(self):
        for rec in self:
            data_full = rec._get_analytic_consumption_data(rec.budget_id, ignore_filters=True) if rec.budget_id else {}
            sorted_items = sorted(data_full.items(), key=lambda x: abs(x[1].get('amount') or 0.0), reverse=True)
            limit = max(rec.top_analytic_limit or 10, 1)
            top_items = sorted_items[:limit]
            aa_ids = [aid for aid, _ in top_items]
            aa_map = {a.id: a for a in rec.env['account.analytic.account'].browse(aa_ids)} if aa_ids else {}
            labels = [ (aa_map.get(aid) and aa_map[aid].name) or 'N/A' for aid, _ in top_items ]
            values = [ abs(d.get('amount') or 0.0) for _, d in top_items ]
            base_palette = ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd', '#8c564b', '#e377c2', '#7f7f7f', '#bcbd22', '#17becf']
            colors = [base_palette[i % len(base_palette)] for i in range(len(values))]
            rec.chart_analytic_donut = json.dumps({
                'type': 'bar',
                'data': {
                    'labels': labels,
                    'datasets': [{
                        'data': values,
                        'backgroundColor': colors,
                        'borderColor': colors,
                        'hoverBackgroundColor': colors
                    }]
                },
                'options': {
                    'responsive': True,
                    'title': {'display': True, 'text': u'Top %d — dépenses par compte analytique' % limit},
                    'legend': {'display': False},
                    'scales': {
                        'yAxes': [{'ticks': {'beginAtZero': True}}]
                    }
                }
            })

    @api.depends('year', 'budget_id', 'top_account_limit')
    def _compute_chart_account_top10_bar(self):
        for rec in self:
            data_full = rec._get_account_consumption_data(rec.budget_id, ignore_filters=True) if rec.budget_id else {}
            sorted_items = sorted(data_full.items(), key=lambda x: abs(x[1].get('amount') or 0.0), reverse=True)
            limit = max(rec.top_account_limit or 10, 1)
            top_items = sorted_items[:limit]
            acc_ids = [aid for aid, _ in top_items]
            acc_map = {a.id: a for a in rec.env['account.account'].browse(acc_ids)} if acc_ids else {}
            def acc_label(a):
                if not a:
                    return 'N/A'
                code = a.code or ''
                name = a.name or ''
                return (code + ' ' + name).strip() or 'N/A'
            labels = [ acc_label(acc_map.get(aid)) for aid, _ in top_items ]
            values = [ abs(d.get('amount') or 0.0) for _, d in top_items ]
            base_palette = ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd', '#8c564b', '#e377c2', '#7f7f7f', '#bcbd22', '#17becf']
            colors = [base_palette[i % len(base_palette)] for i in range(len(values))]
            rec.chart_account_polar = json.dumps({
                'type': 'bar',
                'data': {
                    'labels': labels,
                    'datasets': [{
                        'data': values,
                        'backgroundColor': colors,
                        'borderColor': colors,
                        'hoverBackgroundColor': colors
                    }]
                },
                'options': {
                    'responsive': True,
                    'title': {'display': True, 'text': u'Top %d — dépenses par compte comptable' % limit},
                    'legend': {'display': False},
                    'scales': {
                        'yAxes': [{'ticks': {'beginAtZero': True}}]
                    }
                }
            })
    
    @api.model
    def default_get(self, fields_list):
        result = super(BudgetDashboard, self).default_get(fields_list)
        result['year'] = datetime.now().year
        return result
    
    @api.model
    def create(self, values):
        """Calculer automatiquement les données à la création"""
        dashboard = super(BudgetDashboard, self).create(values)
        if dashboard.year:
            dashboard._compute_dashboard_data()
        return dashboard
    
    @api.onchange('year')
    def _onchange_year(self):
        """Mise à jour automatique des données quand l'année change"""
        if self.year:
            self.budget_id = False
            self.total_planned = 0
            self.total_practical = 0
            self.total_remaining = 0
            self.consumption_rate = 0
            self.consumption_progress = 0
            self.budget_status = 'normal'
            self.account_offset = 0
            self.analytic_offset = 0
            
            self.budget_line_ids = [(5, 0, 0)]  # Supprimer toutes les lignes
            self.analytic_summary_ids = [(5, 0, 0)]
            self.account_summary_ids = [(5, 0, 0)]
            
            self._compute_dashboard_data()

    @api.onchange('budget_position_ids', 'account_ids', 'analytic_account_ids', 'account_limit', 'analytic_limit', 'top_analytic_limit', 'top_account_limit')
    def _onchange_filters(self):
        self.account_offset = 0
        self.analytic_offset = 0
        self._compute_dashboard_data()
    
    @api.multi
    def _compute_dashboard_data(self):
        """Calculer toutes les données du dashboard pour l'année sélectionnée"""
        for dashboard in self:
            if not dashboard.year:
                continue
                
            year_start = '%s-01-01' % dashboard.year
            year_end = '%s-12-31' % dashboard.year
            
            budget = self.env['crossovered.budget'].search([
                ('date_from', '>=', year_start),
                ('date_to', '<=', year_end),
                ('state', 'in', ['draft', 'confirm', 'validate', 'done'])
            ], limit=1, order='date_from desc')
            
            if budget:
                dashboard.budget_id = budget.id
                dashboard._compute_totals()
                dashboard._compute_budget_lines()
                dashboard._compute_analytic_summary()
                dashboard._compute_account_summary()
            else:
                dashboard.budget_id = False
                dashboard.total_planned = 0
                dashboard.total_practical = 0
                dashboard.total_remaining = 0
                dashboard.consumption_rate = 0
                dashboard.consumption_progress = 0
                dashboard.budget_status = 'normal'
                
                dashboard.budget_line_ids = [(5, 0, 0)]
                dashboard.analytic_summary_ids = [(5, 0, 0)]
                dashboard.account_summary_ids = [(5, 0, 0)]
    
    @api.multi
    def _compute_totals(self):
        """Calculer les totaux pour l'année sélectionnée"""
        for dashboard in self:
            if dashboard.budget_id:
                budget = dashboard.budget_id
                total_planned = 0.0
                total_practical = 0.0
                budget_lines = budget.crossovered_budget_line
                if dashboard.budget_position_ids:
                    budget_lines = budget_lines.filtered(lambda l: l.general_budget_id.id in dashboard.budget_position_ids.ids)
                for line in budget_lines:
                    total_planned += dashboard._get_yearly_planned_amount(line)
                    total_practical += dashboard._get_yearly_practical_amount(line)
                
                dashboard.total_planned = total_planned
                dashboard.total_practical = abs(total_practical)
                dashboard.total_remaining = dashboard.total_planned - dashboard.total_practical
                
                if dashboard.total_planned != 0:
                    dashboard.consumption_rate = (dashboard.total_practical / dashboard.total_planned) * 100
                    dashboard.consumption_progress = abs(dashboard.consumption_rate)
                else:
                    dashboard.consumption_rate = 0
                    dashboard.consumption_progress = 0
                
                if dashboard.consumption_rate >= 100:
                    dashboard.budget_status = 'exceeded'
                elif dashboard.consumption_rate >= 90:
                    dashboard.budget_status = 'critical'
                elif dashboard.consumption_rate >= 75:
                    dashboard.budget_status = 'warning'
                else:
                    dashboard.budget_status = 'normal'
    
    @api.multi
    def _compute_budget_lines(self):
        """Calculer les lignes budgétaires pour l'année sélectionnée"""
        for dashboard in self:
            dashboard.budget_line_ids = [(5, 0, 0)]
            
            if dashboard.budget_id:
                lines_data = []
                budget_lines = dashboard.budget_id.crossovered_budget_line
                if dashboard.budget_position_ids:
                    budget_lines = budget_lines.filtered(lambda l: l.general_budget_id.id in dashboard.budget_position_ids.ids)

                for line in budget_lines:
                    planned_amount = dashboard._get_yearly_planned_amount(line)
                    practical_amount = abs(dashboard._get_yearly_practical_amount(line))
                    remaining_amount = planned_amount - practical_amount

                    consumption_rate = (practical_amount / planned_amount * 100.0) if planned_amount else 0.0

                    lines_data.append((0, 0, {
                        'dashboard_id': dashboard.id,
                        'budget_position_id': line.general_budget_id.id,
                        'planned_amount': planned_amount,
                        'practical_amount': practical_amount,
                        'remaining_amount': remaining_amount,
                        'consumption_rate': consumption_rate,
                    }))

                dashboard.budget_line_ids = lines_data
    
    @api.multi
    def _compute_analytic_summary(self):
        for dashboard in self:
            dashboard.analytic_summary_ids = [(5, 0, 0)]
            
            if dashboard.budget_id:
                analytic_data = self._get_analytic_consumption_data(dashboard.budget_id)
                summary_data = []
                sorted_items = sorted(analytic_data.items(), key=lambda x: abs(x[1].get('amount') or 0.0), reverse=True)
                total_items = len(sorted_items)
                start = max(dashboard.analytic_offset or 0, 0)
                limit = max(dashboard.analytic_limit or 10, 1)
                paged_items = sorted_items[start:start + limit]
                if total_items:
                    a = min(start + 1, total_items)
                    b = min(start + limit, total_items)
                    page_info = u"%d–%d / %d" % (a, b, total_items)
                else:
                    page_info = u"0 / 0"

                for analytic_id, data in paged_items:
                    summary_data.append((0, 0, {
                        'dashboard_id': dashboard.id,
                        'analytic_account_id': analytic_id,
                        'amount': abs(data['amount']),
                        'percentage': data['percentage'],
                    }))
                
                dashboard.analytic_summary_ids = summary_data
                dashboard.analytic_total_items = total_items
                dashboard.analytic_page_info = page_info
    
    @api.multi
    def _compute_account_summary(self):
        for dashboard in self:
            dashboard.account_summary_ids = [(5, 0, 0)]
            
            if dashboard.budget_id:
                account_data = self._get_account_consumption_data(dashboard.budget_id)
                summary_data = []
                sorted_items = sorted(account_data.items(), key=lambda x: abs(x[1].get('amount') or 0.0), reverse=True)
                total_items = len(sorted_items)
                start = max(dashboard.account_offset or 0, 0)
                limit = max(dashboard.account_limit or 10, 1)
                paged_items = sorted_items[start:start + limit]
                if total_items:
                    a = min(start + 1, total_items)
                    b = min(start + limit, total_items)
                    page_info = u"%d–%d / %d" % (a, b, total_items)
                else:
                    page_info = u"0 / 0"

                for account_id, data in paged_items:
                    summary_data.append((0, 0, {
                        'dashboard_id': dashboard.id,
                        'account_id': account_id,
                        'amount': abs(data['amount']),
                        'percentage': data['percentage'],
                    }))
                
                dashboard.account_summary_ids = summary_data
                dashboard.account_total_items = total_items
                dashboard.account_page_info = page_info
    
    def _get_analytic_consumption_data(self, budget, ignore_filters=False):
        """Récupère les données de consommation par compte analytique.
        Paramètres:
          - ignore_filters: si True, n'applique pas les sélections analytiques (export complet)
        """
        analytic_data = {}
        total_amount = 0.0

        domain = self._get_move_line_domain(budget, ignore_filters=ignore_filters)
        domain.append(('analytic_account_id', '!=', False))
        if not ignore_filters and self.analytic_account_ids:
            domain.append(('analytic_account_id', 'in', self.analytic_account_ids.ids))
        rg = self.env['account.move.line'].read_group(domain, ['debit', 'credit', 'analytic_account_id'], ['analytic_account_id'])
        for r in rg:
            analytic = r.get('analytic_account_id')
            if not analytic:
                continue
            analytic_id = analytic[0]
            amount = (r.get('credit', 0.0) or 0.0) - (r.get('debit', 0.0) or 0.0)
            analytic_data[analytic_id] = {
                'amount': amount,
                'percentage': 0.0,
            }
            total_amount += abs(amount)

        if total_amount:
            for analytic_id, data in analytic_data.items():
                data['percentage'] = abs((data['amount'] or 0.0) / total_amount * 100.0)

        return analytic_data
    
    def _get_account_consumption_data(self, budget, ignore_filters=False):
        """Récupère les données de consommation par compte comptable.
        Paramètres:
          - ignore_filters: si True, n'applique pas les sélections de comptes (export complet)
        """
        account_data = {}
        total_amount = 0.0

        domain = self._get_move_line_domain(budget, ignore_filters=ignore_filters)
        domain.append(('analytic_account_id', '!=', False))
        if not ignore_filters and self.account_ids:
            domain.append(('account_id', 'in', self.account_ids.ids))

        rg = self.env['account.move.line'].read_group(domain, ['debit', 'credit', 'account_id'], ['account_id'])
        for r in rg:
            acc = r.get('account_id')
            if not acc:
                continue
            account_id = acc[0]
            amount = (r.get('credit', 0.0) or 0.0) - (r.get('debit', 0.0) or 0.0)
            account_data[account_id] = {
                'amount': amount,
                'percentage': 0.0,
            }
            total_amount += abs(amount)

        if total_amount:
            for account_id, data in account_data.items():
                data['percentage'] = abs((data['amount'] or 0.0) / total_amount * 100.0)

        return account_data
    
    def _get_yearly_planned_amount(self, budget_line):
        """Calculer le montant planifié pour l'année sélectionnée """
        base_amount = getattr(budget_line, 'revised_planned_amount', budget_line.planned_amount)
        if not budget_line.date_from or not budget_line.date_to:
            return base_amount
            
        budget_start = fields.Date.from_string(budget_line.date_from)
        budget_end = fields.Date.from_string(budget_line.date_to)
        
        year_start = datetime.strptime('%s-01-01' % self.year, '%Y-%m-%d').date()
        year_end = datetime.strptime('%s-12-31' % self.year, '%Y-%m-%d').date()
        
        period_start = max(budget_start, year_start)
        period_end = min(budget_end, year_end)
        
        if period_start > period_end:
            return 0.0
            
        total_days = (budget_end - budget_start).days + 1
        year_days = (period_end - period_start).days + 1
        
        if total_days > 0:
            ratio = float(year_days) / float(total_days)
            return base_amount * ratio
        
        return base_amount
    
    def _get_yearly_practical_amount(self, budget_line):
        """Calculer le montant réalisé pour l'année sélectionnée"""
        account_ids = [acc.id for acc in budget_line.general_budget_id.account_ids]
        if not account_ids:
            return 0.0

        if not hasattr(self, '_bd_prac_cache_built'):
            self._build_practical_cache_for_year(budget_line.crossovered_budget_id)

        cache = getattr(self, '_bd_prac_cache', None)
        if cache and cache.get('active'):
            if budget_line.analytic_account_id:
                aa_id = budget_line.analytic_account_id.id
                total = 0.0
                for acc_id in account_ids:
                    total += cache['by_account_aa'].get((acc_id, aa_id), 0.0)
                return total
            else:
                return sum([cache['by_account'].get(acc_id, 0.0) for acc_id in account_ids])

        year_start = '%s-01-01' % self.year
        year_end = '%s-12-31' % self.year

        date_from = year_start
        date_to = year_end

        if budget_line.date_from:
            date_from = max(budget_line.date_from, year_start)
        if budget_line.date_to:
            date_to = min(budget_line.date_to, year_end)

        # Utiliser la période comptable au lieu de la date pour éviter les erreurs
        cr = self.env.cr
        if budget_line.analytic_account_id:
            sql = """
                SELECT SUM(aml.credit - aml.debit) AS total
                FROM account_move_line aml
                LEFT JOIN account_period ap ON aml.period_id = ap.id
                WHERE aml.account_id = ANY(%s)
                  AND aml.analytic_account_id = %s
                  AND (
                    (ap.date_start BETWEEN %s AND %s)
                    OR (ap.date_stop BETWEEN %s AND %s)
                    OR (ap.date_start <= %s AND ap.date_stop >= %s)
                  )
            """
            cr.execute(sql, (account_ids, budget_line.analytic_account_id.id, 
                           date_from, date_to, date_from, date_to, date_from, date_to))
        else:
            sql = """
                SELECT SUM(aml.credit - aml.debit) AS total
                FROM account_move_line aml
                LEFT JOIN account_period ap ON aml.period_id = ap.id
                WHERE aml.account_id = ANY(%s)
                  AND (
                    (ap.date_start BETWEEN %s AND %s)
                    OR (ap.date_stop BETWEEN %s AND %s)
                    OR (ap.date_start <= %s AND ap.date_stop >= %s)
                  )
            """
            cr.execute(sql, (account_ids, date_from, date_to, date_from, date_to, date_from, date_to))
        
        result = cr.fetchone()
        if not result or result[0] is None:
            return 0.0
            return 0.0
        return sum([(r.get('credit', 0.0) or 0.0) - (r.get('debit', 0.0) or 0.0) for r in rg])

    def _build_practical_cache_for_year(self, budget):
        """Construit un cache d'agrégation par comptes (et analytiques) pour l'année sélectionnée
        si toutes les lignes du budget partagent la même plage de dates après troncature à l'année.
        """
        self._bd_prac_cache_built = True
        self._bd_prac_cache = {'active': False}
        if not budget or not budget.crossovered_budget_line:
            return

        year_start = '%s-01-01' % self.year
        year_end = '%s-12-31' % self.year

        def slice_line_dates(line):
            d_from = line.date_from or year_start
            d_to = line.date_to or year_end
            d_from = max(d_from, year_start)
            d_to = min(d_to, year_end)
            return (d_from, d_to)

        line_periods = {slice_line_dates(l) for l in budget.crossovered_budget_line}
        if len(line_periods) != 1:
            return
        period_from, period_to = tuple(line_periods)[0]

        account_ids = set()
        budget_lines = budget.crossovered_budget_line
        if self.budget_position_ids:
            budget_lines = budget_lines.filtered(lambda l: l.general_budget_id.id in self.budget_position_ids.ids)
        for line in budget_lines:
            account_ids.update([a.id for a in line.general_budget_id.account_ids])

        if not account_ids:
            return

        # Utiliser la période comptable au lieu de la date pour éviter les erreurs
        cr = self.env.cr
        sql = """
            SELECT aml.account_id, aml.analytic_account_id, 
                   SUM(aml.credit - aml.debit) AS amount
            FROM account_move_line aml
            LEFT JOIN account_period ap ON aml.period_id = ap.id
            WHERE aml.account_id = ANY(%s)
              AND (
                (ap.date_start BETWEEN %s AND %s)
                OR (ap.date_stop BETWEEN %s AND %s)
                OR (ap.date_start <= %s AND ap.date_stop >= %s)
              )
            GROUP BY aml.account_id, aml.analytic_account_id
        """
        cr.execute(sql, (list(account_ids), period_from, period_to, 
                        period_from, period_to, period_from, period_to))
        rows = cr.fetchall() or []

        by_account = {}
        by_account_aa = {}
        for acc_id, aa_id, amount in rows:
            if not acc_id:
                continue
            by_account_aa[(acc_id, aa_id)] = by_account_aa.get((acc_id, aa_id), 0.0) + (amount or 0.0)
            by_account[acc_id] = by_account.get(acc_id, 0.0) + (amount or 0.0)

        self._bd_prac_cache = {
            'active': True,
            'by_account': by_account,
            'by_account_aa': by_account_aa,
            'period': (period_from, period_to),
        }
    
    def _get_move_line_domain(self, budget, ignore_filters=False):
        """Construit le domaine pour récupérer les écritures du budget filtré par année
        ignore_filters=True => ne pas restreindre par postes budgétaires
        """
        account_ids = set()
        budget_lines = budget.crossovered_budget_line
        if not ignore_filters and self.budget_position_ids:
            budget_lines = budget_lines.filtered(lambda l: l.general_budget_id.id in self.budget_position_ids.ids)
        for line in budget_lines:
            account_ids.update([acc.id for acc in line.general_budget_id.account_ids])
        
        year_start = '%s-01-01' % self.year
        year_end = '%s-12-31' % self.year
        
        date_from = max(budget.date_from, year_start)
        date_to = min(budget.date_to, year_end)
        domain = [
            ('account_id', 'in', list(account_ids) or [0]),
            ('date', '>=', date_from),
            ('date', '<=', date_to),
        ]
        return domain

    @api.multi
    def action_recompute(self):
        for wizard in self:
            wizard._compute_dashboard_data()
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_type': 'form',
            'view_mode': 'form',
            'target': 'current',
        }

    @api.multi
    def action_accounts_prev(self):
        for wizard in self:
            step = max(wizard.account_limit or 10, 1)
            new_offset = max((wizard.account_offset or 0) - step, 0)
            wizard.write({'account_offset': new_offset})
            wizard._compute_account_summary()
        return True

    @api.multi
    def action_accounts_next(self):
        for wizard in self:
            step = max(wizard.account_limit or 10, 1)
            new_offset = (wizard.account_offset or 0) + step
            wizard.write({'account_offset': new_offset})
            wizard._compute_account_summary()
        return True

    @api.multi
    def action_analytics_prev(self):
        for wizard in self:
            step = max(wizard.analytic_limit or 10, 1)
            new_offset = max((wizard.analytic_offset or 0) - step, 0)
            wizard.write({'analytic_offset': new_offset})
            wizard._compute_analytic_summary()
        return True

    @api.multi
    def action_analytics_next(self):
        for wizard in self:
            step = max(wizard.analytic_limit or 10, 1)
            new_offset = (wizard.analytic_offset or 0) + step
            wizard.write({'analytic_offset': new_offset})
            wizard._compute_analytic_summary()
        return True
    
    @api.multi
    def open_detailed_analysis(self):
        self.ensure_one()
        action = self.env.ref('gestion_budgetaire.action_budget_detailed_analysis').read()[0]
        ctx = dict(self.env.context or {}, default_year=self.year)
        action['context'] = ctx
        action['target'] = 'current'
        action['menu_id'] = self.env.ref('gestion_budgetaire.menu_budget_detailed_analysis').id
        return action
    
    @api.multi
    def export_dashboard_to_excel(self):
        self.ensure_one()
        try:
            import xlsxwriter
        except ImportError:
            raise Exception("Le module Python 'xlsxwriter' doit être installé sur le serveur.")

        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})

        sheet0 = workbook.add_worksheet(u'Résumé Général')
        fmt_bold = workbook.add_format({'bold': True})
        fmt_num = workbook.add_format({'num_format': '#,##0.00'})
        fmt_int = workbook.add_format({'num_format': '#,##0'})
        fmt_title = workbook.add_format({'bold': True, 'font_size': 14})
        sheet0.write(0, 0, u'Résumé général du budget', fmt_title)
        labels = [
            u'Année',
            u'Total Planifié',
            u'Total Réalisé',
            u'Total Restant',
            u"Taux d'utilisation (%)",
            u'Statut',
        ]
        status_labels = {
            'normal': u'Normal',
            'warning': u'Attention',
            'critical': u'Critique',
            'exceeded': u'Dépassé',
        }
        values = [
            self.year,
            self.total_planned,
            self.total_practical,
            self.total_remaining,
            self.consumption_rate,
            status_labels.get(self.budget_status or 'normal', u'Normal'),
        ]
        row = 2
        for i, label in enumerate(labels):
            sheet0.write(row + i, 0, label, fmt_bold)
            val = values[i]
            if label in (u'Total Planifié', u'Total Réalisé', u'Total Restant'):
                sheet0.write_number(row + i, 1, float(val or 0.0), fmt_num)
            elif label == u"Taux d'utilisation (%)":
                sheet0.write_number(row + i, 1, float(val or 0.0), fmt_num)
            else:
                sheet0.write(row + i, 1, val)
        sheet0.set_column(0, 0, 28)
        sheet0.set_column(1, 1, 42)

        sheet1 = workbook.add_worksheet(u'Lignes Budgétaires')
        headers1 = [
            u'Code Poste',
            u'Description Poste',
            u'Montant Planifié',
            u'Montant Réalisé',
            u'Montant Restant',
            u"Taux d'utilisation (%)",
        ]
        for col, header in enumerate(headers1):
            sheet1.write(0, col, header)
        row = 1
        for line in self.budget_line_ids:
            sheet1.write(row, 0, ustr(line.budget_position_code or u''))
            sheet1.write(row, 1, ustr((line.budget_position_id and line.budget_position_id.name) or u''))
            sheet1.write_number(row, 2, float(line.planned_amount or 0.0), fmt_num)
            sheet1.write_number(row, 3, float(line.practical_amount or 0.0), fmt_num)
            sheet1.write_number(row, 4, float(line.remaining_amount or 0.0), fmt_num)
            sheet1.write_number(row, 5, float(line.consumption_rate or 0.0), fmt_num)
            row += 1

        sheet2 = workbook.add_worksheet(u'Résumé Analytique')
        headers2 = [u'Compte Analytique', u'Montant Réalisé', u'Pourcentage (%)']
        for col, header in enumerate(headers2):
            sheet2.write(0, col, header)
        analytic_full = self._get_analytic_consumption_data(self.budget_id, ignore_filters=True)
        analytic_items = sorted(analytic_full.items(), key=lambda x: abs(x[1].get('amount') or 0.0), reverse=True)
        row = 1
        if analytic_items:
            aa_ids = [aid for aid, _ in analytic_items]
            aa_map = {a.id: a for a in self.env['account.analytic.account'].browse(aa_ids)}
        else:
            aa_map = {}
        for analytic_id, data in analytic_items:
            aa = aa_map.get(analytic_id)
            sheet2.write(row, 0, ustr((aa and aa.name) or u''))
            sheet2.write_number(row, 1, float(abs(data.get('amount') or 0.0)), fmt_num)
            sheet2.write_number(row, 2, float(data.get('percentage') or 0.0), fmt_num)
            row += 1

        sheet3 = workbook.add_worksheet(u'Résumé Comptes')
        headers3 = [u'Compte Comptable', u'Montant Réalisé', u'Pourcentage (%)']
        for col, header in enumerate(headers3):
            sheet3.write(0, col, header)
        account_full = self._get_account_consumption_data(self.budget_id, ignore_filters=True)
        account_items = sorted(account_full.items(), key=lambda x: abs(x[1].get('amount') or 0.0), reverse=True)
        row = 1
        if account_items:
            acc_ids = [aid for aid, _ in account_items]
            acc_map = {a.id: a for a in self.env['account.account'].browse(acc_ids)}
        else:
            acc_map = {}
        for account_id, data in account_items:
            acc = acc_map.get(account_id)
            label = u''
            if acc:
                code = acc.code or u''
                name = acc.name or u''
                label = (code + u' ' + name).strip()
            sheet3.write(row, 0, ustr(label))
            sheet3.write_number(row, 1, float(abs(data.get('amount') or 0.0)), fmt_num)
            sheet3.write_number(row, 2, float(data.get('percentage') or 0.0), fmt_num)
            sheet1.set_column(0, 1, 26)
            sheet1.set_column(2, 5, 20)
            sheet2.set_column(0, 0, 40)
            sheet2.set_column(1, 2, 20)
            sheet3.set_column(0, 0, 40)
            sheet3.set_column(1, 2, 20)
            row += 1

        workbook.close()
        output.seek(0)
        file_data = output.read()
        output.close()

        file_name = 'dashboard_budget_%s.xlsx' % self.year
        attachment = self.env['ir.attachment'].create({
            'name': file_name,
            'datas': base64.b64encode(file_data),
            'datas_fname': file_name,
            'res_model': self._name,
            'res_id': self.id,
            'type': 'binary',
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        })

        url = '/web/binary/saveas?model=ir.attachment&field=datas&id=%s&filename_field=datas_fname' % attachment.id
        return {
            'type': 'ir.actions.act_url',
            'url': url,
            'target': 'self',
        }
    

class BudgetDashboardLine(models.TransientModel):
    _name = 'budget.dashboard.line'
    _description = 'Ligne Dashboard Budget'
    
    dashboard_id = fields.Many2one('budget.dashboard', 'Dashboard')
    budget_position_id = fields.Many2one('account.budget.post', 'Poste Budgétaire')
    budget_position_code = fields.Char('Code Poste', related='budget_position_id.code', store=True, readonly=True)
    planned_amount = fields.Float('Montant Planifié')
    practical_amount = fields.Float('Montant Réalisé')
    remaining_amount = fields.Float('Montant Restant')
    consumption_rate = fields.Float('Taux d\'utilisation (%)')
    
    currency_symbol = fields.Char(string='Symbole Devise', related='dashboard_id.currency_symbol', readonly=True)
    planned_amount_fmt = fields.Char('Montant Planifié (formaté)', compute='_compute_formatted_amounts', readonly=True)
    practical_amount_fmt = fields.Char('Montant Réalisé (formaté)', compute='_compute_formatted_amounts', readonly=True)
    remaining_amount_fmt = fields.Char('Montant Restant (formaté)', compute='_compute_formatted_amounts', readonly=True)
    
    @api.depends('planned_amount', 'practical_amount', 'remaining_amount', 'currency_symbol')
    def _compute_formatted_amounts(self):
        """Formater les montants au format français avec devise"""
        for rec in self:
            currency_symbol = rec.currency_symbol or ''
            rec.planned_amount_fmt = rec._format_amount(rec.planned_amount, currency_symbol)
            rec.practical_amount_fmt = rec._format_amount(rec.practical_amount, currency_symbol)
            rec.remaining_amount_fmt = rec._format_amount(rec.remaining_amount, currency_symbol)
    
    def _format_amount(self, amount, currency_symbol=''):
        """Formater un montant au format français (séparateur de milliers) avec devise"""
        try:
            formatted = u'{:,.2f}'.format(amount or 0.0).replace(',', ' ').replace('.', ',')
            if currency_symbol:
                return u'{} {}'.format(formatted, currency_symbol)
            return formatted
        except:
            return u'%.2f %s' % (amount or 0.0, currency_symbol)

class BudgetDashboardAnalytic(models.TransientModel):
    _name = 'budget.dashboard.analytic'
    _description = 'Résumé Analytique Dashboard'
    
    dashboard_id = fields.Many2one('budget.dashboard', 'Dashboard')
    analytic_account_id = fields.Many2one('account.analytic.account', 'Compte Analytique')
    amount = fields.Float('Montant')
    percentage = fields.Float('Pourcentage (%)')
    
    currency_symbol = fields.Char(string='Symbole Devise', related='dashboard_id.currency_symbol', readonly=True)
    amount_fmt = fields.Char('Montant (formaté)', compute='_compute_formatted_amount', readonly=True)
    
    @api.depends('amount', 'currency_symbol')
    def _compute_formatted_amount(self):
        """Formater le montant au format français avec devise"""
        for rec in self:
            currency_symbol = rec.currency_symbol or ''
            rec.amount_fmt = rec._format_amount(rec.amount, currency_symbol)
    
    def _format_amount(self, amount, currency_symbol=''):
        """Formater un montant au format français (séparateur de milliers) avec devise"""
        try:
            formatted = u'{:,.2f}'.format(amount or 0.0).replace(',', ' ').replace('.', ',')
            if currency_symbol:
                return u'{} {}'.format(formatted, currency_symbol)
            return formatted
        except:
            return u'%.2f %s' % (amount or 0.0, currency_symbol)

class BudgetDashboardAccount(models.TransientModel):
    _name = 'budget.dashboard.account'
    _description = 'Résumé Comptes Dashboard'
    
    dashboard_id = fields.Many2one('budget.dashboard', 'Dashboard')
    account_id = fields.Many2one('account.account', 'Compte Comptable')
    amount = fields.Float('Montant')
    percentage = fields.Float('Pourcentage (%)')
    
    currency_symbol = fields.Char(string='Symbole Devise', related='dashboard_id.currency_symbol', readonly=True)
    amount_fmt = fields.Char('Montant (formaté)', compute='_compute_formatted_amount', readonly=True)
    
    @api.depends('amount', 'currency_symbol')
    def _compute_formatted_amount(self):
        """Formater le montant au format français avec devise"""
        for rec in self:
            currency_symbol = rec.currency_symbol or ''
            rec.amount_fmt = rec._format_amount(rec.amount, currency_symbol)
    
    def _format_amount(self, amount, currency_symbol=''):
        """Formater un montant au format français (séparateur de milliers) avec devise"""
        try:
            formatted = u'{:,.2f}'.format(amount or 0.0).replace(',', ' ').replace('.', ',')
            if currency_symbol:
                return u'{} {}'.format(formatted, currency_symbol)
            return formatted
        except:
            return u'%.2f %s' % (amount or 0.0, currency_symbol)
