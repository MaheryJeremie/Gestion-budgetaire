# -*- coding: utf-8 -*-
from openerp import models, fields, api
from datetime import datetime, date
from dateutil.relativedelta import relativedelta
import calendar
import json
import base64
import io
import locale


class BudgetForecastEstimation(models.TransientModel):
    _name = 'budget.forecast.estimation'
    _description = 'Estimation Budgetaire de Fin d Annee'

    date_reference = fields.Date('Date de référence', required=True, 
                                  default=lambda self: fields.Date.context_today(self))
    budget_id = fields.Many2one('crossovered.budget', 'Budget en cours', readonly=True)
    budget_post_ids = fields.Many2many('account.budget.post', string='Postes budgétaires (filtre)')
    filter_status = fields.Selection([
        ('all', 'Tous'),
        ('normal', 'Normal'),
        ('exceeded', 'Risque de dépassement')
    ], string='Filtre statut', default='all')
    
    currency_id = fields.Many2one('res.currency', string='Devise', readonly=True, compute='_compute_currency')
    currency_symbol = fields.Char(string='Symbole Devise', readonly=True, compute='_compute_currency')
    
    total_planned = fields.Float('Budget Total', readonly=True)
    total_realized_to_date = fields.Float('Réalisé à ce jour', readonly=True)
    average_growth_rate = fields.Float('Taux de croissance moyen (%)', readonly=True, 
                                       help="Basé sur les 3 dernières années")
    estimated_year_end = fields.Float('Réalisé estimé en fin d\'année', readonly=True)
    estimated_remaining = fields.Float('Restant estimé en fin d\'année', readonly=True)
    estimated_consumption_rate = fields.Float('Taux de consommation estimé (%)', readonly=True)
    
    total_planned_fmt = fields.Char('Budget Total (formaté)', readonly=True, compute='_compute_formatted_amounts')
    total_realized_to_date_fmt = fields.Char('Réalisé à ce jour (formaté)', readonly=True, compute='_compute_formatted_amounts')
    estimated_year_end_fmt = fields.Char('Réalisé estimé fin année (formaté)', readonly=True, compute='_compute_formatted_amounts')
    estimated_remaining_fmt = fields.Char('Restant estimé fin année (formaté)', readonly=True, compute='_compute_formatted_amounts')
    
    estimation_status = fields.Selection([
        ('normal', 'Normal'),
        ('exceeded', 'Depasse')
    ], string='Statut previsionnel', readonly=True)
    
    line_ids = fields.One2many('budget.forecast.estimation.line', 'estimation_id', 'Prévisions par poste')
    
    account_detail_ids = fields.One2many('budget.forecast.account.detail', 'estimation_id', 'Détails par compte comptable')
    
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
    
    @api.depends('total_planned', 'total_realized_to_date', 'estimated_year_end', 'estimated_remaining', 'currency_symbol')
    def _compute_formatted_amounts(self):
        """Formater les montants au format français avec devise"""
        for rec in self:
            currency_symbol = rec.currency_symbol or ''
            rec.total_planned_fmt = rec._format_amount(rec.total_planned, currency_symbol)
            rec.total_realized_to_date_fmt = rec._format_amount(rec.total_realized_to_date, currency_symbol)
            rec.estimated_year_end_fmt = rec._format_amount(rec.estimated_year_end, currency_symbol)
            rec.estimated_remaining_fmt = rec._format_amount(rec.estimated_remaining, currency_symbol)
    
    def _format_amount(self, amount, currency_symbol=''):
        """Formater un montant au format français (séparateur de milliers) avec devise"""
        try:
            formatted = u'{:,.2f}'.format(amount or 0.0).replace(',', ' ').replace('.', ',')
            if currency_symbol:
                return u'{} {}'.format(formatted, currency_symbol)
            return formatted
        except:
            return u'%.2f %s' % (amount or 0.0, currency_symbol)
    
    @api.model
    def default_get(self, fields_list):
        """Pré-remplir automatiquement les données à la création"""
        result = super(BudgetForecastEstimation, self).default_get(fields_list)
        result['date_reference'] = fields.Date.context_today(self)
        return result
    
    @api.onchange('date_reference', 'budget_post_ids', 'filter_status')
    def _onchange_parameters(self):
        """Recalculer automatiquement lors des changements"""
        if self.date_reference:
            self._compute_estimation()
    
    @api.multi
    def action_compute(self):
        """Bouton de recalcul manuel"""
        self.ensure_one()
        self._compute_estimation()
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_type': 'form',
            'view_mode': 'form',
            'target': 'current',
        }
    
    @api.multi
    def _compute_estimation(self):
        """Calcul principal de l'estimation basée sur l'historique des 3 dernières années"""
        for rec in self:
            if not rec.date_reference:
                continue
            
            if rec.line_ids:
                rec.line_ids.unlink()
            if rec.account_detail_ids:
                rec.account_detail_ids.unlink()
            
            d_ref = fields.Date.from_string(rec.date_reference)
            current_year = d_ref.year
            
            budget = self._find_year_budget(current_year)
            rec.budget_id = budget and budget.id or False
            
            if not budget:
                rec.total_planned = 0.0
                rec.total_realized_to_date = 0.0
                rec.average_growth_rate = 0.0
                rec.estimated_year_end = 0.0
                rec.estimated_remaining = 0.0
                rec.estimated_consumption_rate = 0.0
                rec.estimation_status = 'safe'
                continue
            
            year_start = date(current_year, 1, 1)
            period_end = d_ref
            
            budget_lines = budget.crossovered_budget_line
            if rec.budget_post_ids:
                budget_lines = budget_lines.filtered(
                    lambda l: l.general_budget_id.id in rec.budget_post_ids.ids
                )
            
            total_planned = 0.0
            total_realized_to_date = 0.0
            total_estimated_year_end = 0.0
            
            line_vals = []
            
            for line in budget_lines:
                post = line.general_budget_id
                if not post:
                    continue
                
                planned = getattr(line, 'revised_planned_amount', line.planned_amount) or 0.0
                
                realized = abs(self._get_realized_for_period(post, line, year_start, period_end))
                
                growth_rate = self._calculate_growth_rate(post, line, d_ref, years=3)
                
                estimated_end = self._estimate_year_end(realized, growth_rate, d_ref, current_year)
                
                remaining = planned - estimated_end
                consumption_rate = (estimated_end / planned * 100.0) if planned else 0.0
                
                if consumption_rate >= 100:
                    status = 'exceeded'
                else:
                    status = 'normal'
                
                line_vals.append((0, 0, {
                    'estimation_id': rec.id,
                    'budget_post_id': post.id,
                    'planned_amount': planned,
                    'realized_to_date': realized,
                    'growth_rate': growth_rate,
                    'estimated_year_end': estimated_end,
                    'estimated_remaining': remaining,
                    'estimated_consumption_rate': consumption_rate,
                    'forecast_status': status,
                }))
                
                total_planned += planned
                total_realized_to_date += realized
                total_estimated_year_end += estimated_end
            
            if rec.filter_status and rec.filter_status != 'all':
                line_vals = [lv for lv in line_vals if lv[2]['forecast_status'] == rec.filter_status]
            
            rec.line_ids = line_vals
            
            rec.total_planned = total_planned
            rec.total_realized_to_date = total_realized_to_date
            rec.estimated_year_end = total_estimated_year_end
            rec.estimated_remaining = total_planned - total_estimated_year_end
            rec.estimated_consumption_rate = (total_estimated_year_end / total_planned * 100.0) if total_planned else 0.0
            
            if total_realized_to_date > 0:
                global_growth = ((total_estimated_year_end - total_realized_to_date) / total_realized_to_date) * 100.0
                rec.average_growth_rate = global_growth
            else:
                rec.average_growth_rate = 0.0
            
            if rec.estimated_consumption_rate >= 100:
                rec.estimation_status = 'exceeded'
            else:
                rec.estimation_status = 'normal'
            
            rec._compute_account_details(budget, budget_lines, year_start, period_end, d_ref, current_year)
    
    def _calculate_growth_rate(self, post, budget_line, ref_date, years=3):
        """
        Calcule le taux de croissance moyen basé sur les N dernières années.
        Compare le réalisé du 1er janvier à la date de référence pour chaque année.
        Formule: Moyenne des taux [(Année_N / Année_N-1) - 1] * 100
        """
        current_year = ref_date.year
        ref_month = ref_date.month
        ref_day = ref_date.day
        
        realized_values = []
        
        for i in range(years + 1):  
            year = current_year - i
            year_start = date(year, 1, 1)
            
            try:
                year_end = date(year, ref_month, ref_day)
            except ValueError:
                year_end = date(year, ref_month, 28)
            
            realized = self._get_realized_for_period(post, budget_line, year_start, year_end)
            realized_values.append(realized)
        
        growth_rates = []
        for i in range(len(realized_values) - 1):
            current = realized_values[i]
            previous = realized_values[i + 1]
            
            if previous and previous > 0:
                rate = ((current - previous) / previous) * 100.0
                growth_rates.append(rate)
        
        if growth_rates:
            return sum(growth_rates) / len(growth_rates)
        return 0.0
    
    def _estimate_year_end(self, realized_to_date, growth_rate, ref_date, current_year):
        """
        Estime le réalisé en fin d'année basé sur le taux de croissance.
        Formule: Réalisé_à_date * (1 + Taux_croissance/100) * (365 / jours_écoulés)
        IMPORTANT: L'estimation ne peut jamais être inférieure au réalisé à ce jour
        """
        if not realized_to_date or realized_to_date <= 0:
            return 0.0
        
        year_start = date(current_year, 1, 1)
        days_elapsed = (ref_date - year_start).days + 1
        
        if calendar.isleap(current_year):
            days_in_year = 366
        else:
            days_in_year = 365
        
        growth_factor = 1 + (growth_rate / 100.0)
        daily_average = realized_to_date / days_elapsed
        estimated = daily_average * days_in_year * growth_factor
        
        return max(estimated, realized_to_date)
    
    def _get_realized_for_period(self, post, budget_line, start_date, end_date):
        """Récupère le montant réalisé pour un poste sur une période donnée
        Utilise une logique hybride :
        - Périodes comptables complètes avant end_date : utilise period_id
        - Période en cours contenant end_date : utilise la date réelle
        """
        account_ids = [acc.id for acc in post.account_ids]
        if not account_ids:
            return 0.0
        
        cr = self.env.cr
        str_start = fields.Date.to_string(start_date)
        str_end = fields.Date.to_string(end_date)
        
        # Requête hybride : périodes closes + période en cours
        # Stratégie : on prend les lignes dont la période est dans la plage,
        # puis on filtre par date seulement pour affiner jusqu'à la date de référence
        if budget_line.analytic_account_id:
            sql = """
                SELECT SUM(aal.amount) AS total
                FROM account_analytic_line aal
                LEFT JOIN account_move_line aml ON aal.move_id = aml.id
                LEFT JOIN account_period ap ON aml.period_id = ap.id
                WHERE aal.general_account_id = ANY(%s)
                  AND aal.account_id = %s
                  AND ap.date_start >= %s
                  AND (
                    -- Périodes complètement closes avant la date de référence
                    ap.date_stop < %s
                    OR
                    -- Période en cours : la période chevauche la date de fin, on filtre par date
                    (ap.date_start <= %s AND ap.date_stop >= %s AND aal.date <= %s)
                  )
            """
            cr.execute(sql, (account_ids, budget_line.analytic_account_id.id, 
                           str_start, str_end, str_end, str_end, str_end))
        else:
            sql = """
                SELECT SUM(aal.amount) AS total
                FROM account_analytic_line aal
                LEFT JOIN account_move_line aml ON aal.move_id = aml.id
                LEFT JOIN account_period ap ON aml.period_id = ap.id
                WHERE aal.general_account_id = ANY(%s)
                  AND ap.date_start >= %s
                  AND (
                    -- Périodes complètement closes avant la date de référence
                    ap.date_stop < %s
                    OR
                    -- Période en cours : la période chevauche la date de fin, on filtre par date
                    (ap.date_start <= %s AND ap.date_stop >= %s AND aal.date <= %s)
                  )
            """
            cr.execute(sql, (account_ids, str_start, str_end, str_end, str_end, str_end))
        
        result = cr.fetchone()
        total = result[0] if result and result[0] else 0.0
        return abs(total)
    
    def _find_year_budget(self, year):
        """Trouve le budget correspondant à une année donnée"""
        Budget = self.env['crossovered.budget']
        start = '%04d-01-01' % int(year)
        end = '%04d-12-31' % int(year)
        return Budget.search([
            ('date_from', '<=', end), 
            ('date_to', '>=', start)
        ], limit=1)
    
    def _compute_account_details(self, budget, budget_lines, year_start, period_end, d_ref, current_year):
        """Calcule les détails par comptes comptables reliés aux postes budgétaires - OPTIMISÉ"""
        account_details = {}
        
        all_account_ids = set()
        account_to_post = {}  # Mapping compte -> poste
        account_to_line = {}  # Mapping compte -> ligne budgétaire
        
        for line in budget_lines:
            post = line.general_budget_id
            if not post or not post.account_ids:
                continue
            for account in post.account_ids:
                all_account_ids.add(account.id)
                account_to_post[account.id] = post
                account_to_line[account.id] = line
        
        if not all_account_ids:
            return
        
        accounts_data = {}
        accounts = self.env['account.account'].browse(list(all_account_ids))
        for account in accounts:
            accounts_data[account.id] = {
                'code': account.code or '',
                'name': account.name or ''
            }
        
        realized_current = self._get_realized_for_accounts_bulk(
            list(all_account_ids), budget_lines, year_start, period_end
        )
        
        ref_month = d_ref.month
        ref_day = d_ref.day
        historical_data = {}
        
        for i in range(4): 
            year = current_year - i
            hist_start = date(year, 1, 1)
            try:
                hist_end = date(year, ref_month, ref_day)
            except ValueError:
                hist_end = date(year, ref_month, 28)
            
            historical_data[year] = self._get_realized_for_accounts_bulk(
                list(all_account_ids), budget_lines, hist_start, hist_end
            )
        
        for account_id in all_account_ids:
            realized = realized_current.get(account_id, 0.0)
            
            if realized == 0:
                continue
            
            growth_rate = self._calculate_growth_rate_from_data(account_id, historical_data, current_year)
            estimated_end = self._estimate_year_end(realized, growth_rate, d_ref, current_year)
            
            post = account_to_post[account_id]
            line = account_to_line[account_id]
            key = (post.id, account_id, line.analytic_account_id.id if line.analytic_account_id else False)
            
            if key not in account_details:
                account_info = accounts_data.get(account_id, {'code': '', 'name': ''})
                account_details[key] = {
                    'estimation_id': self.id,
                    'budget_post_id': post.id,
                    'budget_post_code': post.code or '',
                    'budget_post_name': post.name or '',
                    'account_id': account_id,
                    'account_code': account_info['code'],
                    'account_name': account_info['name'],
                    'realized_to_date': 0.0,
                    'growth_rate': 0.0,
                    'estimated_year_end': 0.0,
                }
            
            account_details[key]['realized_to_date'] += realized
            account_details[key]['estimated_year_end'] += estimated_end
            account_details[key]['growth_rate'] = growth_rate
        
        detail_vals = [(0, 0, vals) for vals in account_details.values()]
        self.account_detail_ids = detail_vals
    
    def _get_realized_for_account(self, account, budget_line, start_date, end_date):
        """Récupère le montant réalisé pour un compte comptable spécifique"""
        domain = [
            ('general_account_id', '=', account.id),
            ('date', '>=', fields.Date.to_string(start_date)),
            ('date', '<=', fields.Date.to_string(end_date)),
        ]
        
        if budget_line.analytic_account_id:
            domain.append(('account_id', '=', budget_line.analytic_account_id.id))
        
        aal = self.env['account.analytic.line']
        rg = aal.read_group(domain, ['amount'], [])
        
        if not rg:
            return 0.0
        
        total = sum([r.get('amount', 0.0) or 0.0 for r in rg])
        return abs(total)
    
    def _get_realized_for_accounts_bulk(self, account_ids, budget_lines, start_date, end_date):
        """OPTIMISATION: Récupère les montants réalisés pour plusieurs comptes en UNE SEULE requête
        
        Args:
            account_ids: Liste des IDs de comptes comptables
            budget_lines: Lignes budgétaires (pour filtres analytiques)
            start_date: Date de début
            end_date: Date de fin
            
        Returns:
            dict: {account_id: montant_réalisé}
        """
        if not account_ids:
            return {}
        
        analytic_account_ids = [line.analytic_account_id.id for line in budget_lines 
                                if line.analytic_account_id]
        
        domain = [
            ('general_account_id', 'in', account_ids),
            ('date', '>=', fields.Date.to_string(start_date)),
            ('date', '<=', fields.Date.to_string(end_date)),
        ]
        
        if analytic_account_ids:
            domain.append(('account_id', 'in', analytic_account_ids))
        
        aal = self.env['account.analytic.line']
        rg = aal.read_group(domain, ['amount', 'general_account_id'], ['general_account_id'])
        
        result = {}
        for group in rg:
            account_id = group.get('general_account_id')
            if account_id:
                if isinstance(account_id, (list, tuple)):
                    account_id = account_id[0]
                result[account_id] = abs(group.get('amount', 0.0) or 0.0)
        
        return result
    
    def _calculate_account_growth_rate(self, account, budget_line, ref_date, years=3):
        """Calcule le taux de croissance pour un compte comptable spécifique"""
        current_year = ref_date.year
        ref_month = ref_date.month
        ref_day = ref_date.day
        
        realized_values = []
        
        for i in range(years + 1):
            year = current_year - i
            year_start = date(year, 1, 1)
            
            try:
                year_end = date(year, ref_month, ref_day)
            except ValueError:
                year_end = date(year, ref_month, 28)
            
            realized = self._get_realized_for_account(account, budget_line, year_start, year_end)
            realized_values.append(realized)
        
        growth_rates = []
        for i in range(len(realized_values) - 1):
            current = realized_values[i]
            previous = realized_values[i + 1]
            
            if previous and previous > 0:
                rate = ((current - previous) / previous) * 100.0
                growth_rates.append(rate)
        
        if growth_rates:
            return sum(growth_rates) / len(growth_rates)
        return 0.0
    
    def _calculate_growth_rate_from_data(self, account_id, historical_data, current_year):
        """OPTIMISATION: Calcule le taux de croissance à partir de données pré-chargées
        
        Args:
            account_id: ID du compte comptable
            historical_data: dict {year: {account_id: montant}}
            current_year: Année en cours
            
        Returns:
            float: Taux de croissance moyen en %
        """
        realized_values = []
        
        for i in range(4):
            year = current_year - i
            year_data = historical_data.get(year, {})
            realized = year_data.get(account_id, 0.0)
            realized_values.append(realized)
        
        growth_rates = []
        for i in range(len(realized_values) - 1):
            current = realized_values[i]
            previous = realized_values[i + 1]
            
            if previous and previous > 0:
                rate = ((current - previous) / previous) * 100.0
                growth_rates.append(rate)
        
        if growth_rates:
            return sum(growth_rates) / len(growth_rates)
        return 0.0
    
    @api.multi
    def export_forecast_to_excel(self):
        """Exporter les prévisions en Excel"""
        self.ensure_one()
        
        self._compute_estimation()
        
        try:
            import xlsxwriter
        except ImportError:
            raise Exception("Le module Python 'xlsxwriter' doit être installé sur le serveur.")

        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})

        fmt_title = workbook.add_format({'bold': True, 'font_size': 14})
        fmt_bold = workbook.add_format({'bold': True, 'bg_color': '#D9D9D9'})
        fmt_num = workbook.add_format({'num_format': '#,##0.00'})
        fmt_pct = workbook.add_format({'num_format': '0.00"%"'})

        ws1 = workbook.add_worksheet(u'Resume Global')
        row = 0
        ws1.write(row, 0, u"Estimation Budgétaire de Fin d'Année", fmt_title)
        row += 2
        ws1.write(row, 0, u'Date de référence', fmt_bold)
        ws1.write(row, 1, self.date_reference or '')
        row += 1
        ws1.write(row, 0, u'Budget', fmt_bold)
        ws1.write(row, 1, self.budget_id.name if self.budget_id else '-')
        row += 2
        
        ws1.write(row, 0, u'Budget Total', fmt_bold)
        ws1.write_number(row, 1, self.total_planned or 0.0, fmt_num)
        row += 1
        ws1.write(row, 0, u'Réalisé à ce jour', fmt_bold)
        ws1.write_number(row, 1, self.total_realized_to_date or 0.0, fmt_num)
        row += 1
        ws1.write(row, 0, u'Réalisé estimé en fin d\'année', fmt_bold)
        ws1.write_number(row, 1, self.estimated_year_end or 0.0, fmt_num)
        row += 1
        ws1.write(row, 0, u'Restant estimé en fin d\'année', fmt_bold)
        ws1.write_number(row, 1, self.estimated_remaining or 0.0, fmt_num)
        row += 1
        ws1.write(row, 0, u'Taux de consommation estimé', fmt_bold)
        ws1.write_number(row, 1, self.estimated_consumption_rate or 0.0, fmt_pct)
        row += 1
        ws1.write(row, 0, u'Statut', fmt_bold)
        ws1.write(row, 1, dict(self._fields['estimation_status'].selection).get(self.estimation_status, '-'))
        
        ws1.set_column(0, 0, 30)
        ws1.set_column(1, 1, 20)

        ws2 = workbook.add_worksheet(u'Details par Poste')
        row = 0
        ws2.write(row, 0, u"Prévisions par Poste Budgétaire", fmt_title)
        row += 2
        
        headers = [u'Code Poste', u'Description Poste', u'Budget Planifié', u'Réalisé à ce jour',
                   u'Taux de croissance (%)', u'Réalisé estimé fin année', u'Restant estimé fin année',
                   u'Taux de consommation (%)', u'Statut']
        for col, header in enumerate(headers):
            ws2.write(row, col, header, fmt_bold)
        row += 1
        
        for line in self.line_ids:
            ws2.write(row, 0, line.budget_post_code or '')
            ws2.write(row, 1, line.budget_post_id.name or '')
            ws2.write_number(row, 2, line.planned_amount or 0.0, fmt_num)
            ws2.write_number(row, 3, line.realized_to_date or 0.0, fmt_num)
            ws2.write_number(row, 4, line.growth_rate or 0.0, fmt_num)
            ws2.write_number(row, 5, line.estimated_year_end or 0.0, fmt_num)
            ws2.write_number(row, 6, line.estimated_remaining or 0.0, fmt_num)
            ws2.write_number(row, 7, line.estimated_consumption_rate or 0.0, fmt_num)
            ws2.write(row, 8, dict(line._fields['forecast_status'].selection).get(line.forecast_status, '-'))
            row += 1
        
        ws2.set_column(0, 0, 12)
        ws2.set_column(1, 1, 30)
        ws2.set_column(2, 7, 18)
        ws2.set_column(8, 8, 12)

        ws3 = workbook.add_worksheet(u'Comptes Comptables')
        row = 0
        ws3.write(row, 0, u"Détails par Compte Comptable", fmt_title)
        row += 2
        
        headers = [u'Code Poste', u'Description Poste', u'Code Compte', u'Nom Compte',
                   u'Réalisé à ce jour', u'Taux de croissance (%)', u'Réalisé estimé fin année']
        for col, header in enumerate(headers):
            ws3.write(row, col, header, fmt_bold)
        row += 1
        
        for line in self.account_detail_ids:
            post_code = line.budget_post_id.code if line.budget_post_id else ''
            post_name = line.budget_post_id.name if line.budget_post_id else ''
            account_code = line.account_id.code if line.account_id else ''
            account_name = line.account_id.name if line.account_id else ''
            
            ws3.write(row, 0, post_code)
            ws3.write(row, 1, post_name)
            ws3.write(row, 2, account_code)
            ws3.write(row, 3, account_name)
            ws3.write_number(row, 4, line.realized_to_date or 0.0, fmt_num)
            ws3.write_number(row, 5, line.growth_rate or 0.0, fmt_num)
            ws3.write_number(row, 6, line.estimated_year_end or 0.0, fmt_num)
            row += 1
        
        ws3.set_column(0, 0, 12)
        ws3.set_column(1, 1, 30)
        ws3.set_column(2, 2, 12)
        ws3.set_column(3, 3, 35)
        ws3.set_column(4, 6, 18)

        workbook.close()
        file_data = output.getvalue()
        output.close()

        file_name = 'prevision_budgetaire_%s.xlsx' % (self.date_reference or '').replace('-', '')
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
            'target': 'new',
        }


