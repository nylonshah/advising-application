"""Create an explicitly synthetic local demo account, once. Never resets existing data."""
import http.cookiejar
import json
import urllib.error
import urllib.request

EMAIL='demo@pathway.invalid'
PASSWORD='Pathway-demo-2026!'

def main():
    from advising.demo import example_state
    jar=http.cookiejar.CookieJar();opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    base='http://127.0.0.1:8006'
    def call(path,method='GET',data=None,csrf=''):
        req=urllib.request.Request(base+path,data=json.dumps(data).encode() if data is not None else None,method=method,headers={'Content-Type':'application/json','X-CSRF-Token':csrf})
        return json.load(opener.open(req))
    try:me=call('/api/register','POST',dict(email=EMAIL,password=PASSWORD))
    except urllib.error.HTTPError as exc:
        if exc.code==400:
            print('Account may already exist; no existing records changed. Sign in with the documented demo account.');return
        raise
    state=example_state()
    for row in state['courses']:row['campus']='bloomington'
    state['revision']=0
    call('/api/state','PUT',state,me['csrf'])
    print('Created synthetic demo account:',EMAIL)

if __name__=='__main__':main()
