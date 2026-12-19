"""Fetch Google Material Symbols as SVG and install Google Fonts on demand."""
from functools import lru_cache
import hashlib
from http.client import HTTPException
import json
from pathlib import Path
import threading
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request
import weakref

from PySide6.QtCore import QCoreApplication, QObject, QRunnable, QThreadPool, QTimer, Signal, Slot, QStandardPaths, Qt
from PySide6.QtGui import QFontDatabase
from .asset_format import geometry_path, sanitize
from .google_assets import ASSETS, font_catalog, font_css_url, font_variant, normalize_symbol, symbol_source_url, symbol_url, template_symbols, ttf_url


class PreviewJobGuard:
    """Thread-safe lifecycle/generation gate shared by queued and running jobs."""

    def __init__(self):
        self._lock = threading.Lock()
        self._generation = 1
        self._shutdown = False

    def start_generation(self):
        with self._lock:
            if self._shutdown:
                return 0
            self._generation += 1
            return self._generation

    def set_generation(self, generation):
        """Adopt an external (e.g. QML scene) generation without going backwards."""
        with self._lock:
            if self._shutdown:
                return 0
            if isinstance(generation, int) and generation > self._generation:
                self._generation = generation
            return self._generation

    def current_generation(self):
        with self._lock:
            return 0 if self._shutdown else self._generation

    def is_current(self, generation):
        with self._lock:
            return not self._shutdown and generation == self._generation

    def is_active(self, generation):
        return self.is_current(generation)

    def begin_shutdown(self):
        with self._lock:
            if not self._shutdown:
                self._shutdown = True
                self._generation += 1


class _RequestScope:
    def __init__(self, guard, generation, symbol=None, font_guard=None, font_generation=0):
        self.guard, self.generation = guard, generation
        self.symbol = symbol
        self.font_guard, self.font_generation = font_guard, font_generation

    def is_current(self):
        return (self.guard.is_current(self.generation)
                and (self.symbol is None or self.symbol.is_current())
                and (not self.font_generation or self.font_guard.is_current(self.font_generation)))


class _SymbolRequest:
    """A shared preview/fetch request; an explicit fetch survives dock hiding."""

    def __init__(self, lifecycle, generation, previews):
        self.lifecycle, self.generation = lifecycle, generation
        self.previews, self.preview_generation = previews, previews.current_generation()
        self._lock = threading.Lock()
        self._consumers = set()
        self._cancelled = False

    def add(self, preview):
        with self._lock:
            self._consumers.add(preview)

    def consumers(self):
        with self._lock:
            return set(self._consumers)

    def cancel_preview(self):
        with self._lock:
            if False in self._consumers:
                self._consumers.discard(True)
                return True
            self._cancelled = True
            return False

    def is_current(self):
        with self._lock:
            return (not self._cancelled and self.lifecycle.is_current(self.generation)
                    and (False in self._consumers or self.previews.is_current(self.preview_generation)))


class _SameHostRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        old,new=urlsplit(req.full_url),urlsplit(newurl)
        if new.scheme!='https' or new.netloc!=old.netloc:
            raise ValueError('Unexpected Google asset redirect')
        return super().redirect_request(req,fp,code,msg,headers,newurl)



DOWNLOAD_HOSTS = frozenset(('fonts.gstatic.com', 'fonts.googleapis.com', 'raw.githubusercontent.com'))

def validate_download_url(url, allowed_hosts=DOWNLOAD_HOSTS):
    if not isinstance(url, str) or any(ord(c) < 32 for c in url):
        raise ValueError('Invalid download URL')
    parsed = urlsplit(url)
    if (parsed.scheme.lower() != 'https' or (parsed.hostname or '').lower() not in allowed_hosts
            or '@' in parsed.netloc or parsed.username is not None or parsed.password is not None):
        raise ValueError('Disallowed download URL')
    try:
        if parsed.port not in (None, 443):
            raise ValueError('Disallowed download port')
    except ValueError as exc:
        raise ValueError('Disallowed download port') from exc
    return url

def read_cached_bytes_bounded(path, limit):
    # Limit the actual read as well as checking the size (the file can change).
    if path.stat().st_size > limit:
        raise ValueError('Cached asset exceeds the size limit')
    with path.open('rb') as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError('Cached asset exceeds the size limit')
    return data