class BudgetForecastEstimationLine(models.TransientModel):
    _name = 'budget.forecast.estimation.line'
    _description = 'Ligne d Estimation par Poste'
    
    estimation_id = fields.Many2one('budget.forecast.estimation', 'Estimation', ondelete='cascade')
    budget_post_id = fields.Many2one('account.budget.post', 'Poste budgétaire', required=True)
    budget_post_code = fields.Char('Code', related='budget_post_id.code', readonly=True)
    
    planned_amount = fields.Float('Budget Planifié')
    realized_to_date = fields.Float('Réalisé à ce jour')
    growth_rate = fields.Float('Taux de croissance (%)')
    estimated_year_end = fields.Float('Réalisé estimé en fin d\'année')
    estimated_remaining = fields.Float('Restant estimé en fin d\'année')
    estimated_consumption_rate = fields.Float('Taux de consommation estimé (%)')
    
    forecast_status = fields.Selection([
        ('normal', 'Normal'),
        ('exceeded', 'Depasse')
    ], string='Statut')
    
    currency_symbol = fields.Char(string='Symbole Devise', related='estimation_id.currency_symbol', readonly=True)
    planned_amount_fmt = fields.Char('Budget Planifié (formaté)', compute='_compute_formatted_amounts', readonly=True)
    realized_to_date_fmt = fields.Char('Réalisé à ce jour (formaté)', compute='_compute_formatted_amounts', readonly=True)
    estimated_year_end_fmt = fields.Char('Réalisé estimé fin année (formaté)', compute='_compute_formatted_amounts', readonly=True)
    estimated_remaining_fmt = fields.Char('Restant estimé fin année (formaté)', compute='_compute_formatted_amounts', readonly=True)
    
    @api.depends('planned_amount', 'realized_to_date', 'estimated_year_end', 'estimated_remaining', 'currency_symbol')
    def _compute_formatted_amounts(self):
        """Formater les montants au format français avec devise"""
        for rec in self:
            currency_symbol = rec.currency_symbol or ''
            rec.planned_amount_fmt = rec._format_amount(rec.planned_amount, currency_symbol)
            rec.realized_to_date_fmt = rec._format_amount(rec.realized_to_date, currency_symbol)
            rec.estimated_year_end_fmt = rec._format_amount(rec.estimated_year_end, currency_symbol)
            rec.estimated_remaining_fmt = rec._format_amount(rec.estimated_remaining, currency_symbol)
    
    def _format_amount(self, amount, currency_symbol=''):
        """Formater un montant au format français (séparateur de milliers) avec devise"""
        try:
            formatted = u'{:,.2f}'.format(amount or 0.0).replace(',', ' ').replace('.', ',')
            if currency_symbol:
                return u'{} {}'.format(formatted, currency_symbol)
            return formatted
        except:
            return u'%.2f %s' % (amount or 0.0, currency_symbol)


