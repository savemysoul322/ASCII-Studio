import io, json, sys, tempfile, threading, unittest
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.error import HTTPError
from unittest.mock import patch, Mock
from types import SimpleNamespace
import functools
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server

class YouTubeTests(unittest.TestCase):
    def test_links(self):
        for url in ('https://youtu.be/abcdefghijk','https://www.youtube.com/shorts/abcdefghijk','https://www.youtube.com/watch?v=abcdefghijk'):
            self.assertEqual(server.video_id(url),'abcdefghijk')
        with self.assertRaises(ValueError): server.video_id('https://example.com/watch?v=abcdefghijk')
    def test_local_deno(self):
        with tempfile.TemporaryDirectory() as d:
            binary=Path(d)/('deno.exe' if server.os.name=='nt' else 'deno');binary.touch()
            with patch.object(server,'ROOT',Path(d)),patch.object(server.shutil,'which',return_value=None),patch.object(server.subprocess,'run',return_value=SimpleNamespace(returncode=0,stdout='deno 2.3.1\nv8 13.7.1')):
                self.assertEqual(server.supported_runtime()[:2],('deno',str(binary)))
    def test_command(self):
        with patch.object(server.importlib.util,'find_spec',return_value=True),patch.object(server,'supported_runtime',return_value=('deno',r'C:\A B\deno.exe','2.3.1')):
            cmd=server.yt_options('abcdefghijk','test.%(ext)s')
            self.assertIn(r'deno:C:\A B\deno.exe',cmd)
            self.assertIn('test.%(ext)s',cmd)
            self.assertIn('webm',cmd[cmd.index('-f')+1])
    def test_invalid_video_ids(self):
        for value in (None, {}, '-a', 'abcdefghij/', 'abc defghij', 'abcdefghijk\n'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                server.yt_options(value, 'safe.%(ext)s')
        for url in (None, [], 'https://youtu.be/abc%20defghi', 'https://www.youtube.com.example.org/watch?v=abcdefghijk'):
            with self.subTest(url=url), self.assertRaises(ValueError):
                server.video_id(url)

    def test_worker_validated_input(self):
        fake = SimpleNamespace(main=Mock())
        token='a'*32
        with patch.dict(sys.modules, {'yt_dlp':fake}), patch.object(server.importlib.util,'find_spec',return_value=True), patch.object(server,'supported_runtime',return_value=('deno','/trusted/deno','2.3.1')):
            with patch.object(sys,'stdin',io.StringIO(json.dumps({'video_id':'abcdefghijk','token':token}))):
                self.assertEqual(server.youtube_worker(),0)
            args=fake.main.call_args.args[0]
            self.assertEqual(args[-2:],['--','https://www.youtube.com/watch?v=abcdefghijk'])
            self.assertEqual(args[args.index('-o')+1],token+'.%(ext)s')
            fake.main.reset_mock()
            for payload in ({'video_id':'--bad-option','token':token},{'video_id':'abcdefghijk','token':'../escape'},{}):
                with patch.object(sys,'stdin',io.StringIO(json.dumps(payload))), patch.object(sys,'stderr',io.StringIO()):
                    self.assertEqual(server.youtube_worker(),1)
            fake.main.assert_not_called()

    def test_api(self):
        with tempfile.TemporaryDirectory() as d:
            httpd=server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(server.Handler,directory=d));t=threading.Thread(target=httpd.serve_forever,daemon=True);t.start()
            base='http://127.0.0.1:'+str(httpd.server_port)
            def post(origin=None):
                h={'Content-Type':'application/json'}
                if origin:h['Origin']=origin
                return urlopen(Request(base+'/api/youtube',data=json.dumps({'url':'https://youtu.be/abcdefghijk'}).encode(),headers=h),timeout=10)
            try:
                with urlopen(base+'/api/youtube/status') as r: self.assertEqual(json.load(r)['version'],'2.4')
                with patch.object(server,'supported_runtime',return_value=('deno','deno','2.3.1')):
                    for ext in ('mp4','webm'):
                        def fake(cmd,**kwargs):
                            self.assertEqual(cmd,[sys.executable,'-I','-X','utf8',str(server.ROOT/'server.py'),'--youtube-worker'])
                            self.assertFalse(kwargs['shell'])
                            payload=json.loads(kwargs['input'])
                            self.assertEqual(payload['video_id'],'abcdefghijk')
                            self.assertRegex(payload['token'],r'^[0-9a-f]{32}$')
                            (kwargs['cwd']/(payload['token']+'.'+ext)).write_bytes(b'test-video')
                            return SimpleNamespace(returncode=0,stdout='',stderr='')
                        with patch.object(server.subprocess,'run',side_effect=fake):
                            with post() as r: url=json.load(r)['url']
                        self.assertTrue(url.endswith('.'+ext))
                        with urlopen(base+url) as r:self.assertEqual(r.read(),b'test-video')
                    with patch.object(server.subprocess,'run',return_value=SimpleNamespace(returncode=1,stdout='',stderr='ERROR: Sign in to confirm you are not a bot')):
                        with self.assertRaises(HTTPError) as e:post()
                        self.assertEqual(e.exception.code,400);self.assertIn('YouTube требует вход',e.exception.read().decode())
                with self.assertRaises(HTTPError) as e:post('https://example.com')
                self.assertEqual(e.exception.code,403)
            finally:httpd.shutdown();httpd.server_close();t.join()
if __name__=='__main__':unittest.main()
