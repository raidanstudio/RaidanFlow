"""Per-user Windows entry point. Credentials stay in the user's LocalAppData."""
import getpass
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parent
PORT = 18763
HOST = '127.0.0.1'
URL = f'http://{HOST}:{PORT}'
PYTHON = ROOT / '.venv/Scripts/python.exe'
STOP = ROOT / 'config/stop'
ENV = ROOT / '.env'


def configure(full):
    for folder in ('config', 'logs', 'data', 'output'):
        (ROOT / folder).mkdir(exist_ok=True)
    if ENV.exists():
        raise RuntimeError('يوجد تثبيت سابق. لن يتم استبدال بياناته.')
    values = dict(GFLOW_DAEMON_TOKEN=secrets.token_hex(48), RAIDANFLOW_HOST=HOST,
                  GFLOW_CLI_HOME=(ROOT / 'data').as_posix(),
                  GFLOW_CLI_OUTPUT_DIR=(ROOT / 'output').as_posix(),
                  GFLOW_CLI_TELEMETRY='0', DO_NOT_TRACK='1', GFLOW_CLI_UPDATE_CHECK='0',
                  GFLOW_CLI_BROWSER_VISIBILITY='headless', GFLOW_MCP_NO_SPEND=str(int(not full)))
    if full:
        policy = ROOT / 'config/generation-policy.json'
        with policy.open('x', encoding='utf8') as f:
            json.dump(dict(owner_approved=True, credit_limit='unlimited'), f)
    with ENV.open('x', encoding='utf8') as f:
        for key, value in values.items():
            f.write(key + '=' + json.dumps(value, ensure_ascii=False) + '\n')


def prepare():
    from dotenv import dotenv_values
    os.chdir(ROOT)
    settings = dotenv_values(ENV, interpolate=False)
    if not settings.get('GFLOW_DAEMON_TOKEN') or settings.get('RAIDANFLOW_HOST') != HOST:
        raise RuntimeError('تعذرت قراءة إعدادات الخادم المحلي.')
    os.environ.update(settings)
    os.environ['GFLOW_CLI_DAEMON_TOKEN'] = settings['GFLOW_DAEMON_TOKEN']
    os.environ['PATH'] = str(PYTHON.parent) + os.pathsep + os.environ['PATH']
    return settings


def prerequisites():
    from winreg import OpenKey, QueryValueEx, HKEY_CURRENT_USER, HKEY_LOCAL_MACHINE
    def refresh():
        for hive, key in [(HKEY_CURRENT_USER, 'Environment'),
                          (HKEY_LOCAL_MACHINE, r'SYSTEM\CurrentControlSet\Control\Session Manager\Environment')]:
            try:
                with OpenKey(hive, key) as reg:
                    os.environ['PATH'] += ';' + os.path.expandvars(QueryValueEx(reg,'Path')[0])
            except OSError:
                pass
    def chrome():
        return any((Path(os.environ[k]) / 'Google/Chrome/Application/chrome.exe').exists()
                   for k in ('ProgramFiles','ProgramFiles(x86)','LOCALAPPDATA') if k in os.environ)
    for package, present in [('Google.Chrome', chrome), ('Gyan.FFmpeg', lambda: shutil.which('ffmpeg'))]:
        if present():
            continue
        winget = Path(os.environ['LOCALAPPDATA']) / 'Microsoft/WindowsApps/winget.exe'
        if not winget.is_file():
            raise RuntimeError('ثبّت App Installer من متجر Microsoft أو ثبّت Chrome وFFmpeg يدوياً.')
        subprocess.run([winget, 'install', '--exact', '--id', package, '--source', 'winget'], check=True)
        refresh()
        if not present():
            raise RuntimeError('أعد فتح المثبّت بعد التحقق من تثبيت ' + package)


def login():
    print('سجّل الدخول إلى Google Flow في Chrome ثم أغلق نافذة تسجيل الدخول.', flush=True)
    env = os.environ.copy()
    env['GFLOW_CLI_BROWSER_VISIBILITY'] = 'headed'
    subprocess.run([str(PYTHON.parent / 'gflow.exe'), 'auth', 'login', '--browser', 'chrome',
                    '--profile', 'default'], env=env, check=True)


def running():
    import httpx
    try:
        with httpx.Client(trust_env=False, timeout=2) as client:
            challenge = client.get(URL + '/healthz')
            if challenge.status_code != 401 or challenge.headers.get('www-authenticate') != 'Bearer realm="RaidanFlow"':
                return False
            r = client.get(URL + '/healthz', headers={'Authorization':'Bearer '+os.environ['GFLOW_DAEMON_TOKEN']})
            return r.status_code == 200 and r.json().get('service') == 'raidanflow'
    except (httpx.HTTPError, ValueError):
        return False


def stop():
    if running():
        STOP.touch()
        for _ in range(50):
            time.sleep(.25)
            if not running():
                return
        raise RuntimeError('انتظر انتهاء المهمة الجارية قبل إيقاف الخدمة.')