class _Download(QRunnable):
    def __init__(self, url, limit, request_id, scope, receiver):
        super().__init__()
        self.url, self.limit = url, limit
        self.request_id, self.scope, self.receiver = request_id, scope, receiver

    def run(self):
        if not self.scope.is_current():
            return
        try:
            validate_download_url(self.url)
            opener=build_opener(_SameHostRedirect())
            with opener.open(Request(self.url,headers={'User-Agent':'Python Google Assets Desktop'}),timeout=10) as reply:
                raw=reply.read(self.limit+1)
            if len(raw)>self.limit:raise ValueError('Download exceeds the size limit.')
            result=(raw,'')
        except (OSError, ValueError, HTTPException) as exc:
            result=(None,str(exc))
        # The worker holds only a weak receiver and independent scope objects.
        # It must not enqueue Qt work once the controller/preview generation ends.
        if not self.scope.is_current():
            return
        receiver = self.receiver()
        if receiver is not None:
            try:receiver._download_finished.emit(self.request_id,*result)
            except RuntimeError:pass  # The application closed during the download.


# Detached preview pools are retained only until running jobs finish. The Qt
# application owns them while active; shutdown never waits on the GUI thread.
_RETIRED_POOLS = set()


def _release_pool(pool):
    try:
        if pool.activeThreadCount():
            QTimer.singleShot(100, lambda: _release_pool(pool))
        else:
            _RETIRED_POOLS.discard(pool)
    except RuntimeError:
        _RETIRED_POOLS.discard(pool)


