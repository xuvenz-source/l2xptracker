"""Read-only personal singular item comparison for evidence-enabled tracking.

Existing contextual paired decoding and expanded historical composition
share the same strict geometry. Accepted OCR/native event values are
not input to either decoder. No tracker or accounting imports.
"""
from contextual_words import personal_item_context_details
from native_item_composition import inspect
from historical_item_composition import indexes
from shared_item import _item_layout_details
import numpy as np

PROFILES=('item','adena')
MODES=('baseline','composition')
REASONS=frozenset(('candidate','layout','geometry','edge_pixels','glyph_height',
    'threshold_geometry','word_bounds','word_spacing','word_count','grammar',
    'context_grammar','name_grammar','unsupported_profile',
    'context_no_common_segmentation','context_ambiguous_segmentation',
    'context_independent_ambiguous','context_independent_missing',
    'context_independent_conflict','context_not_contextual','context_geometry',
    'context_boundary','context_independent_path_conflict',
    'name_no_common_segmentation','name_ambiguous_segmentation',
    'name_independent_path_conflict','name_boundary','name_geometry',
    'name_non_nested','name_unsupported_profile'))

def compare(row,profile,*,_layout_for=None):
    """Return transient candidates for comparison only, never an event."""
    def reject(reason):
        return {mode:(None,reason) for mode in MODES}
    if profile not in PROFILES:return reject('unsupported_profile')
    if not isinstance(row,np.ndarray) or row.dtype!=np.uint8:
        return reject('geometry')
    if _layout_for is None:
        layout,reason=_item_layout_details(row,profile)
    else:
        layout=_layout_for();reason='layout'
    if layout is None:return reject(reason)
    provider=lambda:layout
    baseline=personal_item_context_details(row,profile,_layout_for=provider)
    result=inspect(row,profile,lambda h:indexes(profile,h,expanded=True,legacy_veto=True),
                   _layout_for=provider)
    return dict(baseline=baseline,composition=(result['candidate'],result['reason']))


def outcome(candidate,accepted):
    if candidate is None:return 'abstain'
    if accepted is None:return 'unconfirmed'
    return 'agree' if candidate==accepted else 'disagree'


def counters(profile,results,accepted=None):
    """Fixed bounded keys only. Agreement is not independent truth."""
    if profile not in PROFILES:raise ValueError('Unsupported composition profile')
    prefix='native_composition_'+profile+'_'
    labels=[prefix+'cohort_'+('withheld' if accepted is None else 'accepted')]
    for mode in MODES:
        candidate,reason=results[mode]
        labels.append(prefix+mode+'_'+outcome(candidate,accepted))
        labels.append(prefix+mode+'_reason_'+(reason if reason in REASONS else 'unknown'))
    a,b=(results[mode][0] for mode in MODES)
    transition=('both_abstain' if a is None and b is None else
                'composition_only' if a is None else 'baseline_only' if b is None else
                'both_agree' if a==b else 'both_disagree')
    labels.append(prefix+'transition_'+transition)
    return tuple(labels)