class BudgetForecastAccountDetail(models.TransientModel):
    _name = 'budget.forecast.account.detail'
    _description = 'Detail par Compte Comptable pour Prevision'
    
    estimation_id = fields.Many2one('budget.forecast.estimation', 'Estimation', ondelete='cascade')
    budget_post_id = fields.Many2one('account.budget.post', 'Poste budgétaire', required=True)
    budget_post_code = fields.Char('Code', readonly=True)
    budget_post_name = fields.Char('Nom Poste', readonly=True)
    account_id = fields.Many2one('account.account', 'Compte Comptable', required=True)
    account_code = fields.Char('Code Compte', readonly=True)
    account_name = fields.Char('Nom Compte', readonly=True)
    
    realized_to_date = fields.Float('Réalisé à ce jour')
    growth_rate = fields.Float('Taux de croissance (%)')
    estimated_year_end = fields.Float('Réalisé estimé en fin d\'année')
    
    currency_symbol = fields.Char(string='Symbole Devise', related='estimation_id.currency_symbol', readonly=True)
    realized_to_date_fmt = fields.Char('Réalisé à ce jour (formaté)', compute='_compute_formatted_amounts', readonly=True)
    estimated_year_end_fmt = fields.Char('Réalisé estimé fin année (formaté)', compute='_compute_formatted_amounts', readonly=True)
    
    @api.depends('realized_to_date', 'estimated_year_end', 'currency_symbol')
    def _compute_formatted_amounts(self):
        """Formater les montants au format français avec devise"""
        for rec in self:
            currency_symbol = rec.currency_symbol or ''
            rec.realized_to_date_fmt = rec._format_amount(rec.realized_to_date, currency_symbol)
            rec.estimated_year_end_fmt = rec._format_amount(rec.estimated_year_end, currency_symbol)
    
    def _format_amount(self, amount, currency_symbol=''):
        """Formater un montant au format français (séparateur de milliers) avec devise"""
        try:
            formatted = u'{:,.2f}'.format(amount or 0.0).replace(',', ' ').replace('.', ',')
            if currency_symbol:
                return u'{} {}'.format(formatted, currency_symbol)
            return formatted
        except:
            return u'%.2f %s' % (amount or 0.0, currency_symbol)


