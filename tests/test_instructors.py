import csv
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from advising.instructors import parse_registrar_csv,instructor_history
from advising.storage import Store
from advising.catalog import Catalog
from advising.demo import example_state
from advising.chat_planner import AdvisorTools
from advising.app import Application
from tests.test_app import Client

EXAMPLE=(Path(__file__).resolve().parents[1]/'static/example-instructor-grades.csv').read_text()

def altered(**changes):
    rows=list(csv.DictReader(io.StringIO(EXAMPLE)))
    rows[0].update(changes)
    stream=io.StringIO();writer=csv.DictWriter(stream,fieldnames=rows[0]);writer.writeheader();writer.writerows(rows)
    return stream.getvalue()

class InstructorTests(unittest.TestCase):
    def test_exact_semester_and_weighted_statistics(self):
        records=parse_registrar_csv(EXAMPLE)['records']
        result=instructor_history(records,'CSCI B365','Spring 2026')
        self.assertEqual(len(result['records']),2)
        self.assertTrue(all(r['term']=='Spring 2026' for r in result['records']))
        a=result['records'][0]
        self.assertEqual(a['graded_students'],40)
        self.assertEqual(a['withdrawals'],2)
        self.assertAlmostEqual(a['average_gpa'],round((10*4+8*3.7+6*3.3+8*3+4*2.7+2*2.3+2*2)/40,2))
        self.assertEqual(result['future_section_assignment'],'unverified')
        self.assertEqual(instructor_history(records,'CSCI-B 365','Spring 2025')['records'],[])

    def test_suppression_invalid_counts_and_terms(self):
        self.assertEqual(parse_registrar_csv(altered(**{'SMALL CLASS NOTATION':'S'}))['suppressed_rows'],1)
        for changes in [{'A':'-1'},{'A':'NaN'},{'TERM DESCRIPTION':'last spring'}]:
            with self.subTest(changes=changes),self.assertRaises(ValueError):parse_registrar_csv(altered(**changes))
        with self.assertRaises(ValueError):parse_registrar_csv('code,grade\nCSCI-B 365,A')

    def test_tools_return_real_term_scope_and_synthetic_label(self):
        records=parse_registrar_csv(EXAMPLE)['records'];state=example_state()
        tools=AdvisorTools(Catalog(),state,[],[],records)
        result=tools.call('get_instructor_history',dict(code='CSCI-B 365',term='Spring 2026'))
        self.assertEqual(len(result['records']),2)
        self.assertTrue(all(r['synthetic'] for r in result['records']))
        self.assertIn('Synthetic',next(iter(tools.evidence_sources.values()))['title'])
        self.assertEqual(AdvisorTools(Catalog(),state,[],[]).call('get_instructor_history',dict(code='CSCI-B 365'))['status'],'no_imported_evidence')

    def test_preview_confirmation_isolation_export_and_delete(self):
        with tempfile.TemporaryDirectory() as tmp:
            app=Application(db_path=Path(tmp)/'accounts.sqlite3');one=Client(app);one.register('one@example.invalid');two=Client(app);two.register('two@example.invalid')
            preview=one.request('/api/instructors/import','POST',dict(text=EXAMPLE))
            self.assertEqual(preview['status'],200)
            self.assertEqual(one.request('/api/export')['body']['instructor_history'],[])
            denied=one.request('/api/instructors/import','POST',dict(text=EXAMPLE,commit=True))
            self.assertEqual(denied['status'],400)
            self.assertEqual(one.request('/api/instructors/import','POST',dict(text=EXAMPLE,commit=True,confirmed=True),csrf=False)['status'],403)
            for _ in range(2):self.assertEqual(one.request('/api/instructors/import','POST',dict(text=EXAMPLE,commit=True,confirmed=True))['status'],200)
            self.assertEqual(len(one.request('/api/export')['body']['instructor_history']),3)
            self.assertEqual(two.request('/api/export')['body']['instructor_history'],[])
            fixture=dict(answer='Test only.',mode='Local Qwen advisor',notice=None,sources=[],matches=[],proposal=None)
            with patch.dict('os.environ',{'LLM_PROVIDER':'local'}),patch('advising.chat_planner.chat',return_value=fixture) as model:
                one.request('/api/ask','POST',dict(question='Compare my instructors.'))
                self.assertEqual(len(model.call_args.kwargs['instructor_records']),3)
                two.request('/api/ask','POST',dict(question='Compare my instructors.'))
                self.assertEqual(model.call_args.kwargs['instructor_records'],[])
            with app.store.connect() as db:uid=db.execute('SELECT id FROM users WHERE email=?',('one@example.invalid',)).fetchone()['id']
            app.store.delete_account(uid)
            with app.store.connect() as db:self.assertEqual(db.execute('SELECT COUNT(*) FROM instructor_history WHERE user_id=?',(uid,)).fetchone()[0],0)

if __name__=='__main__':unittest.main()
