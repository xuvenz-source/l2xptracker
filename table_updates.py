"""Incremental flat Treeview updates; unchanged rows retain selection and focus."""
import json


def row_id(key):
    return 'row:'+json.dumps(key,ensure_ascii=True,separators=(',',':'))


def sync_rows(tree,rows):
    """Rows are (unique logical key, display values), in desired display order."""
    desired=[(row_id(key),tuple(values)) for key,values in rows]
    ids=[iid for iid,_ in desired]
    wanted=set(ids)
    if len(wanted)!=len(ids):
        raise ValueError('Duplicate table row key')
    existing=list(tree.get_children())
    existing_set=set(existing)
    removed=[iid for iid in existing if iid not in wanted]
    if removed:
        tree.delete(*removed)
        existing=[iid for iid in existing if iid in wanted]
        existing_set.difference_update(removed)
    for iid,values in desired:
        if iid not in existing_set:
            tree.insert('','end',iid=iid,values=values)
            existing.append(iid)
        elif tuple(map(str,tree.item(iid,'values')))!=tuple(map(str,values)):
            tree.item(iid,values=values)
    if existing!=ids:
        # All surviving and inserted items are already attached to the root.
        # Set their complete order in one Tcl call instead of one move and
        # linear Python list search per displaced item.
        tree.set_children('',*ids)
    return ids


class OwnedTableSnapshot:
    """Skip identical synchronizations for a table with one managed writer.

    Invalidate before any external clear. Never commit a failed sync; even
    a reversion after partial mutation must reconcile with the actual tree.
    Rows use immutable logical keys (strings or tuples) and scalar display
    values. Large tables bypass the snapshot to bound retained Python data.
    """
    LIMIT=512

    def __init__(self):
        self.invalidate()

    def invalidate(self):
        self.tree=None
        self.rows=None

    def sync(self,tree,rows,*,writer=sync_rows):
        if len(rows)>self.LIMIT:
            self.invalidate()
            writer(tree,rows)
            return
        desired=tuple((key,tuple(values)) for key,values in rows)
        if self.tree is tree and self.rows==desired:return
        self.invalidate()
        writer(tree,desired)
        self.tree=tree
        self.rows=desired
