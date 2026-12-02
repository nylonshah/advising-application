"""Run locally: python3 server.py --port 8000. No packages required."""
import argparse
import os
from socketserver import ThreadingMixIn
from wsgiref.simple_server import WSGIServer, make_server

from advising.app import Application


class ThreadedServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8000")))
    args = parser.parse_args()
    app = Application()
    with make_server(args.host, args.port, app, server_class=ThreadedServer) as server:
        print("Advising workspace: http://{}:{}".format(args.host, args.port), flush=True)
        print("Local development server. Use a production WSGI server and HTTPS before hosting.", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
