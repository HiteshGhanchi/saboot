"""Shows what the photo check says about your own photos, step by step.

  python evals/photos.py "steel kettle" photo1.jpg photo2.jpg
Two photos a minute stay inside the free vision model's limit, so it waits in between."""
import sys
import time
from datetime import datetime

from saboot.agent import photo

if __name__ == "__main__":
    item, files = sys.argv[1], sys.argv[2:]
    for n, f in enumerate(files):
        if n and photo.has_eyes():
            time.sleep(25)
        x = photo.check(open(f, "rb").read(), item, "damaged", None, datetime.now())
        print(f"\n{f}\n  {'WRONG ' + x['wrong'].upper() if x['wrong'] else 'IN DOUBT' if x['doubts'] else 'ACCEPTED'}\n  {x['report']}")