def local_gateway(app, origin):
    """Normalize only the configured tunnel host for the loopback MCP transport."""
    aliases = {origin.encode('ascii'), f'{origin}:{PORT}'.encode('ascii')}
    async def handle(scope, receive, send):
        if scope['type']=='http' and scope.get('client', ('',))[0] == HOST:
            headers = [(k, f'{HOST}:{PORT}'.encode() if k==b'host' and v.lower() in aliases else v)
                       for k,v in scope['headers']]
            scope = dict(scope, headers=headers)
        await app(scope, receive, send)
    return handle


def serve():
    import asyncio
    import uvicorn
    if running():
        return
    STOP.unlink(missing_ok=True)
    from app.server import create_app
    app = create_app()
    origin = ROOT/'config/origin'
    if origin.exists():
        app = local_gateway(app, origin.read_text(encoding='ascii'))
    server = uvicorn.Server(uvicorn.Config(app, host=HOST, port=PORT, access_log=False,
                                          log_config=None, log_level='warning'))
    async def run():
        task = asyncio.create_task(server.serve())
        while not task.done():
            if STOP.exists():
                server.should_exit = True
            await asyncio.sleep(.4)
        await task
    asyncio.run(run())


def start():
    if running():
        return
    with socket.socket() as sock:
        sock.bind((HOST,PORT))
    STOP.unlink(missing_ok=True)
    subprocess.Popen([str(PYTHON.parent / 'pythonw.exe'), str(Path(__file__).resolve()), 'serve'],
                     cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    for _ in range(60):
        time.sleep(.5)
        if running():
            return
    raise RuntimeError('تعذر بدء الخدمة. تحقق من المنفذ 18763 وشغّل الاختصار الخاص بالفحص.')


def check():
    if not running():
        raise RuntimeError('الخدمة متوقفة. شغّلها أولاً من قائمة ابدأ.')
    subprocess.run([str(PYTHON), str(ROOT/'scripts/check-service.py')], check=True)


def cloudflare(settings):
    import httpx
    from scripts import setup_cloudflare as cf
    if cf.STATE.exists():
        raise RuntimeError('راجع سجل إعداد البوابة في config قبل إنشاء موارد أخرى.')
    print('تحتاج إلى موصّل cloudflared خاص متصل على هذا الجهاز وإعداد هوية Zero Trust.')
    domain = input('Cloudflare zone (example.com): ').strip().lower()
    email = input('Owner email: ').strip()
    cf.validate_identity(domain, email)
    tunnel = str(uuid.UUID(input('Cloudflare Tunnel UUID: ').strip()))
    origin = 'gflow.' + domain
    try:
        addresses = socket.gethostbyname_ex(origin)[2]
    except socket.gaierror:
        addresses = []
    if addresses != [HOST]:
        print('أضف هذا السطر إلى ملف hosts في Windows بحساب مسؤول ثم أعد تشغيل معالج Cloudflare.')
        print(HOST, origin)
        print(r'%SystemRoot%\System32\drivers\etc\hosts')
        raise RuntimeError('يجب أن يشير الاسم الخاص إلى هذا الجهاز فقط.')
    token = getpass.getpass('Cloudflare API token: ').strip()
    with httpx.Client(base_url='https://api.cloudflare.com/client/v4/',timeout=90,trust_env=False,
                      headers={'Authorization':'Bearer '+token}) as client:
        zones = cf.api(client,'GET','/zones',params={'name':domain,'status':'active'})
        if len(zones)!=1 or zones[0]['name']!=domain:
            raise RuntimeError('تحقق من النطاق والصلاحيات.')
        print(zones[0]['account']['name'], origin, 'mcp.'+domain, email)
        if input('Create portal and owner policy? Type CREATE: ') != 'CREATE':
            return
        state = {}
        def save(key, value):
            state[key] = value
            cf.STATE.write_text(json.dumps(state,indent=2),encoding='utf8')
        (ROOT/'config/origin').write_text(origin,encoding='ascii')
        stop()
        start()
        print(cf.provision(client,zones[0],email,tunnel,settings['GFLOW_DAEMON_TOKEN'],save))


def main(args):
    os.chdir(ROOT)
    action = args[0]
    if action=='install':
        prerequisites()
        with socket.socket() as sock:
            sock.bind((HOST,PORT))
        configure(args[1]=='1')
    settings = prepare()
    if action=='serve':
        # pythonw has no console handles. Do not persist upstream logs or prompts.
        sys.stdout = sys.stderr = open(os.devnull, 'w', encoding='utf8')
        serve()
    elif action=='stop':
        stop()
    elif action=='login':
        stop()
        login()
        start()
        check()
    elif action=='install':
        login()
        start()
        check()
    elif action=='check':
        check()
    elif action=='cloudflare':
        start()
        cloudflare(settings)
    elif action=='start':
        start()


if __name__ == '__main__':
    try:
        main(sys.argv[1:])
    except Exception as error:
        if sys.stderr:
            print(str(error) if isinstance(error, RuntimeError) else type(error).__name__,file=sys.stderr)
            if sys.stdin and sys.stdin.isatty():
                input('تعذرت العملية. اضغط Enter للخروج.')
        sys.exit(1)
    if sys.argv[1] in ('check','cloudflare') and sys.stdin and sys.stdin.isatty():
        input('Enter للمتابعة')
