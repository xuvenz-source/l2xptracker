"""Consolidate full offline glyph queues across explicitly selected evidence archives."""
import argparse,hashlib,json
from pathlib import Path
from glyph_review_queue import ReviewQueue
from target_glyph_coverage import GlyphCoverageAudit
from numeric_glyph_coverage import NumericGlyphCoverage
from chat_glyph_coverage import ChatGlyphCoverage
from vital_glyph_coverage import VitalGlyphCoverage
from target_evidence import read_evidence,read_bundle_evidence
from target_evidence_audit import audit
from glyph_pair_replay import replay,_read_labels,validate_labels
from replay_vital_evidence import replay_archive

MAX_SOURCES=32
MAX_ARCHIVE=128*1024*1024


def archive_digest(path):
    with Path(path).open('rb') as stream:
        stream.seek(0,2)
        if not 0<stream.tell()<=MAX_ARCHIVE:raise ValueError('Unsupported evidence archive size')
        stream.seek(0)
        return hashlib.file_digest(stream,'sha256').hexdigest()


def collect(sources):
    """Each source is (kind, path, label document or None).

    No report truncation before merging. A byte-identical archive is
    counted once per evidence component, even under another filename.
    Overlapping snapshots may still share gameplay observations.
    """
    sources=list(sources)
    if not 1<=len(sources)<=MAX_SOURCES:raise ValueError('Unsupported number of evidence sources')
    prepared={};duplicates=0
    for kind,path,labels in sources:
        if kind not in ('target','target_bundle','chat','vital'):raise ValueError('Unsupported source kind')
        digest=archive_digest(path)
        role='target' if kind=='target_bundle' else kind
        if kind=='chat':
            labels=validate_labels(labels)
            if labels['sha256']!=digest:raise ValueError('Label archive digest mismatch')
        elif labels is not None:raise ValueError('Labels only supported for chat evidence')
        key=(role,digest)
        if key in prepared:
            if prepared[key][0]!=kind or prepared[key][2]!=labels:
                raise ValueError('Conflicting duplicate evidence selection')
            duplicates+=1;continue
        prepared[key]=(kind,path,labels)
    queues={};records=[]
    for (role,digest),(kind,path,labels) in sorted(prepared.items()):
        source=role+':'+digest
        if kind in ('target','target_bundle'):
            c=GlyphCoverageAudit()
            samples=(read_bundle_evidence if kind=='target_bundle' else read_evidence)(path)
            report=audit(samples,collector=c)
            local={'target':c.review};count=report['samples'];invalid=0
        elif kind=='chat':
            n=NumericGlyphCoverage();c=ChatGlyphCoverage()
            report=replay(path,labels,collectors=(n,c))
            local={**{'numeric:'+f:q for f,q in n.queues.items()},
                   **{'chat:'+p:q for p,q in c.queues.items()}}
            count=report['rows'];invalid=0
        else:
            c=VitalGlyphCoverage()
            report=replay_archive(path,collector=c)
            local={'vital:'+p:q for p,q in c.queues.items()}
            count=report['observations'];invalid=report['counts'].get('invalid_observation',0)
        if archive_digest(path)!=digest:raise ValueError('Evidence archive changed during replay')
        for name,queue in local.items():
            merged=queues.setdefault(name,ReviewQueue(queue.namespace))
            merged.merge_source(queue,source)
        records.append(dict(id=source,kind=kind,samples=count,invalid_observations=invalid))
    return dict(schema=1,sources=records,duplicate_sources_skipped=duplicates,
                profiles={p:q.report() for p,q in sorted(queues.items())},
                scope='Full exact review queues merged before ranking by distinct word shapes, source archives, retained samples and occurrences. Overlapping exports may contain the same observations. Archive counts are not independent sessions or verified character labels. No raw masks, filenames, amounts or candidate strings exported.')


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--target',action='append',default=[])
    p.add_argument('--target-bundle',action='append',default=[])
    p.add_argument('--vital',action='append',default=[])
    p.add_argument('--chat',action='append',nargs=2,default=[],metavar=('ARCHIVE','LABELS'))
    a=p.parse_args(argv)
    sources=[(kind,path,None) for kind,paths in (
        ('target',a.target),('target_bundle',a.target_bundle),('vital',a.vital)) for path in paths]
    sources.extend(('chat',path,_read_labels(labels)) for path,labels in a.chat)
    print(json.dumps(collect(sources),indent=2))


if __name__=='__main__':main()
