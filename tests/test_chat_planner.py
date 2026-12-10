import copy
import json
import unittest
from unittest.mock import patch

from advising.catalog import Catalog
from advising.chat_planner import AdvisorTools, chat, validate_proposal
from advising.demo import example_state


class ChatPlannerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.catalog=Catalog()

    def setUp(self):
        self.state=example_state()
        self.state.update(revision=3,profile_configured=True)

    def proposal(self,**changes):
        return dict(revision=3,changes=dict(dict(course_codes=['CSCI-B 455'],term='Spring 2027',name='My semester',explanation='Advance the remaining Data Science requirement.'),**changes))

    def test_gemini_request_uses_server_key_and_compatible_payload(self):
        from advising.chat_planner import request_model, ENDPOINT
        from unittest.mock import MagicMock
        response=MagicMock()
        response.__enter__.return_value.read.return_value=json.dumps(dict(choices=[dict(finish_reason='stop',message=dict(role='assistant',content='Hello'))])).encode()
        with patch.dict('os.environ',{'GEMINI_API_KEY':'synthetic-key'}), patch('advising.chat_planner.urllib.request.urlopen',return_value=response) as send:
            self.assertEqual(request_model([],[],lambda:True)['content'],'Hello')
        req=send.call_args.args[0]
        self.assertEqual(req.full_url,ENDPOINT)
        self.assertIn('generativelanguage.googleapis.com',req.full_url)
        self.assertEqual(req.get_header('Authorization'),'Bearer synthetic-key')
        payload=json.loads(req.data)
        self.assertEqual(payload['model'],'gemini-3.1-flash-lite')
        self.assertEqual(payload['reasoning_effort'],'minimal')
        self.assertNotIn('max_completion_tokens',payload)

    def test_proposal_runs_academic_checks_without_mutating_history(self):
        before=copy.deepcopy(self.state)
        checked=validate_proposal(self.catalog,self.state,self.proposal(),[])
        self.assertEqual(checked['plan']['courses'][0]['code'],'CSCI-B 455')
        self.assertEqual(self.state,before)

    def test_retake_unknown_duplicate_and_missing_prerequisite_rejected(self):
        for codes in [['CSCI-C 200'],['FAKE-Z 999'],['CSCI-B 455','CSCI-B 455']]:
            with self.subTest(codes=codes),self.assertRaises(ValueError):
                validate_proposal(self.catalog,self.state,self.proposal(course_codes=codes),[])
        self.state['courses']=[]
        with self.assertRaises(ValueError):validate_proposal(self.catalog,self.state,self.proposal(course_codes=['CSCI-C 311']),[])

    def test_foreign_plan_or_excess_credit_load_rejected(self):
        with self.assertRaises(ValueError):validate_proposal(self.catalog,self.state,self.proposal(plan_id=999),[])
        with self.assertRaises(ValueError):validate_proposal(self.catalog,self.state,self.proposal(max_credits=1,min_credits=1),[])

    def test_known_not_offered_rejected(self):
        with self.assertRaises(ValueError):
            validate_proposal(self.catalog,self.state,self.proposal(),[],[dict(code='CSCI-B 455',term='Spring 2027',status='not_listed')])

    def test_preferences_only_change_and_validation(self):
        proposal=dict(revision=3,changes=dict(term='Fall 2027',min_credits=9,max_credits=12,explanation='Lower the workload.'))
        checked=validate_proposal(self.catalog,self.state,proposal,[])
        self.assertIsNone(checked['plan'])
        self.assertEqual(checked['preferences']['min_credits'],9)
        proposal['changes']['max_credits']=True
        with self.assertRaises(ValueError):validate_proposal(self.catalog,self.state,proposal,[])

    def test_transcript_mutation_and_arbitrary_tool_are_not_exposed(self):
        t=AdvisorTools(self.catalog,self.state,[],[])
        for name,args in [('execute_sql',{'query':'DROP TABLE users'}),('propose_changes',dict(explanation='Change grade',courses=[]))]:
            with self.subTest(name=name),self.assertRaises(ValueError):t.call(name,args)

    def test_tool_loop_returns_reviewable_proposal_not_saved_claim(self):
        args=self.proposal()['changes']
        responses=[dict(role='assistant',content=None,tool_calls=[dict(id='call1',type='function',function=dict(name='propose_changes',arguments=json.dumps(args)))]),dict(role='assistant',content='Review CSCI-B 455 and click Apply to save this draft.')]
        with patch('advising.chat_planner.request_model',side_effect=responses) as model:
            result=chat(self.catalog,self.state,'Prepare my next semester.',[],[],[],lambda:True)
        self.assertEqual(result['mode'],'Gemini advisor')
        self.assertEqual(result['proposal']['revision'],3)
        self.assertEqual(model.call_count,2)

    def test_proposal_returns_checked_credits_and_corrects_wrong_total(self):
        args=self.proposal()['changes']
        responses=[dict(role='assistant',content=None,tool_calls=[dict(id='c',type='function',function=dict(name='propose_changes',arguments=json.dumps(args)))]),dict(role='assistant',content='The total credits for this plan will be 15 credits.')]
        with patch('advising.chat_planner.request_model',side_effect=responses):
            result=chat(self.catalog,self.state,'Prepare a plan.',[],[],[],lambda:True)
        self.assertEqual(result['proposal']['summary']['credits'],3)
        self.assertFalse(result['proposal']['summary']['meets_credit_target'])
        self.assertNotIn('15 credits',result['answer'])
        self.assertIn('3 credits',result['notice'])

    def test_outage_never_returns_partially_prepared_changes(self):
        responses=[dict(role='assistant',content=None,tool_calls=[dict(id='c1',type='function',function=dict(name='propose_changes',arguments=json.dumps(self.proposal()['changes'])))]),TimeoutError()]
        with patch('advising.chat_planner.request_model',side_effect=responses):
            result=chat(self.catalog,self.state,'Plan my courses.',[],[],[],lambda:True)
        self.assertIsNone(result['proposal'])
        self.assertEqual(result['mode'],'source-backed')

    def test_unverified_model_course_is_rejected(self):
        with patch('advising.chat_planner.request_model',return_value=dict(content='Take FAKE-Z 999.')):
            result=chat(self.catalog,self.state,'Plan my courses.',[],[],[],lambda:True)
        self.assertEqual(result['mode'],'source-backed')

    def test_context_omits_exact_transcript_grades_and_account_email(self):
        state=copy.deepcopy(self.state);state['email']='private@example.com'
        def respond(messages,tools,budget):
            payload=json.dumps(messages)
            self.assertNotIn('private@example.com',payload)
            self.assertNotIn('"grade":',payload)
            return dict(content='Let’s review your requirements first.')
        with patch('advising.chat_planner.request_model',side_effect=respond):
            chat(self.catalog,state,'What should I take?',[],[],[],lambda:True)


if __name__=='__main__':unittest.main()
