"""SQLite locally or PostgreSQL when hosted; every student query is user-scoped."""
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

DEFAULT_PROGRAM = "iub-cs-ds-2026-2027"
PASSWORD_ROUNDS = 600000


def default_state():
    return dict(program_id=DEFAULT_PROGRAM, profile_configured=False, courses=[], preferences=dict(term="Spring 2027", min_credits=12, max_credits=15, interests="", excluded=[]), revision=0)


def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), PASSWORD_ROUNDS).hex()
    return salt+":"+digest


def password_matches(password, stored):
    salt, _ = stored.split(":")
    return hmac.compare_digest(password_hash(password, salt), stored)


class Store:
    def __init__(self, path):
        self.path = str(path)
        self.postgres = self.path.startswith(("postgres://", "postgresql://"))
        if not self.postgres:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS users (
                  id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL,
                  password TEXT NOT NULL, created REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS sessions (
                  token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                  csrf TEXT NOT NULL, expires REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS student_state (
                  user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
                  payload TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 0);
                CREATE TABLE IF NOT EXISTS plans (
                  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                  name TEXT NOT NULL, snapshot TEXT NOT NULL, result TEXT NOT NULL, created REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS conversations (
                  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                  question TEXT NOT NULL, answer TEXT NOT NULL, created REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS feedback (
                  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                  body TEXT NOT NULL, created REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS rate_limits (
                  bucket TEXT PRIMARY KEY, count INTEGER NOT NULL, until REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS instructor_history (
                  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                  course_code TEXT NOT NULL, term TEXT NOT NULL, instructor TEXT NOT NULL,
                  payload TEXT NOT NULL,
                  PRIMARY KEY(user_id,course_code,term,instructor));
                CREATE TABLE IF NOT EXISTS chat_applications (
                  message_id INTEGER PRIMARY KEY REFERENCES conversations(id) ON DELETE CASCADE,
                  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                  plan_id INTEGER REFERENCES plans(id) ON DELETE SET NULL, created REAL NOT NULL);
            """)
        if not self.postgres and self.path != ":memory:":
            os.chmod(self.path, 0o600)

    @contextmanager
    def connect(self):
        if self.postgres:
            from .postgres import Connection
            db = Connection(self.path)
        else:
            db = sqlite3.connect(self.path, timeout=10)
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def limited(self, key, limit, seconds=3600):
        now = time.time()
        with self.connect() as db:
            db.execute("DELETE FROM rate_limits WHERE until < ?", (now,))
            db.execute("INSERT INTO rate_limits(bucket,count,until) VALUES(?,1,?) ON CONFLICT(bucket) DO UPDATE SET count=rate_limits.count+1", (key, now+seconds))
            return db.execute("SELECT count FROM rate_limits WHERE bucket=?", (key,)).fetchone()[0] > limit

    def register(self, email, password):
        digest = password_hash(password)
        with self.connect() as db:
            try:
                cursor = db.execute("INSERT INTO users(email,password,created) VALUES(?,?,?)", (email, digest, time.time()))
            except sqlite3.IntegrityError:
                raise ValueError("An account with this email already exists. Sign in instead.")
            user_id = cursor.lastrowid
            db.execute("INSERT INTO student_state(user_id,payload) VALUES(?,?)", (user_id, json.dumps(default_state())))
        return user_id

    def login(self, email, password):
        with self.connect() as db:
            user = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        # Perform the expensive hash for unknown accounts too.
        candidate = user["password"] if user else "00"*16+":"+"00"*32
        if not password_matches(password, candidate) or not user:
            raise ValueError("Email or password is incorrect.")
        return user["id"]

    def new_session(self, user_id):
        token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        with self.connect() as db:
            db.execute("DELETE FROM sessions WHERE expires < ?", (time.time(),))
            db.execute("INSERT INTO sessions VALUES(?,?,?,?)", (hashlib.sha256(token.encode()).hexdigest(), user_id, csrf, time.time()+7*86400))
        return token, csrf

    def session(self, token):
        with self.connect() as db:
            row = db.execute("SELECT s.*, u.email FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=? AND s.expires>?", (hashlib.sha256(token.encode()).hexdigest(), time.time())).fetchone()
        return dict(row) if row else None

    def logout(self, token):
        with self.connect() as db:
            db.execute("DELETE FROM sessions WHERE token_hash=?", (hashlib.sha256(token.encode()).hexdigest(),))

    def state(self, user_id):
        with self.connect() as db:
            row = db.execute("SELECT payload,revision FROM student_state WHERE user_id=?", (user_id,)).fetchone()
        state = json.loads(row["payload"])
        state["revision"] = row["revision"]
        return state

    def save_state(self, user_id, state, revision):
        with self.connect() as db:
            changed = db.execute("UPDATE student_state SET payload=?, revision=revision+1 WHERE user_id=? AND revision=?", (json.dumps(state), user_id, revision)).rowcount
            if not changed:
                raise ValueError("Your record changed in another tab. Refresh before saving.")
        return self.state(user_id)

    def save_plan(self, user_id, name, snapshot, result):
        with self.connect() as db:
            return db.execute("INSERT INTO plans(user_id,name,snapshot,result,created) VALUES(?,?,?,?,?)", (user_id, name, json.dumps(snapshot), json.dumps(result), time.time())).lastrowid

    def plans(self, user_id):
        with self.connect() as db:
            rows = db.execute("SELECT * FROM plans WHERE user_id=? ORDER BY id DESC LIMIT 50", (user_id,)).fetchall()
        return [dict(id=r["id"], name=r["name"], snapshot=json.loads(r["snapshot"]), result=json.loads(r["result"]), created=r["created"]) for r in rows]

    def delete_plan(self, user_id, plan_id):
        with self.connect() as db:
            return db.execute("DELETE FROM plans WHERE id=? AND user_id=?", (plan_id, user_id)).rowcount

    def conversation(self, user_id, question=None, result=None):
        with self.connect() as db:
            if question is not None:
                db.execute("INSERT INTO conversations(user_id,question,answer,created) VALUES(?,?,?,?)", (user_id, question, json.dumps(result), time.time()))
            rows = db.execute("SELECT c.id,c.question,c.answer,c.created,a.message_id AS applied FROM conversations c LEFT JOIN chat_applications a ON a.message_id=c.id AND a.user_id=c.user_id WHERE c.user_id=? ORDER BY c.id DESC LIMIT 20", (user_id,)).fetchall()
        return [dict(id=r["id"], question=r["question"], response=json.loads(r["answer"]), created=r["created"],applied=bool(r['applied'])) for r in reversed(rows)]

    def chat_proposal(self, user_id, message_id):
        with self.connect() as db:
            row=db.execute('SELECT answer FROM conversations WHERE id=? AND user_id=?',(message_id,user_id)).fetchone()
        if not row:
            raise ValueError('This proposal is not in your workspace.')
        proposal=json.loads(row['answer']).get('proposal')
        if not proposal:
            raise ValueError('This message has no planning changes to apply.')
        return proposal

    def apply_chat_proposal(self,user_id,message_id,checked):
        """Account-scoped, idempotent, atomic plan/preferences update."""
        with self.connect() as db:
            previous=db.execute('SELECT plan_id FROM chat_applications WHERE message_id=? AND user_id=?',(message_id,user_id)).fetchone()
            if previous:return dict(plan_id=previous['plan_id'],already_applied=True)
            current=db.execute('SELECT payload,revision FROM student_state WHERE user_id=?',(user_id,)).fetchone()
            if current['revision']!=checked['revision']:
                raise ValueError('Your record changed. Ask Pathway for an updated proposal before applying this one.')
            state=json.loads(current['payload']);state['preferences']=checked['preferences']
            changed=db.execute('UPDATE student_state SET payload=?,revision=revision+1 WHERE user_id=? AND revision=?',
                (json.dumps(state),user_id,current['revision'])).rowcount
            if changed!=1:raise ValueError('Your record changed in another tab. Refresh and ask for an updated proposal.')
            state['revision']=current['revision']+1
            plan_id=checked['changes'].get('plan_id')
            if checked['plan']:
                params=(checked['name'],json.dumps(state),json.dumps(checked['plan']))
                if plan_id is not None:
                    changed=db.execute('UPDATE plans SET name=?,snapshot=?,result=? WHERE id=? AND user_id=?',params+(plan_id,user_id)).rowcount
                    if changed!=1:raise ValueError('This plan is no longer available in your workspace.')
                else:
                    plan_id=db.execute('INSERT INTO plans(user_id,name,snapshot,result,created) VALUES(?,?,?,?,?)',
                        (user_id,)+params+(time.time(),)).lastrowid
            db.execute('INSERT INTO chat_applications(message_id,user_id,plan_id,created) VALUES(?,?,?,?)',(message_id,user_id,plan_id,time.time()))
        return dict(plan_id=plan_id,already_applied=False)

    def instructor_records(self,user_id):
        with self.connect() as db:
            rows=db.execute('SELECT payload FROM instructor_history WHERE user_id=? ORDER BY course_code,term,instructor',(user_id,)).fetchall()
        return [json.loads(r['payload']) for r in rows]

    def import_instructor_records(self,user_id,records):
        # Replace entire course/term partitions to prevent stale partial merges or
        # repeated uploads from doubling instructor counts.
        partitions=sorted({(r['course_code'],r['term']) for r in records})
        with self.connect() as db:
            for code,term in partitions:
                db.execute('DELETE FROM instructor_history WHERE user_id=? AND course_code=? AND term=?',(user_id,code,term))
            for r in records:
                db.execute('INSERT INTO instructor_history(user_id,course_code,term,instructor,payload) VALUES(?,?,?,?,?)',(user_id,r['course_code'],r['term'],r['instructor'],json.dumps(r)))

    def feedback(self, user_id, body):
        with self.connect() as db:
            db.execute("INSERT INTO feedback(user_id,body,created) VALUES(?,?,?)", (user_id, body, time.time()))

    def export(self, user_id):
        return dict(state=self.state(user_id), plans=self.plans(user_id), conversations=self.conversation(user_id), instructor_history=self.instructor_records(user_id))

    def delete_account(self, user_id):
        with self.connect() as db:
            db.execute("DELETE FROM users WHERE id=?", (user_id,))
