"""Run python windows/build.py with NSIS 3 and its Unicode plugins installed."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / 'data' / 'winbuild'
URL = 'https://files.pythonhosted.org/packages/c6/3b/0c1e2fe29bb0d87f6ba80b278c70f1d6b773646b548c56e8c99c5e48ac4c/uv-0.13.15-py3-none-win_amd64.whl'
DIGEST = '6183584b554ee33119f58fde4fb7b30bbabc31515a8b4f6bcc7933dc9810c97b'


def main():
    compiler = shutil.which('makensis')
    if not compiler:
        raise SystemExit('Install NSIS 3 and add makensis to PATH.')
    WORK.mkdir(exist_ok=True, parents=True)
    wheel = WORK / 'uv.whl'
    if not wheel.exists():
        urllib.request.urlretrieve(URL, wheel)
    if hashlib.sha256(wheel.read_bytes()).hexdigest() != DIGEST:
        raise SystemExit('uv package digest mismatch')
    with zipfile.ZipFile(wheel) as archive:
        for item in ('uv-0.13.15.data/scripts/uv.exe','uv-0.13.15.dist-info/licenses/LICENSE-MIT',
                     'uv-0.13.15.dist-info/licenses/LICENSE-APACHE'):
            (WORK / Path(item).name).write_bytes(archive.read(item))
    subprocess.run([compiler,'-INPUTCHARSET','UTF8','-V3','windows/setup.nsi'],cwd=ROOT,check=True)
    exe = WORK / 'RaidanFlow-Setup-x64.exe'
    checksum = hashlib.sha256(exe.read_bytes()).hexdigest()
    (WORK / 'SHA256SUMS.txt').write_text(f'{checksum}  {exe.name}\n',encoding='ascii')
    print(exe,checksum)


if __name__ == '__main__':
    main()
