# -*- coding: utf-8 -*-
from openerp import models, fields, api
from openerp.exceptions import Warning, ValidationError

class CrossoveredBudgetExtended(models.Model):
    _inherit = 'crossovered.budget'
    
    @api.constrains('date_from', 'date_to')
    def _check_annual_budget_dates(self):
        """Vérifier que le budget est annuel (1er janvier au 31 décembre)."""
        for budget in self:
            if budget.date_from and budget.date_to:
                date_from = fields.Date.from_string(budget.date_from)
                date_to = fields.Date.from_string(budget.date_to)
                
                if date_from.month != 1 or date_from.day != 1:
                    raise ValidationError(
                        u"La date de début du budget doit être le 1er janvier. "
                        u"Date actuelle: %s" % budget.date_from
                    )
                
                if date_to.month != 12 or date_to.day != 31:
                    raise ValidationError(
                        u"La date de fin du budget doit être le 31 décembre. "
                        u"Date actuelle: %s" % budget.date_to
                    )
                
                if date_from.year != date_to.year:
                    raise ValidationError(
                        u"Le budget doit couvrir une seule année. "
                        u"Dates actuelles: %s à %s" % (budget.date_from, budget.date_to)
                    )
    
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
    
    @api.multi
    @api.depends('crossovered_budget_line', 'crossovered_budget_line.revised_planned_amount', 'crossovered_budget_line.practical_amount')
    def _compute_budget_status(self):
        for budget in self:
            total_planned = sum(getattr(line, 'revised_planned_amount', line.planned_amount) for line in budget.crossovered_budget_line)
            total_practical = sum(line.practical_amount for line in budget.crossovered_budget_line)
            
            if total_planned > 0:
                consumption_rate = (total_practical / total_planned) * 100
            else:
                consumption_rate = 0
                
            budget.total_planned_amount = total_planned
            budget.total_practical_amount = total_practical
            budget.consumption_rate = consumption_rate 
            budget.remaining_amount = total_planned - total_practical
            
            if consumption_rate >= 100:
                budget.budget_status = 'exceeded'
            elif consumption_rate >= 90:
                budget.budget_status = 'critical'
            elif consumption_rate >= 75:
                budget.budget_status = 'warning'
            else:
                budget.budget_status = 'normal'
    
    total_planned_amount = fields.Float('Montant Total Planifié', compute='_compute_budget_status', store=False)
    total_practical_amount = fields.Float('Montant Total Réalisé', compute='_compute_budget_status', store=False)
    consumption_rate = fields.Float('Taux de Consommation (%)', compute='_compute_budget_status', store=False)
    remaining_amount = fields.Float('Montant Restant', compute='_compute_budget_status', store=False)
    budget_status = fields.Selection([
        ('normal', 'Normal'),
        ('warning', 'Attention'),
        ('critical', 'Critique'),
        ('exceeded', 'Dépassé')
    ], string='Statut Budget', compute='_compute_budget_status', store=False)

