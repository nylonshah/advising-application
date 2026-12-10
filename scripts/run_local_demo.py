"""Start the local advisor and app. Persistent records live in instance/advising.sqlite3."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.request

ROOT=Path(__file__).resolve().parents[1]

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--cpu',action='store_true',help='Use if Metal is unavailable');parser.add_argument('--port',type=int,default=8000);args=parser.parse_args()
    binary=ROOT/'instance/runtime/llama-b12977/llama-server'
    model=ROOT/'instance/models/Qwen3-4B-Q4_K_M.gguf'
    if not binary.exists() or not model.exists():raise SystemExit('See docs/LOCAL_DEMO.md for runtime/model installation.')
    command=[str(binary),'-m',str(model),'--alias','pathway-local','--host','127.0.0.1','--port','8081','--ctx-size','16384','--parallel','1','--jinja','--reasoning','off','--cors-origins','localhost','-t','6']
    if args.cpu:command+=['--device','none','-ngl','0','--no-op-offload']
    env=os.environ.copy()
    for key in ['DATABASE_URL','COOKIE_SECURE','APP_ORIGIN','INVITE_CODE','RENDER']:env.pop(key,None)
    env.update(LLM_PROVIDER='local',ADVISING_DB=str(ROOT/'instance/advising.sqlite3'),PYTHONDONTWRITEBYTECODE='1')
    with (ROOT/'instance/local-model.log').open('a') as log:
        model_process=subprocess.Popen(command,cwd=ROOT,stdout=log,stderr=log,env=env)
        app=None
        try:
            for _ in range(90):
                if model_process.poll() is not None:raise RuntimeError('Model failed to start. Read instance/local-model.log; try --cpu if Metal is blocked.')
                try:
                    with urllib.request.urlopen('http://127.0.0.1:8081/health',timeout=2) as r:
                        if r.status==200:break
                except OSError:time.sleep(1)
            else:raise RuntimeError('Model did not become ready.')
            print('Local AI ready. Accounts and plans persist at instance/advising.sqlite3',flush=True)
            app=subprocess.Popen([sys.executable,'server.py','--port',str(args.port)],cwd=ROOT,env=env)
            app.wait()
        except KeyboardInterrupt:pass
        finally:
            if app is not None and app.poll() is None:app.terminate();app.wait()
            if model_process.poll() is None:model_process.terminate();model_process.wait()

if __name__=='__main__':main()
