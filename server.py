from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs
import argparse, importlib.util, json, re, subprocess, sys, uuid, shutil, threading, time, os, functools

ROOT = Path(__file__).resolve().parent
MAX_BYTES = 200 * 1024 * 1024
slots = threading.BoundedSemaphore(2)

def video_id(url):
    if not isinstance(url, str):
        raise ValueError('Неверная ссылка YouTube')
    u = urlparse(url)
    if u.scheme not in ('http','https') or u.username or u.password:
        raise ValueError('Неверная ссылка YouTube')
    if u.hostname == 'youtu.be':
        vid = u.path.strip('/')
    elif u.hostname in ('youtube.com','www.youtube.com','m.youtube.com','music.youtube.com'):
        if u.path == '/watch': vid = parse_qs(u.query).get('v',[''])[0]
        elif re.fullmatch(r'/(shorts|embed|live)/[A-Za-z0-9_-]{11}/?',u.path): vid = u.path.strip('/').split('/')[-1]
        else: vid = ''
    else: vid = ''
    if not re.fullmatch(r'[A-Za-z0-9_-]{11}',vid): raise ValueError('Неверная ссылка YouTube (нужно отдельное видео, не плейлист)')
    return vid

def supported_runtime():
    # Windows installers may not have refreshed PATH in the current terminal.
    candidates = [('deno', shutil.which('deno')),
                  ('deno', str(ROOT/('deno.exe' if os.name == 'nt' else 'deno'))),
                  ('deno', str(Path.home()/'.deno/bin'/('deno.exe' if os.name == 'nt' else 'deno')))]
    if os.name == 'nt':
        local = Path(os.environ.get('LOCALAPPDATA', str(Path.home())))
        candidates += [('deno', str(local/'Microsoft/WinGet/Links/deno.exe')),
                       ('deno', str(Path.home()/'scoop/shims/deno.exe'))]
        # WinGet may have installed the binary before refreshing PATH or its link.
        candidates += [('deno', str(p)) for p in
                       (local/'Microsoft/WinGet/Packages').glob('DenoLand.Deno_*/deno.exe')]
    candidates.append(('node', shutil.which('node')))
    if os.name == 'nt':
        candidates.append(('node', str(Path(os.environ.get('ProgramFiles', 'C:/Program Files'))/'nodejs/node.exe')))
    for name, path in candidates:
        if not path or not Path(path).is_file(): continue
        try:
            r = subprocess.run([path, '--version'], capture_output=True, text=True, timeout=5, errors='replace')
            m = re.search(r'(?:^|\s)v?(\d+)\.(\d+)(?:\.\d+)?', r.stdout)
            if r.returncode == 0 and m and tuple(map(int,m.groups())) >= ((2,3) if name=='deno' else (22,0)):
                return name, path, m.group(0).strip()
        except (OSError, subprocess.TimeoutExpired): pass
    return None

def youtube_status():
    from importlib.metadata import version, PackageNotFoundError
    def pkg(name):
        try: return version(name)
        except PackageNotFoundError: return None
    runtime = supported_runtime()
    return {'version':'2.4', 'yt_dlp':pkg('yt-dlp'), 'ejs':pkg('yt-dlp-ejs'),
            'runtime':f'{runtime[0]} {runtime[2]}' if runtime else None,
            'ready':bool(runtime and pkg('yt-dlp') and pkg('yt-dlp-ejs'))}

def yt_options(vid, dest):
    if not isinstance(vid, str) or not re.fullmatch(r'[A-Za-z0-9_-]{11}', vid):
        raise ValueError('Неверный ID видео YouTube')
    if importlib.util.find_spec('yt_dlp') is None or importlib.util.find_spec('yt_dlp_ejs') is None:
        raise ValueError('Не установлен yt-dlp или EJS. Закройте сервер, запустите Update-YouTube.bat и снова Start-Windows.bat (на Mac — Start-Mac.command).')
    runtime = supported_runtime()
    if not runtime:
        raise ValueError('Не найден поддерживаемый Deno 2.3+ или Node.js 22+. Если deno.exe уже скачан, распакуйте его и поместите рядом с server.py. Затем перезапустите приложение.')
    # Download a single video stream; no audio or FFmpeg dependency for this operation.
    # Prefer H.264, but do not fail solely because YouTube offers only WebM.
    fmt = ('bv[ext=mp4][vcodec^=avc1][height<=720]/b[ext=mp4][vcodec^=avc1][height<=720]/'
           'bv[ext=webm][height<=720]/b[ext=webm][height<=720]/'
           'bv[ext=mp4][vcodec^=avc1]/b[ext=mp4][vcodec^=avc1]/'
           'bv[ext=webm]/b[ext=webm]/bv[ext=mp4]/b[ext=mp4]')
    return ['--ignore-config','--no-playlist','--no-progress',
            '--no-js-runtimes','--js-runtimes',f'{runtime[0]}:{runtime[1]}',
            '--socket-timeout','20','--retries','2','--max-filesize','200M',
            '--match-filter','!is_live','-f',fmt,'-o',str(dest),'--','https://www.youtube.com/watch?v='+vid]

