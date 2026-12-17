"""Prepare fresh local settings without changing or printing existing secrets."""
import json, os, secrets
from pathlib import Path

def init(root):
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    root.chmod(0o700)
    for k in ['state','data','reports','secrets','backups']:
        (root/k).mkdir(exist_ok=True)
    for name in ('db_password','grafana_password','admin_password'):
        path=root/'secrets'/name
        if not path.exists():path.write_text(secrets.token_urlsafe(32))
        path.chmod(0o444)
    path=root/'config.json'
    if not path.exists():
        path.write_text(json.dumps(dict(source='demo',capital=100000,limit=3,bps=20,window=20,
            paper=False,capture=False,feeds=False,feed_hosts=[],reference_host=''),indent=2)+'\n')
    env=root/'compose.env'
    env.write_text(f'DESK_UID={os.getuid()}\nDESK_GID={os.getgid()}\n')
    path=root/'alerts.yml'
    if not path.exists():path.write_text('route:\n  receiver: local-only\nreceivers:\n  - name: local-only\n')
    if __name__=="__main__":print("Runtime ready. Keep the runtime directory private.")

if __name__=='__main__':init(Path(__file__).parent/'runtime')
