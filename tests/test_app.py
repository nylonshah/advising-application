import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from wsgiref.util import setup_testing_defaults

from advising.app import Application
from advising.demo import example_state


class Client:
    def __init__(self, app):
        self.app, self.cookie, self.csrf = app, "", ""

    def request(self, path, method="GET", data=None, csrf=True, **extra):
        env = {}
        setup_testing_defaults(env)
        body = b"" if data is None else json.dumps(data).encode()
        env.update(PATH_INFO=path, REQUEST_METHOD=method, CONTENT_LENGTH=str(len(body)), CONTENT_TYPE="application/json", HTTP_HOST="localhost", HTTP_COOKIE=self.cookie, REMOTE_ADDR="127.0.0.1")
        env["wsgi.input"] = io.BytesIO(body)
        if csrf:
            env["HTTP_X_CSRF_TOKEN"] = self.csrf
        env.update(extra)
        response = {}

        def start(status, headers):
            response["status"], response["headers"] = int(status.split()[0]), dict(headers)
            if "Set-Cookie" in response["headers"]:
                self.cookie = response["headers"]["Set-Cookie"].split(";")[0]

        raw = b"".join(self.app(env, start))
        response["body"] = json.loads(raw) if "application/json" in response["headers"].get("Content-Type", "") else raw
        if isinstance(response["body"], dict) and "csrf" in response["body"]:
            self.csrf = response["body"]["csrf"]
        return response

    def register(self, email):
        return self.request("/api/register", "POST", dict(email=email, password="test-password-only-123"))


class AccountFlowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.application = Application(Path(self.tmp.name)/"test.sqlite3")
        self.client = Client(self.application)

    def tearDown(self):
        self.tmp.cleanup()

    def plan_codes(self):
        result = self.client.request("/api/recommend", "POST", {})
        return sorted(c["code"] for c in result["body"]["plans"][0]["courses"])

    def test_public_assets_and_api_no_student_leak(self):
        self.assertEqual(self.client.request("/")["status"], 200)
        self.assertEqual(self.client.request("/api/catalog")["status"], 200)
        for path in ("/landing.html", "/landing.css", "/landing.js", "/example-instructor-grades.csv"):
            self.assertEqual(self.client.request(path)["status"], 200)
        self.assertEqual(self.client.request("/api/state")["status"], 401)
        self.assertEqual(self.client.request("/../advising/storage.py")["status"], 401)

    def prepare_chat_proposal(self):
        self.client.register('chat@example.com')
        state=example_state()
        state['revision']=self.client.request('/api/state')['body']['revision']
        state=self.client.request('/api/state','PUT',state)['body']
        proposal=dict(revision=state['revision'],changes=dict(course_codes=['CSCI-B 455'],term='Spring 2027',name='Chat draft',explanation='Advance Data Science.'))
        result=dict(answer='Review and apply this draft.',mode='Gemini advisor',notice=None,sources=[],matches=[],proposal=proposal)
        with patch.dict('os.environ',{'GEMINI_API_KEY':'synthetic-test'}),patch('advising.chat_planner.chat',return_value=result):
            response=self.client.request('/api/ask','POST',dict(question='Plan my semester',use_ai=True,consent=True))
        self.assertEqual(response['status'],200)
        return response['body']['message_id']

    def test_chat_changes_require_apply_and_are_idempotent(self):
        mid=self.prepare_chat_proposal()
        self.assertEqual(self.client.request('/api/plans')['body']['plans'],[])
        result=self.client.request('/api/chat/apply','POST',dict(message_id=mid))
        self.assertEqual(result['status'],200)
        again=self.client.request('/api/chat/apply','POST',dict(message_id=mid))
        self.assertEqual(again['status'],200)
        self.assertTrue(again['body']['already_applied'])
        self.assertEqual(len(self.client.request('/api/plans')['body']['plans']),1)
        self.assertTrue(self.client.request('/api/conversations')['body']['messages'][-1]['applied'])

    def test_chat_proposals_are_user_scoped_and_csrf_protected(self):
        mid=self.prepare_chat_proposal()
        self.assertEqual(self.client.request('/api/chat/apply','POST',dict(message_id=mid),csrf=False)['status'],403)
        other=Client(self.application);other.register('other-chat@example.com')
        self.assertEqual(other.request('/api/chat/apply','POST',dict(message_id=mid))['status'],400)
        self.assertEqual(other.request('/api/plans')['body']['plans'],[])

    def test_chat_proposal_rejects_stale_student_revision(self):
        mid=self.prepare_chat_proposal()
        state=self.client.request('/api/state')['body']
        state['preferences']['min_credits']=9
        self.assertEqual(self.client.request('/api/state','PUT',state)['status'],200)
        result=self.client.request('/api/chat/apply','POST',dict(message_id=mid))
        self.assertEqual(result['status'],400)
        self.assertEqual(self.client.request('/api/plans')['body']['plans'],[])

    def test_refinement_preserves_saved_plan_until_apply(self):
        mid=self.prepare_chat_proposal()
        saved=self.client.request('/api/chat/apply','POST',dict(message_id=mid))['body']['plan_id']
        responses=[dict(role='assistant',content=None,tool_calls=[dict(id='edit',type='function',function=dict(name='revise_plan',arguments=json.dumps(dict(add=['CSCI-B 365'],explanation='Add data mining while keeping machine learning.'))))]),dict(content='Review the addition below.')]
        with patch.dict('os.environ',{'GEMINI_API_KEY':'synthetic-test'}),patch('advising.chat_planner.request_model',side_effect=responses):
            reply=self.client.request('/api/ask','POST',dict(question='Add data mining to this plan.',plan_id=saved,use_ai=True,consent=True))
        self.assertEqual(reply['status'],200)
        self.assertEqual(reply['body']['proposal']['summary']['changes']['kept'],['CSCI-B 455'])
        before=self.client.request('/api/plans')['body']['plans']
        self.assertEqual(len(before),1)
        self.assertEqual([c['code'] for c in before[0]['result']['courses']],['CSCI-B 455'])
        self.assertEqual(self.client.request('/api/chat/apply','POST',dict(message_id=reply['body']['message_id']))['status'],200)
        after=self.client.request('/api/plans')['body']['plans']
        self.assertEqual(len(after),1)
        self.assertEqual({c['code'] for c in after[0]['result']['courses']},{'CSCI-B 455','CSCI-B 365'})
        self.client.request('/api/logout','POST',{})
        self.assertEqual(self.client.request('/api/login','POST',dict(email='chat@example.com',password='test-password-only-123'))['status'],200)
        self.assertEqual(self.client.request('/api/plans')['body']['plans'][0]['result']['credits'],6)

    def test_chat_plan_selection_cannot_expose_another_account_plan(self):
        mid=self.prepare_chat_proposal()
        saved=self.client.request('/api/chat/apply','POST',dict(message_id=mid))['body']['plan_id']
        other=Client(self.application);other.register('other-plan-context@example.com')
        state=example_state();state['revision']=other.request('/api/state')['body']['revision']
        other.request('/api/state','PUT',state)
        with patch.dict('os.environ',{'GEMINI_API_KEY':'synthetic-test'}),patch('advising.chat_planner.request_model') as model:
            response=other.request('/api/ask','POST',dict(question='Show this plan.',plan_id=saved,use_ai=True,consent=True))
        self.assertEqual(response['status'],400)
        model.assert_not_called()
        self.assertEqual(other.request('/api/conversations')['body']['messages'],[])

    def test_hosted_model_context_requires_student_consent(self):
        self.client.register('consent@example.com')
        with patch.dict('os.environ',{'GEMINI_API_KEY':'synthetic-test'}),patch('advising.chat_planner.chat') as chat:
            response=self.client.request('/api/ask','POST',dict(question='Plan my semester',use_ai=True,consent=False))
        self.assertEqual(response['status'],400)
        chat.assert_not_called()

    def test_registration_uses_explicit_kelley_pathway(self):
        pid="iub-kelley-finbsb-2024-2025"
        result=self.client.request('/api/register','POST',dict(email='finance@example.com',password='test-password-only-123',program_id=pid))
        self.assertEqual(result['status'],200)
        self.assertEqual(self.client.request('/api/state')['body']['program_id'],pid)
        self.assertEqual(self.client.request('/api/progress')['body']['gened']['total'],7)

    def test_signup_needs_no_pathway_and_profile_can_be_changed(self):
        self.assertEqual(self.client.register('onboarding@example.com')['status'],200)
        state=self.client.request('/api/state')['body']
        self.assertFalse(state['profile_configured'])
        state.update(program_id='iub-kelley-finbsb-2024-2025',profile_configured=True)
        saved=self.client.request('/api/state','PUT',state)
        self.assertEqual(saved['status'],200)
        self.assertTrue(saved['body']['profile_configured'])
        state=saved['body']
        state['program_id']='iub-oneill-management-2025-2026'
        changed=self.client.request('/api/state','PUT',state)
        self.assertEqual(changed['status'],200)
        self.assertEqual(changed['body']['program_id'],state['program_id'])

    def test_invalid_pathway_does_not_create_account(self):
        result=self.client.request('/api/register','POST',dict(email='invalid@example.com',password='test-password-only-123',program_id='invalid'))
        self.assertEqual(result['status'],400)
        with self.application.store.connect() as db:self.assertEqual(db.execute('SELECT COUNT(*) FROM users').fetchone()[0],0)

    def test_https_proxy_origin_matches_secure_cookie_configuration(self):
        with patch.dict('os.environ',{'COOKIE_SECURE':'1'}):
            app=Application(Path(self.tmp.name)/'secure.sqlite3')
        result=Client(app).request('/api/register','POST',dict(email='secure@example.com',password='test-password-only-123'),HTTP_HOST='pilot.onrender.com',HTTP_ORIGIN='https://pilot.onrender.com')
        self.assertEqual(result['status'],200)
        self.assertIn('; Secure',result['headers']['Set-Cookie'])

    def test_account_registration_session_cookie_and_login(self):
        result = self.client.register("student@example.com")
        self.assertEqual(result["status"], 200)
        self.assertIn("HttpOnly", result["headers"]["Set-Cookie"])
        self.assertIn("SameSite=Lax", result["headers"]["Set-Cookie"])
        self.assertEqual(self.client.request("/api/me")["body"]["user"]["email"], "student@example.com")
        self.assertEqual(self.client.request("/api/logout", "POST", {})["status"], 200)
        self.assertEqual(self.client.request("/api/state")["status"], 401)
        self.assertEqual(self.client.request("/api/login", "POST", dict(email="student@example.com", password="test-password-only-123"))["status"], 200)

    def test_passwords_not_stored_as_plaintext(self):
        self.client.register("student@example.com")
        with self.application.store.connect() as db:
            password = db.execute("SELECT password FROM users").fetchone()[0]
        self.assertNotIn("test-password", password)
        self.assertEqual(len(password.split(":")), 2)

    def test_login_error_does_not_authenticate(self):
        result = self.client.request("/api/login", "POST", dict(email="nobody@example.com", password="wrong-password-123"))
        self.assertEqual(result["status"], 400)
        self.assertEqual(self.client.request("/api/state")["status"], 401)

    def test_cross_origin_writes_blocked(self):
        result = self.client.request("/api/register", "POST", dict(email="a@example.com", password="test-password-only-123"), HTTP_ORIGIN="https://evil.example")
        self.assertEqual(result["status"], 403)

    def test_csrf_required(self):
        self.client.register("student@example.com")
        result = self.client.request("/api/state", "PUT", example_state(), csrf=False)
        self.assertEqual(result["status"], 403)

    def test_course_import_is_preview_only(self):
        self.client.register("student@example.com")
        result = self.client.request("/api/import", "POST", dict(program_id=example_state()["program_id"], text="CSCI-C 200, A, 4"))
        self.assertEqual(result["body"]["courses"][0]["grade"], "A")
        self.assertEqual(self.client.request("/api/state")["body"]["courses"], [])

    def test_edit_recommend_save_reload_and_export(self):
        self.client.register("student@example.com")
        state = self.client.request("/api/state", "PUT", example_state())
        self.assertEqual(state["status"], 200)
        self.assertEqual(state["body"]["revision"], 1)
        result = self.client.request("/api/recommend", "POST", {})
        self.assertEqual(result["status"], 200)
        self.assertEqual(len(result["body"]["plans"]), 2)
        saved = self.client.request("/api/plans", "POST", dict(choice=0, name="My spring plan", revision=1, course_codes=sorted(c["code"] for c in result["body"]["plans"][0]["courses"])))
        self.assertEqual(saved["status"], 201)
        plans = self.client.request("/api/plans")["body"]["plans"]
        self.assertEqual(plans[0]["name"], "My spring plan")
        self.assertIn("rule_version", plans[0]["result"])
        exported = self.client.request("/api/export")["body"]
        self.assertEqual(len(exported["state"]["courses"]), 7)

    def test_state_version_prevents_lost_updates(self):
        self.client.register("student@example.com")
        self.assertEqual(self.client.request("/api/state", "PUT", example_state())["status"], 200)
        self.assertEqual(self.client.request("/api/state", "PUT", example_state())["status"], 400)
        self.assertEqual(self.client.request("/api/plans", "POST", dict(choice=0, name="stale", revision=0))["status"], 400)

    def test_saved_plan_rejects_changed_or_fabricated_course_list(self):
        self.client.register("student@example.com")
        self.client.request("/api/state", "PUT", example_state())
        result = self.client.request("/api/plans", "POST", dict(choice=0, name="different plan", revision=1, course_codes=["CSCI-C 200"]))
        self.assertEqual(result["status"], 400)
        self.assertEqual(self.client.request("/api/plans")["body"]["plans"], [])

    def test_users_cannot_read_or_delete_each_others_data(self):
        self.client.register("first@example.com")
        self.client.request("/api/state", "PUT", example_state())
        plan_id = self.client.request("/api/plans", "POST", dict(choice=0, name="private plan", revision=1, course_codes=self.plan_codes()))["body"]["id"]
        self.client.request("/api/ask", "POST", dict(question="What requirements are left?"))
        other = Client(self.application)
        other.register("second@example.com")
        self.assertEqual(other.request("/api/state")["body"]["courses"], [])
        self.assertEqual(other.request("/api/plans")["body"]["plans"], [])
        self.assertEqual(other.request("/api/conversations")["body"]["messages"], [])
        self.assertEqual(other.request("/api/plans/"+str(plan_id), "DELETE")["status"], 404)
        self.assertEqual(len(self.client.request("/api/plans")["body"]["plans"]), 1)

    def test_instructor_import_is_private_and_repeatable(self):
        report=(Path(__file__).resolve().parents[1]/'static/example-instructor-grades.csv').read_text()
        self.client.register('instructors@example.invalid')
        other=Client(self.application);other.register('other-instructors@example.invalid')
        self.assertEqual(self.client.request('/api/instructors/import','POST',dict(text=report))['status'],200)
        self.assertEqual(self.client.request('/api/export')['body']['instructor_history'],[])
        for _ in range(2):
            saved=self.client.request('/api/instructors/import','POST',dict(text=report,commit=True,confirmed=True))
            self.assertEqual(saved['status'],200)
        self.assertEqual(len(self.client.request('/api/export')['body']['instructor_history']),3)
        self.assertEqual(other.request('/api/export')['body']['instructor_history'],[])

    def test_local_chat_uses_llm_without_opt_in_checkbox(self):
        self.client.register('local-routing@example.com')
        result=dict(answer='Local model answered.',mode='Local Qwen advisor',notice=None,sources=[],matches=[],proposal=None)
        with patch.dict('os.environ',{'LLM_PROVIDER':'local'}),patch('advising.chat_planner.chat',return_value=result) as chat:
            response=self.client.request('/api/ask','POST',dict(question='Please change my plan.',use_ai=False,consent=False))
        self.assertEqual(response['status'],200)
        self.assertEqual(response['body']['mode'],'Local Qwen advisor')
        chat.assert_called_once()

    def test_ai_requires_consent_and_offline_answer_works(self):
        self.client.register("student@example.com")
        self.assertEqual(self.client.request("/api/ask", "POST", dict(question="Can I take CSCI-B 455?", use_ai=True))["status"], 400)
        result = self.client.request("/api/ask", "POST", dict(question="Can I take CSCI-B 455?"))
        self.assertEqual(result["status"], 200)
        self.assertIn("blocked", result["body"]["answer"])
        self.assertTrue(result["body"]["sources"])

    def test_delete_cascades_and_revokes_session(self):
        self.client.register("student@example.com")
        self.client.request("/api/state", "PUT", example_state())
        self.client.request("/api/plans", "POST", dict(choice=0, name="plan", revision=1, course_codes=self.plan_codes()))
        self.assertEqual(self.client.request("/api/account", "DELETE", dict(confirmation="DELETE"))["status"], 200)
        self.assertEqual(self.client.request("/api/state")["status"], 401)
        with self.application.store.connect() as db:
            for table in ("users", "sessions", "student_state", "plans", "conversations", "feedback"):
                self.assertEqual(db.execute("SELECT COUNT(*) FROM "+table).fetchone()[0], 0)

    def test_invitation_code_when_configured(self):
        with patch.dict("os.environ", {"INVITE_CODE": "private-pilot"}):
            self.assertEqual(self.client.register("student@example.com")["status"], 403)
            self.assertEqual(self.client.request("/api/register", "POST", dict(email="student@example.com", password="test-password-only-123", invite_code="private-pilot"))["status"], 200)

    def test_validation_rejects_excessive_or_bad_preferences(self):
        self.client.register("student@example.com")
        state = example_state()
        state["preferences"]["max_credits"] = 40
        self.assertEqual(self.client.request("/api/state", "PUT", state)["status"], 400)
        self.assertEqual(self.client.request("/api/state")["body"]["courses"], [])

    def test_saved_missing_grade_record_is_preserved_but_generation_is_paused(self):
        self.client.register("student@example.com")
        state = example_state()
        for row in state["courses"]:
            row["grade"], row["status"] = "", "completed"
        self.assertEqual(self.client.request("/api/state", "PUT", state)["status"], 200)
        result = self.client.request("/api/recommend", "POST", {})
        self.assertEqual(result["status"], 200)
        self.assertTrue(result["body"]["generation_blocked"])
        self.assertEqual(len(self.client.request("/api/state")["body"]["courses"]), 7)
        self.assertTrue(all(not c["grade"] for c in self.client.request("/api/state")["body"]["courses"]))
