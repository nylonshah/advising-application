"""Regression cases from the general-CS demo conversation."""
import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from advising.app import Application
from advising.catalog import Catalog
from advising.chat_planner import AdvisorTools, chat, checked_gened, gened_claim_errors
from advising.demo import example_state
from scripts.seed_demo_account import EMAIL, PASSWORD, ensure_demo_plan


class AdvisingGuidanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog=Catalog()

    def setUp(self):
        self.state=example_state()
        self.state.update(program_id='luddy:2024-2025:bs-computer-science',revision=7)
        for row in self.state['courses']:
            if row['code']=='CSCI-C 343':row.update(status='completed',grade='A')

    def test_gened_credit_gaps_are_distinct_from_course_conditions(self):
        tools=AdvisorTools(self.catalog,self.state,[],[])
        groups={g['id']:g for g in checked_gened(tools.assessment)}
        self.assertIsNone(groups['EC']['remaining_credits'])
        self.assertEqual(groups['EC']['minimum_courses'],1)
        self.assertEqual(groups['NM']['completed_credits'],12)
        self.assertEqual(groups['NM']['remaining_credits'],0)
        self.assertEqual(groups['NM']['status'],'remaining')
        self.assertIn('another course',groups['NM']['interpretation'])
        self.assertTrue(gened_claim_errors('English composition: 6 credits remaining.',list(groups.values())))
        self.assertTrue(gened_claim_errors('Natural and mathematical sciences: 5 credits remaining.',list(groups.values())))
        self.assertFalse(gened_claim_errors('Arts and humanities: 6 credits remaining.',list(groups.values())))

    def test_retrieval_only_profile_gets_concrete_cs_options(self):
        def respond(messages,tools,budget):
            context=messages[0]['content']
            self.assertIn('recommendation_candidates',context)
            self.assertIn('CSCI-B 365',context)
            self.assertIn('checked_gened',context)
            self.assertEqual(tools,[])
            return dict(content='Consider CSCI-B 365 — Introduction to Data Analysis and Mining. Its term offerings need verification.')
        with patch('advising.chat_planner.request_model',side_effect=respond):
            result=chat(self.catalog,self.state,'What CS courses would you recommend?',[],[],[],lambda:True)
        self.assertIn('advisor',result['mode'])
        self.assertIn('CSCI-B 365',result['answer'])
        self.assertIsNone(result['proposal'])

    def test_wrong_gened_totals_are_retried_before_display(self):
        responses=[dict(content='English composition: 6 credits remaining. Natural and mathematical sciences: 5 credits remaining.'),
                   dict(content='English composition needs one approved course with C or higher. Your science credit minimum is met, but a natural-science condition remains.')]
        with patch('advising.chat_planner.request_model',side_effect=responses) as model:
            result=chat(self.catalog,self.state,'Which GenEd requirements remain?',[],[],[],lambda:True)
        self.assertEqual(model.call_count,2)
        self.assertNotIn('6 credits remaining',result['answer'])
        self.assertIn('one approved course',result['answer'])

    def test_non_answer_is_retried_then_returns_checked_options(self):
        with patch('advising.chat_planner.request_model',return_value=dict(content='I cannot recommend courses without more information.')) as model:
            result=chat(self.catalog,self.state,'What CS courses would you recommend?',[],[],[],lambda:True)
        self.assertEqual(model.call_count,2)
        self.assertEqual(result['mode'],'source-backed')
        self.assertIn('CSCI-',result['answer'])
        self.assertIn('No plan was changed',result['answer'])
        self.assertIn('AI service',result['notice'])

    def test_retrieval_only_advice_does_not_certify_needed_courses(self):
        with patch('advising.chat_planner.request_model',return_value=dict(content='This spring, you need to take the following courses: CSCI-B 351. Review and apply these courses to proceed.')):
            result=chat(self.catalog,self.state,'What courses do I need to take this spring?',[],[],[],lambda:True)
        self.assertNotIn('you need to take',result['answer'])
        self.assertNotIn('apply these courses',result['answer'])
        self.assertIn('not a verified list',result['notice'])

    def test_past_wrong_answers_do_not_bias_fresh_course_advice(self):
        history=[dict(question='Old question',response=dict(answer='English composition: 6 credits remaining.'))]
        def respond(messages,tools,budget):
            self.assertFalse(any(m['role']=='assistant' for m in messages))
            return dict(content='CSCI-B 351 — Introduction to Artificial Intelligence is an option to review.')
        with patch('advising.chat_planner.request_model',side_effect=respond):
            result=chat(self.catalog,self.state,'What courses do I need to take this spring?',history,[],[],lambda:True)
        self.assertIn('advisor',result['mode'])

    def test_advanced_cs_history_does_not_get_intro_programming_suggestions(self):
        tools=AdvisorTools(self.catalog,self.state,[],[])
        courses=tools.call('search_courses',dict(query='',subject='CSCI'))['courses']
        self.assertFalse(any('Introduction to Programming' in c['title'] for c in courses))

    def test_general_cs_uses_known_structured_prerequisites(self):
        tools=AdvisorTools(self.catalog,self.state,[],[])
        self.assertEqual(tools.course('CSCI-B 455')['prerequisite_check']['status'],'eligible')
        self.state['courses']=[]
        tools=AdvisorTools(self.catalog,self.state,[],[])
        self.assertEqual(tools.course('CSCI-B 455')['prerequisite_check']['status'],'blocked')

    def test_cs_subject_alias_does_not_search_for_literal_cs_in_titles(self):
        tools=AdvisorTools(self.catalog,self.state,[],[])
        courses=tools.call('search_courses',dict(query='CS courses'))['courses']
        self.assertTrue(courses)
        self.assertTrue(all(c['code'].startswith('CSCI-') for c in courses))
        self.assertIn('CSCI-B 365',[c['code'] for c in courses])

    def test_public_demo_contains_a_fictional_plan_without_creating_an_account(self):
        with tempfile.TemporaryDirectory() as tmp:
            app=Application(Path(tmp)/'public.sqlite3')
            status,data,_=app.dispatch(dict(PATH_INFO='/api/demo',REQUEST_METHOD='GET'))
            self.assertEqual(status,'200 OK')
            self.assertEqual(len(data['plans']),1)
            self.assertEqual(data['plans'][0]['result']['credits'],12)
            self.assertTrue(data['plans'][0]['result']['synthetic'])
            with app.store.connect() as db:
                self.assertEqual(db.execute('SELECT COUNT(*) FROM users').fetchone()[0],0)

    def test_fictional_plan_is_idempotent_and_preserves_existing_account(self):
        with tempfile.TemporaryDirectory() as tmp:
            app=Application(Path(tmp)/'demo.sqlite3')
            uid=app.store.register(EMAIL,PASSWORD)
            state=app.store.save_state(uid,copy.deepcopy(self.state),0)
            existing=app.store.save_plan(uid,'Existing plan',state,dict(courses=[],credits=0,warnings=[]))
            before=copy.deepcopy(app.store.state(uid))
            added=ensure_demo_plan(app)
            self.assertEqual(ensure_demo_plan(app),added)
            self.assertEqual(app.store.state(uid),before)
            plans=app.store.plans(uid)
            self.assertEqual(len(plans),2)
            self.assertIn(existing,[p['id'] for p in plans])
            demo=next(p for p in plans if p['id']==added)
            self.assertTrue(demo['result']['synthetic'])
            self.assertEqual(demo['result']['credits'],12)
            self.assertEqual(len(demo['result']['courses']),4)
            self.assertIn('FICTIONAL',demo['result']['warnings'][0])


if __name__=='__main__':unittest.main()