class BudgetForecastScenario(models.TransientModel):
    _name = 'budget.forecast.scenario'
    _description = 'Scenario Budgetaire de Fin d Annee'
    
    date_reference = fields.Date('Date de référence', required=True, 
                                  default=lambda self: fields.Date.context_today(self))
    budget_id = fields.Many2one('crossovered.budget', 'Budget en cours', readonly=True)
    budget_post_ids = fields.Many2many('account.budget.post', string='Postes budgétaires (filtre)')
    filter_status = fields.Selection([
        ('all', 'Tous'),
        ('normal', 'Normal'),
        ('exceeded', 'Risque de dépassement')
    ], string='Filtre statut', default='all')
    
    calculation_method = fields.Selection([
        ('historical', 'Historique (3 ans)'),
        ('linear', 'Projection linéaire'),
        ('custom', 'Taux personnalisé')
    ], string='Méthode de calcul', default='historical', required=True)
    
    custom_rate = fields.Float('Taux d\'ajustement (%)', default=0.0,
                                help="Taux appliqué au scénario: positif = augmentation, négatif = réduction")
    
    currency_id = fields.Many2one('res.currency', string='Devise', readonly=True, compute='_compute_currency')
    currency_symbol = fields.Char(string='Symbole Devise', readonly=True, compute='_compute_currency')
    
    total_planned = fields.Float('Budget Total', readonly=True)
    total_realized_to_date = fields.Float('Réalisé à ce jour', readonly=True)
    scenario_year_end = fields.Float('Réalisé estimé fin d\'année (scénario)', readonly=True)
    scenario_remaining = fields.Float('Restant estimé fin d\'année (scénario)', readonly=True)
    scenario_consumption_rate = fields.Float('Taux de consommation (scénario) (%)', readonly=True)
    
    total_planned_fmt = fields.Char('Budget Total (formaté)', readonly=True, compute='_compute_formatted_amounts')
    total_realized_to_date_fmt = fields.Char('Réalisé à ce jour (formaté)', readonly=True, compute='_compute_formatted_amounts')
    scenario_year_end_fmt = fields.Char('Réalisé estimé fin année (formaté)', readonly=True, compute='_compute_formatted_amounts')
    scenario_remaining_fmt = fields.Char('Restant estimé fin année (formaté)', readonly=True, compute='_compute_formatted_amounts')
    
    scenario_status = fields.Selection([
        ('normal', 'Normal'),
        ('exceeded', 'Depasse')
    ], string='Statut du scenario', readonly=True)
    
    method_explanation = fields.Html('Explication de la méthode', compute='_compute_method_explanation')
    
    line_ids = fields.One2many('budget.forecast.scenario.line', 'scenario_id', 'Scénarios par poste')
    
    account_detail_ids = fields.One2many('budget.forecast.scenario.account.detail', 'scenario_id', 'Détails par compte comptable')
    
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
    
    @api.depends('total_planned', 'total_realized_to_date', 'scenario_year_end', 'scenario_remaining', 'currency_symbol')
    def _compute_formatted_amounts(self):
        """Formater les montants au format français avec devise"""
        for rec in self:
            currency_symbol = rec.currency_symbol or ''
            rec.total_planned_fmt = rec._format_amount(rec.total_planned, currency_symbol)
            rec.total_realized_to_date_fmt = rec._format_amount(rec.total_realized_to_date, currency_symbol)
            rec.scenario_year_end_fmt = rec._format_amount(rec.scenario_year_end, currency_symbol)
            rec.scenario_remaining_fmt = rec._format_amount(rec.scenario_remaining, currency_symbol)
    
    def _format_amount(self, amount, currency_symbol=''):
        """Formater un montant au format français (séparateur de milliers) avec devise"""
        try:
            formatted = u'{:,.2f}'.format(amount or 0.0).replace(',', ' ').replace('.', ',')
            if currency_symbol:
                return u'{} {}'.format(formatted, currency_symbol)
            return formatted
        except:
            return u'%.2f %s' % (amount or 0.0, currency_symbol)
    
    @api.model
    def default_get(self, fields_list):
        """Pré-remplir automatiquement les données à la création"""
        result = super(BudgetForecastScenario, self).default_get(fields_list)
        result['date_reference'] = fields.Date.context_today(self)
        result['calculation_method'] = 'historical'
        return result
    
    @api.depends('calculation_method')
    def _compute_method_explanation(self):
        """Explique la formule de calcul de chaque méthode"""
        explanations = {
            'historical': u"""
                <h4>Méthode Historique (3 ans)</h4>
                <p><strong>Formule:</strong> Estimation = Réalisé_à_date × (1 + Taux_croissance_moyen) × (Jours_année / Jours_écoulés)</p>
                <ul>
                    <li><strong>Taux_croissance_moyen:</strong> Moyenne des taux de croissance [(Année_N / Année_N-1) - 1] sur les 3 dernières années</li>
                    <li><strong>Période:</strong> Du 1er janvier à la date de référence de chaque année</li>
                    <li><strong>Avantage:</strong> Prend en compte les tendances historiques réelles</li>
                    <li><strong>Usage:</strong> Vision réaliste basée sur les performances passées</li>
                </ul>
            """,
            'linear': u"""
                <h4>Projection Linéaire</h4>
                <p><strong>Formule:</strong> Estimation = Réalisé_à_date × (Jours_année / Jours_écoulés)</p>
                <ul>
                    <li><strong>Logique:</strong> Projection simple en supposant un rythme constant</li>
                    <li><strong>Calcul:</strong> Moyenne quotidienne × nombre de jours dans l'année</li>
                    <li><strong>Avantage:</strong> Simplicité et neutralité (pas d'hypothèse de croissance)</li>
                    <li><strong>Usage:</strong> Quand le rythme de dépense est régulier</li>
                </ul>
            """,
            'custom': u"""
                <h4>Taux Personnalisé</h4>
                <p><strong>Formule:</strong> Estimation = Projection_historique × (1 + Taux_personnalisé / 100)</p>
                <ul>
                    <li><strong>Logique:</strong> Application d'un taux d'ajustement sur la projection historique</li>
                    <li><strong>Calcul:</strong> Projection_historique × (1 + Taux%/100)</li>
                    <li><strong>Base:</strong> La projection historique (croissance sur 3 ans) est utilisée comme référence</li>
                    <li><strong>Exemple:</strong> Si projection historique = 100 000, Taux = +15% → 115 000 ; Taux = -8% → 92 000</li>
                    <li><strong>Avantage:</strong> Combine tendances historiques et ajustements personnalisés</li>
                    <li><strong>Usage:</strong> Simulation de scénarios spécifiques (gel budgétaire, plan d'investissement, etc.) avec réalisme</li>
                </ul>
            """
        }
        for rec in self:
            rec.method_explanation = explanations.get(rec.calculation_method or 'historical', '')
    
    @api.onchange('date_reference', 'calculation_method', 'custom_rate', 'budget_post_ids', 'filter_status')
    def _onchange_parameters(self):
        """Recalculer automatiquement lors des changements"""
        if self.date_reference:
            self._compute_scenario()
    
    @api.multi
    def action_compute(self):
        """Bouton de recalcul manuel"""
        self.ensure_one()
        self._compute_scenario()
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_type': 'form',
            'view_mode': 'form',
            'target': 'current',
        }
    
    @api.multi
    def _compute_scenario(self):
        """Calcul du scénario selon la méthode choisie"""
        for rec in self:
            if not rec.date_reference:
                continue
            
            if rec.line_ids:
                rec.line_ids.unlink()
            if rec.account_detail_ids:
                rec.account_detail_ids.unlink()
            
            d_ref = fields.Date.from_string(rec.date_reference)
            current_year = d_ref.year
            
            budget = rec._find_year_budget(current_year)
            rec.budget_id = budget and budget.id or False
            
            if not budget:
                rec.total_planned = 0.0
                rec.total_realized_to_date = 0.0
                rec.scenario_year_end = 0.0
                rec.scenario_remaining = 0.0
                rec.scenario_consumption_rate = 0.0
                rec.scenario_status = 'safe'
                continue
            
            year_start = date(current_year, 1, 1)
            period_end = d_ref
            
            budget_lines = budget.crossovered_budget_line
            if rec.budget_post_ids:
                budget_lines = budget_lines.filtered(
                    lambda l: l.general_budget_id.id in rec.budget_post_ids.ids
                )
            
            total_planned = 0.0
            total_realized_to_date = 0.0
            total_scenario_year_end = 0.0
            
            line_vals = []
            
            for line in budget_lines:
                post = line.general_budget_id
                if not post:
                    continue
                
                planned = getattr(line, 'revised_planned_amount', line.planned_amount) or 0.0
                
                realized = abs(rec._get_realized_for_period(post, line, year_start, period_end))
                
                scenario_end = rec._calculate_scenario_value(realized, post, line, d_ref, current_year)
                
                remaining = planned - scenario_end
                consumption_rate = (scenario_end / planned * 100.0) if planned else 0.0
                
                if consumption_rate >= 100:
                    status = 'exceeded'
                else:
                    status = 'normal'
                
                line_vals.append((0, 0, {
                    'scenario_id': rec.id,
                    'budget_post_id': post.id,
                    'planned_amount': planned,
                    'realized_to_date': realized,
                    'scenario_year_end': scenario_end,
                    'scenario_remaining': remaining,
                    'scenario_consumption_rate': consumption_rate,
                    'forecast_status': status,
                }))
                
                total_planned += planned
                total_realized_to_date += realized
                total_scenario_year_end += scenario_end
            
            if rec.filter_status and rec.filter_status != 'all':
                line_vals = [lv for lv in line_vals if lv[2]['forecast_status'] == rec.filter_status]
            
            rec.line_ids = line_vals
            
            rec.total_planned = total_planned
            rec.total_realized_to_date = total_realized_to_date
            rec.scenario_year_end = total_scenario_year_end
            rec.scenario_remaining = total_planned - total_scenario_year_end
            rec.scenario_consumption_rate = (total_scenario_year_end / total_planned * 100.0) if total_planned else 0.0
            
            if rec.scenario_consumption_rate >= 100:
                rec.scenario_status = 'exceeded'
            else:
                rec.scenario_status = 'normal'
            
            rec._compute_scenario_account_details(budget, budget_lines, year_start, period_end, d_ref, current_year)
    
    def _calculate_scenario_value(self, realized_to_date, post, budget_line, ref_date, current_year):
        """Calcule la valeur du scénario selon la méthode choisie"""
        if not realized_to_date or realized_to_date <= 0:
            return 0.0
        
        year_start = date(current_year, 1, 1)
        days_elapsed = (ref_date - year_start).days + 1
        
        if calendar.isleap(current_year):
            days_in_year = 366
        else:
            days_in_year = 365
        
        linear_projection = realized_to_date * (days_in_year / float(days_elapsed))
        
        if self.calculation_method == 'historical':
            growth_rate = self._calculate_growth_rate(post, budget_line, ref_date, years=3)
            growth_factor = 1 + (growth_rate / 100.0)
            historical_estimate = linear_projection * growth_factor
            return max(historical_estimate, realized_to_date)
        
        elif self.calculation_method == 'linear':
            return max(linear_projection, realized_to_date)
        
        elif self.calculation_method == 'custom':
            growth_rate = self._calculate_growth_rate(post, budget_line, ref_date, years=3)
            growth_factor = 1 + (growth_rate / 100.0)
            historical_projection = linear_projection * growth_factor
            
            adjustment_factor = 1 + (self.custom_rate / 100.0)
            custom_estimate = historical_projection * adjustment_factor
            return max(custom_estimate, realized_to_date)
        
        return max(linear_projection, realized_to_date)
    
    def _calculate_growth_rate(self, post, budget_line, ref_date, years=3):
        """Calcule le taux de croissance moyen basé sur les N dernières années"""
        current_year = ref_date.year
        ref_month = ref_date.month
        ref_day = ref_date.day
        
        realized_values = []
        
        for i in range(years + 1):
            year = current_year - i
            year_start = date(year, 1, 1)
            
            try:
                year_end = date(year, ref_month, ref_day)
            except ValueError:
                year_end = date(year, ref_month, 28)
            
            realized = self._get_realized_for_period(post, budget_line, year_start, year_end)
            realized_values.append(realized)
        
        growth_rates = []
        for i in range(len(realized_values) - 1):
            current = realized_values[i]
            previous = realized_values[i + 1]
            
            if previous and previous > 0:
                rate = ((current - previous) / previous) * 100.0
                growth_rates.append(rate)
        
        if growth_rates:
            return sum(growth_rates) / len(growth_rates)
        return 0.0
    
    def _get_realized_for_period(self, post, budget_line, start_date, end_date):
        """Récupère le montant réalisé pour un poste sur une période donnée
        Utilise une logique hybride :
        - Périodes comptables complètes avant end_date : utilise period_id
        - Période en cours contenant end_date : utilise la date réelle
        """
        account_ids = [acc.id for acc in post.account_ids]
        if not account_ids:
            return 0.0
        
        cr = self.env.cr
        str_start = fields.Date.to_string(start_date)
        str_end = fields.Date.to_string(end_date)
        
        # Requête hybride : périodes closes + période en cours
        # Stratégie : on prend les lignes dont la période est dans la plage,
        # puis on filtre par date seulement pour affiner jusqu'à la date de référence
        if budget_line.analytic_account_id:
            sql = """
                SELECT SUM(aal.amount) AS total
                FROM account_analytic_line aal
                LEFT JOIN account_move_line aml ON aal.move_id = aml.id
                LEFT JOIN account_period ap ON aml.period_id = ap.id
                WHERE aal.general_account_id = ANY(%s)
                  AND aal.account_id = %s
                  AND ap.date_start >= %s
                  AND (
                    -- Périodes complètement closes avant la date de référence
                    ap.date_stop < %s
                    OR
                    -- Période en cours : la période chevauche la date de fin, on filtre par date
                    (ap.date_start <= %s AND ap.date_stop >= %s AND aal.date <= %s)
                  )
            """
            cr.execute(sql, (account_ids, budget_line.analytic_account_id.id, 
                           str_start, str_end, str_end, str_end, str_end))
        else:
            sql = """
                SELECT SUM(aal.amount) AS total
                FROM account_analytic_line aal
                LEFT JOIN account_move_line aml ON aal.move_id = aml.id
                LEFT JOIN account_period ap ON aml.period_id = ap.id
                WHERE aal.general_account_id = ANY(%s)
                  AND ap.date_start >= %s
                  AND (
                    -- Périodes complètement closes avant la date de référence
                    ap.date_stop < %s
                    OR
                    -- Période en cours : la période chevauche la date de fin, on filtre par date
                    (ap.date_start <= %s AND ap.date_stop >= %s AND aal.date <= %s)
                  )
            """
            cr.execute(sql, (account_ids, str_start, str_end, str_end, str_end, str_end))
        
        result = cr.fetchone()
        total = result[0] if result and result[0] else 0.0
        return abs(total)
    
    def _find_year_budget(self, year):
        """Trouve le budget correspondant à une année donnée"""
        Budget = self.env['crossovered.budget']
        start = '%04d-01-01' % int(year)
        end = '%04d-12-31' % int(year)
        return Budget.search([
            ('date_from', '<=', end), 
            ('date_to', '>=', start)
        ], limit=1)
        return abs(total)
    
    def _find_year_budget(self, year):
        """Trouve le budget correspondant à une année donnée"""
        Budget = self.env['crossovered.budget']
        start = '%04d-01-01' % int(year)
        end = '%04d-12-31' % int(year)
        return Budget.search([
            ('date_from', '<=', start), 
            ('date_to', '>=', end)
        ], limit=1)
    
    def _get_realized_for_accounts_bulk(self, account_ids, budget_lines, start_date, end_date):
        """OPTIMISATION: Récupère les montants réalisés pour plusieurs comptes en UNE SEULE requête
        
        Args:
            account_ids: Liste des IDs de comptes comptables
            budget_lines: Lignes budgétaires (pour filtres analytiques)
            start_date: Date de début
            end_date: Date de fin
            
        Returns:
            dict: {account_id: montant_réalisé}
        """
        if not account_ids:
            return {}
        
        analytic_account_ids = [line.analytic_account_id.id for line in budget_lines 
                                if line.analytic_account_id]
        
        domain = [
            ('general_account_id', 'in', account_ids),
            ('date', '>=', fields.Date.to_string(start_date)),
            ('date', '<=', fields.Date.to_string(end_date)),
        ]
        
        if analytic_account_ids:
            domain.append(('account_id', 'in', analytic_account_ids))
        
        aal = self.env['account.analytic.line']
        rg = aal.read_group(domain, ['amount', 'general_account_id'], ['general_account_id'])
        
        result = {}
        for group in rg:
            account_id = group.get('general_account_id')
            if account_id:
                if isinstance(account_id, (list, tuple)):
                    account_id = account_id[0]
                result[account_id] = abs(group.get('amount', 0.0) or 0.0)
        
        return result
    
    def _compute_scenario_account_details(self, budget, budget_lines, year_start, period_end, d_ref, current_year):
        """Calcule les détails par comptes comptables reliés aux postes budgétaires pour le scénario - OPTIMISÉ"""
        account_details = {}
        
        all_account_ids = set()
        account_to_post = {}  
        account_to_line = {} 
        
        for line in budget_lines:
            post = line.general_budget_id
            if not post or not post.account_ids:
                continue
            for account in post.account_ids:
                all_account_ids.add(account.id)
                account_to_post[account.id] = post
                account_to_line[account.id] = line
        
        if not all_account_ids:
            return
        
        accounts_data = {}
        accounts = self.env['account.account'].browse(list(all_account_ids))
        for account in accounts:
            accounts_data[account.id] = {
                'code': account.code or '',
                'name': account.name or ''
            }
        
        realized_data = self._get_realized_for_accounts_bulk(
            list(all_account_ids), budget_lines, year_start, period_end
        )
        
        for account_id in all_account_ids:
            realized = realized_data.get(account_id, 0.0)
            
            if realized == 0:
                continue
            
            post = account_to_post[account_id]
            line = account_to_line[account_id]
            scenario_end = self._calculate_scenario_value(realized, post, line, d_ref, current_year)
            
            key = (post.id, account_id, line.analytic_account_id.id if line.analytic_account_id else False)
            if key not in account_details:
                account_info = accounts_data.get(account_id, {'code': '', 'name': ''})
                account_details[key] = {
                    'scenario_id': self.id,
                    'budget_post_id': post.id,
                    'budget_post_code': post.code or '',
                    'budget_post_name': post.name or '',
                    'account_id': account_id,
                    'account_code': account_info['code'],
                    'account_name': account_info['name'],
                    'realized_to_date': 0.0,
                    'scenario_year_end': 0.0,
                }
            
            account_details[key]['realized_to_date'] += realized
            account_details[key]['scenario_year_end'] += scenario_end
        
        detail_vals = [(0, 0, vals) for vals in account_details.values()]
        self.account_detail_ids = detail_vals
    
    @api.multi
    def export_scenario_to_excel(self):
        """Exporter les scénarios en Excel"""
        self.ensure_one()        
        self._compute_scenario()
        
        try:
            import xlsxwriter
        except ImportError:
            raise Exception("Le module Python 'xlsxwriter' doit être installé sur le serveur.")

        output = io.BytesIO()
        
        workbook = xlsxwriter.Workbook(output, {
            'in_memory': True,
            'strings_to_urls': False, 
            'strings_to_formulas': False,
            'default_date_format': 'dd/mm/yyyy'
        })

        fmt_title = workbook.add_format({'bold': True, 'font_size': 14})
        fmt_bold = workbook.add_format({'bold': True, 'bg_color': '#D9D9D9'})
        fmt_num = workbook.add_format({'num_format': '#,##0.00'})
        fmt_pct = workbook.add_format({'num_format': '0.00"%"'})

        ws1 = workbook.add_worksheet('Resume Global')
        row = 0
        
        ws1.write(row, 0, "Scenario Budgetaire de Fin dAnnee", fmt_title)
        row += 2
        ws1.write(row, 0, 'Date de reference', fmt_bold)
        ws1.write(row, 1, self.date_reference or '')
        row += 1
        ws1.write(row, 0, 'Budget', fmt_bold)
        budget_name = self.budget_id.name if self.budget_id else '-'
        if isinstance(budget_name, str):
            budget_name = budget_name.decode('utf-8', 'ignore') if hasattr(budget_name, 'decode') else budget_name
        ws1.write(row, 1, budget_name)
        row += 1
        ws1.write(row, 0, 'Methode de calcul', fmt_bold)
        method_dict = dict(self._fields['calculation_method'].selection)
        method_name = method_dict.get(self.calculation_method, '-')
        if isinstance(method_name, str):
            method_name = method_name.decode('utf-8', 'ignore') if hasattr(method_name, 'decode') else method_name
        ws1.write(row, 1, method_name)
        row += 1
        if self.calculation_method == 'custom':
            ws1.write(row, 0, 'Taux dajustement', fmt_bold)
            ws1.write_number(row, 1, self.custom_rate or 0.0, fmt_pct)
            row += 1
        row += 1
        
        ws1.write(row, 0, 'Budget Total', fmt_bold)
        ws1.write_number(row, 1, self.total_planned or 0.0, fmt_num)
        row += 1
        ws1.write(row, 0, 'Realise a ce jour', fmt_bold)
        ws1.write_number(row, 1, self.total_realized_to_date or 0.0, fmt_num)
        row += 1
        ws1.write(row, 0, 'Realise estime fin annee (scenario)', fmt_bold)
        ws1.write_number(row, 1, self.scenario_year_end or 0.0, fmt_num)
        row += 1
        ws1.write(row, 0, 'Restant estime fin annee (scenario)', fmt_bold)
        ws1.write_number(row, 1, self.scenario_remaining or 0.0, fmt_num)
        row += 1
        ws1.write(row, 0, 'Taux de consommation (scenario)', fmt_bold)
        ws1.write_number(row, 1, self.scenario_consumption_rate or 0.0, fmt_pct)
        row += 1
        ws1.write(row, 0, 'Statut', fmt_bold)
        status_dict = dict(self._fields['scenario_status'].selection)
        status_name = status_dict.get(self.scenario_status, '-')
        if isinstance(status_name, str):
            status_name = status_name.decode('utf-8', 'ignore') if hasattr(status_name, 'decode') else status_name
        ws1.write(row, 1, status_name)
        
        ws1.set_column(0, 0, 30)
        ws1.set_column(1, 1, 20)

        ws2 = workbook.add_worksheet('Details par Poste')
        row = 0
        ws2.write(row, 0, "Scenarios par Poste Budgetaire", fmt_title)
        row += 2
        
        headers = ['Code Poste', 'Description Poste', 'Budget Planifie', 'Realise a ce jour',
                'Realise estime fin annee', 'Restant estime fin annee', 'Taux de consommation (%)', 'Statut']
        for col, header in enumerate(headers):
            ws2.write(row, col, header, fmt_bold)
        row += 1
        
        for line in self.line_ids:
            post_code = line.budget_post_code or ''
            if isinstance(post_code, str):
                post_code = post_code.decode('utf-8', 'ignore') if hasattr(post_code, 'decode') else post_code
            
            post_name = line.budget_post_id.name or ''
            if isinstance(post_name, str):
                post_name = post_name.decode('utf-8', 'ignore') if hasattr(post_name, 'decode') else post_name
            
            status_dict = dict(line._fields['forecast_status'].selection)
            status_name = status_dict.get(line.forecast_status, '-')
            if isinstance(status_name, str):
                status_name = status_name.decode('utf-8', 'ignore') if hasattr(status_name, 'decode') else status_name
            
            ws2.write(row, 0, post_code)
            ws2.write(row, 1, post_name)
            ws2.write_number(row, 2, line.planned_amount or 0.0, fmt_num)
            ws2.write_number(row, 3, line.realized_to_date or 0.0, fmt_num)
            ws2.write_number(row, 4, line.scenario_year_end or 0.0, fmt_num)
            ws2.write_number(row, 5, line.scenario_remaining or 0.0, fmt_num)
            ws2.write_number(row, 6, line.scenario_consumption_rate or 0.0, fmt_num)
            ws2.write(row, 7, status_name)
            row += 1
        
        ws2.set_column(0, 0, 12)
        ws2.set_column(1, 1, 30)
        ws2.set_column(2, 6, 18)
        ws2.set_column(7, 7, 12)

        ws3 = workbook.add_worksheet('Comptes Comptables')
        row = 0
        ws3.write(row, 0, "Details par Compte Comptable", fmt_title)
        row += 2
        
        headers = ['Code Poste', 'Description Poste', 'Code Compte', 'Nom Compte',
                'Realise a ce jour', 'Realise estime fin annee']
        for col, header in enumerate(headers):
            ws3.write(row, col, header, fmt_bold)
        row += 1
        
        for line in self.account_detail_ids:
            post_code = line.budget_post_id.code if line.budget_post_id else ''
            if isinstance(post_code, str):
                post_code = post_code.decode('utf-8', 'ignore') if hasattr(post_code, 'decode') else post_code
            
            post_name = line.budget_post_id.name or ''
            if isinstance(post_name, str):
                post_name = post_name.decode('utf-8', 'ignore') if hasattr(post_name, 'decode') else post_name
            
            account_code = line.account_id.code if line.account_id else ''
            if isinstance(account_code, str):
                account_code = account_code.decode('utf-8', 'ignore') if hasattr(account_code, 'decode') else account_code
            
            account_name = line.account_id.name or ''
            if isinstance(account_name, str):
                account_name = account_name.decode('utf-8', 'ignore') if hasattr(account_name, 'decode') else account_name
            
            ws3.write(row, 0, post_code)
            ws3.write(row, 1, post_name)
            ws3.write(row, 2, account_code)
            ws3.write(row, 3, account_name)
            ws3.write_number(row, 4, line.realized_to_date or 0.0, fmt_num)
            ws3.write_number(row, 5, line.scenario_year_end or 0.0, fmt_num)
            row += 1
        
        ws3.set_column(0, 0, 12)
        ws3.set_column(1, 1, 30)
        ws3.set_column(2, 2, 12)
        ws3.set_column(3, 3, 35)
        ws3.set_column(4, 5, 18)

        workbook.close()
        
        try:
            file_data = output.getvalue()
        except UnicodeDecodeError:
            file_data = output.getvalue().encode('utf-8') if hasattr(output.getvalue(), 'encode') else output.getvalue()
        
        output.close()

        file_name = 'scenario_budgetaire_%s.xlsx' % (self.date_reference or '').replace('-', '')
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
            'target': 'new',
        }


