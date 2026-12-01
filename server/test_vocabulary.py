import os
import tempfile
import unittest
import vocabulary
from contextlib import closing

class DatabaseTest(unittest.TestCase):
    def test_import_update_and_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            with closing(vocabulary.connect(os.path.join(tmp, 'test.sqlite'))) as db:
                vocabulary.init(db)
                state = vocabulary.from_backup({'format':'ielts-vocabulary','version':1,'words':[{'id':'w1','key':'word','word':'word','contents':[{'id':'c1','wordId':'w1'}]}]})
                self.assertEqual(vocabulary.replace(db, 0, state), 1)
                old = vocabulary.read(db)
                self.assertEqual(len(old['state']['words']), 1)
                new = vocabulary.from_backup({'format':'ielts-vocabulary','version':1,'words':[]})
                self.assertIsNone(vocabulary.replace(db, 0, new))
                self.assertEqual(vocabulary.read(db), old)
                self.assertEqual(vocabulary.replace(db, 1, new), 2)
                self.assertEqual(vocabulary.read(db)['state']['contents'], [])

if __name__ == '__main__': unittest.main()
