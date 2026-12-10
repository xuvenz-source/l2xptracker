"""Immutable, detached exact index construction for experimental readers.

Keep original width and shape insertion order. Intern equal label sets
within the returned index, including ambiguity sets. Never hold mutable
source buckets or labels, and never share a mutable global label pool.
"""
from types import MappingProxyType

def frozen_index(original,additions,*,preserve_existing):
    """Combine shape indexes with explicit conflict policy.

    preserve_existing=True ignores additions at an existing exact key.
    False retains all competing labels, as in historical corpus expansion.
    Both modes retain every original label and never mutate either input.
    """
    pool={}
    def freeze(labels):
        key=tuple(sorted(labels))
        value=pool.get(key)
        if value is None:
            value=frozenset(key)
            pool[key]=value
        return value
    result={}
    for w,source in original.items():
        extra=additions.get(w,{})
        bucket={}
        for bits,labels in source.items():
            if not preserve_existing and bits in extra:
                labels=labels | extra[bits]
            bucket[bits]=freeze(labels)
        for bits,labels in extra.items():
            if bits not in bucket:bucket[bits]=freeze(labels)
        result[w]=MappingProxyType(bucket)
    for w,extra in additions.items():
        if w not in result:
            result[w]=MappingProxyType({bits:freeze(labels) for bits,labels in extra.items()})
    return MappingProxyType(result)


def mutable_index_copy(index):
    """Detached mutable overlay for research; never mutate a cached base."""
    return {w:{bits:set(labels) for bits,labels in bucket.items()}
            for w,bucket in index.items()}