class BudgetForecastScenarioLine(models.TransientModel):
    _name = 'budget.forecast.scenario.line'
    _description = 'Ligne de Scenario par Poste'
    
    scenario_id = fields.Many2one('budget.forecast.scenario', 'Scénario', ondelete='cascade')
    budget_post_id = fields.Many2one('account.budget.post', 'Poste budgétaire', required=True)
    budget_post_code = fields.Char('Code', related='budget_post_id.code', readonly=True)
    
    planned_amount = fields.Float('Budget Planifié')
    realized_to_date = fields.Float('Réalisé à ce jour')
    scenario_year_end = fields.Float('Réalisé estimé fin d\'année (scénario)')
    scenario_remaining = fields.Float('Restant estimé fin d\'année (scénario)')
    scenario_consumption_rate = fields.Float('Taux de consommation (scénario) (%)')
    
    forecast_status = fields.Selection([
        ('normal', 'Normal'),
        ('exceeded', 'Depasse')
    ], string='Statut')
    
    currency_symbol = fields.Char(string='Symbole Devise', related='scenario_id.currency_symbol', readonly=True)
    planned_amount_fmt = fields.Char('Budget Planifié (formaté)', compute='_compute_formatted_amounts', readonly=True)
    realized_to_date_fmt = fields.Char('Réalisé à ce jour (formaté)', compute='_compute_formatted_amounts', readonly=True)
    scenario_year_end_fmt = fields.Char('Réalisé estimé fin année (formaté)', compute='_compute_formatted_amounts', readonly=True)
    scenario_remaining_fmt = fields.Char('Restant estimé fin année (formaté)', compute='_compute_formatted_amounts', readonly=True)
    
    @api.depends('planned_amount', 'realized_to_date', 'scenario_year_end', 'scenario_remaining', 'currency_symbol')
    def _compute_formatted_amounts(self):
        """Formater les montants au format français avec devise"""
        for rec in self:
            currency_symbol = rec.currency_symbol or ''
            rec.planned_amount_fmt = rec._format_amount(rec.planned_amount, currency_symbol)
            rec.realized_to_date_fmt = rec._format_amount(rec.realized_to_date, currency_symbol)
            rec.scenario_year_end_fmt = rec._format_amount(rec.scenario_year_end, currency_symbol)
            rec.scenario_remaining_fmt = rec._format_amount(rec.scenario_remaining, currency_symbol)
    
    def _format_amount(self, amount, currency_symbol=''):
        """Formater un montant au format français (séparateur de milliers) avec devise"""
        try:
            formatted = u'{:,.2f}'.format(amount or 0.0).replace(',', ' ').replace('.', ',')
            if currency_symbol:
                return u'{} {}'.format(formatted, currency_symbol)
            return formatted
        except:
            return u'%.2f %s' % (amount or 0.0, currency_symbol)


