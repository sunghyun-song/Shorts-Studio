import os
import subprocess
import sys
import tempfile

with tempfile.TemporaryDirectory() as folder:
    for snippet in [
        """
save('clips', dict(id='demo', title='초안'))
save('jobs', dict(id='test', status='running'))
""",
        """
assert clip('demo')['title']=='초안'
assert job('test')['status']=='failed'
""",
    ]:
        subprocess.run(
            [sys.executable, "-c", "from backend.main import *\n" + snippet],
            env=dict(os.environ, STUDIO_DATA=folder),
            check=True,
        )
    print("Restart passed")