def youtube_worker():
    """Run yt-dlp in an isolated Python process; stdin contains data, not commands."""
    try:
        payload = json.loads(sys.stdin.read(4096))
        vid = payload['video_id']
        token = payload['token']
        if not isinstance(token, str) or not re.fullmatch(r'[0-9a-f]{32}', token):
            raise ValueError('Некорректное имя временного файла')
        # The worker runs in the server-selected media directory. No path or
        # option from the HTTP request is interpreted as an OS command.
        options = yt_options(vid, token + '.%(ext)s')
        import yt_dlp
        yt_dlp.main(options)
        return 0
    except (ValueError, KeyError, TypeError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


def download_youtube(vid, dest):
    # Fixed executable and arguments; validated video ID travels via stdin.
    return subprocess.run(
        [sys.executable, '-I', '-X', 'utf8', str(ROOT / 'server.py'), '--youtube-worker'],
        input=json.dumps({'video_id': vid, 'token': dest.name}),
        cwd=dest.parent, shell=False, timeout=300, capture_output=True,
        encoding='utf-8', errors='replace',
        # -I ignores PYTHON* environment variables, so set encoding explicitly.
        env=os.environ.copy(),
    )

def explain_error(output):
    lines=output.strip().splitlines(); msg='\n'.join(lines[-8:])[:2000]
    low=output.lower()
    if 'sign in' in low or 'not a bot' in low or 'login_required' in low:
        hint='YouTube требует вход или ограничил автоматический доступ. Приложение не обходит это ограничение. Для своего ролика скачайте оригинал через YouTube Studio и откройте его как файл.'
    elif 'requested format' in low or 'challenge' in low or 'javascript runtime' in low or 'ejs' in low:
        hint='Проверьте компоненты кнопкой «Диагностика YouTube». Обновите загрузчик через Update-YouTube.bat и перезапустите сервер.'
    elif '403' in low or '429' in low:
        hint='YouTube отклонил запрос. Попробуйте позже или используйте разрешённый локальный файл.'
    elif 'unavailable' in low or 'private video' in low or 'members-only' in low:
        hint='Ролик недоступен для этой загрузки. Выберите доступное видео, которое разрешено скачивать.'
    else:
        hint='Проверьте интернет и обновите загрузчик. Скопируйте текст ошибки для диагностики.'
    return hint+'\n\n'+(msg or 'Загрузчик вернул ошибку')

class Handler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Cache-Control','no-store')
        super().end_headers()
    def reply(self,status,data,mime='text/plain; charset=utf-8'):
        if isinstance(data,str): data=data.encode('utf-8')
        self.send_response(status);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
    def do_GET(self):
        if self.path == '/api/youtube/status':
            return self.reply(200,json.dumps(youtube_status()),'application/json')
        return super().do_GET()
    def do_POST(self):
        if self.path != '/api/youtube': return self.send_error(404)
        origin=self.headers.get('Origin');host=self.headers.get('Host','')
        if origin not in (None,'http://'+host,'https://'+host): return self.reply(403,'Недопустимый источник запроса')
        if not slots.acquire(blocking=False): return self.reply(429,'Загрузчик занят. Повторите после окончания загрузки.')
        dest=None;success=False
        try:
            n=int(self.headers.get('Content-Length',0))
            if not 0<n<8192: raise ValueError('Некорректный запрос')
            vid=video_id(json.loads(self.rfile.read(n))['url'])
            media=Path(self.directory)/'media';media.mkdir(exist_ok=True)
            # Clean only our own old cache files, never user files.
            for f in media.iterdir():
                if re.fullmatch(r'[0-9a-f]{32}\.(?:mp4|webm)(?:\..*)?',f.name) and time.time()-f.stat().st_mtime>86400:
                    try: f.unlink()
                    except OSError: pass
            dest=media/uuid.uuid4().hex
            result=download_youtube(vid, dest)
            if result.returncode:
                raise ValueError(explain_error(result.stderr+'\n'+result.stdout))
            files=[p for p in (dest.with_suffix('.mp4'),dest.with_suffix('.webm')) if p.is_file()]
            if len(files)!=1 or not 0<files[0].stat().st_size<=MAX_BYTES:
                raise ValueError('Видео не получено или превышает 200 МБ; выберите более короткое видео')
            success=True;self.reply(200,json.dumps({'url':'/media/'+files[0].name}), 'application/json')
        except subprocess.TimeoutExpired: self.reply(504,'Загрузка превысила 5 минут. Попробуйте более короткое видео.')
        except (ValueError, KeyError, TypeError, OSError) as e: self.reply(400,'Не удалось получить видео: '+str(e)[:2600])
        finally:
            if dest and not success:
                for f in dest.parent.glob(dest.name+'.*'):
                    try: f.unlink()
                    except OSError: pass
            slots.release()

if __name__=='__main__':
    if sys.argv[1:] == ['--youtube-worker']:
        sys.exit(youtube_worker())
    parser=argparse.ArgumentParser();parser.add_argument('--lan',action='store_true');parser.add_argument('--port',type=int,default=8765);parser.add_argument('--open',action='store_true');parser.add_argument('--check-youtube',action='store_true');args=parser.parse_args()
    if args.check_youtube:
        status=youtube_status();print(json.dumps(status,ensure_ascii=False,indent=2));sys.exit(0 if status['ready'] else 1)
    host='0.0.0.0' if args.lan else '127.0.0.1';directory=ROOT/'www'
    with ThreadingHTTPServer((host,args.port),functools.partial(Handler,directory=str(directory))) as httpd:
        port=httpd.server_port;url=f'http://127.0.0.1:{port}/';print('ПК: '+url,flush=True)
        if args.lan:
            import socket
            with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
                try: sock.connect(('192.0.2.1',80));print(f'Телефон: http://{sock.getsockname()[0]}:{port}/',flush=True)
                except OSError: print('Узнайте IP компьютера в настройках сети',flush=True)
        if args.open:
            import webbrowser
            threading.Timer(.3,lambda:webbrowser.open(url)).start()
        try: httpd.serve_forever()
        except KeyboardInterrupt: pass
