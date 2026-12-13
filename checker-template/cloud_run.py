import json
import os
from pathlib import Path
import sqlite3
import sys
import job_alert as app

topic = os.environ['PHONE_TOPIC']
if '--test-phone' in sys.argv:
    repo = os.environ.get('GITHUB_REPOSITORY', '')
    url = 'https://github.com/' + repo + '/actions' if repo else 'https://github.com/'
    app.notify_ntfy(topic, 'Job Alert test', 'Your hosted checker is connected.', url)
    sys.exit(0)

data = Path(app.DATA_DIR)
pending_file = str(data / 'pending.json')
pending = app.load_json(pending_file, {})
def queue(config, company, jobs, people):
    for job in jobs:
        pending[job['url']] = {'title': f'New job at {company}',
                               'message': job['title'] + '\n' + job['location'],
                               'keys': app.job_keys(job)}

app.send_alerts = queue
app.write_alerts_html = lambda *args: None
hidden = set(json.loads(Path('dismissed.json').read_text()))
with sqlite3.connect(data / 'dismissals.sqlite3') as db:
    db.execute('CREATE TABLE IF NOT EXISTS dismissed (key TEXT PRIMARY KEY)')
    db.executemany('INSERT OR IGNORE INTO dismissed VALUES (?)', [(key,) for key in hidden])
app.cmd_run(None, app.load_config())
for url, item in list(pending.items()):
    if not hidden.intersection(item['keys']):
        try:
            app.notify_ntfy(topic, item['title'], item['message'], url)
        except Exception as error:
            app.log(f'Push pending for retry: {type(error).__name__}')
            continue
    del pending[url]
app.save_json(pending_file, pending)
