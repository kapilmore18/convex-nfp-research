"""One-command entry point.

    python3 run_all.py           full benchmark, then start the UI
    python3 run_all.py bench     benchmark only
    python3 run_all.py ui        UI only
"""
import subprocess, sys

mode = sys.argv[1] if len(sys.argv) > 1 else 'all'
if mode in ('all', 'bench'):
    subprocess.run([sys.executable, 'bench.py'], check=True)
if mode in ('all', 'ui'):
    print("\nstarting UI -> http://localhost:5000   (ctrl-c to stop)\n")
    subprocess.run([sys.executable, 'server.py'])
