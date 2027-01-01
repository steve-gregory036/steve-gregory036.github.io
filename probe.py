import csv, io, json, zipfile
from playwright.sync_api import sync_playwright
def show(name, b):
    print('FILE', name, len(b), b[:4])
    if name.endswith('.zip'):
        z = zipfile.ZipFile(io.BytesIO(b))
        for n in z.namelist(): show(n, z.read(n))
    elif name.endswith('.xlsx'):
        import openpyxl
        for s in openpyxl.load_workbook(io.BytesIO(b), read_only=True):
            R = list(s.iter_rows(values_only=True)); print('SHEET', s.title, len(R)); print('COLS', R[0]); print('ROW', json.dumps(dict(zip(map(str, R[0]), R[1])), default=str)[:4000])
    else:
        r = list(csv.DictReader(io.StringIO(b.decode('utf-8-sig', 'replace')))); print('ROWS', len(r)); print('COLS', list(r[0])); print('ROW', json.dumps(r[0])[:4000])
with sync_playwright() as p:
    b = p.chromium.launch(channel='chrome'); g = b.new_context(accept_downloads=True).new_page()
    r = g.goto('https://eurepoc.eu/table-view/', timeout=90000); print('STATUS', r.status)
    g.wait_for_timeout(15000)
    for f in g.frames: print('FRAME', f.url)
    f = next((f for f in g.frames if f.get_by_text('Download filtered data').count()), None)
    if not f: print('NO BUTTON', g.title()); raise SystemExit
    try:
        with g.expect_download(timeout=60000) as d: f.get_by_text('Download filtered data').click()
        d = d.value; d.save_as('/tmp/f'); show(d.suggested_filename, open('/tmp/f', 'rb').read())
    except Exception as e:
        print('NO DOWNLOAD', str(e)[:200]); print('BUTTONS', f.locator('button').all_inner_texts()); print('DIALOG', f.locator('.modal, [role=dialog]').all_inner_texts()[:2])
