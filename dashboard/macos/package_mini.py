"""Build one private, self-extracting installer paired to this AquaIntel client."""
import base64
import io
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import zipfile
from xml.etree import ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from aquaintel import bridge, sync


def package():
    os.umask(0o077)
    directory=ROOT/'.aquaintel'/'bridge'
    engine=directory/'syncthing-macos-universal-v2.2.0'/'syncthing'
    client,mini=directory/'client',directory/'mini'
    for home in (client,mini):
        if not (home/'cert.pem').exists():
            subprocess.run([str(engine),'generate','--home='+str(home),'--no-port-probing'],check=True)
    def device(home):
        return ET.parse(home/'config.xml').find('device').get('id')
    bridge.prepare(client,device(mini))
    (mini/'peer').write_text(device(client))
    data=io.BytesIO()
    with tarfile.open(fileobj=data,mode='w:gz') as tar:
        for path in (ROOT/'aquaintel').rglob('*'):
            if path.is_file() and path.suffix in ('.py','.json') and '__pycache__' not in path.parts:
                tar.add(path,arcname=str(path.relative_to(ROOT)))
        tar.add(ROOT/'macos'/'mini_install.py',arcname='mini_install.py')
        for name in ('config.xml','cert.pem','key.pem','peer'):
            tar.add(mini/name,arcname='pair/'+name)
    out=directory/'AquaIntel-Mac-mini.command'
    out.write_bytes((ROOT/'macos'/'mini_setup.sh').read_bytes()+base64.encodebytes(data.getvalue()))
    out.chmod(0o700)
    with zipfile.ZipFile(out.with_suffix('.zip'),'w',zipfile.ZIP_DEFLATED) as archive:
        archive.write(out,out.name)
    root=ROOT/'data'
    cfg=sync.status(root)
    if cfg['role']=='off' and not cfg.get('paired_role'):
        sync.configure(root,dict(role='client',transport='paired',minutes=5))
        with sync.closing(sync.connection(root)) as db, db:
            sync.put(db,attempt=0)
    print(out)


if __name__=='__main__':
    package()
