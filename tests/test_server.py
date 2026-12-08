import json
import threading
import unittest
import urllib.request
import urllib.error

from server import LocalServer


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=LocalServer(('127.0.0.1',0))
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()
        cls.base=f'http://127.0.0.1:{cls.server.server_port}'
        cls.example={'A':[[0,0],[10,0],[10,8],[0,8]],'B':[[0,0],[3,0],[3,2],[0,2]],'union':'geos'}

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=3)

    def request(self,path,body=None,headers=None):
        hdr={'Content-Type':'application/json'}
        hdr.update(headers or {})
        request=urllib.request.Request(self.base+path,data=None if body is None else json.dumps(body).encode(),headers=hdr)
        try:
            with urllib.request.urlopen(request,timeout=10) as r:
                return r.status,r.read(),r.headers
        except urllib.error.HTTPError as e:
            return e.code,e.read(),e.headers

    def test_01_local_ui_and_assets(self):
        for path,needle in [('/',b'No-Fit Polygon'),('/static/app.js',b'generateShape'),('/static/extra.css',b'canvas-panel')]:
            code,data,headers=self.request(path)
            self.assertEqual(code,200)
            self.assertIn(needle,data)
            self.assertIn('Content-Security-Policy',headers)

    def test_02_presets_and_features(self):
        code,data,_=self.request('/api/instances')
        self.assertEqual(code,200)
        self.assertEqual(len(json.loads(data)),10)
        code,data,_=self.request('/api/features')
        self.assertTrue(json.loads(data)['engines']['geos'])

    def test_03_actual_nfp(self):
        code,data,_=self.request('/api/nfp',self.example)
        self.assertEqual(code,200,data)
        self.assertEqual(json.loads(data)['stats']['area'],130)

    def test_04_bad_input_is_400(self):
        code,data,_=self.request('/api/nfp',{**self.example,'A':[[0,0],[2,2],[0,2],[2,0]]})
        self.assertEqual(code,400)
        self.assertIn('invalid polygon',json.loads(data)['error'])

    def test_05_one_calculation_at_a_time(self):
        self.server.compute_lock.acquire()
        try:
            code,data,_=self.request('/api/nfp',self.example)
            self.assertEqual(code,429)
        finally:
            self.server.compute_lock.release()

    def test_06_cross_origin_rejected(self):
        code,_,_=self.request('/api/nfp',self.example,{'Origin':'https://untrusted.example'})
        self.assertEqual(code,403)
        code,_,_=self.request('/api/health',headers={'Host':'untrusted.example'})
        self.assertEqual(code,403)

    def test_07_content_type_and_missing_route(self):
        code,_,_=self.request('/api/nfp',self.example,{'Content-Type':'text/plain'})
        self.assertEqual(code,415)
        code,_,_=self.request('/static/../../server.py')
        self.assertEqual(code,404)

    def test_08_clear_and_compare(self):
        code,data,_=self.request('/api/cache/clear',{})
        self.assertEqual(code,200)
        code,data,_=self.request('/api/compare',self.example)
        self.assertEqual(code,200)
        self.assertEqual(len(json.loads(data)['rows']),3)

    def test_09_matched_backend_comparison_is_explicit(self):
        code,data,_=self.request('/api/benchmark',self.example)
        self.assertEqual(code,200,data)
        result=json.loads(data)
        self.assertEqual(result['repeats'],3)
        self.assertFalse(result['result_cache'])
        self.assertTrue(result['agrees'])
        self.assertGreater(result['enhanced_ms'],0)

    def test_10_new_diagnostics_and_health_version(self):
        code,data,_=self.request('/api/nfp',self.example)
        result=json.loads(data)
        self.assertIn('validation_hits',result['stats'])
        self.assertEqual(result['stats']['backend_version'],'1.2')
        code,data,_=self.request('/api/health')
        self.assertEqual(json.loads(data)['version'],'1.2')
