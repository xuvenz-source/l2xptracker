"""Explicit local configuration for research-only reward templates."""
import json
from pathlib import Path
import re
from experimental_templates import load_readers
from chat_native import HEIGHT


def unique_object(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError('Duplicate configuration key: '+key)
        result[key]=value
    return result


def reject_constant(value):
    raise ValueError('Invalid JSON constant: '+value)


def load_profiles(config_path, font_dir):
    """Return (readers, errors); missing or invalid profiles never enable OCR."""
    path = Path(config_path)
    if not path.exists():
        return {}, []
    try:
        with path.open('rb') as stream:
            raw = stream.read(65537)
        if len(raw) > 65536:
            raise ValueError('Configuration exceeds size limit')
        config = json.loads(raw,object_pairs_hook=unique_object,parse_constant=reject_constant)
        if not isinstance(config, dict) or type(config.get('schema')) is not int or config.get('schema') != 1:
            raise ValueError('Unsupported configuration schema')
        profiles = config.get('profiles')
        if not isinstance(profiles, list) or len(profiles) > 6:
            raise ValueError('Expected at most six profiles')
    except (OSError, ValueError, TypeError) as exc:
        return {}, [str(exc)]
    readers, errors, seen = {}, [], set()
    for index, profile in enumerate(profiles):
        try:
            if not isinstance(profile, dict):
                raise ValueError('Expected profile object')
            kind, size = profile.get('kind'), profile.get('size')
            if not isinstance(kind,str) or not isinstance(size,str) or kind not in ('xp', 'adena') or size not in HEIGHT:
                raise ValueError('Unknown reward kind or chat size')
            key = (kind, size)
            if key in seen:
                return {}, ['Duplicate reward profile']
            seen.add(key)
            name = profile.get('font')
            if name not in ('tahoma.ttf', 'tahomabd.ttf'):
                raise ValueError('Unsupported font filename')
            digest = profile.get('sha256')
            if not isinstance(digest, str) or not re.fullmatch('[0-9a-f]{64}', digest):
                raise ValueError('Invalid font fingerprint')
            readers[key] = load_readers(Path(font_dir)/name, digest,
                                        profile.get('pixels'), profile.get('thresholds', ()))
        except (OSError, ValueError, TypeError, OverflowError) as exc:
            errors.append(f'Profile {index+1}: {exc}')
    return readers, errors