class crossovered_budget_lines_extension(models.Model):
    _inherit = "crossovered.budget.lines"
    
    _sql_constraints = [
        ('unique_budget_post_per_budget', 
         'unique(crossovered_budget_id, general_budget_id)',
         u'Une seule ligne de budget est autorisée par poste budgétaire dans un budget !')
    ]
    
    @api.model
    def default_get(self, fields_list):
        """
        Pre-fill line dates from the related budget when creating a new line.
        Looks for default_crossovered_budget_id (standard in one2many context),
        fallback to active_id if applicable.
        """
        res = super(crossovered_budget_lines_extension, self).default_get(fields_list)
        ctx = self.env.context or {}
        budget_id = ctx.get('default_crossovered_budget_id') or ctx.get('crossovered_budget_id') or ctx.get('active_id')
        if budget_id:
            budget = self.env['crossovered.budget'].browse(budget_id)
            if budget and budget.date_from and budget.date_to:
                if 'date_from' in fields_list and not res.get('date_from'):
                    res['date_from'] = budget.date_from
                if 'date_to' in fields_list and not res.get('date_to'):
                    res['date_to'] = budget.date_to
        return res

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
        """Vérifier que la date de début est antérieure à la date de fin et que les dates couvrent l'année entière."""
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

    @api.onchange('crossovered_budget_id')
    def _onchange_crossovered_budget_id_set_dates(self):
        """When the budget is changed on the line, keep dates in sync."""
        if self.crossovered_budget_id:
            self.date_from = self.crossovered_budget_id.date_from
            self.date_to = self.crossovered_budget_id.date_to

    @api.model
    def create(self, vals):
        """
        Ensure dates are set from the budget if missing when creating via RPC.
        """
        if 'planned_amount' in vals and vals.get('planned_amount') and vals['planned_amount'] < 0:
            raise ValidationError(u"Le montant planifié ne peut pas être négatif.")
        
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
        
        if (not vals.get('date_from') or not vals.get('date_to')) and vals.get('crossovered_budget_id'):
            budget = self.env['crossovered.budget'].browse(vals['crossovered_budget_id'])
            if budget:
                vals.setdefault('date_from', budget.date_from)
                vals.setdefault('date_to', budget.date_to)
        return super(crossovered_budget_lines_extension, self).create(vals)

    def _prac_amt(self, cr, uid, ids, context=None):
        res = {}
        if context is None:
            context = {}
        account_obj = self.pool.get('account.account')

        lines = self.browse(cr, uid, ids, context=context)
        line_accounts_map = {}
        date_groups = {}
        for line in lines:
            if not line.general_budget_id:
                raise ValidationError(u"La ligne de budget doit avoir un poste budgétaire associé.")
            acc_ids = [x.id for x in line.general_budget_id.account_ids]
            if not acc_ids:
                raise ValidationError(u"Le poste budgétaire '%s' n'a pas de comptes comptables associés !" % (line.general_budget_id.name or ''))
            expanded = account_obj._get_children_and_consol(cr, uid, acc_ids, context=context) or []
            line_accounts_map[line.id] = expanded
            key = (line.date_from, line.date_to)
            date_groups.setdefault(key, {'line_ids': [], 'all_accounts': set()})
            date_groups[key]['line_ids'].append(line.id)
            date_groups[key]['all_accounts'].update(expanded)

        for (date_from, date_to), payload in date_groups.items():
            all_accounts = list(payload['all_accounts']) or [0]
            # Utiliser la période comptable au lieu de la date pour éviter les erreurs
            # quand une écriture est datée dans une mauvaise année mais dans la bonne période
            cr.execute(
                """
                SELECT aal.general_account_id, SUM(aal.amount) AS total
                FROM account_analytic_line aal
                LEFT JOIN account_move_line aml ON aal.move_id = aml.id
                LEFT JOIN account_period ap ON aml.period_id = ap.id
                WHERE aal.general_account_id = ANY(%s)
                  AND (
                    (ap.date_start BETWEEN to_date(%s,'yyyy-mm-dd') AND to_date(%s,'yyyy-mm-dd'))
                    OR (ap.date_stop BETWEEN to_date(%s,'yyyy-mm-dd') AND to_date(%s,'yyyy-mm-dd'))
                    OR (ap.date_start <= to_date(%s,'yyyy-mm-dd') AND ap.date_stop >= to_date(%s,'yyyy-mm-dd'))
                  )
                GROUP BY aal.general_account_id
                """,
                (all_accounts, date_from, date_to, date_from, date_to, date_from, date_to,)
            )
            rows = cr.fetchall() or []
            sums_by_acc = {acc_id: (total or 0.0) for (acc_id, total) in rows}

            for line_id in payload['line_ids']:
                accs = line_accounts_map.get(line_id, [])
                total = 0.0
                if accs:
                    for a in accs:
                        total += sums_by_acc.get(a, 0.0)
                res[line_id] = abs(total)

        return res


