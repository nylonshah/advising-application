"""Small WSGI JSON API and static UI. Run server.py for local development."""
import hmac
import json
import logging
import mimetypes
import os
import re
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .assistant import answer
from .catalog import Catalog, ROOT
from .demo import example_state, fictional_plan
from .engine import evaluate, normalize_code, recommend, validate_history
from .importers import parse_history
from .storage import Store, default_state

log = logging.getLogger(__name__)


class HTTPError(Exception):
    def __init__(self, status, message):
        self.status, self.message = status, message


class Application:
    def __init__(self, db_path=None, catalog_path=None):
        database = db_path or os.environ.get("DATABASE_URL") or os.environ.get("ADVISING_DB", str(ROOT / "instance/advising.sqlite3"))
        if os.environ.get("RENDER") == "true" and not str(database).startswith(("postgres://", "postgresql://")):
            raise RuntimeError("Set DATABASE_URL before hosting: Render's local filesystem is ephemeral.")
        self.store = Store(database)
        self.catalog = Catalog(catalog_path)
        self.secure = os.environ.get("COOKIE_SECURE") == "1"

    def __call__(self, environ, start_response):
        headers = [("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "same-origin"), ("X-Frame-Options", "DENY"), ("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")]
        if self.secure:
            headers.append(("Strict-Transport-Security", "max-age=31536000"))
        try:
            status, result, extra = self.dispatch(environ)
            headers.extend(extra)
            if isinstance(result, bytes):
                body = result
            else:
                body = json.dumps(result, ensure_ascii=False).encode()
                headers.append(("Content-Type", "application/json; charset=utf-8"))
                headers.append(("Cache-Control", "no-store"))
        except HTTPError as exc:
            status, body = exc.status, json.dumps({"error": exc.message}).encode()
            headers += [("Content-Type", "application/json"), ("Cache-Control", "no-store")]
        except (ValueError, TypeError, KeyError) as exc:
            status, body = "400 Bad Request", json.dumps({"error": str(exc)}).encode()
            headers += [("Content-Type", "application/json"), ("Cache-Control", "no-store")]
        except Exception:
            # Do not log request bodies, records, credentials, or model context.
            log.error("Request failed on %s", environ.get("PATH_INFO"))
            status, body = "500 Internal Server Error", b'{"error":"Something went wrong. Please try again."}'
            headers += [("Content-Type", "application/json"), ("Cache-Control", "no-store")]
        headers.append(("Content-Length", str(len(body))))
        start_response(status, headers)
        return [body]

    def cookie(self, token="", expire=False):
        return ("Set-Cookie", "advising_session="+token+"; Path=/; HttpOnly; SameSite=Lax; Max-Age="+("0" if expire else "604800")+("; Secure" if self.secure else ""))

    def body(self, env, max_bytes=200000):
        if not env.get("CONTENT_TYPE", "").startswith("application/json"):
            raise HTTPError("415 Unsupported Media Type", "Send a JSON request.")
        try:
            length = int(env.get("CONTENT_LENGTH") or 0)
        except ValueError:
            raise ValueError("Invalid request length.")
        if not 0 < length <= max_bytes:
            raise HTTPError("413 Content Too Large", "Request is empty or too large.")
        try:
            data = json.loads(env["wsgi.input"].read(length))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ValueError("Invalid JSON request.")
        if not isinstance(data, dict):
            raise ValueError("Expected a JSON object.")
        return data

    def credentials(self, data):
        email, password = data.get("email", ""), data.get("password", "")
        if not isinstance(email, str) or not re.fullmatch(r"[^\s@]{1,100}@[^\s@]{1,100}\.[^\s@]{2,30}", email.strip()):
            raise ValueError("Enter a valid email address.")
        if not isinstance(password, str) or not 12 <= len(password) <= 128:
            raise ValueError("Use a password between 12 and 128 characters.")
        return email.strip().lower(), password

    def validated_state(self, data):
        program_id = data.get("program_id")
        self.catalog.program(program_id)
        prefs = data.get("preferences")
        if not isinstance(prefs, dict):
            raise ValueError("Set your planning preferences.")
        min_c, max_c = prefs.get("min_credits"), prefs.get("max_credits")
        if not isinstance(min_c, int) or isinstance(min_c, bool) or not isinstance(max_c, int) or isinstance(max_c, bool) or not 1 <= min_c <= max_c <= 21:
            raise ValueError("Choose a credit range between 1 and 21.")
        term = prefs.get("term", "")
        if not isinstance(term, str) or not re.fullmatch(r"(Spring|Summer|Fall) 20\d{2}", term):
            raise ValueError("Use a term such as Spring 2027.")
        interests = prefs.get("interests", "")
        if not isinstance(interests, str) or len(interests) > 500:
            raise ValueError("Keep interests under 500 characters.")
        excluded = prefs.get("excluded", [])
        if not isinstance(excluded, list) or len(excluded) > 50:
            raise ValueError("Exclude at most 50 courses.")
        preferences = dict(term=term, min_credits=min_c, max_credits=max_c, interests=interests, excluded=[normalize_code(c) for c in excluded])
        revision = data.get("revision")
        if not isinstance(revision, int) or isinstance(revision, bool):
            raise ValueError("Refresh your record before saving.")
        state = dict(program_id=program_id, courses=validate_history(data.get("courses")), preferences=preferences, co_major_id=data.get("co_major_id") or None, profile_configured=data.get("profile_configured", True))
        self.catalog.for_state(state)
        return state, revision

    def offerings(self):
        path = ROOT / "data/offerings.json"
        return json.loads(path.read_text()) if path.exists() else []

    def dispatch(self, env):
        path, method = env.get("PATH_INFO", "/"), env["REQUEST_METHOD"]
        if method == "GET" and path in {"/", "/app.js", "/style.css", "/favicon.svg", "/landing.html", "/landing.css", "/landing.js", "/example-instructor-grades.csv"}:
            file = ROOT / "static" / ("index.html" if path == "/" else path[1:])
            return "200 OK", file.read_bytes(), [("Content-Type", mimetypes.guess_type(str(file))[0] or "text/plain"), ("Cache-Control", "no-cache")]
        if method == "GET" and path == "/api/health":
            return "200 OK", {"status": "ok"}, []
        if method == "GET" and path == "/api/catalog":
            return "200 OK", self.catalog.public(), []
        if method == "GET" and path == "/api/demo":
            state = example_state()
            return "200 OK", dict(state=state, plans=[fictional_plan(self.catalog,state)], assessment=evaluate(self.catalog, state["program_id"], state["courses"]), recommendations=recommend(self.catalog, state["program_id"], state["courses"], state["preferences"], self.offerings())), []
        if method not in {"GET", "POST", "PUT", "DELETE"}:
            raise HTTPError("405 Method Not Allowed", "Method not allowed.")
        if method != "GET":
            origin = env.get("HTTP_ORIGIN")
            host = env.get("HTTP_HOST", "")
            expected = os.environ.get("APP_ORIGIN") or ("https" if self.secure else env.get("wsgi.url_scheme", "http"))+"://"+host
            if origin and origin != expected:
                raise HTTPError("403 Forbidden", "Cross-origin writes are not allowed.")
            if env.get("HTTP_SEC_FETCH_SITE") == "cross-site":
                raise HTTPError("403 Forbidden", "Cross-site writes are not allowed.")
        if method == "POST" and path in {"/api/register", "/api/login"}:
            if self.store.limited("auth:"+env.get("REMOTE_ADDR", "unknown"), 20, 900):
                raise HTTPError("429 Too Many Requests", "Too many sign-in attempts. Try again later.")
            data = self.body(env)
            email, password = self.credentials(data)
            selected = self.catalog.program(data["program_id"]) if path.endswith("register") and data.get("program_id") else None
            if path.endswith("register") and os.environ.get("INVITE_CODE") and not hmac.compare_digest(str(data.get("invite_code", "")), os.environ["INVITE_CODE"]):
                raise HTTPError("403 Forbidden", "An invitation code is required for this pilot.")
            uid = self.store.register(email, password) if path.endswith("register") else self.store.login(email, password)
            if selected:
                initial = self.store.state(uid)
                initial["program_id"] = selected["id"]
                initial["profile_configured"] = True
                self.store.save_state(uid, initial, initial["revision"])
            # Revoke an existing browser session when changing accounts.
            cookies = SimpleCookie()
            cookies.load(env.get("HTTP_COOKIE", ""))
            if "advising_session" in cookies:
                self.store.logout(cookies["advising_session"].value)
            token, csrf = self.store.new_session(uid)
            return "200 OK", dict(user={"email": email}, csrf=csrf), [self.cookie(token)]
        cookies = SimpleCookie()
        cookies.load(env.get("HTTP_COOKIE", ""))
        token = cookies["advising_session"].value if "advising_session" in cookies else ""
        session = self.store.session(token)
        if not session:
            raise HTTPError("401 Unauthorized", "Sign in to save and use your student workspace.")
        uid = session["user_id"]
        if method != "GET" and not hmac.compare_digest(env.get("HTTP_X_CSRF_TOKEN", ""), session["csrf"]):
            raise HTTPError("403 Forbidden", "Your session changed. Refresh and try again.")
        if method == "GET" and path == "/api/me":
            from .chat_planner import configured, provider_name
            return "200 OK", dict(user={"email": session["email"]}, csrf=session["csrf"], ai_configured=configured(), ai_provider=provider_name(), invite_only=bool(os.environ.get("INVITE_CODE"))), []
        if method == "POST" and path == "/api/logout":
            self.store.logout(token)
            return "200 OK", {"ok": True}, [self.cookie(expire=True)]
        if method == "GET" and path == "/api/state":
            return "200 OK", self.store.state(uid), []
        if method == "PUT" and path == "/api/state":
            state, revision = self.validated_state(self.body(env))
            return "200 OK", self.store.save_state(uid, state, revision), []
        if method == "POST" and path == "/api/import":
            data = self.body(env)
            return "200 OK", parse_history(data.get("text"), self.catalog.courses(data.get("program_id"))), []
        if method == 'POST' and path == '/api/instructors/import':
            from .instructors import parse_registrar_csv
            data=self.body(env,max_bytes=8_000_000)
            parsed=parse_registrar_csv(data.get('text'))
            records=parsed['records']
            if data.get('commit') is True:
                if data.get('confirmed') is not True:raise ValueError('Confirm you want to save the imported grade summaries to your account.')
                self.store.import_instructor_records(uid,records)
            return '200 OK',dict(saved=data.get('commit') is True,records_count=len(records),preview=records[:10],suppressed_rows=parsed['suppressed_rows'],synthetic=all(r['synthetic'] for r in records),terms=sorted({r['term'] for r in records})),[]
        if method == "GET" and path == "/api/progress":
            state = self.store.state(uid)
            return "200 OK", evaluate(self.catalog.for_state(state), state["program_id"], state["courses"]), []
        if method == "POST" and path == "/api/recommend":
            self.body(env)
            if self.store.limited("plan:"+str(uid), 60):
                raise HTTPError("429 Too Many Requests", "Planning limit reached. Try again later.")
            state = self.store.state(uid)
            result = recommend(self.catalog.for_state(state), state["program_id"], state["courses"], state["preferences"], self.offerings())
            result["revision"] = state["revision"]
            return "200 OK", result, []
        if method == "GET" and path == "/api/plans":
            return "200 OK", {"plans": self.store.plans(uid)}, []
        if method == "POST" and path == "/api/plans":
            data, state = self.body(env), self.store.state(uid)
            if data.get("revision") != state["revision"]:
                raise ValueError("Your record changed. Generate a fresh plan before saving.")
            result = recommend(self.catalog.for_state(state), state["program_id"], state["courses"], state["preferences"], self.offerings())
            choice = data.get("choice", 0)
            if not isinstance(choice, int) or isinstance(choice, bool) or not 0 <= choice < len(result["plans"]):
                raise ValueError("Generate a course plan first.")
            expected_codes = sorted(c["code"] for c in result["plans"][choice]["courses"])
            if data.get("course_codes") != expected_codes:
                raise ValueError("Your course options changed. Refresh the plan before saving.")
            name = data.get("name", "Semester plan")
            if not isinstance(name, str) or not 1 <= len(name.strip()) <= 80:
                raise ValueError("Use a plan name between 1 and 80 characters.")
            plan = dict(result["plans"][choice], rule_version=result["rule_version"], source_checked_at=self.catalog.data["checked_at"])
            return "201 Created", {"id": self.store.save_plan(uid, name.strip(), state, plan)}, []
        if method == "DELETE" and re.fullmatch(r"/api/plans/\d+", path):
            if not self.store.delete_plan(uid, int(path.rsplit("/", 1)[1])):
                raise HTTPError("404 Not Found", "Plan not found.")
            return "200 OK", {"ok": True}, []
        if method == "GET" and path == "/api/conversations":
            return "200 OK", {"messages": self.store.conversation(uid)}, []
        if method == "POST" and path == "/api/ask":
            if self.store.limited("ask:"+str(uid), 20):
                raise HTTPError("429 Too Many Requests", "Question limit reached. Try again later.")
            data = self.body(env)
            from .chat_planner import local_mode
            use_ai = local_mode() or data.get("use_ai") is True
            if use_ai and not local_mode() and data.get("consent") is not True:
                raise ValueError("Consent is required before sending academic context to the AI provider.")
            state = self.store.state(uid)
            from .chat_planner import chat, configured
            if use_ai and configured():
                def budget():
                    return (not self.store.limited('ai:global',int(os.environ.get('GEMINI_HOURLY_REQUEST_LIMIT','60')))
                            and not self.store.limited('ai:global-day',int(os.environ.get('GEMINI_DAILY_REQUEST_LIMIT','300')),86400))
                result=chat(self.catalog.for_state(state),state,data.get('question'),self.store.conversation(uid),self.store.plans(uid),self.offerings(),budget,instructor_records=self.store.instructor_records(uid),plan_id=data.get('plan_id'))
            else:
                result = answer(self.catalog.for_state(state), state, data.get("question"))
                result['notice']='AI was not used: the advisor is not configured.' if use_ai else 'AI was not used. Enable the AI advisor to discuss or change a plan. These are reference results only.'
            messages=self.store.conversation(uid, data["question"], result)
            result['message_id']=messages[-1]['id']
            return "200 OK", result, []
        if method == 'POST' and path == '/api/chat/apply':
            message_id=self.body(env).get('message_id')
            if type(message_id) is not int:raise ValueError('Select a proposal from your conversation.')
            proposal=self.store.chat_proposal(uid,message_id)
            state=self.store.state(uid)
            from .chat_planner import validate_proposal
            checked=validate_proposal(self.catalog.for_state(state),state,proposal,self.store.plans(uid),self.offerings())
            return '200 OK',self.store.apply_chat_proposal(uid,message_id,checked),[]
        if method == "POST" and path == "/api/feedback":
            body = self.body(env).get("body")
            if not isinstance(body, str) or not 3 <= len(body.strip()) <= 2000:
                raise ValueError("Feedback must be between 3 and 2,000 characters.")
            if self.store.limited("feedback:"+str(uid), 20):
                raise HTTPError("429 Too Many Requests", "Feedback limit reached.")
            self.store.feedback(uid, body.strip())
            return "201 Created", {"ok": True}, []
        if method == "GET" and path == "/api/export":
            return "200 OK", self.store.export(uid), [("Content-Disposition", 'attachment; filename="academic-workspace.json"')]
        if method == "DELETE" and path == "/api/account":
            data = self.body(env)
            if data.get("confirmation") != "DELETE":
                raise ValueError("Type DELETE to delete your account and records.")
            self.store.delete_account(uid)
            return "200 OK", {"ok": True}, [self.cookie(expire=True)]
        raise HTTPError("404 Not Found", "Not found.")
