"""Wait for the search service, then send one warm-up question so the first real question is fast."""
import os, sys, time, requests
U = os.environ.get('KYSY_URL', 'http://127.0.0.1:8095')
for _ in range(60):
    try: requests.get(U + '/api/users', timeout=3); break
    except Exception: time.sleep(1)
else:
    print('      WARM_FAILED: the search service is not answering'); sys.exit(1)
t = time.time()
try:
    r = requests.post(U + '/api/ask', json={'question': 'how many documents can I see', 'uid': 382, 'warm': True}, timeout=180).json()
    print('      ready: %s (%.0f s)' % (r.get('state'), time.time() - t))
except Exception as e:
    print('      WARM_FAILED', repr(e)[:200]); sys.exit(1)
