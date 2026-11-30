"""Local development entry point:  python run.py [--live] [--port 5000]"""
import argparse
import os

parser = argparse.ArgumentParser(description="NetGuard network security dashboard")
parser.add_argument("--live", action="store_true", help="start in Local Monitoring Mode (real capture of THIS machine's traffic)")
parser.add_argument("--host", default="127.0.0.1")
parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", 5000)))
args = parser.parse_args()

if args.live:
    os.environ["MONITOR_MODE"] = "live"

from app import app  # noqa: E402  (import after env is prepared)

if __name__ == "__main__":
    print(f"\n  NetGuard dashboard -> http://{args.host}:{args.port}\n  Register the first account (it becomes the administrator).\n")
    # use_reloader=False: the monitoring engine is a background thread and must start only once
    app.run(host=args.host, port=args.port, debug=False, use_reloader=False, threaded=True)