class AssetController(QObject):
    fetched = Signal(str, str)
    symbolPreview = Signal(str,str)
    fontReady = Signal(str, str)  # Google family, error (empty on success)
    fontVariantReady = Signal(str,int,bool,str)
    fontRequestReady = Signal(int,str,int,bool,str)  # scene generation, family, weight, italic, error
    _download_finished = Signal(object,object,str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._download_finished.connect(self._complete_request,Qt.ConnectionType.QueuedConnection)
        self.symbols=json.loads((ASSETS/'material-symbol-names.json').read_text(encoding='utf-8'))
        self.cache=Path(QStandardPaths.writableLocation(QStandardPaths.CacheLocation))/'google-assets'
        self.preview_guard = PreviewJobGuard()
        self._symbol_preview_guard = PreviewJobGuard()
        self._font_guard = PreviewJobGuard()
        self._symbol_pending={}
        self._symbol_failed=set()
        self._fonts_loaded=set()
        self._fonts_pending={}
        self._requests={}
        self._request_serial=0
        self._shutdown=False
        self._preview_pool=QThreadPool(QCoreApplication.instance())
        self._preview_pool.setMaxThreadCount(4)

    def shutdown(self):
        """Invalidate first, clear queued work, and never join network workers."""
        if self._shutdown:
            return
        self._shutdown=True
        self.preview_guard.begin_shutdown()
        self._symbol_preview_guard.begin_shutdown()
        self._font_guard.begin_shutdown()
        self._requests.clear()
        self._symbol_pending.clear()
        self._fonts_pending.clear()
        self._symbol_failed.clear()
        pool = self._preview_pool
        pool.clear()
        if pool.parent() is not None:
            pool.setParent(None)
        _RETIRED_POOLS.add(pool)
        if QCoreApplication.instance() is not None:
            QTimer.singleShot(0, lambda: _release_pool(pool))

    @Slot()
    def resetSymbolPreviews(self):
        """Invalidate preview-only dock work without canceling explicit fetches."""
        if not self.preview_guard.current_generation():
            return
        self._symbol_preview_guard.start_generation()
        for name, state in list(self._symbol_pending.items()):
            if not state.cancel_preview():
                self._symbol_pending.pop(name, None)
        for request_id, (_callback, scope) in list(self._requests.items()):
            if not scope.is_current():
                self._requests.pop(request_id, None)

    @Slot(int)
    def setFontGeneration(self, generation):
        if not self.preview_guard.current_generation() or generation <= 0:
            return
        if self._font_guard.set_generation(generation) != generation:
            return
        for key, scope in list(self._fonts_pending.items()):
            if not scope.is_current():
                self._fonts_pending.pop(key, None)
        for request_id, (_callback, scope) in list(self._requests.items()):
            if not scope.is_current():
                self._requests.pop(request_id, None)

    @Slot(str,result=str)
    def geometry(self,name):
        return template_symbols().get(name,'')

    @Slot(result=str)
    def symbolNames(self):
        featured=[n for n in ("search","home","menu","settings","favorite","star","add","close","arrow_forward","check","person","mail","download","visibility","notifications","rocket_launch") if n in self.symbols]
        return json.dumps(featured+[n for n in self.symbols if n not in featured])

    @Slot(result=str)
    def fontNames(self):
        return json.dumps(sorted(font_catalog(),key=str.casefold))

    @Slot(str,result=str)
    def fontStyles(self,family):
        return json.dumps([[int(v.rstrip('i')),v.endswith('i')] for v in font_catalog().get(family,[])])

    @Slot(str,int,bool,result=bool)
    def fontLoaded(self,family,weight,italic):
        try:return (family,*font_variant(family,weight,italic)) in self._fonts_loaded
        except ValueError:return False

    @Slot()
    def preload(self):
        if not self.preview_guard.current_generation():
            return
        for family in ('Roboto','Open Sans','Montserrat','Inter'):
            self.previewFont(family,400,False)
        for name in json.loads(self.symbolNames())[:12]:self.previewSymbol(name)

    @Slot(str,int,bool)
    def previewFont(self,family,weight,italic):
        self._fetch_font(family,weight,italic,True,0)

    @Slot(str,int,bool,int)
    def previewFontForGeneration(self,family,weight,italic,generation):
        self._fetch_font(family,weight,italic,True,generation)

    @Slot(str,result=str)
    def filledPath(self, geometry):
        if 'currentColor' not in geometry: return ''
        try: return self._filled_path(geometry)
        except (ValueError, SyntaxError): return ''

    @staticmethod
    @lru_cache(maxsize=256)
    def _filled_path(geometry): return geometry_path(geometry,filled_only=True)

    @Slot(str,result=str)
    def path(self, geometry):
        try: return self._path(geometry)
        except (ValueError, SyntaxError): return ''

    @staticmethod
    @lru_cache(maxsize=256)
    def _path(geometry): return geometry_path(geometry,stroked_only=True)

    @Slot(str,result=str)
    def editableContours(self, geometry):
        from .icon_vectors import contours
        try: return json.dumps(contours(geometry))
        except (ValueError, SyntaxError, IndexError, AssertionError, ZeroDivisionError): return '[]'

    @Slot(object,object,str)
    def _complete_request(self,request_id,data,error):
        if not self.preview_guard.current_generation():
            return
        if callable(request_id):  # compatibility for direct callbacks in callers/tests
            request_id(data,error)
            return
        pending = self._requests.pop(request_id, None)
        if pending is None:
            return
        callback, scope = pending
        if scope.is_current():
            callback(data,error)

    def _request(self,url,limit,callback,preview=False,scope=None):
        generation = self.preview_guard.current_generation()
        if not generation:
            return False
        scope = scope or _RequestScope(self.preview_guard,generation)
        if not scope.is_current():
            return False
        self._request_serial += 1
        request_id = self._request_serial
        self._requests[request_id] = (callback,scope)
        pool = self._preview_pool if preview else QThreadPool.globalInstance()
        pool.start(_Download(url,limit,request_id,scope,weakref.ref(self)))
        return True

    @Slot(str)
    def fetch(self,name):
        self._fetch_symbol(name,False)

    @Slot(str)
    def previewSymbol(self,name):
        self._fetch_symbol(name,True)

    def _fetch_symbol(self,name,preview):
        if not self.preview_guard.current_generation():
            return
        name=name.strip().lower().replace('-','_').replace(' ','_')
        try: url=symbol_url(name)
        except ValueError:
            if not preview:self.fetched.emit('','Choose a Material Symbol name.')
            return
        if len(name)>90:
            if not preview:self.fetched.emit('','Symbol name is too long.')
            return
        path=self.cache/(name+'.svgfrag')

        def emit(geo):
            if preview:self.symbolPreview.emit(name,geo)
            else:self.fetched.emit(json.dumps(dict(name=name,geometry=geo)), '')
        if path.is_file():
            try:emit(sanitize('<svg>'+read_cached_bytes_bounded(path,32000).decode('utf-8')+'</svg>'));return
            except (OSError,ValueError,SyntaxError,UnicodeError):pass
        if name in template_symbols():emit(template_symbols()[name]);return

        if preview and name in self._symbol_failed:return
        state = self._symbol_pending.get(name)
        if state is not None and state.is_current():
            state.add(preview)
            return
        state = _SymbolRequest(self.preview_guard,self.preview_guard.current_generation(),self._symbol_preview_guard)
        state.add(preview)
        self._symbol_pending[name] = state
        scope = _RequestScope(self.preview_guard,state.generation,symbol=state)

        def receive(raw,error):
            if self._symbol_pending.get(name) is state:
                self._symbol_pending.pop(name)
            consumers=state.consumers()
            geo=''
            if not error:
                try:geo=normalize_symbol(raw.decode('utf-8'))
                except (ValueError,SyntaxError,AssertionError,IndexError,ZeroDivisionError,UnicodeError):
                    error='Google returned an unsupported symbol.'
            if geo:
                try:
                    path.parent.mkdir(parents=True,exist_ok=True)
                    path.write_text(geo,encoding='utf-8')
                except OSError:pass
            else:self._symbol_failed.add(name)
            if True in consumers and geo:self.symbolPreview.emit(name,geo)
            if False in consumers:
                self.fetched.emit(json.dumps(dict(name=name,geometry=geo)) if geo else '',
                                  '' if geo else f'Could not fetch {name}: {error}')
        self._request(url,32000,lambda data,error: self._request(symbol_source_url(name),32000,receive,preview,scope) if error else receive(data,error),preview,scope)

    @Slot(str,int,bool)
    def fetchFont(self,family,weight,italic):
        self._fetch_font(family,weight,italic,False,0)

    @Slot(str,int,bool,int)
    def fetchFontForGeneration(self,family,weight,italic,generation):
        self._fetch_font(family,weight,italic,False,generation)

    def _fetch_font(self,family,weight,italic,preview,generation):
        if not self.preview_guard.current_generation():
            return
        if generation > 0:
            self.setFontGeneration(generation)
            if not self._font_guard.is_current(generation):
                return
        try:
            weight,italic=font_variant(family,weight,italic)
            url=font_css_url(family,weight,italic)
        except ValueError:
            self.fontReady.emit(family,'Choose a family from Google Fonts.')
            if generation > 0:self.fontRequestReady.emit(generation,family,weight,italic,'Choose a family from Google Fonts.')
            return
        key=(family,weight,italic,generation)
        scope = _RequestScope(self.preview_guard,self.preview_guard.current_generation(),
                              font_guard=self._font_guard,font_generation=generation)
        if (family,weight,italic) in self._fonts_loaded:
            self.fontVariantReady.emit(family,weight,italic,'')
            self.fontReady.emit(family,'')
            if generation > 0:self.fontRequestReady.emit(generation,family,weight,italic,'')
            return
        pending = self._fonts_pending.get(key)
        if pending is not None and pending.is_current():return
        self._fonts_pending[key] = scope
        cache=self.cache/'fonts'/(hashlib.sha256(repr((family,weight,italic)).encode()).hexdigest()+'.font')

        def complete(error=''):
            if not scope.is_current():
                return
            if self._fonts_pending.get(key) is scope:
                self._fonts_pending.pop(key)
            if not error:self._fonts_loaded.add((family,weight,italic))
            self.fontVariantReady.emit(family,weight,italic,error)
            self.fontReady.emit(family,error)
            if generation > 0:self.fontRequestReady.emit(generation,family,weight,italic,error)

        def load(data):
            return len(data)>=12 and data[:4] in (b'\0\1\0\0',b'OTTO',b'ttcf') and QFontDatabase.addApplicationFontFromData(data)>=0

        if cache.is_file():
            try:
                if load(read_cached_bytes_bounded(cache,32_000_000)):complete();return
            except (OSError,ValueError):pass

        def receive_font(data,error):
            if error or not data or not load(data):
                complete(error or 'Qt could not load the downloaded font.');return
            try:
                cache.parent.mkdir(parents=True,exist_ok=True)
                cache.write_bytes(data)
            except OSError:pass
            complete()

        def receive_css(data,error):
            if error:complete(error);return
            try: src=ttf_url(data.decode('utf-8'))
            except (ValueError,UnicodeError) as e:complete(str(e));return
            self._request(src,32_000_000,receive_font,preview,scope)
        self._request(url,128_000,receive_css,preview,scope)