class BudgetForecastScenarioAccountDetail(models.TransientModel):
    _name = 'budget.forecast.scenario.account.detail'
    _description = 'Detail par Compte Comptable pour Scenario'
    
    scenario_id = fields.Many2one('budget.forecast.scenario', 'Scénario', ondelete='cascade')
    budget_post_id = fields.Many2one('account.budget.post', 'Poste budgétaire', required=True)
    budget_post_code = fields.Char('Code', readonly=True)
    budget_post_name = fields.Char('Nom Poste', readonly=True)
    account_id = fields.Many2one('account.account', 'Compte Comptable', required=True)
    account_code = fields.Char('Code Compte', readonly=True)
    account_name = fields.Char('Nom Compte', readonly=True)
    
    realized_to_date = fields.Float('Réalisé à ce jour')
    scenario_year_end = fields.Float('Réalisé estimé fin d\'année (scénario)')
    
    currency_symbol = fields.Char(string='Symbole Devise', related='scenario_id.currency_symbol', readonly=True)
    realized_to_date_fmt = fields.Char('Réalisé à ce jour (formaté)', compute='_compute_formatted_amounts', readonly=True)
    scenario_year_end_fmt = fields.Char('Réalisé estimé fin année (formaté)', compute='_compute_formatted_amounts', readonly=True)
    
    @api.depends('realized_to_date', 'scenario_year_end', 'currency_symbol')
    def _compute_formatted_amounts(self):
        """Formater les montants au format français avec devise"""
        for rec in self:
            currency_symbol = rec.currency_symbol or ''
            rec.realized_to_date_fmt = rec._format_amount(rec.realized_to_date, currency_symbol)
            rec.scenario_year_end_fmt = rec._format_amount(rec.scenario_year_end, currency_symbol)
    
    def _format_amount(self, amount, currency_symbol=''):
        """Formater un montant au format français (séparateur de milliers) avec devise"""
        try:
            formatted = u'{:,.2f}'.format(amount or 0.0).replace(',', ' ').replace('.', ',')
            if currency_symbol:
                return u'{} {}'.format(formatted, currency_symbol)
            return formatted
        except:
            return u'%.2f %s' % (amount or 0.0, currency_symbol)
