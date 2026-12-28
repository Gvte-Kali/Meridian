from decimal import Decimal as D
import unittest
import sqlite3
from portfolio import allocation, catalog


class Allocation(unittest.TestCase):
    def test_partial(self):
        db=sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.row_factory=sqlite3.Row
        allocation.migrate(db)
        catalog.migrate(db)
        db.execute("INSERT INTO instrument_fact VALUES('A','ETF','','FR','','Inconnu','','')")
        row=dict(quantity=1,isin='A',kind='PEA',name='Test',price=D(20),value=D(20))
        data=allocation.view(db,1,[row,dict(row,kind='CTO'),dict(row,isin='B'),
                                    dict(row,isin='C',value=None)])
        self.assertEqual(data['total'],60)
        self.assertEqual(data['assets'][0]['weight'],D('66.67'))
        self.assertEqual(data['breakdown']['Pays']['coverage'],D('66.67'))
        self.assertEqual(data['missing'],['C'])
