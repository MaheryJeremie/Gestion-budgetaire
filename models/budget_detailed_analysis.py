# -*- coding: utf-8 -*-
from openerp import models, fields, api
from datetime import datetime
import base64
import io
import locale

class BudgetDetailedAnalysis(models.TransientModel):
    _name = 'budget.detailed.analysis'
    _description = 'Analyse Detaillee Budget Analytique x Comptable'
    
    year = fields.Integer('Année', required=True, default=lambda self: self.env.context.get('default_year', datetime.now().year))
    budget_id = fields.Many2one('crossovered.budget', 'Budget', readonly=True)
    detail_line_ids = fields.One2many('budget.detailed.analysis.line', 'analysis_id', 'Lignes Détail')
    
    currency_id = fields.Many2one('res.currency', string='Devise', readonly=True, compute='_compute_currency')
    currency_symbol = fields.Char(string='Symbole Devise', readonly=True, compute='_compute_currency')
    
    filter_budget_position_id = fields.Many2one('account.budget.post', 'Filtrer par Poste Budgétaire')
    filter_analytic_account_id = fields.Many2one('account.analytic.account', 'Filtrer par Compte Analytique') 
    filter_account_id = fields.Many2one('account.account', 'Filtrer par Compte Comptable')
    
    sort_order = fields.Selection([
        ('amount_asc', 'Montant croissant'),
        ('amount_desc', 'Montant décroissant')
    ], string='Tri', default='amount_desc')

    line_limit = fields.Integer('Nb lignes', default=50)
    line_offset = fields.Integer('Décalage', default=0)
    page_info = fields.Char('Page', readonly=True)
    total_items = fields.Integer('Total lignes', readonly=True)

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
    def create(self, values):
        """Créer le wizard et lancer immédiatement le calcul (pas de pagination pour simplifier)."""
        vals = dict(values or {})
        if not vals.get('year'):
            ctx_year = self.env.context.get('default_year', datetime.now().year)
            try:
                vals['year'] = int(ctx_year)
            except Exception:
                vals['year'] = datetime.now().year
        rec = super(BudgetDetailedAnalysis, self).create(vals)
        rec._compute_detailed_analysis()
        return rec
    
    @api.onchange('year')
    def _onchange_year(self):
        y = self._get_valid_year()
        if y:
            self.year = y
            self.line_offset = 0
            self._compute_detailed_analysis()
    
    @api.onchange('filter_budget_position_id', 'filter_analytic_account_id', 'filter_account_id', 'sort_order', 'line_limit')
    def _onchange_filters(self):
        y = self._get_valid_year()
        if y:
            if not self.year:
                self.year = y
            self.line_offset = 0
            self._compute_detailed_analysis()

    def _get_valid_year(self, fallback=None):
        """Return a safe integer year or None.
        - Accept ints or numeric strings.
        - Reject falsy/invalid years and use fallback/context/current year when needed.
        """
        y = self.year
        if y is None:
            y = self.env.context.get('default_year')
        try:
            y_int = int(y)
        except Exception:
            y_int = None
        if y_int and 1900 <= y_int <= 3000:
            return y_int
        fb = fallback if fallback is not None else self.env.context.get('default_year') or datetime.now().year
        try:
            fb = int(fb)
        except Exception:
            fb = datetime.now().year
        return fb
    
    @api.multi
    def _compute_detailed_analysis(self):
        for analysis in self:
            year = analysis._get_valid_year()
            if not year:
                continue
            analysis.detail_line_ids = [(5, 0, 0)]

            detail_data, debug_info = analysis._get_detailed_analysis_data()

            lines_data = []
            allowed_accounts = None
            if analysis.filter_budget_position_id:
                pos_acc_ids = analysis.filter_budget_position_id.account_ids.ids
                allowed_accounts = set(pos_acc_ids) if pos_acc_ids else None

            dbg_allowed_len = len(allowed_accounts) if allowed_accounts is not None else None
            dbg_filter_acc = analysis.filter_account_id and analysis.filter_account_id.id or None
            dbg_filter_aa = analysis.filter_analytic_account_id and analysis.filter_analytic_account_id.id or None

            for key, data in detail_data.items():
                analytic_id, account_id = key

                if analysis.filter_analytic_account_id and analytic_id != analysis.filter_analytic_account_id.id:
                    continue
                if analysis.filter_account_id and account_id != analysis.filter_account_id.id:
                    continue
                if allowed_accounts is not None and account_id not in allowed_accounts:
                    continue

                lines_data.append({
                    'analysis_id': analysis.id,
                    'analytic_account_id': analytic_id if analytic_id else False,
                    'account_id': account_id,
                    'amount': (data.get('amount') or 0.0),
                    'move_line_count': data.get('count') or 0,
                    'percentage_analytic': data.get('percentage_analytic') or 0.0,
                    'percentage_account': data.get('percentage_account') or 0.0,
                })

            if not lines_data and detail_data:
                for key, data in detail_data.items():
                    analytic_id, account_id = key
                    lines_data.append({
                        'analysis_id': analysis.id,
                        'analytic_account_id': analytic_id if analytic_id else False,
                        'account_id': account_id,
                        'amount': (data.get('amount') or 0.0),
                        'move_line_count': data.get('count') or 0,
                        'percentage_analytic': data.get('percentage_analytic') or 0.0,
                        'percentage_account': data.get('percentage_account') or 0.0,
                    })
                debug_info['filters_ignored_once'] = True

            if analysis.sort_order == 'amount_asc':
                lines_data.sort(key=lambda x: x['amount'])
            else:
                lines_data.sort(key=lambda x: x['amount'], reverse=True)

            total = len(lines_data)
            limit = max(analysis.line_limit or 50, 1)
            offset = max(analysis.line_offset or 0, 0)
            if total and offset >= total:
                offset = ((total - 1) // limit) * limit
                analysis.line_offset = offset

            page_slice = lines_data[offset:offset + limit]
            analysis.detail_line_ids = [(0, 0, data) for data in page_slice]
            analysis.total_items = total
            if total:
                a = min(offset + 1, total)
                b = min(offset + limit, total)
                analysis.page_info = u"%d–%d / %d" % (a, b, total)
            else:
                analysis.page_info = u"0 / 0"

    @api.multi
    def action_prev(self):
        for wiz in self:
            new_offset = max((wiz.line_offset or 0) - max(wiz.line_limit or 50, 1), 0)
            wiz.write({'line_offset': new_offset})
            wiz._compute_detailed_analysis()
        return True

    @api.multi
    def action_next(self):
        for wiz in self:
            new_offset = (wiz.line_offset or 0) + max(wiz.line_limit or 50, 1)
            wiz.write({'line_offset': new_offset})
            wiz._compute_detailed_analysis()
        return True
    
    def _get_detailed_analysis_data(self):
        """Récupère les données détaillées croisées analytique x comptable pour l'année sélectionnée.
        Source: account.analytic.line (plus fiable pour le croisement Analytique x Comptable).
        - Groupes: account_id (analytique), general_account_id (comptable)
        - Mesures: sum(amount) et __count
        - Convention: on retourne amount négatif multiplié par -1 pour avoir les dépenses en positif
        """
        detail_data = {}
        debug_info = {'source': 'analytic', 'aal_groups': 0, 'ml_groups': 0}
        y = self._get_valid_year()
        date_from = '%s-01-01' % y
        date_to = '%s-12-31' % y
        
        expense_account_ids = self.env['account.account'].search([('code', 'like', '6%')]).ids
        expense_account_ids_set = set(expense_account_ids)
        domain = [
            ('date', '>=', date_from),
            ('date', '<=', date_to),
            ('account_id', '!=', False),
            ('general_account_id', '!=', False),
            ('general_account_id.code', 'like', '6%'),
        ]
        if self.filter_budget_position_id:
            pos_acc_ids = self.filter_budget_position_id.account_ids.ids
            if pos_acc_ids:
                domain.append(('general_account_id', 'in', pos_acc_ids))
        if self.filter_account_id:
            domain.append(('general_account_id', '=', self.filter_account_id.id))
        if self.filter_analytic_account_id:
            domain.append(('account_id', '=', self.filter_analytic_account_id.id))

        rg = self.env['account.analytic.line'].read_group(
            domain,
            ['amount', '__count', 'account_id', 'general_account_id'],
            ['account_id', 'general_account_id']
        )
        debug_info['aal_groups'] = len(rg) if rg else 0

        totals_by_analytic = {}
        totals_by_account = {}

        def _gid(v):
            try:
                return v[0] if isinstance(v, (list, tuple)) else v
            except Exception:
                return v

        for r in rg:
            analytic = r.get('account_id')
            account = r.get('general_account_id')
            analytic_id = _gid(analytic)
            account_id = _gid(account)
            if not analytic_id or not account_id:
                continue
            amount_sum = r.get('amount', 0.0) or 0.0
            amount = -amount_sum
            count = r.get('__count', 0) or 0

            key = (analytic_id, account_id)
            detail_data[key] = {
                'amount': amount,
                'count': count,
                'percentage_analytic': 0.0,
                'percentage_account': 0.0,
            }

            totals_by_analytic[analytic_id] = totals_by_analytic.get(analytic_id, 0.0) + abs(amount)
            totals_by_account[account_id] = totals_by_account.get(account_id, 0.0) + abs(amount)

        for key, vals in detail_data.items():
            analytic_id, account_id = key
            amount_abs = abs(vals['amount'] or 0.0)
            tot_a = totals_by_analytic.get(analytic_id) or 0.0
            tot_c = totals_by_account.get(account_id) or 0.0
            vals['percentage_analytic'] = (amount_abs / tot_a * 100.0) if tot_a else 0.0
            vals['percentage_account'] = (amount_abs / tot_c * 100.0) if tot_c else 0.0

        if not detail_data:
            debug_info['source'] = 'move'
            ml_domain = [
                ('date', '>=', date_from),
                ('date', '<=', date_to),
                ('analytic_account_id', '!=', False),
                ('account_id.code', 'like', '6%'), 
            ]
            if self.filter_budget_position_id:
                pos_acc_ids = self.filter_budget_position_id.account_ids.ids
                if pos_acc_ids:
                    ml_domain.append(('account_id', 'in', pos_acc_ids))
            if self.filter_account_id:
                ml_domain.append(('account_id', '=', self.filter_account_id.id))
            if self.filter_analytic_account_id:
                ml_domain.append(('analytic_account_id', '=', self.filter_analytic_account_id.id))

            rg2 = self.env['account.move.line'].read_group(
                ml_domain,
                ['debit', 'credit', '__count', 'analytic_account_id', 'account_id'],
                ['analytic_account_id', 'account_id']
            )
            debug_info['ml_groups'] = len(rg2) if rg2 else 0

            totals_by_analytic = {}
            totals_by_account = {}
            for r in rg2:
                analytic = r.get('analytic_account_id')
                account = r.get('account_id')
                analytic_id = _gid(analytic)
                account_id = _gid(account)
                if not analytic_id or not account_id:
                    continue
                amount = (r.get('debit', 0.0) or 0.0) - (r.get('credit', 0.0) or 0.0)
                count = r.get('__count', 0) or 0
                key = (analytic_id, account_id)
                detail_data[key] = {
                    'amount': amount,
                    'count': count,
                    'percentage_analytic': 0.0,
                    'percentage_account': 0.0,
                }
                totals_by_analytic[analytic_id] = totals_by_analytic.get(analytic_id, 0.0) + abs(amount)
                totals_by_account[account_id] = totals_by_account.get(account_id, 0.0) + abs(amount)

            for key, vals in detail_data.items():
                analytic_id, account_id = key
                amount_abs = abs(vals['amount'] or 0.0)
                tot_a = totals_by_analytic.get(analytic_id) or 0.0
                tot_c = totals_by_account.get(account_id) or 0.0
                vals['percentage_analytic'] = (amount_abs / tot_a * 100.0) if tot_a else 0.0
                vals['percentage_account'] = (amount_abs / tot_c * 100.0) if tot_c else 0.0

        if not detail_data:
            cr = self.env.cr
            debug_info['source'] = 'sql_aal'
            # Utiliser la période comptable au lieu de la date pour éviter les erreurs
            # quand une écriture est datée dans une mauvaise année mais dans la bonne période
            where = ["aal.account_id IS NOT NULL", "aal.general_account_id IS NOT NULL"]
            where.append("""(
                (ap.date_start BETWEEN %s AND %s) 
                OR (ap.date_stop BETWEEN %s AND %s)
                OR (ap.date_start <= %s AND ap.date_stop >= %s)
            )""")
            params = [date_from, date_to, date_from, date_to, date_from, date_to]
            if self.filter_budget_position_id and self.filter_budget_position_id.account_ids:
                ids_str = ','.join(str(x) for x in self.filter_budget_position_id.account_ids.ids)
                where.append("aal.general_account_id IN (%s)" % ids_str)
            if self.filter_account_id:
                where.append("aal.general_account_id = %s")
                params.append(self.filter_account_id.id)
            if self.filter_analytic_account_id:
                where.append("aal.account_id = %s")
                params.append(self.filter_analytic_account_id.id)
            if expense_account_ids:
                ids_str_exp = ','.join(str(x) for x in expense_account_ids)
                where.append("aal.general_account_id IN (%s)" % ids_str_exp)
            sql = """
                SELECT aal.account_id, aal.general_account_id, COUNT(*) AS n, SUM(aal.amount) AS sum_amount
                FROM account_analytic_line aal
                LEFT JOIN account_move_line aml ON aal.move_id = aml.id
                LEFT JOIN account_period ap ON aml.period_id = ap.id
                WHERE %s
                GROUP BY aal.account_id, aal.general_account_id
            """ % (' AND '.join(where))
            cr.execute(sql, params)
            rows = cr.fetchall()
            debug_info['sql_aal_groups'] = len(rows)
            totals_by_analytic = {}
            totals_by_account = {}
            for account_id, general_account_id, n, sum_amount in rows:
                if not account_id or not general_account_id:
                    continue
                amount = -(sum_amount or 0.0)
                key = (int(account_id), int(general_account_id))
                detail_data[key] = {
                    'amount': amount,
                    'count': int(n or 0),
                    'percentage_analytic': 0.0,
                    'percentage_account': 0.0,
                }
                totals_by_analytic[key[0]] = totals_by_analytic.get(key[0], 0.0) + abs(amount)
                totals_by_account[key[1]] = totals_by_account.get(key[1], 0.0) + abs(amount)
            for key, vals in detail_data.items():
                aa, acc = key
                amount_abs = abs(vals['amount'] or 0.0)
                tot_a = totals_by_analytic.get(aa) or 0.0
                tot_c = totals_by_account.get(acc) or 0.0
                vals['percentage_analytic'] = (amount_abs / tot_a * 100.0) if tot_a else 0.0
                vals['percentage_account'] = (amount_abs / tot_c * 100.0) if tot_c else 0.0

        if not detail_data:
            cr = self.env.cr
            debug_info['source'] = 'sql_move'
            where = ["date >= %s", "date <= %s", "analytic_account_id IS NOT NULL"]
            params = [date_from, date_to]
            if self.filter_budget_position_id and self.filter_budget_position_id.account_ids:
                ids_str = ','.join(str(x) for x in self.filter_budget_position_id.account_ids.ids)
                where.append("account_id IN (%s)" % ids_str)
            if self.filter_account_id:
                where.append("account_id = %s")
                params.append(self.filter_account_id.id)
            if self.filter_analytic_account_id:
                where.append("analytic_account_id = %s")
                params.append(self.filter_analytic_account_id.id)
            if expense_account_ids:
                ids_str_exp = ','.join(str(x) for x in expense_account_ids)
                where.append("account_id IN (%s)" % ids_str_exp)
            sql = """
                SELECT analytic_account_id, account_id, COUNT(*) AS n, SUM(debit - credit) AS sum_amount
                FROM account_move_line
                WHERE %s
                GROUP BY analytic_account_id, account_id
            """ % (' AND '.join(where))
            cr.execute(sql, params)
            rows = cr.fetchall()
            debug_info['sql_ml_groups'] = len(rows)
            totals_by_analytic = {}
            totals_by_account = {}
            for analytic_account_id, account_id, n, sum_amount in rows:
                if not analytic_account_id or not account_id:
                    continue
                amount = (sum_amount or 0.0)
                key = (int(analytic_account_id), int(account_id))
                detail_data[key] = {
                    'amount': amount,
                    'count': int(n or 0),
                    'percentage_analytic': 0.0,
                    'percentage_account': 0.0,
                }
                totals_by_analytic[key[0]] = totals_by_analytic.get(key[0], 0.0) + abs(amount)
                totals_by_account[key[1]] = totals_by_account.get(key[1], 0.0) + abs(amount)
            for key, vals in detail_data.items():
                aa, acc = key
                amount_abs = abs(vals['amount'] or 0.0)
                tot_a = totals_by_analytic.get(aa) or 0.0
                tot_c = totals_by_account.get(acc) or 0.0
                vals['percentage_analytic'] = (amount_abs / tot_a * 100.0) if tot_a else 0.0
                vals['percentage_account'] = (amount_abs / tot_c * 100.0) if tot_c else 0.0
        debug_info['detail_groups'] = len(detail_data)
        try:
            first_key = next(iter(detail_data)) if detail_data else None
            if first_key:
                debug_info['dg_first'] = {'aa': first_key[0], 'acc': first_key[1]}
        except Exception:
            pass
        return detail_data, debug_info
    
    @api.multi
    def export_detailed_analysis_to_excel(self):
        """Exporter l'analyse détaillée en Excel"""
        self.ensure_one()
        export_year = self._get_valid_year()
        try:
            import xlsxwriter
        except ImportError:
            raise Exception("Le module Python 'xlsxwriter' doit être installé sur le serveur.")

        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})

        ws = workbook.add_worksheet(u'Analyse détaillée')
        fmt_title = workbook.add_format({'bold': True, 'font_size': 14})
        fmt_bold = workbook.add_format({'bold': True})
        fmt_num = workbook.add_format({'num_format': '#,##0.00'})
        fmt_int = workbook.add_format({'num_format': '#,##0'})

        ws.write(0, 0, u"Analyse détaillée du budget - Année %s" % export_year, fmt_title)

        row = 2
        ws.write(row, 0, u'Filtres', fmt_bold); row += 1
        ws.write(row, 0, u'Poste budgétaire'); ws.write(row, 1, self.filter_budget_position_id and self.filter_budget_position_id.name or u'-'); row += 1
        ws.write(row, 0, u'Compte analytique'); ws.write(row, 1, self.filter_analytic_account_id and self.filter_analytic_account_id.name or u'-'); row += 1
        ws.write(row, 0, u'Compte comptable'); ws.write(row, 1, self.filter_account_id and (self.filter_account_id.code + ' ' + self.filter_account_id.name) or u'-'); row += 2

        headers = [
            u'Compte Analytique',
            u'Compte Comptable',
            u'Codes Postes',
            u'Descriptions Postes',
            u'Montant',
            u'Nb Écritures',
            u'% du Compte Analytique',
            u'% du Compte Comptable',
        ]
        for col, head in enumerate(headers):
            ws.write(row, col, head, fmt_bold)
        row += 1

        lines_data = []
        detail_data, _debug = self._get_detailed_analysis_data()
        allowed_accounts = None
        if self.filter_budget_position_id:
            pos_acc_ids = self.filter_budget_position_id.account_ids.ids
            allowed_accounts = set(pos_acc_ids) if pos_acc_ids else None

        for key, data in detail_data.items():
            analytic_id, account_id = key

            if self.filter_analytic_account_id and analytic_id != self.filter_analytic_account_id.id:
                continue
            if self.filter_account_id and account_id != self.filter_account_id.id:
                continue
            if allowed_accounts is not None and account_id not in allowed_accounts:
                continue

            lines_data.append({
                'analytic_account_id': analytic_id if analytic_id else False,
                'account_id': account_id,
                'amount': (data['amount'] or 0.0),
                'move_line_count': data['count'] or 0,
                'percentage_analytic': data['percentage_analytic'] or 0.0,
                'percentage_account': data['percentage_account'] or 0.0,
            })

            if self.sort_order == 'amount_asc':
                lines_data.sort(key=lambda x: x['amount'])
            else:
                lines_data.sort(key=lambda x: x['amount'], reverse=True)

            Analytic = self.env['account.analytic.account']
            Account = self.env['account.account']
            aa_ids = list({l['analytic_account_id'] for l in lines_data if l['analytic_account_id']})
            acc_ids = list({l['account_id'] for l in lines_data if l['account_id']})
            aa_map = {a.id: a for a in Analytic.browse(aa_ids)} if aa_ids else {}
            acc_map = {a.id: a for a in Account.browse(acc_ids)} if acc_ids else {}

            acc_to_posts = {}
            if acc_ids:
                posts = self.env['account.budget.post'].search([('account_ids', 'in', acc_ids)])
                tmp_codes = {}
                tmp_names = {}
                for post in posts:
                    for acc in post.account_ids:
                        if acc.id in acc_ids:
                            tmp_codes.setdefault(acc.id, set()).add(post.code or u'')
                            tmp_names.setdefault(acc.id, set()).add(post.name or u'')
                for acc_id in acc_ids:
                    codes_str = ', '.join(sorted([c for c in tmp_codes.get(acc_id, set()) if c]))
                    names_str = ', '.join(sorted([n for n in tmp_names.get(acc_id, set()) if n]))
                    acc_to_posts[acc_id] = (codes_str, names_str)

            for data in lines_data:
                aa = aa_map.get(data['analytic_account_id'])
                acc = acc_map.get(data['account_id'])
                analytic_name = (aa and aa.name) or u'-'
                account_name = (acc and ((acc.code or u'') + ' ' + (acc.name or u''))) or u'-'
                cp, np = acc_to_posts.get(data['account_id'], (u'', u''))
                ws.write(row, 0, analytic_name)
                ws.write(row, 1, account_name)
                ws.write(row, 2, cp or u'-')
                ws.write(row, 3, np or u'-')
                ws.write_number(row, 4, data.get('amount', 0.0), fmt_num)
                ws.write_number(row, 5, int(data.get('move_line_count', 0) or 0), fmt_int)
                ws.write_number(row, 6, data.get('percentage_analytic', 0.0), fmt_num)
                ws.write_number(row, 7, data.get('percentage_account', 0.0), fmt_num)
                row += 1

            ws.set_column(0, 0, 30)
            ws.set_column(1, 1, 40)
            ws.set_column(2, 2, 22)
            ws.set_column(3, 3, 36)
            ws.set_column(4, 7, 18)

            workbook.close()
            output.seek(0)
        file_data = output.read()
        output.close()

        file_name = 'analyse_detaillee_budget_%s.xlsx' % export_year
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
class BudgetDetailedAnalysisLine(models.TransientModel):
    _name = 'budget.detailed.analysis.line'
    _description = 'Ligne Analyse Détaillée'
    
    analysis_id = fields.Many2one('budget.detailed.analysis', 'Analyse')
    analytic_account_id = fields.Many2one('account.analytic.account', 'Compte Analytique')
    account_id = fields.Many2one('account.account', 'Compte Comptable', required=True)
    budget_position_ids = fields.Many2many('account.budget.post', 
                                          compute='_compute_budget_positions',
                                          string='Postes Budgétaires')
    budget_position_codes = fields.Char('Codes Postes', compute='_compute_budget_position_codes', store=False)
    budget_position_names = fields.Char('Descriptions Postes', compute='_compute_budget_position_names', store=False)

    amount = fields.Float('Montant')
    move_line_count = fields.Integer('Nb Écritures')
    percentage_analytic = fields.Float('% du Compte Analytique')
    percentage_account = fields.Float('% du Compte Comptable')
    
    currency_symbol = fields.Char(string='Symbole Devise', related='analysis_id.currency_symbol', readonly=True)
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
    
    @api.depends('account_id')
    def _compute_budget_positions(self):
        """Calcule les postes budgétaires associés au compte comptable"""
        account_ids = [acc_id for acc_id in self.mapped('account_id.id') if acc_id]
        if not account_ids:
            for line in self:
                line.budget_position_ids = False
            return

        posts = self.env['account.budget.post'].search([('account_ids', 'in', account_ids)])
        map_acc_posts = {acc_id: self.env['account.budget.post'] for acc_id in account_ids}
        for post in posts:
            for acc in post.account_ids:
                if acc.id in map_acc_posts:
                    map_acc_posts[acc.id] |= post
                else:
                    map_acc_posts[acc.id] = post
        for line in self:
            line.budget_position_ids = map_acc_posts.get(line.account_id.id, self.env['account.budget.post'])
    
    @api.depends('budget_position_ids')
    def _compute_budget_position_codes(self):
        """Calcule les codes des postes budgétaires séparés par des virgules"""
        for line in self:
            if line.budget_position_ids:
                codes = [post.code for post in line.budget_position_ids if post.code]
                line.budget_position_codes = ', '.join(codes) if codes else ''
            else:
                line.budget_position_codes = ''

    @api.depends('budget_position_ids')
    def _compute_budget_position_names(self):
        """Calcule les descriptions des postes budgétaires séparées par des virgules"""
        for line in self:
            if line.budget_position_ids:
                names = [post.name for post in line.budget_position_ids if post.name]
                line.budget_position_names = ', '.join(names) if names else ''
            else:
                line.budget_position_names = ''
    
    
