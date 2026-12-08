"""Developer-only browser test. Playwright is NOT a runtime/UI requirement."""
import json
import os
import urllib.request
import urllib.error
import sys
import threading
import shutil
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from server import LocalServer
from playwright.sync_api import sync_playwright

server=LocalServer(('127.0.0.1',0))
thread=threading.Thread(target=server.serve_forever,daemon=True)
thread.start()
errors=[]
post_count=[]
checks=[]

def record(name):
    checks.append(name)
    print('PASS',name,flush=True)

try:
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.environ.get('NFP_BROWSER_EXECUTABLE') or shutil.which('chromium') or shutil.which('chrome'),headless=True,args=['--no-sandbox'])
        page=browser.new_page(viewport={'width':1366,'height':1000},device_scale_factor=1)
        page.on('pageerror',lambda error:errors.append(str(error)))
        page.on('request',lambda request:post_count.append(request.url) if request.method=='POST' else None)
        inline=os.environ.get('NFP_INLINE_BROWSER_TEST')=='1'
        if inline:
            # This test environment blocks all browser URLs. Keep the PRODUCT
            # unmodified and bridge fetch to the real HTTP server for UI tests.
            def bridge(url,options=None):
                options=options or {}
                if options.get('method')=='POST':post_count.append(url)
                data=options.get('body')
                request=urllib.request.Request(f'http://127.0.0.1:{server.server_port}'+url,
                    data=data.encode() if data else None,headers=options.get('headers',{}))
                try:
                    with urllib.request.urlopen(request,timeout=20) as r:
                        return {'status':r.status,'body':r.read().decode()}
                except urllib.error.HTTPError as error:
                    return {'status':error.code,'body':error.read().decode()}
            page.expose_function('__httpBridge',bridge)
            html=(ROOT/'static/index.html').read_text()
            html=html.replace('<link rel="stylesheet" href="/static/extra.css">','<style>'+(ROOT/'static/extra.css').read_text()+'</style>')
            shim="window.fetch=async (url,options)=>{const r=await window.__httpBridge(url,options);return new Response(r.body,{status:r.status,headers:{'Content-Type':'application/json'}});};"
            html=html.replace('<script src="/static/app.js" defer></script>','<script>'+shim+(ROOT/'static/app.js').read_text()+'</script>')
            page.set_content(html)
        else:
            page.goto(f'http://127.0.0.1:{server.server_port}')
        page.wait_for_function("document.querySelector('#preset').options.length===11")
        assert not post_count
        assert page.locator('#decomposer option').count()==3
        assert page.locator('#unionMode option').count()==3
        record('Presets and algorithm menus load without an automatic computation')

        page.select_option('#preset','5')
        page.select_option('#decomposer','hm')
        assert not post_count
        page.click('#go')
        page.wait_for_function("document.querySelector('#status').textContent.startsWith('NFP calculated.')")
        assert len(post_count)==1
        assert page.locator('#geo').inner_text().find('13 / 9')>=0
        assert not page.locator('#go').is_disabled()
        record('Explicit compute produces one request and restores controls')
        page.screenshot(path=str(ROOT/'reports/UI_preview.png'),full_page=True)
        page.click('#go')
        page.wait_for_function("response!==null && response.stats.validation_hits===2")
        assert not page.evaluate('response.stats.result_cache_hit')
        page.click('#advanced summary');page.click('#executionDetails summary')
        assert '1.2' in page.locator('#execution').inner_text()
        assert 'exact oriented-boundary' in page.locator('#executionNote').inner_text()
        page.screenshot(path=str(ROOT/'reports/UI_backend_details.png'),full_page=True)
        page.click('#executionDetails summary');page.click('#advanced summary')
        record('Backend diagnostics show checked-input reuse while still calculating a fresh NFP')


        page.select_option('#rotB','1')
        assert page.locator('#geo').inner_text()==''
        assert len(post_count)==2
        page.click('#go')
        page.wait_for_function("response !== null && response.config.rotB===1")
        assert page.evaluate('response.piecesB.length')>0
        record('Rotation invalidates stale metrics; B and its pieces use rotated coordinates')

        page.click('#shapeTools summary')
        initial_posts=len(post_count)
        for shape in ['rectangle','triangle','regular','lshape','ushape','star','gear','comb','zigzag']:
            page.select_option('#shapeA',shape)
            page.click('#generateA')
            assert page.input_value('#preset')=='custom'
            points=json.loads(page.input_value('#coordsA'))
            assert 3<=len(points)<=128
            from shapely.geometry import Polygon
            assert Polygon(points).is_valid,(shape,points)
        assert len(post_count)==initial_posts
        page.select_option('#shapeA','lshape');page.click('#generateA')
        page.select_option('#shapeB','star');page.click('#generateB')
        page.click('#go');page.wait_for_function('response!==null')
        page.screenshot(path=str(ROOT/'reports/UI_shape_editor.png'),full_page=True)
        record('All nine independent shape generators are valid and do not calculate automatically')

        # Draw while the camera remains fixed; right-click closes the shape.
        page.click('#shapeTools summary')
        page.click('#drawA')
        camera=page.evaluate('JSON.stringify(viewport)')
        box=page.locator('#cv').bounding_box()
        sx,sy=box['x'],box['y']
        for x,y in [(170,140),(360,140),(360,300),(170,300)]:
            page.mouse.click(sx+x,sy+y)
            assert page.evaluate('JSON.stringify(viewport)')==camera
        page.mouse.click(sx+170,sy+300,button='right')
        assert page.evaluate('drawing') is None
        assert len(json.loads(page.input_value('#coordsA')))==4
        page.click('#go');page.wait_for_function('response!==null')
        record('Custom drawing keeps a stable camera and closes correctly')

        # Vertex dragging in a rotated B uses inverse rotation for its raw input.
        page.click('#editB')
        start=page.evaluate('TX(B.map(p=>rotate(p,qB()))[0])')
        before=page.evaluate('B[0].slice()')
        box=page.locator('#cv').bounding_box()
        page.mouse.move(box['x']+start[0],box['y']+start[1])
        page.mouse.down();page.mouse.move(box['x']+start[0]+6,box['y']+start[1]+4,steps=3);page.mouse.up()
        assert page.evaluate('B[0]')!=before
        assert page.evaluate('response') is None
        record('Dragging a rotated B vertex edits the underlying shape and clears stale output')
        page.click('#editB')

        # Invalid geometry must produce a visible error, never a plausible fake NFP.
        page.click('#shapeTools summary')
        page.fill('#coordsA','[[0,0],[4,4],[0,4],[4,0]]');page.click('#applyCoordsA')
        page.click('#go');page.wait_for_function("document.querySelector('#status').classList.contains('error')")
        assert 'invalid polygon' in page.locator('#status').inner_text()
        assert not page.locator('#go').is_disabled()
        record('Crossed polygon is rejected with an inline error and recoverable controls')
        page.click('#shapeTools summary')

        # Hole example / strategy / preview / result cache and compare.
        page.select_option('#preset','9');page.select_option('#rotB','0')
        page.click('#advanced summary')
        page.select_option('#unionMode','tree');page.check('#previewSums');page.check('#reuseResult')
        page.click('#go');page.wait_for_function('response!==null')
        assert page.evaluate('response.stats.holes')==1
        assert page.evaluate('response.pairSums.length')>0
        page.click('#go');page.wait_for_function("document.querySelector('#status').textContent.startsWith('NFP restored')")
        assert 'cached result' in page.locator('#tim').inner_text()
        record('Output hole, pair-sum overlay, tree union and honestly labelled cache hit')
        page.click('#advanced summary')

        page.click('#presentationTools summary')
        with page.expect_download() as download:
            page.click('#exportBtn')
        path=download.value.path()
        exported=json.loads(Path(path).read_text())
        assert exported['result']['stats']['holes']==1
        with page.expect_download() as download:
            page.click('#saveImage')
        assert Path(download.value.path()).stat().st_size>1000
        page.click('#saveLocal')
        if inline:
            assert 'Browser storage is unavailable' in page.locator('#status').inner_text()
        else:
            page.select_option('#preset','0')
            page.click('#loadLocal')
            assert json.loads(page.input_value('#coordsA'))==exported['A']
        page.set_input_files('#importFile',str(ROOT/'data/example.json'))
        page.wait_for_function("document.querySelector('#status').textContent==='Input loaded. Click compute NFP.'")
        assert page.evaluate('A.length')==8
        record('JSON/PNG exports, JSON import and browser-storage error handling' if inline else 'JSON/PNG exports, JSON import and browser session restore')
        page.click('#presentationTools summary')

        page.click('#go');page.wait_for_function('response!==null')
        page.click('#comparePanel summary');page.click('#compareBtn')
        page.wait_for_function("document.querySelectorAll('#comparison tr').length===4")
        assert 'within tolerance' in page.locator('#comparison').inner_text()
        record('Explicit three-method comparison shows geometric agreement')
        before_posts=len(post_count)
        page.click('#benchmarkBtn')
        page.wait_for_function("document.querySelector('#status').textContent.startsWith('Backend comparison complete.')")
        assert len(post_count)==before_posts+1
        text=page.locator('#comparison').inner_text()
        assert 'previous 1.1' in text and 'enhanced 1.2' in text
        assert 'Geometry within tolerance' in text and 'result caches OFF' in text
        page.screenshot(path=str(ROOT/'reports/UI_backend_comparison.png'),full_page=True)
        record('Explicit previous/enhanced comparison uses selected settings and disables result caches')

        page.click('#comparePanel summary')
        # Screenshot for holes without panels obscuring main view.
        page.select_option('#preset','9');page.select_option('#rotB','0');page.click('#go')
        page.wait_for_function('response!==null')
        page.screenshot(path=str(ROOT/'reports/UI_hole_example.png'),full_page=True)

        page.set_viewport_size({'width':900,'height':850})
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        record('UI fits a narrower display without horizontal page overflow')
        assert not errors,errors
        record('No uncaught JavaScript errors')
        browser.close()
finally:
    server.shutdown();server.server_close();thread.join(timeout=3)
    (ROOT/'reports/browser-tests.json').write_text(json.dumps({'mode':'inline browser with real HTTP bridge' if os.environ.get('NFP_INLINE_BROWSER_TEST')=='1' else 'normal browser HTTP','checks':checks,'count':len(checks),'uncaught_errors':errors,'persistent_browser_storage_tested':os.environ.get('NFP_INLINE_BROWSER_TEST')!='1'},indent=2))
