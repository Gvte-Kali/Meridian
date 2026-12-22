"""Local CSV regression tests. No network or production data."""
import csv
import io
import json
import sqlite3
import unittest
from decimal import Decimal
from types import SimpleNamespace
from uuid import UUID

from portfolio import imports, trade, ledger
from portfolio.admin import SCHEMA


def line(n=1, **fields):
    entry = dict(datetime='2026-01-02T10:00:00Z', date='2026-01-02', account_type='DEFAULT',
                 category='CASH', type='CUSTOMER_INPAYMENT', amount='10', currency='EUR',
                 transaction_id=str(UUID(int=n)))
    entry.update(fields)
    return entry


def buy(n=1, **overrides):
    data = dict(type='BUY', category='TRADING', asset_class='STOCK', shares='2',
                price='10', amount='-21', fee='-1', symbol='US0378331005')
    return line(n, **(data | overrides))


def csv_text(*rows):
    out = io.StringIO()
    writer = csv.DictWriter(out, list(reversed(trade.HEADERS)))
    writer.writeheader()
    writer.writerows(rows)
    return '\ufeff' + out.getvalue()


class CSVTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.executescript('PRAGMA foreign_keys=ON;' + SCHEMA + """
            ALTER TABLE batch ADD COLUMN filename TEXT;
            CREATE TABLE broker_identity(batch REFERENCES batch ON DELETE CASCADE, isin, name);
            CREATE TABLE transfer_hint(batch REFERENCES batch ON DELETE CASCADE, uid, hint);
            UPDATE book SET kind='CTO' WHERE kind='DEFAULT';
            INSERT INTO profile(name) VALUES('Second');
            INSERT INTO book(owner,name,kind) VALUES(2,'CTO','CTO');
            CREATE TABLE import_rule(owner INTEGER, kind TEXT, classification TEXT, PRIMARY KEY(owner,kind));
        """)
        imports.migrate(self.db)
        imports.migrate(self.db)

    def preview(self,*rows,owner=1):
        file = SimpleNamespace(filename='test.csv', file=io.BytesIO(csv_text(*rows).encode()))
        context = {}
        with self.db:
            imports.preview(self.db, owner, 1, dict(file=file, DEFAULT=2 if owner==1 else 3, PEA=1), context)
        return context

    def form(self,c):
        return dict(id=c['batch'], review_token=c['review_token'])

    def review(self,c,remember=True):
        result = {}
        with self.db:
            imports.review(self.db,1,1,dict(**self.form(c),class_0='income',
                           remember_0='yes' if remember else 'no'),result)
        return result

    def confirm(self,c,owner=1):
        with self.db:
            imports.confirm(self.db, owner, 1, self.form(c))
            self.db.execute("UPDATE batch SET state='validé' WHERE id=?", (c['batch'],))

    def test_income_tax_reward_spending_and_transfer(self):
        c = self.preview(line(),line(2,type='DIVIDEND',amount='1.02'),line(3,type='TAX_OPTIMIZATION',amount='-1'),
                         line(4,type='BENEFITS_SAVEBACK'),line(5,type='CARD_TRANSACTION',amount='-4'),
                         line(6,type='TRANSFER_OUT',amount='-5'),line(7,type='TRANSFER_IN',amount='5',account_type='PEA'))
        result=c['report']['accounting']
        self.assertEqual(result['matched_pairs'],1)
        cash=result['cash'][0]
        self.assertEqual([cash[x] for x in ('identified_deposits','income','tax','rewards','spending','declared')],
                         [10, Decimal('1.02'),-1,10,-4,Decimal('11.02')])

    def test_sale_and_ambiguity(self):
        sale=buy(2,type='SELL',shares='-1',price='12',amount='11')
        pos=self.preview(buy(),sale)['report']['accounting']['positions'][0]
        self.assertEqual((pos['quantity'],pos['cost'],pos['realized']),(1,Decimal('10.5'),Decimal('0.5')))
        self.assertTrue(self.preview(sale)['report']['accounting']['positions'][0]['incomplete'])
        self.assertTrue(self.preview(buy(amount='-50'))['report']['accounting']['positions'][0]['uncertain'])

    def test_unknown_and_rule_lifecycle(self):
        c=self.preview(line(type='CUSTOM_CREDIT'))
        with self.assertRaises(ValueError):
            self.confirm(c)
        reviewed=self.review(c)
        self.assertEqual(imports.rules(self.db,1),{})
        self.confirm(reviewed)
        self.assertEqual(imports.rules(self.db,1),{'CUSTOM_CREDIT':'income'})
        self.assertFalse(imports.rules(self.db,2))
        with self.db:
            imports.manage(self.db,1,dict(action='edit_rule',kind='CUSTOM_CREDIT',old='income',category='other'))
        again=self.preview(line(type='CUSTOM_CREDIT'),line(2,type='CUSTOM_CREDIT'))
        self.assertEqual([e['classification'] for e in again['preview']],['income','other'])
        self.confirm(again)
        imports.manage(self.db,1,dict(action='delete_rule',kind='CUSTOM_CREDIT',old='other'))
        self.assertFalse(imports.rules(self.db,1))
        self.assertEqual(self.preview(line(type='CUSTOM_CREDIT'))['added'],0)

    def test_isolated_profiles(self):
        self.confirm(self.preview(line()))
        self.confirm(self.preview(line(amount='45'),owner=2),2)
        self.assertEqual(ledger.events(self.db,1)[0][1]['amount'],'10')
        self.assertEqual(ledger.events(self.db,2)[0][1]['amount'],'45')
        with self.assertRaises(ValueError):
            imports.load(self.db,2,1)

    def test_review_not_persisted_without_consent(self):
        reviewed=self.review(self.preview(line(type='UNLISTED')),False)
        self.confirm(reviewed)
        self.assertFalse(imports.rules(self.db,1))
        self.assertIn('UNLISTED',self.preview(line(2,type='UNLISTED'))['report']['groups'])

    def test_expired_actor_and_replay(self):
        c=self.preview(line())
        with self.assertRaises(ValueError):
            imports.confirm(self.db,1,9,self.form(c))
        newer=self.preview(line(2))
        with self.assertRaises(ValueError):
            self.confirm(c)
        self.confirm(newer)
        with self.assertRaises(ValueError):
            self.confirm(newer)

    def test_rollback_after_rule_creation(self):
        c=self.review(self.preview(line(type='FOO')))
        with self.assertRaises(RuntimeError), self.db:
            imports.confirm(self.db,1,1,self.form(c))
            raise RuntimeError('simulated failure')
        self.assertFalse(imports.rules(self.db,1))
        self.assertFalse(ledger.events(self.db,1))

    def test_benefits_require_evidence(self):
        c=self.preview(buy(description='Round Up'),buy(2,name='Visa'),buy(3,description='Amazon saveback bonus'),
                       line(4,type='BENEFITS_SAVEBACK'),buy(5,description='Saveback'),line(6,description='Round-up'))
        self.assertEqual(c['report']['markers'],{'Round-up':1,'Saveback':2})
        self.confirm(c)
        self.assertEqual(len(imports.benefits(self.db,1)),3)
        self.assertIn('import_issues',self.preview(buy(description='Saveback')))

    def test_oversized_csv_rejected_before_storing_batch(self):
        file = SimpleNamespace(filename='large.csv', file=io.BytesIO(b'x' * (12 * 1024 * 1024 + 1)))
        with self.assertRaisesRegex(ValueError, "12 Mio"):
            with self.db:
                imports.preview(self.db, 1, 1, dict(file=file), {})
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM batch").fetchone()[0], 0)

    def test_no_partial_import(self):
        c=self.preview(line(),line(2,currency='USD'),buy(3,type='UNKNOWN'),line(4,amount='NaN'),
                       line(5,type='X',shares='2'),line(6,transaction_id='bad'))
        self.assertEqual([x['line'] for x in c['import_issues']],[3,4,5,6,7])
        self.assertEqual(c['read_count'],6)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM batch").fetchone()[0],0)

    def test_duplicate_overlap_conflict_and_delete(self):
        c=self.preview(line(),line(amount='10.00'),line(2))
        self.assertEqual((c['added'],c['report']['repeats']),(2,1))
        self.confirm(c)
        self.assertIn('import_issues',self.preview(line(amount='11')))
        self.assertIn('import_issues',self.preview(line(3),line(3,amount='22')))
        overlap=self.preview(line(2),line(3))
        self.assertEqual(overlap['added'],1)
        self.confirm(overlap)
        self.assertEqual(len(ledger.events(self.db,1)),3)
        self.db.execute('DELETE FROM batch WHERE id=?',(c['batch'],))
        self.assertEqual(len(ledger.events(self.db,1)),2)
        self.assertEqual(self.db.execute("SELECT count(*) FROM import_report").fetchone()[0],1)

    def test_legacy_report_without_metadata(self):
        parsed,_=trade.parse(csv_text(line()),ledger.valid_isin)
        self.db.execute("INSERT INTO batch(owner,state,events,other) VALUES(1,'validé',?,2)",(json.dumps(parsed),))
        row, entries, data=imports.load(self.db,1,1)
        context={}
        imports.show(context,1,row['filename'],entries,data)
        self.assertFalse(context['report']['data'])
        self.assertEqual(self.preview(line())['added'],0)

    def test_rule_edited_before_validation(self):
        self.confirm(self.review(self.preview(line(type="UNKNOWN_CREDIT"))))
        c = self.preview(line(2,type="UNKNOWN_CREDIT"))
        with self.db:
            imports.manage(self.db,1,dict(action="edit_rule",kind="UNKNOWN_CREDIT",
                                         old="income",category="tax"))
        with self.assertRaises(ValueError):
            self.confirm(c)
        self.assertEqual(len(ledger.events(self.db,1)),1)

    def test_more_than_fifty_unknown_types(self):
        c = self.preview(*(line(i,type=f"CODE_{i:03d}") for i in range(51)))
        result = {}
        fields = {f"class_{i}":"spending" for i in range(50)}
        with self.db:
            imports.review(self.db,1,1,self.form(c)|fields,result)
        self.assertEqual(len(result["report"]["groups"]),1)
        self.confirm(self.review(result,False))
        self.assertEqual(len(ledger.events(self.db,1)),51)

    def test_invalid_headers_and_missing_fields(self):
        with self.assertRaises(ValueError):
            trade.parse("date,amount\n",ledger.valid_isin)
        _, issues = trade.parse(csv_text(line()) + "invalid,row\n",ledger.valid_isin)
        self.assertEqual(issues[0]["line"],3)

    def test_only_one_transfer_candidate(self):
        result = self.preview(line(type="TRANSFER_OUT",amount="-10"),
                              line(2,type="TRANSFER_IN",account_type="PEA"),
                              line(3,type="TRANSFER_IN",account_type="PEA"))
        self.assertEqual(result["report"]["accounting"]["matched_pairs"],0)

    def test_twenty_thousand_limit(self):
        content = csv_text(line())
        header, row = content.splitlines(keepends=True)
        audit = []
        parsed, issues = trade.parse(header+row*20000, ledger.valid_isin,review=audit)
        self.assertEqual((len(parsed),len(issues),len(audit)),(1,0,20000))
        with self.assertRaises(ValueError):
            trade.parse(header+row*20001,ledger.valid_isin)
