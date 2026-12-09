"""Atomic JSON export for local diagnostics with bounded list encoding.

Reports are acyclic dictionaries with string keys and JSON-compatible values.
Encode long timelines in batches rather than materializing an entire formatted
document or issuing a separate Python write for each scalar.
"""
import io,json,os,tempfile
from pathlib import Path

BATCH=128

def strict_loads(raw):
    """Reject ambiguous keys and non-finite constants in diagnostic metadata."""
    def unique(pairs):
        result={}
        for key,value in pairs:
            if key in result:raise ValueError('Duplicate diagnostic JSON key')
            result[key]=value
        return result
    def invalid(value):raise ValueError('Non-finite diagnostic JSON constant')
    return json.loads(raw,object_pairs_hook=unique,parse_constant=invalid)

def write_report(report,out):
    encoder=json.JSONEncoder(separators=(',',':'),allow_nan=False)
    def write(value):
        if isinstance(value,dict):
            out.write('{')
            for i,(key,item) in enumerate(value.items()):
                if not isinstance(key,str):raise TypeError('Diagnostic keys must be strings')
                if i:out.write(',')
                out.write(encoder.encode(key));out.write(':')
                write(item)
            out.write('}')
        elif isinstance(value,list):
            out.write('[')
            for i in range(0,len(value),BATCH):
                if i:out.write(',')
                out.write(encoder.encode(value[i:i+BATCH])[1:-1])
            out.write(']')
        else:out.write(encoder.encode(value))
    write(report)

def write_zip_report(archive,name,report):
    """Stream bounded JSON batches directly to the compressed ZIP member."""
    with archive.open(name,'w') as raw:
        with io.TextIOWrapper(raw,encoding='utf-8',newline='') as out:
            write_report(report,out)

def save_report(report,path):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(prefix='.diagnostic-',suffix='.tmp',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as out:write_report(report,out)
        os.replace(name,path)
    finally:
        Path(name).unlink(missing_ok=True)

def write_prepared_report(path,report):
    """Worker-compatible atomic write of an already captured report."""
    save_report(report,path)
    return Path(path),None
