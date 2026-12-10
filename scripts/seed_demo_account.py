"""Create an explicitly synthetic local demo account, once. Never resets existing data."""

EMAIL='demo@pathway.invalid'
PASSWORD='Pathway-demo-2026!'

def ensure_demo_plan(application):
    """Add one labeled fixture to the demo account; never replace existing records."""
    from advising.demo import fictional_plan
    with application.store.connect() as db:
        user=db.execute('SELECT id FROM users WHERE email=?',(EMAIL,)).fetchone()
    if not user:raise ValueError('Create the local demo account before adding its sample plan.')
    uid=user['id'];state=application.store.state(uid)
    name='Fictional demo · '+state['preferences']['term']
    plans=application.store.plans(uid)
    existing=next((p for p in plans if p['name']==name and p['snapshot']['program_id']==state['program_id']),None)
    if existing:return existing['id']
    fixture=fictional_plan(application.catalog,state)
    return application.store.save_plan(uid,name,state,fixture['result'])

def main():
    from advising.app import Application
    from advising.catalog import ROOT
    from advising.demo import example_state
    # This command always prepares the local database, never a hosted DATABASE_URL.
    app=Application(ROOT/'instance/advising.sqlite3')
    with app.store.connect() as db:
        existing=db.execute('SELECT id FROM users WHERE email=?',(EMAIL,)).fetchone()
    if not existing:
        uid=app.store.register(EMAIL,PASSWORD)
        state=example_state()
        for row in state['courses']:row['campus']='bloomington'
        app.store.save_state(uid,state,0)
        print('Created synthetic demo account:',EMAIL)
    plan_id=ensure_demo_plan(app)
    print('Existing records preserved. Fictional demo plan available:',plan_id)

if __name__=='__main__':main()
