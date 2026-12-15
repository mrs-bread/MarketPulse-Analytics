"""MarketPulse browser entrypoint; preserves the existing API."""
from pathlib import Path
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from web.main import app

ROOT = Path(__file__).resolve().parent
app.router.routes[:] = [r for r in app.router.routes if not (getattr(r, 'path', None) == '/' and 'GET' in (getattr(r, 'methods', None) or set()))]
app.mount('/static', StaticFiles(directory=ROOT / 'static'), name='marketpulse_static')

@app.get('/', include_in_schema=False)
def dashboard():
    return FileResponse(ROOT / 'templates' / 'index.html', media_type='text/html', headers={'Cache-Control': 'no-cache'})
