"""Low-frequency local process telemetry, no external dependencies or uploads."""
import ctypes as c
import math,os,time
from ctypes import wintypes as w
from functools import lru_cache

class ProcessMemoryCounters(c.Structure):
    _fields_=[('cb',w.DWORD),('PageFaultCount',w.DWORD)]+[(name,c.c_size_t) for name in ('PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage','QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage')]

@lru_cache(maxsize=1)
def _memory_api():
    # Resolve DLLs and ctypes signatures once; failed setup is not cached.
    k=c.WinDLL('kernel32');p=c.WinDLL('psapi')
    k.GetCurrentProcess.argtypes=[];k.GetCurrentProcess.restype=w.HANDLE
    p.GetProcessMemoryInfo.argtypes=[w.HANDLE,c.POINTER(ProcessMemoryCounters),w.DWORD];p.GetProcessMemoryInfo.restype=w.BOOL
    return k,p


def working_set():
    if os.name!='nt':return None
    try:
        k,p=_memory_api()
        info=ProcessMemoryCounters();info.cb=c.sizeof(info)
        if p.GetProcessMemoryInfo(k.GetCurrentProcess(),c.byref(info),info.cb):return info.WorkingSetSize
    except (OSError,AttributeError):pass
    return None

@lru_cache(maxsize=1)
def _gui_api():
    kernel=c.WinDLL('kernel32',use_last_error=True)
    user=c.WinDLL('user32',use_last_error=True)
    kernel.GetCurrentProcess.argtypes=[];kernel.GetCurrentProcess.restype=w.HANDLE
    user.GetGuiResources.argtypes=[w.HANDLE,w.DWORD];user.GetGuiResources.restype=w.DWORD
    return kernel,user


def gui_resources():
    """Current process GDI/USER handle counts; no game process queries."""
    if os.name!='nt':return None,None
    try:
        kernel,user=_gui_api()
        process=kernel.GetCurrentProcess()
        values=[]
        for flag in (0,1):
            c.set_last_error(0)
            value=user.GetGuiResources(process,flag)
            values.append(None if value==0 and c.get_last_error() else value)
        return tuple(values)
    except (OSError,AttributeError):return None,None


class ProcessSampler:
    """CPU percent of one logical core; includes tracker threads, excludes OCR subprocesses."""
    def __init__(self):
        self.previous=None
    def sample(self,wall=None,cpu=None):
        wall=time.monotonic() if wall is None else wall
        cpu=time.process_time() if cpu is None else cpu
        if not math.isfinite(wall) or not math.isfinite(cpu) or cpu<0:
            self.previous=None
            return None
        prior=self.previous;self.previous=(wall,cpu)
        if prior is None or wall<=prior[0] or cpu<prior[1]:return None
        elapsed=wall-prior[0]
        value=100*(cpu-prior[1])/elapsed
        return value if math.isfinite(elapsed) and math.isfinite(value) else None

def telemetry_values(cpu,memory,depth,ocr_ms):
    return (
        'CPU —' if cpu is None else f'CPU {cpu:.1f}%',
        'RAM —' if memory is None else f'RAM {memory/1048576:.0f} MiB',
        'Queue —' if depth is None else f'Queue {depth}',
        'OCR —' if ocr_ms is None else f'OCR {ocr_ms:.0f} ms')
